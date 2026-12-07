// 将 Rime wubi86 词典转换为「汉字 -> 全码」映射
// 用法: node scripts/build-codes.js <dict.yaml> <out.js>
// SPDX-License-Identifier: GPL-3.0-only

const fs = require('fs');
const path = require('path');

const src = process.argv[2];
const out = process.argv[3];
if (!src || !out) {
  console.error('用法: node scripts/build-codes.js <dict.yaml> <out.js>');
  process.exit(1);
}

const text = fs.readFileSync(src, 'utf8');
const lines = text.split(/\r?\n/);
const map = new Map();
let started = false;

for (const line of lines) {
  if (!started) {
    if (line.trim() === '...') started = true;
    continue;
  }
  if (!line || line[0] === '#') continue;
  const cols = line.split('\t');
  if (cols.length < 2) continue;
  const word = cols[0];
  const code = (cols[1] || '').trim().toLowerCase();
  if (Array.from(word).length !== 1) continue;
  const cp = word.codePointAt(0);
  if (cp < 0x4e00 || cp > 0x9fff) continue;
  if (!/^[a-y]{1,4}$/.test(code)) continue;
  const prev = map.get(word);
  if (!prev || code.length > prev.length) map.set(word, code);
}

const keys = Array.from(map.keys()).sort((a, b) => a.codePointAt(0) - b.codePointAt(0));
const obj = {};
for (const k of keys) obj[k] = map.get(k);

fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, 'window.WUBI_CODES=' + JSON.stringify(obj) + ';\n', 'utf8');
console.log('单字条目:', keys.length);
console.log('输出:', out, '大小:', (fs.statSync(out).size / 1024).toFixed(1) + ' KB');
