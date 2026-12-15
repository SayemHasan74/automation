import {
  h,
  button
} from '../dom.js';
export function modal(title, content, {
  drawer = false
} = {}) {
  const previous = document.activeElement;
  const dialog = h('dialog', {
    class: drawer ? 'drawer' : ''
  }, h('div', {
    class: 'row between'
  }, h('h2', {}, title), button('Close', () => dialog.close())), content);
  document.querySelector('#modal-host').append(dialog);
  dialog.addEventListener('close', () => {
    dialog.remove();
    if (previous?.isConnected) previous.focus();
  });
  dialog.showModal();
  return dialog;
}
export function confirm(title, message, action) {
  const error = h('p', {
    class: 'error',
    role: 'alert'
  });
  let dialog;
  const yes = button('Confirm', async () => {
    yes.disabled = true;
    try {
      await action();
      dialog.close();
    } catch (e) {
      error.textContent = e.message;
      yes.disabled = false;
    }
  }, true);
  dialog = modal(title, h('div', {}, h('p', {}, message), error, h('div', {
    class: 'row modal-actions'
  }, yes, button('Cancel', () => dialog.close()))));
  return dialog;
}
