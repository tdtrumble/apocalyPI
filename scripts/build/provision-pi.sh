#!/bin/bash
# Run on the target OS (Pi or correctly configured ARMv6 build environment), before imaging.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
user=${SUDO_USER:-}
if [[ $EUID -ne 0 || -z "$user" || "$user" == root ]]; then
    echo 'Run as the intended desktop user: sudo bash scripts/build/provision-pi.sh' >&2
    exit 1
fi
if [[ $(uname -m) != armv6l ]]; then
    echo 'This profile requires an ARMv6 Pi OS environment, not the Windows build host.' >&2
    exit 1
fi
source /etc/os-release
if [[ ${VERSION_CODENAME:-} != bullseye ]]; then
    echo 'Initial target: Raspberry Pi OS 32-bit Bullseye. Validate other releases separately.' >&2
    exit 1
fi
if [[ ! -f "$repo/image/emulation-sources.lock.json" ]]; then
    echo 'Collect sources with node scripts/collect/emulation-software.mjs first.' >&2
    exit 1
fi
home=$(getent passwd "$user" | cut -d: -f6)
setup="$repo/build/retropie-setup"
if [[ -e "$setup" && ${APOCALYPI_RESUME_BUILD:-0} != 1 ]]; then
    echo "Source build directory already exists: $setup. Use a fresh build directory, or explicitly resume a failed pre-finalization build with APOCALYPI_RESUME_BUILD=1." >&2
    exit 1
fi
python3 "$repo/scripts/prepare/launcher-catalog.py"
# Generate and validate selection before modifying the target OS.
python3 - "$repo" <<'PY'
import json, sys
from pathlib import Path
p = json.loads((Path(sys.argv[1]) / 'content/metadata/image-content-plan.json').read_text())
if p['missing'] or p['blocked_links']:
    raise SystemExit('Resolve missing or blocked content links before provisioning.')
PY
apt-get update
apt-get install -y --no-install-recommends \
    git ca-certificates curl dialog unzip xmlstarlet build-essential cmake pkg-config \
    python3 python3-tk python3-pygame python3-pil python3-pil.imagetk python3-pyudev libsdl2-2.0-0 \
    xserver-xorg xinit x11-xserver-utils xdotool matchbox-window-manager raspberrypi-ui-mods lxterminal \
    poppler-utils kiwix-tools navit pcmanfm
if [[ ! -e "$setup" ]]; then
    python3 "$repo/scripts/build/seed-emulation-sources.py" "$setup"
elif [[ ! -f "$setup/retropie_packages.sh" ]]; then
    echo 'Incomplete setup directory; cannot resume.' >&2
    exit 1
fi
jobs=${APOCALYPI_BUILD_JOBS:-1}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo 'APOCALYPI_BUILD_JOBS must be a positive integer' >&2; exit 1; }
export MAKEFLAGS=-j"$jobs"
export __makeflags=-j"$jobs"
cd "$setup"
# Dependencies can fetch additional packages. Runtime is offline after provisioning.
for module in retroarch emulationstation lr-gambatte lr-quicknes lr-genesis-plus-gx lr-beetle-pce-fast; do
    for action in depends build install configure; do
        bash ./retropie_packages.sh "$module" "$action"
    done
done
bash ./retropie_packages.sh runcommand
bash ./retropie_packages.sh joy2key
install -d /etc/emulationstation/themes/carbon
cp -a "$setup/apocalypi-theme-carbon/." /etc/emulationstation/themes/carbon/
# The overlay adds apocalyPI's system theme to the installed Carbon theme.
for directory in etc opt usr var; do
    if [[ -d "$repo/image/overlay/$directory" ]]; then
        cp -a "$repo/image/overlay/$directory" /
    fi
done
# Windows-backed source mounts may report 0777 for every file. Install system
# overlay files with normal ownership/modes instead of preserving those bits.
python3 - "$repo/image/overlay" <<'PY'
import os, sys
from pathlib import Path
overlay = Path(sys.argv[1])
for source in overlay.rglob('*'):
    relative = source.relative_to(overlay)
    if relative.parts[0] not in ('etc', 'opt', 'usr', 'var') or source.is_symlink():
        continue
    target = Path('/') / relative
    os.chown(target, 0, 0)
    if source.is_dir():
        target.chmod(0o755)
    elif source.is_file():
        with source.open('rb') as stream:
            executable = stream.read(2) == b'#!'
        target.chmod(0o755 if executable else 0o644)
PY
chmod 755 /usr/local/bin/apocalypi-*
python3 "$repo/scripts/prepare/launcher-catalog.py" --stage-content /
python3 "$repo/scripts/build/configure-session.py" "$user"
python3 "$repo/scripts/prepare/roms.py" --target "$home/RetroPie/roms"
usermod -a -G video,audio,input,render "$user"
chown -R "$user:$(id -gn "$user")" "$home/RetroPie" "$home/.emulationstation" "$home/Desktop"
chown -R "$user:$(id -gn "$user")" /opt/retropie/configs
chown "$user:$(id -gn "$user")" "$home/.bash_profile"
systemctl set-default multi-user.target
systemctl enable getty@tty1.service
systemctl daemon-reload
install -d /opt/apocalypi/build-info
cp "$repo/image/emulation-sources.lock.json" /opt/apocalypi/build-info/
python3 - "$setup" <<'PY'
from pathlib import Path
import shutil, sys
setup = Path(sys.argv[1])
sources = {'retropie-setup': setup, 'es-theme-carbon': setup / 'apocalypi-theme-carbon'}
sources.update({p.name: p for p in (setup / 'tmp/build').iterdir() if p.is_dir()})
for name, source in sources.items():
    for relative in ('COPYING', 'COPYING.md', 'LICENSE', 'LICENSE.md', 'LICENSE.txt', 'COPYRIGHT.md', 'src/copyright.h'):
        path = source / relative
        if path.is_file():
            target = Path('/opt/apocalypi/build-info/licenses') / name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
PY
dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /opt/apocalypi/build-info/packages.tsv
python3 "$repo/scripts/verify/pi-runtime.py"
echo 'Provisioned. Reboot, configure the controller in ES, then complete docs/emulationstation.md hardware checks before imaging.'
