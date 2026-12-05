#!/usr/bin/env python3
"""Select a matching 32-bit kernel/initramfs and install target display policy."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
HARDWARE = json.loads((ROOT/'image/hardware.json').read_text())


def configure(root, pi):
    hardware = HARDWARE[pi]
    boot = root/'boot'
    if not (boot/hardware['kernel']).is_file():
        raise ValueError(f"Missing target kernel: {hardware['kernel']}")
    # Sort releases with the system's version sort, as package versions vary.
    versions = [p.name for p in (root/'lib/modules').iterdir()
                if p.is_dir() and re.fullmatch(r'[0-9.]+'+re.escape(hardware['module_suffix']), p.name)]
    if not versions:
        raise ValueError('No installed modules match the selected Pi kernel')
    kernel = subprocess.check_output(['sort', '-V'], input='\n'.join(versions)+'\n', text=True).splitlines()[-1]
    config = boot/'config.txt'
    text = config.read_text()
    text = re.sub(r'\n# BEGIN apocalyPI hardware.*?# END apocalyPI hardware\n', '\n', text, flags=re.S)
    text = re.sub(r'^dtoverlay=vc4-kms-v3d(?:,.*)?$',
                  f"dtoverlay=vc4-kms-v3d,cma-{hardware['cma_mib']}", text, flags=re.M)
    if not re.search(r'^dtoverlay=vc4-kms-v3d(?:,.*)?$', text, re.M):
        raise ValueError('Expected the pinned OS vc4 KMS overlay')
    text += ('\n# BEGIN apocalyPI hardware\n[all]\narm_64bit=0\n'
             f"kernel={hardware['kernel']}\ngpu_mem=64\nmax_framebuffers=1\n"
             '# END apocalyPI hardware\n')
    config.write_text(text)
    policy = dict(pi=pi, **hardware)
    for relative in ('etc/apocalypi/hardware.json', 'opt/apocalypi/build-info/hardware.json'):
        path = root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(policy, indent=2)+'\n')
    return kernel


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('pi', choices=HARDWARE)
    args = parser.parse_args()
    print(configure(args.root, args.pi))
