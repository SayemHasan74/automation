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
  jobform
} from '../components/jobform.js';
import {
  card
} from '../components/card.js';
import {
  timeline
} from '../components/timeline.js';
import {
  phone
} from '../components/phone.js';
export function view() {
  const form = jobform(true),
    lead = h('p', {
      class: 'lead'
    }),
    lanes = h('div'),
    cards = h('div', {
      class: 'vgrid'
    }),
    error = h('div');
  const hour = Number(new Intl.DateTimeFormat('en', {
    hour: 'numeric',
    hour12: false,
    timeZone: store.get().summary.timezone || 'Asia/Dhaka'
  }).format(new Date()));
  const node = h('section', {}, h('h1', {}, hour < 12 ? 'Good morning.' : hour < 18 ? 'Good afternoon.' :
    'Good evening.'), lead, form.node, lanes, h('div', {
    class: 'row between'
  }, h('h2', {
    class: 'sec'
  }, 'Videos'), h('a', {
    href: '#/jobs'
  }, 'View all jobs')), cards, error);
  let closed = false,
    busy = false;
  async function refresh() {
    if (busy) return;
    busy = true;
    try {
      const [counts, jobs] = await Promise.all([api('/jobs/counts'), api('/jobs?limit=30')]);
      if (closed) return;
      error.replaceChildren();
      const state = store.get().summary;
      const next = state.schedule_next_run ? new Date(state.schedule_next_run).toLocaleTimeString([], {
        timeZone: state.timezone || 'Asia/Dhaka',
        hour: '2-digit',
        minute: '2-digit'
      }) : null;
      text(lead,
        `Forge is making ${counts.running} videos. ${counts.awaiting_review} need your review. ${next?'Next daily run at '+next+'.':'Daily run is off.'}`
      );
      const order = ['awaiting_review', 'failed', 'approved', 'queued', 'published'];
      keyed(cards, jobs.filter(j => order.includes(j.status)).sort((a, b) => order.indexOf(a.status) - order
        .indexOf(b.status)), j => j.id, card, (n, j) => n.update(j));
      if (!cards.children.length) cards.replaceChildren(h('p', {
        class: 'empty'
      }, 'No videos yet. Make your first one above.'));
      const running = jobs.filter(j => j.status === 'running');
      keyed(lanes, running, j => j.id, j => {
        const track = timeline(),
          preview = phone(),
          title = h('a', {
            class: 'lt',
            href: `#/job/${j.id}/video`
          }),
          log = h('ul', {
            class: 'log'
          });
        return Object.assign(h('article', {
          class: 'lane running'
        }, title, track.node, h('div', {
          class: 'lv'
        }, preview.node, log)), {
          async update(job) {
            text(title, job.title);
            track.update(job);
            try {
              const [image, events] = await Promise.all([api(`/jobs/${job.id}/live-preview`), api(
                `/jobs/${job.id}/events`)]);
              if (!closed) {
                preview.update(job, image.url);
                keyed(log, events.slice(-4), e => e.id, e => h('li', {}, e.message));
              }
            } catch {}
          }
        });
      }, (n, j) => n.update(j));
      if (!running.length) lanes.replaceChildren(h('p', {
        class: 'empty'
      }, 'Nothing is running. ' + (next ? 'Next daily run at ' + next + '.' : 'Daily run is off.')));
    } catch (e) {
      if (!closed) error.replaceChildren(errorPanel(e, refresh));
    } finally {
      busy = false;
    }
  }
  const unsub = store.subscribe((state, patch) => {
    if (patch.event || patch.summary) refresh();
  });
  refresh();
  return {
    node,
    close() {
      closed = true;
      unsub();
      form.close();
    }
  };
}
