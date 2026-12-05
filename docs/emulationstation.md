# EmulationStation and offline library preparation

Implemented November 25, 2026 for the original Raspberry Pi 1 Model B. The repository now has launchers, a selected-content copy plan, ROM staging folders, source downloads, provisioning scripts and host tests. A 52 GB testing image has been assembled. ARM1176 emulation passes the software/core preflight and reader checks; physical Pi boot, controls, graphics transitions and performance remain untested.

## User experience

1. Power on: tty1 autologin waits for state initialization, then starts one X11 session running EmulationStation as the configured user.
2. Game Boy and Game Boy Color appear after ROMs are added to those systems. The **apocalyPI Library** system always appears because provisioning creates its launch entry.
3. Open apocalyPI Library: a fullscreen, controller-friendly catalog opens in the same X11 session. It lists all catalog entries, collection status and available files. Close the library to return to EmulationStation.
4. Choose **Quit EmulationStation** (or F4): the console session starts the Raspberry Pi OS desktop. ES is not automatically restarted over the desktop.
5. Double-click **apocalyPI Library** on the desktop: a compact keyboard/mouse catalog opens. Closing this catalog returns to the desktop.

Use ES's shutdown command to shut down before cutting power. A desktop logout ends that login session; a new tty1 autologin starts ES again. Reboot also starts ES again.

Both catalog layouts use the same native Tk application and generated catalog, without requiring Chromium. EmulationStation, RetroArch and the controller library share one X server with Matchbox so a game exit or library launch does not switch display ownership between console KMS and X11. After ES quits, Matchbox exits and the Raspberry Pi desktop starts in that same X session. The console `XINIT-WMC` path remains available as a fallback for manual launches. Physical Pi display transitions and memory/performance remain acceptance checks.

The bundled boot artwork is installed as ES's `resources/splash.svg` override. The editable original is `image/overlay/usr/share/apocalypi/boot-source.svg`. The splash preparation script converts text to paths for the pinned NanoSVG renderer. The bundled Library PNG is the Carbon system logo.

## ROM folders

Add your game files on this build computer before provisioning:

| System | Repository path | Installed path for user `pi` | Core |
| --- | --- | --- | --- |
| Game Boy | `content/roms/gb/` | `/home/pi/RetroPie/roms/gb/` | `lr-gambatte` |
| Game Boy Color | `content/roms/gbc/` | `/home/pi/RetroPie/roms/gbc/` | `lr-gambatte` |

For another username, replace `/home/pi` with that user's home. You can also copy files directly into the installed folders later and restart ES. Uncompressed `.gb` and `.gbc` are the simplest initial formats. Supported extra formats are listed in [the ROM README](../content/roms/README.md). The selected cores do not require BIOS files for these cartridge systems.

No commercial ROMs or BIOS files were downloaded. Supply game files you are authorized to use. ROMs and save data are ignored by source control. Save games remain in the writable user ROM directories according to RetroArch's per-system configuration; verify saving and restoring before imaging.

[Forty highly rated classics](../catalog/classic-games.md) provides source-linked top-ten lists for each system, with a machine-readable [JSON version](../catalog/classic-games.json). These are historical publisher ranking snapshots. Only Game Boy and Game Boy Color are enabled on this hardware; Genesis and SNES were removed after hardware testing.

## Inputs and reading

### Using another controller

Library now polls SDL2 directly, sharing ES's joystick GUIDs and raw button/hat/axis numbering. Controller selection follows this order: saved mappings, a bundled offline USB profile, then button setup for an unknown device. Saved mappings are never replaced by a model preset. Only GUID CRC bytes may be ignored for matching; USB/Bluetooth buses, products and driver/version bytes stay distinct. The old button-number and device-name guesses are removed from Library.

The bundled, pinned SDL_GameControllerDB subset has 25 Linux USB GUIDs for first-party Xbox 360, Xbox One/Elite, Xbox Series, DualShock 4 and DualSense/Edge variants. Before ES starts and whenever Library opens, the helper adds recognized connected controllers without replacing existing mappings. Unknown controllers get a 12-step setup screen before ES starts; Library also detects and prompts unknown controllers connected while it is running. Release each control between steps. Canceling setup leaves no partial bindings; an empty marked ES entry prevents a skipped controller from inheriting a different device's mapping by name. A skipped controller can be set up after reconnecting or on the next session.

Connect a new controller before starting ES for automatic preparation there. Library handles live SDL2 device discovery and reloads saved XML when it changes. ES has its own input cache: a newly configured device may need ES restarted before its updated bindings take effect. Use ES's **Start → Configure Input** for manual changes. The helper uses RetroPie's existing emulator setup hook for newly added devices and preserves existing RetroArch device profiles.

The only physically attached test controller is the supplied USB Gamepad. Xbox/Sony USB hardware acceptance is still pending; the profile and SDL2 virtual-device tests do not establish physical compatibility. Bluetooth, Xbox wireless receivers and Sony USB wireless adapters are excluded from the new automatic profiles. Existing saved wireless mappings remain usable; new wireless variants go through setup and need separate pairing, reconnect and gameplay testing.

Run `scripts/verify/controller-mappings.py --gui` for resolver, preservation, setup and UI checks. On the Pi add `--root /opt/apocalypi --sdl2` to exercise real SDL2 virtual buttons, hats, axes and hot-unplug. `scripts/verify/controller-runtime.py` inspects attached physical devices and confirms polling does not change saved mapping files.

Navit displays a control guide along the bottom of the map, with visible minus, plus and close buttons at the top. D-pad or keyboard arrows pan the map and choose menu items; A/Enter opens the menu or confirms, and B/Esc goes back inside menus. L or `-` zooms out; R or `+` zooms in. Select or keyboard `Q` closes the map and returns to Library. The zoom and Q bindings are explicitly provided by the generated Navit OSD configuration.

The supplied USB Gamepad (observed VID 0810/PID 0001) retains its captured preset. SDL2 input no longer depends on Bullseye's pygame/SDL1 interface. The bundled database, license and revision metadata live under `/usr/share/apocalypi/`; they require no network connection at runtime.

The supplied preset maps Select as Hotkey Enable; for another controller, choose that binding in the ES setup wizard (Select is RetroPie's fallback when no separate hotkey is assigned). Hold Select and press Start to exit a game; Select alone remains an ordinary game input. The USB ID, SDL GUID and button numbers in the preset were captured from the attached device rather than inferred from a model label. The factory keyboard uses Escape to exit a game without a modifier and F1 for the RetroArch menu. ES keyboard defaults are arrows, Enter, Escape and F1 for its main menu. Keyboard/mouse input is retained alongside gamepad input.

ES `~/.emulationstation` resolves to `/var/lib/apocalypi/settings/emulationstation`; all of `/opt/retropie/configs` resolves to `settings/retropie`. RetroArch autoconfiguration lives under `settings/retropie/all/retroarch/autoconfig`, also exposed through RetroPie's `retroarch-joypads` alias. Per-system and any standalone RetroPie controller configs are covered by the same tree; other user application configs use the persistent `~/.config` and `~/.local` trees. The current four game systems are all libretro cores. Defaults are copied only for absent settings directories; normal startup never regenerates input mappings. Missing/unwritable/damaged data falls back to RAM and shows a startup warning. Run `apocalypi-diagnostics` from a terminal for mount status and launcher logs.

| Controller | Catalog / reader action |
| --- | --- |
| D-pad or configured stick | Select rows; scroll text or pan a page/image |
| Left/right in a list | Move ten rows |
| A | Open selected row or link |
| B | Back; at catalog root, close library |
| X | Switch between text and document links; cycle PDF zoom |
| Y or Start | Search; opens a controller-operated on-screen keyboard |
| L/R | Previous/next PDF page, or text page |
| Select | Close library; in Navit, close the map and return to library |

On the virtual keyboard, D-pad selects a key, A enters it, B deletes, Start submits, and Select cancels. The keyboard includes space, digits, clear and delete. Mouse clicks also work.

Desktop controls: type into search, Enter/double-click opens, Escape goes back, Ctrl+F focuses search, PgUp/PgDn changes PDF pages and +/- adjusts PDF zoom. PDF/image arrow keys pan; the mouse wheel and scrollbar scroll vertically. Catalog search covers ID, title, category, filenames and status. Within a text document it finds text; within a ZIM it performs archive search.

PDFs render one page at a time with Poppler. HTML appears as readable text, with images and local links selectable below it. EPUB is read in spine order as text. TXT and Markdown open directly. This native view simplifies publisher layouts; use the PDF companion when exact page layout matters. Images open individually. ZIMs use a single on-demand `kiwix-serve` process bound to localhost and are read through its content/search endpoints. Navit opens a selected regional `.bin` map using a temporary configuration. Its initial controller bindings are arrows, Enter, Escape, Tab and +/- zoom; pointer-heavy map operations and routing need board validation. The native reader does not execute webpage JavaScript. DjVu is not bundled; choose the converted PDF companion.

The portable [desktop HTML index](../content/library/desktop.html) also works directly on the build computer, with Ctrl+F and browser links. Its native-format links still require the appropriate reader.

## Collected software

`downloads/software/emulation/` contains 6 selected source archives, about 69.5 MB, including pinned submodules. The [lock file](../image/emulation-sources.lock.json) records upstream URLs, exact commits, byte sizes and SHA-256 digests. `SHA256SUMS` is stored alongside the archives. Sources retain their upstream license files.

| Component | Upstream |
| --- | --- |
| RetroPie setup/build recipes | [RetroPie-Setup](https://github.com/RetroPie/RetroPie-Setup) |
| EmulationStation frontend | [RetroPie/EmulationStation](https://github.com/RetroPie/EmulationStation) |
| RetroArch runtime | [RetroPie's RetroArch fork](https://github.com/RetroPie/RetroArch), `retropie-v1.19.0` |
| GB/GBC core | [Gambatte](https://github.com/libretro/gambatte-libretro) |
| Lightweight ES theme | [Carbon](https://github.com/RetroPie/es-theme-carbon) |

These are source inputs, not compiled ARMv6 packages or a complete offline build environment. Dependency installation and some RetroPie supplementary components require network access during provisioning. The finished image must already contain those installed packages so first boot and ordinary use need no downloads. Source archives and license notices should accompany a redistributed software release; some emulator components have noncommercial terms.


## Preparation commands

Run from the repository root. Collection requires Node.js 20.11+ and network access; preparation requires Python 3.9+.

```bash
node scripts/collect/emulation-software.mjs
node scripts/collect/classic-games.mjs
python3 scripts/prepare/launcher-catalog.py
python3 scripts/prepare/roms.py
python3 scripts/verify/emulation-preparation.py
```

The collector reuses the source lock. Use `--refresh` only when deliberately updating versions, then repeat compatibility checks. The host tests need Tk; add Pillow and `--gui` to exercise the native UI. Controller runtime additionally requires SDL2 (`libsdl2-2.0-0`). The archive extraction test retains its output under `build/work/emulation-source-test/`.

The catalog generator includes every row in `catalog/materials.md`, including build-host-only entries with an availability explanation. It emits `/opt/apocalypi/catalog.json` in the overlay and `content/metadata/image-content-plan.json` on the host. It starts from selected manifest files and follows local HTML/CSS dependencies. It preserves `content/source/` and `content/library/` beneath `/opt/apocalypi/`, so relative links to original documents continue working. It excludes the full Wikipedia source, raw map inputs, out-of-scope maps and default-excluded personal material. Unavailable rows remain visible but do not open a nonexistent file. Missing or excluded local dependencies block staging rather than silently breaking links.

## Provisioning before SD image capture

Use a **Raspberry Pi OS Lite 32-bit Bullseye** system for the initial experiment, with an existing non-root user and enough disk space. The official 2023-05-03 Bullseye Lite archive and publisher checksum are pinned in `image/profiles/pi1b.json`; physical boot remains a release gate. The script refuses other OS releases/architectures to avoid implying they have been validated. Do not substitute a generic Debian `armhf` rootfs that requires ARMv7.

Copy the repository, selected content, ROMs and collected archives to that target/build environment, keeping the same relative layout. Use a separate build volume for source compilation and scratch space. For the final image, stage the approximately 35.215 GB selected library plus ROMs on the 40 GB APOLIB partition and install desktop/emulators on the separate 8 GB root partition. Compiling on a Pi 1 is slow and may require swap; do not count build scratch toward the installed payload or ship the build tree in the final image.

```bash
sudo bash scripts/build/provision-pi.sh
```

Run this while logged in as the intended desktop user, not from a root-only login. It installs native readers and X11 desktop packages, verifies/unpacks cached sources, uses RetroPie's ARMv6 build rules, installs the overlay, stages selected content and ROMs, configures ES and console autologin, and records installed package versions. It builds one job at a time by default; the capable WSL host uses eight via `APOCALYPI_BUILD_JOBS`. Use a fresh `build/retropie-setup/` directory, or explicitly resume a failed pre-finalization build with `APOCALYPI_RESUME_BUILD=1`. It does not flash disks, capture an image, or reboot automatically. `pi-runtime.py` fails the preflight if required programs, cores, content or 1 GB free-space headroom in the library filesystem are missing.

After reboot, complete these hardware acceptance checks:

- Cold boot with networking disconnected: ES appears; controller and keyboard work.
- Launch each system with a supplied ROM; verify sound, controls, saves and return to ES.
- Open apocalyPI, read a manual, follow a local image/PDF link, change and zoom PDF pages, use the on-screen search keyboard, and close back to ES.
- Open the focused Wikipedia ZIM and one large ZIM, follow links and search offline. Confirm the installed Kiwix version reads the acquired archives.
- Open a regional Navit map, verify controller keys, street detail and return. Record limits for pointer-dependent operations and cross-region routing.
- Quit ES: desktop appears and stays visible. Open its library shortcut, then close it back to the desktop.
- Test controller reconnect, display resolution, PDF readability, peak RAM on the actual 256/512 MB board, and orderly shutdown.
- Pin the successful base OS and installed packages, measure final filesystem capacity including ROMs, retain at least 1 GB free in the protected library filesystem and verify the separate root/data capacities, then capture and checksum the `.img.xz` using the image-build workflow.

Host validation cannot establish these physical-board results. The base image is pinned and the testing build passes emulated ARM software and reader checks. Release acceptance remains blocked on physical boot, graphics/VT transitions, controller behavior, storage failure tests and measured board performance.

## Protected storage and User Files

After provisioning, follow [SD architecture finalization](sd-card-architecture.md) before capturing a release image. It moves ROMs into the protected library partition, directs saves/states/settings to writable state and enables a RAM fallback. Both launcher layouts include User Files; browse folders with A/Enter/double-click and return with B/Esc. Search filters one folder only. User content is never automatically added to the curated catalog.
