#!/usr/bin/env python3
"""Repair the escaped ROM placeholder installed by add-cartridge-emulators.py."""
import os
from pathlib import Path
import shutil


def main():
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').is_file():
        raise SystemExit('Run with sudo on the development card.')
    for system in ('nes', 'gamegear', 'pcengine'):
        path = Path('/opt/retropie/configs') / system / 'emulators.cfg'
        text = path.read_text()
        repaired = text.replace('\\"%ROM%\\"', '%ROM%')
        if repaired != text:
            backup = path.with_suffix('.cfg.before-rom-quote-fix')
            if not backup.exists():
                shutil.copy2(path, backup)
            with path.open('w') as stream:
                stream.write(repaired)
        print(system, path.read_text().strip(), flush=True)


if __name__ == '__main__':
    main()
