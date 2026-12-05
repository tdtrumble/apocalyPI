#!/usr/bin/env python3
"""Capture the actual ES Library carousel after bounded startup wait."""
from pathlib import Path
import subprocess
import time
from PIL import ImageGrab

time.sleep(20)
window = subprocess.check_output(['xdotool', 'search', '--onlyvisible', '--name', 'EmulationStation'], text=True).splitlines()[-1]
subprocess.run(['xdotool', 'windowactivate', '--sync', window], check=True)
# A fresh session starts with GB; the supplied configuration lists Library fifth.
subprocess.run(['xdotool', 'key', '--clearmodifiers', '--delay', '400', 'Right', 'Right', 'Right', 'Right'], check=True)
time.sleep(3)
output = Path('/tmp/apocalypi-es-library.png')
ImageGrab.grab().save(output)
print(output, flush=True)
