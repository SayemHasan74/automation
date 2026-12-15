import {
  h
} from '../dom.js';
import {
  toast
} from './toast.js';
export function toggle(label, checked, change) {
  const input = h('input', {
    type: 'checkbox',
    checked,
    onChange: async () => {
      const next = input.checked;
      input.disabled = true;
      try {
        await change(next);
      } catch (error) {
        input.checked = !next;
        toast(error.message, 'error');
      } finally {
        input.disabled = false;
      }
    }
  });
  return h('label', {
    class: 'row'
  }, h('span', {
    class: 'sw'
  }, input, h('span')), label);
}
