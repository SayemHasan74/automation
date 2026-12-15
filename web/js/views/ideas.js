import {
  h,
  field,
  button,
  text
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  dropdown
} from '../components/dropdown.js';
import {
  filepicker
} from '../components/filepicker.js';
import {
  confirm
} from '../components/modal.js';
import {
  toast
} from '../components/toast.js';
import {
  managed,
  dateTime
} from './manage_shared.js';
export function view() {
  let visible = 200,
    filter = 'new',
    query = '',
    uploadId, selection = new Set(),
    timer;
  return managed('Ideas', async ({
    refresh,
    scope
  }) => {
    const [rows, profiles] = await Promise.all([api('/ideas'), api('/styles')]);
    const link = h('input', {
        type: 'url',
        placeholder: 'Paste a video link'
      }),
      note = h('textarea', {
        placeholder: 'What should we remember about this idea?'
      }),
      warning = h('p', {
        class: 'wa'
      }),
      search = h('input', {
        value: query,
        placeholder: 'Search ideas',
        'aria-label': 'Search ideas',
        onInput: e => {
          query = e.target.value;
          clearTimeout(timer);
          timer = setTimeout(draw, 300);
        }
      }),
      list = h('div', {
        class: 'grid g2'
      });
    link.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        if (!link.value) return;
        try {
          const result = await api('/check-link?url=' + encodeURIComponent(link.value));
          text(warning, result.duplicate ? 'Duplicate: used ' + dateTime(result.duplicate.created_at) : result.topic_warning || '');
        } catch (e) {
          text(warning, e.message);
        }
      }, 400);
    });
    const add = h('section', {
      class: 'panel'
    }, h('h2', {}, 'Add an idea'), field('Video link', link), filepicker('Upload video', 'video', row => {
      uploadId = row.id;
      text(warning, 'Video uploaded: ' + row.label);
    }, {
      accept: 'video/*'
    }), field('Note', note), warning, button('Add idea', async () => {
      await api('/ideas', 'POST', {
        link: link.value,
        upload_id: uploadId,
        note: note.value,
        origin: 'dashboard'
      });
      uploadId = null;
      refresh();
    }, true));
    const pills = h('div', {
      class: 'row filters'
    }, ...['new', 'used', 'dismissed'].map(status => button(status, () => {
      filter = status;
      draw();
    })), button('Dismiss selected', () => confirm('Dismiss selected ideas?', 'The ideas stay saved in Dismissed and can be restored.', async () => {
      for (const id of selection) await api('/ideas/' + id, 'DELETE');
      selection.clear();
      refresh();
    })));

    function draw() {
      const filtered = rows.filter(r => (filter === 'used' ? ['used', 'queued'].includes(r.status) : r.status === filter) && (r.url + ' ' + r.note).toLowerCase().includes(query.toLowerCase()));
      list.replaceChildren(...filtered.slice(0, visible).map(row => {
        const edit = h('textarea', {
            value: row.note || '',
            'aria-label': 'Idea note'
          }),
          style = dropdown([{
            value: 'auto',
            label: 'Auto-pick'
          }, ...profiles.map(p => p.name)]);
        const check = h('div', {
          class: 'wa sm'
        });
        if (row.url.startsWith('http')) api('/check-link?url=' + encodeURIComponent(row.url)).then(result => {
          if (result.duplicate) check.append(h('span', {}, 'Duplicate: already used on ' + dateTime(result.duplicate.created_at) + ' '), h('a', {
            href: `#/job/${result.duplicate.id}/video`
          }, 'Open video'));
          if (result.topic_warning) check.append(h('p', {}, result.topic_warning));
        }).catch(() => {});
        return h('article', {
          class: 'panel'
        }, field('Select idea', h('input', {
          type: 'checkbox',
          checked: selection.has(row.id),
          onChange: e => e.target.checked ? selection.add(row.id) : selection.delete(row.id)
        })), h('a', {
          href: row.url.startsWith('http') ? row.url : undefined,
          target: '_blank',
          rel: 'noopener noreferrer'
        }, row.title || row.url), h('p', {
          class: 'mu sm'
        }, `${row.source} · ${dateTime(row.created_at)}`), check, field('Owner note', edit), button('Save note', async () => {
          await api('/ideas/' + row.id, 'PATCH', {
            note: edit.value
          });
          toast('Note saved');
        }), row.status !== 'dismissed' && field('Style for this video', style), h('div', {
          class: 'row'
        }, row.status !== 'dismissed' && button('Make now', async () => {
          const result = await api('/ideas/' + row.id + '/make', 'POST', {
            style: style.value
          });
          location.hash = '/job/' + result.id + '/video';
        }), row.status !== 'dismissed' && button('Advanced options', async () => {
          await api('/ideas/' + row.id + '/draft', 'POST', {
            note: edit.value,
            style: style.value
          });
          location.hash = '/new';
        }), button(row.status === 'dismissed' ? 'Restore' : 'Dismiss', async () => {
          if (row.status === 'dismissed') await api('/ideas/' + row.id, 'PATCH', {
            status: 'new'
          });
          else await api('/ideas/' + row.id, 'DELETE');
          refresh();
        })))
      }));
      if (filtered.length > visible) list.append(button('Load more', () => {
        visible += 200;
        draw();
      }));
      if (!filtered.length) list.append(h('p', {
        class: 'empty'
      }, 'No ideas here. Add a link above, send one through Telegram, or use discovery.'));
    }
    draw();
    return {
      node: h('div', {}, add, h('div', {
        class: 'row'
      }, search, pills), list),
      close() {
        clearTimeout(timer);
      }
    };
  });
}
