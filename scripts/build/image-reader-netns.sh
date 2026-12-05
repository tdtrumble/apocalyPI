#!/bin/bash
# Run inside `unshare --net` so the host's extra loopback/DNS address cannot
# confuse Kiwix's one-address-per-interface validation. No LAN is exposed.
set -euo pipefail
ip link set lo up
export QEMU_CPU=arm1176
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$repo/build/storage/image-host.env"
chroot "$WORK/root" python3 /project/scripts/verify/image-readers.py
