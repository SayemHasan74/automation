import {
  h
} from '../dom.js';
export function toast(message, kind = 'info') {
  const host = document.querySelector('#toasts');
  if (!host) return;
  const node = h('div', {
    class: 'toast ' + kind,
    role: kind === 'error' ? 'alert' : 'status'
  }, message);
  host.append(node);
  setTimeout(() => node.remove(), 6000);
}
