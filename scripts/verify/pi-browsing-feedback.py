#!/usr/bin/env python3
"""Check actual rendered maps, terrain links, literature and ZIM navigation."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from PIL import ImageGrab


def main():
    spec = importlib.util.spec_from_file_location('launcher', '/opt/apocalypi/launcher.py')
    launcher = importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)
    base = Path('/opt/apocalypi')
    app = launcher.CatalogApp(SimpleNamespace(controller=True, content_root=base, catalog=base / 'catalog.json'))
    def settle():
        end = time.monotonic() + 65
        while app.busy and time.monotonic() < end:
            app.window.update(); time.sleep(.05)
        app.window.update()
        assert not app.busy and not app.details.cget('text').startswith('Cannot'), app.details.cget('text')
    def capture(name):
        for _ in range(10): app.window.update(); time.sleep(.1)
        ImageGrab.grab().save('/tmp/apocalypi-' + name + '.png')
    try:
        app.window.update()
        if '--maps-only' in sys.argv:
            mapfile = next(base / f['path'] for e in app.catalog for f in e['files'] if f['format'] == 'bin' and '-us-texas-' in f['path'])
            app.open_document(str(mapfile)); settle()
            for _ in range(150):
                app.window.update(); time.sleep(.1)
                assert app.external and app.external.poll() is None, app.details.cget('text')
            image = ImageGrab.grab()
            image.save('/tmp/apocalypi-texas-map.png')
            colors = image.crop((50, 50, image.width - 50, image.height - 50)).convert('RGB').getcolors(image.width * image.height)
            assert len(colors) > 100, 'Map interior is blank; inspect drawing layout and center'
            print('PASS rendered Texas map: interior colors', len(colors), flush=True)
            return
        assert not any(e['id'] == 'LIB-002' for e in app.items)
        assert sum(e.get('id') == 'BOOKS' for e in app.items) == 1
        assert not any(e['id'] == 'LIB-072' for e in app.items)
        index = next(i for i, e in enumerate(app.items) if e['id'] == 'BOOKS')
        app.list.selection_clear(0, 'end'); app.list.selection_set(index); app.open_selected()
        assert len(app.items) == 40
        assert not any('\u00e2\u20ac' in e['title'] for e in app.items)
        capture('literature-shelf')
        print('PASS 40-book Literature shelf and UTF-8 labels', flush=True)
        app.back()
        terrain = next(f for e in app.catalog if e['id'] == 'LIB-004' for f in e['files'] if f['format'] == 'html')
        app.open_document(str(base / terrain['path'])); settle()
        app.action('links'); app.window.update()
        assert app.link_mode and app.links.winfo_height() > 40
        index = next(i for i, (_, href) in enumerate(app.reader_links) if href.lower().endswith('.png'))
        app.links.selection_clear(0, 'end'); app.links.selection_set(index)
        capture('terrain-links')
        app.action('open'); settle()
        assert app.canvas.winfo_manager()
        assert app.photo.width() <= app.window.winfo_width()
        capture('terrain-map')
        print('PASS LIB-004: X selects visible links; A opens fitted terrain image', flush=True)
        archive = next(f for e in app.catalog if e['id'] == 'LIB-114' for f in e['files'] if f['format'] == 'zim')
        app.open_document(str(base / archive['path'])); settle()
        app.action('links'); app.window.update()
        print('LIB-114 link sample:', app.reader_links[:5], flush=True)
        assert app.link_mode and app.reader_links
        question = next((i for i, (_, href) in enumerate(app.reader_links) if '/questions/' in href and '/tagged/' not in href), None)
        if question is None:
            app.query.set('water'); app.search_submit(); settle(); app.action('links')
            question = next(i for i, (_, href) in enumerate(app.reader_links) if '/content/' in href)
        app.links.selection_clear(0, 'end'); app.links.selection_set(question)
        capture('zim-links')
        previous = app.location[1]
        app.action('open'); settle()
        assert app.location[1] != previous and len(app.text.get('1.0', 'end')) > 100
        capture('zim-article')
        print('PASS LIB-114: open an article with X, D-pad selection, A', flush=True)
        # Stop any archive reader before mapping to keep Pi memory bounded.
        if app.zim and app.zim.poll() is None:
            app.zim.terminate(); app.zim.wait(timeout=10)
        mapfile = next(base / f['path'] for e in app.catalog for f in e['files'] if f['format'] == 'bin' and '-us-texas-' in f['path'])
        center = launcher.map_start(mapfile)
        app.open_map(mapfile, center)
        for _ in range(150):
            app.window.update(); time.sleep(.1)
            assert app.external and app.external.poll() is None, app.details.cget('text')
        ImageGrab.grab().save('/tmp/apocalypi-texas-map.png')
        print('CHECK rendered Texas map screenshot; center:', center, flush=True)
        app.external.terminate(); app.external.wait(timeout=10)
    finally:
        app.close()


if __name__ == '__main__': main()
