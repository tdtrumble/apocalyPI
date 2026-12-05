#!/bin/bash
# Finish a successful image-host-init/provision run. Only saved virtual devices.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source "$repo/build/storage/image-host.env"
[[ $EUID == 0 && ( $WORK == /var/tmp/apocalypi-image || $WORK == /var/tmp/apocalypi-build/* ) ]] || exit 1
[[ $(losetup -n -O BACK-FILE "$IMAGE_LOOP") == "$IMAGE" ]] || exit 1
target="$WORK/root"
exec > >(tee "$repo/build/logs/image-finalize.log") 2>&1
python3 - "$target" <<'PY'
import json, sys
from pathlib import Path
report = json.loads((Path(sys.argv[1])/'opt/apocalypi/build-info/runtime-preflight.json').read_text())
assert report['passed'], report
PY
export QEMU_CPU=arm1176
if [[ ! -f "$target/opt/apocalypi/build-info/kiwix-binary.lock.json" ]]; then
    bash "$repo/scripts/build/image-host-kiwix.sh"
fi
cp "$repo/scripts/verify/image-readers.py" "$WORK/repo/scripts/verify/"
if [[ ${APOCALYPI_READERS_ALREADY_CHECKED:-0} == 1 ]]; then
    python3 - "$target" <<'PY'
import json, sys
from pathlib import Path
report = json.loads((Path(sys.argv[1])/'opt/apocalypi/build-info/reader-preflight.json').read_text())
assert report['passed'] and len(report['zim_archives']) == 13, report
PY
else
    unshare --net bash "$repo/scripts/build/image-reader-netns.sh"
fi
chroot "$target" apt-get install -y --no-install-recommends initramfs-tools
cp "$repo/scripts/build/finalize-storage.py" "$WORK/repo/scripts/build/"
python3 - "$target" <<'PY'
import json, shutil, subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
records = []
for metadata in (root/'opt/retropie').rglob('.git'):
    if not metadata.is_dir():
        continue
    repository = metadata.parent
    command = ['git', '-c', 'safe.directory='+str(repository), '-C', str(repository)]
    records.append(dict(path='/'+repository.relative_to(root).as_posix(),
        commit=subprocess.check_output(command+['rev-parse','HEAD'],text=True).strip(),
        remote=subprocess.check_output(command+['config','--get','remote.origin.url'],text=True).strip()))
    shutil.rmtree(metadata)
(root/'opt/apocalypi/build-info/supplemental-git-inputs.json').write_text(json.dumps(records,indent=2)+'\n')
PY
# Select the board's kernel AND matching modules before generating its initramfs.
kernel=$(python3 "$repo/scripts/build/configure-hardware.py" "$target" "${APOCALYPI_PI:-pi1}")
[[ -n $kernel ]]
printf '%s\n' "$kernel" > "$target/opt/apocalypi/build-info/kernel-release.txt"
# Match the Bullseye KMS path selected during provisioning. Keep the stock
# vc4-kms-v3d overlay; display/VT transitions still require the physical Pi.
grep -q '^dtoverlay=vc4-kms-v3d' "$target/boot/config.txt"
root_uuid=$(blkid -s UUID -o value "${IMAGE_LOOP}p2")
sed -i -E "s/root=[^ ]+/root=UUID=$root_uuid/; s@ ?init=/usr/lib/raspi-config/init_resize.sh@@g; s@ ?init=/usr/lib/raspberrypi-sys-mods/firstboot@@g" "$target/boot/cmdline.txt"
chroot "$target" systemctl disable resize2fs_once.service userconfig.service 2>/dev/null || true
chroot "$target" systemctl mask resize2fs_once.service userconfig.service ssh.service
mkdir -p "$target/home/pi/.config/autostart"
for entry in piwiz light-locker; do
    # The local account intentionally has no password: no first-boot network
    # wizard, and no automatic password lock that the user cannot unlock.
    printf '[Desktop Entry]\nType=Application\nName=apocalyPI local session\nHidden=true\n' > "$target/home/pi/.config/autostart/$entry.desktop"
done
timezone=${APOCALYPI_TIMEZONE:-UTC}
[[ -f "$target/usr/share/zoneinfo/$timezone" ]]
printf '%s\n' "$timezone" > "$target/etc/timezone"
ln -sfn "/usr/share/zoneinfo/$timezone" "$target/etc/localtime"
date -u '+%Y-%m-%d %H:%M:%S' > "$target/etc/fake-hwclock.data"
chroot "$target" python3 /project/scripts/build/finalize-storage.py pi --offline-kernel "$kernel"
chroot "$target" dpkg-query -W '-f=${Package}\t${Version}\t${Architecture}\n' > "$target/opt/apocalypi/build-info/packages.tsv"
# Maintenance verification tools are included on the released root.
mkdir -p "$target/opt/apocalypi/verify"
cp "$repo/scripts/verify/pi-runtime.py" "$repo/scripts/verify/storage-runtime.py" "$target/opt/apocalypi/verify/"
cp "$repo/content/metadata/image-content-plan.json" "$repo/content/metadata/rom-inventory.json" "$target/opt/apocalypi/build-info/"
cp "$repo/image/profiles/pi1b.json" "$target/opt/apocalypi/build-info/"
mkdir -p "$repo/downloads/packages"
rsync -a --include='*.deb' --exclude='*' "$target/var/cache/apt/archives/" "$repo/downloads/packages/"
find "$WORK/repo/build/retropie-setup/tmp/build" -type f -name '*.deb' -exec cp -t "$repo/downloads/packages" -- {} +
mkdir -p "$repo/build/logs/retropie"
if [[ -d "$WORK/repo/build/retropie-setup/logs" ]]; then
    rsync -a "$WORK/repo/build/retropie-setup/logs/" "$repo/build/logs/retropie/"
fi
chroot "$target" apt-get clean
rm -f "$target/usr/sbin/policy-rc.d" "$target/usr/bin/qemu-arm-static"
printf '# DNS is populated by the target network configuration at boot.\n' > "$target/etc/resolv.conf"
rm -f "$target/etc/ssh/ssh_host_"*
# SSH is disabled; host keys are intentionally omitted from this personal image.
truncate -s 0 "$target/etc/machine-id"
rm -f "$target/var/lib/dbus/machine-id"
ln -s /etc/machine-id "$target/var/lib/dbus/machine-id"
find "$target/var/log" -type f -exec truncate -s 0 {} +
python3 "$repo/scripts/verify/image-structure.py" "$target"
df -B1 "$target" "$target/opt/apocalypi/content" "$target/data"
echo 'Finalized. Inspect mounts, content and initramfs before unmount/export.'
