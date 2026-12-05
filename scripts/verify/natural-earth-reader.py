#!/usr/bin/env python3
"""Open the installed Natural Earth index and exercise a native-resolution tile."""
import argparse
import importlib.util
from pathlib import Path
import time
from types import SimpleNamespace

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=Path('/opt/apocalypi'))
parser.add_argument('--output', type=Path)
args = parser.parse_args()
runtime = args.root / 'image/overlay/opt/apocalypi' if (args.root / 'image').exists() else args.root
spec = importlib.util.spec_from_file_location('launcher', runtime / 'launcher.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
app = m.CatalogApp(SimpleNamespace(controller=False, content_root=args.root, catalog=runtime / 'catalog.json'))


def settle():
    deadline = time.monotonic() + 120
    while app.busy and time.monotonic() < deadline:
        app.window.update(); time.sleep(.03)
    app.window.update()
    assert not app.busy and not app.details.cget('text').startswith('Cannot'), app.details.cget('text')


try:
    folder = args.root / 'content/library/maps/topographic/LIB-004-natural-earth'
    assert len(list(folder.rglob('row-*.png'))) == 64
    app.window.update()
    app.open_document(str(folder / 'index.html')); settle()
    assert len(app.reader_links) == 66, len(app.reader_links)
    assert all(not m.urlsplit(ref).scheme for _, ref in app.reader_links)
    tile = folder / 'natural-earth-2/row-2-column-2.png'
    app.open_document(str(tile)); settle()
    initial = app.photo.width()
    app.zoom(8); settle()
    assert 2700 <= app.photo.width() <= 2829 and 2700 <= app.photo.height() <= 2829
    assert app.photo.width() > initial
    before = app.canvas.xview(), app.canvas.yview()
    app.action('right'); app.action('down'); app.window.update()
    assert (app.canvas.xview(), app.canvas.yview()) != before
    if args.output:
        from PIL import ImageGrab
        ImageGrab.grab().save(args.output)
    app.action('back'); settle()
    assert app.location[1] == str(folder / 'index.html')
    print('PASS Natural Earth: both originals, 64 sections, 66 local links, full native resolution, zoom/pan/back', flush=True)
finally:
    app.close()
