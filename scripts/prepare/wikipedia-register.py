"""Register a verified focused archive and update its catalog/report references."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[2]
def read(name): return json.loads((ROOT/name).read_text(encoding='utf-8'))
def write(name,value): (ROOT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def replace(name,before,after):
    p=ROOT/name;s=p.read_text(encoding='utf-8')
    if before not in s:
        if after in s:return
        raise RuntimeError('Expected text not found: '+name)
    p.write_text(s.replace(before,after),encoding='utf-8')

def register():
    result=read('content/metadata/wikipedia-focused-summary.json')
    assert result['zim_checksum_verified'] and result['all_articles_readback_verified'] and not result['broken_local_links']
    assert result['zim_bytes'] < result['budget_bytes']
    selection=read('content/metadata/wikipedia-selection.json')
    count=result['article_count']; size=f"{result['zim_bytes']/1e6:.2f} MB"
    status=f'Acquired — {count:,} focused articles; {size} indexed ZIM verified; full original retained and excluded; Pi reader test pending'
    manifest=read('content/metadata/manifest.json')
    manifest['items']=[x for x in manifest['items'] if not (x['catalog_id']=='LIB-001' and x.get('wikipedia_variant')=='focused')]
    for item in manifest['items']:
        if item['catalog_id']=='LIB-001':
            item['selected']=False
            item['wikipedia_variant']='full_nopic'
    manifest['items'].append({'catalog_id':'LIB-001','title':f'apocalyPI focused Wikipedia — {count:,} full articles, June 2026','source_url':'https://download.kiwix.org/zim/wikipedia/wikipedia_en_all_nopic_2026-06.zim','acquired_at':result['completed_at'],'original_path':result['zim_path'],'curated_path':result['zim_path'],'derived_from':result['source'],'bytes':result['zim_bytes'],'sha256':result['zim_sha256'],'media_type':'application/x-zim','usage_terms':'Wikipedia contributors, CC BY-SA 4.0 unless otherwise noted; source revision attribution and full license retained in archive','offline_verification':'ZIM checksum, SHA256, every article readback, full-text index and local links verified; Pi reader test pending','image_inclusion':'No identification images; extracted from no-picture edition','selected':True,'wikipedia_variant':'focused','article_count':count,'selection_file':'content/metadata/wikipedia-selection.json'})
    write('content/metadata/manifest.json',manifest)
    states=read('content/metadata/acquisition-status.json')
    states['LIB-001']={'status':status,'progress_file':'content/metadata/wikipedia-progress.json','selection_file':'content/metadata/wikipedia-selection.json','focused_summary':'content/metadata/wikipedia-focused-summary.json'}
    write('content/metadata/acquisition-status.json',states)
    profile=read('image/profiles/pi1b.json')
    profile['content'].update({'wikipedia_variant':'focused_full_articles_nopic','include_focused_wikipedia':True,'focused_wikipedia_path':result['zim_path'],'wikipedia_selection_manifest':'content/metadata/wikipedia-selection.json','wikipedia_pruning':'Non-destructive extraction authorized 2026-11-25; acquired full source retained'})
    write('image/profiles/pi1b.json',profile)
    p=ROOT/'catalog/materials.md';s=p.read_text(encoding='utf-8')
    lines=s.splitlines()
    for i,line in enumerate(lines):
        if line.startswith('| LIB-001 |'):
            c=line.split('|');c[4]=f' ZIM; {count:,} focused articles; {size}; 52.69 GB full source retained on build host ';c[5]=' '+status+' ';lines[i]='|'.join(c)
    p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    replace('catalog/materials.md','Do not delete it or download a replacement yet.','Preserve this source archive; the focused subset below is selected for the image instead.')
    replace('catalog/materials.md','Prepare an explicit article list against that policy before any subset build. The planned replacement is a focused English Wikipedia selection with full articles and useful illustrations, provisionally capped at 10 GB.',f'The [completed article selection](wikipedia-selection-report.md) contains {count:,} full articles in a {size} searchable ZIM, within the 10 GB allowance. The [portable HTML index](../{result["portable_html_path"]}/index.html) is also available. This extraction uses the existing no-picture edition; useful identification illustrations remain a future enhancement.')
    replace('catalog/materials.md','Exact article selection and measured size remain pending.','Exact titles, topic mappings, sizes and hashes are recorded in `content/metadata/wikipedia-selection.json`; package measurements and checks are in `content/metadata/wikipedia-focused-summary.json`. Only the ZIM is selected for the image; HTML is an alternative copy on the build host.')
    replace('docs/image-build.md','Plan a focused full-article replacement with useful illustrations, provisionally capped at 10 GB; exact selection and build method are pending.',f'The focused replacement has been extracted from the acquired no-picture edition: {count:,} full articles in a {size} indexed ZIM, within the 10 GB allowance. The profile selects this ZIM; the portable HTML alternative remains on the build host. Identification illustrations remain a future enhancement.')
    replace('docs/image-build.md','Exact article selection and validation remain pending before a subset build.','The [selection report](../catalog/wikipedia-selection-report.md) records the completed article selection, measured storage and package validation. Raspberry Pi reader/runtime verification remains pending.')
    replace('catalog/wikipedia-topics-review.md','The next preparation step is an explicit article list mapped to these IDs, with exact-title/edition checks, prerequisite review, image availability, attribution and measured storage.',f'Article selection and non-destructive extraction were completed on 2026-11-25: see the [selection report](wikipedia-selection-report.md), [explicit title list](wikipedia-articles.txt) and `content/metadata/wikipedia-selection.json`. The {count:,} full articles are packaged as a {size} indexed ZIM with preserved revision attribution and an offline license.')
    replace('catalog/wikipedia-topics-review.md','This records approved topic scope, not a completed article selection or archive build.','This records approved topic scope; the completed article selection and archive measurements are in the [selection report](wikipedia-selection-report.md).')
    replace('catalog/wikipedia-topics-review.md','No archive has been pruned, extracted or rebuilt as part of this topic review.','The user subsequently authorized article collection on 2026-11-25. A focused archive has been built without modifying the acquired full archive. The source is the no-picture edition; illustrated identification coverage is not supplied by this extraction.')
    replace('scripts/README.md','exact article selection and subset building remain pending.','the explicit article list and extraction scripts now produce the focused ZIM and HTML alternative. See `catalog/wikipedia-selection-report.md` for measured storage and verification.')
    report=f'''# Wikipedia article selection and collection

Completed 2026-11-25. Applied the [approved topic policy](wikipedia-topics-review.md): N01–N30 included, Q01–Q22 bounded as reviewed, X01–X22 excluded by default. Selection is an explicit allowlist; no category or link recursion. No biographies, entertainment catalogs, weapon manufacturing or military tactics were added. The core is general-purpose; geography, owned equipment and household-specific extensions remain deferred.

## Collected files and storage

| Artifact | Measured bytes | Decimal MB | Role |
| --- | ---: | ---: | --- |
| Indexed ZIM | {result['zim_bytes']:,} | {result['zim_bytes']/1e6:.2f} | Selected for the 64 GB image |
| Portable HTML, assets and license | {result['portable_html_bytes']:,} | {result['portable_html_bytes']/1e6:.2f} | Alternative on the build host |
| Both output formats | {result['zim_bytes']+result['portable_html_bytes']:,} | {(result['zim_bytes']+result['portable_html_bytes'])/1e6:.2f} | Actual collected payload on build host |
| Original source ZIM | {result['source_bytes']:,} | {result['source_bytes']/1e6:.2f} | Preserved, excluded from image |

The indexed ZIM occupies {result['zim_bytes']/1e9:.4f} GB ({result['zim_bytes']/1024**2:.2f} MiB), {100*result['zim_bytes']/result['budget_bytes']:.2f}% of the provisional 10 GB Wikipedia allowance. These are file lengths; filesystem allocation and the eventual SD-card filesystem add overhead. Build tools and metadata are separate from the collected payload.

- [Portable topic index and title filter](../{result['portable_html_path']}/index.html)
- [Searchable ZIM](../{result['zim_path']})
- [Explicit requested titles by topic](wikipedia-articles.txt)
- [Resolved article inventory, hashes and topic mappings](../content/metadata/wikipedia-selection.json)
- [Machine-readable measurements and verification](../content/metadata/wikipedia-focused-summary.json)
- [Omitted Wikipedia link targets](../content/metadata/wikipedia-omitted-links.json)

## Content and verification

Collected **{count:,} unique full articles**, with zero unresolved requested titles. Native ZIM redirects and HTML section redirects were resolved before deduplication. Retained basic science and health prerequisites; reviewed potentially ambiguous names and selected the relevant subject articles. Every retained topic ID has coverage in the table below. Repeated topic assignments share a single article.

Preserved article text, references, tables and embedded styles. Adapted the page shell, navigation and links, removed scripts and replaced unavailable source media with a visible notice. Each article retains its exact source revision attribution. The complete CC BY-SA 4.0 license is included offline. A topic index, title filter and ZIM full-text search support discovery.

Validated the finished ZIM's internal checksum, SHA256, every article's readback hash, full-text index and {result['local_links_checked']:,} local links, with **zero broken local file links**. Source archive length and modification time were unchanged. Original full archive: {result['source_bytes']:,} bytes. ZIM SHA256: `{result['zim_sha256']}`.

This is the **no-picture edition**. No identification photographs or diagrams were added; use the separate illustrated guides for identification. {len(result['unavailable_source_media'])} media references could not be supplied by the source archive. Links to omitted articles and external references are visibly marked as online; their destination pages were not collected. This is a focused reference, not a closed copy of every cited source. Pi 1 Kiwix-reader performance and the final image remain untested.

## Coverage by approved topic

| ID | Topic | Retained articles |
| --- | --- | ---: |
'''
    policy=(ROOT/'catalog/wikipedia-topics-review.md').read_text(encoding='utf-8')
    for line in policy.splitlines():
        if line.startswith('| N') or line.startswith('| Q'):
            cols=line.split('|');topic=cols[1].strip()
            if topic in result['topics']:report+=f'| {topic} | {cols[2].strip()} | {result["topics"][topic]} |\n'
    report+='''
## Reproduction

Use the bundled Python runtime and project-local libraries in `build/tools/python` (versions pinned in `scripts/prepare/wikipedia-requirements.txt`). From the project root, run `scripts/prepare/wikipedia-select.py`, then `scripts/prepare/wikipedia-package.py`, then `scripts/verify/wikipedia-focused.py`, then `scripts/prepare/wikipedia-register.py`, then `node scripts/collect/organize.mjs`. The packaging step expects the saved CC license text in `downloads/software/cc-by-sa-4.0-legalcode.txt`. Do not run concurrent manifest writers. Regenerating the selection must be followed by packaging before registration.
'''
    (ROOT/'catalog/wikipedia-selection-report.md').write_text(report,encoding='utf-8')
    print(status)

if __name__=='__main__':register()
