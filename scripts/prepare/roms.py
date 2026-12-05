#!/usr/bin/env python3
"""Inventory user-provided ROMs and optionally copy them to the image user directory."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[2]
FORMATS = {'gb': {'.gb', '.zip', '.7z'}, 'gbc': {'.gbc', '.zip', '.7z'},
           'nes': {'.nes', '.zip', '.7z'}, 'gamegear': {'.gg', '.zip', '.7z'},
           'pcengine': {'.pce', '.zip', '.7z'}}
SYSTEM_NAMES = {'gb': 'Game Boy', 'gbc': 'Game Boy Color', 'nes': 'Nintendo Entertainment System',
                'gamegear': 'Sega Game Gear', 'pcengine': 'TurboGrafx-16'}


def write_catalog(files, root=ROOT):
    """Publish the local collection separately from publisher recommendations."""
    systems = []
    lines = ['# ROM collection', '', f'Inventoried {date.today().isoformat()}. '
        'Generated from `content/roms/` by `python scripts/prepare/roms.py`.', '',
        'These files are present on the build computer; Pi launch, performance and save tests are pending.', '',
        f'**{len(files)} ROM files; {sum(f["bytes"] for f in files):,} bytes total.**', '']
    for system, name in SYSTEM_NAMES.items():
        games = []
        for file in files:
            if file['system'] != system:
                continue
            title = re.sub(r'\s*\([^)]*\)|\s*\[[^]]*\]', '', Path(file['source']).stem).strip()
            if title.startswith('Legend of Zelda, The - '):
                title = 'The Legend of Zelda: ' + title[len('Legend of Zelda, The - '):]
            games.append({'title': title, **file})
        systems.append({'id': system, 'name': name, 'games': games})
        lines.extend([f'## {name} ({len(games)})', '', '| Game | File |', '| --- | --- |'])
        for game in games:
            lines.append(f'| {game["title"].replace("|", "&#124;")} | '
                f'`{game["destination"].split("/", 1)[1]}` |')
        lines.append('')
    directory = root / 'catalog'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'roms.json').write_text(json.dumps({'inventoried_on': date.today().isoformat(),
        'total_files': len(files), 'total_bytes': sum(f['bytes'] for f in files),
        'runtime_status': 'Pi hardware testing pending.', 'systems': systems}, indent=2) + '\n', encoding='utf-8')
    (directory / 'roms.md').write_text('\n'.join(lines), encoding='utf-8')


def inventory(root=ROOT):
    files = []
    for system, formats in FORMATS.items():
        directory = root / 'content/roms' / system
        directory.mkdir(parents=True, exist_ok=True)
        for path in sorted(directory.rglob('*')):
            if path.is_file() and path.suffix.lower() in formats:
                if not path.resolve().is_relative_to(directory.resolve()):
                    raise ValueError('ROM symlink points outside its system directory')
                digest = hashlib.sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        digest.update(block)
                files.append({'system': system, 'source': path.relative_to(root).as_posix(),
                    'destination': system + '/' + path.relative_to(directory).as_posix(),
                    'bytes': path.stat().st_size, 'sha256': digest.hexdigest()})
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path)
    args = parser.parse_args()
    files = inventory()
    (ROOT / 'content/metadata/rom-inventory.json').write_text(json.dumps({'files': files,
        'note': 'Only user-provided ROMs. No game ROMs or BIOS files are downloaded.'}, indent=2) + '\n')
    write_catalog(files)
    if args.target:
        for file in files:
            target = args.target / file['destination']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / file['source'], target)
    print(f'{len(files)} ROM files; {sum(f["bytes"] for f in files)} bytes')
