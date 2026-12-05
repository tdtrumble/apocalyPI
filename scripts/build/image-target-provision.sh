#!/bin/bash
# Run only inside the isolated ARM image chroot prepared by image-host-init.sh.
set -euo pipefail
[[ -d /project/image && -f /usr/bin/qemu-arm-static ]] || exit 1
export DEBIAN_FRONTEND=noninteractive
export QEMU_CPU=arm1176
export SUDO_USER=pi
export __platform=rpi1
export __has_kms=1
export __nodialog=1
export APOCALYPI_BUILD_JOBS=${APOCALYPI_BUILD_JOBS:-2}
if ! id pi >/dev/null 2>&1; then
    useradd -m -s /bin/bash -G sudo,adm,dialout,cdrom,audio,video,plugdev,games,users,input,netdev pi
fi
# Local autologin; no shared login password and SSH remains disabled.
passwd -l pi
printf 'pi ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/010_pi-nopasswd
chmod 440 /etc/sudoers.d/010_pi-nopasswd
hostname=apocalypi
printf '%s\n' "$hostname" > /etc/hostname
sed -i 's/127.0.1.1.*/127.0.1.1\tapocalypi/' /etc/hosts
# Never run the stock root-resize hook across our library/extended partitions.
sed -i -E 's@ ?init=/usr/lib/raspi-config/init_resize.sh@@g' /boot/cmdline.txt
systemctl disable resize2fs_once.service userconfig.service 2>/dev/null || true
rm -f /etc/init.d/resize2fs_once
touch /home/pi/.userconfig
chown pi:pi /home/pi/.userconfig
bash /project/scripts/build/provision-pi.sh
