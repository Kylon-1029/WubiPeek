// SPDX-License-Identifier: GPL-3.0-only

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const projectRoot = path.resolve(__dirname, '..');
const context = { window: {}, console };
vm.createContext(context);

for (const file of ['roots86.js', 'codes86.js', 'splits86.js']) {
  const source = fs.readFileSync(path.join(projectRoot, 'data', file), 'utf8');
  vm.runInContext(source, context, { filename: file });
}

const payload = {
  version: '86',
  roots: context.window.WUBI_ROOTS,
  codes: context.window.WUBI_CODES,
  splits: context.window.WUBI_SPLITS
};

const output = path.join(projectRoot, 'data', 'wubi86-pyside.json');
fs.writeFileSync(output, JSON.stringify(payload), 'utf8');
console.log(`Wrote ${output} (${fs.statSync(output).size} bytes)`);
