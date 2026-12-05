# Image workflow scripts

The public source-to-image entry point is `sudo python3 build-image.py` from the repository root. See [BUILDING.md](../BUILDING.md) for preflight, prerequisites, automatic library discovery, download prompts and output verification. The individual helpers below are implementation stages; a fresh build does not require an older image.

See [archive exclusions and verification](../docs/public-archive.md) for purchased and oversized library files, local build tools, import inventories, generated deliverables and snapshot-specific helpers. Automated planning requires `--pi` and `--sd-card-gb`. For example, use `python3 build-image.py --plan --pi pi1 --sd-card-gb 64 --size-gb 52`. The content/base profile retains its historical `pi1b.json` filename. The selected board's kernel, graphics memory and display policy come from `image/hardware.json`. Compilation uses portable ARMv6 userspace for all choices.

Scratch previews, browser profiles, completed import staging copies, logs and rebuildable intermediates may be removed after verification. Permanent originals, prepared library copies, metadata and finished PDFs remain in their documented folders. To repeat a local import, stage the supplied files in `tmp/import/` again; equipment imports also require regenerating `tmp/pdfs/equipment-import/inventory.json` with `tmp/inspect-equipment-import.py`. Retain `build/tools/`, the terrain ZIP and country boundaries under `build/work/americas-terrain/`, `build/navit-release.json`, `build/hesperian-discovery`, and the legacy inputs/tools still referenced under `tmp/` by collection, conversion and case-design scripts.

The 2026-11-22 retry adds `collect/kiwix.mjs` for the 12 requested ZIM collections, with resumable transfers and ZIM internal MD5 plus SHA256 verification. `collect/retry-supplements.mjs` stages alternate-source manuals; `collect/capture-partials.mjs` stages bounded captures of the six partial web references. Run these with network access. Their logs and progress live in `build/logs/` and `content/metadata/`. Run `collect/finalize-retry.mjs` only after all download processes finish; it checks staged hashes, merges records, audits PDFs and rebuilds the index. Never run another manifest writer while Kiwix is downloading. Web captures remain partial until offline review. Acquisition does not imply inclusion in the 64 GB image, and the full Wikipedia archive remains intact and excluded from the image. The topic policy was approved and curated on 2026-11-25 in `catalog/wikipedia-topics-review.md`; the explicit article list and extraction scripts now produce the focused ZIM and HTML alternative. See `catalog/wikipedia-selection-report.md` for measured storage and verification.

Run these commands from the project root with Node.js and network access:

```text
node scripts/collect/acquire.mjs
node scripts/collect/acquire.mjs LIB-012 LIB-059
node scripts/collect/wikipedia.mjs
node scripts/collect/audit.mjs
node scripts/collect/organize.mjs
node scripts/collect/literature.mjs
node scripts/collect/check-collection.mjs
```

The default acquisition command skips the large Wikipedia archive, which has a separate resumable downloader. It limits LIB-003 downloads to the approved Americas map filenames, excluding Hawaii. The 2026-11-25 bounded acquisition scripts and results are documented in `catalog/remaining-acquisition-report.md`. Do not run multiple `acquire.mjs` processes concurrently: each maintains its own in-memory manifest. Wikipedia writes a separate progress file during transfer and merges its final manifest record on completion; do not run another manifest writer during its final hash/registration step. Install Poppler and make `pdfinfo` and `pdftotext` available on PATH. Set `PDFINFO` or `PDFTOTEXT` to override either command.

`organize.mjs` prepares the local library index, acquired-file links, and acquisition summary without duplicating source files. Index links point to organized originals; image preparation remains separate. Acquired status means a file exists, with a signature and hash; PDF parsing and full reader/content review are separate stages. Failed sources retain URLs and errors for manual follow-up.

`literature.mjs` acquires the 40 English-language editions selected in `catalog/literature.json` from the Project Gutenberg download mirror, retains original notices, and registers UTF-8 text and EPUB files under LIB-072 through LIB-111. It checks text boundaries and EPUB structure, reuses valid existing files on rerun, prepares identical copies in `content/library/books/`, and generates `catalog/literature.md` and the offline `content/library/literature.html` shelf. Run it without other manifest writers. Run `node scripts/collect/check-literature.mjs` to verify original and prepared file hashes and offline links. These are staged library acquisitions; device image inclusion and reader testing remain separate.

- `collect/`: retrieve selected materials and record source metadata.
- `prepare/`: capture offline HTML, prepare maps, and generate reference indexes.
- `build/`: customize a pinned ARMv6 base image and apply the target overlay.
- `verify/`: check metadata, content completeness, architecture, and release artifacts.

Use a capable Linux build host or VM for image assembly. Project plans and logs go under `build/`, and finished releases under `output/images/`. The WSL image helpers use `/var/tmp/apocalypi-image` on native Linux ext4 for the large working image and source builds, avoiding Windows-mount I/O stalls. They never flash a physical disk.

The 2026-11-25 public acquisition pass uses `collect/americas-maps.mjs`, `collect/remaining-public.mjs`, `collect/complete-web-references.py`, `collect/map-gap-sources.mjs` and `prepare/americas-terrain.py`. These stage their results separately; `collect/finalize-remaining.py` validates and merges them only after all writers finish. Then run `organize.mjs` and `check-collection.mjs`. Build-host-only sources and superseded web captures remain excluded on subsequent organizer runs. Offline web entry points are included in the library index; their supporting assets are packaged without cluttering that index.

The November 25 user equipment import is registered by `collect/import-local-equipment.mjs`, using reviewed decisions and PDF inspection inventory. Its audit is `content/metadata/local-equipment-import.json`. The initial equipment finalizer refuses to overwrite this later review. Rebuild indexes with `organize.mjs`, then run `check-collection.mjs`. `LIB-065` was removed from the active catalog at user request; stable IDs are not renumbered.

The later workshop/radio pass uses `catalog/workshop-radio-sources.json` and `collect/workshop-radio.mjs` for bounded downloads, `verify/workshop-radio.py` for PDF parsing/decoding and preview sheets, `prepare/workshop-radio-packets.py` for task indexes and printable blank worksheets, then `collect/finalize-workshop-radio.py` for registration and current capacity. Run `organize.mjs`, `check-collection.mjs` and `verify/workshop-radio-links.py` to verify the completed pass. Download failures and substitutions are recorded in `catalog/workshop-radio-acquisition-report.md`.

`content/metadata/acquisition-decisions.json` records user-closed further-acquisition requests. `collect/close-acquisition-requests.py` applies those closures while retaining all original files and inclusion choices. Closed requests are not missing-download tasks and do not establish exact-edition or model applicability. The book/equipment importers consult the closure decisions on subsequent imports.

## EmulationStation / catalog image preparation

See [the setup guide](../docs/emulationstation.md) for prerequisites, ROM paths, controls and board acceptance.

- `collect/emulation-software.mjs`: official pinned source archives, recursive submodules and SHA-256 receipts; reuses `image/emulation-sources.lock.json` unless `--refresh` is given.
- `collect/classic-games.mjs`: source-linked top ten per requested system, saved in `catalog/classic-games.{json,md}`.
- `prepare/launcher-catalog.py`: full catalog plus selected-content dependency copy plan and portable desktop HTML index; `--stage-content ROOTFS` performs the large explicit copy.
- `prepare/topographic-atlas.py`: downloads official NOAA ETOPO surface elevation cells and prepares the bounded North American LIB-004 contour atlas; build-host NumPy/Pillow required, no runtime GIS.
- `prepare/pdf-reader-pages.py`: prepares selected JPEG2000/JBIG2 PDFs >=10 MB and >=100 pages as hash-named JPEG page companions; Poppler on the build host, no new Pi PDF dependencies. Repeat `--catalog-id LIB-039` to limit scope; `--all-large` also prepares ordinary PDFs.
- `verify/library-navigation-topo-pdf.py`: actual subject filtering, controller categories, prepared PDF turns/jumps/zoom/fallback and offline atlas navigation/sheet checks; Tk/Pillow required.
- `prepare/roms.py`: hashes user-provided files under `content/roms/`; `--target ROMDIR` copies them into the target user's ROM tree.
- `build/seed-emulation-sources.py`: verifies archives and unpacks RetroPie module sources and submodules without re-fetching them.
- `build/provision-pi.sh`: target-side ARMv6/Bullseye package/build/session setup. Requires network during provisioning; does not produce or flash a disk image.
- `verify/emulation-preparation.py [--gui]`: host integrity, selection, unpacking, reader and navigation checks. GUI checks require Tk and Pillow.
- `verify/pi-runtime.py`: target-side executable/core/content/free-space preflight; physical-board acceptance is separate.

## Storage and pocket booklet

- `build/storage-layout.py --card-bytes BYTES`: emits an aligned DOS/MBR plan without writing a disk. See [storage architecture](../docs/sd-card-architecture.md).
- `build/finalize-storage.py USERNAME`: on the separately partitioned ARMv6 target, seeds persistent settings/save paths, configures nofail data/swap, volatile caches/logs and distro initramfs overlay. Run once with applications stopped on a disposable pre-finalization image.
- `verify/storage-runtime.py`: target post-reboot read-only check; flags `--expect-temporary` and `--without-sd-swap` support failure-injection tests.
- `build-booklet.py`: active HTML master plus selected resource index to reading-order and Letter duplex PDFs. Default outputs are staging proofs; release mode validates mounted content and a completed verification record.
- `verify/storage-booklet.py`: host partition/EBR, browsing containment, index coverage and duplex mapping/dimensions regressions.
- `verify/booklet-render.py`: Poppler rendering of both PDFs and page contact sheets for visual inspection. See [booklet source and release process](../docs/booklet/README.md).

## WSL image assembly

The first testing build uses Ubuntu WSL2 with `qemu-user-static`, `dosfstools`, `rsync`, `fdisk`/`sfdisk`, `e2fsprogs`, Python 3, Git and XZ. Run these saved helpers from Linux; the image itself is ARMv6 Bullseye, not Ubuntu ARMHF.

1. `bash scripts/build/image-host-prepare.sh`: download the pinned official OS archive and verify its publisher SHA256.
2. `sudo bash scripts/build/image-host-init.sh`: create a new 52 GB regular image, format and mount its virtual partitions, copy the base system and prepare an ARM chroot. Existing workspaces/images are refused.
3. As root, run `QEMU_CPU=arm1176 chroot /var/tmp/apocalypi-image/root /bin/bash /project/scripts/build/image-target-provision.sh`. Save stdout/stderr under `build/logs/`. This installs/builds software and stages selected content. A failed pre-finalization source build may be resumed with `APOCALYPI_RESUME_BUILD=1` in the environment; use the same source lock and inspect the failure first.
4. `sudo bash scripts/build/image-host-finalize.sh`: install the checksum-pinned official ARMv6 Kiwix 3.8.2 binary using `image-host-kiwix.sh`, run headless reader checks in a loopback-only network namespace, record supplemental source commits, freeze static assets, configure persistent settings, generate the distro overlay initramfs and run `verify/image-structure.py`.
5. `sudo bash scripts/build/image-host-export.sh`: audit selected installed-file hashes, stop image-only signing agents, unmount virtual filesystems, require exclusive virtual-device access, run clean filesystem/partition checks, and compress/verify on Linux storage. `image-host-compress.sh` writes `build/storage/prepared-export.json` after XZ and SHA256 verification.
6. Use the root builder to export a verified artifact to `output/images/`.

Do not re-run finalization on a partially finalized image. These helpers operate on the exact image/loop devices recorded in `build/storage/image-host.env`; they do not accept a physical disk target. Physical Pi acceptance remains separate. See [Windows writing instructions](../docs/write-sd-card-windows.md).

### 52 GB boot repair

The externally shrunk first image changed MBR ID from `1a76a10b` to `1cd1a548`, leaving `root=PARTUUID=1a76a10b-02` stale. Fresh builds now select partition 2 by filesystem UUID, matching fstab, and use the profile's 52,000,000,000-byte target.

The repair also removes the stock `init=/usr/lib/raspberrypi-sys-mods/firstboot` hook, which attempts disk-ID changes and is unsuitable for the finalized RAM overlay. `verify/image-structure.py` rejects replacement init hooks. `verify/image-root-resolver.sh IMAGE` audits the boot selector and actual embedded UUID resolver read-only.
