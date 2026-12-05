import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const shelf = JSON.parse(fs.readFileSync('catalog/literature.json', 'utf8'));
const manifest = JSON.parse(fs.readFileSync('content/metadata/manifest.json', 'utf8'));
const errors = [];
let bytes = 0;
for (const [index, book] of shelf.books.entries()) {
  const id = `LIB-${String(72 + index).padStart(3, '0')}`;
  const files = manifest.items.filter(item => item.catalog_id === id);
  if (files.length !== 2 || !files.some(item => item.media_type === 'text/plain') || !files.some(item => item.media_type === 'application/epub+zip')) errors.push(`${id}: expected text and EPUB`);
  for (const file of files) {
    if (file.gutenberg_id !== book.id || !file.selected) errors.push(`${id}: incorrect selection metadata`);
    if (!fs.existsSync(file.original_path)) { errors.push(`${id}: missing ${file.original_path}`); continue; }
    const data = fs.readFileSync(file.original_path);
    bytes += data.length;
    if (data.length !== file.bytes || crypto.createHash('sha256').update(data).digest('hex') !== file.sha256) errors.push(`${id}: size/hash mismatch`);
    if (!file.curated_path || !fs.existsSync(file.curated_path)) errors.push(`${id}: missing prepared library copy`);
    else if (crypto.createHash('sha256').update(fs.readFileSync(file.curated_path)).digest('hex') !== file.sha256) errors.push(`${id}: library copy hash mismatch`);
    if (file.media_type === 'text/plain') {
      const text = new TextDecoder('utf-8', { fatal: true }).decode(data);
      if (!/\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG/i.test(text) || !/\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG/i.test(text)) errors.push(`${id}: missing book boundaries`);
    }
  }
}
for (const page of ['content/library/index.html', 'content/library/literature.html']) {
  const html = fs.readFileSync(page, 'utf8');
  for (const match of html.matchAll(/href="([^"]+)"/g)) {
    if (!fs.existsSync(path.resolve(path.dirname(page), match[1]))) errors.push(`${page}: broken link ${match[1]}`);
  }
}
const report = { checked_at: new Date().toISOString(), books: shelf.books.length, expected_files: shelf.books.length * 2, bytes, errors, device_reader_test: 'pending; no image built' };
fs.writeFileSync('content/metadata/literature-audit.json', JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report, null, 2));
if (errors.length) process.exitCode = 1;
