// Collect immutable upstream source archives, including pinned git submodules.
// No ROMs or console BIOS files are downloaded.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';

const root = path.resolve(import.meta.dirname, '../..');
const directory = path.join(root, 'downloads/software/emulation');
const lockPath = path.join(root, 'image/emulation-sources.lock.json');
const refresh = process.argv.includes('--refresh');
const headers = {'User-Agent': 'apocalyPI-source-collector', Accept: 'application/vnd.github+json'};
async function get(url, json = true) {
  const response = await fetch(url, {headers, signal: AbortSignal.timeout(180000)});
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return json ? response.json() : Buffer.from(await response.arrayBuffer());
}
const projects = [
  ['retropie-setup', 'RetroPie/RetroPie-Setup', 'master'],
  ['emulationstation', 'RetroPie/EmulationStation', 'stable'],
  ['retroarch', 'RetroPie/RetroArch', 'retropie-v1.19.0'],
  ['lr-gambatte', 'libretro/gambatte-libretro', 'master'],
  ['lr-quicknes', 'libretro/QuickNES_Core', 'master'],
  ['lr-genesis-plus-gx', 'libretro/Genesis-Plus-GX', 'master'],
  ['lr-beetle-pce-fast', 'libretro/beetle-pce-fast-libretro', 'master'],
  ['es-theme-carbon', 'RetroPie/es-theme-carbon', 'master'],
];
await fs.mkdir(directory, {recursive: true});
let lock;
try { if (!refresh) lock = JSON.parse(await fs.readFile(lockPath, 'utf8')); } catch (e) { if (e.code !== 'ENOENT') throw e; }
if (!lock) {
  lock = {schema_version: 1, purpose: 'Source cache, not an offline binary package set', projects: []};
  for (const [id, repo, ref] of projects) {
    const commit = await get(`https://api.github.com/repos/${repo}/commits/${ref}`);
    lock.projects.push({id, repo, requested_ref: ref, commit: commit.sha});
  }
  await fs.writeFile(lockPath, JSON.stringify(lock, null, 2) + '\n');
}
const receipts = [];
// Extend existing locks without moving any previously pinned project.
for (const [id, repo, ref] of projects) {
  if (!lock.projects.some(project => project.id === id)) {
    const commit = await get(`https://api.github.com/repos/${repo}/commits/${ref}`);
    lock.projects.push({id, repo, requested_ref: ref, commit: commit.sha});
  }
}
const visited = new Set();
async function collect(id, repo, commit, parent = null, modulePath = null) {
  const key = `${repo}@${commit}`;
  if (visited.has(key)) return;
  visited.add(key);
  const filename = `${repo.replaceAll('/', '--')}-${commit}.tar.gz`;
  const target = path.join(directory, filename);
  const url = `https://codeload.github.com/${repo}/tar.gz/${commit}`;
  const previous = lock.archives?.find(x => x.repo === repo && x.commit === commit);
  let data;
  try { data = await fs.readFile(target); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  if (!data) {
    data = await get(url, false);
    if (data[0] !== 0x1f || data[1] !== 0x8b) throw new Error(`Not a gzip archive: ${url}`);
    await fs.writeFile(target + '.part', data);
    await fs.rename(target + '.part', target);
  }
  const sha256 = crypto.createHash('sha256').update(data).digest('hex');
  if (previous && previous.sha256 !== sha256) throw new Error(`Digest changed: ${filename}`);
  const record = {id, repo, commit, parent, module_path: modulePath, url,
    path: path.relative(root, target).replaceAll('\\', '/'), bytes: data.length, sha256};
  receipts.push(record);
  console.log(`${id}: ${(data.length / 1e6).toFixed(1)} MB ${commit.slice(0, 12)}`);
  const tree = await get(`https://api.github.com/repos/${repo}/git/trees/${commit}?recursive=1`);
  if (tree.truncated) throw new Error(`Incomplete git tree: ${repo}`);
  const modules = tree.tree.filter(x => x.mode === '160000');
  if (!modules.length) return;
  const config = (await get(`https://raw.githubusercontent.com/${repo}/${commit}/.gitmodules`, false)).toString();
  const sections = config.split(/\[submodule [^\]]+\]/).slice(1);
  for (const module of modules) {
    const section = sections.find(s => s.match(/^\s*path\s*=\s*(.+)$/m)?.[1].trim() === module.path);
    const remote = section?.match(/^\s*url\s*=\s*(.+)$/m)?.[1].trim();
    const childRepo = remote?.match(/github\.com[:/]([^/]+\/[^/]+?)(?:\.git)?$/)?.[1];
    if (!childRepo) throw new Error(`Unsupported submodule URL ${repo}: ${remote}`);
    await collect(`${id}/${module.path}`, childRepo, module.sha, key, module.path);
  }
}
for (const project of lock.projects) await collect(project.id, project.repo, project.commit);
lock.archives = receipts;
lock.collected_at = new Date().toISOString();
lock.limitations = ['ARMv6 binaries and Debian dependencies must still be installed on the selected OS.',
  'RetroPie may fetch additional build dependencies; this cache is not a complete offline build environment.'];
await fs.writeFile(lockPath, JSON.stringify(lock, null, 2) + '\n');
await fs.writeFile(path.join(directory, 'SHA256SUMS'), receipts.map(x => `${x.sha256}  ${path.basename(x.path)}`).join('\n') + '\n');
console.log(`Collected ${receipts.length} archives; ${(receipts.reduce((n, x) => n + x.bytes, 0) / 1e6).toFixed(1)} MB.`);
