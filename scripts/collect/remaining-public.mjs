import fs from 'node:fs';
import crypto from 'node:crypto';
const stage='content/metadata/remaining-public.json';
const records=fs.existsSync(stage)?JSON.parse(fs.readFileSync(stage)).records:[],errors=[];
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const save=()=>fs.writeFileSync(stage,JSON.stringify({records,errors,updated_at:new Date().toISOString()},null,2)+'\n');
async function get(url){const r=await fetch(url,{signal:AbortSignal.timeout(90000)});if(!r.ok)throw Error('HTTP '+r.status);return Buffer.from(await r.arrayBuffer());}
async function pdf(id,title,url){try{
 if(records.some(r=>r.catalog_id===id&&r.source_url===url&&fs.existsSync(r.original_path)))return;
 const b=await get(url);if(b.subarray(0,5).toString()!=='%PDF-'||!b.subarray(-4096).includes(Buffer.from('%%EOF')))throw Error('Not a complete PDF');
 const folder=`content/source/${id==='LIB-005'?'maps/road-atlases':'manuals'}/${id}`;fs.mkdirSync(folder,{recursive:true});
 const file=folder+'/'+title.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.pdf';fs.writeFileSync(file,b);
 records.push({catalog_id:id,title,source_url:url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:b.length,sha256:hash(b),media_type:'application/pdf',selected:true,usage_terms:'Retain publisher notices and attribution; review redistribution terms',offline_verification:'PDF signature and EOF checked; parser validation pending',image_inclusion:'included where supplied by publisher'});save();console.log('Acquired '+id+' '+title+' '+b.length);
 }catch(e){errors.push({catalog_id:id,title,url,error:e.message});save();console.log('Unavailable '+id+' '+title+' '+e.message);}}
await pdf('LIB-036','FAO Primary Animal Health Care Worker Manual','https://openknowledge.fao.org/bitstreams/a335353a-823a-4ac5-b27c-352ffc8976b2/download');
await pdf('LIB-038','FAO Small Scale Freshwater Fish Farming','https://openknowledge.fao.org/bitstreams/e54fb6ea-b1f9-4f3f-9121-75a1c6f604b5/download');
await pdf('LIB-041','UC ANR Safe and Poisonous Garden Plants — supplemental replacement for unavailable NCPC PDF','https://ucanr.edu/sites/default/files/2022-02/363609.pdf');
await pdf('LIB-047','UGA Preserving Food Drying Fruits and Vegetables — supplemental replacement for unavailable MSU PDF','https://nchfp.uga.edu/papers/UGA_Publications/uga_dry_fruit.pdf');
await pdf('LIB-047','University of Alaska Fairbanks Drying Fruits and Vegetables FNH-00745 — replacement for unavailable MSU PDF','https://www.uaf.edu/ces/publications/database/food/files/pdfs/FNH-00745_Drying-Fruit-Vegetable-08-02-24.pdf');
for(const year of ['2026','2025']){const url=`https://hesperian.org/wp-content/uploads/pdf/en_midw_${year}/en_midw_${year}_bm.pdf`;await pdf('LIB-014','A Book for Midwives '+year+' back matter',url);}
try{
 const url='https://www.army.mil/artrans/',html=(await get(url)).toString();fs.writeFileSync('build/road-map-source.html',html);
 const links=[...html.matchAll(/href=["']([^"']+\.pdf[^"']*)["']/gi)].map(m=>new URL(m[1].replaceAll('&amp;','&'),url).href);
 const states=['Alabama','Alaska','Arizona','Arkansas','California','Colorado','Connecticut','Delaware','Florida','Georgia','Idaho','Illinois','Indiana','Iowa','Kansas','Kentucky','Louisiana','Maine','Maryland','Massachusetts','Michigan','Minnesota','Mississippi','Missouri','Montana','Nebraska','Nevada','New Hampshire','New Jersey','New Mexico','New York','North Carolina','North Dakota','Ohio','Oklahoma','Oregon','Pennsylvania','Rhode Island','South Carolina','South Dakota','Tennessee','Texas','Utah','Vermont','Virginia','Washington','West Virginia','Wisconsin','Wyoming','Puerto Rico'];
 const tasks=[...new Set(links)].map(link=>({link,stem:decodeURIComponent(new URL(link).pathname.split('/').pop()).replace(/\.pdf.*/i,'').replace(/[_-]+/g,' ').trim()})).filter(x=>states.some(s=>s.toLowerCase().replaceAll(' ','')===x.stem.toLowerCase().replaceAll(' ','')));
 console.log('Official road map links found:',tasks.length);fs.writeFileSync('build/road-map-discovery.json',JSON.stringify({links,tasks},null,2));
 await Promise.all(Array.from({length:3},async()=>{while(tasks.length){const t=tasks.shift();await pdf('LIB-005','US Army SDDC STRAHNET public highway map '+t.stem,t.link)}}));
}catch(e){errors.push({catalog_id:'LIB-005',error:e.message});save()}
save();
