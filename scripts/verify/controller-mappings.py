#!/usr/bin/env python3
"""Controller priority, all USB profiles, unknown setup and SDL2 virtual tests."""
import argparse
import copy
import ctypes as C
import importlib.util
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

options = argparse.ArgumentParser(description=__doc__)
options.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
options.add_argument('--sdl2', action='store_true')
options.add_argument('--gui', action='store_true')
options.add_argument('--data', type=Path)
options.add_argument('--screenshot', type=Path)
args = options.parse_args()
ROOT = args.root.resolve()
RUNTIME = ROOT / 'image/overlay/opt/apocalypi' if (ROOT / 'image').exists() else ROOT
DATA = ROOT / 'image/overlay/usr/share/apocalypi' if (ROOT / 'image').exists() else Path('/usr/share/apocalypi')
DATA = args.data or DATA
sys.path.insert(0, str(RUNTIME))
import controller_input as m
from controller_setup import SetupDialog
spec = importlib.util.spec_from_file_location('launcher', RUNTIME / 'launcher.py')
launcher = importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)
DB = m.load_database(DATA / 'gamecontrollerdb-usb.txt')
WIRE = next(g for g, (name, _) in DB.items() if 'Xbox Series' in name)


class Fake:
    def __init__(self, guid=WIRE, name='Test Controller'):
        self.guid, self.name = guid, name
        self.buttons, self.axes, self.hats = {}, {}, {}
    def get_guid(self): return self.guid
    def get_name(self): return self.name
    def get_instance_id(self): return 42
    def get_numbuttons(self): return 20
    def get_numaxes(self): return 6
    def get_numhats(self): return 1
    def get_button(self, i): return self.buttons.get(i, 0)
    def get_axis(self, i): return self.axes.get(i, 0)
    def get_hat(self, i): return self.hats.get(i, (0, 0))
    def clear(self): self.buttons.clear(); self.axes.clear(); self.hats.clear()
    def activate(self, binding):
        kind, index, value = binding['type'], int(binding['id']), int(binding['value'])
        if kind == 'button': self.buttons[index] = 1
        elif kind == 'axis': self.axes[index] = value
        else: self.hats[index] = ({2: 1, 8: -1}.get(value, 0), {1: 1, 4: -1}.get(value, 0))


class Profiles(unittest.TestCase):
    def test_all_usb_profiles_resolve_each_control(self):
        self.assertEqual(len(DB), 25)
        for guid, (name, _) in DB.items():
            device = Fake(guid, name)
            config, source = m.resolve(device, [], DB)
            self.assertEqual(source, 'profile')
            for node in config.findall('input'):
                action = m.NAMES.get(node.get('name'))
                if action:
                    device.clear(); device.activate(node.attrib)
                    self.assertEqual(m.pressed_actions(device, config), {action}, (name, guid, node.attrib))

    def test_saved_controls_win_and_crc_only_alias(self):
        device = Fake()
        config = m.profile_config(device, DB)
        config.find("input[@name='a']").set('id', '17')
        resolved, source = m.resolve(device, [config], DB)
        self.assertIs(resolved, config); self.assertEqual(source, 'saved')
        device.guid = WIRE[:4] + 'abcd' + WIRE[8:]
        self.assertIs(m.resolve(device, [config], DB)[0], config)
        device.guid = WIRE[:-8] + 'ffff0000'
        self.assertEqual(m.resolve(device, [config], DB), (None, 'unknown'))
        device.guid = '0500' + WIRE[4:]
        self.assertEqual(m.resolve(device, [config], DB), (None, 'unknown'))
        wireless = copy.deepcopy(config); wireless.set('deviceGUID', device.guid)
        self.assertEqual(m.resolve(device, [wireless], DB)[1], 'saved')

    def test_unknown_same_name_never_guesses(self):
        for guid in ('00000000000000000000000000000000', '0500' + WIRE[4:]):
            device = Fake(guid, DB[WIRE][0]); device.buttons[0] = 1; device.hats[0] = (0, 1)
            with tempfile.TemporaryDirectory() as folder:
                pad = launcher.Pad(backend=SimpleNamespace(devices=lambda: {42: device}, close=lambda: None),
                    config_path=Path(folder) / 'input.cfg', database_path=DATA / 'gamecontrollerdb-usb.txt')
                self.assertEqual(pad.actions(), set()); self.assertEqual(pad.unknown, [device])

    def test_saved_file_and_game_profiles_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.cfg'
            custom = m.profile_config(Fake(), DB)
            custom.find("input[@name='a']").set('id', '17')
            self.assertTrue(m.save_config(custom, path, integrate=False))
            before = path.read_bytes()
            with patch.object(m, 'configure_emulators', side_effect=AssertionError('must preserve')):
                self.assertFalse(m.save_config(m.profile_config(Fake(), DB), path))
            self.assertEqual(path.read_bytes(), before)
            other = Fake(next(g for g in DB if g != WIRE))
            self.assertTrue(m.save_config(m.profile_config(other, DB), path, integrate=False))
            self.assertEqual(ET.tostring(m.read_configs(path)[0]), ET.tostring(custom))
            self.assertTrue(path.with_name(path.name + '.before-controller-profiles').exists())

    def test_press_hold_release_and_disconnect(self):
        device = Fake()
        connected = {42: device}
        with tempfile.TemporaryDirectory() as folder:
            pad = launcher.Pad(backend=SimpleNamespace(devices=lambda: dict(connected), close=lambda: None),
                config_path=Path(folder) / 'input.cfg', database_path=DATA / 'gamecontrollerdb-usb.txt')
            device.buttons[4] = 1
            self.assertEqual(pad.actions(), {'prev-down'})
            self.assertEqual(pad.actions(), set())
            connected.clear()
            self.assertEqual(pad.actions(), {'prev-up'})
            device.clear(); connected[42] = device
            self.assertEqual(pad.actions(), set())

    def test_existing_retroarch_profiles_are_never_reconfigured(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            hook = directory / 'hook.sh'; hook.write_text('fixture')
            configs = directory / 'autoconfig'; configs.mkdir()
            config = configs / 'custom.cfg'; config.write_text('input_device = "Test Controller"\ninput_a_btn = "17"\n')
            before = config.read_bytes()
            with patch.object(m.subprocess, 'run', side_effect=AssertionError('saved game mapping must win')):
                m.configure_emulators(m.profile_config(Fake(), DB), directory, hook, configs)
            self.assertEqual(config.read_bytes(), before)
            config.unlink()
            temporary = directory / 'es_temporaryinput.cfg'; temporary.write_text('retained temporary data')
            def invoke(argv, **kwargs):
                mapped = ET.parse(temporary).find('inputConfig')
                self.assertEqual(mapped.get('deviceGUID'), WIRE)
                self.assertEqual(len(mapped.findall('input')), 21)
                return SimpleNamespace(returncode=0, stdout='configured\n', stderr='')
            with patch.object(m.subprocess, 'run', side_effect=invoke):
                m.configure_emulators(m.profile_config(Fake(), DB), directory, hook, configs, directory / 'setup.log')
            self.assertEqual(temporary.read_text(), 'retained temporary data')

    def test_skipped_unknown_cannot_inherit_es_name_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.cfg'
            device = Fake('03000000ffff0000ffff000011010000', DB[WIRE][0])
            existing = m.profile_config(Fake(), DB)
            m.save_config(existing, path, integrate=False)
            m.block_unknown(m.device_config(device), path)
            records = m.read_configs(path)
            exact = next(c for c in records if c.get('deviceGUID') == device.guid)
            self.assertEqual(exact.findall('input'), [])
            self.assertEqual(m.resolve(device, records, DB), (None, 'unknown'))
            learned = m.device_config(device)
            ET.SubElement(learned, 'input', name='a', type='button', id='7', value='1')
            self.assertTrue(m.save_config(learned, path, integrate=False))
            self.assertEqual(m.resolve(device, m.read_configs(path), DB)[1], 'saved')

    def test_capture_neutral_drift_duplicates_and_complete(self):
        device = Fake('03000000ffff0000ffff000011010000')
        device.axes[5] = -1  # Trigger resting at -1 must not prevent neutral.
        capture = m.Capture(device)
        self.assertFalse(capture.feed(device))
        for step in range(len(m.STEPS)):
            device.clear(); device.axes[5] = -1; capture.feed(device)
            if step < 4:
                device.hats[0] = [(0, 1), (0, -1), (-1, 0), (1, 0)][step]
            else:
                device.buttons[step - 4] = 1
            self.assertTrue(capture.feed(device), step)
            self.assertFalse(capture.feed(device), 'Held control must not skip steps')
        self.assertEqual(len(capture.entry.findall('input')), 13)
        self.assertEqual(capture.entry.find("input[@name='hotkeyenable']").get('id'), '7')
        unknown = Fake('03000000ffff0000ffff000011010000')
        axis = m.Capture(unknown); axis.feed(unknown); unknown.axes[1] = -1
        self.assertTrue(axis.feed(unknown))
        unknown.clear(); axis.feed(unknown); unknown.axes[1] = -1
        self.assertFalse(axis.feed(unknown), 'Duplicate control must not be saved twice')

    @unittest.skipUnless(args.gui, 'GUI opt-in')
    def test_library_automatically_prompts_unknown_once_per_connection(self):
        catalog = RUNTIME / 'catalog.json'
        base = ROOT
        if not catalog.exists():
            catalog = Path('/opt/apocalypi/catalog.json'); base = Path('/opt/apocalypi')
        with tempfile.TemporaryDirectory() as folder:
            device = Fake('03000000ffff0000ffff000011010000')
            connected = {42: device}
            pad = launcher.Pad(backend=SimpleNamespace(devices=lambda: dict(connected), close=lambda: None),
                config_path=Path(folder) / 'input.cfg', database_path=DATA / 'gamecontrollerdb-usb.txt')
            app = launcher.CatalogApp(SimpleNamespace(controller=False, content_root=base, catalog=catalog))
            app.pad = pad
            status = [None]
            process = SimpleNamespace(poll=lambda: status[0], terminate=lambda: None)
            def pump():
                end = time.monotonic() + .22
                while time.monotonic() < end:
                    app.window.update(); time.sleep(.02)
            try:
                with patch.object(launcher.subprocess, 'Popen', return_value=process) as launch:
                    pump()
                    self.assertEqual(launch.call_count, 1)
                    self.assertEqual(app.window.state(), 'withdrawn')
                    self.assertIn('--guid', launch.call_args[0][0])
                    status[0] = 0; pump()
                    self.assertIsNone(app.controller_setup)
                    self.assertEqual(launch.call_count, 1, 'Skip must not repeatedly prompt while connected')
                    connected.clear(); pump(); connected[42] = device; status[0] = None; pump()
                    self.assertEqual(launch.call_count, 2)
            finally:
                app.close()

    @unittest.skipUnless(args.gui, 'GUI opt-in')
    def test_setup_gui_skip_and_save(self):
        import tkinter as tk
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.cfg'
            device = Fake('03000000ffff0000ffff000011010000')
            backend = SimpleNamespace(devices=lambda: {42: device})
            root = tk.Tk(); dialog = SetupDialog(root, backend, device, path, integrate=False)
            root.update()
            if args.screenshot:
                from PIL import ImageGrab
                args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                ImageGrab.grab().save(args.screenshot)
            dialog.cancel()
            self.assertFalse(path.exists(), 'Canceled setup must not publish partial controls')
            root = tk.Tk(); dialog = SetupDialog(root, backend, device, path, integrate=False)
            for step in range(12):
                device.clear(); dialog.tick()
                if step < 4: device.hats[0] = [(0, 1), (0, -1), (-1, 0), (1, 0)][step]
                else: device.buttons[step - 4] = 1
                dialog.tick()
            self.assertTrue(dialog.saved)
            self.assertEqual(len(m.read_configs(path)[0].findall('input')), 13)


def virtual_sdl2():
    backend = m.SDL2(DATA / 'gamecontrollerdb-usb.txt')
    lib = backend.lib
    lib.SDL_JoystickAttachVirtual.argtypes = [C.c_int] * 4; lib.SDL_JoystickAttachVirtual.restype = C.c_int
    lib.SDL_JoystickDetachVirtual.argtypes = [C.c_int]; lib.SDL_JoystickDetachVirtual.restype = C.c_int
    for name, value_type in [('Button', C.c_ubyte), ('Hat', C.c_ubyte), ('Axis', C.c_int16)]:
        fn = getattr(lib, 'SDL_JoystickSetVirtual' + name)
        fn.argtypes = [C.c_void_p, C.c_int, value_type]; fn.restype = C.c_int
    index = lib.SDL_JoystickAttachVirtual(1, 6, 20, 1)
    assert index >= 0
    try:
        backend.devices()
        identity = lib.SDL_JoystickGetDeviceInstanceID(index)
        device = backend.opened[identity]
        device.get_guid = lambda: WIRE
        with tempfile.TemporaryDirectory() as folder:
            isolated = SimpleNamespace(devices=lambda: {identity: backend.devices()[identity]}, close=lambda: None)
            pad = launcher.Pad(backend=isolated, config_path=Path(folder) / 'input.cfg', database_path=DATA / 'gamecontrollerdb-usb.txt')
            lib.SDL_JoystickSetVirtualButton(device.pointer, 0, 1)
            assert pad.actions() == {'open'}
            lib.SDL_JoystickSetVirtualButton(device.pointer, 0, 0)
            assert pad.actions() == set()
            lib.SDL_JoystickSetVirtualHat(device.pointer, 0, 1)
            assert pad.actions() == {'up'}
            lib.SDL_JoystickSetVirtualHat(device.pointer, 0, 0)
            lib.SDL_JoystickSetVirtualAxis(device.pointer, 0, -32768)
            backend.devices()
            assert device.get_axis(0) == -1
        lib.SDL_JoystickDetachVirtual(index)
        assert identity not in backend.devices()
        print('PASS actual SDL2: DB registration, virtual button/hat/axis states and hot-unplug', flush=True)
    finally:
        backend.close()


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Profiles))
    if not result.wasSuccessful(): raise SystemExit(1)
    if args.sdl2: virtual_sdl2()
