#!/usr/bin/env python3
"""Install the largest Natural Earth I/II relief/water/drainage maps losslessly.

Download NE{1,2}_HR_LC_SR_W_DR.zip from Natural Earth's official S3 host
into build/work/natural-earth first. Retain originals and expose small PNG
sections at native resolution so a Pi 1 never decodes a 233-million-pixel map.
"""
from pathlib import Path
import hashlib
import html
import json
import shutil
import zipfile
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'content/library/maps/topographic/LIB-004-natural-earth'
Image.MAX_IMAGE_PIXELS = 250_000_000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    sections = []
    for number in (1, 2):
        name = f'NE{number}_HR_LC_SR_W_DR'
        source = ROOT / 'build/work/natural-earth' / (name + '.zip')
        archive_path = OUT / source.name
        shutil.copy2(source, archive_path)
        folder = OUT / f'natural-earth-{number}'
        folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(source) as archive:
            member = next(n for n in archive.namelist() if n.lower().endswith('.tif'))
            extracted = source.parent / (name + '.tif')
            if not extracted.exists():
                with archive.open(member) as src, extracted.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
        with Image.open(extracted) as image:
            assert image.size == (21600, 10800), image.size
            preview = image.copy()
            preview.thumbnail((2160, 1080))
            draw = ImageDraw.Draw(preview)
            rows = []
            for row in range(4):
                north, south = 90 - row * 45, 45 - row * 45
                links = []
                for col in range(8):
                    west, east = -180 + col * 45, -135 + col * 45
                    filename = f'row-{row + 1}-column-{col + 1}.png'
                    tile = folder / filename
                    image.crop((col * 2700, row * 2700, (col + 1) * 2700, (row + 1) * 2700)).save(tile)
                    label = f'{north} to {south} latitude, {west} to {east} longitude'
                    links.append(f'<li><a href="natural-earth-{number}/{filename}">Row {row+1}, column {col+1}: {label}</a></li>')
                    draw.rectangle((col * 270, row * 270, (col+1)*270-1, (row+1)*270-1), outline='black', width=2)
                    draw.text((col*270+8, row*270+8), f'{row+1},{col+1}', fill='black', stroke_width=2, stroke_fill='white')
                rows.append(f'<h3>Latitude {north} to {south}</h3><ul>' + ''.join(links) + '</ul>')
            preview.save(folder / 'overview.jpg', quality=92)
        title = f'Natural Earth {"I" if number == 1 else "II"}'
        sections.append(f'<h2>{title}</h2><p><a href="natural-earth-{number}/overview.jpg">Open numbered world overview</a></p>' + ''.join(rows))
        for path in [archive_path, *sorted(folder.iterdir())]:
            records.append(record(path, title, resource=True))
        print('Prepared', title, flush=True)
    index = OUT / 'index.html'
    index.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Natural Earth full-detail offline maps</title>'
        '<body><h1>Natural Earth full-detail offline maps</h1><p>Both largest 1:10 million maps, 21,600 × 10,800 pixels: '
        'shaded relief, ocean water, rivers and lakes. Natural Earth I uses satellite land cover; II uses idealized natural land cover.</p>'
        '<p>Open a numbered overview, return, then select its row and column below. Each 2,700 × 2,700 section retains every source pixel '
        'as a lossless PNG. X / + zooms; D-pad / arrows pan; B / Esc returns. Longitude runs west to east; latitude north to south. '
        'Original GeoTIFFs and georeferencing are retained in the two ZIP archives in this folder for desktop GIS use.</p>'
        '<p>Credit: Natural Earth, public domain, version 3.2.0. These are physical world maps at continental scale; '
        'they do not contain street navigation or detailed topographic contours.</p>' + ''.join(sections) + '</body></html>', encoding='utf-8')
    records.insert(0, record(index, 'Natural Earth I and II — largest full-detail offline maps', resource=False))
    metadata = ROOT / 'content/metadata'
    manifest = json.loads((metadata / 'manifest.json').read_text(encoding='utf-8'))
    for item in manifest['items']:
        if item['catalog_id'] == 'LIB-004':
            item['selected'] = False
    paths = {r['original_path'] for r in records}
    manifest['items'] = [i for i in manifest['items'] if i.get('original_path') not in paths] + records
    (metadata / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (metadata / 'natural-earth-library.json').write_text(json.dumps({'records': records}, indent=2) + '\n', encoding='utf-8')
    status_path = metadata / 'acquisition-status.json'
    status = json.loads(status_path.read_text(encoding='utf-8'))
    status['LIB-004'].update(status='Acquired: largest Natural Earth I and II, relief, water and drainages; lossless offline sections',
        offline_index=index.relative_to(ROOT).as_posix(), offline_index_label='Natural Earth full-detail offline maps')
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def record(path, title, resource):
    relative = path.relative_to(ROOT).as_posix()
    digest = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
    return dict(catalog_id='LIB-004', title=title + (' — ' + path.name if resource else ''),
        original_path=relative, curated_path=relative, selected=True, resource_only=resource,
        offline_entrypoint=not resource, geography_in_scope=True, bytes=path.stat().st_size, sha256=digest,
        acquired_at='2026-11-29', source_url='https://naturalearth.s3.amazonaws.com/10m_raster/' +
        ('NE1' if 'NE1' in path.name or 'earth-1' in relative else 'NE2') + '_HR_LC_SR_W_DR.zip',
        usage_terms='Natural Earth public domain', offline_verification='21600x10800 source; native-resolution lossless PNG sections')


if __name__ == '__main__':
    main()
