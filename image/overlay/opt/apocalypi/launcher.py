#!/usr/bin/env python3
"""Lightweight offline catalog and reader. Desktop: Tk only. Controller: SDL joystick input."""
import argparse
import html
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import queue
import re
import shutil
import signal
import struct
import sys
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_input


class PageText(HTMLParser):
    """Readable offline HTML, retaining links and illustrations as selectable items."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links = [], []
        self.skip = 0
        self.anchor = None
        self.seen_links = set()
        self.images = []

    def add_link(self, label, ref):
        parsed = urlsplit(ref)
        if (parsed.scheme or parsed.netloc) and not (parsed.scheme == 'http' and parsed.hostname == '127.0.0.1' and parsed.port == 8877):
            return
        if ref not in self.seen_links:
            self.links.append((label, ref))
            self.seen_links.add(ref)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('script', 'style'):
            self.skip += 1
        if self.skip:
            return
        if tag in ('p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'section'):
            self.parts.append('\n')
        if tag == 'td':
            self.parts.append(' | ')
        if tag == 'a' and attrs.get('href'):
            self.anchor = [attrs['href'], []]
        if tag == 'img' and attrs.get('src'):
            self.add_link('Illustration: ' + (attrs.get('alt') or 'Image'), attrs['src'])
            marker = '[[inline-image-' + str(len(self.images)) + ']]'
            self.images.append((marker, attrs['src']))
            self.parts.append('\n' + marker + '\n')
            self.parts.append(' [Illustration: ' + (attrs.get('alt') or 'see links') + '] ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        if tag == 'a' and self.anchor:
            href, label = self.anchor
            self.add_link(' '.join(''.join(label).split()) or href, href)
            self.anchor = None
        if tag in ('p', 'div', 'li', 'tr', 'h1', 'h2', 'h3') and not self.skip:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self.anchor:
                self.anchor[1].append(data)

    @property
    def text(self):
        return re.sub(r'\n[ \t\r]*\n(?:[ \t\r]*\n)+', '\n\n', ''.join(self.parts)).strip()


def local_path(root, value):
    raw = str(value)
    path = (Path(raw) if Path(raw).is_absolute() else root / unquote(urlsplit(raw).path)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('This link is outside the installed collection.')
    return path


def user_files(directory, root):
    """List one folder only; never follow symlinks outside User Files."""
    directory = local_path(root, directory)
    result = []
    for path in directory.iterdir():
        try:
            resolved = local_path(root, path)
            if not resolved.is_file() and not resolved.is_dir():
                continue
            result.append(dict(title=path.name, path=str(resolved),
                format='folder' if resolved.is_dir() else (path.suffix[1:] or 'file')))
        except (ValueError, OSError):
            continue
    return sorted(result, key=lambda e: (e['format'] != 'folder', e['title'].casefold()))


class Pad:
    def __init__(self, backend=None, config_path=None, database_path=None):
        self.config_path = config_path or controller_input.CONFIG
        self.database_path = database_path or controller_input.DATA / 'gamecontrollerdb-usb.txt'
        self.database = controller_input.load_database(self.database_path)
        self.backend = backend or controller_input.SDL2(self.database_path)
        self.devices = {}
        self.previous = set()
        self.repeat_at = 0
        self.config_mtime = None
        self.configs = []
        self.unknown = []
        self.reload_configs()

    def reload_configs(self):
        self.configs = controller_input.read_configs(self.config_path)
        self.config_mtime = self.config_path.stat().st_mtime_ns if self.config_path.exists() else None

    def actions(self):
        stamp = self.config_path.stat().st_mtime_ns if self.config_path.exists() else None
        if stamp != self.config_mtime:
            self.reload_configs()
        self.devices = self.backend.devices()
        pressed = set()
        self.unknown = []
        for device in self.devices.values():
            config, source = controller_input.resolve(device, self.configs, self.database)
            if config is None:
                self.unknown.append(device)
            else:
                pressed.update(controller_input.pressed_actions(device, config))
        result = pressed - self.previous
        pages = {'prev', 'next'}
        released = self.previous - pressed
        result = (result - pages) | {a + '-down' for a in result & pages} | {a + '-up' for a in released & pages}
        now = time.monotonic()
        if result:
            self.repeat_at = now + .4
        elif now >= self.repeat_at:
            result = pressed & {'up', 'down', 'left', 'right'}
            self.repeat_at = now + .12
        self.previous = pressed
        return result

    def close(self):
        self.backend.close()


def map_start(path):
    """Find real mapped road geometry, rather than starting in Munich or ocean.

    Navit binfiles are ZIP tiles with little-endian item headers and Mercator
    coordinates. Inspect only bounded-size detailed tiles, never the whole map.
    """
    with zipfile.ZipFile(path) as archive:
        tiles = sorted((i for i in archive.infolist() if re.fullmatch('[abcd]{8,}', i.filename)
                        and 24 <= i.file_size <= 2_000_000), key=lambda i: i.compress_size, reverse=True)
        for tile in tiles[:12]:
            data = archive.read(tile)
            offset = 0
            while offset + 12 <= len(data):
                size, kind, coordinates = struct.unpack_from('<III', data, offset)
                end = offset + (size + 1) * 4
                if size < 2 or end > len(data) or coordinates > size - 2:
                    break
                # Linear features are 0x80000000..0xbfffffff (areas start at 0xc0000000).
                if 0x80000000 < kind < 0xc0000000 and coordinates >= 4 and coordinates % 2 == 0:
                    x, y = struct.unpack_from('<ii', data, offset + 12)
                    if abs(x) <= 20_100_000 and abs(y) <= 20_100_000:
                        return math.degrees(x / 6371000), math.degrees(2 * math.atan(math.exp(y / 6371000)) - math.pi / 2)
                offset = end
    raise ValueError('No usable street geometry found in this map.')


MAP_CONTROLS = (
    r'Gamepad: D-pad pan/choose | A menu/OK | B menu back\n'
    r'Gamepad: L/R zoom out/in | Select close map\n'
    r'Keyboard: arrows pan/choose | Enter menu/OK | Esc menu back\n'
    r'Keyboard: -/+ zoom | Q close map'
)


def navit_config(source, path, center=None, layout=None):
    # Navit expects the literal xi prefix; ElementTree otherwise emits ns0,
    # which Navit's own configuration parser does not recognize.
    ET.register_namespace('xi', 'http://www.w3.org/2001/XInclude')
    config = ET.parse(source)
    for navit in config.iter('navit'):
        # Static text uses Navit's own lightweight overlays, without a second
        # desktop window or additional display surface covering the whole map.
        ET.SubElement(navit, 'osd', dict(enabled='yes', type='text', x='0', y='-106',
            w='100%', h='106', align='5', font_size='300', background_color='#132d2eff',
            text_color='#f3ecd5', label=MAP_CONTROLS))
        for x, icon, command, key in (
                ('8', 'zoom_out.png', 'zoom_out()', '-'),
                ('56', 'zoom_in.png', 'zoom_in()', '+'),
                ('-48', 'gui_quit.png', 'gui.quit()', 'q')):
            ET.SubElement(navit, 'osd', dict(enabled='yes', type='button', x=x, y='8',
                w='40', h='40', src=icon, command=command, accesskey=key))
    style = Path(layout) if layout else Path(__file__).with_name('navit-layout.xml')
    if not style.exists():
        style = Path('/usr/share/apocalypi/navit-layout.xml')
    if style.exists():
        # Bullseye's package omits the drawing layouts referenced by its config.
        # Embed our pinned style instead of relying on absent wildcard includes.
        for navit in config.iter('navit'):
            for child in list(navit):
                if child.tag == 'layout' or child.tag == '{http://www.w3.org/2001/XInclude}include':
                    navit.remove(child)
            drawing = ET.parse(style).getroot()
            for polygon in drawing.iter('polygon'):
                # Optional pattern textures are also absent from Bullseye's
                # data package. Keep the style's color fill without that asset.
                for key in ('src', 'w', 'h'):
                    polygon.attrib.pop(key, None)
            navit.append(drawing)
            navit.set('default_layout', 'Car')
    if center is not None:
        for navit in config.iter('navit'):
            navit.set('center', f'{center[0]:.6f} {center[1]:.6f}')
            navit.set('zoom', '32')
            navit.set('tracking', '0')
            navit.set('orientation', '0')
    mapsets = list(config.iter('mapset'))
    if not mapsets:
        raise ValueError('Navit stock configuration has no mapset.')
    for parent in config.iter():
        for child in list(parent):
            if child.tag in ('vehicle', 'traffic'):
                parent.remove(child)  # Offline viewer: no GPS daemon or traffic feed.
    for mapset in mapsets:
        mapset.set('enabled', 'no')
        for child in list(mapset):
            mapset.remove(child)
    selected = mapsets[0]
    selected.set('enabled', 'yes')
    for child in list(selected):
        selected.remove(child)
    ET.SubElement(selected, 'map', {'type': 'binfile', 'enabled': 'yes', 'data': str(path)})
    return config


class CatalogApp:
    def __init__(self, args):
        self.args = args
        self.closed = False
        self.base = args.content_root.resolve()
        self.user_root = getattr(args, 'user_files', Path('/var/lib/apocalypi/User Files')).resolve()
        self.catalog = json.loads(args.catalog.read_text(encoding='utf-8'))['entries']
        self.catalog = [entry for entry in self.catalog if entry['id'] != 'LIB-002']
        literature = [e for e in self.catalog if e.get('category') in ('Literature', 'Classic literature')]
        self.shelves = [e for e in self.catalog if e not in literature]
        if literature:
            self.shelves.append(dict(id='BOOKS', title='Literature', category=literature[0]['category'],
                status=f'{len(literature)} books - open to browse titles and authors', children=literature, files=[]))
        self.root = tk.Tk()
        self.root.title('apocalyPI — Offline library')
        self.root.geometry('1000x700')
        self.root.minsize(480, 360)
        self.root.attributes('-fullscreen', args.controller)
        self.root.option_add('*Font', ('DejaVu Sans', 18 if args.controller else 11))
        self.root.configure(bg='#132d2e')
        self.window = self.root
        # Keep reading lines and toolbar usable on both small and ultrawide screens.
        self.root = tk.Frame(self.window, bg='#132d2e')
        self.root.pack(fill='both', expand=True)
        self.layout_after = None
        self.stack = []
        self.location = ('catalog', None)
        self.items = []
        self.reader_links = []
        self.reader_mode = False
        self.link_mode = False
        self.keyboard = None
        self.pdf_page = 1
        self.pdf_pages = 1
        self.pdf_zoom = 1.0
        self.pdf_info = {}
        self.pdf_caches = {f['path']: f['reader_cache'] for e in self.catalog for f in e['files'] if f.get('reader_cache')}
        self.page_picker = None
        self.page_holds = {}
        self.page_releases = {}
        self.zim = None
        self.zim_path = None
        self.external = None
        self.display_dialog = None
        self.controller_setup = None
        self.controller_setup_seen = set()
        self.temp = tempfile.TemporaryDirectory(prefix='apocalypi-')
        self.results = queue.Queue()
        self.busy = False
        self.work_id = 0
        self.work_cancel = threading.Event()
        self.busy_since = 0
        self.busy_second = -1
        self.heading = tk.Label(self.root, text='apocalyPI', anchor='w', fg='#f3ecd5', bg='#132d2e', padx=18, pady=12)
        self.heading.pack(fill='x')
        toolbar = ttk.Frame(self.root, padding=8)
        toolbar.pack(fill='x')
        navigation = ttk.Frame(toolbar)
        navigation.pack(fill='x')
        ttk.Button(navigation, text='← Back', command=self.back).pack(side='left')
        ttk.Button(navigation, text='Close library', command=self.close).pack(side='right')
        ttk.Button(navigation, text='User Files', command=self.open_user_files).pack(side='left', padx=6)
        ttk.Button(navigation, text='Screen', command=self.choose_display).pack(side='left')
        searchbar = ttk.Frame(toolbar)
        searchbar.pack(fill='x', pady=(4, 0))
        self.query = tk.StringVar()
        self.search = ttk.Entry(searchbar, textvariable=self.query)
        self.search.pack(side='left', fill='x', expand=True, padx=10)
        self.search.bind('<Return>', lambda e: self.search_submit())
        self.search.bind('<KeyRelease>', lambda e: self.populate() if not self.reader_mode else None)
        ttk.Button(searchbar, text='Search', command=self.search_submit).pack(side='left')
        self.category = tk.StringVar(value='All categories')
        self.categories = ttk.Combobox(self.root, textvariable=self.category, state='readonly',
            values=['All categories'] + sorted({e['category'] for e in self.catalog}))
        self.categories.pack(fill='x', padx=12, pady=4)
        self.categories.bind('<<ComboboxSelected>>', lambda e: self.populate())
        self.body = ttk.Frame(self.root, padding=10)
        self.body.pack(fill='both', expand=True)
        self.scrollbar = ttk.Scrollbar(self.body, orient='vertical')
        self.scrollbar.pack(side='right', fill='y')
        self.list = tk.Listbox(self.body, activestyle='dotbox', exportselection=False, bg='#faf7eb', fg='#142e2f', selectbackground='#1c6262', selectforeground='white')
        self.list.pack(fill='both', expand=True)
        self.scrollbar.configure(command=self.list.yview)
        self.list.configure(yscrollcommand=self.scrollbar.set)
        self.list.bind('<Double-Button-1>', lambda e: self.open_selected())
        self.list.bind('<Return>', lambda e: self.open_selected())
        self.list.bind('<<ListboxSelect>>', lambda e: self.describe())
        self.text = tk.Text(self.body, wrap='word', bg='#faf7eb', fg='#142e2f', padx=16, pady=10)
        self.canvas = tk.Canvas(self.body, bg='#d5d1c6', highlightthickness=0)
        for key, direction in [('Up', 'up'), ('Down', 'down'), ('Left', 'left'), ('Right', 'right')]:
            self.canvas.bind('<' + key + '>', lambda e, a=direction: self.pan(a))
        self.links = tk.Listbox(self.body, height=4, exportselection=False, selectbackground='#1c6262', selectforeground='white')
        self.links.bind('<Double-Button-1>', lambda e: self.open_link())
        self.links.bind('<Return>', lambda e: self.open_link())
        self.links_label = ttk.Label(self.body, text='Article links / illustrations - select with arrows, open with A or Enter')
        self.details = tk.Label(self.root, anchor='w', justify='left', wraplength=950, bg='#132d2e', fg='#f3ecd5', padx=14, pady=6)
        self.details.pack(fill='x')
        footer = ('Controller: D-pad move · A open · B back · X links/zoom · Y search · L/R category/page · Start confirm · Select close\n' if args.controller else '')
        footer += 'Keyboard: arrows move · Enter open · Esc back/cancel · Ctrl+F search · Tab focus · PgUp/PgDn page · Ctrl+G jump · +/- zoom'
        self.footer = tk.Label(self.root, text=footer, bg='#132d2e', fg='#d4debc', pady=6, justify='left')
        # Reserve help/status space before the expanding body at small resolutions.
        self.footer.pack(side='bottom', fill='x')
        self.body.pack_forget()
        self.details.pack_forget()
        self.details.pack(side='bottom', fill='x')
        self.body.pack(fill='both', expand=True)
        self.window.bind('<Configure>', self.schedule_layout)
        self.window.bind('<Escape>', lambda e: self.back())
        self.window.bind('<Control-f>', lambda e: self.ask_search())
        for key, action in [('Prior', 'prev'), ('Next', 'next')]:
            self.window.bind('<KeyPress-' + key + '>', lambda e, a=action: self.page_key(a, True))
            self.window.bind('<KeyRelease-' + key + '>', lambda e, a=action: self.page_key(a, False))
        self.window.bind('<Control-g>', lambda e: self.open_page_picker())
        self.window.bind('+', lambda e: self.zoom(1.25))
        self.window.bind('-', lambda e: self.zoom(.8))
        self.canvas.bind('<MouseWheel>', lambda e: self.canvas.yview_scroll(-int(e.delta / 120), 'units'))
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.pad = None
        if args.controller:
            try:
                self.pad = Pad()
            except Exception as error:
                self.details.configure(text='Controller unavailable: ' + str(error) + '. Keyboard remains available.')
        self.populate()
        self.root.after_idle(self.fit_layout)
        self.tick_id = self.root.after(50, self.tick)
        # SDL installs its own SIGTERM hook; restore orderly application shutdown
        # so development updates can close the reader and release its lock.
        signal.signal(signal.SIGTERM, lambda signum, frame: self.close())

    def schedule_layout(self, event):
        if event.widget != self.window:
            return
        if self.layout_after:
            self.window.after_cancel(self.layout_after)
        self.layout_after = self.window.after(100, self.fit_layout)

    def fit_layout(self):
        import tkinter.font as font
        self.layout_after = None
        width, height = self.window.winfo_width(), self.window.winfo_height()
        margin = max(0, (width - 1440) // 2)
        self.root.pack_configure(padx=margin)
        usable = max(320, width - 2 * margin - 32)
        size = max(10, min(18, int(height / 48))) if self.args.controller else 11
        for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont'):
            font.nametofont(name).configure(family='DejaVu Sans', size=size)
        for widget in (self.heading, self.details, self.list, self.text, self.links):
            widget.configure(font=('DejaVu Sans', size))
        self.footer.configure(font=('DejaVu Sans', max(9, size - 2)), wraplength=usable)
        self.details.configure(wraplength=usable)

    def selected(self, widget=None):
        selection = (widget or self.list).curselection()
        return selection[0] if selection else 0

    def populate(self):
        if self.reader_mode:
            return
        mode, value = self.location
        self.categories.configure(state='readonly' if mode == 'catalog' else 'disabled')
        needle = self.query.get().casefold()
        source = ([dict(id='USER', title='User Files', category='User Files', status='Browse your own files', files=[]),
                   dict(id='SCREEN', title='Screen resolution', category='Settings', status='Choose and remember a supported monitor resolution', files=[], command='display')]
                  + self.shelves) if mode == 'catalog' else value['children'] if mode == 'shelf' else value['files']
        self.items = [e for e in source if (needle in (e.get('id', '') + ' ' + e['title'] + ' ' + e.get('source_title', '') + ' ' + e.get('subject', '') + ' ' + e.get('path', '') + ' ' + e.get('category', '') + ' ' + e.get('status', '')).casefold()
                      or any(needle in (c['id'] + ' ' + c['title']).casefold() for c in e.get('children', [])))
                      and (mode != 'catalog' or self.category.get() == 'All categories' or e['category'] == self.category.get())]
        self.list.delete(0, 'end')
        for entry in self.items:
            if mode in ('catalog', 'shelf'):
                count = 'settings' if entry.get('command') else f'{len(entry["children"])} books' if 'children' in entry else f'{len(entry["files"])} files'
                label = f'{entry["id"]}  [{entry["category"]}]  {entry["title"]}  ({count})'
            else:
                label = f'[{entry["format"].upper()}] {entry["title"]} — {Path(entry["path"]).name}'
            self.list.insert('end', label)
        if self.items:
            self.list.selection_set(0)
        self.heading.configure(text=('apocalyPI · Entire catalog' if mode == 'catalog' else value['id'] + ' · ' + value['title']))
        if self.root.focus_get() != self.search:
            self.list.focus_set()
        self.describe()

    def describe(self):
        if not self.items:
            self.details.configure(text='No matching entries.')
            return
        entry = self.items[self.selected()]
        self.details.configure(text=(entry.get('category', '') + ' · ' + entry.get('status', '')) if self.location[0] in ('catalog', 'shelf') else entry['path'])

    def remember(self):
        self.stack.append((self.location, self.query.get(), self.selected()))

    def open_selected(self):
        if not self.items:
            return
        entry = self.items[self.selected()]
        if self.location[0] in ('catalog', 'shelf'):
            if entry.get('command') == 'display':
                self.choose_display()
                return
            if entry['id'] == 'USER':
                self.open_user_files()
                return
            if not entry['files'] and 'children' not in entry:
                self.details.configure(text=entry['status'] + ' — No installed file. See collection notes.')
                return
            self.remember()
            self.location = ('shelf' if 'children' in entry else 'files', entry)
            self.query.set('')
            self.populate()
        else:
            if self.location[0] == 'user' and entry['format'] == 'folder':
                self.open_user_files(Path(entry['path']))
            else:
                root = self.user_root if self.location[0] == 'user' else self.base
                self.open_document(str(local_path(root, entry['path'])))

    def open_user_files(self, directory=None):
        if self.busy:
            return
        try:
            directory = directory or self.user_root
            files = user_files(directory, self.user_root)
        except (OSError, ValueError) as error:
            self.details.configure(text='User Files unavailable: ' + str(error))
            return
        self.remember()
        self.reader_mode = False
        for widget in (self.text, self.canvas, self.links, self.links_label):
            widget.pack_forget()
        self.list.pack(fill='both', expand=True)
        self.scrollbar.configure(command=self.list.yview)
        self.list.configure(yscrollcommand=self.scrollbar.set)
        self.location = ('user', dict(id='USER', title='User Files / ' + str(Path(directory).relative_to(self.user_root)), files=files))
        self.query.set('')
        self.populate()
        mode_file = Path('/run/apocalypi-storage-mode')
        temporary = mode_file.exists() and mode_file.read_text().strip() == 'temporary'
        self.details.configure(text=('TEMPORARY RAM STORAGE: files disappear at shutdown. ' if temporary else '') +
            'Your files are separate from the library. Open folders with A/Enter; B/Esc returns. Search filters this folder only.')

    def document_path(self, target):
        path = Path(target).resolve()
        root = self.user_root if path.is_relative_to(self.user_root) else self.base
        return local_path(root, target)

    def work(self, function, done):
        if self.busy:
            return
        self.busy = True
        self.work_id += 1
        job = self.work_id
        self.work_cancel = threading.Event()
        self.busy_since = time.monotonic()
        self.busy_second = -1
        self.details.configure(text='Opening offline material… Esc/B cancels. Large references take time on this Pi.')
        def run():
            try:
                self.results.put((job, done, function(), None))
            except Exception as error:
                self.results.put((job, done, None, str(error)))
        threading.Thread(target=run, daemon=True).start()

    def open_document(self, target, remember=True):
        if self.busy:
            return
        if remember:
            self.remember()
        self.location = ('document', target)
        self.query.set('')
        self.pdf_page, self.pdf_zoom = 1, 1.0
        self.load_document(target)

    def load_document(self, target):
        self.clear_page_holds()
        self.image_data = None
        parsed = urlsplit(target)
        remote = parsed.scheme == 'http' and parsed.hostname == '127.0.0.1' and parsed.port == 8877
        path = None if remote else self.document_path(target)
        if path is not None and not path.is_file():
            self.details.configure(text='This reference is unavailable on this card. Return to choose another file or the collection archive.')
            return
        suffix = (path if path else Path(parsed.path)).suffix.lower()
        supported = {'.bin', '.zim', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.webp',
                     '.txt', '.md', '.pgw', '.prj', '.html', '.htm', '.epub', '.djvu', '.djv'}
        if path and suffix not in supported:
            self.details.configure(text='This file type needs another application. Use the desktop file manager.')
            return
        if suffix == '.bin' and path:
            self.work(lambda: map_start(path), lambda center: self.open_map(path, center))
            return
        if suffix == '.zim' and path:
            self.work(lambda: self.start_zim(path), lambda url: self.open_document(url, remember=False))
            return
        if suffix == '.pdf' and path:
            def pdf():
                prepared = self.prepared_pdf(path)
                if prepared:
                    pages = prepared[1]['pages']
                else:
                    stat = path.stat()
                    key = (str(path), stat.st_size, stat.st_mtime_ns)
                    if key not in self.pdf_info:
                        info = subprocess.run(['pdfinfo', str(path)], capture_output=True, text=True, check=True, timeout=30).stdout
                        self.pdf_info[key] = int(re.search(r'^Pages:\s+(\d+)', info, re.M)[1])
                    pages = self.pdf_info[key]
                return pages, self.render_pdf(path)
            self.work(pdf, lambda result: self.show_pdf(*result))
            return
        if suffix in ('.png', '.jpg', '.jpeg', '.gif', '.webp'):
            if path and path.stat().st_size > 24_000_000:
                self.details.configure(text='Image file exceeds the reader memory limit (24 MB).')
                return
            self.work(lambda: urlopen(target, timeout=15).read(24_000_000) if remote else path.read_bytes(), self.show_image)
            return
        def read():
            if suffix in ('.djvu', '.djv'):
                raise ValueError('Use the PDF companion in this catalog; DjVu reading is not bundled.')
            if suffix == '.epub':
                with zipfile.ZipFile(path) as archive:
                    container = ET.fromstring(archive.read('META-INF/container.xml'))
                    opf = next(e.get('full-path') for e in container.iter() if e.tag.endswith('rootfile'))
                    package = ET.fromstring(archive.read(opf))
                    items = {e.get('id'): e.get('href') for e in package.iter() if e.tag.endswith('}item')}
                    chapters = []
                    for item in package.iter():
                        if item.tag.endswith('itemref'):
                            name = str(Path(opf).parent / unquote(items[item.get('idref')])).replace('\\', '/')
                            if archive.getinfo(name).file_size > 16_000_000:
                                raise ValueError('EPUB chapter exceeds the reader memory limit.')
                            parser = PageText()
                            parser.feed(archive.read(name).decode('utf-8', 'replace'))
                            chapters.append(parser.text)
                    return '\n\n'.join(chapters), []
            if path and path.stat().st_size > 16_000_000:
                raise ValueError('Document exceeds the native reader limit (16 MB); choose a smaller companion.')
            if remote:
                with urlopen(target, timeout=20) as response:
                    # ZIM assets often use names such as .standard, not .webp.
                    # Use the server's MIME type before decoding anything as text.
                    if response.headers.get_content_type().startswith('image/'):
                        data = response.read(24_000_001)
                        if len(data) > 24_000_000:
                            raise ValueError('Image file exceeds the reader memory limit (24 MB).')
                        return data
                    data = response.read(16_000_001)
            else:
                data = path.read_bytes()
            if len(data) > 16_000_000:
                raise ValueError('Document exceeds the native reader limit (16 MB); choose a smaller companion.')
            text = data.decode('utf-8-sig', 'replace')
            if suffix in ('.html', '.htm') or remote:
                parser = PageText()
                parser.feed(text)
                return parser.text, parser.links, self.inline_images(parser.images, target)
            return text, []
        self.work(read, lambda result: self.show_image(result) if isinstance(result, bytes) else self.show_text(result))

    def inline_images(self, images, target):
        """Decode small previews off the UI thread, with a bounded page budget."""
        import io
        from PIL import Image
        previews = []
        remote = urlsplit(target).scheme == 'http'
        for marker, ref in images[:40]:
            if self.work_cancel.is_set():
                break
            try:
                if remote:
                    url = urljoin(target, ref)
                    parsed = urlsplit(url)
                    if parsed.hostname != '127.0.0.1' or parsed.port != 8877:
                        continue
                    with urlopen(url, timeout=3) as response:
                        data = response.read(2_000_001)
                else:
                    parsed = urlsplit(ref)
                    if parsed.scheme or parsed.netloc or not parsed.path:
                        continue
                    path = self.document_path(str(Path(target).parent / unquote(parsed.path)))
                    if path.stat().st_size > 2_000_000:
                        continue
                    data = path.read_bytes()
                if len(data) > 2_000_000:
                    continue
                with Image.open(io.BytesIO(data)) as image:
                    if image.width * image.height > 36_000_000:
                        continue
                    image.thumbnail((400, 240))
                    previews.append((marker, ref, image.convert('RGB')))
            except (OSError, ValueError):
                # Keep the illustration link available if a preview is unavailable.
                continue
        return previews

    def reader(self):
        self.reader_mode = True
        self.link_mode = False
        for widget in (self.list, self.text, self.canvas, self.links, self.links_label):
            widget.pack_forget()
        self.categories.configure(state='disabled')
        self.heading.configure(text='apocalyPI · Reader')

    def show_text(self, result):
        text, self.reader_links = result[:2]
        self.reader_links = [(label, ref) for label, ref in self.reader_links if self.offline_link(ref)]
        text = re.sub(r'\[([^\]]+)\]\(https?://[^)]+\)', r'\1', text)
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        previews = result[2] if len(result) > 2 else []
        self.reader()
        self.text.pack(fill='both', expand=True)
        self.scrollbar.configure(command=self.text.yview)
        self.text.configure(yscrollcommand=self.scrollbar.set)
        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', text)
        self.inline_photos = []
        from PIL import ImageTk
        for marker, ref, image in previews:
            index = self.text.search(marker, '1.0', stopindex='end')
            if not index:
                continue
            self.text.delete(index, index + '+' + str(len(marker)) + 'c')
            photo = ImageTk.PhotoImage(image)
            self.inline_photos.append(photo)
            self.text.image_create(index, image=photo)
            tag = 'inline-' + str(len(self.inline_photos))
            self.text.tag_add(tag, index, index + '+1c')
            self.text.tag_bind(tag, '<Button-1>', lambda event, r=ref: self.open_illustration(r))
        # Remove placeholders for previews omitted by limits or unavailable assets.
        while True:
            index = self.text.search(r'\[\[inline-image-[0-9]+\]\]', '1.0', stopindex='end', regexp=True)
            if not index:
                break
            self.text.delete(index, self.text.search(']]', index) + '+2c')
        self.text.configure(state='disabled')
        self.text.focus_set()
        self.links.delete(0, 'end')
        self.links.configure(height=4)
        self.links_label.configure(text='Article links / illustrations - X selects links')
        for label, _ in self.reader_links:
            self.links.insert('end', label)
        if self.reader_links:
            # Reserve visible space before the expanding text widget. Otherwise
            # Tk can allocate the entire body to text and hide links offscreen.
            self.text.pack_forget()
            self.links.pack(side='bottom', fill='x', pady=4)
            self.links_label.pack(side='bottom', fill='x', pady=(4, 0))
            self.text.pack(fill='both', expand=True)
            self.links.selection_set(0)
        self.details.configure(text=f'{len(self.reader_links)} article links/illustrations · X selects links; D-pad chooses; A opens. Y searches the archive. B returns.')

    def open_illustration(self, ref):
        index = next((i for i, (_, href) in enumerate(self.reader_links) if href == ref), None)
        if index is not None:
            self.links.selection_clear(0, 'end')
            self.links.selection_set(index)
            self.open_link()

    def prepared_pdf(self, path):
        try:
            relative = path.resolve().relative_to(self.base).as_posix()
            record = self.pdf_caches.get(relative)
            stat = path.stat()
            if (not record or record['source_bytes'] != stat.st_size
                    or record.get('source_mtime', int(stat.st_mtime)) != int(stat.st_mtime)):
                return None
            cache = local_path(self.base, record['path'])
            with zipfile.ZipFile(cache) as archive:
                info = json.loads(archive.read('index.json'))
            if (info['source_sha256'] == record['source_sha256'] and info['source_bytes'] == record['source_bytes']
                    and info.get('schema_version') == 1 and info.get('scale') == 2200
                    and isinstance(info.get('pages'), int) and info['pages'] > 0):
                return cache, info
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            pass
        return None

    def render_pdf(self, path):
        prepared = self.prepared_pdf(path)
        if prepared:
            try:
                import io
                from PIL import Image
                with zipfile.ZipFile(prepared[0]) as archive:
                    data = archive.read(f'{self.pdf_page:06}.jpg')
                with Image.open(io.BytesIO(data)) as image:
                    image.thumbnail((int(1100 * self.pdf_zoom),) * 2)
                    output = io.BytesIO()
                    image.save(output, format='JPEG', quality=85)
                    return output.getvalue()
            except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                pass  # Original PDF remains the fallback if a companion is damaged.
        import hashlib
        stat = path.stat()
        key = hashlib.sha256(f'{path}:{stat.st_mtime_ns}:{stat.st_size}:{self.pdf_page}:{self.pdf_zoom}'.encode()).hexdigest()
        output = Path(self.temp.name) / ('pdf-' + key)
        cached = output.with_suffix('.jpg')
        if not cached.exists():
            subprocess.run(['pdftoppm', '-f', str(self.pdf_page), '-l', str(self.pdf_page), '-singlefile',
                '-scale-to', str(int(1100 * self.pdf_zoom)), '-jpeg', '-jpegopt', 'quality=85', str(path), str(output)], check=True, capture_output=True, timeout=60)
            pages = sorted(Path(self.temp.name).glob('pdf-*.jpg'), key=lambda p: p.stat().st_mtime)
            total = sum(p.stat().st_size for p in pages)
            while len(pages) > 1 and (len(pages) > 12 or total > 8_000_000):
                old = pages.pop(0)
                total -= old.stat().st_size
                old.unlink(missing_ok=True)
        return cached.read_bytes()

    def show_pdf(self, pages, data):
        self.pdf_pages = pages
        self.show_image(data, f'PDF page {self.pdf_page}/{pages} · Tap L/R or PgUp/PgDn: page · Hold either / Ctrl+G: jump · X or +/-: zoom · D-pad: pan')

    def offline_link(self, ref):
        target = self.location[1]
        if urlsplit(target).scheme == 'http':
            parsed = urlsplit(urljoin(target, ref))
            return parsed.scheme == 'http' and parsed.hostname == '127.0.0.1' and parsed.port == 8877
        parsed = urlsplit(ref)
        if parsed.scheme or parsed.netloc or not parsed.path:
            return False
        try:
            return self.document_path(str(Path(target).parent / unquote(parsed.path))).is_file()
        except (ValueError, OSError):
            return False

    def page_key(self, action, down):
        # X11 autorepeat can synthesize release/press pairs while held.
        pending = self.page_releases.pop(action, None)
        if pending:
            self.root.after_cancel(pending)
        if down:
            self.page_button(action, True)
        else:
            self.page_releases[action] = self.root.after(30, lambda: self.page_button(action, False))
        return 'break'

    def page_button(self, action, down):
        is_pdf = self.location[0] == 'document' and self.location[1].lower().endswith('.pdf')
        if down:
            if action in self.page_holds:
                return
            if is_pdf and not self.busy:
                timer = self.root.after(550, lambda: self.page_held(action))
                self.page_holds[action] = [timer, False]
            elif not is_pdf:
                self.action(action)
        else:
            held = self.page_holds.pop(action, None)
            if held:
                self.root.after_cancel(held[0])
                if not held[1] and not self.page_picker and is_pdf:
                    self.action(action)

    def page_held(self, action):
        if action in self.page_holds:
            self.page_holds[action][1] = True
            self.open_page_picker()

    def clear_page_holds(self):
        for timer, _ in self.page_holds.values():
            self.root.after_cancel(timer)
        for timer in self.page_releases.values():
            self.root.after_cancel(timer)
        self.page_holds.clear()
        self.page_releases.clear()

    def open_page_picker(self):
        if self.busy or self.page_picker or self.location[0] != 'document' or not self.location[1].lower().endswith('.pdf'):
            return
        self.page_choice = self.pdf_page
        self.page_picker = tk.Toplevel(self.window)
        self.page_picker.title('Jump to page')
        self.page_picker.transient(self.window)
        self.page_picker.grab_set()
        ttk.Label(self.page_picker, text='Jump to page · Left/Right: 1 · Up/Down: 10\nA / Enter: jump · B / Esc: cancel', justify='center',
            wraplength=max(300, self.window.winfo_width() - 80)).pack(padx=14, pady=12)
        self.page_line = tk.Label(self.page_picker, font=('DejaVu Sans', 18), padx=12, pady=12)
        self.page_line.pack()
        self.page_position = ttk.Label(self.page_picker)
        self.page_position.pack(pady=8)
        for key, action in [('Left', 'left'), ('Right', 'right'), ('Up', 'up'), ('Down', 'down'), ('Return', 'open'), ('Escape', 'back')]:
            self.page_picker.bind('<' + key + '>', lambda e, a=action: self.picker_action(a))
        self.page_picker.protocol('WM_DELETE_WINDOW', self.cancel_page_picker)
        self.update_page_picker()
        self.page_picker.update_idletasks()
        x = self.window.winfo_rootx() + max(0, (self.window.winfo_width() - self.page_picker.winfo_reqwidth()) // 2)
        y = self.window.winfo_rooty() + max(0, (self.window.winfo_height() - self.page_picker.winfo_reqheight()) // 2)
        self.page_picker.geometry(f'+{x}+{y}')
        self.page_picker.focus_set()

    def update_page_picker(self):
        import tkinter.font as font
        start = max(1, min(self.page_choice - 3, self.pdf_pages - 6))
        line = '  '.join(f'[{n}]' if n == self.page_choice else str(n) for n in range(start, min(self.pdf_pages + 1, start + 7)))
        size = 18
        measure = font.Font(family='DejaVu Sans', size=size)
        while size > 10 and measure.measure(line) > self.window.winfo_width() - 70:
            size -= 1
            measure.configure(size=size)
        self.page_line.configure(text=line, font=('DejaVu Sans', size))
        self.page_position.configure(text=f'Page {self.page_choice} of {self.pdf_pages}')

    def cancel_page_picker(self):
        if self.page_picker:
            self.page_picker.destroy()
            self.page_picker = None
            self.canvas.focus_set()

    def picker_action(self, action):
        if action in ('left', 'right', 'up', 'down'):
            self.page_choice = max(1, min(self.pdf_pages, self.page_choice + {'left': -1, 'right': 1, 'up': -10, 'down': 10}[action]))
            self.update_page_picker()
        elif action in ('open', 'submit'):
            page = self.page_choice
            self.cancel_page_picker()
            self.jump_pdf(page)
        elif action in ('back', 'quit'):
            self.cancel_page_picker()
        return 'break'

    def jump_pdf(self, page):
        page = max(1, min(self.pdf_pages, page))
        if page != self.pdf_page and not self.busy:
            self.pdf_page = page
            self.work(lambda: self.render_pdf(Path(self.location[1])), lambda data: self.show_pdf(self.pdf_pages, data))

    def show_image(self, data, detail=None):
        self.image_data = data
        self.image_zoom = 1.0
        self.image_fit = (max(320, self.root.winfo_width() - 40), max(180, self.body.winfo_height() - 20))
        self.draw_image(detail)

    def draw_image(self, detail=None, center=None):
        data = self.image_data
        is_pdf = str(self.location[1]).lower().endswith('.pdf')
        fit, zoom = self.image_fit, self.image_zoom
        def decode():
            import io
            from PIL import Image
            image = Image.open(io.BytesIO(data))
            if image.width * image.height > 36_000_000:
                raise ValueError('Image exceeds reader memory limit.')
            if not is_pdf:
                # Bound the displayed bitmap independently of the source image.
                scale = min(1.0, fit[0] / image.width, fit[1] / image.height) * zoom
                scale = min(scale, math.sqrt(8_000_000 / (image.width * image.height)))
                dimensions = tuple(max(1, int(n * scale)) for n in image.size)
                image = image.resize(dimensions, Image.Resampling.LANCZOS if hasattr(Image, 'Resampling') else Image.LANCZOS)
            image.load()
            return image
        # Decoding the large terrain PNG must not block Tk's controller/cancel loop.
        self.work(decode, lambda image: self.paint_image(image, detail, center))

    def paint_image(self, image, detail=None, center=None):
        from PIL import ImageTk
        self.reader()
        self.photo = ImageTk.PhotoImage(image)
        self.canvas.pack(fill='both', expand=True)
        self.scrollbar.configure(command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.delete('all')
        self.canvas.create_image(0, 0, anchor='nw', image=self.photo)
        self.canvas.configure(scrollregion=(0, 0, image.width, image.height))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        if center:
            self.canvas.xview_moveto(max(0, center[0] - self.canvas.winfo_width() / (2 * image.width)))
            self.canvas.yview_moveto(max(0, center[1] - self.canvas.winfo_height() / (2 * image.height)))
        self.canvas.focus_set()
        self.details.configure(text=detail or f'Illustration {self.image_zoom:.1f}× fit · D-pad: pan · L/R or +/-: zoom · X: zoom/fit · B/Esc: return')

    def zoom(self, factor):
        if self.location[0] == 'document' and self.location[1].lower().endswith('.pdf') and not self.busy:
            self.pdf_zoom = min(2.0, max(.6, self.pdf_zoom * factor))
            self.work(lambda: self.render_pdf(Path(self.location[1])), lambda data: self.show_pdf(self.pdf_pages, data))
        elif self.canvas.winfo_manager() and self.image_data and not self.busy:
            center = tuple(sum(view()) / 2 for view in (self.canvas.xview, self.canvas.yview))
            self.image_zoom = min(8.0, max(1.0, self.image_zoom * factor))
            self.draw_image(center=center)

    def open_link(self):
        if not self.reader_links:
            return
        _, ref = self.reader_links[self.selected(self.links)]
        target = self.location[1]
        if urlsplit(target).scheme == 'http':
            new = urljoin(target, ref)
            parsed = urlsplit(new)
            if parsed.hostname != '127.0.0.1' or parsed.port != 8877:
                self.details.configure(text='This reference points outside the offline archive.')
                return
        else:
            parsed = urlsplit(ref)
            if parsed.scheme or parsed.netloc:
                self.details.configure(text='Online source link. Use the collected offline files in this catalog.')
                return
            if not parsed.path:
                self.details.configure(text='Section anchor: use search to find its heading in this reader.')
                return
            root = self.user_root if Path(target).resolve().is_relative_to(self.user_root) else self.base
            new = str(local_path(root, Path(target).parent / unquote(parsed.path)))
        self.open_document(new)

    def start_zim(self, path):
        cancel = self.work_cancel
        if self.zim_path != path or self.zim is None or self.zim.poll() is not None:
            if self.zim and self.zim.poll() is None:
                self.zim.terminate()
                self.zim.wait(timeout=10)
            # Desktop PATH may select Bullseye's older package over our pinned reader.
            binary = '/usr/local/bin/kiwix-serve' if Path('/usr/local/bin/kiwix-serve').exists() else shutil.which('kiwix-serve')
            if not binary:
                raise RuntimeError('Kiwix reader is not installed.')
            log_path = Path.home() / '.local/state/apocalypi/kiwix.log'
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open('ab') as log:
                self.zim = subprocess.Popen([binary, '--address=127.0.0.1', '--threads=1', '--port=8877', str(path)], stdout=log, stderr=log)
            self.zim_path = path
        url = 'http://127.0.0.1:8877/content/' + quote(path.stem) + '/'
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if cancel.is_set():
                raise RuntimeError('Opening cancelled.')
            try:
                with urlopen(url, timeout=1) as response:
                    return response.url
            except OSError:
                if self.zim.poll() is not None:
                    raise RuntimeError('Kiwix exited. Check the installed ARMv6 kiwix-tools package and ZIM compatibility.')
                cancel.wait(.2)
        raise RuntimeError('Kiwix did not become ready on localhost:8877.')

    def open_map(self, path, center=None):
        try:
            if not Path('/usr/share/apocalypi/navit-layout.xml').is_file():
                raise RuntimeError('Map drawing style is missing. Install the runtime update before opening maps.')
            config = navit_config('/etc/navit/navit.xml', path, center if center is not None else map_start(path))
            output = Path(self.temp.name) / 'navit.xml'
            config.write(output, encoding='utf-8', xml_declaration=True)
            # Navit otherwise restores a previous region's center.txt, overriding
            # the new map's center. Isolate navigation state for this opening.
            state = Path(self.temp.name) / ('navit-state-' + str(time.monotonic_ns()))
            state.mkdir()
            import os
            env = dict(os.environ, NAVIT_USER_DATADIR=str(state))
            self.external = subprocess.Popen(['navit', str(output)], env=env)
            self.external_user_closed = False
            self.external_since = time.monotonic()
            self.window.withdraw()
        except Exception as error:
            self.details.configure(text=f'Unable to open Navit: {error}')
            self.back()

    def choose_display(self):
        if self.busy or self.external or self.display_dialog:
            return
        binary = shutil.which('apocalypi-display')
        if not binary:
            self.details.configure(text='Screen selection is available on the Pi after the runtime update.')
            return
        self.display_dialog = subprocess.Popen([binary, '--choose'])
        self.window.withdraw()

    def search_submit(self):
        needle = self.query.get()
        if not self.reader_mode:
            self.populate()
        elif self.zim_path and urlsplit(self.location[1]).scheme == 'http':
            self.open_document('http://127.0.0.1:8877/search?content=' + quote(self.zim_path.stem) + '&pattern=' + quote(needle))
        elif self.text.winfo_manager():
            index = self.text.search(needle, '1.0', nocase=True, stopindex='end')
            self.text.tag_remove('match', '1.0', 'end')
            if index and needle:
                self.text.tag_add('match', index, index + f'+{len(needle)}c')
                self.text.tag_configure('match', background='#f2cd66')
                self.text.see(index)

    def ask_search(self):
        if not self.args.controller:
            self.search.focus_set()
            self.search.select_range(0, 'end')
            return
        self.keyboard = tk.Toplevel(self.root)
        self.keyboard.title('Search — D-pad and A; Start submits')
        self.key_index = 0
        self.key_value = tk.StringVar(value=self.query.get())
        ttk.Label(self.keyboard, textvariable=self.key_value).grid(row=0, column=0, columnspan=8, sticky='ew', padx=10, pady=12)
        self.keys = list('abcdefghijklmnopqrstuvwxyz0123456789') + ['Space', 'Delete', 'Clear', 'Search']
        self.key_buttons = []
        for index, value in enumerate(self.keys):
            button = ttk.Button(self.keyboard, text=value, command=lambda v=value: self.keyboard_key(v))
            button.grid(row=index // 8 + 1, column=index % 8, padx=3, pady=3)
            self.key_buttons.append(button)
        self.key_buttons[0].focus_set()
        self.keyboard.protocol('WM_DELETE_WINDOW', self.cancel_keyboard)
        self.keyboard.bind('<Escape>', lambda e: self.cancel_keyboard())
        self.keyboard.bind('<Return>', lambda e: self.keyboard_key('Search'))

    def cancel_keyboard(self):
        if self.keyboard:
            self.keyboard.destroy()
            self.keyboard = None

    def keyboard_key(self, key):
        value = self.key_value.get()
        if key == 'Search':
            self.query.set(value)
            self.cancel_keyboard()
            self.search_submit()
        else:
            self.key_value.set(value[:-1] if key == 'Delete' else '' if key == 'Clear' else value + (' ' if key == 'Space' else key))

    def back(self):
        if self.page_picker:
            self.cancel_page_picker()
            return
        self.clear_page_holds()
        if self.busy:
            self.work_cancel.set()
            self.work_id += 1
            self.busy = False
        if self.keyboard:
            self.cancel_keyboard()
            return
        if not self.stack:
            self.close()
            return
        self.location, needle, selected = self.stack.pop()
        if self.location[0] == 'document':
            self.load_document(self.location[1])
        else:
            self.reader_mode = False
            for widget in (self.text, self.canvas, self.links, self.links_label):
                widget.pack_forget()
            self.list.pack(fill='both', expand=True)
            self.scrollbar.configure(command=self.list.yview)
            self.list.configure(yscrollcommand=self.scrollbar.set)
            self.query.set(needle)
            self.populate()
            self.list.selection_clear(0, 'end')
            if self.items:
                self.list.selection_set(min(selected, len(self.items) - 1))
                self.list.see(min(selected, len(self.items) - 1))
                self.describe()

    def action(self, action):
        if action in ('prev-down', 'next-down', 'prev-up', 'next-up'):
            button, state = action.split('-')
            self.page_button(button, state == 'down')
            return
        if self.page_picker:
            self.picker_action(action)
            return
        if self.keyboard:
            if action in ('up', 'down', 'left', 'right'):
                self.key_index = (self.key_index + {'up': -8, 'down': 8, 'left': -1, 'right': 1}[action]) % len(self.keys)
                self.key_buttons[self.key_index].focus_set()
            elif action == 'open':
                self.keyboard_key(self.keys[self.key_index])
            elif action == 'submit':
                self.keyboard_key('Search')
            elif action == 'back':
                self.keyboard_key('Delete')
            elif action == 'quit':
                self.cancel_keyboard()
            return
        if self.external:
            key = {'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right', 'open': 'Return', 'back': 'Escape', 'links': 'Tab', 'prev': 'minus', 'next': 'plus'}.get(action)
            if action == 'quit':
                self.external_user_closed = True
                self.external.terminate()
            elif key:
                subprocess.run(['xdotool', 'key', '--clearmodifiers', key], check=False)
            return
        if self.busy:
            if action in ('back', 'quit'):
                self.close() if action == 'quit' else self.back()
            return
        if action == 'quit':
            self.close()
        elif action == 'back':
            self.back()
        elif action in ('search', 'submit'):
            self.ask_search()
        elif not self.reader_mode:
            if action in ('prev', 'next') and self.location[0] == 'catalog':
                values = list(self.categories.cget('values'))
                index = values.index(self.category.get())
                self.category.set(values[(index + (1 if action == 'next' else -1)) % len(values)])
                self.populate()
            elif action == 'open':
                self.open_selected()
            elif action in ('up', 'down', 'left', 'right') and self.items:
                offset = {'up': -1, 'down': 1, 'left': -10, 'right': 10}[action]
                index = max(0, min(len(self.items) - 1, self.selected() + offset))
                self.list.selection_clear(0, 'end')
                self.list.selection_set(index)
                self.list.see(index)
                self.describe()
        elif self.location[1].lower().endswith('.pdf'):
            if action in ('prev', 'next'):
                self.jump_pdf(self.pdf_page + (1 if action == 'next' else -1))
            elif action == 'links':
                self.zoom(.6 if self.pdf_zoom >= 1.9 else 1.4)
            else:
                self.pan(action)
        elif self.canvas.winfo_manager():
            if action == 'links':
                self.zoom(1 / self.image_zoom if self.image_zoom >= 3.9 else 1.5)
            elif action in ('prev', 'next'):
                self.zoom(.8 if action == 'prev' else 1.25)
            else:
                self.pan(action)
        elif action == 'links':
            self.toggle_links()
        elif self.link_mode and self.reader_links:
            if action == 'open':
                self.open_link()
            elif action in ('up', 'down'):
                index = max(0, min(len(self.reader_links) - 1, self.selected(self.links) + (1 if action == 'down' else -1)))
                self.links.selection_clear(0, 'end')
                self.links.selection_set(index)
                self.links.see(index)
        elif action in ('up', 'down', 'prev', 'next'):
            self.text.yview_scroll(-1 if action in ('up', 'prev') else 1, 'pages' if action in ('prev', 'next') else 'units')

    def toggle_links(self):
        if not self.reader_links:
            self.details.configure(text='No links on this page. Use Y or Ctrl+F to search the archive for an article.')
            return
        self.link_mode = not self.link_mode
        if self.link_mode:
            self.links.configure(height=8)
            self.links.focus_set()
            self.links.see(self.selected(self.links))
            self.links_label.configure(text='LINKS SELECTED - D-pad chooses; A / Enter opens; X returns to text')
        else:
            self.links.configure(height=4)
            self.text.focus_set()
            self.links_label.configure(text='Article links / illustrations - X selects links')
        self.details.configure(text='Links selected: D-pad / arrows choose, A / Enter opens.' if self.link_mode else 'Reading text: D-pad scrolls. X selects article links / illustrations.')

    def pan(self, action):
        if action in ('up', 'down'):
            self.canvas.yview_scroll(-2 if action == 'up' else 2, 'units')
        elif action in ('left', 'right'):
            self.canvas.xview_scroll(-2 if action == 'left' else 2, 'units')

    def tick(self):
        try:
            while True:
                job, done, result, error = self.results.get_nowait()
                if job != self.work_id or self.closed:
                    continue
                self.busy = False
                if error:
                    self.details.configure(text='Cannot open: ' + error)
                else:
                    try:
                        done(result)
                    except Exception as failure:
                        self.details.configure(text='Cannot display: ' + str(failure))
        except queue.Empty:
            pass
        if self.display_dialog and self.display_dialog.poll() is not None:
            self.display_dialog = None
            self.window.deiconify()
            self.fit_layout()
            self.details.configure(text='Screen selection closed. EmulationStation uses the new setting on its next startup.')
        if self.controller_setup and self.controller_setup.poll() is not None:
            self.controller_setup = None
            self.pad.reload_configs()
            self.pad.previous.clear()
            self.window.deiconify()
            self.details.configure(text='Controller setup closed. Saved bindings are active; skipped controllers need setup before use.')
        if self.busy:
            second = int(time.monotonic() - self.busy_since)
            if second != self.busy_second:
                self.busy_second = second
                self.details.configure(text=f'Opening offline material… {second}s · Esc/B cancels · Please wait on this low-power Pi.')
        if self.external and self.external.poll() is not None:
            status = self.external.returncode
            elapsed = time.monotonic() - self.external_since
            self.external = None
            self.window.deiconify()
            self.back()
            if (status or elapsed < 3) and not self.external_user_closed:
                self.details.configure(text=f'Map viewer exited ({status}). See ~/.local/state/apocalypi/library.log.')
        if self.pad and not self.display_dialog and not self.controller_setup:
            try:
                for action in self.pad.actions():
                    self.action(action)
                    if self.closed:
                        return
                connected = set(self.pad.devices)
                self.controller_setup_seen.intersection_update(connected)
                unknown = next((d for d in self.pad.unknown if d.get_instance_id() not in self.controller_setup_seen), None)
                if unknown and not self.external and not self.keyboard and not self.page_picker:
                    self.controller_setup_seen.add(unknown.get_instance_id())
                    self.clear_page_holds()
                    self.controller_setup = subprocess.Popen([sys.executable,
                        str(Path(__file__).with_name('controller_setup.py')), '--guid', unknown.get_guid()])
                    self.window.withdraw()
            except Exception as error:
                self.details.configure(text='Controller: ' + str(error))
        if not self.closed:
            self.tick_id = self.root.after(50, self.tick)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.work_cancel.set()
        self.root.after_cancel(self.tick_id)
        for process in (self.zim, self.external, self.display_dialog, self.controller_setup):
            if process and process.poll() is None:
                process.terminate()
        if self.pad:
            self.pad.close()
        self.window.destroy()
        self.temp.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--controller', action='store_true')
    parser.add_argument('--catalog', type=Path, default=Path(__file__).with_name('catalog.json'))
    parser.add_argument('--content-root', type=Path, default=Path('/opt/apocalypi'))
    parser.add_argument('--user-files', type=Path, default=Path('/var/lib/apocalypi/User Files'))
    args = parser.parse_args()
    app = CatalogApp(args)
    app.root.mainloop()


if __name__ == '__main__':
    main()
