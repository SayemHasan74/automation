import {
  h
} from './dom.js';
/** Parse only SGR. Strip OSC, CSI and other escape controls; return text and classes. */
export function ansiTokens(input) {
  const tokens = [];
  let state = {};
  const source = String(input).replace(/\x1b\][^\x07]*(?:\x07|\x1b\\)/g, '').replace(/\x1b(?!\[)[@-_]/g, '');
  const pattern = /\x1b\[([0-9;?]*)([ -/]*[@-~])/g;
  let from = 0;
  let match;

  function add(text) {
    if (text) tokens.push({
      text,
      classes: Object.entries(state).filter(([, v]) => v !== null && v !== false).map(([k, v]) => k ===
        'fg' ? 'ansi-fg-' + v : 'ansi-' + k)
    });
  }
  while ((match = pattern.exec(source))) {
    add(source.slice(from, match.index));
    if (match[2] === 'm') {
      for (const n of (match[1] || '0').split(';').map(Number)) {
        if (n === 0) state = {};
        else if (n === 1) state.bold = true;
        else if (n === 2) state.dim = true;
        else if (n === 4) state.underline = true;
        else if (n === 22) {
          state.bold = false;
          state.dim = false;
        } else if (n === 24) state.underline = false;
        else if (n >= 30 && n <= 37) state.fg = n - 30;
        else if (n >= 90 && n <= 97) state.fg = n - 90 + 8;
        else if (n === 39) state.fg = null;
      }
    }
    from = pattern.lastIndex;
  }
  add(source.slice(from).replace(/[\x00-\x08\x0b-\x1f\x7f]/g, ''));
  return tokens;
}
export function ansi(input) {
  return h('span', {}, ansiTokens(input).map(v => h('span', {
    class: v.classes.join(' ')
  }, v.text)));
}
