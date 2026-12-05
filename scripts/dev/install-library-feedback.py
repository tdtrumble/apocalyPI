#!/usr/bin/env python3
"""Install a validated content-only feedback bundle on a development card."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').exists():
        raise SystemExit('Development card and sudo required.')
    with args.archive.open('rb') as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
        assert digest.hexdigest() == args.sha256
    base = Path('/opt/apocalypi')
    backup = Path('/home/pi/apocalypi-emulator-build') / ('library-backup-' + time.strftime('%Y%m%d-%H%M%S'))
    with tarfile.open(args.archive) as archive:
        members = archive.getmembers()
        for member in members:
            rel = Path(member.name)
            if not member.isfile() or rel.is_absolute() or '..' in rel.parts or not member.name.startswith('content/'):
                raise ValueError('Invalid content member: ' + member.name)
            target = base / rel
            if not target.resolve().is_relative_to((base / 'content').resolve()):
                raise ValueError('Content target escapes library')
        required = sum(m.size for m in members)
        if shutil.disk_usage(base / 'content').free < required + 500_000_000:
            raise SystemExit('Insufficient library space')
        subprocess.run(['mount', '-o', 'remount,rw', str(base / 'content')], check=True)
        changed = []
        try:
            for member in members:
                target = base / member.name
                if target.exists():
                    saved = backup / member.name
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, saved)
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(target.name + '.feedback-part')
                with archive.extractfile(member) as src, temporary.open('wb') as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                temporary.chmod(0o644)
                temporary.replace(target)
                # Reader companions bind to the original PDF's modification
                # time as well as its size. Preserve tar timestamps on deploy.
                os.utime(target, (member.mtime, member.mtime))
                changed.append(member.name)
            subprocess.run(['sync'], check=True)
        finally:
            subprocess.run(['mount', '-o', 'remount,ro', str(base / 'content')], check=True)
        backup.mkdir(parents=True, exist_ok=True)
        (backup / 'receipt.json').write_text(json.dumps(dict(files=changed, archive_sha256=args.sha256), indent=2) + '\n')
        print('Installed', len(changed), 'library files; backup:', backup, flush=True)


if __name__ == '__main__':
    main()
