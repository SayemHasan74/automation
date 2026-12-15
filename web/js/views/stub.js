import {
  h
} from '../dom.js';
import {
  label
} from '../format.js';
export function view(route) {
  return {
    node: h('section', {}, h('h1', {}, label(route.view)), h('div', {
      class: 'panel'
    }, h('p', {}, 'Coming in the next step')))
  };
}
