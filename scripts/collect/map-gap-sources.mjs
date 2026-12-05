import fs from 'node:fs';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
const records=[],errors=[];
const specs=[
 ['source','Natural Earth shaded relief source','https://naciscdn.org/naturalearth/50m/raster/NE2_50M_SR_W.zip','build/work/americas-terrain/NE2_50M_SR_W.zip'],
 ['source','Natural Earth country boundaries','https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson','build/work/americas-terrain/countries.geojson']
];
async function run([id,title,url,file]){try{
 fs.mkdirSync(file.slice(0,file.lastIndexOf('/')),{recursive:true});
 if(!fs.existsSync(file)){
  const code=await new Promise(resolve=>{const c=spawn('curl.exe',['--fail','--location','--connect-timeout','20','--speed-time','45','--speed-limit','1024','--max-time','600','--retry','3','--continue-at','-','--output',file+'.part',url],{stdio:'ignore',windowsHide:true});c.on('exit',resolve);c.on('error',()=>resolve(-1));});
  if(code!==0)throw Error('curl exit '+code);fs.renameSync(file+'.part',file);
 }
 if(id==='source'){console.log('Acquired terrain input '+title);return;}
 const b=fs.readFileSync(file);if(!b.subarray(0,100).includes(Buffer.from('OSMHeader')))throw Error('Missing PBF OSMHeader');
 const md5=crypto.createHash('md5').update(b).digest('hex');
 const response=await fetch(url+'.md5');if(!response.ok)throw Error('Upstream MD5 unavailable');const expected=(await response.text()).match(/[a-f0-9]{32}/i)?.[0];if(md5!==expected)throw Error('Upstream MD5 mismatch');
 records.push({catalog_id:id,title,source_url:url,acquired_at:new Date().toISOString(),original_path:file,curated_path:null,bytes:b.length,sha256:crypto.createHash('sha256').update(b).digest('hex'),md5,media_type:'application/vnd.openstreetmap.data+pbf',selected:false,build_host_only:true,geography_in_scope:true,usage_terms:'OpenStreetMap contributors, ODbL; retain attribution',offline_verification:'OSM PBF header, upstream MD5 and SHA256 checked; conversion to reader format pending',image_inclusion:'not applicable'});console.log('Verified raw source '+title+' '+b.length);
}catch(e){errors.push({id,title,url,error:e.message});console.log('Failed '+title+' '+e.message)}}
await Promise.all(specs.map(run));fs.writeFileSync('content/metadata/map-gap-sources.json',JSON.stringify({records,errors},null,2)+'\n');
