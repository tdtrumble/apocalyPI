import fs from 'node:fs';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
const stage='content/metadata/retry-supplements.json';
const previous=fs.existsSync(stage)?JSON.parse(fs.readFileSync(stage)):{};
const records=previous.records||[],results=previous.results||{};
const requested=new Set(process.argv.slice(2));
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
function save(){fs.writeFileSync(stage,JSON.stringify({updated_at:new Date().toISOString(),records,results},null,2)+'\n');}
async function get(url){const r=await fetch(url,{signal:AbortSignal.timeout(45000)});if(!r.ok)throw Error('HTTP '+r.status);return r;}
async function acquire(id,urls,type='application/pdf'){
 const errors=[];
 for(const url of urls){try{
  const b=Buffer.from(await(await get(url)).arrayBuffer());
  if(type==='application/pdf'&&(!b.subarray(0,5).equals(Buffer.from('%PDF-'))||!b.subarray(-2048).includes(Buffer.from('%%EOF'))))throw Error('Not a complete PDF');
  if(type==='application/epub+zip'&&(!b.subarray(0,2).equals(Buffer.from('PK'))||!b.includes(Buffer.from('application/epub+zip'))||!b.includes(Buffer.from('container.xml'))))throw Error('Not an EPUB');
  const folder=`content/source/${type==='application/epub+zip'?'books':'manuals'}/${id}`;fs.mkdirSync(folder,{recursive:true});
  const parts=new URL(url).pathname.split('/');let name=decodeURIComponent(parts.at(-1)).replace(/[^a-zA-Z0-9._-]/g,'_');if(name==='download')name=parts.at(-2);if(type==='application/pdf'&&!name.endsWith('.pdf'))name+='.pdf';const file=folder+'/'+name;
  fs.writeFileSync(file,b);records.push({catalog_id:id,title:id+' alternate-source reference',source_url:url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:b.length,sha256:hash(b),media_type:type,selected:true,usage_terms:'Preserve source attribution; review redistribution terms',offline_verification:'Signature and structural end marker checked; content review pending',image_inclusion:'not included'});
  results[id]={status:'Acquired — alternate source; content inspection pending',attempted_at:new Date().toISOString(),errors};save();console.log(id+' acquired '+file);return;
 }catch(e){errors.push(url+': '+e.message);}}
 results[id]={status:'Manual sourcing — alternate links failed',attempted_at:new Date().toISOString(),errors};save();console.log(id+' alternate links failed');
}
const tasks=[
 ['LIB-020',['https://iris.who.int/server/api/core/bitstreams/e7e129fb-b306-496d-84a5-67bb70abc130/content','https://www.who.int/docs/default-source/mental-health/9789241548205-eng.pdf','https://iris.who.int/bitstream/handle/10665/44615/9789241548205_eng.pdf?sequence=1']],
 ['LIB-027',['https://emergency.unhcr.org/sites/default/files/2024-01/Sphere-Handbook-2018-EN.pdf','https://spherestandards.org/wp-content/uploads/Sphere-Handbook-2018-EN.pdf']],
 ['LIB-041',['https://www.poison.org/-/media/files/poisonorg/public-ed-materials/pdfs/toxic-and-non-toxic-plants.pdf?download=1']],
 ['LIB-047',['https://www.canr.msu.edu/mi_fresh/uploads/files/HNI356_Dehydrating_AA.pdf']],
 ['LIB-050',['https://www.ifrc.org/sites/default/files/2021-08/305400-Shelter_safety_handbook-EN-LR.pdf']],
 ['LIB-051',['https://www.govinfo.gov/content/pkg/GOVPUB-A13-PURL-gpo158673/pdf/GOVPUB-A13-PURL-gpo158673.pdf','https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr282/fpl_gtr282.pdf']],
 ['LIB-056',['https://gutenberg.pglaf.org/2/1/5/3/21534/21534-h/21534-h.htm.epub','https://www.gutenberg.org/ebooks/21534.epub.images','https://gutenberg.pglaf.org/2/1/5/3/21534/21534-0.zip'],'application/epub+zip'],
 ['LIB-070',['https://www.gutenberg.org/ebooks/14640.epub.images'],'application/epub+zip'],
 ['LIB-062',['https://sentry.rmu.edu/SentryHTML/pdf/rotc_fm3_25.26.pdf','https://www.presby.edu/doc/military/FM3-25-26.pdf','https://irp.fas.org/doddir/army/fm3-25-26.pdf?download=1']]
];
const queue=tasks.filter(t=>(!requested.size||requested.has(t[0]))&&!records.some(r=>r.catalog_id===t[0]));await Promise.all(Array.from({length:3},async()=>{while(queue.length)await acquire(...queue.shift());}));
// Resolve exact missing Hesperian back-matter link and Practical Action energy PDFs.
for(const [id,url,pattern] of [['LIB-014','https://languages.hesperian.org/pages/en/pdf.html',/en_midw_2026.*bm.*\.pdf/i],['LIB-057','https://practicalaction.org/schools/technical-briefs-energy/',/bitstreams\/.*\/download/i]]){
 if(requested.size&&!requested.has(id))continue;
 try{const html=await(await get(url)).text();const links=[...html.matchAll(/href=["']([^"']+)["']/gi)].map(m=>new URL(m[1].replaceAll('&amp;','&'),url).href).filter(u=>pattern.test(u));if(!links.length)throw Error('No matching download exposed');
 for(const link of [...new Set(links)].slice(0,20))await acquire(id,[link]);
 if(id==='LIB-014')results[id]={...results[id],status:'Partial — back matter retry recorded; confirm complete chapter set'};
 }catch(e){results[id]={status:'Manual sourcing — '+e.message,attempted_at:new Date().toISOString(),errors:[e.message]};}save();
}
// Gutenberg provides the same public-domain texts through its official mirror.
for(const [id,num] of [['LIB-056','21534'],['LIB-070','14640']])if((!requested.size||requested.has(id))&&!records.some(r=>r.catalog_id===id)){
 const url=`https://gutenberg.pglaf.org/${num.slice(0,-1).split('').join('/')}/${num}/${num}-0.txt`;
 try{const b=Buffer.from(await(await get(url)).arrayBuffer());if(!b.includes(Buffer.from('PROJECT GUTENBERG'))||!b.includes(Buffer.from('END OF THE PROJECT GUTENBERG')))throw Error('Incomplete Gutenberg text');const folder=`content/source/books/${id}`;fs.mkdirSync(folder,{recursive:true});const file=folder+'/'+num+'-0.txt';fs.writeFileSync(file,b);records.push({catalog_id:id,title:id+' Project Gutenberg text',source_url:url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:b.length,sha256:hash(b),media_type:'text/plain',selected:true,usage_terms:'Retain Project Gutenberg notice',offline_verification:'Gutenberg start/end checked; content review pending',image_inclusion:'not included'});results[id]={status:'Acquired — complete text; illustrated edition pending review',attempted_at:new Date().toISOString(),errors:[]};}catch(e){results[id]={...results[id],text_retry_error:e.message};}save();
}
console.log('Supplemental pass complete; merge after Kiwix writer finishes.');
