#!/bin/bash
# Install the official ARMv6 Kiwix reader; Bullseye's reader rejects newer ZIMs.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$repo/build/storage/image-host.env"
[[ $EUID == 0 && ( $WORK == /var/tmp/apocalypi-image || $WORK == /var/tmp/apocalypi-build/* ) ]] || exit 1
directory="$repo/downloads/software/kiwix"
mkdir -p "$directory" "$WORK/kiwix"
file=kiwix-tools_linux-armv6-3.8.2.tar.gz
base=https://download.kiwix.org/release/kiwix-tools
curl -fL --retry 3 -o "$directory/$file.md5" "$base/$file.md5"
if ! (cd "$directory" && md5sum -c "$file.md5"); then
    curl -fL --retry 3 -o "$directory/$file.part" "$base/$file"
    mv -- "$directory/$file.part" "$directory/$file"
    (cd "$directory" && md5sum -c "$file.md5")
fi
python3 - "$directory" "$file" "$WORK/kiwix" <<'PY'
import hashlib, json, subprocess, sys, tarfile
from pathlib import Path
directory, filename, destination = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
archive = directory/filename
checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
lock = directory/'kiwix-binary.lock.json'
if lock.exists():
    assert json.loads(lock.read_text())['sha256'] == checksum, 'Pinned Kiwix archive changed'
record = dict(version='3.8.2', upstream_target='ARMv6',
    url='https://download.kiwix.org/release/kiwix-tools/'+filename,
    publisher_checksum_url='https://download.kiwix.org/release/kiwix-tools/'+filename+'.md5',
    publisher_checksum=archive.with_suffix(archive.suffix+'.md5').read_text().strip(),
    bytes=archive.stat().st_size, sha256=checksum)
with tarfile.open(archive) as source:
    source.extractall(destination, filter='data')
binary = next(destination.rglob('kiwix-serve'))
record['elf_attributes'] = subprocess.check_output(['readelf','-A',str(binary)],text=True)
record['validation_note'] = 'Official ARMv6 release has merged ELF v7 attributes; validate actual page/search execution with QEMU_CPU=arm1176 and on the physical Pi.'
lock.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
PY
binary=$(find "$WORK/kiwix" -type f -name kiwix-serve | head -1)
[[ -n $binary ]]
readelf -A "$binary" | head -15
mkdir -p "$WORK/root/opt/kiwix/3.8.2" "$WORK/root/opt/apocalypi/build-info/licenses/kiwix"
cp -a "$(dirname "$binary")/." "$WORK/root/opt/kiwix/3.8.2/"
for name in kiwix-serve kiwix-manage kiwix-search; do
    if [[ -f "$WORK/root/opt/kiwix/3.8.2/$name" ]]; then
        ln -sfn "/opt/kiwix/3.8.2/$name" "$WORK/root/usr/local/bin/$name"
    fi
done
cp "$directory/kiwix-binary.lock.json" "$WORK/root/opt/apocalypi/build-info/"
find "$WORK/root/opt/kiwix/3.8.2" -maxdepth 1 -type f \( -iname '*license*' -o -iname '*copying*' \) -exec cp -t "$WORK/root/opt/apocalypi/build-info/licenses/kiwix" -- {} +
QEMU_CPU=arm1176 chroot "$WORK/root" /usr/local/bin/kiwix-serve --version
