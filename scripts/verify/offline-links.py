#!/usr/bin/env python3
"""Verify all staged HTML actions are local and sanitization preserves credits."""
import importlib.util
import json
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('offline', root / 'scripts/prepare/offline-links.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sample = '<a href="https://example.org">Source credit</a><a href="local.pdf">Local</a><img src="//example.org/map.png">'
result = m.sanitize(sample)
assert 'Source credit' in result and 'href="local.pdf"' in result
assert 'https:' not in result and '//example.org' not in result
assert m.sanitize(result) == result


class Check(HTMLParser):
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src', 'action', 'poster') and value:
                parsed = urlsplit(value)
                assert not parsed.scheme and not parsed.netloc, (path, value)


plan = json.loads((root / 'content/metadata/image-content-plan.json').read_text(encoding='utf-8'))
count = 0
for item in plan['files']:
    path = root / item['source']
    if path.suffix.lower() in ('.html', '.htm'):
        Check().feed(path.read_text(encoding='utf-8'))
        count += 1
print('PASS', count, 'staged HTML files have local actions only; source text and local links retained')
