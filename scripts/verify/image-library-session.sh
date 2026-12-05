#!/bin/bash
# Smoke-test the actual installed ARM library under one host X server.
set -euo pipefail
root=$(realpath -- "$1")
[[ $root == /var/tmp/apocalypi-image/feedback-root && -f $root/usr/bin/qemu-arm-static ]]
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
xpid=
cleanup() {
    if [[ -n $xpid ]]; then
        kill "$xpid" 2>/dev/null || true
        wait "$xpid" 2>/dev/null || true
    fi
    while mountpoint -q "$root/var/lib/apocalypi"; do umount "$root/var/lib/apocalypi"; done
    if mountpoint -q "$root/tmp/.X11-unix"; then umount "$root/tmp/.X11-unix"; fi
    rm -f "$root/tmp/library-session-test.py"
    rm -f "$root/run/apocalypi-storage-mode"
}
trap cleanup EXIT
mkdir -p "$root/tmp/.X11-unix" "$root/var/lib/apocalypi"
mount --bind /tmp/.X11-unix "$root/tmp/.X11-unix"
chroot "$root" /usr/bin/env QEMU_CPU=arm1176 /usr/local/bin/apocalypi-state
[[ $(cat "$root/run/apocalypi-storage-mode") == persistent ]]
Xvfb :99 -screen 0 800x600x24 -nolisten tcp -ac > "$repo/build/logs/library-xvfb.log" 2>&1 &
xpid=$!
for attempt in {1..50}; do
    if DISPLAY=:99 xdpyinfo >/dev/null 2>&1; then break; fi
    sleep .1
done
chroot "$root" /usr/bin/env DISPLAY=:99 QEMU_CPU=arm1176 /usr/local/bin/apocalypi-message --timeout 0.3 'Temporary settings warning test'
echo 'PASS: installed ARM warning dialog opens and closes using Tk'
cat > "$root/tmp/library-session-test.py" <<'PY'
import importlib.util
from pathlib import Path
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('launcher','/opt/apocalypi/launcher.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
for controller in (True,True,False):
    app=launcher.CatalogApp(SimpleNamespace(controller=controller,content_root=Path('/opt/apocalypi'),catalog=Path('/opt/apocalypi/catalog.json')))
    app.root.update()
    assert app.items
    app.query.set('LIB-007');app.populate();app.root.update()
    assert len(app.items)==1
    app.action('open');app.root.update()
    app.action('back');app.root.update()
    app.close()
    assert app.closed
print('PASS: actual ARM controller library opens/searches/navigates/closes twice; desktop library also works')
PY
chroot "$root" /usr/bin/env HOME=/home/pi DISPLAY=:99 SDL_VIDEODRIVER=x11 SDL_AUDIODRIVER=dummy QEMU_CPU=arm1176 /usr/bin/python3 /tmp/library-session-test.py
