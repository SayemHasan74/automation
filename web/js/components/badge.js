import {
  h
} from '../dom.js';
import {
  label
} from '../format.js';
export const badge = status => h('span', {
  class: 'badge b-' + status
}, label(status));
