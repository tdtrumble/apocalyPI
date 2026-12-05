# Write the apocalyPI image from Windows

## Image status and required card

The testing image has completed its build, filesystem checks, content audit and source/export SHA256 verification. `SHA256SUMS` identifies the finished image. Physical Pi acceptance remains pending; do not flash a `.part` file.

The repaired artifact is `apocalypi-pi1b-2026-11-27-52gb-testing.img` for the original Raspberry Pi 1 Model B. It selects root by filesystem UUID, correcting the missing-PARTUUID boot failure after external shrinking changed the disk ID. The stock first-boot init hook is removed so it cannot attempt disk-ID changes on the finalized overlay system. It remains a hardware-test image until cold-boot, display, controller, reader and recovery checks pass. It contains the locally supplied ROMs and books; retain it as a personal image unless redistribution rights have been established.

Use a nominal **64 GB or larger SD card** whose actual capacity is at least **52,000,000,000 bytes**. A microSD card in a full-size SD adapter works with the original Model B. The image uses exactly 52 decimal GB (about 48.43 GiB). Larger cards work but their extra capacity is initially unused; do not use a generic root-expansion tool on this partition layout.

The image contains a 512 MB boot partition, 8 GB root, 40 GB library/ROMs, 2 GB swap and approximately 1.48 GB writable data, before filesystem overhead. The extended partition is only a container for swap and data.

## Write the completed image

1. Install the Windows version of [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. Connect the SD card using a card reader. Copy off anything you need: writing an image erases the entire selected card.
3. Optionally check the image checksum in PowerShell. From the checkout’s `output/images/` directory, run `Get-FileHash .\apocalypi-pi1b-2026-11-27-52gb-testing.img -Algorithm SHA256` and compare it with the matching filename in `SHA256SUMS`. Hash the exact file named in SHA256SUMS.
4. Open Raspberry Pi Imager. Select the original Raspberry Pi model if it asks for a device. In the operating-system selection, choose **Use custom** and select the completed `.img.xz` (or the decompressed `.img`). Do not select a stock Raspberry Pi OS image in place of apocalyPI.
5. Select the SD card by its capacity/model. Check carefully that this is the removable card you intend to erase.
6. Skip OS customization if offered. This custom image supplies its own session, storage and account configuration. The local account is `pi`, with console autologin and passwordless local sudo; its login password is locked and SSH is disabled.
7. Write the image and allow verification to finish. Approve the Windows administrator prompt if requested.
8. Eject the card safely. If Windows offers to format an unfamiliar partition, **cancel**; Windows cannot browse the Linux partitions normally.

These steps follow the official [Raspberry Pi installation instructions](https://www.raspberrypi.com/documentation/computers/getting-started.html#install-an-operating-system). Interface wording may vary by Imager version.

## First boot and useful checks

1. With the Pi powered off, insert the card and connect HDMI, keyboard and a wired USB controller if available. Connect the normal power supply last.
2. Check that EmulationStation appears. Open **apocalyPI Library**, read a PDF, search Wikipedia and open a map. Close the library to return to EmulationStation.
3. Launch one game, check sound/controller input and create a save. Use the configured hotkey to exit the game.
4. Quit EmulationStation to open the desktop. Open the library shortcut and check keyboard/mouse navigation.
5. Shut down through the interface, wait for shutdown, and restart. Check that the save and controller settings persist. Repeat ordinary use with Ethernet disconnected to verify offline operation.

Report the board revision/RAM if known, display, controller, any visible error text and which step failed. A photo of the screen is useful for boot or display errors. These physical checks are the most useful small manual contribution: they establish behavior that host emulation cannot verify.

## Recover or reuse the card

Keep the original compressed image and checksum on the Windows PC. Rewriting it restores the operating system and curated library but also erases saves, settings and User Files on the card. Back up those writable files before rewriting when they are accessible. To reuse the card for another purpose, Raspberry Pi Imager's erase option can remove the Linux layout; that also erases all data.
