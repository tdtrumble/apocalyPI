#!/usr/bin/env python3
"""Check a mounted finalized image's boot, state and initramfs configuration."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mounted_root', type=Path)
    args = parser.parse_args()
    root = args.mounted_root.resolve()
    environment = dict(os.environ, QEMU_CPU='arm1176')
    def target(*command):
        return subprocess.check_output(['chroot', str(root), *command], env=environment, text=True)
    target('/usr/local/bin/apocalypi-check-state', '/usr/share/apocalypi/state')
    for name in ('bootcode.bin','start.elf','fixup.dat','kernel.img','bcm2708-rpi-b.dtb','bcm2708-rpi-b-rev1.dtb'):
        assert (root/'boot'/name).is_file(), name
    cmdline = (root/'boot/cmdline.txt').read_text()
    assert 'boot=overlay' in cmdline and 'init_resize' not in cmdline
    assert not any(token.startswith('init=') for token in cmdline.split()), 'Unexpected replacement init / stock first-boot hook'
    device = subprocess.check_output(['findmnt','-n','-o','SOURCE','--target',str(root)],text=True).strip()
    assert device.startswith('/dev/loop'), device
    uuid = subprocess.check_output(['blkid','-s','UUID','-o','value',device],text=True).strip()
    assert cmdline.split().count('root=UUID='+uuid) == 1
    assert sum(token.startswith('root=') for token in cmdline.split()) == 1
    config = (root/'boot/config.txt').read_text()
    policy_path = root/'etc/apocalypi/hardware.json'
    policy = json.loads(policy_path.read_text()) if policy_path.exists() else dict(cma_mib=64, kernel='kernel.img')
    assert f"dtoverlay=vc4-kms-v3d,cma-{policy['cma_mib']}" in config
    assert (root/'boot'/policy['kernel']).is_file()
    if policy_path.exists():
        assert f"kernel={policy['kernel']}" in config and 'arm_64bit=0' in config
    initrd = re.findall(r'^initramfs\s+(\S+)',config,re.M)[-1]
    assert (root/'boot'/initrd).is_file()
    entries = {}
    for line in (root/'etc/fstab').read_text().splitlines():
        if line and not line.startswith('#'):
            fields = line.split()
            entries[fields[1]] = fields
    assert 'rw' in entries['/'][3].split(',')
    assert 'ro' in entries['/boot'][3].split(',')
    assert {'ro','noload'} <= set(entries['/opt/apocalypi/content'][3].split(','))
    assert 'nofail' in entries['/data'][3].split(',')
    # Checking only root missed failures in logical data/swap partitions.
    # Resolve every fstab UUID against the filesystem actually being shipped.
    loop = re.sub(r'p2$', '', device)
    for number, mount in ((1, '/boot'), (2, '/'), (3, '/opt/apocalypi/content'), (5, 'none'), (6, '/data')):
        actual = subprocess.check_output(['blkid','-s','UUID','-o','value',loop+'p'+str(number)],text=True).strip()
        assert entries[mount][0] == 'UUID=' + actual, (mount, entries[mount][0], actual)
    assert 'Requires=apocalypi-state.service' in (root/'etc/systemd/system/getty@tty1.service.d/apocalypi-autologin.conf').read_text()
    assert (root/'etc/systemd/system/triggerhappy.socket').is_symlink()
    assert os.readlink(root/'etc/systemd/system/triggerhappy.socket') == '/dev/null'
    for name in ('apocalypi-state.service','apocalypi-zram.service'):
        path = root/'etc/systemd/system'/name
        assert stat.S_IMODE(path.stat().st_mode) == 0o644, path
        assert (root/'etc/systemd/system/multi-user.target.wants'/name).is_symlink(), name
    cfg = root/'usr/share/apocalypi/state/settings/retropie/all/retroarch.cfg'
    for key, value in [('savefile_directory','saves'), ('savestate_directory','savestates')]:
        matches = re.findall(r'^\s*'+key+r'\s*=\s*"([^"]+)"',cfg.read_text(),re.M)
        assert matches == ['/var/lib/apocalypi/'+value], (key,matches)
    for path in (root/'usr/share/apocalypi/state/settings/retropie').rglob('*.cfg'):
        if path != cfg:
            assert not re.search(r'^\s*(?:savefile_directory|savestate_directory)\s*=',path.read_text(),re.M), path
    listing = target('/usr/bin/lsinitramfs','/boot/'+initrd)
    selected_release = (root/'opt/apocalypi/build-info/kernel-release.txt').read_text().strip()
    assert selected_release in listing, 'Initramfs does not contain selected kernel modules'
    assert 'scripts/overlay' in listing and '/overlay.ko' in listing
    report = dict(passed=True, root_uuid=uuid, initramfs=initrd,
        checks=['base firmware/DTBs and selected board kernel','root partition identity','no root expansion',
                'KMS memory configuration','overlay initramfs/module','fstab protection/fallback',
                'service modes/enabling','essential state XML','unique persistent save paths'],
        hardware_acceptance='PENDING')
    (root/'opt/apocalypi/build-info/structure-preflight.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
