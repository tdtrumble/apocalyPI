"""Validate and register this acquisition pass; run after all stage writers finish."""
from pathlib import Path
import sys,json,hashlib,re,urllib.parse
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'build/tools/python'))
from pypdf import PdfReader
from bs4 import BeautifulSoup
def load(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,j):(ROOT/p).write_text(json.dumps(j,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
manifest=load('content/metadata/manifest.json');states=load('content/metadata/acquisition-status.json')
before=sum(r['bytes']for r in manifest['items']if r.get('selected'))
web=load('content/metadata/completed-web-references.json')
webids={id for id,r in web['results'].items()if r['pages']>0 and not r['errors']}
stages=[load('content/metadata/'+name)for name in ['americas-map-acquisition.json','remaining-public.json','completed-web-references.json','americas-terrain.json','map-gap-sources.json']]
assert not stages[0]['errors'] and len(stages[0]['records'])==40
assert not stages[4]['errors'],'Unresolved map gap source errors'
new=[];pdfs=[];bad_links=[];checked_links=0
for stage in stages:
 for item in stage['records']:
  if item['catalog_id']=='LIB-047'and item['media_type']=='text/html':continue # Failed UAF web capture; full PDF is used.
  if 'complete-reference/'in item['original_path']and item['catalog_id']not in webids:raise RuntimeError('Unresolved web capture: '+item['catalog_id'])
  file=ROOT/item['original_path'];b=file.read_bytes()
  assert len(b)==item['bytes']and hashlib.sha256(b).hexdigest()==item['sha256'],item['original_path']
  if item['media_type']=='application/pdf':
   reader=PdfReader(file);assert len(reader.pages)>0
   item['offline_verification']=f'PDF parser opened {len(reader.pages)} pages; SHA256 and byte size verified; Pi reader test pending'
   item['file_validation']={'path':item['original_path'],'sha256_matches':True,'bytes_match':True,'pdf_parse_ok':True,'pages':len(reader.pages)}
   pdfs.append({'path':item['original_path'],'pages':len(reader.pages)})
  if 'complete-reference/'in item['original_path']:
   item['offline_entrypoint']=file.name=='index.html';item['resource_only']=file.name!='index.html'
  if item['catalog_id']=='LIB-004':item['offline_verification']='Raster decoded, visual preview checked, coordinates retained and SHA256 verified; continental overview only'
  if item['media_type']=='text/html':
   soup=BeautifulSoup(b,'lxml')
   for tag,attr in [('a','href'),('img','src'),('link','href')]:
    for n in soup.find_all(tag,attrs={attr:True}):
     url=urllib.parse.urlsplit(n[attr])
     if url.scheme or url.netloc or not url.path:continue
     checked_links+=1
     if not(file.parent/urllib.parse.unquote(url.path)).is_file():bad_links.append({'file':item['original_path'],'url':n[attr]})
  new.append(item)
assert not bad_links,bad_links[:10]
# Preserve previous partial captures as build-host sources; select the completed versions.
newpaths={i['original_path']for i in new}
for item in manifest['items']:
 if item['catalog_id']in webids and item['original_path']not in newpaths:
  item['build_host_only']=True;item['selected']=False;item['selection_exclusion_reason']='Superseded by complete bounded offline capture; original retained'
by_path={i['original_path']:i for i in manifest['items']}
added=sum(i['original_path']not in by_path for i in new)
for item in new:by_path[item['original_path']]=item
manifest['items']=list(by_path.values())
for id in webids:
 r=web['results'][id];states[id]={'status':f'Acquired â€” {r["pages"]} complete reference pages and {r["images"]} publisher images; local links checked; device review pending','source_url':r['source'],'offline_index':r['index'],'capture_report':'content/metadata/completed-web-references.json'}
states['LIB-002']={'status':'Acquired â€” raw Panama, Guyana and French Guiana gap inputs verified; build host only; viewer conversion pending','details':'Primary ready-to-use coverage is LIB-003. Avoid duplicate raw continental downloads. Raw inputs do not yet extend Navit viewer coverage.','report':'content/metadata/map-gap-sources.json'}
states['LIB-003']={'status':'Acquired â€” 91 Americas regional maps selected; 40 new maps passed ZIP CRC checks; Hawaii excluded; reader test pending','report':'content/metadata/americas-map-acquisition.json','coverage_gaps':['Panama','Guyana','French Guiana','Some smaller Caribbean and surrounding islands; check per-region coverage']}
states['LIB-004']={'status':'Acquired â€” 8.23 MB Americas relief overview; detailed topo sheets and western Aleutians inset pending','offline_index':'content/library/maps/topographic/LIB-004-overview/index.html','report':'content/metadata/americas-terrain.json'}
states['LIB-005']={'status':'Acquired â€” 50 official public highway-map PDFs covering 49 U.S. states and Puerto Rico; map vintages vary; broader PDF backups pending','report':'content/metadata/remaining-public.json'}
states['LIB-041']={'status':'Acquired â€” UC ANR plant-safety PDF replacement; original NCPC download unavailable','report':'content/metadata/remaining-public.json'}
states['LIB-047']={'status':'Acquired â€” UAF drying manual PDF replacement; original MSU download blocked by publisher challenge','report':'content/metadata/remaining-public.json'}
# Verify all clinical chapters and back-reference sections listed by the publisher.
source=BeautifulSoup((ROOT/'build/hesperian-discovery').read_bytes(),'lxml')
core={a['href']for a in source.select('a[href]')if'en_midw_2026/'in a['href']and a['href'].endswith('.pdf')and not a['href'].endswith('_bm.pdf')}
present={i['source_url']for i in manifest['items']if i['catalog_id']=='LIB-014'and(ROOT/i['original_path']).is_file()}
assert len(core)==31 and core<=present
states['LIB-014']={'status':'Acquired â€” all 31 core publisher PDFs; unavailable Other resources from Hesperian advertisement omitted','publisher_index':'https://languages.hesperian.org/pages/en/pdf.html','omitted_noncontent':{'url':'https://hesperian.org/wp-content/uploads/pdf/en_midw_2026/en_midw_2026_bm.pdf','label':'Other resources from Hesperian','reason':'Publisher HTTP 404; promotional resource listing, not a clinical chapter'}}
save('content/metadata/manifest.json',manifest);save('content/metadata/acquisition-status.json',states)
audit=load('content/metadata/file-audit.json');audits={r['path']:r for r in audit['files']}
for r in new:
 if r.get('file_validation'):audits[r['original_path']]=r['file_validation']
audit['files']=list(audits.values());save('content/metadata/file-audit.json',audit)
summary={'pass_date':'2026-11-25','new_registered_files':added,'new_staged_bytes':sum(i['bytes']for i in new),'selected_bytes_before':before,'selected_bytes_after':sum(i['bytes']for i in manifest['items']if i.get('selected')),'new_nav_it_maps':40,'selected_nav_it_maps':91,'road_map_pdfs':50,'new_pdf_files_verified':len(pdfs),'new_pdf_pages_verified':sum(r['pages']for r in pdfs),'local_links_checked':checked_links,'broken_local_links':bad_links,'complete_web_references':{k:{'pages':v['pages'],'images':v['images']}for k,v in web['results'].items()if k in webids},'raw_gap_sources':'build host only; viewer conversion pending','unavailable_or_user_dependent':['LIB-028: purchased/exportable edition','LIB-039: purchased/exportable edition','LIB-040: purchased/exportable edition','LIB-060: purchased/exportable edition','LIB-071: purchased/exportable edition','LIB-061: exact equipment models needed'],'coverage_limits':{'navigation':'All 91 in-scope map files available in publisher release collected; Panama/Guyana/French Guiana have raw inputs only. Smaller islands require coverage review.','terrain':'Continental relief overview collected; detailed local topo and western Aleutians inset not acquired.','road_pdfs':'U.S./Puerto Rico federal highway-map backups collected; other Americas countries and county-level PDF backups not acquired.'}}
save('content/metadata/remaining-acquisition-summary.json',summary)
catalog=ROOT/'catalog/materials.md';text=catalog.read_text(encoding='utf8')
text=text.replace('[National Capital Poison Center plant guide](https://www.poison.org/-/media/files/poisonorg/public-ed-materials/pdfs/toxic-and-non-toxic-plants.pdf)','[UC ANR Safe and Poisonous Garden Plants](https://ucanr.edu/sites/default/files/2022-02/363609.pdf) (replacement for unavailable NCPC PDF)')
text=text.replace('[MSU Basics of Dehydrating Produce](https://msu-prod.dotcmscloud.com/mi_fresh/uploads/files/HNI356_Dehydrating_AA.pdf)','[UAF Drying Fruits and Vegetables](https://www.uaf.edu/ces/publications/database/food/files/pdfs/FNH-00745_Drying-Fruit-Vegetable-08-02-24.pdf) (replacement for unavailable MSU PDF)')
text=text.replace('[USGS topoView](https://www.usgs.gov/tools/topoview)','[Americas terrain overview](../content/library/maps/topographic/LIB-004-overview/index.html); [USGS topoView](https://www.usgs.gov/tools/topoview) for future local sheets')
text=text.replace('[Official highway and county road maps through state transportation departments](https://www.fhwa.dot.gov/about/webstate.cfm)','[Official public STRAHNET highway maps](https://www.army.mil/artrans/); regional/county DOT backups pending')
text=text.replace('The current selected maps cover U.S. states, D.C. and Puerto Rico, excluding Hawaii; Canada, Mexico and the remaining Americas are not yet acquired.','The current selection contains 91 ready-to-use Navit maps from the approved Americas region, including Canada, Mexico, Central America, the Caribbean, South America and Greenland where supplied by the publisher. Panama, Guyana and French Guiana have verified raw gap inputs awaiting viewer conversion; smaller islands still require coverage review. Hawaii remains excluded.')
text=text.replace('USGS topoView supplies a U.S. subset; broader terrain and road-PDF sources still need selection within the approved boundary.','A Natural Earth continental terrain overview is acquired. Detailed local topographic sheets remain to be selected; USGS topoView supplies a U.S. subset. Fifty official public highway PDFs cover 49 U.S. states and Puerto Rico; broader country/county PDF backups remain pending.')
selected=[i for i in manifest['items']if i.get('selected')]
maps=sum(i['bytes']for i in selected if i['catalog_id']in['LIB-003','LIB-004','LIB-005'])
wiki=sum(i['bytes']for i in selected if i.get('wikipedia_variant')=='focused')
kiwix=sum(i['bytes']for i in selected if i['media_type']=='application/x-zim'and i.get('wikipedia_variant')!='focused')
docs=sum(i['bytes']for i in selected)-maps-wiki-kiwix
start=text.index('| Component |');end=text.index('\nThese are ',start)
table='| Component | Measured content / reservation |\n| --- | ---: |\n'+f'| OS, applications and indexes (reservation; not yet acquired as an image) | 6 GB |\n| Prepared navigation maps and selected terrain/road backups | {maps/1e9:.3f} GB |\n| Manuals, textbooks, literature and offline web references | {docs/1e9:.3f} GB |\n| Additional Kiwix collections LIB-112 through LIB-123 | {kiwix/1e9:.3f} GB |\n| Focused Wikipedia selection | {wiki/1e9:.3f} GB |\n| **Selected library payload** | **{sum(i["bytes"]for i in selected)/1e9:.3f} GB** |\n| **Library plus OS reservation** | **{sum(i["bytes"]for i in selected)/1e9+6:.3f} GB** |\n| **Protected library/ROM partition, before ext4 overhead** | **40 GB** |\n| **Root OS/application partition, before ext4 overhead** | **8 GB** |\n'
text=text[:start]+table+text[end:]
text=text.replace('Provisional allowances below use decimal GB.','Measured selected files and the provisional OS reservation below use decimal GB. The partition-specific SD architecture controls future additions.')
text=text.replace('These are budget caps, not measured final sizes or a guaranteed fit.','These are measured selected files plus a provisional OS reservation, not a measured assembled image or a guaranteed fit. The former 12 GB map allowance is superseded by the expanded Americas selection; the partition-specific SD architecture now controls capacity.')
text=re.sub(r'The current 52 Navit source maps total about 10\.15 GB; 51 maps totaling 10\.12 GB are selected within the Americas boundary, with Hawaii retained only on the build host\.',f'There are 91 selected Navit maps totaling {sum(i["bytes"]for i in selected if i["catalog_id"]=="LIB-003")/1e9:.3f} GB; Hawaii remains on the build host only.',text)
catalog.write_text(text,encoding='utf8')
profile=load('image/profiles/pi1b.json');profile['storage']['measured_selected_library_bytes']=sum(i['bytes']for i in selected);profile['storage']['os_and_applications_reservation_gb_decimal']=6;profile['storage']['status']='Measured selected content recorded; old 12 GB map component allowance superseded by Americas expansion. Partition-specific storage architecture applies; assembled image and Pi tests pending.'
profile['content']['map_coverage']='91 viewer-ready Americas regional maps; terrain overview and 50 U.S./Puerto Rico highway PDFs; raw Panama/Guyana/French Guiana gap inputs on build host; detailed topo and smaller-island coverage pending'
save('image/profiles/pi1b.json',profile)
print(json.dumps(summary,indent=2),flush=True)
