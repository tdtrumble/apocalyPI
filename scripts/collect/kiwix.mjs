import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {Readable} from 'node:stream';
import {pipeline} from 'node:stream/promises';
import {spawnSync} from 'node:child_process';

// One manifest writer at a time. Collection is separate from image inclusion.
const specs=[
 ['LIB-112','iFixit English','ifixit',/^ifixit_en_all_\d.*\.zim$/],
 ['LIB-113','Appropedia','other',/^appropedia_en_all_maxi_.*\.zim$/],
 ['LIB-114','Home Improvement Stack Exchange','stack_exchange',/^diy\.stackexchange\.com_en_all_.*\.zim$/],
 ['LIB-115','Gardening and Landscaping Stack Exchange','stack_exchange',/^gardening\.stackexchange\.com_en_all_.*\.zim$/],
 ['LIB-116','The Great Outdoors Stack Exchange','stack_exchange',/^outdoors\.stackexchange\.com_en_all_.*\.zim$/],
 ['LIB-117','Amateur Radio Stack Exchange','stack_exchange',/^ham\.stackexchange\.com_en_all_.*\.zim$/],
 ['LIB-118','MedlinePlus English','zimit',/^medlineplus\.gov_en_all_.*\.zim$/],
 ['LIB-119','Ready.gov English','zimit',/^ready\.gov_en_all_.*\.zim$/],
 ['LIB-120','Zimgit Water','other',/^zimgit-water_en_.*\.zim$/],
 ['LIB-121','Zimgit Knots','other',/^zimgit-knots_en_.*\.zim$/],
 ['LIB-122','Zimgit Food Preparation','other',/^zimgit-food-preparation_en_.*\.zim$/],
 ['LIB-123','Zimgit Post-disaster','other',/^zimgit-post-disaster_en_.*\.zim$/]
];
const bases=['https://download.kiwix.org/zim/','https://ftp.fau.de/kiwix/zim/'];
const mp='content/metadata/manifest.json',sp='content/metadata/acquisition-status.json';
const manifest=JSON.parse(fs.readFileSync(mp)),status=JSON.parse(fs.readFileSync(sp));
const progress={updated_at:new Date().toISOString(),items:{}};
function save(){fs.writeFileSync(mp,JSON.stringify(manifest,null,2)+'\n');fs.writeFileSync(sp,JSON.stringify(status,null,2)+'\n');progress.updated_at=new Date().toISOString();fs.writeFileSync('content/metadata/kiwix-progress.json',JSON.stringify(progress,null,2)+'\n');}
async function get(url,options={}) {const r=await fetch(url,{signal:AbortSignal.timeout(1800000),...options});if(!r.ok)throw Error(`HTTP ${r.status}: ${url}`);return r;}
const listings=new Map();
async function listing(base,dir){const key=base+dir+'/';if(!listings.has(key))listings.set(key,get(key).then(r=>r.text()));return listings.get(key);}
async function verify(file){
 const size=fs.statSync(file).size,fd=fs.openSync(file,'r'),header=Buffer.alloc(80);fs.readSync(fd,header,0,80,0);
 if(header.readUInt32LE(0)!==0x044d495a){fs.closeSync(fd);throw Error('Invalid ZIM signature');}
 const checksumAt=Number(header.readBigUInt64LE(72)),expected=Buffer.alloc(16);
 if(checksumAt+16!==size){fs.closeSync(fd);throw Error('ZIM length/checksum position mismatch');}
 fs.readSync(fd,expected,0,16,checksumAt);fs.closeSync(fd);
 const sha=crypto.createHash('sha256'),md5=crypto.createHash('md5');let pos=0;
 for await(const chunk of fs.createReadStream(file)){sha.update(chunk);if(pos<checksumAt)md5.update(chunk.subarray(0,Math.min(chunk.length,checksumAt-pos)));pos+=chunk.length;}
 if(!md5.digest().equals(expected))throw Error('ZIM internal MD5 mismatch');
 return {bytes:size,sha256:sha.digest('hex')};
}
async function run([id,title,dir,pattern]){
 const errors=[];
 for(const base of bases){try{
  const html=await listing(base,dir);
  const names=[...html.matchAll(/href="([^"]+\.zim)"/g)].map(m=>m[1]).filter(n=>pattern.test(n)).sort();
  if(!names.length)throw Error('Matching English archive not in listing');
  const name=names.at(-1),url=base+dir+'/'+name,folder=`content/source/kiwix/${id}`;fs.mkdirSync(folder,{recursive:true});
  const dest=folder+'/'+name,tmp=dest+'.part';
  const existing=manifest.items.find(x=>x.catalog_id===id&&x.original_path===dest&&fs.existsSync(dest));
  if(existing){status[id]={status:'Acquired — 1 file; reader review pending',attempted_at:new Date().toISOString(),errors:[]};save();return;}
  if(!fs.existsSync(dest)){
   const offset=fs.existsSync(tmp)?fs.statSync(tmp).size:0;
   const r=await get(url,offset?{headers:{Range:`bytes=${offset}-`}}:{});
   const append=offset>0&&r.status===206;
   if(append&&!r.headers.get('content-range')?.startsWith(`bytes ${offset}-`))throw Error('Invalid resume range');
   let bytes=append?offset:0,last=Date.now();
   const total=Number(r.headers.get('content-length'))+(append?offset:0);
   progress.items[id]={title,url,state:'downloading',bytes,total};save();console.log(id+' downloading '+name+' '+total+' bytes');
   await pipeline(Readable.fromWeb(r.body),async function*(src){for await(const chunk of src){bytes+=chunk.length;if(Date.now()-last>10000){progress.items[id].bytes=bytes;save();last=Date.now();}yield chunk;}},fs.createWriteStream(tmp,{flags:append?'a':'w'}));
   if(total&&bytes!==total)throw Error('Transfer size mismatch');
   const checked=await verify(tmp);fs.renameSync(tmp,dest);
   manifest.items.push({catalog_id:id,title,source_url:url,acquired_at:new Date().toISOString(),original_path:dest,curated_path:null,...checked,media_type:'application/x-zim',selected:true,usage_terms:'Preserve embedded attribution and licenses; review source terms before redistribution',offline_verification:'ZIM signature, declared length, internal MD5 and SHA256 checked; reader/content review pending',image_inclusion:'not included'});
  }
  status[id]={status:'Acquired — 1 file; reader review pending',attempted_at:new Date().toISOString(),errors:[]};progress.items[id]={...progress.items[id],state:'acquired',bytes:fs.statSync(dest).size};save();console.log(id+' acquired');return;
 }catch(e){errors.push(e.message);console.log(id+' retry '+e.message);}}
 status[id]={status:'Manual sourcing — '+errors.at(-1),attempted_at:new Date().toISOString(),errors};progress.items[id]={...progress.items[id],state:'failed',errors};save();
}
const queue=[...specs];await Promise.all(Array.from({length:3},async()=>{while(queue.length)await run(queue.shift());}));
save();spawnSync(process.execPath,['scripts/collect/organize.mjs'],{stdio:'inherit',windowsHide:true});
