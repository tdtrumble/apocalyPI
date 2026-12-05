# SD card architecture and recovery

The release target is the original ARMv6 Raspberry Pi Model B, including 256 MB boards, with a nominal 64 GB SD card. These choices are assembled in the testing image and have passed structural and offline filesystem checks; physical-board acceptance remains pending. The SD write-protection tab is not a protection mechanism for this device. Read-only mounts reduce filesystem damage; a failing SD controller or card can still affect every partition. Keep an independent image backup.

## Partition layout

Use a DOS/MBR table. The firmware-facing FAT32 boot partition is primary partition 1. Three primary filesystems plus an extended partition allow five filesystems without GPT. Sizes below are decimal MB/GB, rounded up to 1 MiB boundaries; actual card capacity controls the remainder.

| Number | Label | Approximate size | Filesystem and runtime use |
| --- | --- | --- | --- |
| 1 | APOBOOT | 512 MB | FAT32, `/boot`, read-only |
| 2 | APOROOT | 8 GB | ext4 lower root, read-only, with RAM overlayfs upper/work |
| 3 | APOLIB | 40 GB | ext4, `/opt/apocalypi/content`, `ro,noload`; library, original/source dependencies and ROMs |
| 4 | extended | remainder | MBR container only; no filesystem |
| 5 | APOSWAP | 2 GB | dedicated Linux swap partition, priority 10, optional |
| 6 | APODATA | remaining, about 1.48 GB in the 52 GB image | journaled ext4 at `/data`, writable, automatic fsck/replay, optional |

Generate an auditable plan without modifying any device:

```text
python scripts/build/storage-layout.py --card-bytes 52000000000
```

Use the actual image/card byte count (`blockdev --getsize64` on Linux) for production. The tool emits `build/storage/partitions.sfdisk` and `partitions.json`; it reserves space for logical-partition EBRs. It deliberately does not invoke sfdisk or format disks. Image assembly is still a Linux build-host step: apply the plan to a new image's loop device, format FAT32/ext4/swap with the labels above, mount the filesystems at their target paths, and copy the provisioned root/boot and selected payload. Do not apply this plan to the running card or a host disk. Match cmdline.txt's `root=UUID=...` to partition 2's filesystem UUID (also used by fstab); this survives changes to the MBR disk ID and retain the firmware files from the pinned base image. Disable/remove the base image's first-boot root expansion hook before capturing; it must never resize into APOLIB or the extended partition.

The final selected payload was remeasured on 26 November 2026 using the dependency-closed launcher copy plan and the actual ROM inventory. APOLIB receives 1,360 selected library/source files totaling 35,156,218,396 bytes, plus 33 ROMs totaling 58,392,576 bytes: **35,214,610,972 bytes (35.215 GB)** combined. The copy plan also includes a 15,946-byte catalog report on root; it is excluded from the APOLIB total. Build-host-only content is excluded.

APOLIB increases from 38 GB to **40 GB**, leaving about **4.785 GB before ext4 overhead**. Budget 1 GB for filesystem metadata, block rounding and other overhead, retain at least 1 GB actually free after staging, and leave the remaining approximately 2.785 GB as planning contingency. The overhead allowance is an estimate, not a measured filesystem size. Format this read-only payload with 0% reserved blocks, measure actual staged usage, and enforce the free-space gate before release. The old aggregate 48 GB payload ceiling and 10 GB free-space rule remain superseded. Increase the library partition and reduce data if actual measurements require it; the layout generator accepts `--library-bytes`.

At exactly 64,000,000,000 device bytes, alignment and EBR reservations leave **13,482,590,208 bytes** for APODATA before ext4 overhead (about 12.56 GiB). Its actual size follows the measured card capacity. Measure the 8 GB OS partition independently after installing desktop, readers and emulators; the provisional 6 GB installed OS/application allowance leaves roughly 2 GB before root filesystem overhead. Never include compiler caches or build trees in the released root.

## Finalization

1. Provision the pinned ARMv6/Bullseye OS and configure/test the gamepad using `scripts/build/provision-pi.sh`. Keep source builds on the build host or an external build volume; the final 8 GB root is not a source-compilation workspace.
2. Assemble the final partitioned image. Mount boot, root, library and writable data separately with the correct labels. Preserve the selected `content/source` and `content/library` relative structure under `/opt/apocalypi/content`; installed catalog/report files under `/opt/apocalypi/catalog` remain on root. The library filesystem must be clean before setting `noload`; replay or repair a dirty filesystem offline first.
3. On the assembled target, with ES and the desktop stopped and from a separate maintenance console, run `sudo python3 scripts/build/finalize-storage.py USERNAME`. It validates mounts/labels/journaling, stages ROMs into APOLIB, seeds settings, configures UUID-based fstab, disables swap files and unnecessary services, and enables the distro's initramfs overlay using `raspi-config nonint do_overlayfs 0`. It refuses a second finalization. Keep a disposable pre-finalization image for retries; configuration/move failures must be resolved there before release.
4. Reboot cleanly. Run `python3 scripts/verify/storage-runtime.py` and the hardware failure checks below. Verify the running root is overlayfs, the ext4 lower root is read-only, its upper/work storage is tmpfs, and `/boot` and APOLIB are separately read-only. Retain the exact raspi-config/kernel/initramfs versions. Its overlay implementation must be tested with this five-filesystem layout; a late remount alone is insufficient.
5. Capture the validated image and build the release booklet against its mounted contents. Physical first-boot firmware support is not established by host configuration tests.

The root entry in generated `fstab` uses `rw,noatime` for the visible RAM-backed overlay. The distro initramfs separately mounts the ext4 lower root read-only. Setting that `fstab` entry to `ro` would also make the visible overlay read-only when [systemd-remount-fs](https://www.freedesktop.org/software/systemd/man/latest/systemd-remount-fs.service.html) applies root mount options. The post-boot verifier checks that the visible overlay remains writable.

For an isolated ARM image chroot, `finalize-storage.py USERNAME --offline-kernel RELEASE` selects an installed Pi kernel when generating the distro overlay initramfs and enables services for the next boot without trying to start them on the build host. The normal target-board invocation remains unchanged.

## Writable application state

`apocalypi-state.service` waits for the optional `/data` mount attempt, then uses `/data/apocalypi` through a bind mount at `/var/lib/apocalypi`. It tests write access, prepares required settings and parses essential EmulationStation XML/RetroArch configuration before selecting persistent storage. Damaged essential configuration also selects the RAM fallback; corrupt data is retained for separate repair. If mounting, writing or preparing data fails, that same application path stays on a 24 MiB tmpfs. Essential settings are seeded from `/usr/share/apocalypi/state`; finalization limits that seed to 12 MiB, leaving room for temporary saves in the 24 MiB fallback. Neither fsck failure nor a missing data partition is a required boot dependency. Unrecoverable user data must be repaired from a separate machine; boot must not format or erase it automatically.

| Directory under `/var/lib/apocalypi` | Purpose |
| --- | --- |
| `saves/` | RetroArch battery-backed game saves |
| `savestates/` | RetroArch save states |
| `settings/` | EmulationStation input/settings, RetroPie configs, desktop `.config` and `.local` |
| `User Files/` | User-added documents, books, images and maps, separate from the curated library |

The user's `RetroPie/roms` points to APOLIB; the settings locations point into the state mount. Global RetroArch save paths point to the dedicated save folders; test that per-core/game overrides do not redirect them beside ROMs. The home folder has a `User Files` shortcut. Both launcher modes include a User Files entry and list one directory at a time. A/Enter/double-click opens; B/Esc returns. Directory search filters only that folder. There is no automatic indexing, categorization or curated-library integration. The native reader handles its supported formats; other files can be managed through the desktop file manager. Folder symlinks that escape User Files are omitted.

In fallback mode, the browser warns that files are temporary. RAM saves/settings disappear at shutdown and capacity is small; essential functionality takes priority over large user transfers. This is a boot-time fallback. A partition that fails after applications have opened files may require a clean restart to enter fallback; do not hot-switch live application filesystems.

## Memory and writes

`apocalypi-zram.service` detects Linux MemTotal and sets ZRAM's logical swap size to 50%, selecting LZ4 when the installed kernel offers it. Priority 100 precedes APOSWAP priority 10. ZRAM memory is allocated as used; compressed swap still consumes RAM. If ZRAM cannot initialize, its failed optional service does not prevent boot; likewise a missing SD swap partition is `nofail` with a bounded device wait. No disk swap files are enabled. Disable/mask dphys-swapfile so it cannot recreate one.

`/tmp` (24 MiB), `/var/tmp` (8 MiB), `/var/log` (8 MiB), `/var/cache` (8 MiB), volatile journald (4 MiB within log/runtime limits) and the root overlay hold temporary files, caches and nonessential logs. These are ceilings, not preallocated memory. `/run` is the distro tmpfs. Keep the library disk-backed. Review memory under real 256 MB workloads; avoid opening multiple readers, enable network services only when needed, and disable build-time update timers, syslog duplication, Avahi and triggerhappy in the release. Ethernet services needed by the selected OS are retained. Large PDF/image rendering and ZIM searching remain hardware acceptance risks.

## Required failure tests

- Verify normal persistence for controller mappings, a battery save, a save state and desktop settings across two cold boots.
- On a disposable image, remove/rename APODATA's UUID reference, then boot and run `storage-runtime.py --expect-temporary`. Browse an original reference and save a small temporary file; after reboot the file must disappear.
- Separately test a dirty recoverable ext4 journal and an unrecoverable data filesystem. Confirm automatic recovery where possible, bounded mount failure otherwise, no emergency-mode dependency, and an accessible library. Do not corrupt the only copy of user data.
- Remove the swap partition reference and run `storage-runtime.py --without-sd-swap`; test both data and swap absent together using both flags. ZRAM must remain active at priority 100, with no swap file.
- Check `/proc/swaps`, ZRAM disksize/compression, tmpfs upper/work storage, memory pressure and write activity. Repeat under low memory with both a 256 MB and a 512 MB revision if available.
- Test power interruption while writing a disposable save, restart, and confirm boot plus original library access. Complete a separate cold boot and orderly shutdown test with each supplied display/controller/power combination.

Sources checked 26 November 2026: [Linux ZRAM documentation](https://docs.kernel.org/admin-guide/blockdev/zram.html), [systemd mount dependency and nofail semantics](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html), [Raspberry Pi overlay configuration](https://www.raspberrypi.com/documentation/computers/configuration.html), and [raspi-config implementation](https://github.com/RPi-Distro/raspi-config). The selected Bullseye package version, rather than a newer distro's boot paths, must control final implementation testing.
