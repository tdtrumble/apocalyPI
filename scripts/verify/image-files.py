#!/usr/bin/env python3
"""Audit a mounted image against its staging plan and publish actual file hashes."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mounted_root', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'output/images/content-manifest.json')
    args = parser.parse_args()
    plan = json.loads((ROOT / 'content/metadata/image-content-plan.json').read_text())
    assert not plan['missing'] and not plan['blocked_links']
    inventory = json.loads((ROOT / 'content/metadata/manifest.json').read_text())['items']
    source_hashes = {item['original_path']: item['sha256'] for item in inventory
                     if item.get('original_path') and item.get('sha256')}
    roms = json.loads((ROOT / 'content/metadata/rom-inventory.json').read_text())['files']
    files = []
    for item in plan['files']:
        relative = 'opt/apocalypi/' + item['destination']
        target = args.mounted_root / relative
        assert target.stat().st_size == item['bytes'], relative
        checksum = digest(target)
        if item['source'] in source_hashes:
            assert checksum == source_hashes[item['source']], relative
        files.append(dict(path='/' + relative, bytes=target.stat().st_size, sha256=checksum))
    for item in roms:
        relative = 'opt/apocalypi/content/roms/' + item['destination']
        target = args.mounted_root / relative
        assert target.stat().st_size == item['bytes'], relative
        checksum = digest(target)
        assert checksum == item['sha256'], relative
        files.append(dict(path='/' + relative, bytes=item['bytes'], sha256=checksum))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dict(schema_version=1, files=files,
        total_bytes=sum(item['bytes'] for item in files),
        note='Actual installed content and ROM hashes; catalog reports reside on root.'), indent=2)+'\n')
    print(json.dumps(dict(verified_files=len(files), bytes=sum(item['bytes'] for item in files))))


if __name__ == '__main__':
    main()
