import fs from 'node:fs';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
// Run only after the Kiwix and supplemental download processes finish.
const mp='content/metadata/manifest.json',sp='content/metadata/acquisition-status.json';
const m=JSON.parse(fs.readFileSync(mp)),s=JSON.parse(fs.readFileSync(sp)),catalog=fs.readFileSync('catalog/materials.md','utf8');
const staged=['content/metadata/retry-supplements.json','content/metadata/capture-retry.json'];
let added=0;
for(const file of staged){if(!fs.existsSync(file))continue;const d=JSON.parse(fs.readFileSync(file));
 for(const item of d.records){
  // The WHO endpoint has no filename; give its PDF a useful extension.
  if(item.catalog_id==='LIB-020'&&item.original_path.endsWith('/content')){const dest=item.original_path+'.pdf';if(fs.existsSync(item.original_path))fs.renameSync(item.original_path,dest);item.original_path=dest;}
  const b=fs.readFileSync(item.original_path);
  if(b.length!==item.bytes||crypto.createHash('sha256').update(b).digest('hex')!==item.sha256)throw Error('Staged checksum mismatch: '+item.original_path);
  const row=catalog.split('\n').find(l=>l.startsWith('| '+item.catalog_id+' |'));
  if(row)item.title=row.split('|')[3].trim().replace(/\[([^\]]+)\]\([^)]+\)/g,'$1');
  const index=m.items.findIndex(x=>x.original_path===item.original_path);
  if(index>=0)m.items[index]=item;else{m.items.push(item);added++;}
 }
 for(const [id,result] of Object.entries(d.results)){
  if(id==='LIB-014'){s[id]={...s[id],attempted_at:result.attempted_at,errors:[...new Set([...(s[id]?.errors||[]),...(result.errors||[])])]};continue;}
  s[id]=result;
 }
}
// Refresh the six explicitly retried source HTML records after collection rewrote them.
for(const item of m.items.filter(x=>x.original_path.endsWith('/source-page.html'))){const b=fs.readFileSync(item.original_path);item.bytes=b.length;item.sha256=crypto.createHash('sha256').update(b).digest('hex');}
const wiki=m.items.find(x=>x.catalog_id==='LIB-001');if(!wiki||fs.statSync(wiki.original_path).size!==52690706555)throw Error('Original Wikipedia file missing or size changed');wiki.selected=false;
fs.writeFileSync(mp,JSON.stringify(m,null,2)+'\n');fs.writeFileSync(sp,JSON.stringify(s,null,2)+'\n');
const profilePath='image/profiles/pi1b.json',profile=JSON.parse(fs.readFileSync(profilePath));profile.content.additional_kiwix_acquisition='authorized; see acquisition-status.json for results';fs.writeFileSync(profilePath,JSON.stringify(profile,null,2)+'\n');
for(const script of ['audit.mjs','organize.mjs']){const r=spawnSync(process.execPath,['scripts/collect/'+script],{stdio:'inherit',windowsHide:true});if(r.status!==0)throw Error(script+' failed');}
const fresh=JSON.parse(fs.readFileSync(mp)),newKiwix=fresh.items.filter(x=>Number(x.catalog_id.slice(4))>=112);
const kiwixBytes=newKiwix.reduce((n,x)=>n+x.bytes,0),kiwixBudget=Math.max(12,Math.ceil(kiwixBytes/1e9));
let catalogText=fs.readFileSync('catalog/materials.md','utf8');
catalogText=catalogText.split('\n').map(line=>{const id=line.match(/^\| (LIB-\d+) \|/)?.[1],item=newKiwix.find(x=>x.catalog_id===id);if(!item)return line;const cells=line.split('|');cells[4]=' '+(item.bytes>=1e9?(item.bytes/1e9).toFixed(2)+' GB':(item.bytes/1e6).toFixed(1)+' MB')+' ';return cells.join('|');}).join('\n');
catalogText=catalogText.replace('| Approximate archive size |','| Acquired archive size |').replace('| PDF/EPUB manuals, textbooks and literature | 8 GB |',`| PDF/EPUB manuals, textbooks and literature | ${20-kiwixBudget} GB |`).replace('| Additional Kiwix collections LIB-112 through LIB-123 | 12 GB |',`| Additional Kiwix collections LIB-112 through LIB-123 | ${kiwixBudget} GB |`);
catalogText=catalogText.replace('MedlinePlus and Ready.gov final sizes will be recorded after download.','Measured completed archive sizes are recorded below.').replace('Confirm MedlinePlus and Ready.gov sizes and reconcile all requested archives against the 12 GB allowance before acquisition.','Reconcile future archive updates against the Kiwix allowance; collection on the build host does not guarantee inclusion in the final image.');
fs.writeFileSync('catalog/materials.md',catalogText);
profile.storage.additional_kiwix_budget_gb_decimal=kiwixBudget;profile.storage.documents_budget_gb_decimal=20-kiwixBudget;fs.writeFileSync(profilePath,JSON.stringify(profile,null,2)+'\n');
const report={completed_at:new Date().toISOString(),new_staged_records:added,kiwix_archives:newKiwix.length,kiwix_bytes:newKiwix.reduce((n,x)=>n+x.bytes,0),selected_bytes:fresh.items.filter(x=>x.selected).reduce((n,x)=>n+x.bytes,0),wikipedia_original_bytes:fs.statSync(wiki.original_path).size,wikipedia_pruned:false,topic_review:'catalog/wikipedia-topics-review.md'};
fs.writeFileSync('content/metadata/retry-pass-summary.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));
