import {
  h,
  field,
  button
} from '../dom.js';
import {
  api
} from '../api.js';
export function view() {
  const token = h('input', {
      type: 'password',
      autocomplete: 'current-password',
      required: true
    }),
    error = h('p', {
      class: 'error',
      role: 'alert'
    });
  const submit = button('Log in', async () => {
    submit.disabled = true;
    try {
      await api('/login', 'POST', {
        token: token.value
      });
      token.value = '';
      location.reload();
    } catch (e) {
      error.textContent = e.message;
      submit.disabled = false;
    }
  }, true);
  const node = h('section', {
      class: 'panel'
    }, h('h1', {}, 'Welcome back.'), h('p', {
      class: 'mu'
    }, 'Enter the dashboard token from the PC’s .env file.'), field('Dashboard token', token), error,
    submit);
  token.addEventListener('keydown', e => {
    if (e.key === 'Enter') submit.click();
  });
  return {
    node
  };
}
