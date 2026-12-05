"""Apply the explicit further-acquisition closures without deleting payloads."""
from pathlib import Path
import json,re

def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
decision=read('content/metadata/acquisition-decisions.json')
closed=set(decision['closed_equipment_model_requests'])
status=read('content/metadata/acquisition-status.json')
notes='Lee Peterson regional guide retained. This is not the Samuel Thayer field guide; further acquisition of that exact title was closed by the user on 2026-11-25.'
status['LIB-039'].update(status='Acquired — Lee Peterson guide retained; exact Thayer request closed by user',notes=notes,acquisition_closed_by_user=True)
status['LIB-061'].update(status='Acquired — retained bounded equipment collection; further acquisition closed by user',remaining=[],acquisition_closed_by_user=True,notes='All collected material retained; original model, accessory-only and provenance limitations still apply.')
write('content/metadata/acquisition-status.json',status)

for p,field in [('content/metadata/manifest.json','items'),('content/metadata/equipment-manuals-stage.json','files'),('content/metadata/equipment-manuals.json','files')]:
 data=read(p)
 for f in data[field]:
  if f['catalog_id']=='LIB-039':f['edition_notes']=notes
  if f['catalog_id']=='LIB-061':
   for key in ['title','document_type']:
    if key in f:f[key]=f[key].replace('; tractor manual still missing','; cab accessory only').replace('; original SINGER manual still needed','; supplemental third-party guide')
 if p.endswith('equipment-manuals.json'):
  previous=data.get('remaining',[])
  data['closed_requests']=data.get('closed_requests') or [{**g,'request_status':'closed by user; retained coverage limits','closed_on':'2026-11-25'} for g in previous if g['id'] in closed]
  data['remaining']=[g for g in previous if g['id'] not in closed]
  data['models_with_remaining_actions']=len(data['remaining'])
  for model in data['models']:
   if model['id'] in closed:
    model['remaining']=[]
    model['request_status']='Further acquisition closed by user; existing related sources retained'
   for d in model['documents']:
    d['type']=d.get('type','').replace('; tractor manual still missing','; cab accessory only').replace('; original SINGER manual still needed','; supplemental third-party guide')
 write(p,data)

for p in ['content/metadata/local-equipment-import.json','content/metadata/local-book-import.json']:
 data=read(p)
 if 'remaining' in data:
  if data['remaining']:data['review_findings_at_import']=data['remaining']
  data['remaining']=[]
  data['further_acquisition_closed_on']='2026-11-25'
 for f in data.get('files',[]):
  if f.get('catalog_id')=='LIB-039':f['notes']=notes
 write(p,data)

p=Path('catalog/materials.md');t=p.read_text(encoding='utf-8')
t=re.sub(r'^\| LIB-039 \|.*$', '| LIB-039 | Plant identification | [Lee Peterson: A Field Guide to Edible Wild Plants of Eastern and Central North America](../content/source/books/LIB-039/peterson-edible-wild-plants.pdf) | User-provided regional PDF; exact Thayer request closed by user; collected files retained | Acquired — retained regional guide |',t,flags=re.M)
t=t.replace('Exact-model manuals, wiring diagrams, parts lists; bounded equipment collection','Bounded equipment collection; includes family, cab-only and third-party references with scope labels; further acquisition closed by user')
p.write_text(t,encoding='utf-8')
p=Path('catalog/remaining-acquisition-report.md');t=p.read_text(encoding='utf-8')
t=t.replace('eight of the 13 equipment actions are resolved, five remain, and LIB-065 was removed at user request. The exact Thayer field guide remains outstanding.','eight of the 13 equipment actions were resolved by imports. The user subsequently closed the other five equipment requests and the exact Thayer request; all collected files remain. LIB-065 was removed earlier at user request.')
t=t.replace('five acquisition actions remain.','further acquisition closed by user; scope limitations retained.')
t=re.sub(r'^\| LIB-0(?:39|61) \|.*\n','',t,flags=re.M)
t=t.replace('| Catalog ID | Still needed |\n| --- | --- |\n','The six named book/equipment acquisition requests have been closed by the user. No outstanding exact Thayer or named equipment-manual requests remain. See the retained collection notes below.\n')
start=t.index('## LIB-061 — manuals for user acquisition')
end=t.index('Eight previous actions are closed',start)
t=t[:start]+'''## Retained book and equipment collections

On November 25, 2026, the user closed further acquisition of the exact Thayer guide, Victoria GRN-101 manufacturer instructions, Vissani MDCF7WH5 exact-suffix confirmation, the Massey Ferguson GC1725M tractor manual, original SINGER 4423 instructions and current Wonder Junior Deluxe+ instructions. These are no longer outstanding catalog obligations. Every related collected file, hash and inclusion choice is preserved. [Recorded decision](../content/metadata/acquisition-decisions.json).

Coverage notes remain factual: the Lee Peterson guide is a different title; Victoria's unverified summary stays on the build host; Vissani's family manual does not establish WH5 applicability; the Tektite manual covers the cab; Yale's 4423 guide is supplemental; Wonder Junior is the older edition. Closure does not claim missing editions were acquired.

'''+t[end:]
t=t.replace('The exact Thayer field guide remains on the existing backlog.','The exact Thayer acquisition request is closed; the collected Lee Peterson and other foraging references remain.')
t=t.replace('The exact Thayer field guide remains outstanding.','The exact Thayer acquisition request is closed.')
p.write_text(t,encoding='utf-8')
p=Path('catalog/lib-061-acquisition-report.md');t=p.read_text(encoding='utf-8').replace('eight former acquisition actions resolved and five remain.','eight former acquisition actions resolved by imports; the user subsequently closed the remaining five requests while retaining all sources.')
t=re.sub(r'- Five model-specific actions remain[^\n]*','- No model-specific acquisition requests remain outstanding; the five former requests were closed by user decision. Coverage limits and related files are retained.',t)
p.write_text(t,encoding='utf-8')

data=read('content/metadata/equipment-manuals.json')
from html import escape
index=Path('content/library/manuals/LIB-061/index.html')
def rel(p):
 import os
 return os.path.relpath(p,index.parent).replace('\\','/')
html='<!doctype html><meta charset="utf-8"><title>LIB-061 Equipment references</title><style>body{max-width:1200px;margin:2rem auto;padding:1rem;font:17px/1.5 sans-serif}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:.6rem;text-align:left;vertical-align:top}li{margin:.3rem 0}</style><h1>LIB-061 Equipment references</h1><p>Retained bounded collection: '+str(data['documents'])+' documents and '+str(data['illustration_assets'])+' illustration assets. Further acquisition of the five previously listed manuals was closed by user decision. Family, cab-only and third-party coverage is labeled. Match actual serial, region and revision before use.</p><p><a href="'+rel('catalog/remaining-acquisition-report.md')+'">Collection decisions and coverage notes</a></p><table><tr><th>Machine / model</th><th>Retained offline documents</th><th>Request status</th></tr>'
for model in data['models']:
 html+='<tr><td>'+escape(model['category'])+'<br><strong>'+escape(model['name'])+'</strong></td><td><ul>'
 for d in model['documents']:
  html+='<li><a href="'+escape(rel(d['path']))+'">'+escape(d.get('type') or 'Reference')+'</a>'+(f' ({d["pages"]} pages)' if d.get('pages') else '')+('<br>'+escape(d['notes']) if d.get('notes') else '')+'</li>'
 html+='</ul>'+('Unverified related source retained on build host.' if model['id']=='15-2' else '')+'</td><td>'+('Further acquisition closed by user; scope limits retained.' if model['id'] in closed else 'No outstanding acquisition request.')+'</td></tr>'
index.write_text(html+'</table>',encoding='utf-8')
summary=read('content/metadata/remaining-acquisition-summary.json');summary['unavailable_or_user_dependent']=[];summary['lib061_followup']['remaining_model_actions']=0;summary['closed_acquisition_requests']=decision
write('content/metadata/remaining-acquisition-summary.json',summary)
print('Closed six acquisition requests; all payload files and inclusion choices retained.')
