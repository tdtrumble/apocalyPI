#!/usr/bin/env python3
"""Small allowlisted updates to a prepared development card over OpenSSH."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER_FILES = ['opt/apocalypi/' + name for name in ('controller_input.py', 'controller_setup.py')] + [
    'usr/share/apocalypi/' + name for name in ('gamecontrollerdb-usb.txt', 'gamecontrollerdb-LICENSE.txt', 'controller-profiles.json')]
SCOPES = {
    'launcher': ['opt/apocalypi/launcher.py', 'opt/apocalypi/catalog.json'] + CONTROLLER_FILES,
    'runtime': ['usr/local/bin/' + name for name in (
        'apocalypi-controller', 'apocalypi-controller-x', 'apocalypi-desktop',
        'apocalypi-session', 'apocalypi-session-x', 'apocalypi-message',
        'apocalypi-diagnostics', 'apocalypi-input-defaults', 'apocalypi-display')] + [
            'usr/share/apocalypi/input-defaults.xml', 'usr/share/apocalypi/navit-layout.xml',
            'usr/share/apocalypi/navit-layout-COPYING.txt', 'usr/share/apocalypi/navit-layout-GPL-2.txt',
            'usr/local/bin/apocalypi-controller-setup'] + CONTROLLER_FILES,
    'controllers': ['opt/apocalypi/launcher.py', 'usr/local/bin/apocalypi-input-defaults', 'usr/local/bin/apocalypi-controller-x',
        'usr/local/bin/apocalypi-controller-setup', 'usr/local/bin/apocalypi-session-x',
        'usr/share/apocalypi/input-defaults.xml'] + CONTROLLER_FILES,
    'artwork': ['etc/emulationstation/themes/carbon/apocalypi/theme.xml',
        'etc/emulationstation/themes/carbon/apocalypi/art/library.png'],
}


def bundle(destination, scope):
    records = []
    with tarfile.open(destination, 'w:gz') as archive:
        for name in SCOPES[scope]:
            data = (ROOT / 'image/overlay' / name).read_bytes()
            # Shell scripts edited on Windows must remain usable on Linux.
            if name.startswith('usr/local/bin/'):
                data = data.replace(b'\r\n', b'\n')
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
            records.append({'path': name, 'bytes': len(data),
                            'sha256': hashlib.sha256(data).hexdigest()})
        receipt = json.dumps({'scope': scope, 'files': records}, indent=2).encode()
        info = tarfile.TarInfo('receipt.json')
        info.size = len(receipt)
        archive.addfile(info, io.BytesIO(receipt))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True, help='pi@IPv4-address or pi@hostname')
    parser.add_argument('--scope', choices=SCOPES, default='launcher')
    parser.add_argument('--restart', choices=('none', 'library', 'session'), default='none',
        help='library closes the catalog; reopen it from ES/desktop. session restarts X and ES.')
    parser.add_argument('--identity', type=Path)
    parser.add_argument('--plan', action='store_true', help='List payload without connecting')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-z_][a-z0-9_-]*@[A-Za-z0-9][A-Za-z0-9.-]*', args.host):
        parser.error('Use username@IPv4-address or username@hostname')
    if args.scope == 'launcher' and not (ROOT / 'image/overlay/opt/apocalypi/catalog.json').is_file():
        parser.error('Generate the local catalog first with scripts/prepare/launcher-catalog.py')
    identity = ['-i', str(args.identity.resolve())] if args.identity else []
    ssh = ['ssh', *identity, args.host]
    with tempfile.TemporaryDirectory(prefix='apocalypi-push-') as temporary:
        archive = Path(temporary) / 'update.tar.gz'
        records = bundle(archive, args.scope)
        for record in records:
            print(f"{record['bytes']:>9}  /{record['path']}", flush=True)
        if args.plan:
            return
        # Refuse a release card before uploading or changing anything.
        subprocess.run(ssh + ['test -f /etc/apocalypi-development-card'], check=True)
        remote = subprocess.check_output(ssh + ['mktemp -d /tmp/apocalypi-dev.XXXXXXXX'], text=True).strip()
        if not re.fullmatch(r'/tmp/apocalypi-dev\.[A-Za-z0-9]+', remote):
            raise RuntimeError('Unexpected remote staging directory')
        try:
            subprocess.run(['scp', *identity, str(archive), str(Path(__file__).with_name('apply_update.py')),
                            f'{args.host}:{remote}/'], check=True)
            command = ['sudo', '-n', 'python3', remote + '/apply_update.py',
                       remote + '/update.tar.gz', '--restart', args.restart]
            subprocess.run(ssh + [shlex.join(command)], check=True)
        finally:
            subprocess.run(ssh + ['rm -rf -- ' + shlex.quote(remote)], check=False)


if __name__ == '__main__':
    main()
