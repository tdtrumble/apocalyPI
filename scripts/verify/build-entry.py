#!/usr/bin/env python3
"""Regress public build planning and automatic library discovery with tiny fixtures."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import sys
import importlib.machinery

ROOT=Path(__file__).resolve().parents[2]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
builder=load('builder','build-image.py')
catalog=load('catalog','scripts/prepare/launcher-catalog.py')
hardware=load('hardware','scripts/build/configure-hardware.py')
loader=importlib.machinery.SourceFileLoader('display',str(ROOT/'image/overlay/usr/local/bin/apocalypi-display'))
spec=importlib.util.spec_from_loader(loader.name,loader)
display=importlib.util.module_from_spec(spec);loader.exec_module(display)

class BuildEntry(unittest.TestCase):
    def test_card_capacity_cannot_be_bypassed(self):
        with self.assertRaises(ValueError): builder.image_size(32,52)
        self.assertLess(builder.image_size(64),64_000_000_000)
        self.assertEqual(builder.image_size(64,52),52_000_000_000)
        for value in ('0','-1','nan','inf'):
            with self.assertRaises(Exception):builder.positive_gb(value)

    def test_scripted_runs_require_hardware_and_capacity(self):
        for args in (['--yes'],['--yes','--pi','pi1'],['--yes','--pi','pi5','--sd-card-gb','64'],
                     ['--yes','--pi','pi1','--sd-card-gb','32','--size-gb','52']):
            result=subprocess.run([sys.executable,str(ROOT/'build-image.py'),*args],capture_output=True,text=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertNotIn('Scanning library',result.stdout)

    def test_combined_host_space(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            # Each individual reservation fits 130 GB; their sum does not.
            with self.assertRaises(ValueError):
                builder.check_host_space(path,path,52_000_000_000,usage=lambda p:SimpleNamespace(free=130_000_000_000))
            builder.check_host_space(path,path,52_000_000_000,usage=lambda p:SimpleNamespace(free=180_000_000_000))

    def test_kernel_policy_matches_each_generation(self):
        for pi,policy in hardware.HARDWARE.items():
            with self.subTest(pi=pi),tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                (root/'boot').mkdir()
                (root/'boot'/policy['kernel']).touch()
                (root/'boot/config.txt').write_text('[all]\ndtoverlay=vc4-kms-v3d\n')
                release='6.1.21'+policy['module_suffix']
                (root/'lib/modules'/release).mkdir(parents=True)
                with patch.object(hardware.subprocess,'check_output',return_value=release+'\n'):
                    self.assertEqual(hardware.configure(root,pi),release)
                installed=json.loads((root/'etc/apocalypi/hardware.json').read_text())
                self.assertEqual(installed['pi'],pi)
                text=(root/'boot/config.txt').read_text()
                self.assertIn('kernel='+policy['kernel'],text)
                self.assertIn('cma-'+str(policy['cma_mib']),text)
                self.assertEqual(display.display_policy(root/'etc/apocalypi/hardware.json'),
                    (*map(int,policy['max_mode'].split('x')),policy['default_mode']))

    def test_display_defaults_follow_target_and_monitor(self):
        text='Screen 0: maximum 8192 x 8192\nHDMI-1 connected 1920x1080+0+0\n   3840x2160 30.00 +\n   1920x1080 60.00 *\n   1280x720 60.00\n   800x600 60.00\n'
        for pi,policy in hardware.HARDWARE.items():
            w,h=map(int,policy['max_mode'].split('x'))
            with self.subTest(pi=pi),patch.multiple(display,MAX_WIDTH=w,MAX_HEIGHT=h,DEFAULT_MODE=policy['default_mode']):
                info=display.parse_display(text)
                self.assertEqual(info['best'],policy['default_mode'])
                self.assertEqual('3840x2160' in info['modes'],pi=='pi4')
                with patch.object(display.subprocess,'run') as run:
                    with self.assertRaises(ValueError):display.apply(info,'4096x2160')
                    run.assert_not_called()

    def test_capacity_and_small_card_rejection(self):
        library,parts=builder.capacity(35_000_000_000,100_000_000,52_000_000_000)
        self.assertGreater(library,36_100_000_000)
        self.assertGreaterEqual(parts[-1]['size']*512,1_000_000_000)
        with self.assertRaises(ValueError):builder.capacity(35_000_000_000,0,32_000_000_000)

    def test_drop_file_dependencies_and_repeatability(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for d in ('image/profiles','content/metadata','catalog','content/library/new'):(root/d).mkdir(parents=True)
            (root/'image/profiles/pi1b.json').write_text(json.dumps({'content':{
                'include_personal':False,'include_full_wikipedia':False,
                'focused_wikipedia_path':'content/library/wikipedia/focused.zim'}}))
            (root/'content/metadata/manifest.json').write_text('{"items":[]}')
            (root/'content/metadata/acquisition-status.json').write_text('{}')
            (root/'catalog/materials.md').write_text('')
            (root/'catalog/navigation.json').write_text('{"titles":{},"groups":{}}')
            (root/'content/library/new/start.html').write_text('<a href="guide.txt">Read</a><img src="picture.png"/>')
            (root/'content/library/new/guide.txt').write_text('New reference')
            (root/'content/library/new/picture.png').write_bytes(b'asset')
            (root/'content/library/desktop.html').write_text('generated output')
            (root/'content/library/incomplete.part').write_bytes(b'incomplete')
            c,p=catalog.make_catalog(root)
            self.assertEqual(catalog.make_catalog(root),(c,p))
            self.assertEqual(len(p['files']),3)
            self.assertFalse(p['missing']);self.assertFalse(p['blocked_links'])
            self.assertEqual(c['entries'][0]['id'],'LIB-900')
            (root/'content/library/new/start.html').write_text('<a href="../../../../escape.txt">Escape</a>')
            self.assertTrue(catalog.make_catalog(root)[1]['blocked_links'])

if __name__=='__main__':unittest.main(verbosity=2)
