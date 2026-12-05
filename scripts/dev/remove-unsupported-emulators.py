#!/usr/bin/env python3
"""Remove the retired Genesis/SNES cores from an existing development card.

Keep game files, saves, controller mappings and the shared RetroArch runtime.
Fresh images use configure-session.py and the profile instead.
"""
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET


def main():
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').exists():
        raise SystemExit('Run as root on the development card only')
    if subprocess.run(['pgrep', '-x', 'retroarch'], stdout=subprocess.DEVNULL).returncode == 0:
        raise SystemExit('Exit the running game before removing cores')
    base = Path('/opt/retropie/libretrocores')
    targets = [base / core for core in ('lr-picodrive', 'lr-snes9x2002')]
    for target in targets:
        if target.is_symlink() or target.resolve() != target:
            raise SystemExit('Unexpected core path: ' + str(target))
    configs = [Path('/home/pi/.emulationstation/es_systems.cfg'),
               Path('/etc/emulationstation/es_systems.cfg'),
               Path('/usr/share/apocalypi/state/settings/emulationstation/es_systems.cfg')]
    for path in configs:
        if not path.exists():
            continue
        tree = ET.parse(path)
        root = tree.getroot()
        retired = [node for node in root.findall('system')
                   if node.findtext('name') in ('megadrive', 'genesis', 'snes')]
        if retired:
            for node in retired:
                root.remove(node)
            # Preserve the existing file's ownership and permissions.
            with path.open('wb') as stream:
                tree.write(stream, encoding='utf-8', xml_declaration=True)
            print('Updated', path)
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
            print('Removed', target)
    # Remove only launch registrations, retaining retroarch.cfg and save data.
    for system in ('megadrive', 'snes'):
        for base in (Path('/opt/retropie/configs'),
                     Path('/usr/share/apocalypi/state/settings/retropie')):
            config = base / system / 'emulators.cfg'
            if config.exists():
                config.unlink()
    assert (Path('/opt/retropie/emulators/retroarch/bin/retroarch')).is_file()
    assert Path('/opt/retropie/libretrocores/lr-gambatte/gambatte_libretro.so').is_file()
    print('Game Boy/Game Boy Color core and RetroArch retained')


if __name__ == '__main__':
    main()
