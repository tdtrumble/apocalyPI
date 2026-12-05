#!/usr/bin/env python3
"""Read-only post-reboot storage acceptance on the Pi; supports degraded boot checks."""
import argparse
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect-temporary', action='store_true')
    parser.add_argument('--without-sd-swap', action='store_true')
    args = parser.parse_args()
    errors = []
    def mount(path):
        result = subprocess.run(['findmnt','-J','--target',path,'-o','TARGET,FSTYPE,OPTIONS'],capture_output=True,text=True)
        if result.returncode:
            errors.append('Missing mount: '+path)
            return {}
        return json.loads(result.stdout)['filesystems'][0]
    root_mount=mount('/')
    if root_mount.get('fstype') != 'overlay': errors.append('Root must use overlayfs')
    if 'rw' not in root_mount.get('options','').split(','):
        errors.append('Visible root overlay must be writable; its lower root is protected by initramfs')
    for path in ('/boot','/opt/apocalypi/content'):
        m=mount(path)
        if m.get('target') != path or 'ro' not in m.get('options','').split(','):
            errors.append('Protected mount is not independently read-only: '+path)
    state=mount('/var/lib/apocalypi')
    mode_path=Path('/run/apocalypi-storage-mode')
    mode=mode_path.read_text().strip() if mode_path.exists() else 'missing'
    expected='temporary' if args.expect_temporary else 'persistent'
    if mode != expected: errors.append('Expected state mode '+expected+'; got '+mode)
    if args.expect_temporary and state.get('fstype') != 'tmpfs': errors.append('Fallback must use tmpfs')
    swaps=Path('/proc/swaps').read_text().splitlines()[1:]
    if not any(line.split()[0]=='/dev/zram0' and line.split()[-1]=='100' for line in swaps):
        errors.append('ZRAM priority 100 not active')
    disk=[line for line in swaps if line.split()[0] != '/dev/zram0']
    if args.without_sd_swap:
        if disk: errors.append('Unexpected SD swap in absent-swap test')
    elif not any(line.split()[1]=='partition' and line.split()[-1]=='10' for line in disk):
        errors.append('Dedicated SD swap priority 10 missing')
    if any(line.split()[1]=='file' for line in swaps): errors.append('Swap files must not be active')
    if not Path('/opt/apocalypi/content/library').is_dir(): errors.append('Original library not accessible')
    print(json.dumps(dict(passed=not errors,errors=errors,state_mode=mode,swaps=swaps),indent=2))
    raise SystemExit(bool(errors))


if __name__ == '__main__': main()
