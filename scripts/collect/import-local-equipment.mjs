import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

// Review decisions for the user's November 25 import. No network downloads.
// First run tmp/inspect-equipment-import.py with the bundled Python runtime.
const reviewed = [
 ['All American 921', '14-4', 'all-american-921-instructions', 'Manufacturer family instructions and recipes (921 explicitly listed)', 'Model table and operating instructions include 921. Older recipe material supplements the acquired USDA canning guide.', true],
 ['Drolet Escape 1800 DB03105', '12-1', 'drolet-46231-UA-part-1', 'Owner manual Part 1 of 2: safety and general information', 'Scanned 46231_UA, 2024-09-10, 30 pages; publication matches the Part 1 linked from the DB03105 manufacturer page. Read with acquired 46240 Part 2; match actual stove serial/revision.', true, 'https://www.drolet.ca/file_/f/2/2/b/f22b611e878aa24074334c1c986684ac6a94a7ef_46231_UA_2024_09_10.pdf'],
 ['EcoFlow DELTA 3', '07-1', 'ecoflow-delta-3-illustrated-manual', 'Illustrated DELTA 3 / DELTA 3 Plus US user manual', '28-page publisher-page PDF with display/error tables, connection illustrations, specifications and safety sections. Replaces the incomplete selected HTML capture; app, videos and linked accessories remain external.', true],
 ['Frigidaire FFCL1562AW', '17-2', 'frigidaire-A31283301-en-US', 'Manufacturer chest-freezer use and care manual', 'A31283301 (December 2025), 16 pages; Frigidaire FFCL1562AW support page links this publication as its English complete owner guide. Exact model is not printed inside the family PDF.', true, 'https://frigidaire.bynder.com/asset/ee34c64d-380c-4b79-840f-d5ccd0a253b2/A31283301en-US-pdf.pdf'],
 ['GrainMaker Model No. 99', '15-4', 'grainmaker-99-owner-manual', 'Model No. 99 owner manual (ManualsLib reproduction)', 'Manufacturer-branded Model No. 99 cover and setup, augers, cleaning, grinding, accessories and warranty present; third-party wrapper retained.', true],
 ['John Deere 1025R', '23-1', 'john-deere-1023E-1025R-operator-2013', '1023E / 1025R operator manual (October 2013)', '260-page print of Deere operator reference with operating, service, troubleshooting and specifications sections. Acquisition gap closed for this edition; applicability to an actual tractor still requires its PIN/serial and generation.', true],
 ['Massey Ferguson GC1725M', '23-3', 'tektite-GC1725M-cab-2021', 'Tektite ROPS cab operation / parts manual; cab accessory only', 'June 2021 Tektite cab manual, 18 pages. Covers cab accessory, not Massey Ferguson tractor operation or publication ACW7152790.', true],
 ['SINGER 4411', '18-3', 'singer-4411-instruction-manual', 'SINGER 4411 instruction manual (ManualsLib reproduction)', '4411 manufacturer-branded instruction manual, multilingual, with threading, stitch operation, needle chart and troubleshooting; third-party wrapper retained.', true],
 ['SINGER 4423', '18-1', 'singer-4423-yale-operating-guide', 'Yale SINGER 4423 operating guide; supplemental third-party guide', '34-page ManualsLib print of Yale Center for Engineering Innovation & Design guide. Useful threading/sewing/troubleshooting content, but not the original SINGER instruction manual; retain as supplemental.', true],
 ['SINGER 4432', '18-4', 'singer-4432-republished-user-manual', 'SINGER 4432 operating instructions (ManualsLib reformatted)', '31-page reformatted third-party reproduction with illustrated threading, sewing, needle/fabric chart, troubleshooting and safety. Original manufacturer PDF remains a provenance improvement, not a second mandatory acquisition.', true],
 ['Victoria GRN-101', '15-2', 'victoria-GRN101-unverified-third-party', 'Unverified Manuals.plus GRN-101 guide (build host only)', 'Third-party authored-looking summary; manufacturer authorship not established. Component/food claims need confirmation against Victoria instructions. Preserved but excluded from the selected library until verified.', false],
 ['Vissani MDCF7WH5', '17-1', 'vissani-MDCF5WH-MDCF7WH-family', 'MDCF5WH / MDCF7WH family use and care guide; WH5 unverified', 'ManualsLib cover names MDCF5WH; manufacturer title lists MDCF5WH and MDCF7WH. Exact suffix MDCF7WH5 absent. Useful family reference, not proof of WH5 applicability.', true],
 ['Wonder Junior', '15-3', 'wonder-junior', 'Older Wonder Junior owner manual', 'Byte-identical to the acquired file named Wonder-Junior-user-manual-2013; printed copyright is 2007. No new Deluxe+ / auger-specific coverage.', true],
];
const now = new Date().toISOString();
const read = p => JSON.parse(fs.readFileSync(p, 'utf8'));
const write = (p,v) => fs.writeFileSync(p, JSON.stringify(v,null,2)+'\n');
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const manifest = read('content/metadata/manifest.json');
const status = read('content/metadata/acquisition-status.json');
const audit = read('content/metadata/file-audit.json');
const equipment = read('content/metadata/equipment-manuals.json');
const stage = read('content/metadata/equipment-manuals-stage.json');
const inventory = read('tmp/pdfs/equipment-import/inventory.json');
const originalRemaining = equipment.remaining;
const files = [];

// The illustrated PDF supersedes this capture and all its dependent assets.
for (const collection of [manifest.items, stage.files]) for (const f of collection) {
 if (f.original_path.includes('/ecoflow-delta-3/')) Object.assign(f, {selected:false, build_host_only:true, exclusion_reason:'Superseded by user-provided illustrated DELTA 3 PDF; retained on build host'});
}
for (const [name, model, basename, type, notes, selected, url] of reviewed) {
 const source = `tmp/import/${name}.pdf`;
 const validation = inventory.find(f=>f.file===source);
 const bytes = fs.readFileSync(source), sha256 = hash(bytes);
 if (!validation || validation.sha256!==sha256 || validation.bytes!==bytes.length || !validation.pages) throw Error('Unvalidated import: '+source);
 const duplicate = manifest.items.find(f=>f.catalog_id==='LIB-061' && f.sha256===sha256);
 if (duplicate && !duplicate.imported_from) {
  duplicate.edition_notes = notes;
  const staged = stage.files.find(f=>f.original_path===duplicate.original_path); if(staged)staged.edition_notes=notes;
  files.push({model,imported_from:source,path:duplicate.original_path,sha256,bytes:bytes.length,pages:validation.pages,action:'existing identical file reused',notes});
  continue;
 }
 const dest = `content/source/manuals/LIB-061/${model.split('-')[0]}/${basename}-user.pdf`;
 if(fs.existsSync(dest) && hash(fs.readFileSync(dest))!==sha256)throw Error('Conflicting destination: '+dest);
 fs.mkdirSync(path.dirname(dest),{recursive:true}); fs.copyFileSync(source,dest);
 if(hash(fs.readFileSync(dest))!==sha256)throw Error('Copy verification failed');
 const checked = {path:dest,sha256_matches:true,bytes_match:true,pdf_parse_ok:true,pages:validation.pages};
 const item = {catalog_id:'LIB-061',title:equipment.models.find(m=>m.id===model).name+' — '+type,source_url:url||null,source_kind:'user-provided local PDF',imported_from:source,acquired_at:duplicate?.acquired_at||now,original_path:dest,curated_path:null,bytes:bytes.length,sha256,media_type:'application/pdf',models:[model],pages:validation.pages,document_type:type,selected,edition_notes:notes,offline_verification:'PDF parsed; all pages decoded; cover/title and sampled content visually reviewed; SHA256 and byte size verified. Full semantic and Pi reader review pending.',usage_terms:'User-supplied manufacturer / third-party document; preserve notices; redistribution permission not established',image_inclusion:'not included',file_validation:checked,...(!selected?{build_host_only:true,exclusion_reason:'Unverified third-party guide; obtain manufacturer instructions'}:{})};
 for (const collection of [manifest.items, stage.files]) {const i=collection.findIndex(f=>f.original_path===dest);if(i<0)collection.push(item);else collection[i]=item;}
 audit.files=audit.files.filter(f=>f.path!==dest);audit.files.push(checked);
 files.push({model,imported_from:source,path:dest,sha256,bytes:bytes.length,pages:validation.pages,selected,action:'registered user import',notes});
}
const remainingNotes = {
 '15-2':'Manufacturer owner / assembly / cleaning instructions or confirmation for GRN-101 low-hopper variant. Supplied Manuals.plus summary is unverified and excluded from selected payload.',
 '17-1':'Exact MDCF7WH5 owner manual or manufacturer confirmation that the acquired MDCF5WH/MDCF7WH family guide applies to WH5.',
 '23-3':'Complete Massey Ferguson GC1725M tractor operator manual (North American ACW7152790, or confirmed applicable replacement). Supplied Tektite PDF covers the ROPS cab only.',
 '18-1':'Original SINGER 4423 machine instruction manual. Supplied Yale operating guide is useful supplemental instruction, not the original complete manufacturer manual.',
 '15-3':'Current Wonder Junior Deluxe+ / auger-specific instructions or manufacturer applicability confirmation. Supplied PDF is an exact duplicate of the older acquired manual (printed copyright 2007).',
};
const decisions=fs.existsSync('content/metadata/acquisition-decisions.json')?read('content/metadata/acquisition-decisions.json'):{};
const closedModels=new Set(decisions.closed_equipment_model_requests||[]);
const remaining = Object.entries(remainingNotes).filter(([id])=>!closedModels.has(id)).map(([id,needed])=>({...originalRemaining.find(g=>g.id===id),...equipment.remaining.find(g=>g.id===id),id,name:equipment.models.find(m=>m.id===id).name,needed,source:originalRemaining.find(g=>g.id===id)?.source||status['LIB-061'].remaining.find(g=>g.id===id)?.source}));
// Keep lookup provenance stable on reruns after closed gaps have been removed.
for(const g of remaining)if(!g.source)g.source=({'15-2':'https://victoriacookware.com/pages/grain-grinder-instructions','17-1':'https://www.homedepot.com/p/335926471','23-3':'https://www.masseyferguson.com/en_us/ownership/operator-manuals.html','18-1':'https://www.singer.com/pages/product-manuals-for-singer-pfaff-and-husqvarna-viking-sewing-machines','15-3':'https://www.thewondermill.com/'})[g.id];
const selectedFiles=manifest.items.filter(f=>f.catalog_id==='LIB-061' && !f.build_host_only && f.selected);
const docs=selectedFiles.filter(f=>!f.resource_only);
const rows=equipment.models.map(m=>({...m,documents:docs.filter(f=>f.models.includes(m.id)).map(f=>({path:f.original_path,type:f.document_type,source:f.source_url,pages:f.pages,notes:f.edition_notes||null})),remaining:remaining.filter(g=>g.id===m.id)}));
Object.assign(equipment,{checked_at:now,documents:docs.length,illustration_assets:selectedFiles.length-docs.length,models_with_any_documentation:rows.filter(m=>m.documents.length).length,models_with_remaining_actions:remaining.length,selected_bytes:selectedFiles.reduce((n,f)=>n+f.bytes,0),remaining,models:rows,files:selectedFiles,local_import_inventory:'content/metadata/local-equipment-import.json',applicability_checks:['John Deere October 2013 edition: match actual tractor PIN/serial/generation.','Drolet Part 1 46231_UA (2024-09-10): pair with appropriate Part 2 and actual stove revision.','All machines: match serial, region and revision before use.']});
status['LIB-061']={status:remaining.length?`Partially acquired — ${docs.length} documents; ${remaining.length} model-specific acquisition actions remain`:`Acquired — ${docs.length} retained documents; further acquisition closed by user; coverage limits retained`,offline_index:'content/library/manuals/LIB-061/index.html',report:'content/metadata/equipment-manuals.json',remaining};
delete status['LIB-065'];
if(manifest.items.some(f=>f.catalog_id==='LIB-065'))throw Error('Unexpected private files require explicit handling');
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const index='content/library/manuals/LIB-061/index.html';
const rel=p=>path.relative(path.dirname(index),p).replaceAll('\\','/');
fs.writeFileSync(index,'<!doctype html><meta charset="utf-8"><title>LIB-061 Equipment manuals</title><style>body{max-width:1200px;margin:2rem auto;padding:1rem;font:17px/1.5 sans-serif}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:.6rem;text-align:left;vertical-align:top}li{margin:.3rem 0}</style><h1>LIB-061 Equipment manuals</h1><p>77 model candidates across 23 categories. '+docs.length+' documents plus '+equipment.illustration_assets+' local illustration assets selected. '+equipment.models_with_any_documentation+' models have some documentation; '+remaining.length+' acquisition gaps remain. Serial number, region and revision must match the actual machine. Parts, cab-only and third-party guides are labeled; these are not 77 complete repair-manual sets.</p><p><a href="'+rel('catalog/remaining-acquisition-report.md')+'">Remaining acquisition backlog and library review</a></p><table><tr><th>Machine / model</th><th>Offline documents</th><th>Still needed</th></tr>'+rows.map(r=>'<tr><td>'+esc(r.category)+'<br><strong>'+esc(r.name)+'</strong></td><td><ul>'+r.documents.map(d=>'<li><a href="'+esc(rel(d.path))+'">'+esc(d.type||'Manufacturer documentation')+(d.pages?' ('+d.pages+' pages)':'')+'</a>'+(d.source?' · <a href="'+esc(d.source)+'">source</a>':'')+(d.notes?'<br>'+esc(d.notes):'')+'</li>').join('')+'</ul>'+(r.documents.length?'':'Not acquired')+'</td><td>'+r.remaining.map(g=>esc(g.needed)).join('<br>')+'</td></tr>').join('')+'</table>');
const importReport={reviewed_at:now,source_directory:'tmp/import',originals_retained:true,files_supplied:files.length,new_registered_files:files.filter(f=>f.action==='registered user import').length,duplicate_files_reused:files.filter(f=>f.action==='existing identical file reused').length,files,remaining,closed_model_actions:['14-4','12-1','07-1','17-2','15-4','23-1','18-3','18-4'],removed_catalog_ids:['LIB-065'],verification_scope:'All imported PDF pages parsed and decoded; cover/title, contents and representative illustrations reviewed. Manufacturer mapping checked for Drolet 46231_UA and Frigidaire A31283301. Not a line-by-line technical audit or device test.'};
write('content/metadata/local-equipment-import.json',importReport);write('content/metadata/equipment-manuals.json',equipment);write('content/metadata/equipment-manuals-stage.json',stage);write('content/metadata/manifest.json',manifest);write('content/metadata/acquisition-status.json',status);audit.checked_at=now;write('content/metadata/file-audit.json',audit);
let materials=fs.readFileSync('catalog/materials.md','utf8').split(/\r?\n/).filter(l=>!l.startsWith('| LIB-065 |')).join('\n');
materials=materials.replace('Updated 2026-11-20.','Updated 2026-11-25.');fs.writeFileSync('catalog/materials.md',materials);
const summary=read('content/metadata/remaining-acquisition-summary.json');
summary.unavailable_or_user_dependent=[...((decisions.closed_catalog_requests||[]).includes('LIB-039')?[]:['LIB-039: exact Thayer field guide; Lee Peterson alternative acquired']),...(remaining.length?[`LIB-061: ${remaining.length} model-specific acquisition actions; see backlog`]:[])];
summary.lib061_followup={...summary.lib061_followup,documents:docs.length,selected_bytes:equipment.selected_bytes,remaining_model_actions:remaining.length,updated_at:now};
if(summary.lib061_followup.selected_bytes_after_followup){summary.lib061_followup.initial_selected_bytes_after_followup=summary.lib061_followup.selected_bytes_after_followup;delete summary.lib061_followup.selected_bytes_after_followup;}
summary.local_equipment_import={files_supplied:files.length,new_registered_files:importReport.new_registered_files,duplicate_files_reused:importReport.duplicate_files_reused,inventory:'content/metadata/local-equipment-import.json'};
const total=manifest.items.filter(f=>f.selected&&!f.build_host_only).reduce((n,f)=>n+f.bytes,0);
summary.current_selected_bytes=total;summary.current_completed_bytes=manifest.items.reduce((n,f)=>n+f.bytes,0);summary.current_updated_at=now;write('content/metadata/remaining-acquisition-summary.json',summary);
const profile=read('image/profiles/pi1b.json');profile.storage.measured_selected_library_bytes=total;write('image/profiles/pi1b.json',profile);
const mapBytes=manifest.items.filter(f=>f.selected&&!f.build_host_only&&['LIB-003','LIB-004','LIB-005'].includes(f.catalog_id)).reduce((n,f)=>n+f.bytes,0);
const zimBytes=manifest.items.filter(f=>f.selected&&!f.build_host_only&&f.media_type==='application/x-zim').reduce((n,f)=>n+f.bytes,0);
const cells={'Manuals, textbooks, literature and offline web references':((total-mapBytes-zimBytes)/1e9).toFixed(3)+' GB','**Selected library payload**':'**'+(total/1e9).toFixed(3)+' GB**','**Library plus OS reservation**':'**'+(total/1e9+6).toFixed(3)+' GB**','**Remaining below ceiling after OS reservation**':'**'+(42-total/1e9).toFixed(3)+' GB**'};
materials=materials.split('\n').map(l=>{const c=l.split('|');if(cells[c[1]?.trim()])c[2]=' '+cells[c[1].trim()]+' ';return c.join('|');}).join('\n');fs.writeFileSync('catalog/materials.md',materials);
console.log(JSON.stringify({supplied:files.length,new_files:importReport.new_registered_files,duplicates:importReport.duplicate_files_reused,selected_documents:docs.length,selected_assets:equipment.illustration_assets,remaining_actions:remaining.length,selected_bytes:total,completed_bytes:summary.current_completed_bytes},null,2));
