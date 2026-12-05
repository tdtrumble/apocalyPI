#!/usr/bin/env python3
"""Inspect real connected SDL2 devices and verify saved controls stay unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime', type=Path, default=Path('/opt/apocalypi'))
parser.add_argument('--database', type=Path, default=Path('/usr/share/apocalypi/gamecontrollerdb-usb.txt'))
args = parser.parse_args()
sys.path.insert(0, str(args.runtime))
import controller_input as m
from launcher import Pad

paths = [m.CONFIG, *Path('/opt/retropie/configs/all/retroarch/autoconfig').rglob('*.cfg')]
before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
pad = Pad(database_path=args.database)
try:
    for _ in range(20):
        pad.actions(); time.sleep(.05)
    rows = []
    for device in pad.devices.values():
        config, source = m.resolve(device, pad.configs, pad.database)
        rows.append(dict(name=device.get_name(), guid=device.get_guid(), source=source,
            buttons=device.get_numbuttons(), axes=device.get_numaxes(), hats=device.get_numhats()))
    assert rows, 'Connect a controller for hardware inspection'
    assert all(row['source'] != 'unknown' for row in rows), rows
    assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    print(json.dumps(dict(controllers=rows, saved_mapping_files_unchanged=len(paths)), indent=2), flush=True)
finally:
    pad.close()
