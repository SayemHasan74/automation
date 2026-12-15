import {
  h,
  button
} from './dom.js';
import {
  api,
  copy
} from './api.js';
import {
  store
} from './store.js';
import {
  modal
} from './components/modal.js';
export function titleWithBadge(title, count) {
  return (count > 0 ? '(' + count + ') ' : '') + title.replace(/^\(\d+\) /, '');
}
export function notificationFor(event) {
  if (event.kind === 'approval_needed') return {
    title: 'Video ready for review',
    body: event.message,
    path: '#/job/' + event.job_id + '/video'
  };
  if (event.kind === 'job_failed') return {
    title: 'Video needs attention',
    body: event.message,
    path: '#/job/' + event.job_id + '/video'
  };
  if (['daily_empty', 'daily_run_failed'].includes(event.kind)) return {
    title: 'Daily run update',
    body: event.message,
    path: '#/schedule'
  };
  return null;
}
export function shortcut(sequence, key) {
  return sequence === 'g' ? ({
    h: '#/',
    j: '#/jobs',
    s: '#/styles',
    a: '#/assets'
  } [key] || null) : key === 'n' ? '#/new' : null;
}
export function errorBoundary(error) {
  return h('section', {
    class: 'form-error',
    role: 'alert'
  }, h('h2', {}, 'This screen could not finish.'), h('p', {}, error.message || String(error)), h('p', {}, 'Nothing was sent anywhere.'), h('div', {
    class: 'row'
  }, button('Copy details', () => copy(error.stack || String(error))), button('Reload', () => location.reload())));
}
export function initPolish() {
  let sequence = '',
    timer;
  const title = () => {
    document.title = titleWithBadge(document.title, store.get().reviewCount || 0);
  };
  const help = () => modal('Keyboard shortcuts', h('dl', {
    class: 'readable'
  }, h('dt', {}, 'g then h'), h('dd', {}, 'Home'), h('dt', {}, 'g then j'), h('dd', {}, 'Jobs'), h('dt', {}, 'g then s'), h('dd', {}, 'Styles'), h('dt', {}, 'g then a'), h('dd', {}, 'Assets'), h('dt', {}, 'n'), h('dd', {}, 'New video'), h('dt', {}, '/'), h('dd', {}, 'Search'), h('dt', {}, 'Esc'), h('dd', {}, 'Close dialog')));
  document.querySelector('.menu-content')?.append(button('Keyboard shortcuts (?)', help));
  window.addEventListener('keydown', event => {
    if (event.metaKey || event.ctrlKey || event.altKey || event.target.closest('input,textarea,select,[contenteditable=true]')) return;
    const key = event.key.toLowerCase();
    if (key === '?') {
      event.preventDefault();
      help();
      return;
    }
    if (key === '/') {
      event.preventDefault();
      const input = document.querySelector('input[placeholder*="Search"],input[type=search]');
      if (input) input.focus();
      else {
        location.hash = '/jobs';
        setTimeout(() => document.querySelector('input[placeholder*="Search"]')?.focus(), 200);
      }
      return;
    }
    const route = shortcut(sequence, key);
    sequence = key === 'g' ? 'g' : '';
    clearTimeout(timer);
    timer = setTimeout(() => sequence = '', 1000);
    if (route) {
      event.preventDefault();
      location.hash = route;
    }
  });
  window.addEventListener('hashchange', () => setTimeout(title, 0));
  store.subscribe((state, patch) => {
    if (patch.reviewCount !== undefined) title();
    if (patch.event && state.summary.notifications && 'Notification' in window && Notification.permission === 'granted') {
      const content = notificationFor(patch.event);
      if (content) {
        const notice = new Notification(content.title, {
          body: content.body,
          icon: '/icons/icon-192.png',
          tag: String(patch.event.id)
        });
        notice.onclick = () => {
          window.focus();
          location.hash = content.path;
          notice.close();
        };
      }
    }
  });
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
}
