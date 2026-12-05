#!/usr/bin/env python3
"""Remove online-only actions from installed HTML, preserving source text/credits.

Run after catalog generation. Source URLs in acquisition metadata are retained.
--root can point to the installed /opt/apocalypi directory on a development Pi.
"""
import argparse
import html
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ATTR = re.compile(r'''\s+(?:href|src|action|poster)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''', re.I)
TAG = re.compile(r'<[a-zA-Z][^>]*>', re.S)


def sanitize(text):
    def tag(match):
        def attribute(attr):
            ref = html.unescape(next(g for g in attr.groups() if g is not None))
            parsed = urlsplit(ref.strip())
            return '' if parsed.scheme or parsed.netloc else attr.group()
        return ATTR.sub(attribute, match.group())
    return TAG.sub(tag, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--plan', type=Path)
    args = parser.parse_args()
    plan = args.plan or args.root / 'content/metadata/image-content-plan.json'
    files = json.loads(plan.read_text(encoding='utf-8'))['files']
    changed = []
    changed_paths = set()
    for item in files:
        path = args.root / item['source']
        if path.suffix.lower() not in ('.html', '.htm'):
            continue
        text = path.read_text(encoding='utf-8', errors='replace')
        changed_paths.add(item['source'])
        cleaned = sanitize(text)
        if cleaned != text:
            path.write_text(cleaned, encoding='utf-8')
            changed.append(item['source'])
            changed_paths.add(item['source'])
    manifest_path = args.root / 'content/metadata/manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for item in manifest['items']:
            relative = item.get('curated_path') or item.get('original_path')
            if relative in changed_paths:
                path = args.root / relative
                checksum = hashlib.sha256(path.read_bytes()).hexdigest()
                if checksum == item.get('sha256'):
                    continue
                item.setdefault('acquired_sha256', item.get('sha256'))
                item['sha256'] = checksum
                item['bytes'] = path.stat().st_size
                item['offline_link_cleanup'] = 'Online-only HTML actions removed; source credits retained as text.'
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'removed_online_actions_from_files': len(changed)}))


if __name__ == '__main__':
    main()
