import {
  view as styleEditor
} from './style_editor.js';
import {
  h,
  field,
  button,
  text,
  readable
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  filepicker
} from '../components/filepicker.js';
import {
  dropzone
} from '../components/dropzone.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  toast
} from '../components/toast.js';
import {
  managed
} from './manage_shared.js';
import {
  historyPanel
} from '../components/history.js';
import {
  editor
} from '../components/editor.js';
export function view(route) {
  if (route.id) return styleEditor(route);
  let section = 'profiles';
  return managed('Styles', async ({
    refresh,
    scope
  }) => {
    const root = h('div'),
      pills = h('div', {
        class: 'row'
      }, button('Profiles', () => {
        if (scope.guard()) {
          section = 'profiles';
          refresh();
        }
      }), button('Prompts', () => {
        if (scope.guard()) {
          section = 'prompts';
          refresh();
        }
      }));
    root.append(pills);
    if (section === 'profiles') {
      const profiles = await api('/styles');
      root.append(button('Create from screenshots or a video', () => extract(refresh)), h('div', {
        class: 'grid g3'
      }, profiles.map(profile => h('article', {
        class: 'panel'
      }, h('div', {
        class: 'row'
      }, h('h2', {}, profile.name), profile.active && h('span', {
        class: 'badge b-published'
      }, 'Active')), h('p', {}, profile.video_kind), h('p', {
        class: 'mu'
      }, profile.description || ''), h('div', {
        class: 'row'
      }, Object.values(profile.palette).map(color => h('span', {
        class: 'swatch',
        title: color,
        style: {
          background: color
        }
      }))), h('p', {
        class: 'mu sm'
      }, `${profile.refs_count} reference images · used by ${profile.used_by_sources} sources`), h('div', {
        class: 'row'
      }, button('Activate', async () => {
        await api('/styles/' + profile.name + '/activate', 'POST', {});
        refresh();
      }), h('a', {
        class: 'btn',
        href: '#/styles/' + encodeURIComponent(profile.name)
      }, 'Edit'), button('Duplicate', () => {
        const name = h('input', {
          'aria-label': 'New profile name'
        });
        const dialog = modal('Duplicate style', h('div', {}, field('New name', name), button('Duplicate', async () => {
          await api('/styles', 'POST', {
            name: name.value,
            from: profile.name
          });
          dialog.close();
          refresh();
        }, true)));
      }), button('Delete', () => confirm('Move style to trash?', 'The profile will move to the PC’s data/trash folder. Active or used profiles cannot be removed.', async () => {
        const result = await api('/styles/' + profile.name, 'DELETE');
        toast('Moved to ' + result.path);
        refresh();
      })))))));
      if (!profiles.length) root.append(h('p', {
        class: 'empty'
      }, 'No profiles available.'));
    } else {
      const prompts = await api('/prompts');
      root.append(h('p', {
        class: 'banner'
      }, 'These prompts control how the AI writes. Change carefully; Restore brings back older versions.'), ...prompts.map(prompt => h('article', {
        class: 'panel'
      }, h('h2', {}, prompt.name), h('p', {
        class: 'mu'
      }, prompt.description), h('div', {
        class: 'chips'
      }, prompt.variables.map(v => h('span', {
        class: 'chip'
      }, '{{' + v + '}}'))), button('Edit prompt', () => promptEditor(prompt, scope)))));
    }
    return root;
  });
}

function extract(refresh) {
  let images = [],
    video;
  const name = h('input'),
    link = h('input', {
      type: 'url'
    }),
    status = h('div'),
    thumbs = h('div', {
      class: 'chips'
    });
  const draw = () => thumbs.replaceChildren(...images.map((row, i) => h('span', {
    class: 'chip'
  }, h('img', {
    class: 'reference-thumb',
    src: '/api/uploads/' + row.id + '/image',
    alt: row.label
  }), row.label, button('Remove', () => {
    images.splice(i, 1);
    draw();
  }))));
  const dialog = modal('Create a style from references', h('div', {}, field('New profile name', name), field('Video link (or use images below)', link), dropzone('Add screenshots', 'image', row => {
    if (images.length >= 12) throw new Error('Use at most 12 images.');
    images.push(row);
    draw();
  }, '.jpg,.jpeg,.png,.webp'), filepicker('Add video', 'video', row => {
    video = row;
    text(status, 'Video: ' + row.label);
  }, {
    accept: 'video/*'
  }), thumbs, status, button('Start', async () => {
    text(status, 'Reading references and extracting the style...');
    const result = await api('/styles/from-media', 'POST', {
      name: name.value,
      link: link.value || undefined,
      upload_ids: images.length ? images.map(r => r.id) : video ? [video.id] : []
    });
    status.replaceChildren(h('div', {
      class: 'readable'
    }, readable(result)), h('a', {
      class: 'btn',
      href: '#/styles/' + encodeURIComponent(result.profile || name.value),
      onClick: () => dialog.close()
    }, 'Edit this style'), button('Activate', async () => {
      await api('/styles/' + encodeURIComponent(result.profile || name.value) + '/activate', 'POST', {});
      dialog.close();
      refresh();
    }));
    refresh();
  }, true)));
}
async function promptEditor(meta, scope) {
  const data = await api('/prompts/' + meta.name),
    input = h('textarea', {
      class: 'mono large',
      value: data.content,
      'aria-label': 'Prompt text'
    }),
    validation = h('p'),
    status = h('div');
  let tools;
  const variables = () => [...input.value.matchAll(/\{\{\s*([^{}]+?)\s*\}\}/g)].map(m => m[1]);

  function check() {
    const found = variables(),
      missing = meta.variables.filter(v => !found.includes(v)),
      unknown = found.filter(v => !meta.variables.includes(v));
    text(validation, missing.length || unknown.length ? 'Missing: ' + missing.join(', ') + ' · Unknown: ' + unknown.join(', ') : 'All required variables are present.');
    return !missing.length && !unknown.length;
  }
  tools = editor(() => {
    if (!check()) throw new Error('Fix missing or unknown variables before saving.');
    return input.value;
  }, value => api('/prompts/' + meta.name, 'PUT', {
    content: value
  }), () => {
    input.value = data.content;
    tools.changed();
  }, scope);
  input.addEventListener('input', () => {
    tools.changed();
    check();
  });
  const dialog = modal(meta.name, h('div', {}, h('p', {
    class: 'banner'
  }, 'These prompts control how the AI writes. Change carefully; Restore brings back older versions.'), h('div', {
    class: 'chips'
  }, meta.variables.map(v => button('{{' + v + '}}', () => {
    input.setRangeText('{{' + v + '}}', input.selectionStart, input.selectionEnd, 'end');
    input.focus();
    tools.changed();
    check();
  }))), input, validation, tools.node, button('History', async () => status.replaceChildren(await historyPanel('/prompts/' + meta.name, input.value, async () => {
    input.value = (await api('/prompts/' + meta.name)).content;
    tools.changed();
  }))), status));
  dialog.addEventListener('cancel', e => {
    if (!scope.guard()) e.preventDefault();
  });
  const close = dialog.close.bind(dialog);
  dialog.close = () => {
    if (!tools.isDirty() || scope.guard()) close();
  };
  dialog.addEventListener('close', () => tools.close());
  check();
}
