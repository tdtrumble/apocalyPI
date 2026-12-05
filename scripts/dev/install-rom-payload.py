#!/usr/bin/env python3
"""Install an add-only, hash-checked ROM payload on the marked development card."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def main():
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').is_file():
        raise RuntimeError('Expected sudo on the marked development card')
    library = Path('/opt/apocalypi/content')
    if not os.path.ismount(library):
        raise RuntimeError('Expected a separately mounted library')
    root = library / 'roms'
    # Both /tmp and /var/tmp are small RAM filesystems on this card.
    staging_root = Path('/var/lib/apocalypi-dev/staging')
    staging_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rom-', dir=staging_root) as temporary:
        stage = Path(temporary)
        with tarfile.open(sys.argv[1]) as archive:
            receipt = json.load(archive.extractfile('receipt.json'))
            records = {row['destination']: row for row in receipt['files']}
            if len(records) != len(receipt['files']):
                raise ValueError('Duplicate payload destinations')
            if set(archive.getnames()) != set(records) | {'receipt.json'}:
                raise ValueError('Payload differs from receipt')
            pending = []
            for name, row in records.items():
                relative = Path(name)
                if relative.is_absolute() or '..' in relative.parts or relative.parts[0] not in {'gb', 'gbc', 'nes', 'gamegear', 'pcengine'}:
                    raise ValueError('Invalid ROM path')
                member = archive.getmember(name)
                if not member.isfile() or member.size != row['bytes']:
                    raise ValueError('Invalid payload member')
                target = root / relative
                if not target.resolve().is_relative_to(root.resolve()):
                    raise ValueError('ROM path escapes library')
                staged = stage / relative
                staged.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, staged.open('wb') as destination:
                    shutil.copyfileobj(source, destination)
                if digest(staged) != row['sha256']:
                    raise ValueError('Payload hash mismatch')
                if target.exists():
                    if not target.is_file() or digest(target) != row['sha256']:
                        raise ValueError('Refusing to overwrite different existing ROM: ' + name)
                else:
                    pending.append((staged, target))
        if shutil.disk_usage(library).free < sum(p.stat().st_size for p, _ in pending) + 100_000_000:
            raise RuntimeError('Insufficient library headroom')
        options = subprocess.check_output(['findmnt', '-n', '-o', 'OPTIONS', str(library)], text=True).strip().split(',')
        was_readonly = 'ro' in options
        try:
            if was_readonly:
                subprocess.run(['mount', '-o', 'remount,rw', str(library)], check=True)
            for staged, target in pending:
                target.parent.mkdir(parents=True, exist_ok=True)
                part = target.with_name(target.name + '.apocalypi-part')
                if part.exists():
                    raise RuntimeError('Previous incomplete upload: ' + str(part))
                try:
                    with staged.open('rb') as source, part.open('xb') as destination:
                        shutil.copyfileobj(source, destination)
                        destination.flush(); os.fsync(destination.fileno())
                    part.chmod(0o644)
                    os.replace(part, target)
                finally:
                    part.unlink(missing_ok=True)
            for name, row in records.items():
                if digest(root / name) != row['sha256']:
                    raise RuntimeError('Installed ROM hash mismatch: ' + name)
        finally:
            if was_readonly:
                subprocess.run(['mount', '-o', 'remount,ro', str(library)], check=True)
        report = Path('/var/lib/apocalypi-dev/rom-install-receipt.json')
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(receipt, indent=2) + '\n')
        print(f'Installed {len(pending)} new ROMs; verified {len(records)} hashes; read-only library restored={was_readonly}', flush=True)


if __name__ == '__main__':
    main()
