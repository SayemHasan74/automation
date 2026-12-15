import {
  h
} from '../dom.js';
export function dropdown(options, value = '', change = () => {}) {
  const select = h('select', {
    onChange: () => change(select.value)
  }, options.map(o => h('option', {
    value: typeof o === 'string' ? o : o.value
  }, typeof o === 'string' ? o : o.label)));
  select.value = value;
  return select;
}
