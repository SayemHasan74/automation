export function parseRoute(hash) {
  const parts = decodeURI(hash.replace(/^#/, '') || '/').split('/').filter(Boolean);
  return {
    view: parts[0] || 'home',
    id: parts[1],
    tab: parts[2] || 'video'
  };
}
export function remember(key, value) {
  try {
    if (value !== undefined) sessionStorage.setItem(key, JSON.stringify(value));
    return JSON.parse(sessionStorage.getItem(key) || 'null');
  } catch {
    return null;
  }
}
let guard = () => true;
export function setGuard(fn) {
  guard = fn || (() => true);
}
export function allowed() {
  return guard();
}
export function navigate(path) {
  if (allowed()) location.hash = path;
}
export function startRouter(handler) {
  let previous = location.hash;
  async function update() {
    if (location.hash !== previous && !allowed()) {
      history.replaceState(null, '', previous);
      return;
    }
    previous = location.hash;
    await handler(parseRoute(location.hash));
  }
  window.addEventListener('hashchange', update);
  update();
  return () => window.removeEventListener('hashchange', update);
}
