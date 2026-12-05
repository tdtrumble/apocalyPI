#!/bin/bash
# Export a finalized testing image, verifying compressed data before publication.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$repo/build/storage/image-host.env"
[[ $EUID == 0 && ( $WORK == /var/tmp/apocalypi-image || $WORK == /var/tmp/apocalypi-build/* ) ]] || exit 1
[[ $(losetup -n -O BACK-FILE "$IMAGE_LOOP") == "$IMAGE" ]] || exit 1
target="$WORK/root"
out="$repo/output/images"
name=$(basename -- "$IMAGE").xz
[[ -f "$target/etc/apocalypi-storage.conf" ]] || exit 1
grep -q boot=overlay "$target/boot/cmdline.txt"
python3 - "$target" <<'PY'
import json, sys
from pathlib import Path
assert json.loads((Path(sys.argv[1])/'opt/apocalypi/build-info/structure-preflight.json').read_text())['passed']
PY
exec > >(tee "$repo/build/logs/image-export.log") 2>&1
rsync -a "$target/opt/apocalypi/build-info/" "$out/build-records/"
rsync -a "$target/opt/apocalypi/build-info/licenses/" "$out/licenses/"
cp "$repo/docs/write-sd-card-windows.md" "$out/WRITE-SD-CARD-WINDOWS.md"
python3 "$repo/scripts/verify/image-files.py" "$target" --output "$out/content-manifest.json"
cp "$repo/image/emulation-sources.lock.json" "$out/build-records/"
python3 - "$repo" "$target" "$IMAGE" <<'PY'
import hashlib, json, os, shutil, sys
from pathlib import Path
repo, target, image = map(Path, sys.argv[1:])
profile = json.loads((repo/'image/profiles/pi1b.json').read_text())
names = ['scripts/build/image-host-init.sh', 'scripts/build/image-target-provision.sh',
         'scripts/build/provision-pi.sh', 'scripts/build/finalize-storage.py',
         'scripts/build/image-host-kiwix.sh', 'scripts/build/image-reader-netns.sh',
         'scripts/build/image-host-finalize.sh', 'scripts/build/image-host-export.sh',
         'scripts/verify/image-files.py', 'scripts/verify/image-readers.py',
         'scripts/verify/image-structure.py', 'image/overlay/opt/apocalypi/launcher.py',
         'image/profiles/pi1b.json', 'image/emulation-sources.lock.json',
         'image/hardware.json', 'scripts/build/configure-hardware.py',
         'image/overlay/usr/local/bin/apocalypi-display']
info = dict(release_id=image.stem.removeprefix('apocalypi-'), status='hardware-testing-required',
    base_os=profile['base_os'], image_bytes=image.stat().st_size,
    sd_card_capacity_bytes=int(os.environ.get('APOCALYPI_SD_CARD_BYTES', '0')) or None,
    kernel_release=(target/'opt/apocalypi/build-info/kernel-release.txt').read_text().strip(),
    boot_files_sha256={path.name:hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (target/'boot').iterdir() if path.is_file()
        and (path.name in ('config.txt','cmdline.txt','kernel.img','kernel7.img','kernel7l.img','start.elf','bootcode.bin') or path.name.endswith('-overlay'))},
    partitions=json.loads((repo/'build/storage/image-current/partitions.json').read_text()),
    filesystem_bytes={label:dict(zip(('total','used','free'),shutil.disk_usage(target/path)))
        for label,path in [('APOROOT','.'),('APOLIB','opt/apocalypi/content'),('APODATA','data')]},
    profile=profile, build_host='Ubuntu 24.04 WSL2 x86_64; QEMU ARM1176 user emulation',
    hardware=json.loads((target/'etc/apocalypi/hardware.json').read_text()),
    graphics='Bullseye vc4 KMS/Mesa; board-specific CMA and display policy; physical display tests pending',
    account=dict(user='pi', local_autologin=True, password_locked=True, local_sudo='NOPASSWD', ssh_enabled=False),
    input_sha256={name:hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in names},
    staged_build_script_sha256={name:hashlib.sha256((target.parent/'repo'/name).read_bytes()).hexdigest()
        for name in names if name.startswith('scripts/') and (target.parent/'repo'/name).is_file()},
    runtime_preflight=json.loads((target/'opt/apocalypi/build-info/runtime-preflight.json').read_text()),
    reader_preflight=json.loads((target/'opt/apocalypi/build-info/reader-preflight.json').read_text()),
    structure_preflight=json.loads((target/'opt/apocalypi/build-info/structure-preflight.json').read_text()),
    kiwix_override=json.loads((target/'opt/apocalypi/build-info/kiwix-binary.lock.json').read_text()),
    hardware_acceptance='PENDING: Pi boot, controller, graphics transitions, sound, persistence, missing-partition/recovery and 256 MB memory tests')
(repo/'output/images/build-info.json').write_text(json.dumps(info,indent=2)+'\n')
PY
sync
python3 - "$target" <<'PY'
import os, signal, sys, time
from pathlib import Path
target = sys.argv[1]
agents = []
for process in Path('/proc').iterdir():
    if not process.name.isdigit():
        continue
    try:
        if os.readlink(process/'root').rstrip('/') != target:
            continue
        arguments = (process/'cmdline').read_bytes().split(b'\0')
        if not any(Path(arg.decode()).name in ('gpg-agent','dirmngr') for arg in arguments if arg):
            raise RuntimeError('Unexpected live image process: '+process.name)
        agents.append(process)
        os.kill(int(process.name), signal.SIGTERM)
    except (FileNotFoundError, PermissionError):
        pass
for attempt in range(50):
    remaining = []
    for process in agents:
        try:
            if os.readlink(process/'root').rstrip('/') == target:
                remaining.append(process)
        except FileNotFoundError:
            pass
    if not remaining:
        break
    time.sleep(.1)
else:
    raise RuntimeError('Build-image signing agents did not exit')
PY
for mount in "$target/project" "$target/sys" "$target/dev"; do
    if mountpoint -q "$mount"; then umount -R "$mount"; fi
done
if mountpoint -q "$target/proc"; then umount "$target/proc"; fi
if mountpoint -q "$WORK/repo/content"; then umount "$WORK/repo/content"; fi
for mount in "$target/opt/apocalypi/content" "$target/data" "$target/boot" "$target"; do
    if mountpoint -q "$mount"; then umount "$mount"; fi
done
python3 - "$IMAGE_LOOP" <<'PY'
import os, sys
for number in (1,2,3,6):
    handle = os.open(sys.argv[1]+'p'+str(number), os.O_RDWR | os.O_EXCL)
    os.close(handle)
PY
for number in 2 3 6; do
    # Recover a pending journal offline before requiring a clean read-only
    # check. Exit 1 means a correction was made; larger statuses are failures.
    status=0
    e2fsck -p "${IMAGE_LOOP}p$number" || status=$?
    [[ $status -le 1 ]]
    e2fsck -fn "${IMAGE_LOOP}p$number"
done
status=0
fsck.fat -a "${IMAGE_LOOP}p1" || status=$?
[[ $status -le 1 ]]
fsck.fat -n "${IMAGE_LOOP}p1"
sfdisk --verify "$IMAGE"
losetup -d "$IMAGE_LOOP"
bash "$repo/scripts/build/image-host-compress.sh"
