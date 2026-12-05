import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import {spawnSync} from 'node:child_process';

const root = process.cwd();
const catalogPath = path.join(root, 'catalog/materials.md');
const manifestPath = path.join(root, 'content/metadata/manifest.json');
const reportPath = path.join(root, 'content/metadata/acquisition-status.json');
const rows = fs.readFileSync(catalogPath, 'utf8').split(/\r?\n/).filter(l => /^\| LIB-/.test(l)).map(l => {
  const c = l.split('|').slice(1,-1).map(s=>s.trim());
  return { id:c[0], category:c[1], label:c[2], access:c[3], url:c[2].match(/\]\((https?:[^)]+)\)/)?.[1] };
});
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const results = fs.existsSync(reportPath) ? JSON.parse(fs.readFileSync(reportPath,'utf8')) : {};
const only = new Set(process.argv.slice(2));
const overrides = {
 'LIB-010':['https://www.weather.gov/media/bis/Weather_Spotter_Field_Guide.pdf'],
 'LIB-017':['https://hlh.who.int/docs/librariesprovider4/clinical-care/who-icrc-basic-emergency-care.pdf'],
 'LIB-020':['https://iris.who.int/bitstream/handle/10665/44615/9789241548205_eng.pdf'],
 'LIB-024':['https://www.eawag.ch/fileadmin/Domain1/Abteilungen/sandec/schwerpunkte/sesp/CLUES/Compendium_2nd_pdfs/Compendium_2nd_Ed_Lowres_1p.pdf'],
 'LIB-027':['https://spherestandards.org/wp-content/uploads/Sphere-Handbook-2018-EN.pdf'],
 'LIB-032':['https://www.sare.org/wp-content/uploads/Managing-Cover-Crops-Profitably.pdf'],
 'LIB-031':['https://www.sare.org/wp-content/uploads/Building-Soils-for-Better-Crops.pdf'],
 'LIB-046':['INTRO_HomeCanrev0715.pdf',...Array.from({length:7},(_,i)=>`GUIDE0${i+1}_HomeCan_rev0715.pdf`)].map(n=>'https://nchfp.uga.edu/papers/guide/'+n),
 'LIB-053':['https://www.fs.usda.gov/t-d/pubs/pdfpubs/pdf77712508/pdf77712508dpi72.pdf'],
 'LIB-054':['https://www.govinfo.gov/content/pkg/GOVPUB-W-3ceba03bcf8294abb336ca2b2f1a1385/pdf/GOVPUB-W-3ceba03bcf8294abb336ca2b2f1a1385.pdf'],
 'LIB-056':['https://www.gutenberg.org/ebooks/21534.epub3.images'],
 'LIB-070':['https://www.gutenberg.org/ebooks/14640.epub3.images'],
 'LIB-059':[['DC','DC'],['AC','AC'],['Semi','SEMI'],['Digital','DIGI'],['Ref','REF'],['Exper','EXP']].map(([dir,n])=>`https://www.ibiblio.org/kuphaldt/electricCircuits/${dir}/${n}.pdf`),
 'LIB-066':['https://assets.openstax.org/oscms-prodcms/media/documents/Prealgebra2e-WEB_0qbw93r.pdf'],
 'LIB-067':['https://assets.openstax.org/oscms-prodcms/media/documents/ConceptsBiology-OP_Jyx0DT8.pdf'],
 'LIB-068':['https://assets.openstax.org/oscms-prodcms/media/documents/Chemistry2e-WEB.pdf']
};
const hesperian = {'LIB-012':'Where There Is No Doctor','LIB-013':'Where There Is No Dentist','LIB-014':'A Book for Midwives','LIB-015':'Where Women Have No Doctor','LIB-016':'Disabled Village Children','LIB-026':'A Community Guide to Environmental Health'};
const bookIds = new Set(['LIB-028','LIB-039','LIB-040','LIB-056','LIB-060','LIB-066','LIB-067','LIB-068','LIB-069','LIB-070','LIB-071']);
function folder(row) {return row.id==='LIB-001'?'wikipedia':row.id==='LIB-002'?'maps/osm':row.id==='LIB-003'?'maps/navit':row.id==='LIB-004'?'maps/topographic':row.id==='LIB-005'?'maps/road-atlases':bookIds.has(row.id)?'books':'manuals';}
function save() {
 fs.writeFileSync(manifestPath,JSON.stringify(manifest,null,2)+'\n');
 fs.writeFileSync(reportPath,JSON.stringify(results,null,2)+'\n');
 let md=fs.readFileSync(catalogPath,'utf8').replace('All rows are still awaiting acquisition; no row currently means that a file has been downloaded, checked, or included in an image.','Collection status below records actual acquisition attempts. Acquired files have format checks and SHA256 hashes; semantic completeness and device testing remain separate. No material is included in a built image yet.');
 md=md.split(/\r?\n/).map(l=>{const id=l.match(/^\| (LIB-\d+) \|/)?.[1];if(!id||!results[id])return l;const c=l.split('|');c[c.length-2]=' '+results[id].status.replaceAll('|','/')+' ';return c.join('|');}).join('\n');
 fs.writeFileSync(catalogPath,md);
}
async function get(url,timeout=60000){const r=await fetch(url,{signal:AbortSignal.timeout(timeout),headers:{'User-Agent':'apocalyPI personal offline library collection/0.1'}});if(!r.ok)throw new Error(`HTTP ${r.status}`);return r;}
function links(html,base){return [...html.matchAll(/href\s*=\s*["']([^"']+)["']/gi)].map(m=>{try{return new URL(m[1].replaceAll('&amp;','&'),base).href;}catch{return '';}}).filter(Boolean);}
async function download(row,url){
 const dir=path.join(root,'content/source',folder(row),row.id);fs.mkdirSync(dir,{recursive:true});
 let name=decodeURIComponent(new URL(url).pathname.split('/').pop()||'document').replace(/[^a-zA-Z0-9._-]/g,'_');
 if(name.length>140)name=name.slice(-140);
 const existing=manifest.items.find(x=>x.catalog_id===row.id&&x.source_url===url&&fs.existsSync(path.join(root,x.original_path)));
 if(existing)return existing;
 const r=await get(url,300000);
 const tmp=path.join(dir,name+'.part');
 const hash=crypto.createHash('sha256');let bytes=0;
 const deadline=setTimeout(()=>r.body?.cancel().catch(()=>{}),3600000);
 try{await pipeline(Readable.fromWeb(r.body),async function*(source){for await(const chunk of source){hash.update(chunk);bytes+=chunk.length;yield chunk;}},fs.createWriteStream(tmp));}finally{clearTimeout(deadline);}
 const fd=fs.openSync(tmp,'r');const start=Buffer.alloc(16);fs.readSync(fd,start,0,16,0);fs.closeSync(fd);
 const type=start.subarray(0,5).toString()==='%PDF-'?'application/pdf':start.subarray(0,2).toString()==='PK'?(row.id==='LIB-003'?'application/x-navit-map':'application/epub+zip'):start.readUInt32LE(0)===0x044d495a?'application/x-zim':null;
 if(!type){fs.unlinkSync(tmp);throw new Error('Response is not a PDF, EPUB ZIP, or ZIM file');}
 if(type==='application/pdf'&&!name.toLowerCase().endsWith('.pdf'))name+='.pdf';
 if(type==='application/epub+zip'&&!name.endsWith('.epub'))name+='.epub';
 const dest=path.join(dir,name);fs.renameSync(tmp,dest);
 const item={catalog_id:row.id,title:row.label.replace(/\[([^\]]+)\]\([^)]+\)/g,'$1'),source_url:url,acquired_at:new Date().toISOString(),original_path:path.relative(root,dest).replaceAll('\\','/'),curated_path:null,bytes,sha256:hash.digest('hex'),media_type:type,usage_terms:'Review source terms before redistribution',offline_verification:'File signature and SHA256 checked; content inspection pending',image_inclusion:'not included'};
 manifest.items.push(item);save();return item;
}
async function run(row){
 if(/^Purchase/i.test(row.access)||!row.url){results[row.id]={status:row.url?'Manual sourcing — purchase/exportable edition needed':'Manual sourcing — private local records needed'};save();return;}
 if(['LIB-002','LIB-004','LIB-005'].includes(row.id)){if(!results[row.id]?.status.startsWith('Acquired'))results[row.id]={status:'Planned — Americas scope approved; use the bounded map collection scripts'};save();return;}
 if(row.id==='LIB-061'){results[row.id]={status:'Manual selection — exact equipment manufacturer and model numbers needed'};save();return;}
 let urls=overrides[row.id]||(/\.pdf(?:$|\?)/i.test(row.url)||row.id==='LIB-001'?[row.url]:[]);
 let reference=''; const errors=[];
 if(row.id==='LIB-003'){const release=await(await get('https://api.github.com/repos/navit-gps/gh-actions-mapserver/releases/latest')).json();urls=release.assets.filter(a=>/^(north|central|south)-america-.*\.bin$/.test(a.name)&&!/-us-hawaii-/.test(a.name)).map(a=>a.browser_download_url);}
 if(['LIB-066','LIB-067','LIB-068','LIB-069'].includes(row.id)){const slug={'LIB-066':'prealgebra-2e','LIB-067':'concepts-biology','LIB-068':'chemistry-2e','LIB-069':'college-physics-2e'}[row.id];const index=await(await get('https://openstax.org/apps/cms/api/v2/pages/?type=books.Book&slug='+slug)).json();const book=await(await get(index.items[0].meta.detail_url)).json();urls=[book.pdf_url];}
 if(row.id==='LIB-022')urls=['https://cdn.sanity.io/files/r8bm187e/production/e84806e136a6ddf9a5eb0cae095c5f10b28350dc.pdf'];
 if(!urls.length){try{
   const html=await(await get(row.url)).text();reference=html;
   if(hesperian[row.id]){
     const sections=html.split(/<h2\b[^>]*>/i);const section=sections.find(s=>s.slice(0,300).replace(/<[^>]+>/g,' ').includes(hesperian[row.id]));
     if(!section)throw new Error('Book section not found');
     urls=links(section,row.url).filter(u=>/\.pdf(?:$|\?)/i.test(u));
   }else urls=links(html,row.url).filter(u=>/\.pdf(?:$|\?)/i.test(u)&&!/(privacy|annual.report|donat|catalog|presskit)/i.test(u)).slice(0,20);
   if(row.id==='LIB-018')urls=urls.filter(u=>/guideline-170-en\.pdf/.test(u));
   if(!urls.length&&['LIB-036','LIB-038','LIB-048','LIB-044','LIB-033','LIB-030'].includes(row.id)){
     const dir=path.join(root,'content/source',folder(row),row.id);fs.mkdirSync(dir,{recursive:true});fs.writeFileSync(path.join(dir,'source-page.html'),html);
     results[row.id]={status:'Partial — source HTML saved; full offline capture needed',source_url:row.url};save();return;
   }
 }catch(e){errors.push(e.message);}}
 urls=[...new Set(urls)];let acquired=0;
 for(const url of urls){try{const f=await download(row,url);acquired++;console.log(row.id+' acquired '+f.bytes+' '+path.basename(f.original_path));}catch(e){errors.push(url+': '+e.message);}if(row.id==='LIB-003'){results[row.id]={status:`Downloading — ${acquired} of ${urls.length} maps acquired; viewer test pending`,errors};save();}}
 results[row.id]={status:acquired?(errors.length?`Partial — ${acquired} files acquired; retry failures`:`Acquired — ${acquired} file${acquired===1?'':'s'}; inspection pending`):'Manual sourcing — '+(errors[0]?.slice(0,100)||'download link not exposed'),attempted_at:new Date().toISOString(),errors,expected_downloads:urls.length};
 save();console.log(row.id+' '+results[row.id].status);
}
if(rows.some(r=>r.category==='Literature'&&only.has(r.id)))console.log('Use node scripts/collect/literature.mjs for the curated Gutenberg literature collection.');
const queue=rows.filter(r=>r.category!=='Literature'&&(only.size?only.has(r.id):r.id!=='LIB-001'));
await Promise.all(Array.from({length:3},async()=>{while(queue.length){const row=queue.shift();await run(row).catch(e=>{results[row.id]={status:'Manual sourcing — '+e.message};save();console.log(row.id,e.message);});}}));
save();console.log('Finished: '+manifest.items.length+' acquired files.');
spawnSync(process.execPath,['scripts/collect/organize.mjs'],{stdio:'inherit',windowsHide:true});
