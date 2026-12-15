import {
  h,
  field,
  button,
  text
} from '../../dom.js';
import {
  api,
  copy
} from '../../api.js';
import {
  limitState
} from '../../format.js';
import {
  changes
} from '../../components/changes.js';
import {
  confirm
} from '../../components/modal.js';
import {
  asyncTab,
  artifact,
  endpoint
} from './shared.js';
export function view(id) {
  return asyncTab(async ({
    dirty
  }) => {
    const [packaging, platforms] = await Promise.all([artifact(id, 'packaging'), api('/platforms')]);
    const edits = {};
    const reports = h('div');
    const cards = packaging.packages.filter(p => platforms[p.platform]?.enabled).map(pack => {
      const limits = platforms[pack.platform].limits,
        fields = {},
        counters = [];
      const status = h('p', {
          role: 'status'
        }),
        save = button('Save texts', async () => {
          save.disabled = true;
          try {
            await api(endpoint(id) + '/packaging', 'PATCH', {
              packages: {
                [pack.platform]: edits[pack.platform]
              }
            });
            delete edits[pack.platform];
            dirty(Object.keys(edits).length > 0);
            text(status, 'Texts saved');
          } catch (e) {
            text(status, e.message);
          } finally {
            update();
          }
        }, true);

      function update() {
        let over = false;
        for (const item of counters) {
          const value = fields[item.key].value;
          const count = item.key === 'hashtags' ? value.split(/\s+/).filter(Boolean).length : item
            .key === 'keywords' ? value.split(',').map(v => v.trim()).filter(Boolean).join('')
            .length : value.length;
          const state = limitState(value, item.max, count);
          text(item.node,
            `${state.used}${state.max?' / '+state.max:''}${state.over?' · Over the limit':''}`);
          item.node.className = state.className;
          over ||= state.over;
        }
        save.disabled = over;
      }
      const node = h('section', {
        class: 'panel'
      }, h('h2', {}, pack.platform));
      for (const key of ['title', 'caption', 'description', 'keywords', 'hashtags']) {
        if (key === 'title' && pack.platform !== 'youtube') continue;
        const value = Array.isArray(pack[key]) ? pack[key].join(key === 'keywords' ? ', ' : ' ') :
          pack[key] || '';
        const input = h('textarea', {
          value,
          'aria-label': pack.platform + ' ' + key,
          onInput: () => {
            const values = {};
            for (const [k, f] of Object.entries(fields)) values[k] = ['keywords', 'hashtags']
              .includes(k) ? f.value.split(k === 'keywords' ? ',' : /\s+/).map(v => v.trim())
              .filter(Boolean) : f.value;
            edits[pack.platform] = values;
            dirty(true);
            text(status, 'Unsaved changes');
            update();
          }
        });
        fields[key] = input;
        const counter = h('small');
        counters.push({
          key,
          node: counter,
          max: key === 'keywords' ? limits.tags_total_chars_max : limits[key + '_max']
        });
        node.append(field(key, input), h('div', {
          class: 'row between'
        }, counter, button('Copy ' + key, () => copy(input.value))));
      }
      node.append(h('div', {
        class: 'row'
      }, save, button('Copy all', () => copy(Object.entries(fields).map(([k, f]) => k + ': ' +
        f.value).join('\n\n')))), status);
      update();
      return node;
    });
    const feedback = h('textarea', {
      'aria-label': 'Rewrite texts feedback',
      placeholder: 'What should change in the posting texts?'
    });
    async function redo(overwrite = false) {
      try {
        const report = await api(endpoint(id) + '/redo', 'POST', {
          stage: 'packaging',
          feedback: feedback.value,
          overwrite_edits: overwrite
        });
        reports.replaceChildren(changes(report));
        dirty(false);
      } catch (e) {
        if (e.code === 'owner_edits_conflict') confirm('Replace saved text edits?', e.message, () =>
          redo(true));
      }
    }
    return h('div', {
      class: 'stack'
    }, h('div', {
      class: 'grid g2'
    }, cards), packaging.pinned_comment && h('section', {
      class: 'panel'
    }, h('h2', {}, 'Pinned comment'), h('p', {}, packaging.pinned_comment), button(
      'Copy pinned comment', () => copy(packaging.pinned_comment))), h('section', {
      class: 'panel'
    }, h('h2', {}, 'Rewrite texts'), feedback, button('Rewrite texts', () => {
      if (Object.keys(edits).length) confirm('Replace unsaved text edits?',
        'Your unsaved edits will be replaced.', () => redo());
      else redo();
    })), reports);
  });
}
