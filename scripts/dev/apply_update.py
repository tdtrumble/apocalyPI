#!/usr/bin/env python3
"""Target-side verified installation; invoked by push_to_pi.py via sudo."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tarfile
import tempfile

# Keep this independent of uploaded metadata. Never extract an archive as root.
ALLOWED = {
    'opt/apocalypi/launcher.py', 'opt/apocalypi/catalog.json',
    'opt/apocalypi/controller_input.py', 'opt/apocalypi/controller_setup.py',
    'usr/local/bin/apocalypi-controller-setup',
    'usr/share/apocalypi/gamecontrollerdb-usb.txt', 'usr/share/apocalypi/gamecontrollerdb-LICENSE.txt',
    'usr/share/apocalypi/controller-profiles.json',
    *('usr/local/bin/' + name for name in ('apocalypi-controller', 'apocalypi-controller-x',
        'apocalypi-desktop', 'apocalypi-session', 'apocalypi-session-x',
        'apocalypi-message', 'apocalypi-diagnostics', 'apocalypi-input-defaults', 'apocalypi-display')),
    'usr/share/apocalypi/input-defaults.xml',
    'usr/share/apocalypi/navit-layout.xml', 'usr/share/apocalypi/navit-layout-COPYING.txt',
    'usr/share/apocalypi/navit-layout-GPL-2.txt',
    'etc/emulationstation/themes/carbon/apocalypi/theme.xml',
    'etc/emulationstation/themes/carbon/apocalypi/art/library.png',
}
NEW_FILES = {'usr/local/bin/apocalypi-input-defaults', 'usr/share/apocalypi/input-defaults.xml', 'usr/local/bin/apocalypi-display',
             'opt/apocalypi/controller_input.py', 'opt/apocalypi/controller_setup.py',
             'usr/local/bin/apocalypi-controller-setup', 'usr/share/apocalypi/gamecontrollerdb-usb.txt',
             'usr/share/apocalypi/gamecontrollerdb-LICENSE.txt', 'usr/share/apocalypi/controller-profiles.json',
             'usr/share/apocalypi/navit-layout.xml', 'usr/share/apocalypi/navit-layout-COPYING.txt',
             'usr/share/apocalypi/navit-layout-GPL-2.txt'}


def read_payload(archive):
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        names = [m.name for m in members]
        if len(set(names)) != len(names) or any(not m.isfile() for m in members):
            raise ValueError('Duplicate or non-file archive member')
        if set(names) - (ALLOWED | {'receipt.json'}):
            raise ValueError('Path outside development update allowlist')
        if any(m.size > 16 * 1024 * 1024 for m in members):
            raise ValueError('Unexpectedly large update file')
        receipt = json.load(tar.extractfile('receipt.json'))
        records = receipt['files']
        if len({r['path'] for r in records}) != len(records):
            raise ValueError('Duplicate receipt record')
        if {r['path'] for r in records} != set(names) - {'receipt.json'}:
            raise ValueError('Receipt does not match payload')
        payload = {}
        for record in records:
            data = tar.extractfile(record['path']).read()
            if len(data) != record['bytes'] or hashlib.sha256(data).hexdigest() != record['sha256']:
                raise ValueError('Payload checksum mismatch: ' + record['path'])
            python_script = data.startswith(b'#!') and b'python' in data.splitlines()[0]
            if record['path'].endswith('.py') or python_script:
                compile(data, record['path'], 'exec')
            if record['path'].startswith('usr/local/bin/') and not python_script:
                subprocess.run(['bash', '-n'], input=data, check=True)
            payload[record['path']] = data
    return receipt, payload


def validate_catalog(data, base=Path('/opt/apocalypi')):
    """A code-only update cannot publish references to unstaged content."""
    base = base.resolve()
    missing = []
    for entry in json.loads(data)['entries']:
        for file in entry['files']:
            path = (base / file['path']).resolve()
            if not path.is_relative_to(base) or not path.is_file():
                missing.append(file['path'])
    if missing:
        raise ValueError(f'Catalog references {len(missing)} unavailable files. Stage content before deploying the catalog: '
                         + ', '.join(missing[:5]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--restart', choices=('none', 'library', 'session'), default='none')
    args = parser.parse_args()
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').is_file():
        raise RuntimeError('Expected sudo on a prepared development card')
    if subprocess.check_output(['findmnt', '-n', '-o', 'FSTYPE', '/'], text=True).strip() == 'overlay':
        raise RuntimeError('Root is still a RAM overlay; rerun setup')
    receipt, payload = read_payload(args.archive)
    if 'opt/apocalypi/catalog.json' in payload:
        validate_catalog(payload['opt/apocalypi/catalog.json'])
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    backup = Path('/var/lib/apocalypi-dev/updates') / stamp
    backup.mkdir(parents=True)
    # Validate the complete payload before touching installed files. Back up all originals.
    for name in payload:
        target = Path('/') / name
        if target.resolve() != target or (not target.is_file() and name not in NEW_FILES):
            raise ValueError('Expected an existing regular installed path: ' + name)
        saved = backup / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.copy2(target, saved)
    installed = []
    try:
        for name, data in payload.items():
            target = Path('/') / name
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
                staged = Path(stream.name)
                try:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                    staged.chmod(0o755 if name.startswith('usr/local/bin/') else 0o644)
                    os.replace(staged, target)
                finally:
                    staged.unlink(missing_ok=True)
            installed.append(name)
    except Exception:
        for name in installed:
            if (backup / name).exists():
                shutil.copy2(backup / name, Path('/') / name)
            else:
                (Path('/') / name).unlink(missing_ok=True)
        raise
    (backup / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('Installed and verified. Previous files: ' + str(backup), flush=True)
    if args.restart == 'session':
        print('Restarting tty1: closes games/readers and returns to EmulationStation.', flush=True)
        subprocess.run(['systemctl', 'restart', 'getty@tty1.service'], check=True)
    elif args.restart == 'library':
        uid = int(os.environ['SUDO_UID'])
        for proc in Path('/proc').iterdir():
            if not proc.name.isdigit():
                continue
            try:
                argv = (proc / 'cmdline').read_bytes().split(b'\0')
                if proc.stat().st_uid == uid and b'/opt/apocalypi/launcher.py' in argv:
                    os.kill(int(proc.name), signal.SIGTERM)
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                pass
        print('Catalog closed. Reopen Library from ES or the desktop to use the update.')
    else:
        print('Close and reopen the affected application to use the update.')


if __name__ == '__main__':
    main()
