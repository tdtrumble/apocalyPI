#!/usr/bin/env python3
"""Verify and unpack the collected sources into RetroPie module build directories."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile


def unpack(archive, destination):
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        prefix = members[0].name.split('/')[0]
        for member in members:
            parts = Path(member.name).parts
            if not parts or parts[0] != prefix or '..' in parts:
                raise ValueError(f'Unsafe archive member: {member.name}')
            if member.isdev() or member.isfifo():
                raise ValueError('Unexpected archive special file')
            if member.issym() or member.islnk():
                link = Path(member.name).parent / member.linkname
                resolved = (destination / link).resolve()
                if not resolved.is_relative_to(destination.resolve()):
                    raise ValueError('Archive link escapes extraction directory')
        scratch = destination / '.unpack'
        if scratch.exists():
            raise ValueError(f'Previous incomplete unpack: {scratch}')
        scratch.mkdir()
        # RetroArch contains paths longer than MAX_PATH; preserve them on a Windows build host.
        extraction_path = ('\\\\?\\' + str(scratch.resolve())) if os.name == 'nt' else scratch
        tar.extractall(extraction_path)
        source = scratch / prefix
        for child in source.iterdir():
            target = destination / child.name
            if target.exists():
                raise ValueError(f'Destination is not empty: {target}')
            shutil.move(str(child), str(target))
        source.rmdir()
        scratch.rmdir()


def seed(root, setup):
    lock = json.loads((root / 'image/emulation-sources.lock.json').read_text())
    archives = lock['archives']
    for entry in archives:
        archive = root / entry['path']
        with archive.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest() if hasattr(hashlib, 'file_digest') else hashlib.sha256(stream.read()).hexdigest()
        if digest != entry['sha256']:
            raise ValueError(f'Source digest mismatch: {archive}')
    locations = {}
    for entry in archives:
        if entry['parent']:
            target = locations[entry['parent']] / entry['module_path']
        elif entry['id'] == 'retropie-setup':
            target = setup
        elif entry['id'] == 'es-theme-carbon':
            target = setup / 'apocalypi-theme-carbon'
        else:
            target = setup / 'tmp/build' / entry['id']
        unpack(root / entry['path'], target)
        locations[f'{entry["repo"]}@{entry["commit"]}'] = target
    # Source steps are intentionally skipped by provision-pi.sh; dependencies may still download.
    return lock


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('setup', type=Path)
    args = parser.parse_args()
    seed(Path(__file__).resolve().parents[2], args.setup.resolve())
