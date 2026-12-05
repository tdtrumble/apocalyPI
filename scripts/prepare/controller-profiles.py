#!/usr/bin/env python3
"""Bundle first-party Linux USB mappings; wireless remains a separate rollout."""
from pathlib import Path
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'build/work'
OUT = ROOT / 'image/overlay/usr/share/apocalypi'
PRODUCTS = {'5e04': {'8e02', 'd102', 'dd02', 'ea02', 'e302', '000b', '120b'},
            '4c05': {'c405', 'cc09', 'e60c', 'f20d'}}


def main():
    data = (WORK / 'gamecontrollerdb.txt').read_bytes()
    sha = json.loads((WORK / 'gamecontrollerdb-commit.json').read_text())['sha']
    lines = []
    for line in data.decode().splitlines():
        if not line or line.startswith('#'):
            continue
        guid, name, *fields = line.split(',')
        if (guid.startswith('0300') and guid[8:12] in PRODUCTS and guid[16:20] in PRODUCTS[guid[8:12]]
                and ('platform:Linux' in fields) and name.startswith(('Microsoft Xbox', 'PS4 Controller', 'PS5 Controller'))
                and 'Wireless' not in name):
            lines.append(line)
    assert lines and len({line.split(',')[0] for line in lines}) == len(lines)
    OUT.mkdir(parents=True, exist_ok=True)
    destination = OUT / 'gamecontrollerdb-usb.txt'
    destination.write_text('# Selected/altered subset of SDL_GameControllerDB; Linux USB first-party controllers only.\n'
        '# Upstream revision: ' + sha + '\n' + '\n'.join(lines) + '\n', encoding='utf-8')
    shutil.copy2(WORK / 'gamecontrollerdb-LICENSE', OUT / 'gamecontrollerdb-LICENSE.txt')
    (OUT / 'controller-profiles.json').write_text(json.dumps(dict(
        source='https://github.com/mdqinc/SDL_GameControllerDB', revision=sha,
        upstream_sha256=hashlib.sha256(data).hexdigest(), selected_sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
        platforms=['Linux'], transport='USB', profiles=len(lines),
        families=['Xbox 360', 'Xbox One', 'Xbox Series', 'DualShock 4', 'DualSense'],
        hardware_validation='Common model hardware pending; supplied USB Gamepad tested separately.',
        wireless='Not enabled by these profiles. Bluetooth and USB wireless receivers require separate validation.'), indent=2) + '\n')
    print('Bundled', len(lines), 'USB GUID mappings at', sha)


if __name__ == '__main__':
    main()
