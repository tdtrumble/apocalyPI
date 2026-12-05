#!/usr/bin/env python3
"""Check category filtering, actual prepared PDF navigation and offline topo links."""
import importlib.util
import argparse
import io
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

from PIL import Image

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
parser.add_argument('--navigation',type=Path)
parser.add_argument('--output',type=Path)
args=parser.parse_args()
ROOT=args.root.resolve()
RUNTIME=ROOT/'image/overlay/opt/apocalypi' if (ROOT/'image').exists() else ROOT
spec=importlib.util.spec_from_file_location('launcher',RUNTIME/'launcher.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def main():
    app=m.CatalogApp(SimpleNamespace(controller=False,content_root=ROOT,catalog=RUNTIME/'catalog.json'))
    def settle():
        end=time.monotonic()+30
        while app.busy and time.monotonic()<end:
            app.window.update();time.sleep(.01)
        app.window.update()
        assert not app.busy and not app.details.cget('text').startswith('Cannot'),app.details.cget('text')
    try:
        app.window.update()
        navigation=json.loads((args.navigation or ROOT/'catalog/navigation.json').read_text(encoding='utf-8'))
        for group in navigation['groups']:
            app.category.set(group);app.populate()
            assert app.items and all(e['category']==group for e in app.items)
        app.category.set('All categories');app.populate()
        app.action('next');assert app.category.get()!='All categories'
        app.action('prev');assert app.category.get()=='All categories'
        app.category.set('Classic literature');app.populate()
        assert len(app.items)==1 and len(app.items[0]['children'])==40
        app.open_selected();assert len(app.items)==40
        app.back();app.category.set('All categories');app.populate()
        app.query.set('STRAHNET');app.populate()
        assert [e['id'] for e in app.items]==['LIB-005'], 'Original source titles must stay searchable'
        app.query.set('');app.populate()
        # Every prepared page turn, jump and zoom must avoid both Poppler calls.
        pdf=ROOT/'content/source/books/LIB-039/peterson-edible-wild-plants.pdf'
        timings=[]
        with patch.object(m.subprocess,'run',side_effect=AssertionError('Prepared PDF invoked Poppler')):
            begin=time.monotonic();app.open_document(str(pdf));settle();timings.append(time.monotonic()-begin)
            assert app.pdf_pages==392
            for page in (2,20,100,392,1):
                begin=time.monotonic();app.jump_pdf(page);settle();timings.append(time.monotonic()-begin)
                assert app.pdf_page==page
            app.zoom(2);settle();assert max(app.photo.width(),app.photo.height())==2200
        # Missing, stale, and corrupt companions must safely select the original.
        relative=pdf.relative_to(ROOT).as_posix();record=app.pdf_caches[relative]
        for altered in (dict(record,path='content/missing.zip'),dict(record,source_bytes=1)):
            app.pdf_caches[relative]=altered;assert app.prepared_pdf(pdf) is None
        with tempfile.TemporaryDirectory() as temporary:
            broken=Path(temporary)/'broken.zip';broken.write_bytes(b'not a zip')
            # Exercise a corrupt ZIP without relying on a writable installed
            # library. local_path is patched only for this one lookup.
            with patch.object(m,'local_path',return_value=broken):
                app.pdf_caches[relative]=record
                assert app.prepared_pdf(pdf) is None
        app.pdf_caches[relative]=record
        app.back()
        # Follow the actual atlas index -> region -> detail path in the reader.
        topo=next(e for e in app.catalog if e['id']=='LIB-004')
        assert topo['title']=='American Topographical Maps'
        entry=next(f for f in topo['files'] if f['format']=='html')
        app.open_document(str(ROOT/entry['path']));settle()
        assert len(app.reader_links)==47
        app.open_link();settle();assert len(app.reader_links)==10
        app.links.selection_clear(0,'end');app.links.selection_set(1);app.open_link();settle()
        assert app.canvas.winfo_manager() and app.photo.width()>100
        app.zoom(2);settle();app.action('right');app.action('down');app.back();settle()
        assert app.location[1].endswith('index.html')
        # Match all sheet bounds to their source tile and ensure map data and
        # actual rendered dimensions remain bounded for original Pi hardware.
        report=json.loads((ROOT/'content/metadata/topographic-atlas.json').read_text())
        assert len(report['detail_sheets'])==423 and report['atlas_bytes']<750_000_000
        for sheet in report['detail_sheets']:
            assert sheet['north']-sheet['south']==sheet['east']-sheet['west']==5
            with Image.open(ROOT/sheet['path']) as image:
                assert image.size==(1320,1350)
                image.verify()
        output=dict(lib039_page_seconds=timings,atlas_bytes=report['atlas_bytes'],sheets=423,
            categories=len(app.categories.cget('values'))-1,prepared_pdf_poppler_calls=0)
        destination=args.output or ROOT/'build/preview/library-navigation-topo-pdf.json'
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_text(json.dumps(output,indent=2)+'\n')
        print('PASS categories, controller filters, literature, source search, PDF page/jump/zoom/fallback, atlas links and sheets',flush=True)
        print(json.dumps(output))
    finally:
        app.close()


if __name__=='__main__':
    main()
