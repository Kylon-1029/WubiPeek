// 将 WindInput 的 wubi86_chaizi.txt 转换为「字 -> {r:字根数组, c:编码}」
// 用法: node scripts/build-splits.js <wubi86_chaizi.txt> <out.js>
// SPDX-License-Identifier: GPL-3.0-only

const fs = require('fs');
const path = require('path');

const src = process.argv[2];
const out = process.argv[3];
if (!src || !out) {
  console.error('用法: node scripts/build-splits.js <wubi86_chaizi.txt> <out.js>');
  process.exit(1);
}

const lines = fs.readFileSync(src, 'utf8').split(/\r?\n/);
const map = {};

for (const line of lines) {
  if (!line || line[0] === '#') continue;
  const cols = line.split('\t');
  if (cols.length < 3) continue;
  const ch = cols[0].trim();
  if (Array.from(ch).length !== 1) continue;
  const roots = cols[1].trim().split(/\s+/).filter(Boolean);
  const code = (cols[2] || '').trim().toLowerCase();
  if (!roots.length || !/^[a-y]{1,4}$/.test(code)) continue;
  if (map[ch]) continue;
  map[ch] = { r: roots, c: code };
}

fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, 'window.WUBI_SPLITS=' + JSON.stringify(map) + ';\n', 'utf8');
console.log('拆解条目:', Object.keys(map).length);
console.log('输出:', out, '大小:', (fs.statSync(out).size / 1024).toFixed(1) + ' KB');
