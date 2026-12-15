import {
  h,
  field,
  button,
  text
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  dropdown
} from './dropdown.js';
import {
  modal,
  confirm
} from './modal.js';
import {
  dateTime
} from '../views/manage_shared.js';
export function lineDiff(before, after) {
  const left = String(before).split('\n'),
    right = String(after).split('\n');
  return Array.from({
    length: Math.max(left.length, right.length)
  }, (_, i) => ({
    before: left[i] || '',
    after: right[i] || '',
    changed: left[i] !== right[i]
  }));
}
export async function historyPanel(base, current, restore) {
  const entries = await api(base + '/history');
  return h('section', {
    class: 'panel'
  }, h('h2', {}, 'Saved versions'), !entries.length && h('p', {
    class: 'empty'
  }, 'No earlier saved versions yet.'), entries.map(entry => h('div', {
    class: 'file-row'
  }, h('span', {}, dateTime(entry.time)), h('div', {
    class: 'row'
  }, button('View', async () => {
    const old = await api(base + '/history?version=' + encodeURIComponent(entry.version));
    modal('Saved version compared with current', h('div', {
      class: 'grid g2'
    }, h('div', {}, h('h3', {}, 'Saved'), ...lineDiff(old.content, current).map(line => h('pre', {
      class: 'diff-box ' + (line.changed ? 'before' : '')
    }, line.before))), h('div', {}, h('h3', {}, 'Current'), ...lineDiff(old.content, current).map(line => h('pre', {
      class: 'diff-box ' + (line.changed ? 'after' : '')
    }, line.after)))));
  }), button('Restore', () => confirm('Restore this version?', 'The current file is saved in history before restoring the older version.', async () => {
    await api(base + '/restore', 'POST', {
      version: entry.version
    });
    restore();
  }))))));
}
