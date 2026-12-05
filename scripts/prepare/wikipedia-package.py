"""Extract an explicit Wikipedia selection into portable HTML and a searchable ZIM.

Source archive is read-only. Unselected article links are explicitly marked online.
Requires project-local libzim and beautifulsoup4 (build/tools/python).
"""
from pathlib import Path
import sys, json, hashlib, html, re, posixpath, tempfile
from urllib.parse import parse_qsl, urlsplit, unquote, quote
from datetime import datetime, timezone
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'build/tools/python'))
from libzim.reader import Archive
from libzim.writer import Creator, Item, FileProvider, Hint
from bs4 import BeautifulSoup

META = ROOT / 'content/metadata'
OUT = ROOT / 'content/library/wikipedia/LIB-001-focused'
WEB = OUT / 'html'
ZIM = OUT / 'apocalypi-wikipedia-focused_en_2026-06.zim'

CSS = '''body{font:18px/1.55 system-ui,sans-serif;max-width:72rem;margin:2rem auto;padding:0 1rem;color:#20252b;background:#faf9f5}a{color:#185c86}a.online{color:#715e53;text-decoration:underline dotted}a.online:after{content:" ↗";font-size:.7em}.notice{padding:1rem;background:#e9f0e6;border-left:4px solid #4b7051}table{border-collapse:collapse;max-width:100%;display:block;overflow:auto}td,th{border:1px solid #bbb;padding:.35em}.infobox{float:right;max-width:25rem;margin:0 0 1rem 1rem;font-size:.85em}.navbox{font-size:.8em;background:#eee}img,svg{max-width:100%;height:auto}pre{overflow:auto}h1,h2,h3{line-height:1.25}footer{border-top:1px solid #bbb;margin-top:2rem;padding-top:1rem;font-size:.85em}li{margin:.15em 0}#search{font:inherit;padding:.5rem;width:90%}@media(max-width:700px){.infobox{float:none;max-width:100%;margin:1rem 0}}'''

def digest(data): return hashlib.sha256(data).hexdigest()
def save(path, data):
    target = WEB / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data.encode('utf-8') if isinstance(data,str) else data)

class FileItem(Item):
    def __init__(self, path, title, mimetype):
        super().__init__()
        self.path, self.title, self.mime = path, title, mimetype
    def get_path(self): return self.path
    def get_title(self): return self.title
    def get_mimetype(self): return self.mime
    def get_contentprovider(self): return FileProvider(WEB / self.path)
    def get_hints(self): return {Hint.FRONT_ARTICLE: int(self.path.startswith('articles/'))}

def package():
    data = json.loads((META / 'wikipedia-selection.json').read_text(encoding='utf-8'))
    if data['missing']: raise RuntimeError('Resolve missing selections before packaging')
    source = ROOT / data['source']
    original_stat = source.stat()
    archive = Archive(str(source))
    WEB.mkdir(parents=True, exist_ok=True)
    records = data['articles']
    selected = {r['path']:r for r in records}
    aliases = {p:r['path'] for r in records for p in r['aliases']}
    local_files = {p: 'articles/' + quote(p,safe='') + '.html' for p in selected}
    links, omitted, resources, disambigs, broken_assets = Counter(), Counter(), {}, [], []
    lookup = {}

    def resolve(path):
        if path in selected: return path
        if path in aliases: return aliases[path]
        if path in lookup: return lookup[path]
        try:
            entry = archive.get_entry_by_path(path)
            if entry.is_redirect: entry = entry.get_redirect_entry()
            result = entry.path if entry.path in selected else None
        except (KeyError, RuntimeError): result = None
        lookup[path] = result
        return result

    def resource(path):
        if path in resources: return resources[path]
        try:
            item = archive.get_entry_by_path(path).get_item()
            content = bytes(item.content)
        except (KeyError, RuntimeError): return None
        # Stable safe filenames work on Windows and in both output formats.
        suffix = Path(urlsplit(path).path).suffix
        dest = 'assets/' + digest(path.encode())[:24] + (suffix if len(suffix)<10 else '')
        resources[path] = dest
        save(dest, content)
        return dest

    for n, r in enumerate(records, 1):
        entry = archive.get_entry_by_path(r['path'])
        original = bytes(entry.get_item().content)
        r['source_html_sha256'] = digest(original)
        soup = BeautifulSoup(original, 'lxml')
        if soup.select_one('.disambigbox, #disambigbox'): disambigs.append(r['title'])
        body = soup.select_one('.mw-parser-output')
        if body is None: raise RuntimeError('Article body missing: '+r['title'])
        footer = soup.select_one('.zim-footer')
        footer_text = str(footer) if footer else ''
        if not footer or 'oldid=' not in footer_text: raise RuntimeError('Revision attribution missing: '+r['title'])
        # Attribution is preserved verbatim from the source; remove duplicate footer if nested.
        footer.extract()
        for script in body.find_all('script'): script.decompose()
        filename = local_files[r['path']]
        for a in body.find_all('a', href=True):
            href = a['href']
            url = urlsplit(href)
            if not href or href.startswith('#'): continue
            if any(key.lower() == 'x-amz-signature' for key, _ in parse_qsl(url.query)):
                # Presigned URLs are temporary. Keep the citation text.
                a.unwrap()
                continue
            target = None
            if url.netloc in ('en.wikipedia.org','www.en.wikipedia.org') and url.path.startswith('/wiki/'):
                target = unquote(url.path[6:])
            elif not url.scheme and not url.netloc:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(r['path']),unquote(url.path)))
            if target is not None:
                retained = resolve(target)
                if retained:
                    dest = posixpath.relpath(local_files[retained], posixpath.dirname(filename))
                    # Filenames contain literal percent escapes; escape % again in URLs.
                    a['href'] = quote(dest,safe='/') + ('#'+url.fragment if url.fragment else '')
                    links['retained'] += 1
                else:
                    a['href'] = 'https://en.wikipedia.org/wiki/'+quote(target,safe='()/,:')+('#'+url.fragment if url.fragment else '')
                    a['class'] = list(a.get('class',[]))+['online']
                    a['title'] = (a.get('title','')+' — not included offline').strip(' —')
                    omitted[target] += 1
                    links['omitted'] += 1
            else:
                if href.startswith('//'): a['href'] = 'https:'+href
                a['class'] = list(a.get('class',[]))+['online']
                links['external'] += 1
        for element in body.find_all(src=True):
            src = element['src']
            if src.startswith('data:'): continue
            url = urlsplit(src)
            path = posixpath.normpath(posixpath.join(posixpath.dirname(r['path']),unquote(url.path)))
            dest = resource(path) if not url.scheme and not url.netloc else None
            if dest:
                element['src'] = '../'+dest
                if element.has_attr('srcset'): del element['srcset']
            else:
                broken_assets.append({'article':r['title'],'src':src})
                # Do not silently fetch resources while offline.
                replacement = soup.new_tag('span')
                replacement.string = '[Media unavailable in source: '+element.get('alt','')+']'
                element.replace_with(replacement)
        nav = '<p><a href="../index.html">Topic index and search</a> · <a href="../LICENSE.html">License and attribution</a></p>'
        notice = '<p class="notice">June 2026 Wikipedia reference. Full article text from the no-picture edition; identification images are absent. Dotted links marked ↗ require internet access. Medical articles explain concepts; use the clinical manuals for care guidance.</p>'
        page = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+html.escape(r['title'])+'</title><link rel="stylesheet" href="../style.css"></head><body>'+nav+'<h1>'+html.escape(r['title'])+'</h1>'+notice+str(body)+'<footer>'+footer_text+'<p>Wikipedia contributors; original revision linked above. Curated for apocalyPI: navigation and links adapted, article text retained. <a href="../LICENSE.html">CC BY-SA 4.0 license</a>.</p></footer></body></html>'
        save(filename,page)
        r['offline_path'] = filename
        r['offline_bytes'] = len(page.encode())
        r['offline_sha256'] = digest(page.encode())
        if n%100 == 0: print(f'Extracted {n}/{len(records)} articles',flush=True)

    save('style.css',CSS)
    topic_names = {}
    policy = (ROOT / 'catalog/wikipedia-topics-review.md').read_text(encoding='utf-8')
    for line in policy.splitlines():
        if re.match(r'\| [NQ]\d\d \|',line):
            parts = line.split('|'); topic_names[parts[1].strip()] = parts[2].strip()
    index = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>apocalyPI focused Wikipedia</title><link rel="stylesheet" href="style.css"><body><h1>Focused Wikipedia for recovery</h1><p>'+str(len(records))+' complete articles from the June 2026 no-picture edition. This collection is within the shared 10 GB Wikipedia allowance.</p><p class="notice">No identification photographs or diagrams were added. Use illustrated field guides for identification. Links marked ↗ require internet. Article selection is a bounded general-purpose core; household, equipment and regional extensions are deferred.</p><p><a href="LICENSE.html">License and attribution</a></p><label for="search">Find an article by title</label><input id="search" type="search" placeholder="Filter article titles"><p id="count"></p>'
    for topic in sorted(topic_names):
        group = [r for r in records if topic in r['topics']]
        index += '<section><h2>'+topic+' · '+html.escape(topic_names[topic])+'</h2><ul>'
        for r in group: index += '<li><a href="'+quote(r['offline_path'],safe='/')+'">'+html.escape(r['title'])+'</a></li>'
        index += '</ul></section>'
    index += '''<script>const input=document.getElementById('search');input.addEventListener('input',()=>{let count=0;const q=input.value.toLowerCase();document.querySelectorAll('section').forEach(s=>{let visible=0;s.querySelectorAll('li').forEach(li=>{li.hidden=!li.textContent.toLowerCase().includes(q);if(!li.hidden){visible++;count++}});s.hidden=!visible});document.getElementById('count').textContent=count+' matches (articles may appear under several topics)'});</script></body></html>'''
    save('index.html',index)
    license_text = (ROOT / 'downloads/software/cc-by-sa-4.0-legalcode.txt').read_text(encoding='utf-8')
    save('LICENSE.html','<!doctype html><html lang="en"><meta charset="utf-8"><title>License and attribution</title><link rel="stylesheet" href="style.css"><body><h1>License and attribution</h1><p><a href="index.html">Topic index</a></p><p>Article text by Wikipedia contributors, licensed under Creative Commons Attribution-ShareAlike 4.0 unless a preserved article notice states otherwise. Each article retains the source revision link for attribution and access to its contributor history. This subset comes from wikipedia_en_all_nopic_2026-06.zim, acquired from Kiwix; the original source archive remains intact.</p><p>Changes: explicit topic selection, local navigation and title filtering, adapted links, simplified page shell, removal of script elements and replacement of unavailable media. Article bodies, references, tables and embedded styles retained. No new identification images supplied. Source edition: '+data['source_date']+'.</p><h2>Creative Commons Attribution-ShareAlike 4.0 International</h2><pre style="white-space:pre-wrap">'+html.escape(license_text)+'</pre></body></html>')
    expected_files = set(local_files.values()) | set(resources.values()) | {'index.html','style.css','LICENSE.html'}
    unexpected = [p.relative_to(WEB).as_posix() for p in WEB.rglob('*') if p.is_file() and p.relative_to(WEB).as_posix() not in expected_files]
    if unexpected: raise RuntimeError('Unexpected files in generated HTML output; move them out before packaging: '+repr(unexpected[:20]))
    print('Building full-text indexed ZIM',flush=True)
    work = ROOT / 'build/work'
    work.mkdir(parents=True, exist_ok=True)
    # libzim leaves intermediate search databases alongside its output. Keep
    # these in build/work so the library directory contains only deliverables.
    temporary = Path(tempfile.mkdtemp(prefix='wikipedia-',dir=work)) / ZIM.name
    creator = Creator(temporary).config_indexing(True,'eng').config_nbworkers(2)
    with creator as writer:
        for key,value in {'Title':'apocalyPI focused Wikipedia','Name':'apocalypi-wikipedia-focused_en','Creator':'Wikipedia contributors','Publisher':'apocalyPI','Date':data['source_date'],'Language':'eng','Description':'Full-article disaster recovery reference; no-picture edition','Tags':'wikipedia;_category:wikipedia;_pictures:no;_details:yes;_ftindex:yes','Source':'https://download.kiwix.org/zim/wikipedia/'+source.name,'License':'CC-BY-SA-4.0'}.items(): writer.add_metadata(key,value.encode())
        writer.set_mainpath('index.html')
        for path in sorted(WEB.rglob('*')):
            if not path.is_file(): continue
            rel = path.relative_to(WEB).as_posix()
            title = next((r['title'] for r in records if r['offline_path']==rel), path.stem)
            import mimetypes
            mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            writer.add_item(FileItem(rel,title,mime))
    temporary.replace(ZIM)
    built = Archive(str(ZIM))
    if not built.check(): raise RuntimeError('ZIM checksum verification failed')
    if not built.has_fulltext_index: raise RuntimeError('Full-text search index missing')
    # Read back every article; verify exact output bytes and all local links.
    local_count, bad_links = 0, []
    for r in records:
        content = bytes(built.get_entry_by_path(r['offline_path']).get_item().content)
        if digest(content)!=r['offline_sha256']: raise RuntimeError('Readback differs: '+r['title'])
    for file in WEB.rglob('*.html'):
        soup = BeautifulSoup(file.read_bytes(),'lxml')
        for tag, attr in [('a','href'),('link','href'),('img','src'),('script','src')]:
            for node in soup.find_all(tag,attrs={attr:True}):
                url=urlsplit(node[attr])
                if url.scheme or url.netloc or not url.path: continue
                dest = (file.parent / unquote(url.path)).resolve()
                if not dest.is_relative_to(WEB.resolve()) or not dest.is_file(): bad_links.append({'file':str(file.relative_to(WEB)), 'url':node[attr]})
                else: local_count+=1
    if bad_links: raise RuntimeError('Broken local links: '+json.dumps(bad_links[:20]))
    if source.stat().st_size!=original_stat.st_size or source.stat().st_mtime_ns!=original_stat.st_mtime_ns: raise RuntimeError('Original archive changed')
    html_files = [p for p in WEB.rglob('*') if p.is_file()]
    summary = {'completed_at':datetime.now(timezone.utc).isoformat(), 'article_count':len(records),'topics':{topic:sum(topic in r['topics'] for r in records) for topic in sorted(topic_names)},'source':data['source'],'source_bytes':original_stat.st_size,'source_unchanged':True,'zim_path':ZIM.relative_to(ROOT).as_posix(),'zim_bytes':ZIM.stat().st_size,'zim_sha256':digest(ZIM.read_bytes()),'portable_html_path':WEB.relative_to(ROOT).as_posix(),'portable_html_bytes':sum(p.stat().st_size for p in html_files),'portable_html_file_count':len(html_files),'source_article_bytes':sum(r['source_bytes'] for r in records),'budget_bytes':10_000_000_000,'zim_checksum_verified':True,'all_articles_readback_verified':True,'fulltext_index':built.has_fulltext_index,'local_links_checked':local_count,'broken_local_links':bad_links,'link_counts':dict(links),'omitted_unique_targets':len(omitted),'unavailable_source_media':broken_assets,'copied_media_count':len(resources),'disambiguation_articles':disambigs,'image_inclusion':'No identification images added; source is no-picture edition','selected_for_image':'ZIM only; portable HTML is an alternative, not an additional image payload'}
    (META / 'wikipedia-selection.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (META / 'wikipedia-focused-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (META / 'wikipedia-omitted-links.json').write_text(json.dumps(dict(omitted.most_common()),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2,ensure_ascii=True),flush=True)

if __name__=='__main__': package()
