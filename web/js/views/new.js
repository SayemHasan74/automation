import {
  h
} from '../dom.js';
import {
  jobform
} from '../components/jobform.js';
export function view() {
  const form = jobform();
  return {
    node: h('section', {}, h('h1', {}, 'New video'), h('p', {
      class: 'lead'
    }, 'Describe what you want, or bring a source.'), form.node),
    close: form.close
  };
}
