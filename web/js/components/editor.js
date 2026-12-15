import {
  h,
  button,
  text
} from '../dom.js';
import {
  setGuard
} from '../router.js';
export function dirtyScope() {
  const checks = new Set();
  const dirty = () => [...checks].some(fn => fn());
  const guard = () => !dirty() || window.confirm('You have unsaved changes. Leave without saving?');
  setGuard(guard);
  const unload = e => {
    if (dirty()) {
      e.preventDefault();
      e.returnValue = '';
    }
  };
  window.addEventListener('beforeunload', unload);
  return {
    add(fn) {
      checks.add(fn);
      return () => checks.delete(fn);
    },
    guard,
    close() {
      setGuard(null);
      window.removeEventListener('beforeunload', unload);
      checks.clear();
    }
  };
}
export function editor(getValue, save, reload, scope) {
  let clean = JSON.stringify(getValue());
  const status = h('span', {
      class: 'mu',
      role: 'status'
    }),
    saveButton = button('Save', async () => {
      saveButton.disabled = true;
      try {
        const value = getValue();
        await save(value);
        clean = JSON.stringify(value);
        text(status, 'Saved');
      } catch (e) {
        text(status, e.message);
      } finally {
        saveButton.disabled = false;
      }
    }, true);
  const isDirty = () => {
    try {
      return JSON.stringify(getValue()) !== clean;
    } catch {
      return true;
    }
  };
  const remove = scope?.add(isDirty);
  return {
    node: h('div', {
      class: 'row editor-toolbar'
    }, saveButton, button('Discard', async () => {
      if (!isDirty() || window.confirm('Discard unsaved changes?')) await reload();
    }), status),
    changed() {
      text(status, isDirty() ? '● Unsaved changes' : '');
    },
    isDirty,
    close() {
      remove?.();
    }
  };
}
