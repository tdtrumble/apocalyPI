#!/usr/bin/env python3
"""Install official RetroPie ARMv6 cartridge cores on the writable development OS."""
import ctypes
import hashlib
import io
import json
import os
import pwd
from pathlib import Path
import subprocess
import tarfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET

SYSTEMS = [
    ('nes', 'Nintendo Entertainment System', '.nes .NES .zip .ZIP .7z .7Z', 'lr-quicknes', 'quicknes'),
    ('gamegear', 'Sega Game Gear', '.gg .GG .zip .ZIP .7z .7Z', 'lr-genesis-plus-gx', 'genesis_plus_gx'),
    ('pcengine', 'TurboGrafx-16', '.pce .PCE .zip .ZIP .7z .7Z', 'lr-beetle-pce-fast', 'mednafen_pce_fast'),
]


def main():
    if os.geteuid() != 0 or not Path('/etc/apocalypi-development-card').exists():
        raise SystemExit('Run with sudo on the development card only.')
    receipts = []
    for system, name, extensions, module, binary in SYSTEMS:
        # RetroPie's ARMv6 binaries are published under Buster; load-test them
        # on this Bullseye development OS before installing. Release builds use
        # the separately pinned source cache and provision-pi.sh.
        url = f'https://files.retropie.org.uk/binaries/buster/rpi1/libretrocores/{module}.tar.gz'
        with urlopen(url, timeout=60) as response:
            data = response.read(20_000_001)
        if len(data) > 20_000_000:
            raise ValueError('Unexpected binary archive size')
        stage = Path('/home/pi/apocalypi-emulator-build/binaries') / module
        stage.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            for member in archive.getmembers():
                relative = Path(member.name)
                if relative.parts[0] != module or '..' in relative.parts:
                    raise ValueError('Unexpected archive path')
                if member.isfile():
                    target = stage.joinpath(*relative.parts[1:])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.extractfile(member).read())
        core = stage / (binary + '_libretro.so')
        loaded = ctypes.CDLL(str(core))
        assert loaded.retro_api_version() == 1
        destination = Path('/opt/retropie/libretrocores') / module
        subprocess.run(['cp', '-a', str(stage) + '/.', str(destination)], check=True) if destination.exists() else subprocess.run(['cp', '-a', str(stage), str(destination)], check=True)
        config = Path('/opt/retropie/configs') / system
        config.mkdir(parents=True, exist_ok=True)
        # runcommand quotes %ROM% itself; embedded quotes truncate its INI read.
        (config / 'emulators.cfg').write_text(
            f'{module} = "/opt/retropie/emulators/retroarch/bin/retroarch -L {destination}/{core.name} --config {config}/retroarch.cfg %ROM%"\n'
            f'default = "{module}"\n')
        if not (config / 'retroarch.cfg').exists():
            (config / 'retroarch.cfg').write_text('#include "/opt/retropie/configs/all/retroarch.cfg"\n')
        account = pwd.getpwnam('pi')
        for owned in (config, config / 'emulators.cfg', config / 'retroarch.cfg'):
            os.chown(owned, account.pw_uid, account.pw_gid)
        receipts.append(dict(system=system, url=url, sha256=hashlib.sha256(data).hexdigest(),
                             core_sha256=hashlib.sha256(core.read_bytes()).hexdigest(), api=1))
        print('Installed and load-tested', module, flush=True)
    path = Path('/home/pi/.emulationstation/es_systems.cfg')
    backup = path.with_suffix('.cfg.before-added-consoles')
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    tree = ET.parse(path)
    for system, name, extensions, module, binary in SYSTEMS:
        node = next((node for node in tree.getroot() if node.findtext('name') == system), None)
        if node is None:
            node = ET.SubElement(tree.getroot(), 'system')
        values = dict(name=system, fullname=name, path='/home/pi/RetroPie/roms/' + system,
            extension=extensions, platform=system, theme=system,
            command='/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ ' + system + ' %ROM%')
        for key, value in values.items():
            child = node.find(key)
            if child is None:
                child = ET.SubElement(node, key)
            child.text = value
    tree.write(path, encoding='utf-8', xml_declaration=True)
    Path('/home/pi/apocalypi-emulator-build/binary-receipt.json').write_text(json.dumps(receipts, indent=2) + '\n')


if __name__ == '__main__':
    main()
