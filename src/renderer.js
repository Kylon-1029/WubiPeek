// SPDX-License-Identifier: GPL-3.0-only

(function () {
  'use strict';

  var ZONE_NAMES = { 1: '横', 2: '竖', 3: '撇', 4: '捺', 5: '折' };
  var ROWS = [
    ['Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P'],
    ['A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L'],
    ['Z', 'X', 'C', 'V', 'B', 'N', 'M']
  ];

  var overlay = document.getElementById('overlay');
  var board = document.getElementById('board');
  var result = document.getElementById('result');
  var search = document.getElementById('search');
  var clearBtn = document.getElementById('clear');

  var keyEls = new Map();
  var tipEl = null;
  var debounceTimer = null;

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function isHan(ch) {
    var cp = ch.codePointAt(0);
    return cp >= 0x4e00 && cp <= 0x9fff;
  }

  /* ---------- 悬停浮层 ---------- */
  function showTip(anchor, letter, data) {
    hideTip();
    tipEl = make('div', 'key-tip');

    var head = make('div', 'tip-head');
    head.append(make('span', 'tip-code', letter));
    head.append(make('span', 'tip-zone', ZONE_NAMES[data.zone] + '区 · ' + data.zone + data.pos + '位'));
    tipEl.append(head);

    tipEl.append(make('div', 'tip-mnemonic', data.mnemonic));

    var roots = make('div', 'tip-roots');
    for (var i = 0; i < data.roots.length; i += 1) {
      roots.append(make('span', 'root-chip', data.roots[i]));
    }
    tipEl.append(roots);

    document.body.append(tipEl);

    var rect = anchor.getBoundingClientRect();
    var tipRect = tipEl.getBoundingClientRect();
    var left = rect.left + rect.width / 2 - tipRect.width / 2;
    var top = rect.top - tipRect.height - 10;
    if (top < 8) top = rect.bottom + 10;
    left = Math.max(8, Math.min(left, window.innerWidth - tipRect.width - 8));
    tipEl.style.left = left + 'px';
    tipEl.style.top = top + 'px';
  }

  function hideTip() {
    if (tipEl) {
      tipEl.remove();
      tipEl = null;
    }
  }

  /* ---------- 键盘 ---------- */
  function buildBoard() {
    for (var r = 0; r < ROWS.length; r += 1) {
      var rowEl = make('div', 'kb-row');
      for (var c = 0; c < ROWS[r].length; c += 1) {
        var letter = ROWS[r][c];
        var data = window.WUBI_ROOTS[letter];
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'key';
        btn.dataset.key = letter;

        if (data) {
          btn.classList.add('zone-' + data.zone);
          var head = make('div', 'key-head');
          head.append(make('span', 'key-letter', letter));
          head.append(make('span', 'key-pos', String(data.zone) + String(data.pos)));
          btn.append(head);
          btn.append(make('div', 'key-mnemonic', data.mnemonic));

          var shown = data.roots.slice(0, 4).join(' ');
          if (data.roots.length > 4) shown += ' …';
          btn.append(make('div', 'key-roots', shown));

          btn.setAttribute(
            'aria-label',
            letter + ' 键，' + ZONE_NAMES[data.zone] + '区' + data.pos + '位，口诀：' + data.mnemonic
          );

          (function (node, key, keyData) {
            node.addEventListener('mouseenter', function () {
              showTip(node, key, keyData);
            });
            node.addEventListener('mouseleave', hideTip);
            node.addEventListener('focus', function () {
              showTip(node, key, keyData);
            });
            node.addEventListener('blur', hideTip);
          })(btn, letter, data);
        } else {
          btn.classList.add('key--special');
          var specialHead = make('div', 'key-head');
          specialHead.append(make('span', 'key-letter', letter));
          btn.append(specialHead);
          btn.append(make('div', 'key-mnemonic', '万能键'));
          btn.setAttribute('aria-label', 'Z 键，万能键或学习键，不属于五笔字根');
        }

        keyEls.set(letter, btn);
        rowEl.append(btn);
      }
      board.append(rowEl);
    }
  }

  /* ---------- 搜索与高亮 ---------- */
  function resetHits() {
    keyEls.forEach(function (btn) {
      btn.classList.remove('is-hit');
      btn.style.removeProperty('--hit-order');
      var badge = btn.querySelector('.hit-badge');
      if (badge) badge.remove();
    });
  }

  function highlightCode(code) {
    var positions = new Map();
    Array.from(code).forEach(function (letter, index) {
      var key = letter.toUpperCase();
      if (!positions.has(key)) positions.set(key, []);
      positions.get(key).push(index + 1);
    });

    positions.forEach(function (indices, key) {
      var btn = keyEls.get(key);
      if (!btn) return;
      btn.classList.add('is-hit');
      btn.style.setProperty('--hit-order', String(indices[0] - 1));
      var badge = make('span', 'hit-badge', indices.join('·'));
      badge.setAttribute('aria-hidden', 'true');
      btn.append(badge);
    });
  }

  function renderIdle() {
    result.classList.add('is-message');
    result.replaceChildren();
    result.append(make('p', 'res-hint', '点击上方搜索框，输入一个汉字，查看五笔编码与字根拆解。'));
  }

  function renderMessage(title, sub) {
    result.classList.add('is-message');
    result.replaceChildren();
    var box = make('div', 'res-empty');
    box.append(make('p', 'res-empty-title', title));
    if (sub) box.append(make('p', 'res-empty-sub', sub));
    result.append(box);
  }

  function renderResult(ch, code, roots, extraNote) {
    result.classList.remove('is-message');
    result.replaceChildren();

    var head = make('div', 'res-head');
    head.append(make('div', 'res-char', ch));

    var codeWrap = make('div', 'res-code');
    Array.from(code).forEach(function (letter, index) {
      var cell = make('div', 'code-cell');
      cell.append(make('span', 'code-idx', String(index + 1)));
      cell.append(make('span', 'code-letter', letter.toUpperCase()));
      codeWrap.append(cell);
    });
    head.append(codeWrap);

    var meta = make('div', 'res-meta');
    meta.append(make('span', null, '编码 ' + code.length + ' 码'));
    if (extraNote) meta.append(make('span', 'res-note', extraNote));
    head.append(meta);
    result.append(head);

    if (roots && roots.length) {
      var splitSteps = make('div', 'split-steps');
      roots.forEach(function (root, index) {
        var key = (code.charAt(index) || '').toUpperCase();
        var data = window.WUBI_ROOTS[key];
        var item = make('div', 'split-item');
        item.append(make('span', 'split-idx', String(index + 1)));
        item.append(make('span', 'split-glyph', root));
        item.append(make('span', 'split-key', key));
        if (data) {
          item.append(make('span', 'split-zone', ZONE_NAMES[data.zone] + '区 ' + data.zone + data.pos));
        }
        splitSteps.append(item);
        if (index < roots.length - 1) splitSteps.append(make('span', 'split-arrow', '→'));
      });
      result.append(splitSteps);
      return;
    }

    var steps = make('ol', 'code-steps');
    Array.from(code).forEach(function (letter, index) {
      var key = letter.toUpperCase();
      var data = window.WUBI_ROOTS[key];
      var li = make('li', 'code-step');
      li.append(make('span', 'step-idx', String(index + 1)));
      li.append(make('span', 'step-key', key));
      if (data) {
        li.append(make('span', 'step-zone', ZONE_NAMES[data.zone] + '区 ' + data.zone + data.pos));
        li.append(make('span', 'step-roots', data.roots.slice(0, 5).join(' ')));
      }
      steps.append(li);
    });
    result.append(steps);
  }

  function runSearch() {
    var raw = search.value.trim();
    clearBtn.hidden = raw.length === 0;
    resetHits();

    if (!raw) {
      renderIdle();
      return;
    }

    var hanChars = Array.from(raw).filter(isHan);
    if (hanChars.length === 0) {
      renderMessage('请输入一个汉字', '例如：想、键、五、笔');
      return;
    }

    var ch = hanChars[0];
    var split = window.WUBI_SPLITS && window.WUBI_SPLITS[ch];
    var code = split ? split.c : (window.WUBI_CODES ? window.WUBI_CODES[ch] : null);
    if (!code) {
      renderMessage('「' + ch + '」暂未收录', '码表覆盖常用汉字，可换一个字试试');
      return;
    }

    var note = hanChars.length > 1 ? '仅取第一个字「' + ch + '」' : '';
    highlightCode(code);
    renderResult(ch, code, split ? split.r : null, note);
  }

  /* ---------- 事件 ---------- */
  search.addEventListener('input', function () {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(runSearch, 90);
  });

  clearBtn.addEventListener('click', function () {
    search.value = '';
    clearBtn.hidden = true;
    resetHits();
    renderIdle();
    search.focus();
  });

  var quitBtn = document.getElementById('quit');
  if (quitBtn) {
    quitBtn.addEventListener('click', function () {
      if (window.overlay) window.overlay.quit();
    });
  }

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      event.preventDefault();
      if (window.overlay) window.overlay.hide();
    }
  });

  /* ---------- 浮层生命周期 ---------- */
  if (window.overlay) {
    window.overlay.onShown(function () {
      overlay.classList.remove('is-hiding');
      overlay.classList.add('is-visible');
      hideTip();
      search.value = '';
      clearBtn.hidden = true;
      resetHits();
      renderIdle();
      search.focus();
    });

    window.overlay.onHiding(function () {
      overlay.classList.add('is-hiding');
      overlay.classList.remove('is-visible');
    });

    window.overlay.onShortcutFailed(function (accelerator) {
      renderMessage('快捷键 ' + accelerator + ' 注册失败', '可能被其他程序占用，请关闭冲突程序后重启应用');
    });

    window.overlay.onQuitShortcutFailed(function (accelerator) {
      console.warn('退出快捷键注册失败:', accelerator);
    });
  }

  buildBoard();
  renderIdle();
})();
