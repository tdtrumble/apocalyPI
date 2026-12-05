// Save only game-title/rank metadata and source links, not publisher article prose.
import fs from 'node:fs/promises';
import path from 'node:path';
const root = path.resolve(import.meta.dirname, '../..');
const sources = [
  ['gb', 'Game Boy', 'Nintendo Life', 'https://www.nintendolife.com/guides/50-best-game-boy-games-of-all-time'],
  ['gbc', 'Game Boy Color', 'Nintendo Life', 'https://www.nintendolife.com/guides/50-best-game-boy-color-gbc-games-of-all-time'],
  ['megadrive', 'Sega Genesis / Mega Drive', 'GamesRadar+', 'https://www.gamesradar.com/best-sega-genesis-games-all-time/'],
  ['snes', 'Super Nintendo', 'Nintendo Life', 'https://www.nintendolife.com/guides/50-best-super-nintendo-snes-games-of-all-time'],
];
function clean(value) {
  return value.replace(/<[^>]*>/g, '').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ').replace(/&quot;/g, '"').replace(/&apos;/g, "'")
    .replace(/\s+/g, ' ').trim();
}
const result = {checked_on: '2026-11-25', method: 'Top ten entries in each linked publisher list; ranks are publisher snapshots, not a combined review-score average. No ROMs acquired.', systems: []};
for (const [id, name, publisher, url] of sources) {
  const response = await fetch(url, {signal: AbortSignal.timeout(60000)});
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  let document = await response.text();
  if (id === 'megadrive') {
    // This publisher's list is paginated; the ten highest ranks span pages 5 and 6.
    for (const page of [5, 6]) {
      const next = await fetch(url + page + '/', {signal: AbortSignal.timeout(60000)});
      if (!next.ok) throw new Error(`${next.status} ${url}${page}/`);
      document += await next.text();
    }
  }
  const games = [];
  for (const heading of document.matchAll(/<h[23]\b[^>]*>([\s\S]*?)<\/h[23]>/gi)) {
    const text = clean(heading[1]);
    const match = text.match(/^(10|[1-9])\.\s+(.+)/);
    if (!match) continue;
    const title = match[2].replace(/\s+(?:GB|GBC|SNES)$/, '').trim();
    games.push({rank: Number(match[1]), title,
      pi1_note: id === 'snes' ? (/Yoshi/.test(title) ? 'Super FX 2: especially demanding; do not promise full speed.' : /Mario RPG/.test(title) ? 'SA-1: especially demanding; do not promise full speed.' : 'Pi 1 speed/accuracy test required.') : 'Hardware test pending.'});
  }
  const unique = [...new Map(games.map(x => [x.rank, x])).values()].sort((a, b) => a.rank - b.rank);
  if (unique.length !== 10) throw new Error(`Expected ten ranked headings, found ${unique.length}: ${url}`);
  result.systems.push({id, name, publisher, source_url: url, games: unique});
}
await fs.writeFile(path.join(root, 'catalog/classic-games.json'), JSON.stringify(result, null, 2) + '\n');
let md = '# Highly rated classic games\n\nChecked November 25, 2026. These are snapshots of each publisher’s top ten, not a universal ranking or an average across critics. Rankings can change. The list contains titles only; add your own ROM files separately.\n\n';
for (const system of result.systems) {
  md += `## ${system.name}\n\nSource: [${system.publisher} ranking](${system.source_url}).\n\n| Rank | Game | Pi 1 note |\n| --- | --- | --- |\n`;
  for (const game of system.games) md += `| ${game.rank} | ${game.title} | ${game.pi1_note} |\n`;
  md += '\n';
}
md += '## First performance checks\n\nTry Tetris or Pokémon on GB/GBC, Sonic the Hedgehog 2 on Genesis, and Super Mario World on SNES before adding more demanding titles. These are test candidates, not measured performance claims. Use no shaders or rewind on the initial Pi 1 setup.\n\nRetroPie identifies Snes9x 2002 as the Pi 0/1 default and warns about speed and accuracy, particularly SFX/SA-1/SFX2 games. See [official SNES guidance](https://github.com/RetroPie/RetroPie-Docs/blob/master/docs/Super-Nintendo-Entertainment-System.md).\n\n[ROM folders and setup](../docs/emulationstation.md).\n';
await fs.writeFile(path.join(root, 'catalog/classic-games.md'), md);
console.log(result.systems.map(x => `${x.name}: ${x.games.map(g => `${g.rank}. ${g.title}`).join('; ')}`).join('\n'));
