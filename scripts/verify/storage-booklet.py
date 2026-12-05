#!/usr/bin/env python3
"""Host regressions for partition boundaries, user browsing and booklet assembly."""
import importlib.util
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[2]


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


storage=module('storage','scripts/build/storage-layout.py')
booklet=module('booklet','scripts/build-booklet.py')
launcher=module('launcher','image/overlay/opt/apocalypi/launcher.py')
state_loader=SourceFileLoader('state_check',str(ROOT/'image/overlay/usr/local/bin/apocalypi-check-state'))
state_spec=importlib.util.spec_from_loader('state_check',state_loader)
state_check=importlib.util.module_from_spec(state_spec);state_loader.exec_module(state_check)


class StorageBooklet(unittest.TestCase):
    def test_layout_bounds_alignment_and_ebr_space(self):
        for capacity in (52_000_000_000,63_000_000_000,64_000_000_000):
            parts=storage.layout(capacity)
            self.assertEqual([p['number'] for p in parts],[1,2,3,4,5,6])
            self.assertEqual(parts[0]['type'],'c')
            self.assertEqual(parts[3]['type'],'f')
            for part in parts:
                self.assertEqual(part['start']%2048,0)
                self.assertEqual(part['size']%2048,0)
                self.assertLessEqual(part['start']+part['size'],capacity//512)
            for first,second in zip(parts[:3],parts[1:4]):
                self.assertEqual(first['start']+first['size'],second['start'])
            self.assertEqual(parts[4]['start']-parts[3]['start'],2048)
            self.assertEqual(parts[5]['start']-parts[4]['start']-parts[4]['size'],2048)
        with self.assertRaises(ValueError): storage.layout(48_000_000_000)

    def test_user_folder_listing_and_containment(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/'User Files';root.mkdir()
            (root/'folder').mkdir();(root/'book.txt').write_text('Personal book')
            (root/'folder/nested.txt').write_text('Not indexed')
            files=launcher.user_files(root,root)
            self.assertEqual([f['title'] for f in files],['folder','book.txt'])
            self.assertEqual(files[0]['format'],'folder')
            self.assertNotIn('nested.txt',str(files))
            with self.assertRaises(ValueError):launcher.user_files(root.parent,root)

    def test_damaged_essential_settings_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            state=Path(temp);es=state/'settings/emulationstation';es.mkdir(parents=True)
            cfg=state/'settings/retropie/all/retroarch.cfg';cfg.parent.mkdir(parents=True)
            cfg.write_text('savefile_directory = "/var/lib/apocalypi/saves"')
            (es/'es_systems.cfg').write_text('<systemList/>')
            (es/'es_settings.cfg').write_text('<bool name="ShowExit" value="true"/>\n<string name="ThemeSet" value="carbon"/>')
            state_check.check(state)
            (es/'es_systems.cfg').write_text('<damaged')
            with self.assertRaises(ET.ParseError): state_check.check(state)
            self.assertEqual((es/'es_systems.cfg').read_text(),'<damaged')

    def test_all_imposed_pages_once_and_long_edge_geometry(self):
        report=json.loads((ROOT/'output/pdf/apocalypi-booklet-build.json').read_text(encoding='utf-8'))
        n=report['padded_pages'];self.assertEqual(n%8,0)
        numbers=[p for row in report['imposition'] for p in row['booklet_pages']]
        self.assertEqual(sorted(numbers),list(range(1,n+1)))
        for piece in range(n//4):
            outside=booklet.pairs(n,piece)
            inside=booklet.pairs(n,piece,True)
            self.assertEqual(outside[1]+1,inside[0])
            self.assertEqual(inside[1]+1,outside[0])
        reading=PdfReader(ROOT/'output/pdf/apocalypi-booklet-reading.pdf')
        printing=PdfReader(ROOT/'output/pdf/apocalypi-booklet-print-letter.pdf')
        self.assertEqual(len(printing.pages),1+n//4)
        for page in reading.pages:
            self.assertAlmostEqual(float(page.mediabox.width),booklet.W,places=3)
            self.assertAlmostEqual(float(page.mediabox.height),booklet.H,places=3)
        for page in printing.pages:
            self.assertEqual(list(page.mediabox),[0,0,612,792])
        self.assertEqual(printing.trailer['/Root']['/ViewerPreferences']['/Duplex'],'/DuplexFlipLongEdge')
        admin=printing.pages[0].extract_text()
        self.assertIn(report['print_range'],admin)
        self.assertIn('EXCLUDE',admin)
        self.assertNotIn('Table of contents',reading.pages[2].extract_text()[:20])

    def test_selected_manuals_all_covered_and_raw_sources_excluded(self):
        report=json.loads((ROOT/'output/pdf/apocalypi-booklet-build.json').read_text(encoding='utf-8'))
        plan=json.loads((ROOT/'content/metadata/image-content-plan.json').read_text(encoding='utf-8'))
        covered={p for r in report['index_records'] for p in r['paths']}
        manuals=[r for r in report['index_records'] if r['id']=='LIB-061']
        self.assertEqual(len(manuals),1)
        self.assertGreater(len(manuals[0]['paths']),50)
        selected={f['source'] for f in plan['files']}
        self.assertTrue(covered<=selected)
        manuals={p for p in selected if Path(p).suffix.lower() in ('.pdf','.epub','.djvu')}
        self.assertTrue(manuals<=covered,manuals-covered)
        self.assertNotIn('LIB-002',{r['id'] for r in report['index_records']})
        self.assertFalse(any('wikipedia_en_all_nopic' in p for p in covered))
        self.assertEqual(report['cover_sha256'],booklet.digest(ROOT/'docs/booklet/apocalypi_booklet_source/source/cover.jpeg'))

    def test_attachment_hole_clearance_and_duplex_alignment(self):
        report=json.loads((ROOT/'output/pdf/apocalypi-booklet-build.json').read_text(encoding='utf-8'))
        self.assertEqual(report['attachment_hole']['diameter_mm'],6)
        self.assertEqual(report['attachment_hole']['front_corner'],'upper-left')
        self.assertGreater(booklet.TOP_CLEARANCE,booklet.PUNCH_INSET+booklet.PUNCH_DIAMETER/2)
        n=report['padded_pages']
        for piece in range(n//4):
            front=[col*booklet.W+booklet.punch_position(number+1)[0]
                   for col,number in enumerate(booklet.pairs(n,piece))]
            back=[col*booklet.W+booklet.punch_position(number+1)[0]
                  for col,number in enumerate(booklet.pairs(n,piece,True))]
            for actual,expected in zip(sorted(back),sorted(2*booklet.W-x for x in front)):
                self.assertAlmostEqual(actual,expected)
        reading=PdfReader(ROOT/'output/pdf/apocalypi-booklet-reading.pdf')
        for number,page in enumerate(reading.pages,1):
            def check_text(text,cm,tm,font,size):
                if not text.strip() or text.strip()=='PUNCH 6 mm': return
                y=tm[4]*cm[1]+tm[5]*cm[3]+cm[5]
                self.assertLessEqual(y+size,booklet.H-booklet.PUNCH_INSET-booklet.PUNCH_DIAMETER/2,
                                     f'Text enters punch strip on page {number}: {text!r}')
            page.extract_text(visitor_text=check_text)
        admin=' '.join(PdfReader(ROOT/'output/pdf/apocalypi-booklet-print-letter.pdf').pages[0].extract_text().split())
        self.assertIn('Punch a 6 mm hole',admin)
        self.assertIn('Never puncture the Faraday pouch',admin)


if __name__=='__main__':unittest.main(verbosity=2)
