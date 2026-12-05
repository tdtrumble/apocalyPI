#!/bin/bash
# Build-host prerequisites and checksum-verified base download. No physical disks.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$repo/downloads/os"
base=https://downloads.raspberrypi.com/raspios_lite_armhf/images/raspios_lite_armhf-2023-05-03
file=2023-05-03-raspios-bullseye-armhf-lite.img.xz
curl -fL --retry 3 -o "$file.sha256" "$base/$file.sha256"
if ! sha256sum -c "$file.sha256"; then
    curl -fL --retry 3 -o "$file.part" "$base/$file"
    mv -- "$file.part" "$file"
    sha256sum -c "$file.sha256"
fi
