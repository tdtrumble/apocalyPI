#!/usr/bin/env python3
"""Exercise real PDF rendering, hold/tap input, jump selection and cancellation."""
import argparse
import importlib.util
from pathlib import Path
import time
from types import SimpleNamespace

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
parser.add_argument('--output', type=Path)
parser.add_argument('--launcher', type=Path, help='Test staged launcher code with installed content')
parser.add_argument('--controller', action='store_true')
args = parser.parse_args()
root = args.root.resolve()
runtime = root / 'image/overlay/opt/apocalypi' if (root / 'image').exists() else root
spec = importlib.util.spec_from_file_location('launcher', args.launcher or runtime / 'launcher.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
app = m.CatalogApp(SimpleNamespace(controller=args.controller, content_root=root, catalog=runtime / 'catalog.json'))
app.pad = None


def pump(seconds=.1):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.window.update()
        time.sleep(.02)


def settle():
    until = time.monotonic() + 120
    while app.busy and time.monotonic() < until:
        pump()
    pump()
    assert not app.busy
    assert not app.details.cget('text').startswith('Cannot'), app.details.cget('text')


try:
    pump()
    pdf = root / 'content/source/manuals/LIB-026/en_cgeh_2012_03.pdf'
    app.open_document(str(pdf)); settle()
    assert app.reader_mode, app.details.cget('text')
    assert app.pdf_pages > 10
    app.action('next-down'); pump(.2)
    assert app.pdf_page == 1
    app.action('next-up'); settle()
    assert app.pdf_page == 2 and not app.page_picker
    app.action('prev-down'); pump(.7)
    assert app.page_picker and app.page_choice == 2
    app.action('prev-up'); pump()
    assert app.pdf_page == 2 and app.page_picker
    before = len(list(Path(app.temp.name).glob('pdf-*.jpg')))
    app.action('down'); app.action('right'); pump()
    assert app.page_choice == 13 and app.pdf_page == 2
    assert len(list(Path(app.temp.name).glob('pdf-*.jpg'))) == before
    if args.output:
        from PIL import ImageGrab
        args.output.parent.mkdir(parents=True, exist_ok=True)
        ImageGrab.grab().save(args.output)
    app.action('open'); settle()
    assert app.pdf_page == 13 and not app.page_picker
    app.open_page_picker(); app.action('right'); app.action('back')
    assert app.pdf_page == 13 and not app.page_picker
    app.window.focus_force(); pump()
    app.window.event_generate('<Control-g>'); pump()
    assert app.page_picker
    app.page_picker.event_generate('<Left>'); pump()
    assert app.page_choice == 12
    app.page_picker.event_generate('<Return>'); settle()
    assert app.pdf_page == 12
    app.page_key('prev', True); pump(.7)
    assert app.page_picker
    app.page_key('prev', False); pump(.1)
    app.action('back')
    app.action('next-down'); pump(.7)
    assert app.page_picker
    app.action('next-up'); app.action('back')
    app.open_page_picker(); app.page_choice = 1; app.action('left')
    assert app.page_choice == 1
    app.page_choice = app.pdf_pages; app.action('down')
    assert app.page_choice == app.pdf_pages
    app.action('back')
    # Revisiting a rendered page must not launch pdftoppm again.
    from unittest.mock import patch
    app.pdf_page = 2
    with patch.object(m.subprocess, 'run', side_effect=AssertionError('cache miss')):
        assert app.render_pdf(pdf).startswith(b'\xff\xd8')
    p = m.PageText(); p.feed('<a href="https://example.org">Web</a><a href="offline.html">Local</a>')
    assert p.links == [('Local', 'offline.html')]
    print('PASS real PDF: tap, both hold paths, no intermediate rendering, jump, cancel, boundaries, keyboard, cache, offline links', flush=True)
finally:
    app.close()
