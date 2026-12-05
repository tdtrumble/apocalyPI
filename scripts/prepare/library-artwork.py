#!/usr/bin/env python3
"""Generate a Pi 1 texture-size-safe copy of the supplied Library artwork."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'image/assets/library-source.png'
destination = ROOT / 'image/overlay/etc/emulationstation/themes/carbon/apocalypi/art/library.png'
image = Image.open(source)
image.thumbnail((1024, 512), Image.Resampling.LANCZOS)
image.save(destination, optimize=True)
print(destination, image.size)
