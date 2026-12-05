"""Verify the packet files, offline links, closures and current capacity together."""
from pathlib import Path
from urllib.parse import urlsplit,unquote
import json,hashlib,re,sys
sys.path.insert(0,str(Path('build/tools/python').resolve()))
from bs4 import BeautifulSoup

read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
m=read('content/metadata/manifest.json');p=read('content/metadata/workshop-radio-acquisition.json');status=read('content/metadata/acquisition-status.json');e=read('content/metadata/equipment-manuals.json')
fail=[];checked=0
for f in m['items']:
 if f['catalog_id'] in ['LIB-039','LIB-061','LIB-125','LIB-126']:
  b=Path(f['original_path']).read_bytes();checked+=1
  if len(b)!=f['bytes'] or hashlib.sha256(b).hexdigest()!=f['sha256']:fail.append('Hash/size mismatch: '+f['original_path'])
paths=['content/library/index.html','content/library/manuals/LIB-061/index.html']+[f['original_path'] for f in p['files'] if f['media_type']=='text/html']
links=0
pdfpages={f['original_path']:f.get('file_validation',{}).get('pages') for f in m['items']}
for file in paths:
 soup=BeautifulSoup(Path(file).read_text(encoding='utf-8'),'html.parser')
 for tag in soup.find_all(['a','img','link','script']):
  href=tag.get('href') or tag.get('src')
  if not href:continue
  u=urlsplit(href)
  if u.scheme or u.netloc:continue
  target=(Path(file).parent/unquote(u.path)).resolve() if u.path else Path(file).resolve()
  links+=1
  if not target.exists():fail.append('Broken local link: '+file+' -> '+href)
  if u.fragment.startswith('page=') and target.exists():
   page=int(u.fragment[5:]);relative=target.relative_to(Path.cwd()).as_posix();count=pdfpages.get(relative)
   if not count or not 1<=page<=count:fail.append('Invalid PDF page link: '+href)
 if 'LIB-125' in file or 'LIB-126' in file:
  if soup.find('script') or soup.find('link',href=re.compile('^https?')):fail.append('External runtime asset: '+file)
if e['remaining'] or e['models_with_remaining_actions'] or any(model.get('remaining') for model in e['models']):fail.append('Closed equipment requests remain active')
if status['LIB-039']['status'].startswith('Acquired alternative') or status['LIB-061'].get('remaining'):fail.append('Closed catalog request remains active')
selected=sum(f['bytes'] for f in m['items'] if f.get('selected'))
if selected!=p['selected_library_bytes'] or selected!=read('image/profiles/pi1b.json')['storage']['measured_selected_library_bytes']:fail.append('Current capacity mismatch')
if len({f['original_path'] for f in m['items']})!=len(m['items']):fail.append('Duplicate manifest paths')
for file in ['README.md','catalog/lib-061-machines-review.md','catalog/remaining-acquisition-report.md','catalog/workshop-radio-acquisition-report.md']:
 text=Path(file).read_text(encoding='utf-8')
 for href in re.findall(r'\]\(([^)]+)\)',text):
  u=urlsplit(href)
  if u.scheme or u.netloc or not u.path:continue
  if not (Path(file).parent/unquote(u.path)).exists():fail.append('Broken document link: '+file+' -> '+href)
print_pages={}
from pypdf import PdfReader
for name in ['workshop','radio']:
 preview=Path(f'tmp/pdfs/workshop-radio/{name}-worksheet-final.pdf')
 if preview.exists():
  print_pages[name]=len(PdfReader(preview).pages)
  if print_pages[name]!=1:fail.append('Worksheet print layout exceeds one page: '+name)
result={'related_files_hashed':checked,'local_html_links_checked':links,'new_packet_registered_files':len(p['files']),'pdf_files':p['pdf_files'],'pdf_pages':p['pdf_pages'],'closed_book_requests':1,'closed_equipment_requests':5,'outstanding_named_book_equipment_requests':0,'selected_library_bytes':selected,'worksheet_print_pages':print_pages,'failures':fail}
Path('content/metadata/workshop-radio-final-verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
if fail:raise SystemExit(1)
