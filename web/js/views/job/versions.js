import {
  h,
  field,
  button,
  readable
} from '../../dom.js';
import {
  api
} from '../../api.js';
import {
  dropdown
} from '../../components/dropdown.js';
import {
  confirm
} from '../../components/modal.js';
import {
  changes
} from '../../components/changes.js';
import {
  asyncTab,
  endpoint
} from './shared.js';
export function view(id) {
  return asyncTab(async () => {
    const [versions, job] = await Promise.all([api(endpoint(id) + '/versions'), api(endpoint(id))]);
    const names = [...new Set(versions.map(v => v.stage))],
      report = h('div'),
      from = dropdown([]),
      to = dropdown([]),
      stage = dropdown(names, names[0], fill);

    function fill() {
      const rows = versions.filter(v => v.stage === stage.value && v.done);
      from.replaceChildren(...rows.map(v => h('option', {
        value: v.version
      }, 'v' + v.version)));
      to.replaceChildren(...rows.map(v => h('option', {
        value: v.version
      }, 'v' + v.version)));
      if (rows.length) to.value = rows.at(-1).version;
    }
    fill();
    const rows = names.map(name => h('section', {
      class: 'panel'
    }, h('h2', {}, name.replaceAll('_', ' ')), versions.filter(v => v.stage === name).map(v => h(
      'div', {
        class: 'file-row'
      }, h('span', {},
        `v${v.version}${v.pinned?' · pinned':''}${job.pipeline.find(s=>s.stage===name)?.version===v.version?' · current':''} · ${v.created||'Unknown date'} · ${v.patched?'Owner edit':'Pipeline run'}`
      ), v.done && button('Use this version', () => confirm('Use saved version?',
        `Use ${name} v${v.version}? Later steps may need updating.`, async () => {
          await api(endpoint(id) + '/use', 'POST', {
            stage: name,
            version: v.version
          });
          report.replaceChildren(h('p', {
            class: 'success'
          }, 'Saved version selected. Later steps are queued for checking.'));
        }))))));
    return h('div', {
      class: 'stack'
    }, !names.length && h('p', {
      class: 'empty'
    }, 'No stage versions yet.'), h('section', {
      class: 'panel'
    }, h('h2', {}, 'Compare versions'), h('div', {
      class: 'grid g3'
    }, field('Stage', stage), field('Before', from), field('After', to)), button('Compare',
      async () => {
        const result = await api(endpoint(id) +
          `/diff?stage=${stage.value}&a=${from.value}&b=${to.value}`);
        report.replaceChildren(changes(result));
      }), report), rows);
  });
}
