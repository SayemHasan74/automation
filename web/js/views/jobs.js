import {
  h,
  button,
  keyed,
  text,
  errorPanel
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  store
} from '../store.js';
import {
  badge
} from '../components/badge.js';
import {
  duration,
  relative,
  label
} from '../format.js';
import {
  remember,
  navigate
} from '../router.js';
import {
  approve
} from '../components/approve.js';
export function view() {
  let filter = remember('job-filter') || '',
    offset = 0,
    rows = [],
    closed = false,
    timer, request = 0;
  const search = h('input', {
      placeholder: 'Search jobs...',
      'aria-label': 'Search jobs',
      class: 'inline-control',
      onInput: () => {
        clearTimeout(timer);
        timer = setTimeout(() => load(), 300);
      }
    }),
    filters = h('div', {
      class: 'row filters'
    }),
    tbody = h('tbody'),
    error = h('div'),
    empty = h('div'),
    more = button('Load more', () => load(true)),
    table = h('table', {
      class: 'rs'
    }, h('thead', {}, h('tr', {}, ['', 'Title', 'Source', 'Style', 'Status', 'Length', 'Created', ''].map(
      v => h('th', {}, v)))), tbody);
  const node = h('section', {}, h('h1', {}, 'Jobs'), h('div', {
    class: 'row'
  }, search, filters), error, empty, h('div', {
    class: 'overflow panel'
  }, table), more);
  const pills = ['', 'running', 'awaiting_review', 'approved', 'published', 'failed', 'queued'].map(
    status => {
      const b = button(status ? label(status) : 'All', () => {
        filter = status;
        remember('job-filter', filter);
        load();
      });
      filters.append(b);
      return {
        b,
        status
      };
    });

  function row(j) {
    const cells = Array.from({
      length: 8
    }, () => h('td'));
    const node = h('tr', {
      class: 'cl',
      tabindex: 0,
      onClick: e => {
        if (!e.target.closest('button,a')) navigate(`/job/${j.id}/video`);
      },
      onKeydown: e => {
        if (e.key === 'Enter') navigate(`/job/${j.id}/video`);
      }
    }, cells);
    return Object.assign(node, {
      update(v) {
        const thumb = v.thumbnail_url;
        if (cells[0].dataset.src !== (thumb || '')) {
          cells[0].dataset.src = thumb || '';
          cells[0].replaceChildren(h('div', {
            class: 'thumb'
          }, thumb && h('img', {
            src: thumb,
            alt: '',
            loading: 'lazy'
          })));
        }
        text(cells[1], v.title);
        text(cells[2], v.source_label);
        text(cells[3], v.style);
        if (cells[4].dataset.status !== v.status) {
          cells[4].dataset.status = v.status;
          cells[4].replaceChildren(badge(v.status));
          cells[7].replaceChildren(...(v.status === 'awaiting_review' ? [button('Approve', () => approve(v
            .id), true)] : []));
        }
        text(cells[5], duration(v.duration));
        text(cells[6], relative(v.created));
        cells[6].title = v.created;
      }
    });
  }
  async function load(append = false) {
    const stamp = ++request;
    try {
      const [data, counts] = await Promise.all([api('/jobs?' + new URLSearchParams({
        status: filter,
        q: search.value,
        offset: append ? rows.length : 0,
        limit: 30
      })), api('/jobs/counts')]);
      if (closed || stamp !== request) return;
      rows = append ? [...rows, ...data] : data;
      keyed(tbody, rows, j => j.id, row, (n, j) => n.update(j));
      pills.forEach(({
        b,
        status
      }) => {
        text(b, `${status?label(status):'All'} ${counts[status||'total']||0}`);
        b.classList.toggle('on', status === filter);
      });
      more.hidden = data.length < 30;
      empty.replaceChildren(...(!rows.length ? [h('p', {
        class: 'empty'
      }, 'No jobs match'), button('Clear filters', () => {
        filter = '';
        search.value = '';
        load();
      })] : []));
      error.replaceChildren();
    } catch (e) {
      if (!closed) error.replaceChildren(errorPanel(e, () => load()));
    }
  }
  const unsub = store.subscribe((s, p) => {
    if (p.event || p.summary) load();
  });
  load();
  return {
    node,
    close() {
      closed = true;
      clearTimeout(timer);
      unsub();
    }
  };
}
