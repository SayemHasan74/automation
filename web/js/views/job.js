import {
  zonedTime
} from '../format.js';
import {
  h,
  button,
  text,
  readable,
  keyed,
  errorPanel
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  store
} from '../store.js';
import {
  setGuard,
  remember
} from '../router.js';
import {
  badge
} from '../components/badge.js';
import {
  timeline
} from '../components/timeline.js';
import {
  phone
} from '../components/phone.js';
import {
  tabs
} from '../components/tabs.js';
import {
  logpanel
} from '../components/logpanel.js';
import {
  approve
} from '../components/approve.js';
import {
  openFolder
} from '../components/files.js';
import {
  dropdown
} from '../components/dropdown.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  changes
} from '../components/changes.js';
import {
  qualityChecks
} from '../components/qc.js';
import {
  duration
} from '../format.js';
export function view(route) {
  const id = route.id,
    url = '/jobs/' + encodeURIComponent(id);
  let stateRevision = 0;
  let closed = false,
    busy = false,
    job = null,
    currentTab = null,
    tabName = '',
    tabGeneration = 0,
    signature = '',
    timer;
  const heading = h('h1', {
      class: 'job-title'
    }, 'Loading video...'),
    meta = h('div', {
      class: 'row'
    }),
    failure = h('div'),
    error = h('div'),
    qc = h('div', {
      class: 'qc'
    }),
    preview = phone(),
    download = h('a', {
      class: 'btn',
      hidden: true,
      download: 'final.mp4'
    }, 'Download video'),
    logs = logpanel(id),
    tabHost = h('section', {
      role: 'tabpanel'
    }),
    tabNav = h('div'),
    thread = h('div', {
      class: 'thread panel'
    }),
    chat = h('textarea', {
      'aria-label': 'Tell the AI what to change',
      placeholder: 'Tell the AI what to change...',
      rows: 1
    }),
    chatState = h('p', {
      class: 'mu sm'
    }),
    send = button('Send', () => redo(), true);
  const approveButton = button('Approve', () => approve(id), true),
    cancel = button('Cancel job', () => confirm('Cancel job?', 'Stop this job at the next safe point?',
      async () => {
        await api(url + '/cancel', 'POST', {});
        refresh();
      }));
  approveButton.disabled = true;
  send.disabled = true;
  const header = h('div', {
    class: 'row between'
  }, h('div', {}, heading, meta), h('div', {
    class: 'row'
  }, approveButton, button('Redo', () => chat.focus()), button('Open folder', () => openFolder({
    kind: 'job',
    id
  })), cancel));
  async function stageDrawer(stage) {
    const content = h('div', {
      class: 'readable'
    }, h('p', {
      class: 'loading'
    }, 'Loading stage...'));
    modal(stage.replaceAll('_', ' '), content, {
      drawer: true
    });
    try {
      const step = job.pipeline.find(s => s.stage === stage),
        versions = await api(url + '/versions');
      let result = {};
      if (['done', 'cached', 'skipped'].includes(step.status)) result = await api(url + '/stages/' + stage);
      content.replaceChildren(h('p', {},
          `${step.status} · ${duration(step.seconds)} · version ${step.version||'—'}`), step.cache_hit &&
        h('p', {
          class: 'success'
        }, 'Reused saved result'), h('div', {}, readable(result)), h('h3', {}, 'Versions'), readable(
          versions.filter(v => v.stage === stage)), button('Run again from here', () => confirm(
          'Run again from here?', `Re-run ${stage.replaceAll('_',' ')} and check later stages?`, () =>
          api(url + '/resume', 'POST', {
            from_stage: stage
          }))));
    } catch (e) {
      content.replaceChildren(errorPanel(e, () => stageDrawer(stage)));
    }
  }
  const track = timeline(stageDrawer);
  const node = h('section', {}, h('div', {
    class: 'crumb'
  }, h('a', {
    href: '#/jobs'
  }, 'Jobs'), ' / ', id), header, error, failure, h('div', {
    class: 'jcols'
  }, h('aside', {
    class: 'side'
  }, preview.node, h('div', {}, download, qc)), h('div', {
    style: {
      minWidth: 0
    }
  }, track.node, logs.node, tabNav, tabHost)), h('section', {}, h('h2', {
    class: 'sec'
  }, 'Feedback & changes'), thread), h('div', {
    class: 'dock'
  }, h('div', {}, chatState, h('div', {
    class: 'row'
  }, chat, send))));

  function unsaved() {
    if (!currentTab?.isDirty?.()) return true;
    return window.confirm('You have unsaved changes. Leave without saving?');
  }
  setGuard(unsaved);
  const before = e => {
    if (currentTab?.isDirty?.()) {
      e.preventDefault();
      e.returnValue = '';
    }
  };
  window.addEventListener('beforeunload', before);
  async function changeTab(next) {
    if (tabName === next) return;
    currentTab?.close?.();
    tabName = next;
    remember('job-tab:' + id, next);
    tabNav.replaceChildren(tabs(id, next));
    tabHost.replaceChildren(h('p', {
      class: 'loading'
    }, 'Loading tab...'));
    const generation = ++tabGeneration;
    try {
      const module = await import('./job/' + (['video', 'script', 'scenes', 'audio', 'texts', 'versions',
        'files'
      ].includes(next) ? next : 'video') + '.js');
      if (closed || generation !== tabGeneration) return;
      currentTab = module.view(id);
      tabHost.replaceChildren(currentTab.node);
    } catch (e) {
      tabHost.replaceChildren(errorPanel(e, () => {
        tabName = '';
        changeTab(next);
      }));
    }
  }
  async function feedbackHistory() {
    try {
      const events = await api(url + '/events?limit=10000');
      if (closed) return;
      const rows = events.filter(e => ['redo_started', 'redo_changes', 'no_change', 'redo_no_change']
        .includes(e.kind));
      keyed(thread, rows, e => e.id, e => {
        const content = h('article', {}, h('small', {
          class: 'mu'
        }, zonedTime(e.ts)), h('p', {
          class: e.kind.includes('no_change') ? 'wa' : ''
        }, e.message));
        if (e.data?.feedback) content.append(h('blockquote', {}, e.data.feedback));
        if (e.data?.summary) content.append(h('p', {}, e.data.summary));
        for (const rule of e.data?.suggested_rules || []) content.append(button('Save as rule: ' + rule,
          async () => {
            await api('/rules', 'POST', {
              text: rule,
              style: job.style_name
            });
          }));
        return content;
      });
      const files = await api(url + '/files');
      for (const file of files.filter(f => f.path.endsWith('/changes.json')).slice(-4)) {
        if (thread.querySelector(`[data-file="${CSS.escape(file.path)}"]`)) continue;
        const report = await fetch(file.url).then(r => r.json());
        const entry = h('article', {
          'data-file': file.path
        }, changes(report));
        thread.append(entry);
      }
      if (job.status === 'awaiting_review' && rows.length && !thread.querySelector('.ready')) thread.append(
        h('a', {
          class: 'ready btn',
          href: `#/job/${id}/video`
        }, 'New version ready — Video'));
    } catch {}
  }
  async function refresh() {
    if (closed || busy) return;
    busy = true;
    const revision = stateRevision;
    try {
      const [value, image] = await Promise.all([api(url), api(url + '/live-preview')]);
      if (closed || revision !== stateRevision) return;
      job = value;
      store.set({
        currentJob: job
      });
      error.replaceChildren();
      text(heading, job.title);
      const metadata = `${job.status}:${job.style_name}:${job.created_at}`;
      if (meta.dataset.key !== metadata) {
        meta.dataset.key = metadata;
        meta.replaceChildren(badge(job.status), h('span', {
          class: 'mu sm',
          title: job.style_choice?.reason || ''
        }, job.style_name + ' · ' + (job.source_url || 'Owner brief/script') + ' · ' + zonedTime(job.created_at)));
      }
      approveButton.disabled = job.status !== 'awaiting_review' || !!job.needs_resume_from && ![
        'review_gate', 'publish'
      ].includes(job.needs_resume_from);
      approveButton.title = approveButton.disabled ?
        'The video must finish and await review before approval.' : 'Approve reviewed video';
      approveButton.classList.toggle('glow', job.status === 'awaiting_review');
      cancel.disabled = ['published', 'cancelled'].includes(job.status);
      chat.disabled = send.disabled = job.status === 'cancelled';
      if (job.status === 'cancelled') text(chatState,
        'This job is cancelled. Retry it before sending changes.');
      preview.update(job, image.url);
      download.hidden = !job.quick_links.video;
      if (job.quick_links.video) download.href = job.quick_links.video;
      track.update(job);
      if (['failed', 'cancelled'].includes(job.status) || job.needs_resume_from && !['review_gate',
          'publish'
        ].includes(job.needs_resume_from)) {
        if (failure.dataset.status !== job.status) {
          const stage = dropdown(job.resumable_stages);
          failure.dataset.status = job.status;
          failure.replaceChildren(h('div', {
            class: 'banner'
          }, h('p', {}, job.last_error || (job.needs_resume_from ?
            'Saved edits need a new render. Retry from ' + job.needs_resume_from + '.' :
            'The job was cancelled.')), h('div', {
            class: 'row'
          }, button('Retry', () => api(url + '/resume', 'POST', {})), stage, button(
            'Retry from stage', () => api(url + '/resume', 'POST', {
              from_stage: stage.value
            })))));
        }
      } else {
        failure.replaceChildren();
        failure.dataset.status = '';
      }
      const quality = JSON.stringify(job.qc);
      if (qc.dataset.value !== quality) {
        qc.dataset.value = quality;
        qc.replaceChildren(qualityChecks(job.qc));
      }
      logs.update(job);
      const nextSignature = JSON.stringify(job.pipeline.map(s => [s.stage, s.version, s.status]));
      if (signature !== nextSignature) {
        signature = nextSignature;
        currentTab?.refresh?.();
        feedbackHistory();
      }
    } catch (e) {
      if (!closed) error.replaceChildren(errorPanel(e, refresh));
    } finally {
      busy = false;
      if (revision !== stateRevision && !closed) queueMicrotask(refresh);
    }
  }
  async function redo(overwrite = false) {
    if (!chat.value.trim()) return;
    text(chatState, 'Working...');
    send.disabled = true;
    try {
      const report = await api(url + '/redo', 'POST', {
        feedback: chat.value,
        overwrite_edits: overwrite
      });
      chat.value = '';
      text(chatState, report.summary || 'Changes saved.');
      thread.append(changes(report, job?.style_name));
      await refresh();
      await feedbackHistory();
    } catch (e) {
      text(chatState, e.message);
      if (e.code === 'owner_edits_conflict') confirm('Replace saved text edits?', e.message, () => redo(
        true));
    } finally {
      send.disabled = job?.status === 'cancelled';
    }
  }
  chat.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      redo();
    }
  });
  const mutated = event => {
    if (event.detail.id === id) {
      stateRevision++;
      approveButton.disabled = true;
      refresh();
    }
  };
  window.addEventListener('job-mutated', mutated);
  const unsub = store.subscribe((state, patch) => {
    if (patch.event && (!patch.event.job_id || patch.event.job_id === id)) refresh();
  });
  timer = setInterval(refresh, 3000);
  changeTab(route.tab || remember('job-tab:' + id) || 'video');
  refresh();
  return {
    node,
    route: r => changeTab(r.tab),
    close() {
      closed = true;
      clearInterval(timer);
      unsub();
      window.removeEventListener('job-mutated', mutated);
      logs.close();
      currentTab?.close?.();
      setGuard(null);
      window.removeEventListener('beforeunload', before);
    }
  };
}
