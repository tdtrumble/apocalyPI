#!/usr/bin/env python3
"""Regression checks for image controls and extensionless archive illustrations."""
import importlib.util
import argparse
import io
from email.message import Message
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

options = argparse.ArgumentParser(description=__doc__)
options.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
options.add_argument('--archive-url', help='Running localhost Kiwix iFixit base URL')
args = options.parse_args()
ROOT = args.root
RUNTIME = ROOT / 'image/overlay/opt/apocalypi' if (ROOT / 'image').exists() else ROOT
sys.path.insert(0, str(ROOT / 'build/tools/launcher'))
spec = importlib.util.spec_from_file_location('launcher', RUNTIME / 'launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def main():
    from PIL import Image
    parser = launcher.PageText()
    parser.feed('<a href="Device/Mac_Laptop"><img src="image.standard" alt="Mac Laptop">Mac Laptop</a>'
                '<img src="image.standard" alt="Mac Laptop">')
    assert parser.links == [('Illustration: Mac Laptop', 'image.standard'), ('Mac Laptop', 'Device/Mac_Laptop')]

    app = launcher.CatalogApp(SimpleNamespace(controller=False, content_root=ROOT,
        catalog=RUNTIME / 'catalog.json'))
    def settle():
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            app.window.update()
            if not app.busy:
                break
            time.sleep(.02)
        assert not app.busy, 'Reader timed out'
        assert not app.details.cget('text').startswith('Cannot'), app.details.cget('text')
        app.window.update()
    try:
        app.window.update()
        terrain = ROOT / 'content/library/maps/topographic/LIB-004-overview/americas-relief-overview.png'
        app.open_document(str(terrain)); settle()
        fitted = app.photo.width()
        app.action('links'); settle()
        assert app.photo.width() > fitted
        app.action('next'); settle()
        before = app.canvas.xview(), app.canvas.yview()
        app.action('right'); app.action('down'); app.window.update()
        assert (app.canvas.xview(), app.canvas.yview()) != before
        app.action('prev'); settle()
        app.zoom(1 / app.image_zoom); settle()
        assert app.photo.width() == fitted
        print('PASS terrain: X zoom, L/R zoom, D-pad pan, return to fit')

        for relative in (
            'content/source/manuals/LIB-030/complete-reference/asset-2cb3dd6791d25df76220.jpg',
            'content/source/manuals/LIB-036/complete-reference/asset-02b5acc1ab148591c51f.gif',
        ):
            app.open_document(str(ROOT / relative)); settle()
            fitted_width = app.photo.width()
            app.action('next'); settle()
            assert app.photo.width() > fitted_width, 'Small illustration did not enlarge'
            app.zoom(8); settle()
            before = app.canvas.xview(), app.canvas.yview()
            app.action('right'); app.action('down'); app.window.update()
            assert (app.canvas.xview(), app.canvas.yview()) != before
            app.action('back'); settle()
        print('PASS actual JPG/GIF: enlarged pixels, D-pad changes viewport, Back')

        # An image with a misleading extension must follow MIME dispatch.
        image = io.BytesIO()
        Image.new('RGB', (1200, 1000), 'green').save(image, 'WEBP')
        response = io.BytesIO(image.getvalue())
        response.headers = Message()
        response.headers['Content-Type'] = 'image/webp'
        with patch.object(launcher, 'urlopen', return_value=response):
            app.open_document('http://127.0.0.1:8877/content/ifixit/images/example.standard')
            settle()
        assert app.canvas.winfo_manager() and app.photo.width() > 0
        app.action('next'); settle()
        assert app.image_zoom > 1
        app.action('back'); settle()
        assert app.location[1] == str(terrain)
        print('PASS extensionless WebP illustration, shared image zoom and Back')

        if args.archive_url:
            app.open_document(args.archive_url + '/Device/Mac'); settle()
            assert sum(label == 'Mac Laptop' for label, _ in app.reader_links) == 1
            index = next(i for i, (label, _) in enumerate(app.reader_links) if label == 'Illustration: Mac Laptop')
            app.action('links')
            app.links.selection_clear(0, 'end'); app.links.selection_set(index)
            app.action('open'); settle()
            assert app.canvas.winfo_manager() and app.photo.width() > 0
            app.action('back'); settle()
            assert app.location[1].endswith('/Device/Mac')
            print('PASS live Kiwix: Mac page, illustration selection, MIME decoding, Back')

        # Inspect real archived HTML and WebP bytes when local libzim is available.
        sys.path.insert(0, str(ROOT / 'build/tools/python'))
        try:
            from libzim.reader import Archive
        except ImportError:
            return
        archive = Archive(str(ROOT / 'content/source/kiwix/LIB-112/ifixit_en_all_2025-12.zim'))
        parser = launcher.PageText()
        parser.feed(bytes(archive.get_entry_by_path('Device/Mac').get_item().content).decode())
        assert sum(label == 'Mac Laptop' for label, _ in parser.links) == 1
        ref = next(ref for label, ref in parser.links if label == 'Illustration: Mac Laptop')
        item = archive.get_entry_by_path(ref.removeprefix('../')).get_item()
        assert item.mimetype == 'image/webp'
        marker = next(marker for marker, src in parser.images if src == ref)
        with patch.object(launcher, 'urlopen', return_value=io.BytesIO(bytes(item.content))):
            previews = app.inline_images([(marker, ref)],
                'http://127.0.0.1:8877/content/ifixit/Device/Mac')
        app.show_text((parser.text, parser.links, previews)); app.window.update()
        assert len(app.inline_photos) == 1
        assert app.text.image_names()
        assert '[[inline-image-' not in app.text.get('1.0', 'end')
        assert 'Mac Laptop' in app.text.get('1.0', 'end')
        print('PASS actual iFixit illustration embedded inline with article text')
        app.show_image(bytes(item.content)); settle()
        assert app.photo.width() > 0
        print('PASS actual iFixit Mac Laptop thumbnail and distinct article label')
    finally:
        app.close()


if __name__ == '__main__':
    main()
