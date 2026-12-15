import {
  initPolish,
  errorBoundary
} from './polish.js';
import {
  h,
  button,
  text,
  errorPanel,
  keyed
} from './dom.js';
import {
  api
} from './api.js';
import {
  store
} from './store.js';
import {
  startRouter,
  setGuard
} from './router.js';
import {
  stream
} from './sse.js';
import {
  routes
} from './views/index.js';
import {
  limitState
} from './format.js';
const nav = document.querySelector('#nav'),
  top = document.querySelector('#top'),
  main = document.querySelector('#main'),
  statusbar = document.querySelector('#sb'),
  banner = document.querySelector('#connection');
let current = null,
  currentRoute = null,
  generation = 0,
  session = {},
  globalStop;
const navigation = ['Home', 'Jobs', 'Ideas', 'Styles', 'Assets', 'Schedule', 'Health', 'Settings'];
navigation.forEach(name => nav.append(h('a', {
  href: name === 'Home' ? '#/' : '#/' + name.toLowerCase(),
  'data-route': name.toLowerCase()
}, name)));
const queue = button('Loading queue...', async () => {
  queue.disabled = true;
  try {
    await api('/queue/' + (store.get().summary.runner_status === 'paused' ? 'resume' : 'pause'),
      'POST', {});
    await state();
  } finally {
    queue.disabled = false;
  }
});
queue.className = 'qt';
const menuContent = h('div', {
    class: 'menu-content'
  }),
  menu = h('details', {
    class: 'menu'
  }, h('summary', {
    class: 'btn',
    'aria-label': 'Dashboard menu'
  }, 'Menu'), menuContent);
top.append(h('a', {
  class: 'btn p',
  href: '#/new'
}, '+ New video'), queue, menu);
const chips = h('div', {
  class: 'chips mobile-status'
});
menuContent.append(h('p', {}, location.origin), chips);
const version = h('p', {
  class: 'mu'
});
menuContent.append(version);
const logout = button('Logout', async () => {
  await api('/logout', 'POST', {});
  location.reload();
});
logout.hidden = true;
menuContent.append(logout);
async function show(route) {
  const stamp = ++generation;
  if (currentRoute?.view === 'job' && route.view === 'job' && currentRoute.id === route.id && current
    ?.route) {
    currentRoute = route;
    current.route(route);
    document.title = 'GuideForge · ' + route.tab;
    return;
  }
  current?.close?.();
  current = null;
  setGuard(null);
  currentRoute = route;
  document.title = 'GuideForge · ' + (route.view === 'home' ? 'Home' : route.view);
  for (const a of nav.children) a.classList.toggle('on', a.dataset.route === (route.view === 'job' ?
    'jobs' : route.view));
  main.replaceChildren(h('p', {
    class: 'loading'
  }, 'Loading...'));
  try {
    const module = await (routes[route.view] || routes.home)();
    if (stamp !== generation) return;
    current = module.view(route);
    main.replaceChildren(current.node);
  } catch (e) {
    main.replaceChildren(errorBoundary(e));
  }
}
window.addEventListener('login-needed', () => {
  globalStop?.();
  show({
    view: 'login'
  });
});

function statusChips(state) {
  const usageNames = {
    video: 'Videos',
    llm_call: 'Codex calls',
    image_call: 'Images',
    upload: 'Uploads'
  };
  return [{
    key: 'online',
    text: state.online ? 'PC online' : 'PC offline',
    className: state.online ? 'success' : 'er'
  }, {
    key: 'bot',
    text: state.bot_connected === true ? 'Bot connected' : state.bot_connected === false ?
      'Bot not connected' : 'Bot unknown',
    className: 'mu'
  }, {
    key: 'live',
    text: store.get().connection,
    className: 'mu'
  }, ...Object.entries(state.usage || {}).map(([key, value]) => ({
    key,
    text: `${usageNames[key]||key} ${value.used}/${value.limit}`,
    className: limitState('', value.limit, value.used).className
  }))];
}
store.subscribe((value, patch) => {
  if (!patch.summary && !patch.connection) return;
  const state = value.summary,
    rows = statusChips(state);
  for (const target of [statusbar, chips]) keyed(target, rows, r => r.key, r => h('span', {
    class: 'chip'
  }), (n, r) => {
    n.className = 'chip ' + r.className;
    text(n, r.text);
  });
  text(queue, state.runner_status === 'paused' ? 'Paused · Resume' : 'Running · Pause');
  queue.classList.toggle('off', state.runner_status === 'paused');
  text(version, `${state.version||''} · ${state.git_commit||'Commit unavailable'}${state.dry_run?' · Test mode':''}`);
  banner.hidden = value.connection !== 'Lost';
  banner.className = 'banner';
  text(banner, 'Lost connection to the app. Retrying...');
});
async function state() {
  try {
    const data = await api('/state');
    store.set({
      summary: data
    });
    const counts = await api('/jobs/counts');
    store.set({
      reviewCount: counts.awaiting_review
    });
    if (store.get().connection === 'Lost') store.set({
      connection: 'Reconnecting...'
    });
  } catch (e) {
    if (e.status !== 401) store.set({
      connection: 'Lost'
    });
  }
}
async function startup() {
  try {
    session = await api('/session');
    logout.hidden = !session.required;
    if (session.local) menuContent.append(h('a', {
      href: '/live',
      target: '_blank',
      rel: 'noopener'
    }, 'Diagnostic live logs'), h('a', {
      href: '/api/docs',
      target: '_blank',
      rel: 'noopener'
    }, 'API documentation'));
    await state();
    globalStop = stream('/events/stream', 'human', event => store.set({
      event
    }), after => api('/events?after=' + after));
    startRouter(show);
    setInterval(state, 5000);
  } catch (e) {
    if (e.status !== 401) main.replaceChildren(errorPanel(e, startup));
  }
}
initPolish();
startup();
