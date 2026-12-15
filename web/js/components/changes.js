import {
  h,
  button
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  diffItems
} from '../format.js';
export function changedWords(before, after) {
  const old = new Set(String(before ?? '').split(/(\s+)/));
  return String(after ?? '').split(/(\s+)/).map(word => old.has(word) ? word : h('mark', {}, word));
}
export function changes(report, style) {
  return h('div', {
    class: 'stack changes-report'
  }, h('p', {
    class: report.changed === false || report.no_change ? 'wa' : ''
  }, report.summary || 'Changes'), (report.suggested_rules || []).map(rule => button('Save as rule: ' +
    rule, () => api('/rules', 'POST', {
      text: rule,
      style
    }))), diffItems(report).map(item => h('article', {
    class: 'panel'
  }, h('h3', {}, item.label), h('div', {
    class: 'grid g2'
  }, h('div', {
    class: 'diff-box before'
  }, h('small', {}, 'Before'), h('p', {}, String(item.before ?? '—')), item.before_url && h(
    'img', {
      class: 'media-image',
      src: item.before_url,
      alt: 'Previous image'
    })), h('div', {
      class: 'diff-box after'
    }, h('small', {}, 'After'), h('p', {}, changedWords(item.before, item.after)), item.after_url &&
    h('img', {
      class: 'media-image',
      src: item.after_url,
      alt: 'Updated image'
    }))))));
}
