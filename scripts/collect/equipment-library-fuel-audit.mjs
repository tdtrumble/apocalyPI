import fs from 'node:fs';
import {spawn} from 'node:child_process';
const manifest=JSON.parse(fs.readFileSync('content/metadata/manifest.json','utf8'));
const queue=manifest.items.filter(x=>x.selected&&x.media_type==='application/pdf'&&Number(x.catalog_id.slice(4))<72&&!['LIB-004','LIB-005'].includes(x.catalog_id));
const hits=[],errors=[];let checked=0;
const scan=(text,file,id)=>{const re=/(?:gas(?:oline)?|petrol|fuel|service)\s+(?:stations?|dispensers?|pumps?)|(?:payment|pay-at-the-pump|card reader)/gi;for(const m of text.matchAll(re)){const excerpt=text.slice(Math.max(0,m.index-300),m.index+600).replace(/\s+/g,' ');if(/station|dispenser|payment|card reader/i.test(excerpt))hits.push({id,path:file,excerpt});}};
await Promise.all(Array.from({length:3},async()=>{while(queue.length){const item=queue.shift();await new Promise(resolve=>{const proc=spawn((process.env.PDFTOTEXT || 'pdftotext'),['-q',item.original_path,'-'],{windowsHide:true});let text='';proc.stdout.on('data',b=>text+=b);const timeout=setTimeout(()=>proc.kill(),60000);proc.on('error',e=>errors.push({path:item.original_path,error:e.message}));proc.on('close',code=>{clearTimeout(timeout);checked++;if(code!==0)errors.push({path:item.original_path,code});else scan(text,item.original_path,item.catalog_id);resolve();});});}}));
function walk(dir){for(const entry of fs.readdirSync(dir,{withFileTypes:true})){const p=dir+'/'+entry.name;if(entry.isDirectory())walk(p);else if(/\.html$/i.test(p)){scan(fs.readFileSync(p,'utf8').replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,'').replace(/<[^>]+>/g,' '),p,'HTML');}}}
walk('content/library/wikipedia/LIB-001-focused/html/articles');
for(const dir of fs.readdirSync('content/source/manuals',{withFileTypes:true})){const d='content/source/manuals/'+dir.name+'/complete-reference';if(dir.isDirectory()&&fs.existsSync(d))walk(d);}
const result={checked_at:new Date().toISOString(),pdfs_checked:checked,html_scope:'Focused Wikipedia article HTML; complete-reference manual HTML; selected reference PDFs below LIB-072 excluding map sets',errors,hits};
fs.writeFileSync('content/metadata/emergency-fuel-library-audit.json',JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify({pdfs:checked,errors:errors.length,matches:hits.length,files:[...new Set(hits.map(x=>x.path))]}));
