import {
  store
} from './store.js';
/** Manual reconnect retains the durable last ID through the server's after parameter. */
export function stream(path, type, onEvent, poll) {
  let source, timer, pollTimer, closed = false,
    failures = 0,
    last = type === 'terminal' ? -1 : 0;
  const seen = new Set();

  function deliver(row) {
    const key = String(row.id);
    if (seen.has(key)) return;
    seen.add(key);
    if (seen.size > 20000) seen.delete(seen.values().next().value);
    last = Math.max(last, Number(row.id));
    onEvent(row);
  }
  async function fallback() {
    try {
      for (const row of await poll(last)) deliver(row);
    } catch {}
  }

  function connect() {
    if (closed) return;
    source = new EventSource('/api' + path + (path.includes('?') ? '&' : '?') + 'after=' + last);
    source.onopen = () => {
      failures = 0;
      clearInterval(pollTimer);
      store.set({
        connection: 'Live'
      });
    };
    source.addEventListener(type, event => {
      try {
        deliver(JSON.parse(event.data));
      } catch {}
    });
    source.onerror = () => {
      source.close();
      if (closed) return;
      failures++;
      store.set({
        connection: 'Reconnecting...'
      });
      if (failures >= 3 && !pollTimer && poll) {
        fallback();
        pollTimer = setInterval(fallback, 2000);
      }
      timer = setTimeout(connect, Math.min(30000, 500 * 2 ** Math.min(failures, 6)));
    };
  }
  connect();
  return () => {
    closed = true;
    source?.close();
    clearTimeout(timer);
    clearInterval(pollTimer);
  };
}
