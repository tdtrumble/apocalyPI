#!/bin/bash
# Linux host regression: real tmpfs/bind mounts inside a private mount namespace.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
if [[ ${1:-} != isolated ]]; then exec unshare --mount "$0" isolated; fi
mount --make-rprivate /
fixture=$(mktemp -d)
cleanup() {
    mountpoint -q "$fixture/state" && umount "$fixture/state" || true
    mountpoint -q "$fixture/state" && umount "$fixture/state" || true
    mountpoint -q "$fixture/data" && umount "$fixture/data" || true
    rm -rf -- "$fixture"
}
trap cleanup EXIT
mkdir -p "$fixture/data" "$fixture/seed/settings/emulationstation" "$fixture/seed/settings/retropie/all"
printf 'APOCALYPI_UID=1000\nAPOCALYPI_GID=1000\n' > "$fixture/storage.conf"
printf '<systemList/>' > "$fixture/seed/settings/emulationstation/es_systems.cfg"
printf '<bool name="ShowExit" value="true"/>' > "$fixture/seed/settings/emulationstation/es_settings.cfg"
printf 'input_enable_hotkey = "nul"\n' > "$fixture/seed/settings/retropie/all/retroarch.cfg"
python3 - "$repo" "$fixture" <<'PY'
from pathlib import Path
import sys
repo,fixture=map(Path,sys.argv[1:])
text=(repo/'image/overlay/usr/local/bin/apocalypi-state').read_text()
for a,b in [('/etc/apocalypi-storage.conf',str(fixture/'storage.conf')),
    ('/usr/share/apocalypi/state',str(fixture/'seed')),
    ('/var/lib/apocalypi',str(fixture/'state')),
    ('/run/apocalypi-storage-mode',str(fixture/'mode')),
    ('/usr/local/bin/apocalypi-check-state','python3 '+str(repo/'image/overlay/usr/local/bin/apocalypi-check-state')),
    ('/data',str(fixture/'data'))]:text=text.replace(a,b)
(fixture/'state.sh').write_text(text)
PY
mount -t tmpfs tmpfs "$fixture/data"
bash "$fixture/state.sh"
[[ $(cat "$fixture/mode") == persistent ]]
es=$fixture/data/apocalypi/settings/emulationstation/es_input.cfg
printf '<inputList><inputConfig type="joystick" deviceName="Rii GP100"><input name="select" type="button" id="8" value="1"/><input name="hotkeyenable" type="button" id="8" value="1"/></inputConfig></inputList>' > "$es"
joy=$fixture/data/apocalypi/settings/retropie/all/retroarch/autoconfig
mkdir -p "$joy" "$fixture/data/apocalypi/settings/desktop/standalone"
printf 'input_enable_hotkey_btn = "8"\n' > "$joy/Rii.cfg"
printf 'custom standalone mapping\n' > "$fixture/data/apocalypi/settings/desktop/standalone/controller.cfg"
before=$(find "$fixture/data/apocalypi/settings" -type f -exec sha256sum {} + | sort)
# Simulate two cold boots: discard runtime mounts and status, retaining data.
for boot in 1 2; do
    umount "$fixture/state"; umount "$fixture/state"; rm "$fixture/mode"
    bash "$fixture/state.sh"
    [[ $(cat "$fixture/mode") == persistent ]]
    [[ $(find "$fixture/data/apocalypi/settings" -type f -exec sha256sum {} + | sort) == "$before" ]]
done
# Missing data falls back to RAM without touching the retained configuration.
umount "$fixture/state"; umount "$fixture/state"; rm "$fixture/mode"
umount "$fixture/data"
bash "$fixture/state.sh"
[[ $(cat "$fixture/mode") == temporary ]]
[[ -s $fixture/state/settings/retropie/all/retroarch.cfg ]]
echo 'PASS: first initialization, two persistent boots, mappings unchanged, missing-data RAM fallback'
