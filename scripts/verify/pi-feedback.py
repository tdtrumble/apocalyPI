#!/usr/bin/env python3
"""Bounded checks on the development Pi; may briefly show reader windows."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('launcher', '/opt/apocalypi/launcher.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    base = Path('/opt/apocalypi')
    catalog = json.loads((base / 'catalog.json').read_text())['entries']
    report = {}
    pad = launcher.Pad()
    for _ in range(20):
        pad.actions()
        time.sleep(.05)
    report['controller'] = [d.get_name().strip() for d in pad.devices.values()]
    assert report['controller'], 'Connect the controller to test SDL2 input'
    print('PASS SDL2 controller polling:', report['controller'], flush=True)
    # Exercise the exact pinned binary and endpoint used by the launcher.
    reader = launcher.CatalogApp.__new__(launcher.CatalogApp)
    reader.zim, reader.zim_path = None, None
    reader.work_cancel = threading.Event()
    zim = next(f for e in catalog if e['id'] == 'LIB-001' for f in e['files'] if f['format'] == 'zim')
    started = time.monotonic()
    try:
        url = reader.start_zim(base / zim['path'])
        with launcher.urlopen(url, timeout=20) as response:
            data = response.read(2_000_001)
        assert 100 < len(data) <= 2_000_000
        page = launcher.PageText()
        page.feed(data.decode('utf-8', 'replace'))
        assert len(page.text) > 100
        report['wikipedia'] = {'seconds': round(time.monotonic() - started, 2), 'bytes': len(data)}
        print('PASS focused Wikipedia:', report['wikipedia'], flush=True)
        with launcher.urlopen('http://127.0.0.1:8877/search?content=' + launcher.quote(reader.zim_path.stem) + '&pattern=water', timeout=30) as response:
            assert len(response.read(2_000_001)) > 100
        print('PASS Wikipedia search', flush=True)
    finally:
        if reader.zim and reader.zim.poll() is None:
            reader.zim.terminate()
            reader.zim.wait(timeout=10)
    if args.gui:
        app = launcher.CatalogApp(SimpleNamespace(controller=True, content_root=base, catalog=base / 'catalog.json'))
        try:
            app.window.attributes('-fullscreen', False)
            for width, height in ((640, 480), (1024, 768), (1920, 1080), (2560, 1080)):
                app.window.overrideredirect(True)
                app.window.geometry(f'{width}x{height}+0+0')
                for _ in range(6):
                    app.window.update()
                    time.sleep(.1)
                assert app.body.winfo_height() > 60, (width, height, app.body.winfo_height())
                assert 300 < app.root.winfo_width() <= 1440
                assert app.footer.winfo_y() + app.footer.winfo_height() <= height
                print('PASS layout:', width, height, 'body', app.body.winfo_height(), flush=True)
            app.window.geometry('1024x768+0+0')
            for _ in range(10):
                app.window.update()
                time.sleep(.1)
            try:
                from PIL import ImageGrab
                ImageGrab.grab().save('/tmp/apocalypi-feedback-layout.png')
                print('Captured /tmp/apocalypi-feedback-layout.png', flush=True)
            except Exception as error:
                print('Capture unavailable:', error, flush=True)
            app.open_document(str(base / zim['path']))
            deadline = time.monotonic() + 60
            while app.busy and time.monotonic() < deadline:
                app.window.update()
                time.sleep(.05)
            assert not app.busy and app.reader_mode, app.details.cget('text')
            assert len(app.text.get('1.0', 'end')) > 100
            print('PASS Wikipedia through GUI worker and native text reader', flush=True)
            # Use one small installed map, not all regions simultaneously.
            maps = [base / f['path'] for e in catalog for f in e['files'] if f['format'] == 'bin']
            path = min(maps, key=lambda p: p.stat().st_size)
            config = launcher.navit_config('/etc/navit/navit.xml', path)
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'navit.xml'
                config.write(output, encoding='utf-8', xml_declaration=True)
                with tempfile.TemporaryFile() as log:
                    process = subprocess.Popen(['navit', str(output)], stdout=log, stderr=log)
                    try:
                        for _ in range(100):
                            app.window.update()
                            if process.poll() is not None:
                                break
                            time.sleep(.1)
                        log.seek(0)
                        text = log.read().decode(errors='replace')
                        assert 'Unknown element' not in text and 'Error parsing config' not in text, text
                        assert process.poll() is None, text
                        print('PASS Navit: alive after 10s, no XML parse failure:', path.name, flush=True)
                    finally:
                        if process.poll() is None:
                            process.terminate()
                            process.wait(timeout=10)
        finally:
            app.close()


if __name__ == '__main__':
    main()
