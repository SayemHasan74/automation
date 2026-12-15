import {
  h,
  button,
  errorPanel,
  text
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  store
} from '../store.js';
import {
  dirtyScope
} from '../components/editor.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  toast
} from '../components/toast.js';
export function managed(title, load) {
  const scope = dirtyScope(),
    content = h('section', {}, h('p', {
      class: 'loading'
    }, 'Loading...')),
    node = h('section', {}, h('h1', {}, title), h('p', {
      class: 'mu sm'
    }, 'Time zone: ' + (store.get().summary.timezone || 'Asia/Dhaka')), content);
  let closed = false,
    cleanup = () => {};
  async function refresh() {
    cleanup();
    try {
      const result = await load({
        scope,
        refresh
      });
      if (!closed) {
        content.replaceChildren(result.node || result);
        cleanup = result.close || (() => {});
      }
    } catch (e) {
      if (!closed) content.replaceChildren(errorPanel(e, refresh));
    }
  }
  refresh();
  return {
    node,
    refresh,
    close() {
      closed = true;
      cleanup();
      scope.close();
    }
  };
}
export const assetUrl = (kind, name) => '/api/assets/file/' + kind + '/' + encodeURIComponent(name);
export function dateTime(value) {
  if (!value) return 'Not yet';
  return new Intl.DateTimeFormat(undefined, {
    timeZone: store.get().summary.timezone || 'Asia/Dhaka',
    dateStyle: 'medium',
    timeStyle: 'short'
  }).format(new Date(value));
}
export function yesConfirm(title, message, action) {
  return new Promise(resolve => {
    const input = h('input', {
        'aria-label': 'Type YES',
        placeholder: 'Type YES'
      }),
      error = h('p', {
        class: 'error'
      });
    let dialog, done = false;
    const save = button('Confirm', async () => {
      save.disabled = true;
      try {
        await action();
        done = true;
        resolve({
          saved: true
        });
        dialog.close();
      } catch (e) {
        text(error, e.message);
        save.disabled = false;
      }
    }, true);
    save.disabled = true;
    input.addEventListener('input', () => save.disabled = input.value !== 'YES');
    dialog = modal(title, h('div', {}, h('p', {}, message), input, error, h('div', {
      class: 'row'
    }, save, button('Cancel', () => dialog.close()))));
    dialog.addEventListener('close', () => {
      if (!done) resolve({
        cancelled: true
      });
    });
  });
}
export async function saveSettings(before, after) {
  const {
    patch
  } = await import('../components/schemaform.js');
  const body = patch(before, after);
  if (!body) return;
  return api('/settings', 'PUT', body);
}
export function action(label, message, path, body = {}, done = () => {}) {
  return button(label, () => confirm(label, message, async () => {
    const result = await api(path, 'POST', body);
    done(result);
    toast(result.message || 'Done');
  }));
}
