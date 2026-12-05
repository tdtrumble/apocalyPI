# Target filesystem overlay

Paths below this folder map to the root of the target Linux image. For example, `etc/systemd/system/` will hold selected service units, `opt/apocalypi/` will hold the reference index and application files, and `var/lib/apocalypi/` will hold initial runtime-state structure.

The build copies the `etc`, `opt`, `usr` and `var` payload directories. The library is staged separately from the explicit `content/metadata/image-content-plan.json` into `/opt/apocalypi/content/`, preserving relative links between source and library files. Do not copy all source material wholesale.

The overlay now includes the native catalog/reader and controller/desktop launch scripts. `scripts/build/provision-pi.sh` installs dependencies and configures ES systems, tty1 autologin, the desktop shortcut and boot flow. See `docs/emulationstation.md`. Hardware validation and final image capture remain pending.
