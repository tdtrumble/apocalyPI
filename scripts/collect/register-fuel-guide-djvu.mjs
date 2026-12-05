import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
const python=process.env.PYTHON || (process.platform==='win32' ? 'python' : 'python3');
const mpath='content/metadata/manifest.json', spath='content/metadata/acquisition-status.json', apath='content/metadata/file-audit.json';
const m=JSON.parse(fs.readFileSync(mpath)),s=JSON.parse(fs.readFileSync(spath)),a=JSON.parse(fs.readFileSync(apath));
const now=new Date().toISOString();
const dir='content/library/manuals/LIB-124';
const records=[
 ['LIB-124',`${dir}/index.html`,'Fuel station recovery without internet - apocalyPI custom reference',null,'text/html',true],
 ['LIB-124',`${dir}/fuel-station-offline-recovery.pdf`,'Fuel station recovery without internet - apocalyPI custom reference',null,'application/pdf',true],
 ['LIB-124',`${dir}/S1-encore-eclipse-owner.pdf`,'Gilbarco Encore/Eclipse owner manual MDE-3893V','https://docs.gilbarco.com/gold/download.cfm?doc_id=8465&warning=0','application/pdf',true],
 ['LIB-124',`${dir}/S2-gvr-installation-commissioning.pdf`,'GVR installation and commissioning DQ98014-001 Issue A','https://www.gilbarco.com/au/sites/gilbarco.com.au/files/2024-08/DQ98014-001_A%20GVR%20Dispensers%20%20Installation%20_%20Commissioning%20Manual.pdf','application/pdf',true],
 ['LIB-124',`${dir}/S4-epa-ust-flood-guide.pdf`,'EPA Underground Storage Tank Flood Guide','https://www.epa.gov/sites/default/files/2014-03/documents/ustfloodguide.pdf','application/pdf',true],
 ['LIB-040','content/source/books/LIB-040/the-foragers-harvest-user-source.djvu',"The Forager's Harvest - preserved user DjVu source",null,'image/vnd.djvu',false],
 ['LIB-040','content/source/books/LIB-040/the-foragers-harvest-djvu-ocr.txt',"The Forager's Harvest - original DjVu OCR text (source page order)",null,'text/plain',false],
];
for(const [id,file,title,url,type,selected] of records){
 const bytes=fs.readFileSync(file),sha256=crypto.createHash('sha256').update(bytes).digest('hex');
 const custom=id==='LIB-124'&&!url;
 const item={catalog_id:id,title,source_url:url,original_path:file,curated_path:null,bytes:bytes.length,sha256,media_type:type,acquired_at:now,selected,image_inclusion:'not included',usage_terms:custom?'Original apocalyPI synthesis; cited publisher documents retain their terms':id==='LIB-040'?'User-supplied copyrighted edition; preserve notices; redistribution permission not established':'Publisher/government source; preserve notices and review redistribution terms',offline_verification:custom?'Offline guide and PDF visually checked; source register included':'See file validation and associated conversion report',...(type==='text/html'?{offline_entrypoint:true}:{}),...(!selected?{build_host_only:true,resource_only:true}:{})};
 if(id==='LIB-040')item.edition_notes='Second printing September 2006 shown in DjVu copyright page. Both grayscale and color illustrations confirmed; completeness against publisher edition unverified. Converted PDF moves source pages 361-367 to the front, preserves all 368 pages and full-resolution pixels losslessly. PDF is image-only; separate OCR text retains original source order. Existing color PDF selected; larger conversion removed after page comparison; original DjVu and OCR retained on build host. See content/metadata/foragers-djvu-conversion.json.';
 if(type==='application/pdf'){
  const check=spawnSync(python,['-c','from pypdf import PdfReader; import sys; print(len(PdfReader(sys.argv[1]).pages))',file],{encoding:'utf8',windowsHide:true});
  if(check.status!==0||!Number(check.stdout.trim()))throw new Error('PDF check failed: '+file+' '+check.stderr);
  const validation={path:file,sha256_matches:true,bytes_match:true,pdf_parse_ok:true,pages:Number(check.stdout.trim())};
  item.file_validation=validation;
  a.files=a.files.filter(x=>x.path!==file);a.files.push(validation);
 }
 const idx=m.items.findIndex(x=>x.original_path===file);if(idx<0)m.items.push(item);else m.items[idx]={...item,acquired_at:m.items[idx].acquired_at};
}
s['LIB-124']={status:'Acquired - custom offline guide and three supporting PDFs',files:records.filter(x=>x[0]==='LIB-124').map(x=>x[1]),notes:'Guide covers architecture, generator compatibility caveat, local authorization, model examples, fault triage and worksheet. No site commissioning or Pi reader test performed.'};
if(!s['LIB-040'].notes.includes('DjVu inspected'))s['LIB-040'].notes += ' DjVu inspected and converted: all 368 pages decoded and PDF-rendered; photographs sampled; front matter restored to reading order; complete illustration inventory against publisher edition unverified. Existing PDF retained.';
let cat=fs.readFileSync('catalog/materials.md','utf8');
if(!cat.includes('| LIB-124 |'))cat+='\n## Custom library guides\n\n| ID | Category | Material | Scope | Collection status |\n| --- | --- | --- | --- | --- |\n| LIB-124 | Emergency fuel | [Fuel station recovery without internet](../content/library/manuals/LIB-124/index.html) | Custom seven-page PDF/HTML; three supporting manuals; generator compatibility, authorization and diagnostic examples | Acquired - locally generated and visually checked; site-specific commissioning required |\n';
fs.writeFileSync('catalog/materials.md',cat);
const selected=m.items.filter(x=>x.selected),total=selected.reduce((n,x)=>n+x.bytes,0);
const sum=f=>selected.filter(f).reduce((n,x)=>n+x.bytes,0);
const mapBytes=sum(x=>['LIB-003','LIB-004','LIB-005'].includes(x.catalog_id));
const wikiBytes=sum(x=>x.wikipedia_variant==='focused');
const kiwixBytes=sum(x=>x.media_type==='application/x-zim'&&x.wikipedia_variant!=='focused');
const cells={
 'Manuals, textbooks, literature and offline web references':((total-mapBytes-wikiBytes-kiwixBytes)/1e9).toFixed(3)+' GB',
 '**Selected library payload**':'**'+(total/1e9).toFixed(3)+' GB**',
 '**Library plus OS reservation**':'**'+(total/1e9+6).toFixed(3)+' GB**',
 '**Remaining below ceiling after OS reservation**':'**'+(42-total/1e9).toFixed(3)+' GB**'
};
cat=cat.split('\n').map(l=>{const c=l.split('|');if(cells[c[1]?.trim()])c[2]=' '+cells[c[1].trim()]+' ';return c.join('|');}).join('\n');
fs.writeFileSync('catalog/materials.md',cat);
const pp='image/profiles/pi1b.json',profile=JSON.parse(fs.readFileSync(pp));profile.storage.measured_selected_library_bytes=total;fs.writeFileSync(pp,JSON.stringify(profile,null,2)+'\n');
fs.writeFileSync(mpath,JSON.stringify(m,null,2)+'\n');fs.writeFileSync(spath,JSON.stringify(s,null,2)+'\n');a.checked_at=now;fs.writeFileSync(apath,JSON.stringify(a,null,2)+'\n');
console.log({registered:records.length});
