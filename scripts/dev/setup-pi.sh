#!/bin/bash
# Run locally on a dedicated development card, first before and then after reboot.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run with sudo.'; exit 1; }
[[ -f /etc/apocalypi-storage.conf ]] || { echo 'Expected an apocalyPI card.'; exit 1; }
if [[ $(findmnt -n -o FSTYPE /) == overlay ]]; then
    echo 'Disabling the RAM root overlay on this DEVELOPMENT card.'
    mount -o remount,rw /boot
    # raspi-config's disable_overlayfs removes the initramfs too. This image
    # uses its UUID resolver even without overlayfs, so retain it and select
    # the initramfs's normal local-root boot path instead.
    python3 - <<'PY'
from pathlib import Path
import re
boot = Path('/boot')
config = (boot / 'config.txt').read_text()
images = re.findall(r'^\s*initramfs\s+(\S+)', config, re.M)
assert images and all((boot / name).is_file() for name in images), \
    'Missing initramfs configuration or file; repair boot before proceeding'
cmdline = boot / 'cmdline.txt'
text = cmdline.read_text()
tokens = text.split()
assert 'boot=overlay' in tokens, 'Expected overlay boot selector'
assert sum(token.startswith('root=') for token in tokens) == 1, 'Expected one root selector'
backup = boot / 'cmdline.txt.pre-apocalypi-development'
if not backup.exists():
    backup.write_text(text)
cmdline.write_text(' '.join(token for token in tokens if token != 'boot=overlay') + '\n')
PY
    sync
    echo 'Run sudo reboot, then run this script again with your public-key path.'
    exit 0
fi
[[ $(findmnt -n -o OPTIONS /) == *rw* ]] || { echo 'Root must be writable.'; exit 1; }
key=${1:?Usage: sudo bash setup-pi.sh /path/to/id_ed25519.pub [username]}
account=${2:-pi}
[[ $account =~ ^[a-z_][a-z0-9_-]*$ ]] || exit 1
id "$account" >/dev/null
python3 - "$key" <<'PY'
import base64, pathlib, sys
lines = pathlib.Path(sys.argv[1]).read_text().strip().splitlines()
assert len(lines) == 1, 'Supply one OpenSSH public key, never a private key'
parts = lines[0].split()
assert len(parts) >= 2 and parts[0] in ('ssh-ed25519', 'ssh-rsa', 'ecdsa-sha2-nistp256')
base64.b64decode(parts[1], validate=True)
PY
home=$(getent passwd "$account" | cut -d: -f6)
install -d -m 700 -o "$account" -g "$(id -gn "$account")" "$home/.ssh"
touch "$home/.ssh/authorized_keys"
line=$(cat "$key")
grep -qxF "$line" "$home/.ssh/authorized_keys" || printf '%s\n' "$line" >> "$home/.ssh/authorized_keys"
chown "$account:$(id -gn "$account")" "$home/.ssh/authorized_keys"
chmod 600 "$home/.ssh/authorized_keys"
install -d /etc/ssh/sshd_config.d
cat > /etc/ssh/sshd_config.d/00-apocalypi-development.conf <<EOF
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers $account
EOF
grep -Eq '^Include /etc/ssh/sshd_config.d/\*\.conf' /etc/ssh/sshd_config || {
    echo 'Expected Bullseye sshd_config Include directive. Inspect SSH configuration.'; exit 1;
}
ssh-keygen -A
# The service normally creates this through RuntimeDirectory, but our
# pre-start configuration check runs before the service has ever started.
install -d -m 0755 -o root -g root /run/sshd
/usr/sbin/sshd -t
sudo -u "$account" sudo -n true || { echo 'The update helper needs the image default passwordless sudo.'; exit 1; }
systemctl unmask ssh.service
systemctl enable ssh.service
systemctl restart ssh.service
touch /etc/apocalypi-development-card
echo 'Development card ready. Ethernet addresses:'
hostname -I
echo 'Compare this SSH host-key fingerprint on the PC connection prompt:'
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
