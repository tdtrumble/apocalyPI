import fs from 'node:fs';
import crypto from 'node:crypto';
const catalog=fs.readFileSync('catalog/materials.md','utf8');
const ids=['LIB-030','LIB-033','LIB-036','LIB-038','LIB-044','LIB-048'];
const records=[],results={};
const stage='content/metadata/capture-retry.json';
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
function save(){fs.writeFileSync(stage,JSON.stringify({updated_at:new Date().toISOString(),records,results},null,2)+'\n');}
async function run(id){
 const row=catalog.split('\n').find(l=>l.startsWith('| '+id+' |')),source=row.match(/\]\((https?:[^)]+)\)/)[1];
 const scope=source.includes('fao.org')?source.slice(0,source.lastIndexOf('/')+1):source;
 const folder=`content/source/manuals/${id}/offline-capture`;fs.mkdirSync(folder,{recursive:true});
 const queue=[{url:source,depth:0}],seen=new Set(),files=new Map(),texts=new Map(),errors=[];let pages=0,assets=0,total=0;
 function resolve(v,base){try{const u=new URL(v.replaceAll('&amp;','&'),base);u.hash='';return /^https?:$/.test(u.protocol)?u.href:null;}catch{return null;}}
 while(queue.length&&pages<120&&assets<500&&total<500e6){const {url,depth,asset}=queue.shift();if(seen.has(url))continue;seen.add(url);
 try{const r=await fetch(url,{signal:AbortSignal.timeout(25000)});if(!r.ok)throw Error('HTTP '+r.status);const type=r.headers.get('content-type')||'';
 if(!/text\/html|image\/|text\/css|application\/pdf|font\//.test(type))continue;
 const b=Buffer.from(await r.arrayBuffer());total+=b.length;
 const ext=type.includes('html')?'.html':type.includes('css')?'.css':type.includes('pdf')?'.pdf':'.asset';
 const name=url===source?'index.html':hash(Buffer.from(url)).slice(0,20)+ext,file=folder+'/'+name;files.set(url,name);
 fs.writeFileSync(file,b);records.push({catalog_id:id,title:id+' captured web reference',source_url:url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:b.length,sha256:hash(b),media_type:type.split(';')[0],selected:true,usage_terms:'Review publisher terms; retain attribution',offline_verification:'Bounded capture; offline completeness and content review pending',image_inclusion:'not included'});
 if(type.includes('html')){pages++;const text=b.toString('utf8');texts.set(url,{file,text});
 for(const m of text.matchAll(/\b(href|src)\s*=\s*["']([^"']+)["']/gi)){const next=resolve(m[2],url);if(!next)continue;
 const resource=m[1].toLowerCase()==='src'||/\.(css|png|jpe?g|gif|svg|webp|pdf)(?:\?|$)/i.test(next);
 if(resource){if(new URL(next).hostname===new URL(source).hostname||new URL(next).hostname.endsWith('fao.org'))queue.push({url:next,depth,asset:true});}
 else if(next.startsWith(scope)&&!/(login|search|print|share|facebook|twitter)/i.test(next)&&(source.includes('fao.org')||depth<1))queue.push({url:next,depth:depth+1});
 }}else assets++;
 }catch(e){errors.push(url+': '+e.message);}}
 // Rewrite fetched HTML references to local files, preserving fragments.
 for(const [url,{file,text}] of texts){const local=text.replace(/\b(href|src)\s*=\s*(["'])([^"']+)\2/gi,(all,attr,q,value)=>{const resolved=resolve(value,url),name=files.get(resolved);if(!name)return all;const fragment=value.includes('#')?'#'+value.split('#').slice(1).join('#'):'';return `${attr}=${q}${name}${fragment}${q}`;});fs.writeFileSync(file,local);const record=records.find(r=>r.original_path===file),b=Buffer.from(local);record.bytes=b.length;record.sha256=hash(b);}
 results[id]={status:`Partial — ${pages} HTML pages and ${assets} assets captured; offline review pending`,attempted_at:new Date().toISOString(),source_url:source,errors,remaining_queue:queue.length,limits:{pages:120,assets:500,bytes:500e6}};save();console.log(id+' '+results[id].status);
}
const queue=[...ids];await Promise.all(Array.from({length:2},async()=>{while(queue.length)await run(queue.shift());}));save();
