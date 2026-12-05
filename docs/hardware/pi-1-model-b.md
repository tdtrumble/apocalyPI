# Raspberry Pi 1 Model B hardware and Linux support

Hardware assumption: the original Raspberry Pi Model B, also called Pi 1 Model B, rather than the later Model B+. Sources checked on 2026-11-20. Compatibility below is documented by the distributions; this project has not yet boot-tested a board.

## Storage

The original Model B uses a **full-size SD card** for boot files, the operating system, and normally the root filesystem. Its card socket is on the underside of the board and the card protrudes from the edge. A microSD card in a passive full-size SD adapter can be used in that socket. Model B+ changed to a microSD socket.

The board has no built-in eMMC storage. USB storage can hold the reference library or a separately configured root filesystem. Keep an SD boot card in the initial design: the original Model B does not have the newer models' standalone USB mass-storage boot workflow. The Raspberry Pi project documents a special `bootcode.bin` SD-card approach for older boards, but it is unnecessary for the first build.

Sources: [Raspberry Pi classic-board documentation](https://www.raspberrypi.com/documentation/computers/sbcs.html), [getting started and storage](https://www.raspberrypi.com/documentation/computers/getting-started.html), and [older-board USB boot explanation](https://www.raspberrypi.com/news/pi-3-booting-part-i-usb-mass-storage-boot/).

## Compute and connectivity

- BCM2835 with a 700 MHz single-core ARM11 CPU using the 32-bit ARMv6 instruction set.
- 256 MB or 512 MB RAM depending on board revision. Size the first software experiment for the 256 MB case until the board is identified.
- Two USB 2.0 ports and 100BASE-T Ethernet; no built-in Wi-Fi or Bluetooth.
- A Wi-Fi hotspot requires a compatible USB Wi-Fi adapter and access-point driver support. Wired Ethernet is the initial networking baseline.

Sources: [classic-board specifications](https://www.raspberrypi.com/documentation/computers/sbcs.html) and [Raspberry Pi CPU architecture table](https://www.raspberrypi.com/news/raspberry-pi-os-64-bit/).

## Linux distributions with documented support

| Distribution | Correct image or architecture | Evidence | Project assessment |
| --- | --- | --- | --- |
| Raspberry Pi OS Lite 32-bit | Raspberry Pi OS 32-bit, Lite variant | The [official downloads page](https://www.raspberrypi.com/software/operating-systems/) lists the 32-bit family as compatible with all Raspberry Pi models. | Provisional first choice for package availability and Pi-specific support. |
| DietPi | Raspberry Pi 1/Zero ARMv6 image | The [supported hardware page](https://dietpi.com/docs/hardware/) explicitly lists Pi 1 Model A, A+, B, and B+. | Viable lean alternative; complete and test provisioning before offline deployment. |
| Alpine Linux | Raspberry Pi edition, `armhf` | The [downloads page](https://alpinelinux.org/downloads/) specifies first-generation Pis for armhf; the [installation handbook](https://docs.alpinelinux.org/user-handbook/0.1a/Installing/medium.html) defines armhf as ARMv6 with hardware floating point. | Viable lightweight option; musl and application packaging need separate verification. |
| Tiny Core Linux piCore | 32-bit piCore; the verified release announcement is piCore 15.0 | The [maintainer announcement](https://forum.tinycorelinux.net/index.php?topic=27338.0) says the 32-bit image should run on all Pi boards. | Documented compatible release; more custom work for persistence and application packaging. This is not a claim that 15.0 is the latest release. |

These are not interchangeable with generic ARM images. In particular, Debian's ordinary `armhf` port targets ARMv7, while Raspbian-derived ARMv6 packages use the same architecture label. ARM64/aarch64 images cannot run on the Pi 1. See the [Debian Raspberry Pi architecture notes](https://wiki.debian.org/RaspberryPi).

## Storage planning

The target is a nominal 64 GB SD card. The acquired June 2026 full English Wikipedia archive measures 52.69 GB and is excluded from this target; retain it on the build host. A focused replacement is selected. The [SD architecture](../sd-card-architecture.md) allocates about 40 GB to protected library/ROMs, 8 GB to root, 512 MB to boot and 2 GB to swap, with remaining writable data; this supersedes the old 48 GB aggregate payload and 10 GB free-space targets. See [capacity planning](../../catalog/materials.md#capacity-planning) for allowances. Final compatibility requires measuring the assembled filesystem and testing the actual card.

The initial target uses one partitioned 64 GB SD card; an external library drive would require a separately validated profile. Test the actual card, adapter, power supply, and filesystem before selecting a release layout. Large ZIM files must be stored on a filesystem that supports files larger than 4 GiB, such as ext4; the FAT boot partition is only for boot files.
