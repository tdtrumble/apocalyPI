#!/usr/bin/env python3
"""Render real library examples and exercise the controller action path on the Pi."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
from PIL import ImageGrab, ImageChops

options = argparse.ArgumentParser(description=__doc__)
options.add_argument('--root', type=Path, default=Path('/opt/apocalypi'))
options.add_argument('--output', type=Path, default=Path('/tmp/library-format-acceptance'))
options.add_argument('--only-text', action='store_true')
options.add_argument('--skip-text-images', action='store_true')
options.add_argument('--only-map', action='store_true')
args = options.parse_args()
runtime = args.root
spec = importlib.util.spec_from_file_location('launcher', runtime / 'launcher.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
args.output.mkdir(parents=True, exist_ok=True)
app = m.CatalogApp(SimpleNamespace(controller=True, content_root=runtime, catalog=runtime / 'catalog.json'))
app.pad = None  # Full controller layout; inject actions without consuming physical button presses.
results = []


def pump(seconds=.2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.window.update(); time.sleep(.04)


def settle():
    end = time.monotonic() + 150
    while app.busy and time.monotonic() < end:
        pump(.1)
    pump()
    assert not app.busy, 'Reader timed out'
    assert not app.details.cget('text').startswith(('Cannot', 'Unable')), app.details.cget('text')


def capture(name):
    pump()
    ImageGrab.grab().save(str(args.output / (name + '.png')), compress_level=1)


def passed(kind, example, controls):
    capture(kind)
    results.append(dict(format=kind, example=str(example), passed=True, controls=controls))
    (args.output / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
    print('PASS', kind, controls, flush=True)


def open_file(relative):
    print('Opening', relative, flush=True)
    app.open_document(str(runtime / relative)); settle()


def back():
    previous = app.stack[-1][0]
    app.action('back'); settle()
    assert app.location == previous


def search(needle, archive=False):
    app.action('search'); pump()
    assert app.keyboard
    app.keyboard_key('Clear')
    # Select characters via the same D-pad/A action route used by a controller.
    for ch in needle:
        desired = app.keys.index(ch)
        while app.key_index != desired:
            app.action('right')
        app.action('open')
    app.action('submit'); settle()
    assert app.query.get() == needle or archive
    if not archive:
        assert app.text.tag_ranges('match'), 'Text search did not highlight a match'


try:
    pump()
    examples = [
        ('epub', 'content/library/books/LIB-072/pg6130.epub', 'iliad'),
        ('txt', 'content/library/books/LIB-072/pg6130.txt', 'iliad'),
        ('md', 'catalog/remaining-acquisition-report.md', 'the'),
        ('pgw', 'content/library/maps/topographic/LIB-004-overview/americas-relief-overview.pgw', '0'),
        ('prj', 'content/library/maps/topographic/LIB-004-overview/americas-relief-overview.prj', 'wgs'),
    ]
    for kind, path, needle in ([] if args.skip_text_images or args.only_map else examples):
        open_file(path)
        assert app.text.winfo_manager() and len(app.text.get('1.0', 'end').strip()) > 5
        assert '\r' not in app.text.get('1.0', 'end'), 'CR characters must not render as missing glyphs'
        before = app.text.yview()
        app.action('next'); pump()
        if before[1] < 1:
            assert app.text.yview() != before
        app.action('prev'); app.action('down'); app.action('up'); pump()
        search(needle)
        passed(kind, path, 'D-pad, L/R text paging, Y search/D-pad/A/Start, B back (short sidecars fit on one screen)')
        back()

    if args.only_text:
        app.action('quit'); assert app.closed
        raise SystemExit(0)

    image_examples = [
        ('png', 'content/library/maps/topographic/LIB-004-overview/americas-relief-overview.png'),
        ('jpg', 'content/source/manuals/LIB-030/complete-reference/asset-2cb3dd6791d25df76220.jpg'),
        ('gif', 'content/source/manuals/LIB-036/complete-reference/asset-02b5acc1ab148591c51f.gif'),
    ]
    for kind, path in ([] if args.skip_text_images or args.only_map else image_examples):
        open_file(path)
        assert app.canvas.winfo_manager() and app.photo.width() > 0
        initial = app.image_zoom
        initial_width = app.photo.width()
        app.action('next'); settle(); assert app.image_zoom > initial
        assert app.photo.width() > initial_width, 'Zoom did not enlarge the displayed image'
        app.action('prev'); settle()
        app.action('links'); settle(); assert app.image_zoom > 1
        app.action('right'); app.action('down'); app.action('left'); app.action('up'); pump()
        passed(kind, path, 'X zoom/fit, L/R zoom, D-pad pan, B back')
        back()

    if not args.only_map:
        path = 'content/library/maps/topographic/LIB-004-overview/index.html'
        open_file(path)
        assert 'Americas terrain overview' in app.text.get('1.0', 'end')
        app.action('links'); assert app.link_mode
        target = next(i for i, (_, ref) in enumerate(app.reader_links) if ref.endswith('.png'))
        for _ in range(target): app.action('down')
        app.action('open'); settle(); assert app.canvas.winfo_manager()
        back()
        passed('html', path, 'readable HTML, X links/D-pad/A open image, B return; oversized preview omitted')
        back()

        path = 'content/source/maps/road-atlases/LIB-005/us-army-sddc-strahnet-public-highway-map-alaska.pdf'
        open_file(path)
        assert app.photo.width() > 0
        app.action('links'); settle(); assert app.pdf_zoom > 1
        app.action('right'); app.action('down'); pump()
        passed('pdf', path, 'X zoom, D-pad pan, B back')
        back()
        entry = next(e for e in app.catalog if e['id'] == 'LIB-007')
        path = next(f['path'] for f in entry['files'] if f['format'] == 'pdf')
        open_file(path); assert app.pdf_pages > 1
        app.action('next'); settle(); assert app.pdf_page == 2
        app.action('prev'); settle(); assert app.pdf_page == 1
        passed('pdf-multipage', path, 'L/R page forward/back')
        back()

        # Reuse the user's running archive service without terminating it on cleanup.
        app.zim_path = runtime / 'content/source/kiwix/LIB-112/ifixit_en_all_2025-12.zim'
        url = 'http://127.0.0.1:8877/content/ifixit_en_all_2025-12/Device/Mac'
        app.open_document(url); settle()
        assert app.inline_photos and 'Mac Laptop' in app.text.get('1.0', 'end')
        passed('zim', app.zim_path, 'real archive HTML and inline illustrations')
        app.action('links')
        target = next(i for i, (label, _) in enumerate(app.reader_links) if label == 'Illustration: Mac Laptop')
        for _ in range(target): app.action('down')
        app.action('open'); settle(); assert app.photo.width() > 0 and app.canvas.winfo_manager()
        app.action('next'); settle(); assert app.image_zoom > 1
        passed('webp', app.location[1], 'X links/D-pad/A illustration, L/R zoom, B back')
        back()
        search('battery', archive=True)
        assert app.reader_links and 'search' in app.location[1]
        passed('zim-search', app.location[1], 'Y search/D-pad/A/Start submits actual Kiwix query')
        back(); back()

    path = next(f['path'] for e in app.catalog for f in e['files'] if f['format'] == 'bin' and '-us-texas-' in f['path'])
    open_file(path); assert app.external
    pump(12)
    subprocess.run(['xdotool', 'search', '--pid', str(app.external.pid), '--name', '.*', 'windowactivate', '--sync'], check=False)
    pump(3)
    before = ImageGrab.grab()
    before.save(str(args.output / 'bin-before.png'))
    interior = before.crop((80, 80, before.width-80, before.height-120)).convert('RGB')
    assert len(interior.getcolors(interior.width * interior.height)) > 100, 'Blank map'
    def redraw(previous):
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            pump(.5)
            current = ImageGrab.grab()
            if ImageChops.difference(previous.convert('RGB'), current.convert('RGB')).getbbox():
                return current
        raise AssertionError('Map did not redraw within 45 seconds')
    app.action('next')
    after = redraw(before)
    after.save(str(args.output / 'bin-after.png'))
    assert ImageChops.difference(before, after).getbbox(), 'Map zoom did not redraw'
    app.action('right')
    redraw(after)
    app.action('prev'); pump(2)
    passed('bin', path, 'real Navit rendering, R/L zoom, D-pad pan, Select close')
    app.action('quit'); pump(3); assert app.external is None
    app.action('quit'); assert app.closed
    print('PASS Select closes the library', flush=True)
finally:
    if not app.closed:
        app.close()
