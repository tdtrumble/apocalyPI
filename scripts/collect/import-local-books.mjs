import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';

// Explicitly reviewed user-supplied editions. Keep staging originals intact.
const books = [
  ['LIB-028', 'The Encyclopedia of Country Living.pdf', 'Carla Emery — The Encyclopedia of Country Living (40th anniversary edition)', 'encyclopedia-of-country-living-40th-anniversary.pdf', 'Cover and copyright identify the 40th anniversary edition; embedded PDF title incorrectly says 50th anniversary.'],
  ['LIB-039', 'A Field Guide to Edible Wild Plants of Eastern and Central.pdf', 'Lee Peterson — A Field Guide to Edible Wild Plants of Eastern and Central North America', 'peterson-edible-wild-plants.pdf', 'Lee Peterson regional plant guide; a different title from Samuel Thayer. See acquisition-decisions.json for the current further-acquisition decision.'],
  ['LIB-040', "The Forager's Harvest_ A Guide to Identifying, Harvesting, and Preparing Edible Wild Plants  .pdf", "Samuel Thayer — The Forager's Harvest", 'the-foragers-harvest.pdf', 'Scanned PDF; cover/title visually checked; searchable text is absent in sampled opening pages.'],
  ['LIB-060', 'Big blue book of bicycle repair_ a do-it-yourself bicycle repair guide from Park Tool.pdf', 'C. Calvin Jones — Big Blue Book of Bicycle Repair (3rd edition, 2013)', 'big-blue-book-bicycle-repair-3rd-edition.pdf', 'Third edition, not the fourth edition linked by the original catalog. Title/copyright identify C. Calvin Jones; embedded author metadata is incorrect.'],
  ['LIB-071', 'The Knowledge_ How to Rebuild Our World From Scratch.epub', 'Lewis Dartnell — The Knowledge: How to Rebuild Our World From Scratch', 'the-knowledge.epub', 'EPUB package identifies Lewis Dartnell, Penguin, 2014, ISBN 9780698151659. ZIP entries read, all package resources present, no encryption.xml; device reader review pending.'],
];
const manifestPath='content/metadata/manifest.json';
const statusPath='content/metadata/acquisition-status.json';
const auditPath='content/metadata/file-audit.json';
const manifest=JSON.parse(fs.readFileSync(manifestPath));
const status=JSON.parse(fs.readFileSync(statusPath));
const audit=JSON.parse(fs.readFileSync(auditPath));
const now=new Date().toISOString();
const imported=[];
for (const [id, filename, title, stableName, notes] of books) {
  const source=path.posix.join('tmp/import',filename);
  const destination=path.posix.join('content/source/books',id,stableName);
  const data=fs.readFileSync(source);
  const sha256=crypto.createHash('sha256').update(data).digest('hex');
  if(fs.existsSync(destination)&&crypto.createHash('sha256').update(fs.readFileSync(destination)).digest('hex')!==sha256)throw new Error(`Conflicting destination: ${destination}`);
  const pdf=stableName.endsWith('.pdf');
  let validation;
  if(pdf){
    const info=spawnSync((process.env.PDFINFO || 'pdfinfo'),[source],{encoding:'utf8',windowsHide:true});
    const pages=Number(info.stdout?.match(/^Pages:\s+(\d+)/m)?.[1]);
    if(info.status!==0||!pages)throw new Error(`PDF parse failed: ${source}`);
    validation={path:destination,sha256_matches:true,bytes_match:true,pdf_parse_ok:true,pages};
  }
  fs.mkdirSync(path.dirname(destination),{recursive:true});
  fs.copyFileSync(source,destination);
  if(crypto.createHash('sha256').update(fs.readFileSync(destination)).digest('hex')!==sha256)throw new Error(`Copy verification failed: ${destination}`);
  const item={catalog_id:id,title,source_url:null,source_kind:'user-provided local file',imported_from:source,acquired_at:now,original_path:destination,curated_path:null,bytes:data.length,sha256,media_type:pdf?'application/pdf':'application/epub+zip',usage_terms:'User-supplied copyrighted edition; preserve notices; redistribution permission not established',offline_verification:pdf?`PDF parser opened ${validation.pages} pages; SHA256 and byte size verified; cover/title reviewed; full content and device reader review pending`:notes,image_inclusion:'not included',selected:true,edition_notes:notes,...(validation?{file_validation:validation}:{})};
  const existing=manifest.items.findIndex(x=>x.original_path===destination);
  if(existing>=0)manifest.items[existing]={...item,acquired_at:manifest.items[existing].acquired_at};else manifest.items.push(item);
  if(validation){audit.files=audit.files.filter(x=>x.path!==destination);audit.files.push(validation);}
  const decisions=fs.existsSync('content/metadata/acquisition-decisions.json')?JSON.parse(fs.readFileSync('content/metadata/acquisition-decisions.json')):{};
  const closed=(decisions.closed_catalog_requests||[]).includes(id);
  status[id]={status:id==='LIB-039'?(closed?'Acquired — Lee Peterson guide retained; exact Thayer request closed by user':'Acquired alternative — Lee Peterson guide; exact Thayer field guide still needed'):'Acquired — user-provided local edition; reader review pending',notes:closed?'Retained alternative edition; exact-title further acquisition closed by user.':notes,files:[destination]};
  imported.push({catalog_id:id,path:destination,bytes:data.length,sha256,notes});
}
fs.writeFileSync(manifestPath,JSON.stringify(manifest,null,2)+'\n');
fs.writeFileSync(statusPath,JSON.stringify(status,null,2)+'\n');
audit.checked_at=now;
fs.writeFileSync(auditPath,JSON.stringify(audit,null,2)+'\n');
fs.writeFileSync('content/metadata/local-book-import.json',JSON.stringify({imported_at:now,source_directory:'tmp/import',originals_retained:true,files:imported},null,2)+'\n');
console.log(JSON.stringify({imported:imported.length,bytes:imported.reduce((n,x)=>n+x.bytes,0)},null,2));
