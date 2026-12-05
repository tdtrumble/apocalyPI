import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { inflateRawSync } from 'node:zlib';
import { spawnSync } from 'node:child_process';

const shelf = JSON.parse(fs.readFileSync('catalog/literature.json', 'utf8'));
const manifestPath = 'content/metadata/manifest.json';
const statusPath = 'content/metadata/acquisition-status.json';
const mirror = 'https://gutenberg.pglaf.org';
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]/g, '');
const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;');

// Read every ZIP member to catch truncation and invalid compression, then require
// EPUB-specific structure rather than accepting any file beginning with PK.
function validateEpub(data) {
  const end = data.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  if (end < 0) throw new Error('EPUB has no ZIP directory');
  const count = data.readUInt16LE(end + 10);
  let offset = data.readUInt32LE(end + 16);
  const members = new Map();
  for (let i = 0; i < count; i++) {
    if (data.readUInt32LE(offset) !== 0x02014b50) throw new Error('Invalid ZIP directory');
    const method = data.readUInt16LE(offset + 10), size = data.readUInt32LE(offset + 20);
    const unpackedSize = data.readUInt32LE(offset + 24), local = data.readUInt32LE(offset + 42);
    const nameLength = data.readUInt16LE(offset + 28);
    const name = data.subarray(offset + 46, offset + 46 + nameLength).toString('utf8');
    if (data.readUInt32LE(local) !== 0x04034b50) throw new Error('Invalid ZIP member');
    const start = local + 30 + data.readUInt16LE(local + 26) + data.readUInt16LE(local + 28);
    const compressed = data.subarray(start, start + size);
    const body = method === 0 ? compressed : method === 8 ? inflateRawSync(compressed) : null;
    if (!body || body.length !== unpackedSize) throw new Error('Invalid EPUB member: ' + name);
    members.set(name, body);
    offset += 46 + nameLength + data.readUInt16LE(offset + 30) + data.readUInt16LE(offset + 32);
  }
  if (members.get('mimetype')?.toString().trim() !== 'application/epub+zip') throw new Error('Missing EPUB mimetype');
  const container = members.get('META-INF/container.xml')?.toString();
  const packagePath = container?.match(/full-path=["']([^"']+)["']/)?.[1];
  const opf = members.get(packagePath)?.toString();
  if (!opf || !/<(?:\w+:)?spine\b/.test(opf)) throw new Error('Missing EPUB reading order');
  return { zip_members: count, package_path: packagePath, all_members_decompressed: true };
}

async function get(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(90000), headers: { 'User-Agent': 'apocalyPI offline literature collection/1.0' } });
  if (!response.ok) throw new Error(`HTTP ${response.status}: ${url}`);
  return Buffer.from(await response.arrayBuffer());
}

const probe = process.argv.includes('--probe');
let failures = 0;
async function collectBook(book, index) {
  const catalogId = `LIB-${String(72 + index).padStart(3, '0')}`;
  const directory = `content/source/books/${catalogId}`;
  const textUrl = `${mirror}/cache/epub/${book.id}/pg${book.id}.txt`;
  const epubUrl = `${mirror}/cache/epub/${book.id}/pg${book.id}.epub`;
  try {
    const textPath = `${directory}/pg${book.id}.txt`;
    const textData = fs.existsSync(textPath) ? fs.readFileSync(textPath) : await get(textUrl);
    const text = new TextDecoder('utf-8', { fatal: true }).decode(textData);
    const header = text.split(/\*\*\* START OF /i)[0];
    const title = header.match(/^Title:\s*(.+(?:\r?\n[ \t]+\S.*)*)/mi)?.[1]?.replace(/\s+/g, ' ').trim();
    const author = header.match(/^Author:[ \t]*(.+(?:\r?\n[ \t]+\S.*)*)/mi)?.[1]?.replace(/\s+/g, ' ').trim();
    const translator = header.match(/^Translator:[ \t]*(.+(?:\r?\n[ \t]+\S.*)*)/mi)?.[1]?.replace(/\s+/g, ' ').trim() || null;
    console.log(`${catalogId} PG${book.id}: ${title} / ${author}${translator ? ' / translated by ' + translator : ''}`);
    if (probe) return;
    if (!title || !normalize(title).includes(normalize(book.title_probe || book.title))) throw new Error('Edition title does not match selection');
    if (!/^Language:[ \t]*English[ \t]*\r?$/mi.test(header)) throw new Error('Expected an English-language edition');
    if (textData.length < 10000 || !/\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG/i.test(text) || !/\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG/i.test(text)) throw new Error('Missing Gutenberg full-text markers');
    const epubPath = `${directory}/pg${book.id}.epub`;
    const epubData = fs.existsSync(epubPath) ? fs.readFileSync(epubPath) : await get(epubUrl);
    const validation = validateEpub(epubData);
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(textPath, textData);
    fs.writeFileSync(epubPath, epubData);
    const curatedDirectory = `content/library/books/${catalogId}`;
    fs.mkdirSync(curatedDirectory, { recursive: true });
    for (const file of [textPath, epubPath]) fs.copyFileSync(file, `${curatedDirectory}/${path.basename(file)}`);
    // Reload before each registration so unrelated manifest additions are retained.
    const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    for (const [file, data, url, type] of [[textPath, textData, textUrl, 'text/plain'], [epubPath, epubData, epubUrl, 'application/epub+zip']]) {
      const existing = manifest.items.find(item => item.original_path === file);
      if (manifest.items.some(item => item.catalog_id === catalogId && item.gutenberg_id !== book.id)) throw new Error('Catalog ID already assigned');
      const record = { catalog_id: catalogId, title: book.title, author: book.author, edition: title, edition_author: author, translator, gutenberg_id: book.id, catalog_url: `https://www.gutenberg.org/ebooks/${book.id}`, source_url: url, acquired_at: existing?.acquired_at || new Date().toISOString(), original_path: file, curated_path: null, bytes: data.length, sha256: hash(data), media_type: type, usage_terms: 'Project Gutenberg edition; retain included license and notices. See ebook license for reuse terms and territorial applicability.', required_attribution: 'Project Gutenberg; author and translator credited in the downloaded edition', offline_verification: type === 'text/plain' ? 'Strict UTF-8 decoding, title, full-text start/end markers, size, and SHA256 checked; reader review pending' : 'EPUB ZIP members decompressed; mimetype, container, and reading-order package checked; SHA256 recorded; device reader test pending', image_inclusion: 'not included', selected: true, file_validation: type === 'text/plain' ? { utf8: true, gutenberg_markers: true } : validation };
      record.curated_path = `${curatedDirectory}/${path.basename(file)}`;
      record.curated_sha256 = record.sha256;
      if (existing) Object.assign(existing, record); else manifest.items.push(record);
    }
    fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');
    const status = JSON.parse(fs.readFileSync(statusPath, 'utf8'));
    status[catalogId] = { status: 'Acquired — UTF-8 text and EPUB checked; device reader test pending', expected_downloads: 2, errors: [] };
    fs.writeFileSync(statusPath, JSON.stringify(status, null, 2) + '\n');
  } catch (error) { failures++; console.error(`${catalogId}: ${error.message}`); }
}
// Two transfers at most. Registrations above are synchronous and serialized on
// the JS event loop; no manifest read/write pair crosses an await boundary.
const queue = [...shelf.books.entries()];
await Promise.all(Array.from({ length: 2 }, async () => {
  while (queue.length) {
    const [index, book] = queue.shift();
    await collectBook(book, index);
  }
}));
if (!probe) {
  let catalog = fs.readFileSync('catalog/materials.md', 'utf8');
  const rows = shelf.books.map((book, index) => {
    const id = `LIB-${String(72 + index).padStart(3, '0')}`;
    return `| ${id} | Literature | [${book.title} — ${book.author}](https://www.gutenberg.org/ebooks/${book.id}) | UTF-8 text and EPUB; English edition | Pending |`;
  });
  for (const row of rows) if (!catalog.includes(row.split('|')[1].trim() + ' |')) catalog = catalog.replace('\n## Acquisition rules', row + '\n\n## Acquisition rules');
  fs.writeFileSync('catalog/materials.md', catalog);
  const organized = spawnSync(process.execPath, ['scripts/collect/organize.mjs'], { stdio: 'inherit', windowsHide: true });
  if (organized.status !== 0) failures++;
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  const selected = manifest.items.filter(item => item.gutenberg_id && shelf.books.some(book => book.id === item.gutenberg_id));
  let html = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Great literature — apocalyPI</title><style>body{max-width:70em;margin:2em auto;padding:0 1em;font:18px/1.5 Georgia,serif}li{margin:1em 0}small{display:block}</style><h1>Great literature</h1><p>' + esc(shelf.selection_note) + '</p><p><a href="index.html">All acquired materials</a></p><ol>';
  let md = '# Great literature collection\n\n' + shelf.selection_note + '\n\nEnglish texts and historical English translations. Source editions and translators are recorded in the file manifest. Original Gutenberg notices and licenses are retained. Text links work offline without an ebook reader; EPUBs require one. No device image has been built.\n\nSelection reference: [Norwegian Book Clubs survey, as reported by Christchurch City Libraries](https://christchurchcitylibraries.com/Literature/Best/2002/100Meaningful/). This shelf is an editorial selection, not a reproduction of that list.\n\n| ID | Title | Author | Why selected | Gutenberg | Local files |\n| --- | --- | --- | --- | --- | --- |\n';
  for (const [index, book] of shelf.books.entries()) {
    const id = `LIB-${String(72 + index).padStart(3, '0')}`;
    const files = selected.filter(item => item.catalog_id === id);
    html += `<li><strong>${esc(book.title)}</strong> — ${esc(book.author)}<small>${esc(book.reason)}</small>` + files.map(item => `<a href="${esc(path.relative('content/library', item.curated_path || item.original_path).replaceAll('\\', '/'))}">${item.media_type === 'text/plain' ? 'Read text' : 'EPUB'}</a>`).join(' · ') + (files.length ? '' : 'Download pending') + '</li>';
    md += `| ${id} | ${book.title} | ${book.author} | ${book.reason} | [${book.id}](https://www.gutenberg.org/ebooks/${book.id}) | ${files.map(item => `[${path.extname(item.original_path).slice(1)}](../${item.original_path})`).join(', ') || 'Pending'} |\n`;
  }
  fs.writeFileSync('content/library/literature.html', html + '</ol></html>');
  fs.writeFileSync('catalog/literature.md', md);
  console.log(JSON.stringify({ books: shelf.books.length, acquired_files: selected.length, bytes: selected.reduce((total, item) => total + item.bytes, 0), failures }));
}
if (failures) process.exitCode = 1;
