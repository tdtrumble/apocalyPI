# Offline controller recognition

The reader uses SDL2 through a small ctypes input layer, replacing SDL1/pygame polling. ES and Library now use the same SDL2 GUID and raw control numbering. This works with the Pi's installed `libsdl2-2.0-0` and does not need a Python package download at runtime.

Resolution order:

1. Reuse the user's saved ES mapping. Existing RetroArch device profiles also remain untouched.
2. Resolve a GUID from the bundled first-party Linux USB subset of SDL_GameControllerDB.
3. Prompt an unknown controller through D-pad directions, four face buttons, L/R, Start and Select. No controls are guessed from the device name or button count.

The resolver matches exact GUIDs first. It can ignore GUID CRC bytes, but keeps bus, vendor/product and driver/version bytes. This allows SDL's CRC variation without copying a USB layout to a Bluetooth device or a different driver representation. Saved wireless mappings still take precedence.

The USB subset has 25 GUID mappings across Xbox 360, Xbox One/Elite, Xbox Series, DualShock 4 and DualSense/Edge variants. It excludes Bluetooth, Xbox USB wireless receivers and the Sony USB wireless adapter. Firmware/kernel variants with other GUIDs use button setup until an explicitly verified profile is added. The source database is pinned at `01af257a606ebec9b932f274129c383873bbda67`; its license and source/subset SHA256 metadata are bundled under `/usr/share/apocalypi/`. See [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB) and [SDL mapping syntax](https://wiki.libsdl.org/SDL2/SDL_GameControllerAddMapping).

At session startup, the helper prepares connected recognized devices and opens setup for unknown ones before ES starts. It runs again before Library opens. Library also handles hotplug: a recognized pad works through its profile; an unknown one opens setup once per connection. Canceling keeps keyboard control available and suppresses repeated prompts until reconnect or the next session. An empty marked ES entry prevents a skipped pad from inheriting an unrelated layout through ES's legacy name fallback; it is replaced only when setup completes. Partial input bindings are never saved.

ES caches input configuration. Connect a new controller before starting ES for automatic preparation there; restart ES after configuring a device that was connected during its existing session. Library notices saved XML changes directly. The update does not modify ES's compiled input manager.

Setup requires neutral controls between captures, rejects duplicate bindings and diagonal hats, and ignores triggers resting at an axis extreme. Press the requested face/shoulder buttons rather than triggers. The completed mapping is appended atomically with an original-file backup. New devices use RetroPie's existing emulator-configuration hook; that hook is skipped when an existing RetroArch device profile has the same name. Source configuration actions and other saved mappings are retained.

Implementation files:

- `image/overlay/opt/apocalypi/controller_input.py`: SDL2 lifecycle, raw states, shared resolver and capture state machine.
- `image/overlay/opt/apocalypi/controller_setup.py`: offline setup screen.
- `image/overlay/usr/local/bin/apocalypi-input-defaults`: startup preparation without replacing saved bindings.
- `scripts/prepare/controller-profiles.py`: reproducible USB subset from the pinned cached database and license.

Validation commands:

```powershell
python scripts/verify/controller-mappings.py --gui
python scripts/verify/emulation-preparation.py
python scripts/dev/test_dev_update.py
```

On the Pi:

```bash
DISPLAY=:0 python3 /home/pi/apocalypi-emulator-build/controller-mappings.py --root /opt/apocalypi --gui --sdl2
python3 /home/pi/apocalypi-emulator-build/controller-runtime.py
sha256sum -c /home/pi/apocalypi-emulator-build/controller-before.sha256
```

The suite covers every bundled mapping, saved-map precedence, CRC-only matching, separate USB/wireless GUIDs, no name/count guesses, raw hats/axes, press/hold/release, neutral/duplicate capture, canceled/complete setup, automatic unknown-device prompting, skipped-device isolation, existing game-profile preservation and SDL2 virtual-device hot-unplug. Virtual devices exercise the actual installed SDL2 ABI but do not substitute for physical controllers.

Physical acceptance remains separate: the supplied VID 0810/PID 0001 USB Gamepad is attached and recognized through its saved mapping. No Xbox or Sony controller is attached. For each target USB model, check all reader controls, ES navigation, game input, Select+Start exit, unplug/replug, cold boot and saved mappings after restart. Test Bluetooth and wireless USB receivers in separate rows with their own GUIDs, pairing/reconnect and gameplay results before adding automatic profiles. Existing release images have not been rebuilt by this update.

| Family | USB software coverage | Physical USB acceptance | Separate wireless checks |
| --- | --- | --- | --- |
| Xbox 360 | Bundled GUIDs tested | Pending hardware | Xbox 360 USB wireless receiver: pending; excluded |
| Xbox One / Elite | Bundled GUIDs tested | Pending hardware | Bluetooth and Xbox USB wireless receiver: pending; excluded |
| Xbox Series | Bundled GUIDs tested | Pending hardware | Bluetooth and Xbox USB wireless receiver: pending; excluded |
| DualShock 4 | Bundled GUIDs tested | Pending hardware | Bluetooth and Sony USB wireless adapter: pending; excluded |
| DualSense / Edge | Bundled GUIDs tested | Pending hardware | Bluetooth: pending; excluded |

Installed validation on the development Pi passed all 10 controller tests, real SDL2 virtual-device injection/hot-unplug, automatic unknown-device UI routing, neutral/capture/cancel/save UI checks and orderly controller-reader SIGTERM shutdown. The setup-screen screenshot is `build/preview/pi-controller-setup.png`. The installed startup helper reports `Input defaults updated: False` for the attached USB Gamepad. Both saved-file SHA256 checks passed unchanged for `~/.emulationstation/es_input.cfg` and `USB Gamepad.cfg`. Deployment backup: `/var/lib/apocalypi-dev/updates/20261129T211958.294749Z`.
