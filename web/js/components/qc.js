import {
  h
} from '../dom.js';
export function qualityChecks(report = {}) {
  const checks = Array.isArray(report.checks) ? report.checks : [];
  const warnings = [...new Set((report.warnings || []).map(w => typeof w === 'string' ? w : w.message ||
    String(w)))];
  return h('div', {
    class: 'quality-checks'
  }, checks.length ? h('ul', {}, checks.map(check => h('li', {
      class: check.severity === 'warn' ? 'wa' : check.severity === 'error' ? 'er' : ''
    }, h('span', {
      'aria-hidden': true
    }, check.severity === 'ok' ? '✓ ' : check.severity === 'skipped' ? '– ' : '! '), check.message ||
    check.name.replaceAll('_', ' ')))) : h('p', {
    class: 'mu'
  }, 'Quality checks appear after rendering.'), h('p', {
    class: 'wa'
  }, `${warnings.length} warnings`), warnings.length > 0 && h('ul', {
    class: 'wa'
  }, warnings.map(w => h('li', {}, w))));
}
