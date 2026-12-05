#!/usr/bin/env python3
"""Finalize storage on a provisioned, partitioned Pi. Run before enabling root overlay."""
import argparse
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import tempfile


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def main(username, offline_kernel=None):
    if os.geteuid() != 0 or run('uname', '-m') != 'armv6l':
        raise SystemExit('Run as root on the prepared ARMv6 target, never on the host.')
    account = pwd.getpwnam(username)
    if offline_kernel and (not re.fullmatch(r'[A-Za-z0-9.+_-]+', offline_kernel)
                           or not (Path('/lib/modules') / offline_kernel).is_dir()):
        raise SystemExit('Offline kernel must name an installed target kernel module directory')
    home = Path(account.pw_dir)
    marker = Path('/etc/apocalypi-storage.conf')
    if marker.exists():
        raise SystemExit('Already finalized; use a fresh staging image.')
    # Require separate, correctly labeled filesystems before touching configuration.
    specs = [('/boot', 'APOBOOT', 'vfat'), ('/', 'APOROOT', 'ext4'),
             ('/opt/apocalypi/content', 'APOLIB', 'ext4'), ('/data', 'APODATA', 'ext4')]
    uuids = {}
    for mount, label, kind in specs:
        if run('findmnt', '-n', '-o', 'TARGET', '--target', mount) != mount:
            raise SystemExit(f'{mount} must be its own mounted partition')
        device = run('findmnt', '-n', '-o', 'SOURCE', '--target', mount)
        if run('blkid', '-s', 'LABEL', '-o', 'value', device) != label or run('blkid', '-s', 'TYPE', '-o', 'value', device) != kind:
            raise SystemExit(f'{mount}: expected {label} / {kind}')
        uuids[label] = run('blkid', '-s', 'UUID', '-o', 'value', device)
    swap = run('blkid', '-L', 'APOSWAP')
    if run('blkid', '-s', 'TYPE', '-o', 'value', swap) != 'swap':
        raise SystemExit('Expected dedicated APOSWAP partition')
    uuids['APOSWAP'] = run('blkid', '-s', 'UUID', '-o', 'value', swap)
    if 'has_journal' not in run('tune2fs', '-l', run('findmnt', '-n', '-o', 'SOURCE', '/data')):
        raise SystemExit('Writable ext4 must have a journal')
    sources = [(home / '.emulationstation', 'emulationstation'),
               (home / '.config', 'desktop'), (home / '.local', 'local'),
               (Path('/opt/retropie/configs'), 'retropie')]
    es = home / '.emulationstation'
    retropie_es = Path('/opt/retropie/configs/all/emulationstation')
    # Stock RetroPie aliases the user's ES directory into its global configs.
    # Preserve one writable ES directory instead of seeding divergent copies.
    es_alias = (es.is_symlink() and not retropie_es.is_symlink()
                and retropie_es.is_dir() and es.resolve() == retropie_es.resolve())
    for source, name in sources:
        if (source.is_symlink() and not (source == es and es_alias)) or (Path('/usr/share/apocalypi/state/settings') / name).exists():
            raise SystemExit(f'Unexpected prior settings state: {source}')
    # RetroPie places large, immutable assets beside mutable configuration.
    # Keep those disk-backed on root rather than copying them into every
    # persistent seed or the 24 MiB degraded-mode RAM filesystem.
    resources = []
    for name in ('assets', 'shaders', 'cores', 'overlay'):
        source = Path('/opt/retropie/configs/all/retroarch') / name
        destination = Path('/usr/share/apocalypi/retroarch') / name
        if source.is_dir() and not source.is_symlink():
            if destination.exists() or destination.is_symlink():
                raise SystemExit(f'Unexpected prior runtime assets: {destination}')
            resources.append((source, destination))
    for source, destination in resources:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        source.symlink_to(destination, target_is_directory=True)
    seed_bytes = sum(p.stat().st_size for source, _ in sources if source.exists()
                     for p in source.rglob('*') if p.is_file() and not p.is_symlink())
    if seed_bytes > 12 * 1024 * 1024:
        raise SystemExit('Essential settings seed exceeds 12 MiB; remove caches/large files before finalizing')
    user_files = home / 'User Files'
    if user_files.exists() or user_files.is_symlink():
        raise SystemExit('User Files already exists; reconcile before finalizing')
    roms = home / 'RetroPie/roms'
    dest = Path('/opt/apocalypi/content/roms')
    if dest.exists() or not roms.is_dir() or roms.is_symlink():
        raise SystemExit('ROM destination exists or source is invalid; reconcile before finalizing')
    rom_bytes = sum(p.stat().st_size for p in roms.rglob('*') if p.is_file())
    if shutil.disk_usage(dest.parent).free < rom_bytes + 1_000_000_000:
        raise SystemExit('Library must retain 1 GB free after staging ROMs')
    seed = Path('/usr/share/apocalypi/state/settings')
    seed.mkdir(parents=True, exist_ok=True)
    if es_alias:
        es.unlink()
        shutil.move(str(retropie_es), str(es))
        retropie_es.symlink_to('/var/lib/apocalypi/settings/emulationstation', target_is_directory=True)
    # Freeze ROMs with the library. Retain relative paths used by ES.
    shutil.copytree(roms, dest)
    shutil.rmtree(roms)
    roms.symlink_to(dest, target_is_directory=True)
    for source, name in sources:
        if source.exists():
            shutil.copytree(source, seed / name, symlinks=True)
            shutil.rmtree(source)
        else:
            (seed / name).mkdir()
        source.symlink_to(Path('/var/lib/apocalypi/settings') / name, target_is_directory=True)
    cfg = seed / 'retropie/all/retroarch.cfg'
    cfg.parent.mkdir(parents=True, exist_ok=True)
    # RetroArch keeps the first parsed assignment. Remove older active values
    # (including per-system defaults) before setting the shared save locations.
    for path in (seed / 'retropie').rglob('*.cfg'):
        text = path.read_text()
        updated = re.sub(r'^\s*(?:savefile_directory|savestate_directory)\s*=.*(?:\n|$)', '', text, flags=re.M)
        if updated != text:
            path.write_text(updated)
    cfg.write_text('savefile_directory = "/var/lib/apocalypi/saves"\n'
                   'savestate_directory = "/var/lib/apocalypi/savestates"\n' + cfg.read_text())
    # Seed controller paths once, before persistent state is initialized.
    # The entire RetroPie tree (including standalone emulator configs) and
    # ~/.config are linked above; startup must never regenerate mappings.
    defaults = {
        'joypad_autoconfig_dir': '/opt/retropie/configs/all/retroarch/autoconfig',
        'input_autodetect_enable': 'true',
        'input_joypad_driver': 'udev',
        'input_enable_hotkey': 'nul',
        'input_exit_emulator': 'escape',
        'input_menu_toggle': 'f1',
        'input_hotkey_device_merge': 'false',
    }
    text = cfg.read_text()
    for key, value in defaults.items():
        if not re.search(r'^\s*' + key + r'\s*=', text, re.M):
            text = f'{key} = "{value}"\n' + text
    cfg.write_text(text)
    autoconfig = cfg.parent / 'retroarch/autoconfig'
    autoconfig.mkdir(parents=True, exist_ok=True)
    # The supplied pad is already mapped in ES before its input wizard runs.
    # Seed its game profile independently of the wizard's RetroPie hook.
    gamepad = Path('/usr/share/apocalypi/USB Gamepad.cfg')
    if not (autoconfig / gamepad.name).exists():
        shutil.copy2(gamepad, autoconfig)
    user_files.symlink_to('/var/lib/apocalypi/User Files', target_is_directory=True)
    marker.write_text(f'APOCALYPI_UID={account.pw_uid}\nAPOCALYPI_GID={account.pw_gid}\n')
    fstab = Path('/etc/fstab')
    shutil.copy2(fstab, '/etc/fstab.pre-apocalypi')
    text = '# Generated by apocalyPI finalize-storage.py; UUIDs are image-specific.\nproc /proc proc defaults 0 0\n'
    for label, mount, kind, options, check in [
        ('APOBOOT', '/boot', 'vfat', 'ro,noatime', 0),
        # The initramfs mounts the ext4 lower read-only. Keep the visible
        # overlay writable so systemd-remount-fs does not freeze its RAM upper.
        ('APOROOT', '/', 'ext4', 'rw,noatime', 1),
        ('APOLIB', '/opt/apocalypi/content', 'ext4', 'ro,noload,noatime', 0),
        ('APODATA', '/data', 'ext4', 'rw,noatime,nosuid,nodev,errors=remount-ro,nofail,x-systemd.device-timeout=30s,x-systemd.mount-timeout=30s', 2),
        ('APOSWAP', 'none', 'swap', 'sw,pri=10,nofail,x-systemd.device-timeout=30s', 0)]:
        text += f'UUID={uuids[label]} {mount} {kind} {options} 0 {check}\n'
    text += 'tmpfs /tmp tmpfs nosuid,nodev,mode=1777,size=24m 0 0\ntmpfs /var/tmp tmpfs nosuid,nodev,mode=1777,size=8m 0 0\ntmpfs /var/log tmpfs nosuid,nodev,size=8m 0 0\ntmpfs /var/cache tmpfs nosuid,nodev,size=8m 0 0\n'
    fstab.write_text(text)
    journal = Path('/etc/systemd/journald.conf.d/apocalypi.conf')
    journal.parent.mkdir(parents=True, exist_ok=True)
    journal.write_text('[Journal]\nStorage=volatile\nRuntimeMaxUse=4M\nForwardToSyslog=no\n')
    for service in ('dphys-swapfile', 'apt-daily.timer', 'apt-daily-upgrade.timer', 'rsyslog', 'avahi-daemon', 'avahi-daemon.socket', 'triggerhappy.service', 'triggerhappy.socket'):
        subprocess.run(['systemctl', 'disable', *([] if offline_kernel else ['--now']), service], check=False)
        subprocess.run(['systemctl', 'mask', service], check=False)
    active_swaps = Path('/proc/swaps').read_text().splitlines()[1:]
    if not offline_kernel and any(line.split()[1] == 'file' for line in active_swaps):
        raise SystemExit('A swap file is still active; disable it before retrying from a fresh staging image')
    Path('/var/swap').unlink(missing_ok=True)  # disabled distro-generated swap file
    for script in ('apocalypi-state', 'apocalypi-zram', 'apocalypi-check-state'):
        Path('/usr/local/bin', script).chmod(0o755)
    subprocess.run(['systemctl', 'enable', 'apocalypi-state.service', 'apocalypi-zram.service'], check=True)
    if not offline_kernel:
        subprocess.run(['systemctl', 'daemon-reload'], check=True)
        subprocess.run(['systemctl', 'start', 'apocalypi-state.service'], check=True)
    # Use the distro's kernel/initramfs integration; do not invent a late root remount.
    if offline_kernel:
        # raspi-config uses uname -r to select its initramfs. In a chroot that
        # would report the build host kernel; use the explicit installed Pi
        # kernel only for this invocation, retaining the distro overlay code.
        with tempfile.TemporaryDirectory(prefix='apocalypi-kernel-') as temporary:
            uname = Path(temporary) / 'uname'
            uname.write_text('#!/bin/sh\nif [ "$1" = "-r" ]; then\n'
                             f"  printf '%s\\n' '{offline_kernel}'\n"
                             'else\n  exec /usr/bin/uname "$@"\nfi\n')
            uname.chmod(0o755)
            environment = dict(os.environ, PATH=temporary + ':' + os.environ['PATH'])
            subprocess.run(['raspi-config', 'nonint', 'do_overlayfs', '0'], check=True, env=environment)
    else:
        subprocess.run(['raspi-config', 'nonint', 'do_overlayfs', '0'], check=True)
    cmdline = Path('/boot/cmdline.txt').read_text()
    if 'boot=overlay' not in cmdline:
        raise SystemExit('Overlay configuration was not installed; do not release this image')
    print('Overlay configured. Cleanly reboot, then run verify/storage-runtime.py and hardware failure tests.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('username')
    parser.add_argument('--offline-kernel', help='Installed Pi kernel release when finalizing in an ARM image chroot; services start at boot')
    args = parser.parse_args()
    main(args.username, args.offline_kernel)
