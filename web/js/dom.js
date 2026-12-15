/** Safe DOM construction: every child string becomes a text node. */
export function h(tag, props = {}, ...children) {
  const svgTags = new Set(['svg', 'rect', 'line', 'path', 'circle', 'polyline', 'text', 'title']);
  const node = svgTags.has(tag) ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined) continue;
    if (key === 'class') node.setAttribute('class', value);
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2)
      .toLowerCase(), value);
    else if (key === 'style' && typeof value === 'object') {
      for (const [name, setting] of Object.entries(value)) node.style.setProperty(name.replace(/[A-Z]/g, m =>
        '-' + m.toLowerCase()), setting);
    } else if (['value', 'checked', 'disabled', 'hidden', 'selected', 'controls', 'multiple', 'download', 'muted', 'loop', 'autoplay', 'open']
      .includes(key)) node[key] = value;
    else node.setAttribute(key, String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child !== null && child !== undefined && child !== false) node.append(typeof child === 'object' ?
      child : document.createTextNode(String(child)));
  }
  return node;
}
export const text = (node, value) => {
  const next = String(value ?? '');
  if (node.textContent !== next) node.textContent = next;
};
export function keyed(host, items, key, create, update) {
  const old = new Map([...host.children].map(n => [n.dataset.key, n]));
  let previous = null;
  for (const item of items) {
    const id = String(key(item));
    const node = old.get(id) || create(item);
    node.dataset.key = id;
    update?.(node, item);
    const desired = previous ? previous.nextSibling : host.firstChild;
    if (node !== desired) host.insertBefore(node, desired);
    previous = node;
    old.delete(id);
  }
  for (const node of old.values()) node.remove();
}
export function field(label, control, hint) {
  const target = control.matches?.('input,select,textarea') ? control : control.querySelector?.(
    'input,select,textarea');
  const id = target ? (target.id || 'field-' + (globalThis.crypto?.randomUUID?.() || Math.random().toString(36).slice(2))) : null;
  if (target) target.id = id;
  return h('div', {
    class: 'field'
  }, id ? h('label', {
    'for': id
  }, label) : h('span', {}, label), control, hint && h('small', {
    class: 'mu'
  }, hint));
}
export const button = (label, action, primary = false) => h('button', {
  type: 'button',
  class: 'btn' + (primary ? ' p' : ''),
  onClick: event => {
    try {
      const result = action(event);
      result?.catch?.(() => {});
    } catch (error) {
      console.error(error);
    }
  }
}, label);
export function readable(value) {
  if (value === null || value === undefined) return h('span', {
    class: 'mu'
  }, 'Not available yet');
  if (Array.isArray(value)) return value.length ? h('ul', {}, value.map(v => h('li', {}, readable(v)))) : h(
    'span', {
      class: 'mu'
    }, 'None');
  if (typeof value === 'object') return h('dl', {}, Object.entries(value).filter(([k]) => !['files',
    'data_json'
  ].includes(k)).map(([k, v]) => [h('dt', {}, k.replaceAll('_', ' ')), h('dd', {}, readable(v))]));
  return h('span', {}, String(value));
}
export function errorPanel(error, retry) {
  return h('div', {
    class: 'form-error',
    role: 'alert'
  }, h('p', {}, error.message || String(error)), button('Retry', retry));
}
