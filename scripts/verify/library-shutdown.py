#!/usr/bin/env python3
"""Verify SDL/controller library sessions honor the updater's SIGTERM request."""
import argparse
import os
from pathlib import Path
import signal
import select
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--retire-pid', type=int, help='Retire a confirmed old reader that ignored SIGTERM')
args = parser.parse_args()
if args.retire_pid:
    proc = Path('/proc') / str(args.retire_pid)
    argv = (proc / 'cmdline').read_bytes().split(b'\0')
    assert proc.stat().st_uid == os.geteuid()
    assert argv[:2] == [b'/usr/bin/python3', b'/opt/apocalypi/launcher.py'] and b'--controller' in argv
    os.kill(args.retire_pid, signal.SIGKILL)
    print('Retired old reader session', args.retire_pid, flush=True)
code = '''import runpy
from pathlib import Path
from types import SimpleNamespace
m = runpy.run_path('/opt/apocalypi/launcher.py')
app = m['CatalogApp'](SimpleNamespace(controller=True, content_root=Path('/opt/apocalypi'), catalog=Path('/opt/apocalypi/catalog.json')))
print('READY', flush=True)
app.root.mainloop()
'''
process = subprocess.Popen(['/usr/bin/python3', '-u', '-c', code], stdout=subprocess.PIPE, text=True,
    env=dict(os.environ, DISPLAY=':0', XAUTHORITY='/home/pi/.Xauthority'))
try:
    deadline = time.monotonic() + 45
    ready = False
    while time.monotonic() < deadline and process.poll() is None:
        if select.select([process.stdout], [], [], 1)[0]:
            if process.stdout.readline().strip() == 'READY':
                ready = True
                break
    assert ready, 'Reader did not finish SDL/controller initialization'
    assert process.poll() is None, 'Reader exited during startup'
    process.terminate()
    assert process.wait(timeout=15) == 0, 'Reader shutdown failed'
    print('PASS controller reader closes cleanly on SIGTERM', flush=True)
finally:
    if process.poll() is None:
        process.kill()
        process.wait()
