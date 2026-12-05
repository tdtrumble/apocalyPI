import fs from 'node:fs';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
const release=JSON.parse(fs.readFileSync('build/navit-release.json'));
const manifest=JSON.parse(fs.readFileSync('content/metadata/manifest.json'));
const assets=release.assets.filter(a=>/^(north|central|south)-america-.*\.bin$/.test(a.name)&&!/-us-hawaii-/.test(a.name));
const folder='content/source/maps/navit/LIB-003';
const stage='content/metadata/americas-map-acquisition.json';
const records=[],errors=[];
function save(){fs.writeFileSync(stage,JSON.stringify({release:release.tag_name,expected_files:assets.length,expected_bytes:assets.reduce((n,a)=>n+a.size,0),records,errors,updated_at:new Date().toISOString()},null,2)+'\n');}
async function run(a){
 const file=folder+'/'+a.name;
 if(manifest.items.some(x=>x.original_path===file&&x.bytes===a.size)&&fs.statSync(file).size===a.size)return;
 if(!fs.existsSync(file)||fs.statSync(file).size!==a.size){
  const partial=file+'.part';
  const code=await new Promise(resolve=>{const p=spawn('curl.exe',['--fail','--location','--retry','4','--continue-at','-','--output',partial,a.browser_download_url],{stdio:['ignore','ignore','pipe'],windowsHide:true});let error='';p.stderr.on('data',d=>error=(error+d).slice(-2000));p.on('error',e=>{errors.push({file,error:e.message});resolve(-1)});p.on('exit',c=>{if(c)errors.push({file,error});resolve(c)});});
  if(code!==0){save();return;}
  if(fs.statSync(partial).size!==a.size){errors.push({file,error:'Publisher size mismatch'});save();return;}
  fs.renameSync(partial,file);
 }
 const header=Buffer.alloc(4),fd=fs.openSync(file,'r');fs.readSync(fd,header,0,4,0);fs.closeSync(fd);
 if(header.subarray(0,2).toString()!=='PK')throw Error('Not a Navit ZIP: '+file);
 const sha=crypto.createHash('sha256');for await(const b of fs.createReadStream(file))sha.update(b);
 records.push({catalog_id:'LIB-003',title:'Prebuilt Navit Americas regional map — '+a.name,source_url:a.browser_download_url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:a.size,sha256:sha.digest('hex'),media_type:'application/x-navit-map',usage_terms:'OpenStreetMap contributors; preserve ODbL attribution and Navit map notices',offline_verification:'ZIP signature, publisher byte size and SHA256 checked; ZIP CRC and reader checks pending',image_inclusion:'not included',selected:true,geography_in_scope:true,geographic_selection_reason:'Approved Americas boundary'});
 save();console.log('Acquired '+a.name+' '+(a.size/1e6).toFixed(1)+' MB');
}
const queue=[...assets];await Promise.all(Array.from({length:3},async()=>{while(queue.length){const a=queue.shift();try{await run(a)}catch(e){errors.push({file:a.name,error:e.message});save()}}}));save();console.log('Map pass complete: '+records.length+' new maps; '+errors.length+' errors.');
