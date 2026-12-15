import {
  h,
  button,
  keyed,
  text,
  errorPanel
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  dropdown
} from './dropdown.js';
import {
  modal
} from './modal.js';
import {
  openFolder
} from './files.js';
export async function approve(job) {
  const host = h('div', {}, h('p', {
    class: 'loading'
  }, 'Loading platforms...'));
  const dialog = modal('Approve video', host);
  try {
    const platforms = await api('/platforms');
    const rows = [];
    const warning = h('p', {
      class: 'wa',
      hidden: true
    }, 'This publishes immediately and I cannot undo it');
    const yes = h('input', {
      'aria-label': 'Type YES to publish',
      placeholder: 'Type YES',
      hidden: true,
      onInput: update
    });
    const confirmButton = button('Confirm', submit, true);
    const result = h('div', {
      class: 'stack',
      'aria-live': 'polite'
    });
    host.replaceChildren(h('p', {
      class: 'mu'
    }, 'Export saves files on this computer. It does not post to any account.'));
    for (const [name, p] of Object.entries(platforms)) {
      if (!p.enabled) continue;
      const selected = h('input', {
        type: 'checkbox',
        checked: true,
        onChange: update
      });
      const modes = dropdown(p.modes.map(m => ({
        value: m,
        label: m === 'export' ? 'Export only' : m.replaceAll('_', ' ')
      })), 'export', update);
      modes.setAttribute('aria-label', name + ' mode');
      for (const option of modes.options)
        if (option.value !== 'export' && !p.configured) option.disabled = true;
      rows.push({
        name,
        p,
        selected,
        modes
      });
      host.append(h('div', {
        class: 'panel'
      }, h('div', {
        class: 'row between'
      }, h('label', {
        class: 'row'
      }, selected, name), modes), !p.configured && h('small', {
        class: 'mu'
      }, 'Not set up yet (Settings). Export is available.')));
    }
    host.append(warning, yes, result, h('div', {
      class: 'row modal-actions'
    }, confirmButton));

    function update() {
      const publicSelected = rows.some(r => r.selected.checked && r.modes.value === 'api_public');
      warning.hidden = yes.hidden = !publicSelected;
      confirmButton.disabled = !rows.some(r => r.selected.checked) || (publicSelected && yes.value !==
        'YES');
    }
    async function submit() {
      confirmButton.disabled = true;
      try {
        await api(`/jobs/${job}/approve`, 'POST', {
          targets: rows.filter(r => r.selected.checked).map(r => ({
            platform: r.name,
            mode: r.modes.value
          })),
          confirm_text: yes.value
        });
        for (const row of rows) {
          row.selected.disabled = true;
          row.modes.disabled = true;
        }
        text(confirmButton, 'Approved');
        const timer = setInterval(async () => {
          if (!dialog.isConnected) {
            clearInterval(timer);
            return;
          }
          try {
            const summary = await api(`/jobs/${job}`);
            const publish = {
              posts: summary.posts || []
            };
            result.replaceChildren(h('p', {}, summary.status === 'published' ?
                'Publishing finished' : summary.last_error || 'Preparing approved outputs...'),
              ...(publish.posts || []).map(row => h('article', {
                class: 'panel'
              }, h('h3', {}, row.platform), h('p', {
                class: row.status === 'ok' ? 'success' : 'error'
              }, row.status === 'ok' ? 'Complete' : row.notes || 'Failed'), h('p', {}, row
                .notes || ''), row.url && h('a', {
                href: row.url,
                target: '_blank',
                rel: 'noopener'
              }, 'Open result'))), button('Open exports folder', () => openFolder({
                kind: 'exports',
                id: job
              })));
            if (['published', 'failed'].includes(summary.status)) clearInterval(timer);
          } catch {}
        }, 1200);
        dialog.addEventListener('close', () => clearInterval(timer), {
          once: true
        });
      } catch (e) {
        result.replaceChildren(h('p', {
          class: 'error'
        }, e.message));
        confirmButton.disabled = false;
      }
    }
    update();
  } catch (e) {
    host.replaceChildren(errorPanel(e, () => {
      dialog.close();
      approve(job);
    }));
  }
}
