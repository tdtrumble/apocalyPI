"""Register only validated files, retain prior payload choices, update current capacity."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,re

def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
now=datetime.now(timezone.utc).isoformat()
stage=read('content/metadata/workshop-radio-stage.json')
qa=read('content/metadata/workshop-radio-validation.json')
if qa['failures']:raise RuntimeError('Unresolved PDF validation failure')
checks={f['key']:f for f in qa['files']}
manifest=read('content/metadata/manifest.json');status=read('content/metadata/acquisition-status.json');audit=read('content/metadata/file-audit.json')
before={f['original_path']:(f['sha256'],f.get('selected')) for f in manifest['items'] if f['catalog_id'] not in ['LIB-125','LIB-126']}
acquired=[]
for s in stage['results']:
 if s['key'] not in checks:continue
 v=checks[s['key']];b=Path(s['path']).read_bytes();sha=hashlib.sha256(b).hexdigest()
 if sha!=v['sha256'] or len(b)!=v['bytes']:raise RuntimeError('Changed input '+s['path'])
 validation={'path':s['path'],'sha256_matches':True,'bytes_match':True,'pdf_parse_ok':True,'pages':v['pages'],'all_pages_decoded':True}
 item={'catalog_id':s['id'],'title':s['name'],'packet_key':s['key'],'source_url':s['url'],'publisher_page':s.get('publisher_page'),'original_path':s['path'],'curated_path':None,'bytes':len(b),'sha256':sha,'media_type':'application/pdf','acquired_at':s['attempted_at'],'selected':True,'image_inclusion':'not included','usage_terms':s['terms'],'scope_notes':s['topic'],'offline_verification':'PDF parsed; all pages decoded; hash/size checked; cover and representative content/illustrations visually sampled. Full technical and Pi reader review pending.','file_validation':validation}
 acquired.append(item)
 audit['files']=[f for f in audit['files'] if f['path']!=s['path']]+[validation]
for cid,filename,title in [('LIB-125','index.html','Workshop lookup packet: task index'),('LIB-125','repair-record.html','Workshop repair and measurement record: blank printable worksheet'),('LIB-126','index.html','Radio operating packet: model manuals, antennas and message forms'),('LIB-126','operating-worksheet.html','Radio operating plan and test log: blank printable worksheet')]:
 p=f'content/library/manuals/{cid}/{filename}';b=Path(p).read_bytes()
 acquired.append({'catalog_id':cid,'title':title,'source_url':None,'source_kind':'Original apocalyPI task index / worksheet around cited acquired documents','original_path':p,'curated_path':None,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'media_type':'text/html','acquired_at':now,'selected':True,'offline_entrypoint':True,'image_inclusion':'not included','usage_terms':'Original apocalyPI synthesis and blank worksheet; linked publisher documents retain their terms','offline_verification':'Static HTML; no external runtime assets; local links checked separately; device and print-browser review pending'})
for f in acquired:
 existing=next((i for i in manifest['items'] if i['original_path']==f['original_path']),None)
 if existing:f['acquired_at']=existing['acquired_at']
 manifest['items']=[i for i in manifest['items'] if i['original_path']!=f['original_path']]+[f]
for cid in ['LIB-125','LIB-126']:
 docs=[f for f in acquired if f['catalog_id']==cid and f['media_type']=='application/pdf']
 status[cid]={'status':f'Acquired â€” {len(docs)} PDFs plus offline task index and blank worksheet; reader review pending','offline_index':f'content/library/manuals/{cid}/index.html','offline_index_label':'Open workshop task index' if cid=='LIB-125' else 'Open radio operating packet','report':'catalog/workshop-radio-acquisition-report.md','notes':'Core packet acquired. Copper handbook candidate inaccessible; product-specific Uponor guide acquired separately.' if cid=='LIB-125' else 'Four example radio models; front-panel references, antennas and original blank interactive ICS forms; local plan remains blank.'}
after={f['original_path']:(f['sha256'],f.get('selected')) for f in manifest['items'] if f['catalog_id'] not in ['LIB-125','LIB-126']}
if before!=after:raise RuntimeError('Unexpected alteration of pre-existing payload registrations')
write('content/metadata/manifest.json',manifest);write('content/metadata/acquisition-status.json',status);audit['checked_at']=now;write('content/metadata/file-audit.json',audit)

p=Path('catalog/materials.md');text=p.read_text(encoding='utf-8')
rows={'LIB-125':'| LIB-125 | Workshop lookup | [Illustrated workshop task packet](../content/library/manuals/LIB-125/index.html) | 8 PDFs: fasteners, metric/inch drill tables, seals, bearings/lubrication, belts, meters and Uponor PEX; task index and blank repair worksheet | Acquired â€” core packet; Copper handbook candidate inaccessible; reader review pending |','LIB-126':'| LIB-126 | Radio operation | [Radio operating packet](../content/library/manuals/LIB-126/index.html) | 13 PDFs: four example models, front-panel programming, antenna construction, IARU operating practice and interactive ICS forms; task index and blank plan/test worksheet | Acquired â€” example-model packet; local settings blank; reader review pending |'}
for cid,row in rows.items():
 if re.search(r'^\| '+cid+r' \|',text,re.M):text=re.sub(r'^\| '+cid+r' \|.*$',row,text,flags=re.M)
 else:text+='\n'+row+'\n'

selected=[f for f in manifest['items'] if f.get('selected')]
total=sum(f['bytes'] for f in selected);completed=sum(f['bytes'] for f in manifest['items'])
mapbytes=sum(f['bytes'] for f in selected if f['catalog_id'] in ['LIB-003','LIB-004','LIB-005'])
zimbytes=sum(f['bytes'] for f in selected if f['media_type']=='application/x-zim')
cells={'Manuals, textbooks, literature and offline web references':f'{(total-mapbytes-zimbytes)/1e9:.3f} GB','**Selected library payload**':f'**{total/1e9:.3f} GB**','**Library plus OS reservation**':f'**{total/1e9+6:.3f} GB**','**Remaining below ceiling after OS reservation**':f'**{42-total/1e9:.3f} GB**'}
lines=[]
for l in text.splitlines():
 c=l.split('|')
 if len(c)>2 and c[1].strip() in cells:c[2]=' '+cells[c[1].strip()]+' ';l='|'.join(c)
 lines.append(l)
p.write_text(re.sub(r'(\|[^\n]+\|\n)\n(?=\| LIB-12[56] \|)',r'\1','\n'.join(lines)+'\n'),encoding='utf-8')
profile=read('image/profiles/pi1b.json');profile['storage']['measured_selected_library_bytes']=total;write('image/profiles/pi1b.json',profile)
summary=read('content/metadata/remaining-acquisition-summary.json');summary.update(current_selected_bytes=total,current_completed_bytes=completed,current_updated_at=now,workshop_radio_acquisition={'pdfs':len(checks),'pages':qa['pages'],'new_registered_files':len(acquired),'selected_bytes':sum(f['bytes'] for f in acquired),'report':'catalog/workshop-radio-acquisition-report.md'})
write('content/metadata/remaining-acquisition-summary.json',summary)
report={'updated_at':now,'catalog_ids':['LIB-125','LIB-126'],'files':acquired,'download_results':stage['results'],'failed_candidates':[s for s in stage['results'] if s['key'] not in checks],'pdf_files':len(checks),'pdf_pages':qa['pages'],'packet_bytes':sum(f['bytes'] for f in acquired),'selected_library_bytes':total,'completed_bytes':completed,'preserved_existing_payload_registrations':True,'validation':'All downloaded PDF pages parsed and decoded; source/topic identity checked; covers and sampled contents/illustrations reviewed. No Pi or radio hardware testing.'}
write('content/metadata/workshop-radio-acquisition.json',report)

md=f'''# Workshop and radio acquisition

Updated November 25, 2026. Authorized scope is items 3 and 4 of the numbered chat reply: the workshop reference and radio operating packet. The separate water-system proposal in the longer review was not part of this pass. The user requested established example radio models without a specific operating area.

- **LIB-125:** eight original PDFs plus an offline task index and printable blank repair/measurement worksheet.
- **LIB-126:** thirteen original PDFs plus an offline operating index and printable blank channel-plan/test worksheet. Four model examples: Midland T71/T75, Yaesu FT-60R/E, Icom IC-2300H and Yaesu FT-891. Example documentation, not a claim of comparative sales ranking, ownership or tested interoperability.
- **Total:** {len(checks)} PDFs / {qa['pages']:,} pages; four generated HTML documents; {sum(f['bytes'] for f in acquired)/1e6:.2f} MB additional selected payload.
- Sources are publisher, manufacturer or government hosts. PDF signature, two-parser page count, SHA256, byte sizes and every page decode checked. Covers, tables and representative illustrations sampled. The five-page 1978 ARRL dipole article is scanned; its title and construction diagrams were verified visually. Original interactive fields in ICS forms were retained without modification.

[Workshop packet](../content/library/manuals/LIB-125/index.html) Â· [Radio packet](../content/library/manuals/LIB-126/index.html) Â· [Structured acquisition and provenance](../content/metadata/workshop-radio-acquisition.json) Â· [PDF verification](../content/metadata/workshop-radio-validation.json)

## Selected references

| Key | Packet | Acquired reference | Pages | Practical use |
| --- | --- | --- | ---: | --- |
'''
for s in stage['results']:
 if s['key'] not in checks:continue
 md+=f'| {s["key"]} | {s["id"]} | [{s["name"]}](../{s["path"]}) | {checks[s["key"]]["pages"]} | {s["topic"]} |\n'
md+='''
## Failed candidate and substitutions

The Copper Development Association *Copper Tube Handbook* did not yield a downloadable PDF: the main URL returned HTML, the development host failed, and the archive host returned HTTP 401. It is not registered or claimed acquired. The acquired fourth-edition November 2024 Uponor guide provides manufacturer-specific AquaPEX / ProPEX installation information; it is a separate selection, not an equivalent copper handbook. This is a documented unavailable candidate rather than an outstanding user obligation.

The original NASA archive URL returned HTML; its current NTRS API download succeeded. FEMA ICS 205 and 214 v3 links returned 404; the publisher now links v3.1 and those files were acquired. The newer Fluke China-hosted safety note returned 403; a publisher-hosted safety application note was acquired instead. The Icom America SharePoint link required sign-in; the public Icom Japan manufacturer download succeeded. Attempt results retain resolved URLs where available.

## Edition and operational limits

This is a mixed-date reference set: NASA fastener design 1990 with a 2008 erratum, SKF September 2011, Gates 2019, Parker 2021 and Uponor fourth edition November 2024. Model manuals, dates, actual equipment and application requirements must match. Generic torque or lubricant tables do not approve an assembly. The acquired Midland T71/T75 booklet describes an older GMRS/FRS variant even though its publisher support page is labeled FRS; retained as a version-labeled example. Historical licensing/channel tables are not treated as current authorization. Local channels and jurisdictions are blank rather than guessed.

The packet provides front-panel programming references, HF dipole and VHF/UHF ground-plane construction, message forms and field-operating references. Cloud services, videos, accessories and source-site links are online extras. No radio purchase, programming of a real device, site-specific antenna installation or on-air test was performed. No Pi reader or boot-image validation is claimed. Publisher notices and redistribution terms are retained; this collection has not been cleared for public distribution.

## Closed acquisition requests

The exact Thayer field guide and further manuals/applicability requests for Victoria GRN-101, Vissani MDCF7WH5, Massey Ferguson GC1725M, SINGER 4423 and Wonder Junior Deluxe+ were closed at user request. All related collected files, original hashes and inclusion choices were preserved; factual edition/provenance and model-scope limitations remain. [Decision record](../content/metadata/acquisition-decisions.json).
'''
md+=f'\n## Current capacity\n\nSelected library: **{total/1e9:.3f} GB**. With the provisional 6 GB OS/application reservation: **{total/1e9+6:.3f} GB**. Capacity is now controlled by the [SD architecture](../docs/sd-card-architecture.md): about 40 GB for protected library/ROMs and 8 GB for root, with filesystem overhead and separate margins. These totals use the current manifest; earlier snapshots remain historical. Actual assembled filesystem size and hardware performance remain untested.\n'
Path('catalog/workshop-radio-acquisition-report.md').write_text(md,encoding='utf-8')

p=Path('catalog/remaining-acquisition-report.md');t=p.read_text(encoding='utf-8')
table={'Selected library payload':total/1e9,'Library plus OS reservation':total/1e9+6,'Remaining below ceiling after OS reservation':42-total/1e9,'All registered completed files, including excluded sources':completed/1e9}
lines=[]
for l in t.splitlines():
 c=l.split('|')
 if len(c)>2 and c[1].strip() in table:c[2]=f' {table[c[1].strip()]:.3f} ';l='|'.join(c)
 lines.append(l)
t='\n'.join(lines)+'\n'
t=re.sub(r'leaves about [0-9.]+ GB below',f'leaves about {42-total/1e9:.3f} GB below',t)
if '## Workshop and radio additions' not in t:t+='\n## Workshop and radio additions\n\nThe workshop and radio proposals are now developed and acquired as LIB-125 and LIB-126. See the [source list, download outcomes and limitations](workshop-radio-acquisition-report.md), [workshop task index](../content/library/manuals/LIB-125/index.html) and [radio operating packet](../content/library/manuals/LIB-126/index.html). The radio proposal is priority 5 in the longer table above and item 4 in the chat reply; the well-water proposal remains a separate suggestion.\n'
t=t.replace('Suggestions below are proposals, not new catalog obligations or acquired files; LIB-065 remains removed.','Workshop and radio packets below have now been acquired as LIB-125 and LIB-126; the other suggestions remain proposals, not new catalog obligations. LIB-065 remains removed.')
p.write_text(t,encoding='utf-8')
print(json.dumps({'registered':len(acquired),'pdfs':len(checks),'pdf_pages':qa['pages'],'packet_bytes':report['packet_bytes'],'selected_library_bytes':total,'failed_candidates':len(report['failed_candidates'])},indent=2))
