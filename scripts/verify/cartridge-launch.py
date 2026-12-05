#!/usr/bin/env python3
"""Exercise RetroPie's actual INI parser and run installed cartridge commands."""
import json
import os
from pathlib import Path
import shlex
import subprocess

BASE = Path('/home/pi/apocalypi-emulator-build/launch-regression')
BASE.mkdir(parents=True, exist_ok=True)
results = []
for system in ('gb', 'nes', 'gamegear', 'pcengine'):
    config = Path('/opt/retropie/configs') / system / 'emulators.cfg'
    command = subprocess.check_output(['bash', '-c',
        'source /opt/retropie/lib/inifuncs.sh; iniConfig " = " \'"\' "$1"; '
        'iniGet default; core="$ini_value"; iniGet "$core"; printf "%s" "$ini_value"',
        'test', str(config)], text=True)
    assert command.endswith('%ROM%'), command
    rom = next(p for p in sorted((Path('/home/pi/RetroPie/roms') / system).iterdir()) if p.suffix.lower() in ('.nes', '.gg', '.pce', '.gb'))
    argv = shlex.split(command.replace('%ROM%', shlex.quote(str(rom))))
    # Null audio avoids opening a second audio stream during a short runtime check.
    extra = BASE / 'test.cfg'
    extra.write_text('audio_driver = "null"\nconfig_save_on_exit = "false"\n')
    log = BASE / (system + '.log')
    with log.open('w') as output:
        result = subprocess.run(argv + ['--appendconfig', str(extra), '--max-frames=30', '--verbose'],
            env=dict(os.environ, DISPLAY=':0', XAUTHORITY='/home/pi/.Xauthority'),
            stdout=output, stderr=subprocess.STDOUT, timeout=90)
    text = log.read_text(errors='replace')
    assert result.returncode == 0, f'{system}: {result.returncode}: {text[-2000:]}'
    assert 'Loading content file:' in text or 'Content ran for a total of' in text, text[-2000:]
    results.append(dict(system=system, rom=rom.name, status=result.returncode, log=str(log)))
    print('PASS', system, 'installed command ran 30 frames:', rom.name, flush=True)
(BASE / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
