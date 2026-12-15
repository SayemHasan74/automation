import {
  h
} from '../dom.js';
export function progress() {
  const fill = h('i');
  const node = h('div', {
    class: 'bar',
    role: 'progressbar',
    'aria-valuemin': 0,
    'aria-valuemax': 100
  }, fill);
  return {
    node,
    update(value) {
      fill.style.width = value + '%';
      node.setAttribute('aria-valuenow', value);
    }
  };
}
