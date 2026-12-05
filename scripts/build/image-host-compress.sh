#!/bin/bash
# Large export I/O stays on native Linux storage; Windows performs the final copy.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$repo/build/storage/image-host.env"
[[ $EUID == 0 && ( $WORK == /var/tmp/apocalypi-image || $WORK == /var/tmp/apocalypi-build/* ) && -f "$IMAGE" ]]
name=$(basename -- "$IMAGE").xz
if [[ ${APOCALYPI_COMPRESS:-1} == 0 ]]; then
    python3 - "$IMAGE" "$repo/build/storage/prepared-export.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
p,out=map(Path,sys.argv[1:])
with p.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
out.write_text(json.dumps(dict(linux_path=str(p),name=p.name,bytes=p.stat().st_size,
    sha256=digest,decompressed_bytes=p.stat().st_size,xz_integrity='not-applicable'),indent=2)+'\n')
PY
    exit 0
fi
threads=${APOCALYPI_BUILD_JOBS:-2}
[[ $threads =~ ^[1-9][0-9]*$ ]] || { echo 'Compression jobs must be a positive integer' >&2; exit 1; }
xz -T"$threads" -1 -c "$IMAGE" > "$WORK/$name.part"
xz -T"$threads" -t "$WORK/$name.part"
mv -- "$WORK/$name.part" "$WORK/$name"
python3 - "$WORK/$name" "$repo/build/storage/prepared-export.json" "$IMAGE" <<'PY'
import hashlib, json, sys
from pathlib import Path
source, destination, image = map(Path, sys.argv[1:])
value = hashlib.sha256()
with source.open('rb') as stream:
    for chunk in iter(lambda: stream.read(8*1024*1024), b''):
        value.update(chunk)
record = dict(linux_path=str(source), name=source.name, bytes=source.stat().st_size,
              sha256=value.hexdigest(), decompressed_bytes=image.stat().st_size,
              xz_integrity='passed')
destination.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
PY
echo 'Linux archive verified.'
