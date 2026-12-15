import {
  h,
  field,
  button,
  text
} from '../dom.js';
import {
  dropdown
} from './dropdown.js';
import {
  toggle
} from './switch.js';
export const humanize = key => String(key).replaceAll('_', ' ').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/^./, s => s.toUpperCase());
export function inferSchema(value) {
  if (Array.isArray(value)) return {
    type: 'array',
    items: value.length ? inferSchema(value[0]) : {
      type: 'string'
    }
  };
  if (value && typeof value === 'object') return {
    type: 'object',
    properties: Object.fromEntries(Object.entries(value).map(([k, v]) => [k, inferSchema(v)]))
  };
  return {
    type: typeof value === 'boolean' ? 'boolean' : typeof value === 'number' ? 'number' : 'string'
  };
}
export function patch(before, after) {
  if (JSON.stringify(before) === JSON.stringify(after)) return undefined;
  if (!after || Array.isArray(after) || typeof after !== 'object') return after;
  return Object.fromEntries(Object.entries(after).map(([key, value]) => [key, patch(before?.[key], value)]).filter(([, v]) => v !== undefined));
}
export function tagEditor(values = [], change = () => {}) {
  let tags = [...values];
  const list = h('div', {
      class: 'chips'
    }),
    input = h('input', {
      'aria-label': 'Add item',
      placeholder: 'Type an item'
    });

  function draw() {
    list.replaceChildren(...tags.map((v, i) => h('span', {
      class: 'chip row'
    }, v, button('Remove ' + v, () => {
      tags.splice(i, 1);
      change(tags);
      draw();
    }))));
  }

  function add() {
    const value = input.value.trim();
    if (value && !tags.includes(value)) {
      tags.push(value);
      change(tags);
      draw();
    }
    input.value = '';
  }
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      add();
    }
  });
  draw();
  return h('div', {
    class: 'stack'
  }, list, h('div', {
    class: 'row'
  }, input, button('Add', add)));
}
export async function labels() {
  return fetch('/js/labels.json').then(r => r.json());
}
export function schemaform(schema, current, options = {}) {
  let value = structuredClone(current ?? {}),
    valid = true;
  const rootSchema = options.rootSchema || schema;
  const errors = new Map();
  const node = h('div', {
    class: 'schemaform'
  });
  const changed = () => options.onChange?.(value);

  function resolved(spec) {
    if (spec.$ref) return rootSchema.$defs?.[spec.$ref.split('/').at(-1)] || {};
    if (spec.anyOf) return spec.anyOf.find(s => s.type !== 'null') || {};
    return spec;
  }

  function set(path, next) {
    let object = value;
    for (const key of path.slice(0, -1)) object = object[key] ??= {};
    object[path.at(-1)] = next;
    changed();
  }

  function make(spec, item, path) {
    spec = resolved(spec);
    const key = path.join('.'),
      displayKey = [options.prefix, key].filter(Boolean).join('.'),
      label = options.labels?.[displayKey] || options.labels?.[key] || {},
      title = label.label || spec.title || humanize(path.at(-1) || 'Settings'),
      hint = label.help || spec.description;
    if (spec.type === 'object' && spec.properties) {
      return h('fieldset', {
        class: 'schema-group'
      }, path.length && h('legend', {}, title), ...Object.entries({
        ...spec.properties,
        ...Object.fromEntries(Object.keys(item || {}).filter(k => !spec.properties[k]).map(k => [k, inferSchema(item[k])]))
      }).map(([name, child]) => make(child, item?.[name], [...path, name])));
    }
    if (!path.length) {
      const input = h('textarea', {
          class: 'mono',
          value: JSON.stringify(item, null, 2),
          onInput: () => {
            try {
              value = JSON.parse(input.value);
              valid = true;
              text(error, '');
              changed();
            } catch (e) {
              valid = false;
              text(error, e.message);
            }
          }
        }),
        error = h('p', {
          class: 'error'
        });
      return h('div', {}, input, error);
    }
    const error = h('small', {
      class: 'error',
      'data-error-for': displayKey
    });
    errors.set(displayKey, error);
    let control;
    const custom = options.choices?.[key] || options.choices?.[displayKey];
    if (spec.enum || custom) {
      const choices = (custom || spec.enum).map(v => typeof v === 'object' ? v : {
        value: v,
        label: String(v)
      });
      control = dropdown(choices, item ?? choices[0]?.value, v => set(path, spec.type === 'number' || spec.type === 'integer' ? Number(v) : v));
    } else if (spec.type === 'boolean') control = toggle(title, !!item, v => set(path, v));
    else if (spec.type === 'array' && resolved(spec.items || {}).type === 'string') control = tagEditor(item || [], v => set(path, [...v]));
    else if (spec.type === 'number' || spec.type === 'integer') {
      const slider = /intensity|depth$|volume|gain/.test(key) && spec.minimum !== undefined && spec.maximum !== undefined;
      control = h('input', {
        type: slider ? 'range' : 'number',
        value: item ?? spec.default ?? 0,
        min: spec.minimum ?? spec.exclusiveMinimum,
        max: spec.maximum,
        step: spec.type === 'integer' ? 1 : 'any',
        onInput: e => {
          const n = Number(e.target.value);
          set(path, n);
          text(error, Number.isFinite(n) ? slider ? String(n) : '' : 'Enter a number.');
        }
      });
    } else if (spec.type === 'string' && !spec.format?.includes('json')) {
      const color = /(?:^|\.)colors\./.test(key) || /^#[0-9a-f]{6}$/i.test(item || '');
      control = h(/look|image_style|description|structure_hint|wording|prompt|instructions|line/.test(key) ? 'textarea' : 'input', {
        value: item ?? '',
        type: 'text',
        pattern: spec.pattern,
        onInput: e => set(path, e.target.value)
      });
      if (color) {
        const picker = h('input', {
            type: 'color',
            value: item || '#FFFFFF',
            'aria-label': title + ' colour',
            onInput: e => {
              control.querySelector('input[type=text]').value = e.target.value;
              set(path, e.target.value);
            }
          }),
          hex = control;
        control = h('div', {
          class: 'row'
        }, hex, picker);
      }
    } else {
      const input = h('textarea', {
        class: 'mono',
        value: JSON.stringify(item ?? null, null, 2),
        onInput: () => {
          try {
            set(path, JSON.parse(input.value));
            text(error, '');
            valid = true;
          } catch (e) {
            valid = false;
            text(error, e.message);
          }
        }
      });
      control = h('details', {}, h('summary', {}, 'Advanced — ' + title), input);
    }
    const wrapper = field(spec.type === 'boolean' ? '' : title, control, hint);
    wrapper.dataset.path = displayKey;
    wrapper.append(error);
    if (/image_style$/.test(key)) {
      const count = h('small', {
        class: 'mu'
      }, String(item?.length || 0) + ' characters');
      control.addEventListener('input', e => text(count, e.target.value.length + ' characters'));
      wrapper.append(count);
    }
    const origin = options.origin?.(displayKey);
    if (origin) wrapper.append(h('small', {
      class: 'mu'
    }, 'From ' + origin));
    if (options.reset) wrapper.append(button('Reset to default', () => options.reset(displayKey)));
    return wrapper;
  }
  node.append(make(schema, value, []));
  return {
    node,
    value() {
      if (!valid) throw new Error('Fix the highlighted JSON before saving.');
      if (!node.reportValidity?.() && [...node.querySelectorAll('input')].some(i => !i.checkValidity())) throw new Error('Check the marked values.');
      return structuredClone(value);
    },
    showError(message) {
      let found = false;
      for (const [key, error] of errors)
        if (message.includes(key)) {
          text(error, message);
          found = true;
        } return found;
    }
  };
}
