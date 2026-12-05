#!/usr/bin/env python3
"""Target-side preflight; does not replace cold-boot/controller/hardware acceptance."""
import ctypes
import json
from pathlib import Path
import platform
import shutil
import subprocess


def main():
    errors = []
    if platform.machine() != 'armv6l':
        errors.append('Expected armv6l runtime')
    for program in ('emulationstation', 'startx', 'startlxde-pi', 'kiwix-serve', 'navit', 'pdfinfo', 'pdftoppm', 'xdotool', 'matchbox-window-manager', 'pcmanfm'):
        if not shutil.which(program):
            errors.append('Missing executable: ' + program)
    for module in ('tkinter', 'PIL.ImageTk'):
        try:
            __import__(module)
        except ImportError as error:
            errors.append(str(error))
    try:
        import sys
        sys.path.insert(0, '/opt/apocalypi')
        from controller_input import SDL2, DATA
        backend = SDL2(DATA / 'gamecontrollerdb-usb.txt')
        backend.devices()
        backend.close()
    except (ImportError, OSError, RuntimeError) as error:
        errors.append('SDL2 controller input: ' + str(error))
    for module, binary in (('gambatte', 'gambatte'), ('quicknes', 'quicknes'),
                           ('genesis-plus-gx', 'genesis_plus_gx'), ('beetle-pce-fast', 'mednafen_pce_fast')):
        path = Path('/opt/retropie/libretrocores/lr-' + module) / (binary + '_libretro.so')
        try:
            ctypes.CDLL(str(path))
        except OSError as error:
            errors.append(str(error))
    retroarch = Path('/opt/retropie/emulators/retroarch/bin/retroarch')
    if retroarch.is_file():
        result = subprocess.run([str(retroarch), '--version'], capture_output=True, text=True)
        if result.returncode:
            errors.append('RetroArch does not execute: ' + result.stderr)
    else:
        errors.append('RetroArch is missing')
    catalog_path = Path('/opt/apocalypi/catalog.json')
    if catalog_path.exists():
        for entry in json.loads(catalog_path.read_text())['entries']:
            for file in entry['files']:
                if not (Path('/opt/apocalypi') / file['path']).is_file():
                    errors.append('Missing content: ' + file['path'])
    else:
        errors.append('Generated catalog is missing')
    usage = shutil.disk_usage('/opt/apocalypi/content')
    if usage.free < 1_000_000_000:
        errors.append('Less than 1 GB free in protected library filesystem; adjust payload/partition')
    report = {'passed': not errors, 'errors': errors,
        'hardware_acceptance': 'PENDING: cold boot, console/X11 transitions, controller, readers and gameplay',
        'free_bytes': usage.free}
    print(json.dumps(report, indent=2))
    output = Path('/opt/apocalypi/build-info/runtime-preflight.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n')
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
