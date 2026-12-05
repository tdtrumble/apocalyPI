import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import crypto from 'node:crypto';
const root=process.cwd();
const dir=path.join(root,'content/source/wikipedia/LIB-001');fs.mkdirSync(dir,{recursive:true});
const name='wikipedia_en_all_nopic_2026-06.zim';
const url='https://download.kiwix.org/zim/wikipedia/'+name;
const file=path.join(dir,name),partial=file+'.part';
const progressPath=path.join(root,'content/metadata/wikipedia-progress.json');
const log=fs.openSync(path.join(root,'build/logs/wikipedia-download.log'),'a');
function progress(state,extra={}){fs.writeFileSync(progressPath,JSON.stringify({state,url,partial_path:path.relative(root,partial).replaceAll('\\','/'),bytes:fs.existsSync(partial)?fs.statSync(partial).size:fs.existsSync(file)?fs.statSync(file).size:0,updated_at:new Date().toISOString(),...extra},null,2)+'\n');}
function status(message){const p=path.join(root,'content/metadata/acquisition-status.json');const s=JSON.parse(fs.readFileSync(p,'utf8'));s['LIB-001']={status:message,progress_file:'content/metadata/wikipedia-progress.json'};fs.writeFileSync(p,JSON.stringify(s,null,2)+'\n');const c=path.join(root,'catalog/materials.md');fs.writeFileSync(c,fs.readFileSync(c,'utf8').replace(/^(\| LIB-001 .*\|)[^|]*\|$/m,'$1 '+message+' |'));}
progress('downloading');status('Downloading — resumable 53 GB archive; see progress file');
const timer=setInterval(()=>progress('downloading'),15000);
const child=spawn('curl.exe',['--fail','--location','--retry','5','--continue-at','-','--output',partial,url],{stdio:['ignore',log,log],windowsHide:true});
child.on('error',e=>{clearInterval(timer);progress('failed',{error:e.message});status('Partial — Wikipedia download failed; resumable file retained');});
child.on('exit',async code=>{clearInterval(timer);fs.closeSync(log);if(code!==0){progress('failed',{curl_exit_code:code});status('Partial — Wikipedia download interrupted; rerun wikipedia.mjs to resume');return;}
 progress('hashing');const sha=crypto.createHash('sha256');for await(const chunk of fs.createReadStream(partial))sha.update(chunk);
 const fd=fs.openSync(partial,'r');const h=Buffer.alloc(4);fs.readSync(fd,h,0,4,0);fs.closeSync(fd);if(h.readUInt32LE(0)!==0x044d495a){progress('failed',{error:'Invalid ZIM signature'});status('Partial — downloaded file failed ZIM signature check');return;}
 fs.renameSync(partial,file);const p=path.join(root,'content/metadata/manifest.json');const m=JSON.parse(fs.readFileSync(p,'utf8'));m.items=m.items.filter(x=>x.catalog_id!=='LIB-001');m.items.push({catalog_id:'LIB-001',title:'English Wikipedia full articles without pictures June 2026',source_url:url,acquired_at:new Date().toISOString(),original_path:path.relative(root,file).replaceAll('\\','/'),curated_path:null,bytes:fs.statSync(file).size,sha256:sha.digest('hex'),media_type:'application/x-zim',usage_terms:'Wikipedia and Kiwix attribution and license terms; preserve included attribution',offline_verification:'ZIM signature and SHA256 checked; reader test pending',image_inclusion:'not included'});fs.writeFileSync(p,JSON.stringify(m,null,2)+'\n');progress('acquired');status('Acquired — ZIM downloaded and SHA256 recorded; reader test pending');console.log('Wikipedia acquired.');
});
