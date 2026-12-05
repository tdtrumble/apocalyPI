"""Resolve the reviewed allowlist against the acquired edition; no link/category expansion."""
from pathlib import Path
import sys, json, re, posixpath
from urllib.parse import urlsplit, unquote
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'build/tools/python'))
from libzim.reader import Archive

SOURCE = ROOT / 'content/source/wikipedia/LIB-001/wikipedia_en_all_nopic_2026-06.zim'
SELECTION = ROOT / 'content/metadata/wikipedia-selection.json'

def resolve_entry(archive, entry):
    """Follow both native ZIM redirects and section redirects stored as HTML."""
    aliases = []
    for _ in range(12):
        if entry.is_redirect:
            aliases.append(entry.path)
            entry = entry.get_redirect_entry()
            continue
        item = entry.get_item()
        if item.mimetype == 'text/html' and item.size < 4096:
            content = bytes(item.content).decode('utf-8')
            match = re.search(r'URL\s*=\s*[\'\"]?([^\'\"\s>]+)',content,re.I)
            if match:
                aliases.append(entry.path)
                path = posixpath.normpath(posixpath.join(posixpath.dirname(entry.path), unquote(urlsplit(match[1]).path)))
                entry = archive.get_entry_by_path(path)
                continue
        return entry, aliases
    raise RuntimeError('Redirect cycle: '+entry.path)

def select():
    archive = Archive(str(SOURCE))
    selected, missing = {}, []
    for line in (ROOT / 'catalog/wikipedia-articles.txt').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'): continue
        topic, *titles = line.split('|')
        for title in titles:
            try:
                entry = archive.get_entry_by_title(title)
            except KeyError:
                try: entry = archive.get_entry_by_path(title.replace(' ', '_'))
                except KeyError:
                    missing.append({'topic': topic, 'title': title})
                    continue
            entry, resolved_aliases = resolve_entry(archive, entry)
            item = entry.get_item()
            if item.mimetype != 'text/html': raise ValueError(title)
            record = selected.setdefault(entry.path, {'title': entry.title, 'path': entry.path, 'topics': [], 'requested_titles': [], 'aliases': [], 'source_bytes': item.size})
            if topic not in record['topics']: record['topics'].append(topic)
            if title not in record['requested_titles']: record['requested_titles'].append(title)
            for alias in resolved_aliases:
                if alias not in record['aliases']: record['aliases'].append(alias)
    data = {'source': str(SOURCE.relative_to(ROOT)).replace('\\','/'), 'source_date': archive.get_metadata('Date').decode(), 'policy': 'catalog/wikipedia-topics-review.md', 'selection_method': 'explicit reviewed allowlist, redirects resolved; no recursive inclusion', 'articles': sorted(selected.values(), key=lambda r:r['title'].casefold()), 'missing': missing}
    SELECTION.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'articles':len(selected), 'missing':missing}, indent=2), flush=True)

if __name__ == '__main__': select()
