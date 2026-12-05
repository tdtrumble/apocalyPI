import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
const root=process.cwd();const m=JSON.parse(fs.readFileSync('content/metadata/manifest.json','utf8'));const results=[];
const previous=fs.existsSync('content/metadata/file-audit.json')?JSON.parse(fs.readFileSync('content/metadata/file-audit.json','utf8')).files:[];
for(const item of m.items.filter(x=>x.media_type==='application/pdf')){const file=path.join(root,item.original_path);const cached=previous.find(x=>x.path===item.original_path&&x.sha256_matches&&x.bytes_match&&x.pdf_parse_ok);if(cached&&fs.statSync(file).size===item.bytes){results.push({...cached,reused_previous_check:true});continue;}const sha=crypto.createHash('sha256');for await(const chunk of fs.createReadStream(file))sha.update(chunk);const result={path:item.original_path,sha256_matches:sha.digest('hex')===item.sha256,bytes_match:fs.statSync(file).size===item.bytes};
 if(item.media_type==='application/pdf'){const p=spawnSync((process.env.PDFINFO || 'pdfinfo'),[file],{encoding:'utf8',timeout:20000,windowsHide:true});result.pdf_parse_ok=p.status===0;result.pages=Number(p.stdout?.match(/^Pages:\s+(\d+)/m)?.[1]||0);if(!result.pdf_parse_ok)result.error=p.stderr?.slice(0,500);}
 results.push(result);
}
fs.writeFileSync('content/metadata/file-audit.json',JSON.stringify({checked_at:new Date().toISOString(),files:results},null,2)+'\n');console.log(JSON.stringify({files:results.length,pdf:results.filter(x=>x.pages>0).length,failures:results.filter(x=>!x.sha256_matches||!x.bytes_match||x.pdf_parse_ok===false)},null,2));
