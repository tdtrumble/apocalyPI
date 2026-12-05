# Fast testing on a development card

Use a dedicated card made from the current testing image. Setup disables its RAM root overlay so code and SSH settings survive reboot. The library and boot partitions retain their existing mount settings. This card is a working installation; build the final release from repository sources and test it on a freshly flashed card.

## What you need

- Pi, its normal screen, keyboard and controller, and a development SD card.
- Ethernet cable from the Pi to the same router/network as this PC.
- A USB stick to carry two small files for initial setup (the image currently disables SSH).
- Windows Python 3 and OpenSSH commands `ssh`, `scp`, and `ssh-keygen`.

## One-time preparation on Windows

Open PowerShell in the project checkout. Check for an existing public key:

```powershell
Test-Path "$env:USERPROFILE\.ssh\id_ed25519.pub"
```

If it returns `False`, generate a key, accepting the default file location and choosing a passphrase:

```powershell
ssh-keygen -t ed25519
```

Copy `scripts\dev\setup-pi.sh` and `$env:USERPROFILE\.ssh\id_ed25519.pub` onto the USB stick using File Explorer. Copy only the `.pub` file; keep the private key on this PC.

## One-time setup on the Pi

Boot the development card, connect Ethernet, quit EmulationStation to reach the desktop, and insert the USB stick. Open its folder in the file manager and open a terminal there (or `cd` to its displayed mount path).

Run:

```bash
sudo bash setup-pi.sh id_ed25519.pub
```

On the current finalized image, the first run disables the RAM overlay and asks for a reboot:

The setup retains the initramfs boot helper needed to resolve this image's root filesystem UUID. Do not substitute `raspi-config nonint do_overlayfs 1`: Bullseye's implementation removes that helper from the boot configuration.

```bash
sudo reboot
```

After reboot, return to the USB folder and run the **same setup command again**. It installs your public key, generates unique SSH host keys, enables key-only SSH and marks the card for development. It prints the Pi IP address and SSH fingerprint. The default account is `pi`; a different image account can be supplied as a second argument.

## Connect from Windows

Set the SSH destination using the address printed by setup:

```powershell
$piTarget = Read-Host "Pi SSH destination (user@host)"
ssh $piTarget
```

Compare the connection prompt's fingerprint with the one printed on the Pi, accept it if it matches, then enter your key passphrase if requested. Run `exit` to return to PowerShell. Keep normal host-key checking enabled; a replacement card may have a different key that should be checked on its screen.

If connection fails, run `hostname -I` and `sudo systemctl status ssh` on the Pi. The stock image account has a locked password; use your key. Setup requires its existing passwordless sudo configuration. Do not expose this development installation to the internet.

## Everyday update commands

Run these from the repository root. On a fresh checkout, prepare your library and run
`python scripts/prepare/launcher-catalog.py` to generate the local catalog. Preview
the launcher payload without connecting:

```powershell
.\scripts\dev\push-to-pi.ps1 -PiHost $piTarget -Plan
```

Push launcher code and the existing generated catalog:

```powershell
.\scripts\dev\push-to-pi.ps1 -PiHost $piTarget
```

Close Library on the Pi and reopen it from ES or its desktop shortcut. To have the helper close a running catalog after the update:

```powershell
.\scripts\dev\push-to-pi.ps1 -PiHost $piTarget -Restart library
```

This ends the catalog process; **you reopen it on the Pi**. Return from external readers and save any work before using it. It does not start a second window over EmulationStation.

To update session/controller wrapper scripts and restart the complete display session:

```powershell
.\scripts\dev\push-to-pi.ps1 -PiHost $piTarget -Scope runtime -Restart session
```

`-Restart session` closes the current game, readers and desktop session, then starts ES through tty1 autologin. Save first. SSH remains connected. For Library theme/logo changes:

```powershell
.\scripts\dev\push-to-pi.ps1 -PiHost $piTarget -Scope artwork -Restart session
```

Pass `-IdentityFile <path-to-private-key>` for a nondefault SSH identity. If PowerShell execution policy blocks the wrapper, use the Python entry point with the same options:

```powershell
python scripts/dev/push_to_pi.py --host $piTarget --scope launcher
```

If Windows' `python` app alias does not launch your installed interpreter, pass `-PythonExecutable` with its full executable path to the PowerShell helper.

The helper refuses an unmarked release card, uploads a small allowlisted archive, checks SHA256 and Python/shell syntax on the target, backs up installed originals, and replaces individual files atomically. Earlier files and receipts are retained under `/var/lib/apocalypi-dev/updates/<timestamp>/`. An installation failure restores files already replaced; an application failure leaves the update installed for diagnosis. Retained backups use root-partition space and can be removed manually when no longer needed.

For launcher errors:

```powershell
ssh $piTarget 'tail -n 80 ~/.local/state/apocalypi/library.log'
```

## Scope and final acceptance

The helper updates only launcher/catalog files, selected display/session wrappers, or the Library theme/logo. It does not provision packages, change systemd services, update kernel/firmware/boot artwork, copy new content or ROMs, or overwrite controller mappings/saves. Existing content is reused at `/opt/apocalypi/content`. Regenerating the catalog to reference newly added documents also requires separately staging those documents; catalog deployment alone does not install them.

For package, kernel, partition or root-overlay changes, use the image workflow and a fresh card when necessary. For final acceptance, build a clean image from the repository, flash it, and repeat offline cold boot, controller/game/reader and storage checks. Development-card success does not establish release-image behavior.

The runtime scope now also installs the supplied gamepad preset and its startup helper. It seeds the observed USB Gamepad (VID 0810/PID 0001), adds keyboard navigation, and preserves saved custom bindings while allowing SDL GUID migration. The session invokes this after persistent state is available. The artwork update installs the Library theme and its PNG logo.

Runtime updates also include `apocalypi-display` and the pinned Navit drawing style. Display selection uses only advertised progressive modes inside the X server's maximum framebuffer and remembers settings in `~/.config/apocalypi/display.json`, keyed by monitor EDID. If no preferred mode or saved choice exists, startup offers a selector; without input it continues at the current resolution after 20 seconds. A changed resolution must be kept within 15 seconds, otherwise it reverts. Screen in the Library opens the same selector. ES adopts changes on its next startup; the Library resizes immediately. The Pi's available modes may not include an ultrawide panel's native resolution. Monitor-side stretching can still require Original/Aspect in its physical menu.

This Pi 1 image enforces a maximum width of 1024 and height of 768 for both Automatic and manual selection. This is the verified product stability cap, not a claim about the HDMI hardware's absolute capability. Larger modes are filtered out even when advertised by the monitor, rejected by the apply function, and migrated to Automatic if found in older saved settings. No-safe-mode detection blocks ES/Library startup rather than silently choosing an oversized mode. A canceled selector cannot restore an oversized original mode.

1920 x 1080 caused ES segmentation faults with GEM/CMA allocation failures, and a 1280 x 720 reboot check exposed GPU resets and incomplete rendering on the development board. Advertised modes are not proof of sufficient graphics memory or stable rendering. Startup limits ES's texture cache to 24 MB, uses RetroPie's inner launcher to preserve its real exit status and restart/shutdown handling, and retries an abnormal exit once after selecting a safe mode. An ordinary Quit still opens the desktop. The safe retry resets that monitor's choice to Automatic; there is no restart loop.

Navit map selection now starts at geometry from the selected `.bin`, isolates `center.txt` for each opening, and embeds the bundled layout rather than relying on missing Bullseye layout files. Text articles expose a visible link pane: X selects it, D-pad chooses, A opens, B returns. Large terrain images are fitted to the screen and decoded in a worker so the UI remains responsive. LIB-002 is removed from the active catalog; stable historical IDs and source records are retained. Literature has one top-level shelf and individual books inside.

The Pi profile selects the focused Wikipedia ZIM and explicitly excludes its separate build-host HTML tree from discovery, catalog generation and dependency staging. Browse/search those articles through the installed ZIM. A launcher deployment now validates every incoming catalog path on the actual target before replacing any installed files; adding content to the build PC alone cannot publish unavailable entries to a development card.

To retire the development card, save any desired games/settings and reflash it with the clean release image. Re-enabling the RAM overlay alone does not undo the development SSH configuration.

## Recovery from the original setup script's black-screen boot

The original development setup used Bullseye's overlay-disable command, which also removed the initramfs boot entry. The image's `root=UUID=...` selector depends on that initramfs, so this can prevent boot before a text console becomes available.

For the original Pi's internal SD card, recovery can bypass UUID resolution: put the card into the Windows PC, back up `cmdline.txt` from its readable boot partition, and replace only the `root=UUID=...` token with `root=/dev/mmcblk0p2`. Keep the file as one line and leave all other arguments intact. This is specific to this project's root partition 2 on the internal SD card. Do not format any partitions if Windows prompts. Safely eject and try booting again; record any visible error before making further changes. After successful boot, the development root is writable and the updated setup script can complete SSH setup.

## USB controller recognition update

`python scripts/dev/push_to_pi.py --host $piTarget --scope controllers --restart library` installs the shared SDL2 input module, offline USB profiles, unknown-controller setup, startup integration and reader. Saved ES and RetroArch mapping files are outside the update payload. This scope does not restart ES; new startup behavior takes effect on its next session. Launcher and runtime payloads also include the shared controller modules and database dependencies.

The USB Gamepad saved mapping and RetroArch profile were hash-checked before and after the update. The common-model profiles remain subject to physical USB acceptance; wireless validation is separate. See `docs/controller-recognition.md` for coverage and test commands.
