import {
  store
} from '../store.js';
import {
  h,
  button,
  keyed,
  text
} from '../dom.js';
import {
  api,
  copy
} from '../api.js';
import {
  ansi
} from '../ansi.js';
import {
  toggle
} from './switch.js';
import {
  dropdown
} from './dropdown.js';
import {
  stream
} from '../sse.js';
export function reduceLog(rows, incoming) {
  const byId = new Map(rows.map(r => [r.id, r]));
  for (const row of incoming) byId.set(row.id, row);
  const ordered = [...byId.values()].sort((a, b) => a.id - b.id);
  const keys = new Map();
  for (const row of ordered)
    if (row.key) keys.set(row.key, row.id);
  return ordered.filter(r => !r.key || keys.get(r.key) === r.id);
}
export function logpanel(job) {
  const humanPath = job ? `/jobs/${job}/events` : '/events',
    terminalPath = job ? `/jobs/${job}/terminal` : '/logs/app';
  let human = [],
    terminal = [],
    tech = false,
    pauseHuman = false,
    pauseTerminal = false,
    level = '',
    query = '',
    windowEnd = Infinity,
    frame, closed = false,
    stops = [];
  const humanList = h('ul', {
      class: 'log',
      'data-testid': 'human-log'
    }),
    terminalList = h('div', {
      class: 'terminal wrap',
      'data-testid': 'terminal-log'
    }),
    status = h('small', {
      class: 'mu'
    }, 'Loading...'),
    counter = h('small', {
      class: 'mu'
    }),
    note = h('p', {
      class: 'mu sm',
      hidden: true
    }, 'Older lines are in the file.');

  function humanNode(row) {
    const time = h('time'),
      message = h('span'),
      details = h('code', {
        hidden: !tech
      });
    const node = h('li', {}, time, message, details);
    return Object.assign(node, {
      paint(r) {
        node.className = r.level + (['stage_started', 'stage_finished'].includes(r.kind) ? ' emphasis' :
          '');
        text(time, new Date(r.ts).toLocaleTimeString([], {
          hour12: false,
          timeZone: store.get().summary.timezone || 'Asia/Dhaka'
        }));
        text(message, r.message);
        text(details, `${r.kind} · ${r.stage||'app'} · ${JSON.stringify(r.data||{})}`);
        details.hidden = !tech;
      }
    });
  }

  function terminalNode(row) {
    const source = row.line.match(/\[([^\]]+)\]/)?.[1]?.split(':')[0] || 'app';
    return h('div', {
      'data-id': row.id
    }, h('span', {
      class: 'source-' + source
    }, row.line.slice(0, row.line.indexOf(']') + 1)), ansi(row.line.slice(row.line.indexOf(']') + 1)));
  }

  function draw() {
    frame = null;
    if (closed) return;
    const hp = humanList.scrollTop,
      tp = terminalList.scrollTop;
    keyed(humanList, human.filter(r => !level || r.level === level), r => r.key || r.id, humanNode, (node,
      r) => node.paint(r));
    const filtered = terminal.filter(r => r.id <= windowEnd && r.line.toLowerCase().includes(query
      .toLowerCase()));
    keyed(terminalList, filtered.slice(-3000), r => r.id, terminalNode);
    text(counter, `${terminal.length} lines`);
    note.hidden = filtered.length <= 3000;
    older.hidden = filtered.length <= 3000 && windowEnd === Infinity;
    older.disabled = Number(terminalList.firstChild?.dataset.key || 0) === 0;
    if (pauseHuman) humanList.scrollTop = hp;
    else humanList.scrollTop = humanList.scrollHeight;
    if (pauseTerminal) terminalList.scrollTop = tp;
    else terminalList.scrollTop = terminalList.scrollHeight;
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function addHuman(rows) {
    human = reduceLog(human, rows);
    schedule();
  }

  function addTerminal(rows) {
    const all = new Map(terminal.map(r => [r.id, r]));
    for (const row of rows) all.set(row.id, row);
    terminal = [...all.values()].sort((a, b) => a.id - b.id);
    schedule();
  }
  async function history(path, start, add) {
    let after = start;
    for (;;) {
      const rows = await api(path + '?after=' + after + '&limit=2000');
      if (closed) return;
      add(rows);
      if (rows.length < 2000) return;
      after = rows.at(-1).id;
    }
  }
  const older = button('Load older chunk', async () => {
    const first = terminalList.firstChild?.dataset.key;
    const rows = await api(`${terminalPath}?before=${first||0}&limit=1000`);
    if (rows.length) {
      windowEnd = Number(first) - 1;
      addTerminal(rows);
      pauseTerminal = true;
    } else note.hidden = false;
  });
  const node = h('section', {
    class: 'activity'
  }, h('div', {
    class: 'row between'
  }, h('h2', {}, 'Activity'), status), h('div', {
    class: 'row'
  }, toggle('Show technical details', false, v => {
    tech = v;
    schedule();
  }), toggle('Pause scroll', false, v => pauseHuman = v), dropdown([{
    value: '',
    label: 'All levels'
  }, {
    value: 'warning',
    label: 'Warnings'
  }, {
    value: 'error',
    label: 'Errors'
  }], '', v => {
    level = v;
    schedule();
  })), humanList, h('h3', {}, 'Terminal'), h('div', {
    class: 'row'
  }, toggle('Follow', true, v => {
    pauseTerminal = !v;
    if (v) {
      windowEnd = Infinity;
      schedule();
    }
  }), toggle('Wrap lines', true, v => terminalList.classList.toggle('wrap', v)), h('input', {
    class: 'inline-control',
    placeholder: 'Filter terminal',
    'aria-label': 'Filter terminal',
    onInput: e => {
      query = e.target.value;
      schedule();
    }
  }), button('Copy all', () => copy(terminal.map(r => r.line).join('\n'))), h('a', {
    class: 'btn',
    href: job ? `/api/jobs/${job}/files/terminal.log` : '/api/logs/app/file',
    download: 'terminal.log'
  }, 'Download'), counter), terminalList, note, older);
  let historyReady = Promise.all([history(humanPath, 0, addHuman), history(
    terminalPath, -1, addTerminal)]).catch(e => node.append(h('p', {
    class: 'error'
  }, e.message), button('Retry', () => location.reload())));
  return {
    node,
    get human() {
      return human;
    },
    async update(jobInfo) {
      await historyReady;
      if (closed) return;
      const running = ['queued', 'running', 'publishing', 'approved'].includes(jobInfo.status);
      text(status, running ? 'Live' : 'Finished');
      if (running && !stops.length) {
        stops = [stream(humanPath + '/stream', 'human', r => addHuman([r]), after => api(
          `${humanPath}?after=${after}`)), stream(terminalPath + '/stream', 'terminal',
          r => addTerminal([r]), after => api(`${terminalPath}?after=${after}`))];
      }
      if (!running) {
        stops.forEach(stop => stop());
        stops = [];
        await Promise.all([history(humanPath, human.at(-1)?.id || 0, addHuman), history(
          terminalPath, terminal.at(-1)?.id ?? -1, addTerminal)]);
      }
    },
    close() {
      closed = true;
      cancelAnimationFrame(frame);
      stops.forEach(s => s());
    }
  };
}
