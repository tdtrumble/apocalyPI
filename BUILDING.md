# Build an apocalyPI image

The root entry point is `build-image.py`. It builds from the pinned Raspberry Pi OS base and software sources; no earlier apocalyPI image is required. Use Ubuntu 24.04 Linux or Ubuntu 24.04 in WSL2, with Python 3.12+, root access and network connectivity during compilation. Runtime is offline.

Install host tools once:

```bash
sudo apt-get update
sudo apt-get install python3 nodejs git curl rsync fdisk dosfstools e2fsprogs qemu-user-static binfmt-support xz-utils binutils iproute2 util-linux
```

Node 20.11+ is required by the source collector; check `node --version` because the distribution's default nodejs package may be older. Install a suitable Node version before running the build. The target chroot installs its own compiler and build dependencies. Network access must reach the pinned OS, software sources, Debian/Raspberry Pi package repositories and Kiwix download server. Downloads and compilation can take hours, particularly through ARM emulation.

From this directory:

```bash
python3 build-image.py --plan --pi pi1 --sd-card-gb 64 --size-gb 52
sudo python3 build-image.py
```

In WSL, change to the checkout directory first. Windows Python supports `--plan`; image compilation runs in Linux. No physical card is formatted by this builder.

The script asks for the Pi generation, actual SD-card capacity available for flashing, compiler jobs, compression, time zone (UTC by default) and download/build confirmation. Use the total capacity reported by the operating system in bytes divided by 1,000,000,000, rather than free space in an existing partition or the nominal card label. Flashing erases the whole card. Decimal GB are used. By default the image fills that capacity minus 64 MB, rounded down to MiB alignment; `--size-gb` can request a smaller image. An image larger than the stated card is rejected. It reserves an 8 GB OS partition, 512 MB boot partition, 2 GB swap and at least 1 GB writable data, sizing the protected library for the measured library plus ROMs, a 5% metadata allowance and 1 GB free headroom. Impossible layouts fail before creating an image; known oversized selections are rejected before missing-content downloads. Installed free space is checked again during provisioning. Linux scratch requires conservatively twice the image size plus 20 GB; the output volume needs image size plus 1 GB. The builder checks the combined requirement when both paths share a filesystem.

For scripted runs: `sudo python3 build-image.py --yes --pi pi1 --sd-card-gb 64 --size-gb 52 --jobs 2 --timezone UTC` (add `--raw` for an uncompressed image). Both `--pi` and `--sd-card-gb` are mandatory without an interactive terminal, including `--plan`; `--yes` permits downloads and does not bypass capacity checks. Existing build images are never used as input or overwritten. Per-run scratch stays under `/var/tmp/apocalypi-build/`; a lock prevents concurrent builds from sharing metadata. Failures stop the build, attempt to unmount/detach only that run's virtual devices, and retain scratch and logs for diagnosis. After success, retain or manually remove scratch when no mounts remain. There is no automatic resume across partially finalized stages.

## Hardware and display policy

| Choice | Models | Default display | Maximum selectable display | Boot kernel |
| --- | --- | --- | --- | --- |
| `pi1` | Pi 1, original Zero / Zero W | 800 x 600 | 1024 x 768 | kernel.img |
| `pi2` | Pi 2 | 1280 x 720 | 1920 x 1080 | kernel7.img |
| `pi3` | Pi 3, Zero 2 W | 1920 x 1080 | 1920 x 1080 | kernel7.img |
| `pi4` | Pi 4, Pi 400 | 1920 x 1080 | 3840 x 2160 | kernel7l.img |

These are single-display application policies, with a conservative Pi 1 cap for memory/performance; they are not a promise of maximum HDMI performance or refresh rate. The selector only offers progressive modes advertised by the connected monitor and allowed by X11. If the default is absent, it prefers a smaller advertised mode. Resolution changes retain the timed keep/revert dialog, per-monitor settings and a low-resolution recovery path. The hardware table is in `image/hardware.json`; each image records the selected policy under `/etc/apocalypi/hardware.json` and in build metadata, along with the stated SD-card capacity.

All models use the existing portable ARMv6 userspace builds. Finalization selects the board's 32-bit boot kernel, matching module release and overlay initramfs, with 64/128/256 MiB KMS CMA for the target generation. New model paths have host regression coverage; boot, audio, controller, thermal/power and sustained display performance still need testing on each physical model. Only one display is configured. DSI/SPI panels and custom overlays need separate integration.

`pi5` is recognized and rejected before content scanning or downloads. Pi 5/500 and newer require a newer OS and a separately validated build pipeline. The current [Pi 5 product documentation](https://www.raspberrypi.com/products/raspberry-pi-5/) lists Bookworm/Trixie support. See the official [display configuration documentation](https://www.raspberrypi.com/documentation/computers/configuration.html) for model-specific physical display capabilities.

## Add library files

Drop documents or whole offline document folders into `content/library/`, for example `content/library/my-guides/pump-maintenance.pdf`. Every build discovers unregistered files recursively, copies them to the protected library and lists supported reader formats under **Additional library files (LIB-900)**. Files within an existing `LIB-xxx` folder join that collection instead. Keep HTML images/styles and relative links together. Existing curated entries retain their IDs and manifest selection rules; the separate `content/source/` collection is not indiscriminately copied. Legacy duplicates with a matching filename, size and recorded SHA256 are omitted. Hidden files, incomplete downloads, the generated root `desktop.html`, `index.html`, `literature.html`, the root README and excluded personal material are omitted. Unsupported file formats are copied but need a compatible reader. Ordinary user documents added after flashing belong in writable User Files instead.

Git excludes purchased books and oversized library files. Use the [large-file download list](content/LARGE-FILE-DOWNLOADS.md) to restore the omitted public downloads and regenerate oversized PDF page caches. A checkout can obtain missing selected originals from recorded HTTPS URLs after confirmation and verify their SHA256 before accepting them. Supply manually sourced works and locally generated inputs at the displayed paths. The full-library build stops until its selected files are available. The OS/source archives and Kiwix binary are downloaded during the build. See the [source references](catalog/SOURCE-REFERENCES.md) and [public archive audit](docs/public-archive.md).

Large PDF readers can use prepared page companions: install host Poppler (`sudo apt-get install poppler-utils`), run `python3 scripts/prepare/pdf-reader-pages.py`, then `python3 scripts/prepare/launcher-catalog.py` before planning the image. The default selects large PDFs with expensive JPEG2000/JBIG2 scan images; `--all-large` also prepares ordinary PDFs. This moves scanned-page decoding off the Pi and includes companion sizes in the plan. Existing companions are reused. The compact NOAA contour atlas can be regenerated with `scripts/prepare/topographic-atlas.py` (host NumPy/Pillow required). See [library preparation and coverage](docs/library-improvements-2026-11-29.md).

## Outputs and checks

The script stages catalog/content/ROMs, compiles ES/RetroArch/cores, installs readers and desktop, configures persistent state/read-only lower filesystems, runs ARM software/reader/boot checks, audits installed hashes, checks filesystems and exports `.img.xz` (or `.img`). Keep source/content files unchanged while a build is running. Finished images, per-image SHA256 and build JSON go in `output/images/`; export is verified against the Linux artifact before the `.part` suffix is removed. Build logs are in `build/logs/`. Actual Pi boot, controller, GPU transitions, sound and memory testing remain hardware acceptance steps.

The booklet is generated separately with `python3 scripts/build-booklet.py` using the refreshed catalog; its Python dependencies are in `docs/booklet/requirements.txt`. This avoids requiring PDF tooling to compile the operating-system image.
