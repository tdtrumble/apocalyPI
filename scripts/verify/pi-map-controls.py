#!/usr/bin/env python3
"""Check the real Navit guide, gamepad zoom translation and keyboard close."""
import importlib.util
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
from PIL import ImageChops, ImageGrab


def main():
    spec = importlib.util.spec_from_file_location('launcher', '/opt/apocalypi/launcher.py')
    launcher = importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)
    base = Path('/opt/apocalypi')
    app = launcher.CatalogApp(SimpleNamespace(controller=True, content_root=base, catalog=base / 'catalog.json'))
    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.window.update(); time.sleep(.05)
    try:
        app.window.update()
        path = next(base / f['path'] for e in app.catalog for f in e['files']
                    if f['format'] == 'bin' and '-us-texas-' in f['path'])
        app.open_document(str(path))
        deadline = time.monotonic() + 45
        while app.busy and time.monotonic() < deadline: pump(.1)
        assert app.external, app.details.cget('text')
        pump(10)
        before = ImageGrab.grab()
        before.save('/tmp/apocalypi-map-controls.png')
        app.action('next')  # Gamepad R emits '+' and the OSD invokes zoom_in().
        pump(4)
        zoomed = ImageGrab.grab()
        box = (80, 80, before.width - 80, before.height - 120)
        assert ImageChops.difference(before.crop(box), zoomed.crop(box)).getbbox(), 'Zoom did not redraw the map'
        print('PASS gamepad R zooms the actual map', flush=True)
        subprocess.run(['xdotool', 'key', '--clearmodifiers', 'minus'], check=True)
        pump(3)
        subprocess.run(['xdotool', 'key', '--clearmodifiers', 'q'], check=True)
        pump(3)
        assert app.external is None, 'Q did not close Navit'
        assert not app.details.cget('text').startswith('Map viewer exited'), app.details.cget('text')
        print('PASS keyboard Q returns to the Library; guide screenshot captured', flush=True)
    finally:
        app.close()


if __name__ == '__main__': main()
