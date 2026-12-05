"""SDL2 controller input and offline profile resolution, shared by ES and Library.

Raw SDL2 controls deliberately share ES's numbering. Saved XML wins over the
bundled database. GUID CRC bytes may vary; bus, product and driver/version may
not. Unknown devices never receive a guessed layout.
"""
import copy
import ctypes as C
import ctypes.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

DATA = Path('/usr/share/apocalypi')
if not DATA.is_dir():
    DATA = Path(__file__).resolve().parents[2] / 'usr/share/apocalypi'
CONFIG = Path.home() / '.emulationstation/es_input.cfg'
NAMES = {'a': 'open', 'b': 'back', 'x': 'links', 'y': 'search', 'start': 'submit',
         'select': 'quit', 'pageup': 'prev', 'pagedown': 'next',
         'leftshoulder': 'prev', 'rightshoulder': 'next',
         'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right'}
STEPS = [('up', 'D-pad UP'), ('down', 'D-pad DOWN'), ('left', 'D-pad LEFT'), ('right', 'D-pad RIGHT'),
         ('a', 'A / south face button (open)'), ('b', 'B / east face button (back)'),
         ('x', 'X / west face button'), ('y', 'Y / north face button'),
         ('leftshoulder', 'L / left shoulder'), ('rightshoulder', 'R / right shoulder'),
         ('start', 'Start / Options / Menu'), ('select', 'Select / Share / View (hotkey)')]


def guid_key(guid):
    guid = guid.lower()
    return guid[:4] + '0000' + guid[8:] if re.fullmatch('[0-9a-f]{32}', guid) else guid


def read_configs(path=CONFIG):
    return ET.parse(path).findall("inputConfig[@type='joystick']") if path.exists() else []


def saved_config(configs, guid):
    configs = [c for c in configs if c.get('apocalypiStatus') != 'needs-setup']
    exact = next((c for c in configs if c.get('deviceGUID', '').lower() == guid.lower()), None)
    if exact is not None:
        return exact
    return next((c for c in configs if guid_key(c.get('deviceGUID', '')) == guid_key(guid)), None)


def load_database(path=None):
    path = path or DATA / 'gamecontrollerdb-usb.txt'
    records = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            parts = line.split(',')
            records[guid_key(parts[0])] = (parts[1], dict(p.split(':', 1) for p in parts[2:] if ':' in p))
    return records


def binding(value, direction=1):
    """Translate SDL mapping syntax to the raw-control XML ES understands."""
    match = re.fullmatch(r'([+-]?)([bah])(\d+)(?:\.(\d+))?(~?)', value)
    if not match:
        raise ValueError('Unsupported controller binding: ' + value)
    sign, kind, index, mask, invert = match.groups()
    if kind == 'b':
        return dict(type='button', id=index, value='1')
    if kind == 'h' and mask:
        return dict(type='hat', id=index, value=mask)
    if kind == 'a':
        amount = (-1 if sign == '-' else 1 if sign == '+' else direction) * (-1 if invert else 1)
        return dict(type='axis', id=index, value=str(amount))
    raise ValueError('Invalid controller binding: ' + value)


def profile_config(device, database):
    record = database.get(guid_key(device.get_guid()))
    if record is None:
        return None
    _, mapping = record
    entry = device_config(device)
    for name, field in [('a', 'a'), ('b', 'b'), ('x', 'x'), ('y', 'y'), ('start', 'start'),
                        ('select', 'back'), ('leftshoulder', 'leftshoulder'), ('rightshoulder', 'rightshoulder'),
                        ('up', 'dpup'), ('down', 'dpdown'), ('left', 'dpleft'), ('right', 'dpright')]:
        ET.SubElement(entry, 'input', name=name, **binding(mapping[field]))
    for prefix, axis in [('leftanalog', 'left'), ('rightanalog', 'right')]:
        for name, field, sign in [('left', 'x', -1), ('right', 'x', 1), ('up', 'y', -1), ('down', 'y', 1)]:
            if axis + field in mapping:
                ET.SubElement(entry, 'input', name=prefix + name, **binding(mapping[axis + field], sign))
    select = entry.find("input[@name='select']")
    ET.SubElement(entry, 'input', **dict(select.attrib, name='hotkeyenable'))
    return entry


def device_config(device):
    guid = device.get_guid()
    return ET.Element('inputConfig', type='joystick', deviceName=device.get_name().strip(), deviceGUID=guid,
        vendorId=str(int.from_bytes(bytes.fromhex(guid)[4:6], 'little')),
        productId=str(int.from_bytes(bytes.fromhex(guid)[8:10], 'little')))


def resolve(device, configs, database):
    saved = saved_config(configs, device.get_guid())
    if saved is not None:
        return saved, 'saved'
    preset = profile_config(device, database)
    return preset, 'profile' if preset is not None else 'unknown'


def active_inputs(device):
    values = []
    for i in range(device.get_numbuttons()):
        if device.get_button(i):
            values.append(dict(type='button', id=str(i), value='1'))
    for i in range(device.get_numhats()):
        x, y = device.get_hat(i)
        mask = (1 if y > 0 else 4 if y < 0 else 0) | (2 if x > 0 else 8 if x < 0 else 0)
        if mask:
            values.append(dict(type='hat', id=str(i), value=str(mask)))
    for i in range(device.get_numaxes()):
        value = device.get_axis(i)
        if abs(value) > .65:
            values.append(dict(type='axis', id=str(i), value='1' if value > 0 else '-1'))
    return values


def pressed_actions(device, config):
    pressed = set()
    for item in config.findall('input'):
        action = NAMES.get(item.get('name'))
        if not action:
            continue
        index, value = int(item.get('id')), int(item.get('value'))
        kind = item.get('type')
        on = False
        if kind == 'button' and 0 <= index < device.get_numbuttons():
            on = bool(device.get_button(index))
        elif kind == 'axis' and 0 <= index < device.get_numaxes():
            on = device.get_axis(index) * value > .55
        elif kind == 'hat' and 0 <= index < device.get_numhats():
            x, y = device.get_hat(index)
            mask = (1 if y > 0 else 4 if y < 0 else 0) | (2 if x > 0 else 8 if x < 0 else 0)
            on = bool(mask & value)
        if on:
            pressed.add(action)
    return pressed


def save_config(entry, path=CONFIG, integrate=True):
    """Append a new GUID atomically; never replace a user's saved bindings."""
    tree = ET.parse(path) if path.exists() else ET.ElementTree(ET.Element('inputList'))
    matching = [c for c in tree.findall('inputConfig') if c.get('deviceGUID') == entry.get('deviceGUID')]
    if any(c.get('apocalypiStatus') != 'needs-setup' for c in matching):
        return False
    for placeholder in matching:
        tree.getroot().remove(placeholder)
    tree.getroot().append(copy.deepcopy(entry))
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_name(path.name + '.before-controller-profiles')
        if not backup.exists():
            shutil.copy2(path, backup)
    staged = path.with_suffix('.cfg.controller-new')
    tree.write(staged, encoding='utf-8', xml_declaration=True)
    staged.replace(path)
    if integrate:
        configure_emulators(entry, path.parent)
    return True


def block_unknown(entry, path=CONFIG):
    """Prevent ES's name fallback from assigning a skipped device another layout."""
    placeholder = ET.Element('inputConfig', **dict(entry.attrib, apocalypiStatus='needs-setup'))
    tree = ET.parse(path) if path.exists() else ET.ElementTree(ET.Element('inputList'))
    if any(c.get('deviceGUID') == entry.get('deviceGUID') for c in tree.findall('inputConfig')):
        return
    # Use the same atomic append path; a placeholder contains no input bindings.
    save_config(placeholder, path, integrate=False)


def configure_emulators(entry, directory, hook=None, autoconfig=None, log_path=None):
    """Use RetroPie's own mapper only for devices without saved game profiles."""
    hook = hook or Path('/opt/retropie/supplementary/emulationstation/scripts/inputconfiguration.sh')
    if not hook.exists():
        return
    autoconfig = autoconfig or Path('/opt/retropie/configs/all/retroarch/autoconfig')
    name = entry.get('deviceName')
    for existing in autoconfig.rglob('*.cfg'):
        text = existing.read_text(errors='replace')
        if re.search(r'^input_device\s*=\s*"' + re.escape(name) + r'"\s*$', text, re.M):
            return  # Saved game mappings have the same priority as saved ES XML.
    temporary = directory / 'es_temporaryinput.cfg'
    previous = temporary.read_bytes() if temporary.exists() else None
    try:
        root = ET.Element('inputList')
        root.append(copy.deepcopy(entry))
        ET.ElementTree(root).write(temporary, encoding='utf-8', xml_declaration=True)
        result = subprocess.run(['bash', str(hook)], capture_output=True, text=True, timeout=90)
        log = log_path or Path.home() / '.local/state/apocalypi/controller-setup.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open('a') as output:
            output.write(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError('Game profile setup failed; see controller-setup.log')
    finally:
        if previous is None:
            temporary.unlink(missing_ok=True)
        else:
            temporary.write_bytes(previous)


class Guid(C.Structure):
    _fields_ = [('data', C.c_ubyte * 16)]


class SDL2:
    def __init__(self, database=None):
        self.lib = C.CDLL(C.util.find_library('SDL2-2.0') or 'libSDL2-2.0.so.0')
        signatures = {
            'SDL_InitSubSystem': ([C.c_uint], C.c_int), 'SDL_QuitSubSystem': ([C.c_uint], None),
            'SDL_SetHint': ([C.c_char_p, C.c_char_p], C.c_int), 'SDL_GetError': ([], C.c_char_p),
            'SDL_NumJoysticks': ([], C.c_int), 'SDL_PumpEvents': ([], None), 'SDL_JoystickUpdate': ([], None),
            'SDL_PollEvent': ([C.c_void_p], C.c_int),
            'SDL_JoystickOpen': ([C.c_int], C.c_void_p), 'SDL_JoystickClose': ([C.c_void_p], None),
            'SDL_JoystickGetDeviceInstanceID': ([C.c_int], C.c_int),
            'SDL_JoystickGetAttached': ([C.c_void_p], C.c_int),
            'SDL_JoystickInstanceID': ([C.c_void_p], C.c_int), 'SDL_JoystickGetGUID': ([C.c_void_p], Guid),
            'SDL_JoystickName': ([C.c_void_p], C.c_char_p),
            'SDL_JoystickNumButtons': ([C.c_void_p], C.c_int), 'SDL_JoystickNumAxes': ([C.c_void_p], C.c_int),
            'SDL_JoystickNumHats': ([C.c_void_p], C.c_int),
            'SDL_JoystickGetButton': ([C.c_void_p, C.c_int], C.c_ubyte),
            'SDL_JoystickGetHat': ([C.c_void_p, C.c_int], C.c_ubyte),
            'SDL_JoystickGetAxis': ([C.c_void_p, C.c_int], C.c_int16),
            'SDL_GameControllerAddMapping': ([C.c_char_p], C.c_int),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.lib, name); fn.argtypes = args; fn.restype = result
        self.lib.SDL_SetHint(b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', b'1')
        self.flags = 0x200 | 0x2000
        if self.lib.SDL_InitSubSystem(self.flags) != 0:
            raise RuntimeError(self.lib.SDL_GetError().decode(errors='replace'))
        self.opened = {}
        if database:
            for line in database.read_text(encoding='utf-8').splitlines():
                if line and not line.startswith('#'):
                    if self.lib.SDL_GameControllerAddMapping(line.encode()) < 0:
                        raise RuntimeError('SDL rejected bundled mapping')

    def devices(self):
        self.lib.SDL_PumpEvents()
        event = C.create_string_buffer(64)
        for _ in range(4096):
            if not self.lib.SDL_PollEvent(event):
                break
        self.lib.SDL_JoystickUpdate()
        active = {}
        for index in range(self.lib.SDL_NumJoysticks()):
            identity = self.lib.SDL_JoystickGetDeviceInstanceID(index)
            if identity not in self.opened:
                pointer = self.lib.SDL_JoystickOpen(index)
                if not pointer:
                    continue
                self.opened[identity] = Device(self.lib, pointer)
            active[identity] = self.opened[identity]
        for identity in set(self.opened) - set(active):
            self.lib.SDL_JoystickClose(self.opened.pop(identity).pointer)
        return active

    def close(self):
        for device in self.opened.values():
            self.lib.SDL_JoystickClose(device.pointer)
        self.opened.clear()
        self.lib.SDL_QuitSubSystem(self.flags)


class Device:
    def __init__(self, lib, pointer):
        self.lib, self.pointer = lib, pointer
        self.identity = lib.SDL_JoystickInstanceID(pointer)
        self.guid = bytes(lib.SDL_JoystickGetGUID(pointer).data).hex()
        self.name = (lib.SDL_JoystickName(pointer) or b'Controller').decode(errors='replace').strip()

    def get_guid(self): return self.guid
    def get_name(self): return self.name
    def get_instance_id(self): return self.identity
    def get_numbuttons(self): return self.lib.SDL_JoystickNumButtons(self.pointer)
    def get_numaxes(self): return self.lib.SDL_JoystickNumAxes(self.pointer)
    def get_numhats(self): return self.lib.SDL_JoystickNumHats(self.pointer)
    def get_button(self, index): return self.lib.SDL_JoystickGetButton(self.pointer, index)
    def get_axis(self, index): return self.lib.SDL_JoystickGetAxis(self.pointer, index) / 32768.0
    def get_hat(self, index):
        mask = self.lib.SDL_JoystickGetHat(self.pointer, index)
        return (int(bool(mask & 2)) - int(bool(mask & 8)), int(bool(mask & 1)) - int(bool(mask & 4)))


class Capture:
    """Setup state machine: neutral gating, drift rejection, no partial saves."""
    def __init__(self, device):
        self.entry = device_config(device)
        self.baseline = [device.get_axis(i) for i in range(device.get_numaxes())]
        self.index = 0
        self.armed = False
        self.used = set()

    def feed(self, device):
        values = [v for v in active_inputs(device) if v['type'] != 'axis' or
                  abs(self.baseline[int(v['id'])]) < .35]
        if not values:
            self.armed = True
            return False
        if not self.armed or len(values) != 1 or self.index >= len(STEPS):
            return False
        value = values[0]
        # Diagonal hats and analog face/shoulder controls are ambiguous.
        if value['type'] == 'hat' and value['value'] not in ('1', '2', '4', '8'):
            return False
        if self.index >= 4 and value['type'] != 'button':
            return False
        key = tuple(sorted(value.items()))
        if key in self.used:
            return False
        self.used.add(key)
        ET.SubElement(self.entry, 'input', name=STEPS[self.index][0], **value)
        self.index += 1
        self.armed = False
        if self.index == len(STEPS):
            select = self.entry.find("input[@name='select']")
            ET.SubElement(self.entry, 'input', **dict(select.attrib, name='hotkeyenable'))
        return True
