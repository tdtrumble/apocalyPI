#!/usr/bin/env python3
"""Emit an MBR sfdisk plan; never write a disk. Sizes use decimal MB/GB."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALIGN = 2048  # 1 MiB at 512-byte sectors


def aligned(size):
    return ((size + 511) // 512 + ALIGN - 1) // ALIGN * ALIGN


def layout(card_bytes, boot=512_000_000, system=8_000_000_000,
           library=40_000_000_000, swap=2_000_000_000):
    sizes = [aligned(n) for n in (boot, system, library, swap)]
    if any(n <= 0 for n in sizes):
        raise ValueError('Partition sizes must be positive')
    end = card_bytes // 512 // ALIGN * ALIGN
    start = ALIGN
    parts = []
    for number, name, size, kind in zip((1, 2, 3), ('boot', 'root', 'library'), sizes, ('c', '83', '83')):
        parts.append(dict(number=number, name=name, start=start, size=size, type=kind))
        start += size
    parts.append(dict(number=4, name='extended', start=start, size=end-start, type='f'))
    # Reserve a full alignment unit before each logical partition for its EBR.
    parts.append(dict(number=5, name='swap', start=start+ALIGN, size=sizes[3], type='82'))
    data_start = start + ALIGN + sizes[3] + ALIGN
    if end - data_start < aligned(1_000_000_000):
        raise ValueError('Card too small: require at least 1 GB writable space')
    parts.append(dict(number=6, name='data', start=data_start, size=end-data_start, type='83'))
    if end > 2**32:
        raise ValueError('This MBR profile is limited to 2 TiB')
    return parts


def sfdisk(parts):
    return 'label: dos\nunit: sectors\n\n' + ''.join(
        f"start={p['start']}, size={p['size']}, type={p['type']}\n" for p in parts)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--card-bytes', type=int, required=True, help='Actual image/device capacity')
    p.add_argument('--output', type=Path, default=ROOT / 'build/storage')
    p.add_argument('--library-bytes', type=int, default=40_000_000_000)
    a = p.parse_args()
    parts = layout(a.card_bytes, library=a.library_bytes)
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output / 'partitions.sfdisk').write_text(sfdisk(parts), encoding='ascii')
    (a.output / 'partitions.json').write_text(json.dumps(parts, indent=2)+'\n')
    print(json.dumps(parts, indent=2))
