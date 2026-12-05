#!/bin/bash
# Assemble only a new regular image file; never accepts a physical target disk.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run as root inside Linux/WSL.' >&2; exit 1; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=${APOCALYPI_WORK:-/var/tmp/apocalypi-image}
image="$work/${APOCALYPI_IMAGE_NAME:-apocalypi-pi1b-2026-11-27-52gb-testing.img}"
[[ ! -e "$work" && ! -e "$image" ]] || { echo 'Existing image/workspace; inspect before resuming.' >&2; exit 1; }
mkdir -p "$work"/{root,base,repo} "$repo/build/storage"
exec > >(tee "$repo/build/logs/image-host-init.log") 2>&1
cd "$repo/downloads/os"
sha256sum -c 2023-05-03-raspios-bullseye-armhf-lite.img.xz.sha256
xz -dc 2023-05-03-raspios-bullseye-armhf-lite.img.xz > "$work/base.img"
# Use the profile's decimal-byte image target; data gets the remainder.
image_bytes=${APOCALYPI_IMAGE_BYTES:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["storage"]["image_bytes"])' "$repo/image/profiles/pi1b.json")}
python3 "$repo/scripts/build/storage-layout.py" --card-bytes "$image_bytes" --library-bytes "${APOCALYPI_LIBRARY_BYTES:-40000000000}" --output "$repo/build/storage/image-current"
truncate -s "$image_bytes" "$image"
sfdisk "$image" < "$repo/build/storage/image-current/partitions.sfdisk"
base_loop=$(losetup --find --show --partscan --read-only "$work/base.img")
image_loop=$(losetup --find --show --partscan "$image")
printf 'BASE_LOOP=%q\nIMAGE_LOOP=%q\nIMAGE=%q\nWORK=%q\nREPO=%q\n' "$base_loop" "$image_loop" "$image" "$work" "$repo" > "$repo/build/storage/image-host.env"
mkfs.vfat -F 32 -n APOBOOT "${image_loop}p1"
mkfs.ext4 -F -L APOROOT "${image_loop}p2"
mkfs.ext4 -F -m 0 -L APOLIB "${image_loop}p3"
mkswap -L APOSWAP "${image_loop}p5"
mkfs.ext4 -F -m 0 -L APODATA "${image_loop}p6"
mount -o ro "${base_loop}p2" "$work/base"
mount "${image_loop}p2" "$work/root"
rsync -aHAX --numeric-ids "$work/base/" "$work/root/"
mount -o ro "${base_loop}p1" "$work/base/boot"
mount "${image_loop}p1" "$work/root/boot"
rsync -rt "$work/base/boot/" "$work/root/boot/"
mkdir -p "$work/root/opt/apocalypi/content" "$work/root/data"
mount "${image_loop}p3" "$work/root/opt/apocalypi/content"
mount "${image_loop}p6" "$work/root/data"
umount "$work/base/boot" "$work/base"
losetup -d "$base_loop"
# Small source inputs live on Linux ext4; bulk content stays on the Windows host.
for directory in scripts catalog image; do
    rsync -a "$repo/$directory/" "$work/repo/$directory/"
done
# Windows checkouts can contain CRLF scripts. Normalize the staged copy before
# bash or the kernel executes it, including executable overlay helpers.
python3 - "$work/repo" <<'PY'
from pathlib import Path
import sys
repo = Path(sys.argv[1])
for directory in (repo/'scripts', repo/'image/overlay'):
    for path in directory.rglob('*'):
        if not path.is_file() or path.is_symlink():
            continue
        with path.open('rb') as stream:
            executable = stream.read(2) == b'#!'
        if executable or path.suffix == '.sh':
            data = path.read_bytes()
            if b'\r\n' in data:
                path.write_bytes(data.replace(b'\r\n', b'\n'))
PY
mkdir -p "$work/repo/downloads/software" "$work/repo/content" "$work/repo/build"
rsync -a "$repo/downloads/software/emulation/" "$work/repo/downloads/software/emulation/"
mount --bind "$repo/content" "$work/repo/content"
mkdir -p "$work/root/project"
mount --rbind "$work/repo" "$work/root/project"
mount --make-rslave "$work/root/project"
mount -t proc proc "$work/root/proc"
mount --rbind /dev "$work/root/dev"
mount --make-rslave "$work/root/dev"
mount --rbind /sys "$work/root/sys"
mount --make-rslave "$work/root/sys"
cp /usr/bin/qemu-arm-static "$work/root/usr/bin/"
if ! mountpoint -q /proc/sys/fs/binfmt_misc; then
    mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
fi
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-arm ]]; then
    cat /usr/lib/binfmt.d/qemu-arm.conf > /proc/sys/fs/binfmt_misc/register
fi
cp -L /etc/resolv.conf "$work/root/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$work/root/usr/sbin/policy-rc.d"
chmod 755 "$work/root/usr/sbin/policy-rc.d"
QEMU_CPU=arm1176 chroot "$work/root" /bin/uname -m
echo 'Image mounted and ready for ARM provisioning.'
