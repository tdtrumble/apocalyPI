#!/usr/bin/env python3
"""Prepare large PDF pages on the build host for inexpensive Pi page turns.

Uses Poppler only; originals remain available. Default: selected PDFs >=10 MB
and >=100 pages with JPEG2000/JBIG2 scan images. --all-large includes ordinary
PDFs too. --catalog-id LIB-039 limits preparation to one collection.
Companions are ZIP_STORED JPEGs, avoiding decompression of PDF scan codecs on Pi.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile
import re

ROOT = Path(__file__).resolve().parents[2]


def prepare(root=ROOT, identifiers=None, all_large=False):
    manifest_path = root/'content/metadata/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    report = []
    retained = set()
    for item in list(manifest['items']):
        relative = item.get('curated_path') or item.get('original_path', '')
        if not item.get('selected', True) or item.get('build_host_only') or item.get('geography_in_scope') is False:
            continue
        if not relative.lower().endswith('.pdf') or (identifiers and item['catalog_id'] not in identifiers):
            continue
        path = root/relative
        if not path.is_file() or path.stat().st_size < 10_000_000:
            continue
        if not identifiers and not all_large:
            data = path.read_bytes()
            expensive = b'/JPXDecode' in data or b'/JBIG2Decode' in data
            del data
            if not expensive:
                item.pop('reader_cache', None)
                continue
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        out = root/'content/library/reader-pages'/f'{digest}.zip'
        info = None
        if out.exists():
            try:
                with zipfile.ZipFile(out) as archive:
                    candidate = json.loads(archive.read('index.json'))
                    if (candidate['source_sha256'] == digest and candidate['scale'] == 2200
                            and len(archive.namelist()) == candidate['pages'] + 1):
                        info = candidate
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                pass
        if info is None:
            text = subprocess.check_output(['pdfinfo', str(path)], text=True, encoding='utf-8', errors='replace')
            pages = int(re.search(r'^Pages:\s+(\d+)', text, re.M)[1])
            if pages < 100:
                continue
            print(f'Preparing {item["catalog_id"]}: {pages} pages, {path.name}', flush=True)
            out.parent.mkdir(parents=True, exist_ok=True)
            info = dict(schema_version=1, source_sha256=digest, source_bytes=path.stat().st_size, pages=pages, scale=2200)
            with tempfile.TemporaryDirectory(prefix='pdf-pages-', dir=root/'tmp') as temporary:
                prefix = Path(temporary)/'page'
                subprocess.run(['pdftoppm', '-scale-to', '2200', '-jpeg', '-jpegopt', 'quality=85', str(path), str(prefix)],
                    check=True, capture_output=True)
                images = sorted(Path(temporary).glob('page-*.jpg'), key=lambda p: int(p.stem.split('-')[-1]))
                if len(images) != pages:
                    raise ValueError(f'Expected {pages} pages, got {len(images)} for {path}')
                part = out.with_suffix('.zip.part')
                with zipfile.ZipFile(part, 'w', compression=zipfile.ZIP_STORED) as archive:
                    archive.writestr('index.json', json.dumps(info))
                    for number, image in enumerate(images, 1):
                        archive.write(image, f'{number:06}.jpg')
                part.replace(out)
        cache_relative = out.relative_to(root).as_posix()
        retained.add(cache_relative)
        item['reader_cache'] = dict(path=cache_relative, source_sha256=digest, source_bytes=path.stat().st_size,
            source_mtime=int(path.stat().st_mtime))
        with out.open('rb') as stream:
            cache_digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        manifest['items'] = [i for i in manifest['items'] if i.get('original_path') != cache_relative]
        manifest['items'].append(dict(catalog_id=item['catalog_id'], title='Prepared reader pages: '+path.name,
            original_path=cache_relative, curated_path=cache_relative, selected=True, resource_only=True,
            bytes=out.stat().st_size, sha256=cache_digest, source_url='',
            usage_terms=item.get('usage_terms', 'Same as source document'),
            offline_verification=f'{info["pages"]} JPEG pages rendered from original PDF at 2200 pixels'))
        report.append(dict(source=relative, cache=cache_relative, pages=info['pages'], bytes=out.stat().st_size))
    if not identifiers:
        # Keep exploratory companions outside the automatically included library
        # drop folder. No generated work or originals are deleted.
        for cache in (root/'content/library/reader-pages').glob('*.zip'):
            relative = cache.relative_to(root).as_posix()
            if relative not in retained:
                archive = root/'build/work/pdf-reader-pages'/cache.name
                archive.parent.mkdir(parents=True, exist_ok=True)
                if not archive.exists():
                    cache.replace(archive)
                for item in manifest['items']:
                    if item.get('original_path') == relative:
                        item['selected'] = False
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (root/'content/metadata/pdf-reader-pages.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog-id', action='append')
    parser.add_argument('--all-large', action='store_true', help='Also prepare PDFs without JPEG2000/JBIG2 images; increases image size')
    args = parser.parse_args()
    print(json.dumps(prepare(identifiers=args.catalog_id, all_large=args.all_large), indent=2))
