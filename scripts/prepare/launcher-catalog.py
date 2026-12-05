#!/usr/bin/env python3
"""Generate both launchers' catalog and an explicit, dependency-closed image copy plan."""
import argparse
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import hashlib
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / 'image/overlay/opt/apocalypi'
READABLE = {'.pdf', '.epub', '.txt', '.md', '.html', '.htm', '.zim', '.bin',
            '.png', '.jpg', '.jpeg', '.gif', '.webp', '.djvu', '.djv'}
HIDDEN_IDS = {'LIB-002'}  # Removed from the user-facing catalog; retain historical IDs.


def profile_excludes(relative, content):
    html_root = Path(content['focused_wikipedia_path']).parent.as_posix() + '/html/'
    return (not content.get('include_focused_wikipedia_html', False)
            and str(relative).replace('\\', '/').startswith(html_root))


def clean_label(text):
    """Repair reversible UTF-8-as-Windows-1252 tokens without changing paths."""
    def repair(match):
        word = match.group()
        for _ in range(2):
            if not any(c in word for c in ('\u00c3', '\u00c2', '\u00e2')):
                break
            try:
                fixed = word.encode('cp1252').decode('utf-8')
            except (UnicodeEncodeError, UnicodeDecodeError):
                break
            if fixed == word:
                break
            word = fixed
        return word
    text = re.sub(r'\[([^]]+)\]\(https?://[^)]+\)', r'\1', text)
    return re.sub(r'\S+', repair, text)


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src', 'poster') and value:
                self.refs.append(value)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def make_catalog(root=ROOT):
    profile = read_json(root / 'image/profiles/pi1b.json')
    manifest = read_json(root / 'content/metadata/manifest.json')['items']
    status = read_json(root / 'content/metadata/acquisition-status.json')
    navigation = read_json(root / 'catalog/navigation.json')
    rows = {}
    for line in (root / 'catalog/materials.md').read_text(encoding='utf-8').splitlines():
        if not re.match(r'^\| LIB-\d+ \|', line):
            continue
        cells = [c.strip() for c in line.split('|')]
        rows[cells[1]] = dict(id=cells[1], category=cells[2],
            title=re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', cells[3]),
            status=status.get(cells[1], {}).get('status', cells[5]), files=[])
    files = {}
    missing = []
    excluded = set()

    def safe(relative):
        candidate = (root / relative).resolve()
        report = candidate.is_relative_to((root / 'catalog').resolve()) and candidate.suffix == '.md'
        if not candidate.is_relative_to((root / 'content').resolve()) and not report:
            raise ValueError(f'Content path escapes content/: {relative}')
        rel = candidate.relative_to(root).as_posix()
        if '/personal/' in rel and not profile['content']['include_personal']:
            raise ValueError(f'Personal file excluded: {rel}')
        if rel in excluded or profile_excludes(rel, profile['content']):
            raise ValueError(f'Excluded manifest file referenced: {rel}')
        return candidate, rel

    for item in manifest:
        if item.get('selected') is False or item.get('build_host_only') or item.get('geography_in_scope') is False:
            excluded.update(p for p in (item.get('original_path'), item.get('curated_path')) if p)
        if item['catalog_id'] == 'LIB-001' and item.get('wikipedia_variant') != 'focused' and not profile['content']['include_full_wikipedia']:
            excluded.update(p for p in (item.get('original_path'), item.get('curated_path')) if p)

    def include(relative):
        candidate, rel = safe(relative)
        if not candidate.is_file():
            missing.append(rel)
            return None
        files[rel] = {'source': rel, 'destination': rel, 'bytes': candidate.stat().st_size}
        return rel

    for item in manifest:
        relative = item.get('curated_path') or item['original_path']
        if relative in excluded or profile_excludes(relative, profile['content']):
            continue
        rel = include(relative)
        if not rel or item.get('resource_only'):
            continue
        suffix = Path(rel).suffix.lower()
        if suffix not in READABLE or (suffix in {'.html', '.htm'} and not item.get('offline_entrypoint')):
            continue
        group = rows.setdefault(item['catalog_id'], dict(id=item['catalog_id'], category='Other', title=item['title'], status='', files=[]))
        file = dict(title=item['title'], path=rel, format=suffix[1:], bytes=item.get('bytes', 0))
        if item.get('reader_cache'):
            cache = include(item['reader_cache']['path'])
            if cache:
                file['reader_cache'] = item['reader_cache']
        group['files'].append(file)

    for identifier, entry in status.items():
        offline = entry.get('offline_index')
        if offline and identifier in rows and not profile_excludes(offline, profile['content']):
            rel = include(offline)
            if rel and all(f['path'] != rel for f in rows[identifier]['files']):
                rows[identifier]['files'].insert(0, dict(title=entry.get('offline_index_label', 'Open reference packet'), path=rel, format='html', bytes=0))

    # Library is the public drop folder. Discover unregistered additions without
    # accidentally including the separate build-host source collection.
    registered = {p for item in manifest for p in
                  (item.get('original_path'), item.get('curated_path')) if p}
    fingerprints = {}
    for item in manifest:
        if item.get('sha256') and item.get('bytes'):
            for p in (item.get('original_path'), item.get('curated_path')):
                if p: fingerprints.setdefault((Path(p).name,item['bytes']),set()).add(item['sha256'])
    library = root / 'content/library'
    for path in sorted(library.rglob('*')):
        if not path.is_file() or any(p.startswith('.') for p in path.relative_to(library).parts):
            continue
        if path.name.endswith(('.part', '.download-part', '.tmp', '~')):
            continue
        rel = path.relative_to(root).as_posix()
        if profile_excludes(rel, profile['content']):
            continue
        if rel in registered or rel in files or path in [library/name for name in ('desktop.html','index.html','literature.html','README.md')]:
            continue
        if '/personal/' in rel and not profile['content']['include_personal']:
            continue
        hashes=fingerprints.get((path.name,path.stat().st_size),set())
        if hashes:
            digest=hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda:stream.read(4*1024*1024),b''):digest.update(block)
            if digest.hexdigest() in hashes: continue
        rel = include(rel)
        if path.suffix.lower() in READABLE:
            identifier=next((m.group() for part in path.relative_to(library).parts
                if (m:=re.match(r'LIB-\d{3}(?!\d)',part))), 'LIB-900')
            entry = rows.setdefault(identifier, dict(id=identifier, category='Additional library files',
                title='Additional library files', status='Local additions', files=[]))
            entry['files'].append(dict(title=path.stem, path=rel,
                format=path.suffix.lower()[1:], bytes=path.stat().st_size))

    # Keep relative links working without copying the full source collection.
    pending = list(files)
    seen = set()
    blocked_links = []
    while pending:
        rel = pending.pop()
        if rel in seen:
            continue
        seen.add(rel)
        suffix = Path(rel).suffix.lower()
        if suffix not in {'.html', '.htm', '.css'}:
            continue
        text = (root / rel).read_text(encoding='utf-8', errors='replace')
        if suffix == '.css':
            refs = re.findall(r'url\([\s\'"]*([^\s\'"\)]+)', text)
        else:
            parser = References()
            parser.feed(text)
            refs = parser.refs
        for ref in refs:
            url = urlsplit(ref)
            if url.scheme or url.netloc or not url.path:
                continue
            resolved = (root / rel).parent / unquote(url.path)
            if resolved.is_dir():
                resolved /= 'index.html'
            try:
                candidate, dependency = safe(resolved)
                if dependency not in files:
                    if include(dependency):
                        pending.append(dependency)
            except ValueError as error:
                blocked_links.append({'from': rel, 'link': ref, 'reason': str(error)})

    for entry in rows.values():
        entry['subject'] = entry['category']
        entry['source_title'] = entry['title']
        entry['title'] = navigation['titles'].get(entry['id'], entry['title'])
        number = int(entry['id'].split('-')[1])
        entry['category'] = next((name for name, numbers in navigation['groups'].items() if number in numbers),
            'Classic literature' if 72 <= number <= 111 else 'Additional library files')
        for key in ('title', 'status', 'category'):
            entry[key] = clean_label(entry[key])
        for file in entry['files']:
            file['title'] = clean_label(file['title'])
        entry['files'] = list({f['path']: f for f in entry['files']}.values())
        entry['available'] = bool(entry['files'])
    catalog = {'schema_version': 1, 'content_root': '/opt/apocalypi',
        'entries': sorted((e for e in rows.values() if e['id'] not in HIDDEN_IDS), key=lambda e: e['id'])}
    plan = {'schema_version': 1, 'target_root': '/opt/apocalypi',
        'files': sorted(files.values(), key=lambda f: f['source']),
        'total_bytes': sum(f['bytes'] for f in files.values()),
        'missing': sorted(set(missing)), 'blocked_links': blocked_links,
        'note': 'Source and library relative layout is preserved. No whole source-directory copy.'}
    return catalog, plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-content', type=Path, help='Copy payload into a staging root filesystem (large; optional)')
    args = parser.parse_args()
    # Older collection packets link here. Keep their route into the current
    # generated catalog instead of preserving stale acquisition-era map links.
    (ROOT / 'content/library/index.html').write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>apocalyPI library</title>'
        '<body><h1>apocalyPI library</h1><p><a href="desktop.html">Browse the library by subject area</a></p></body></html>',
        encoding='utf-8')
    catalog, plan = make_catalog()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    # Portable desktop fallback: all links work directly from the repository too.
    esc = html.escape
    body = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>apocalyPI catalog</title>',
        '<style>body{max-width:70em;margin:2em auto;padding:0 1em;font:18px system-ui;background:#f6f4ec;color:#152b2b}a{color:#12595b}li{margin:.6em 0}summary{cursor:pointer}input{font:inherit;padding:.5em;width:85%}small{display:block}</style>',
        '<h1>apocalyPI offline catalog</h1><p>Browse or filter by subject area. ZIM and Navit files require their native readers.</p>',
        '<label>Subject area <select id="area"><option value="">All categories</option>' + ''.join(f'<option>{esc(c)}</option>' for c in sorted({e['category'] for e in catalog['entries']})) + '</select></label>']
    for entry in catalog['entries']:
        body.append(f'<details data-category="{esc(entry["category"], quote=True)}"><summary>{esc(entry["id"])} · {esc(entry["title"])} — {esc(entry["category"])} ({len(entry["files"])} files)</summary><p>{esc(entry["subject"])} — {esc(entry["status"])}</p><ul>')
        for file in entry['files']:
            relative = Path(__import__('os').path.relpath(ROOT / file['path'], ROOT / 'content/library')).as_posix()
            from urllib.parse import quote
            body.append(f'<li><a href="{quote(relative, safe="/")}">{esc(file["title"])}</a><small>{esc(Path(file["path"]).name)} · {esc(file["format"].upper())}</small></li>')
        body.append('</ul></details>')
    body.append('<script>document.getElementById("area").onchange=function(){document.querySelectorAll("details[data-category]").forEach(e=>e.hidden=!!this.value&&e.dataset.category!==this.value)}</script></html>')
    (ROOT / 'content/library/desktop.html').write_text('\n'.join(body), encoding='utf-8')
    # The generated indexes are also linked dependencies of older reference
    # packets. Resolve their current links and sizes after writing them.
    catalog, plan = make_catalog()
    (RUNTIME / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'content/metadata/image-content-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'entries': len(catalog['entries']), 'available': sum(e['available'] for e in catalog['entries']),
        'files': len(plan['files']), 'bytes': plan['total_bytes'], 'missing': len(plan['missing']), 'blocked_links': len(plan['blocked_links'])}))
    if args.stage_content:
        if plan['missing'] or plan['blocked_links']:
            raise SystemExit('Resolve copy-plan missing/blocked links before staging.')
        target = args.stage_content.resolve() / 'opt/apocalypi'
        for file in plan['files']:
            output = target / file['destination']
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / file['source'], output)
        print(f'Staged content under {target}')


if __name__ == '__main__':
    main()
