#!/bin/bash
# Audit the final image read-only, including its initramfs UUID resolver.
set -euo pipefail
[[ $EUID == 0 && $# == 1 && -f $1 && $1 == /var/tmp/apocalypi-image/*.img ]]
temporary=$(mktemp -d /var/tmp/apocalypi-root-audit.XXXXXX)
loop=$(losetup --find --show --read-only --partscan "$1")
cleanup() {
    if mountpoint -q "$temporary/boot"; then umount "$temporary/boot"; fi
    losetup -d "$loop"
}
trap cleanup EXIT
mkdir "$temporary/boot"
mount -o ro "${loop}p1" "$temporary/boot"
uuid=$(blkid -s UUID -o value "${loop}p2")
grep -F "root=UUID=$uuid" "$temporary/boot/cmdline.txt"
initrd=$(awk '/^initramfs / {name=$2} END {print name}' "$temporary/boot/config.txt")
python3 - "$temporary/boot/$initrd" <<'PY'
import gzip
import lzma
from pathlib import Path
import sys
data = Path(sys.argv[1]).read_bytes()
files = {}
while data:
    data = data.lstrip(b'\0')
    if not data:
        break
    if data.startswith(b'\x1f\x8b'):
        data = gzip.decompress(data)
    elif data.startswith(b'\xfd7zXZ\0'):
        data = lzma.decompress(data)
    assert data[:6] in (b'070701', b'070702'), 'Unsupported initramfs encoding'
    size = int(data[54:62], 16)
    name_size = int(data[94:102], 16)
    name = data[110:110+name_size-1].decode()
    start = (110+name_size+3)//4*4
    files[name] = data[start:start+size]
    data = data[(start+size+3)//4*4:]
functions = [body for name,body in files.items() if name.endswith('scripts/functions')]
assert functions, 'Missing initramfs device resolver'
assert any(b'UUID=*' in body and b'blkid' in body
           for body in functions), 'Initramfs does not resolve filesystem UUIDs'
assert any(name.endswith('/blkid') for name in files), 'Missing initramfs blkid'
rules = [body for name,body in files.items() if name.endswith('persistent-storage.rules')]
assert any(b'disk/by-uuid/' in body for body in rules), 'Missing UUID device symlink rule'
print('Final image root UUID matches partition 2; initramfs UUID resolver and udev rules passed.')
PY
