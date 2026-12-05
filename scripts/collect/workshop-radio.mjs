import fs from 'node:fs';
import crypto from 'node:crypto';
const plan=JSON.parse(fs.readFileSync('catalog/workshop-radio-sources.json','utf8'));
const selected=process.argv.slice(2);
const results=[];
const jobs=plan.sources.filter(s=>!selected.length||selected.includes(s.key));
async function acquire(s){
 const dest=`content/source/manuals/${s.id}/${s.file}`;
 const result={...s,path:dest,attempted_at:new Date().toISOString()};
 try{
  if(!fs.existsSync(dest)){
   const response=await fetch(s.url,{headers:{'User-Agent':'apocalyPI personal offline reference collection/0.1'},signal:AbortSignal.timeout(120000)});
   result.final_url=response.url;
   if(!response.ok)throw Error(`HTTP ${response.status}`);
   const bytes=Buffer.from(await response.arrayBuffer());
   if(!bytes.subarray(0,1024).includes(Buffer.from('%PDF-')))throw Error('Response is not a PDF');
   if(bytes.length>150000000)throw Error('Document exceeds bounded 150 MB per-file limit');
   fs.mkdirSync(`content/source/manuals/${s.id}`,{recursive:true});
   fs.writeFileSync(dest,bytes);
  }
  const bytes=fs.readFileSync(dest);
  Object.assign(result,{status:'downloaded; validation pending',bytes:bytes.length,sha256:crypto.createHash('sha256').update(bytes).digest('hex')});
 }catch(e){Object.assign(result,{status:'failed',error:e.message});}
 results.push(result);console.log(JSON.stringify({key:s.key,status:result.status,bytes:result.bytes,error:result.error}));
}
await Promise.allSettled(Array.from({length:3},async()=>{for(;;){const next=jobs.shift();if(!next)return;await acquire(next);}}));
const target='content/metadata/workshop-radio-stage.json';
const old=fs.existsSync(target)?JSON.parse(fs.readFileSync(target,'utf8')).results:[];
for(const r of results){const prior=old.find(o=>o.key===r.key);r.attempt_history=[...(prior?.attempt_history|| (prior?[{url:prior.url,status:prior.status,error:prior.error,attempted_at:prior.attempted_at}]:[])),{url:r.url,status:r.status,error:r.error,attempted_at:r.attempted_at}];}
const merged=[...old.filter(o=>!results.some(r=>r.key===o.key)),...results].sort((a,b)=>a.key.localeCompare(b.key));
fs.writeFileSync(target,JSON.stringify({updated_at:new Date().toISOString(),results:merged},null,2)+'\n');
