#!/usr/bin/env python3
"""Host-side catalog, source integrity, archive, navigation and reader regression tests."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


catalog_builder = module('catalog_builder', 'scripts/prepare/launcher-catalog.py')
launcher = module('launcher', 'image/overlay/opt/apocalypi/launcher.py')
seeder = module('seeder', 'scripts/build/seed-emulation-sources.py')
roms = module('roms', 'scripts/prepare/roms.py')


class PreparationTests(unittest.TestCase):
    def test_focused_html_stays_on_build_host_by_default(self):
        content = {'focused_wikipedia_path': 'content/library/wikipedia/LIB-001-focused/collection.zim'}
        article = 'content/library/wikipedia/LIB-001-focused/html/articles/Acclimatization.html'
        self.assertTrue(catalog_builder.profile_excludes(article, content))
        self.assertTrue(catalog_builder.profile_excludes(article.replace('/', '\\'), content))
        self.assertFalse(catalog_builder.profile_excludes(content['focused_wikipedia_path'], content))
        self.assertFalse(catalog_builder.profile_excludes(article, dict(content, include_focused_wikipedia_html=True)))

    def test_display_modes_exclude_interlace_and_unsupported_native(self):
        import runpy
        parse = runpy.run_path(str(ROOT / 'image/overlay/usr/local/bin/apocalypi-display'))['parse_display']
        text = ('Screen 0: minimum 320 x 200, current 1024 x 768, maximum 2048 x 2048\n'
                'HDMI-1 connected primary 1024x768+0+0 794mm x 340mm\n'
                '   3440x1440 60.00\n   1920x1080i 60.00\n   1920x1080 60.00\n'
                '   1280x720 60.00\n   1024x768 60.00*\n')
        display = parse(text)
        self.assertEqual(display['best'], '1024x768')
        self.assertEqual(display['current'], '1024x768')
        self.assertNotIn('3440x1440', display['modes'])
        self.assertNotIn('1920x1080', display['modes'])
        self.assertNotIn('1280x720', display['modes'])
        with self.assertRaises(ValueError):
            parse(text.replace('   1024x768 60.00*\n', ''))
        self.assertEqual(display['monitor'], parse(text.replace('1024x768+0+0', '1920x1080+0+0'))['monitor'])

    def test_text_encoding_and_map_geometry(self):
        import struct
        import zipfile
        self.assertEqual(catalog_builder.clean_label('Moby Dick \u00e2\u20ac\u201d Herman Melville'), 'Moby Dick \u2014 Herman Melville')
        self.assertEqual(catalog_builder.clean_label('Caf\u00e9'), 'Caf\u00e9')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'region.bin'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('abcdabcdab', struct.pack('<IIIiiii', 6, 0x80000010, 4, 1000, 2000, 1100, 2100))
            lon, lat = launcher.map_start(path)
            self.assertAlmostEqual(lon, .008993, places=5)
            self.assertAlmostEqual(lat, .017986, places=5)

    def test_sdl2_saved_supplied_pad(self):
        device = SimpleNamespace(get_instance_id=lambda: 42,
            get_guid=lambda: '0300605b100800000100000010010000',
            get_name=lambda: ' USB Gamepad          ', get_numbuttons=lambda: 12,
            get_numaxes=lambda: 2, get_numhats=lambda: 0,
            get_button=lambda i: int(i == 1), get_axis=lambda i: 0)
        backend = SimpleNamespace(devices=lambda: {42: device}, close=lambda: None)
        pad = launcher.Pad(backend=backend,
            config_path=ROOT / 'image/overlay/usr/share/apocalypi/input-defaults.xml',
            database_path=ROOT / 'image/overlay/usr/share/apocalypi/gamecontrollerdb-usb.txt')
        self.assertEqual(pad.actions(), {'open'})

    def test_navit_keeps_xinclude_prefix_and_one_offline_map(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'navit.xml'
            source.write_text('<config xmlns:xi="http://www.w3.org/2001/XInclude"><navit>'
                '<vehicle source="gpsd://localhost"/><traffic type="null"/>'
                '<mapset><map data="old"/></mapset><mapset/>'
                '<xi:include href="layouts/*.xml"/></navit></config>')
            config = launcher.navit_config(source, '/selected.bin')
            data = ET.tostring(config.getroot(), encoding='unicode')
            self.assertIn('xi:include', data)
            self.assertNotIn('ns0:', data)
            self.assertNotIn('gpsd', data)
            self.assertEqual([m.get('data') for m in config.iter('map')], ['/selected.bin'])
            layout = ROOT / 'image/overlay/usr/share/apocalypi/navit-layout.xml'
            config = launcher.navit_config(source, '/selected.bin', (-97.75, 30.26), layout)
            self.assertGreater(len(list(config.iter('itemgra'))), 100)
            self.assertEqual(config.find('navit').get('default_layout'), 'Car')
            self.assertEqual(config.find('navit').get('center'), '-97.750000 30.260000')
            controls = [o for o in config.iter('osd') if o.get('label') == launcher.MAP_CONTROLS]
            self.assertEqual(len(controls), 1)
            self.assertEqual(controls[0].get('w'), '100%')
            self.assertIn('Gamepad:', controls[0].get('label'))
            self.assertIn('Keyboard:', controls[0].get('label'))
            bindings = {o.get('accesskey'): o.get('command') for o in config.iter('osd') if o.get('accesskey')}
            self.assertEqual(bindings['+'], 'zoom_in()')
            self.assertEqual(bindings['-'], 'zoom_out()')
            self.assertEqual(bindings['q'], 'gui.quit()')

    def test_factory_input_and_custom_guid_migration(self):
        import runpy
        configure = runpy.run_path(str(ROOT / 'image/overlay/usr/local/bin/apocalypi-input-defaults'))['configure']
        profile = ROOT / 'image/overlay/usr/share/apocalypi/input-defaults.xml'
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'es_input.cfg'
            self.assertTrue(configure(config, profile, []))
            self.assertFalse(configure(config, profile, []))
            tree = ET.parse(config)
            custom = tree.find("inputConfig[@type='joystick']")
            custom.find("input[@name='a']").set('id', '7')
            tree.write(config)
            self.assertTrue(configure(config, profile, [('USB Gamepad', '03001234100800000100000010010000')]))
            migrated = ET.parse(config).find("inputConfig[@deviceGUID='03001234100800000100000010010000']")
            self.assertEqual(migrated.find("input[@name='a']").get('id'), '7')

    def test_factory_gamepad_retroarch_profile_matches_frontend(self):
        data = ROOT / 'image/overlay/usr/share/apocalypi'
        pad = ET.parse(data / 'input-defaults.xml').find("inputConfig[@type='joystick']")
        profile = dict(line.split(' = ', 1) for line in
                       (data / 'USB Gamepad.cfg').read_text().splitlines() if ' = ' in line)
        profile = {key: value.strip('"') for key, value in profile.items()}
        guid = bytes.fromhex(pad.get('deviceGUID'))
        self.assertEqual(profile['input_device'], pad.get('deviceName'))
        self.assertEqual(profile['input_driver'], 'udev')
        self.assertEqual(int(profile['input_vendor_id']), int.from_bytes(guid[4:6], 'little'))
        self.assertEqual(int(profile['input_product_id']), int.from_bytes(guid[8:10], 'little'))
        aliases = {'pageup': 'l', 'pagedown': 'r', 'hotkeyenable': 'enable_hotkey'}
        for binding in pad.findall('input'):
            name, kind = binding.get('name'), binding.get('type')
            value = binding.get('id')
            if kind == 'axis':
                sign = '+' if binding.get('value') == '1' else '-'
                self.assertEqual(profile[f'input_{name}_axis'], sign + value)
            else:
                self.assertEqual(profile[f'input_{aliases.get(name, name)}_btn'], value)
        self.assertEqual(profile['input_exit_emulator_btn'], profile['input_start_btn'])

    def test_selected_content_and_link_closure(self):
        catalog, plan = catalog_builder.make_catalog()
        self.assertFalse(plan['missing'])
        self.assertFalse(plan['blocked_links'])
        self.assertGreaterEqual(len(catalog['entries']), 124)
        self.assertNotIn('LIB-002', {e['id'] for e in catalog['entries']})
        sources = {f['source'] for f in plan['files']}
        self.assertTrue(all(f['path'] in sources for e in catalog['entries'] for f in e['files']))
        self.assertFalse(any('/personal/' in p or p.endswith('.osm.pbf') or 'wikipedia_en_all_nopic' in p for p in sources))
        self.assertTrue(any(p.endswith('apocalypi-wikipedia-focused_en_2026-06.zim') for p in sources))
        self.assertLess(plan['total_bytes'], 42_000_000_000)
        self.assertTrue(any('/LIB-061/' in p for p in sources))

    def test_html_reader_retains_images_and_links(self):
        page = launcher.PageText()
        page.feed('<h1>Repair</h1><script>unwanted()</script><p>Turn <b>off</b>.</p><a href="manual.pdf">Full manual</a><img src="diagram.png" alt="Wiring">')
        self.assertIn('Turn off.', page.text)
        self.assertNotIn('unwanted', page.text)
        self.assertEqual(page.links, [('Full manual', 'manual.pdf'), ('Illustration: Wiring', 'diagram.png')])

    def test_local_paths_cannot_escape_payload(self):
        self.assertEqual(launcher.local_path(ROOT, 'content/library/../metadata/manifest.json'), (ROOT / 'content/metadata/manifest.json').resolve())
        with self.assertRaises(ValueError):
            launcher.local_path(ROOT, '../outside.txt')

    def test_all_cached_source_hashes_and_pinned_submodules(self):
        lock = json.loads((ROOT / 'image/emulation-sources.lock.json').read_text())
        self.assertEqual(len(lock['projects']), 8)
        self.assertGreater(len(lock['archives']), len(lock['projects']))
        for archive in lock['archives']:
            path = ROOT / archive['path']
            self.assertEqual(path.stat().st_size, archive['bytes'])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), archive['sha256'])
            self.assertRegex(archive['commit'], r'^[a-f0-9]{40}$')
            with tarfile.open(path) as tar:
                self.assertTrue(tar.getmembers())

    def test_rom_inventory_preserves_names_and_systems(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / 'content/roms/gb'
            directory.mkdir(parents=True)
            (directory / 'Example Game.GB').write_bytes(b'test fixture only')
            (directory / 'README.md').write_text('No ROM')
            for system, suffix in [('nes', '.NES'), ('gamegear', '.gg'), ('pcengine', '.pce')]:
                added = root / 'content/roms' / system
                added.mkdir()
                (added / ('Example' + suffix)).write_bytes(b'test fixture only')
            for system, suffix in [('megadrive', '.md'), ('snes', '.sfc')]:
                unsupported = root / 'content/roms' / system
                unsupported.mkdir()
                (unsupported / ('Unsupported' + suffix)).write_bytes(b'excluded')
            files = roms.inventory(root)
            self.assertEqual(len(files), 4)
            self.assertEqual(files[0]['destination'], 'gb/Example Game.GB')
            self.assertEqual({f['system'] for f in files}, {'gb', 'nes', 'gamegear', 'pcengine'})

    def test_sources_unpack_with_required_submodules(self):
        # Full verified cache extraction exercises the exact input layout used by provision-pi.sh.
        target = ROOT / 'build/work/emulation-source-test'
        if target.exists():
            self.assertTrue((target / 'apocalypi-theme-carbon/carbon.xml').exists(), 'Incomplete previous extraction; remove it before retrying')
        else:
            seeder.seed(ROOT, target)
        lock = json.loads((ROOT / 'image/emulation-sources.lock.json').read_text())
        for entry in lock['archives']:
            if entry['id'] in {'lr-quicknes', 'lr-genesis-plus-gx', 'lr-beetle-pce-fast'}:
                destination = target / 'tmp/build' / entry['id']
                if not destination.exists():
                    seeder.unpack(ROOT / entry['path'], destination)
                self.assertTrue(any((destination / name).exists() for name in ('Makefile', 'Makefile.libretro')))
        for relative in ('retropie_packages.sh', 'tmp/build/retroarch/retroarch.c',
                         'tmp/build/emulationstation/external/pugixml/src/pugixml.cpp',
                         'tmp/build/lr-gambatte/Makefile.libretro'):
            self.assertTrue((target / relative).exists(), relative)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.app = launcher.CatalogApp(SimpleNamespace(controller=False,
            content_root=ROOT, catalog=ROOT / 'image/overlay/opt/apocalypi/catalog.json'))
        self.app.root.update()

    def tearDown(self):
        if not self.app.closed:
            self.app.close()

    def settle(self):
        end = time.monotonic() + 15
        while self.app.busy and time.monotonic() < end:
            self.app.root.update()
            time.sleep(.03)
        self.app.root.update()
        self.assertFalse(self.app.busy)
        self.assertFalse(self.app.details.cget('text').startswith('Cannot'), self.app.details.cget('text'))

    def test_user_files_controller_actions_and_back(self):
        app = self.app
        with tempfile.TemporaryDirectory() as temporary:
            app.user_root = Path(temporary).resolve()
            (app.user_root / 'folder').mkdir()
            (app.user_root / 'folder/personal.txt').write_text('Personal reference')
            app.open_user_files()
            self.assertEqual(app.location[0], 'user')
            app.action('open')
            self.assertEqual(app.items[0]['title'], 'personal.txt')
            app.action('open')
            self.settle()
            self.assertIn('Personal reference', app.text.get('1.0', 'end'))
            app.action('back')
            self.assertEqual(app.items[0]['title'], 'personal.txt')
            app.action('back')
            self.assertEqual(app.items[0]['title'], 'folder')
            app.action('back')
            self.assertEqual(app.location[0], 'catalog')

    def test_navigation_search_reader_and_back(self):
        app = self.app
        app.query.set('LIB-124')
        app.populate()
        self.assertEqual(len(app.items), 1)

        app.action('open')
        self.assertEqual(app.location[0], 'files')
        html_item = next(i for i, item in enumerate(app.items) if item['format'] == 'html')
        app.list.selection_clear(0, 'end')
        app.list.selection_set(html_item)
        app.action('open')
        self.settle()
        self.assertTrue(app.reader_mode)
        self.assertTrue(app.reader_links)
        app.action('links')
        self.assertTrue(app.link_mode)
        app.back()
        self.assertEqual(app.location[0], 'files')
        app.back()
        self.assertEqual(app.query.get(), 'LIB-124')
        self.assertEqual(len(app.items), 1)

    def test_literature_shelf_and_visible_article_links(self):
        app = self.app
        self.assertFalse(any(e['id'] == 'LIB-072' for e in app.items))
        shelf = next(i for i, e in enumerate(app.items) if e['id'] == 'BOOKS')
        app.list.selection_clear(0, 'end'); app.list.selection_set(shelf)
        app.open_selected()
        self.assertEqual(app.location[0], 'shelf')
        self.assertEqual(len(app.items), 40)
        self.assertTrue(any(e['id'] == 'LIB-072' for e in app.items))
        app.location = ('document', 'test.html')
        app.show_text(('An article', [('Open map', 'map.png')]))
        app.window.geometry('640x480')
        app.window.update()
        app.action('links')
        app.window.update()
        self.assertTrue(app.link_mode)
        self.assertIn('LINKS SELECTED', app.links_label.cget('text'))
        self.assertGreater(app.links.winfo_height(), 40)

    def test_virtual_keyboard_and_epub(self):
        app = self.app
        app.args.controller = True
        app.ask_search()
        for key in ('r', 'a', 'd', 'i', 'o'):
            app.keyboard_key(key)
        app.action('submit')
        self.assertEqual(app.query.get(), 'radio')
        self.assertTrue(app.items)
        entry = next(e for e in app.catalog if e['id'] == 'LIB-072')
        epub = next(f for f in entry['files'] if f['format'] == 'epub')
        app.open_document(str(ROOT / epub['path']))
        self.settle()
        self.assertIn('Iliad', app.text.get('1.0', 'end'))

    def test_pdf_page_render_and_zoom(self):
        import shutil
        if not shutil.which('pdftoppm'):
            self.skipTest('Poppler is not installed on this host')
        app = self.app
        entry = next(e for e in app.catalog if e['id'] == 'LIB-007')
        pdf = next(f for f in entry['files'] if f['format'] == 'pdf')
        app.open_document(str(ROOT / pdf['path']))
        self.settle()
        self.assertGreater(app.pdf_pages, 1)
        app.action('next')
        self.settle()
        self.assertEqual(app.pdf_page, 2)
        app.zoom(1.25)
        self.settle()
        self.assertEqual(app.pdf_zoom, 1.25)

    def test_capture_desktop_and_controller_layout(self):
        from PIL import ImageGrab
        app = self.app
        output = ROOT / 'build/preview'
        output.mkdir(exist_ok=True)
        for mode in ('desktop', 'controller'):
            if mode == 'controller':
                app.root.option_add('*Font', ('DejaVu Sans', 18))
                for widget in (app.list, app.heading, app.details):
                    widget.configure(font=('DejaVu Sans', 18))
            app.root.update()
            app.root.lift()
            app.root.update()
            time.sleep(.2)
            x, y = app.root.winfo_rootx(), app.root.winfo_rooty()
            try:
                if sys.platform == 'win32':
                    handle = int(app.window.wm_frame(), 16)
                    preview = ImageGrab.grab(window=handle)
                else:
                    preview = ImageGrab.grab(bbox=(x, y, x + app.root.winfo_width(), y + app.root.winfo_height()))
            except OSError as error:
                self.skipTest('Window capture is unavailable in this execution session: ' + str(error))
            preview.save(output / (mode + '.png'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true')
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PreparationTests)
    if args.gui:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(GuiTests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
