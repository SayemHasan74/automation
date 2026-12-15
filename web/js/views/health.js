import {
  h,
  button,
  text
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  store
} from '../store.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  openFolder
} from '../components/files.js';
import {
  logpanel
} from '../components/logpanel.js';
import {
  usageChart
} from '../components/charts.js';
import {
  managed,
  dateTime
} from './manage_shared.js';
import {
  bytes,
  duration
} from '../format.js';
export function view() {
  return managed('Health', async ({
    refresh
  }) => {
    const [checks, state, disk, history, backups] = await Promise.all([api('/health'), api('/state'), api('/disk'), api('/usage/history?days=14'), api('/backups')]);
    const results = h('div', {
        role: 'status'
      }),
      logs = logpanel(null);
    logs.update({
      status: 'running'
    });
    const restart = button('Restart app', () => confirm('Restart GuideForge?', 'The app will disconnect briefly and this page will reconnect when it returns.', async () => {
      await api('/app/restart', 'POST', {});
      text(results, 'Restarting...');
    }));
    restart.disabled = !!state.current_job_id || ['running', 'publishing'].includes(state.runner_status);
    restart.title = restart.disabled ? 'Wait for the running video to finish.' : '';
    const actionMap = {
      'open-settings-telegram': '#/settings/telegram',
      'open-settings-platforms': '#/settings/platforms',
      'open-jobs': '#/jobs',
      'open-assets': '#/assets'
    };
    const node = h('div', {
      class: 'stack'
    }, h('section', {
      class: 'panel'
    }, h('div', {
      class: 'row between'
    }, h('h2', {}, 'Doctor checklist'), button('Re-run', refresh)), checks.map(check => h('article', {
      class: 'file-row'
    }, h('div', {}, h('strong', {
      class: check.status === 'ok' ? 'success' : check.status === 'fail' ? 'er' : 'wa'
    }, check.status.toUpperCase() + ' · ' + check.name), h('p', {}, check.detail), check.status !== 'ok' && h('p', {
      class: 'mu'
    }, check.how_to_fix || check.fix_hint)), check.action && actionMap[check.action] && h('a', {
      class: 'btn',
      href: actionMap[check.action]
    }, 'Open the right screen')))), h('section', {
      class: 'panel'
    }, h('h2', {}, 'PC status'), h('p', {}, `Runner ${state.runner_status} · ${state.queue_length} queued · Bot ${state.bot_connected===true?'connected':state.bot_connected===false?'not connected':'unknown'}`), h('p', {
      class: disk.free < 20 * 1024 ** 3 ? 'wa' : 'mu'
    }, `${bytes(disk.free)} free of ${bytes(disk.total)}`), h('p', {
      class: 'mu'
    }, `${state.version} · ${state.git_commit||'Commit unavailable'} · uptime ${duration(state.uptime_seconds)}`)), h('div', {
      class: 'grid g2'
    }, usageChart(history, 'video', 'Videos'), usageChart(history, 'llm_call', 'Codex calls'), usageChart(history, 'image_call', 'Images'), usageChart(history, 'upload', 'Account uploads')), h('section', {
      class: 'panel'
    }, h('h2', {}, 'Maintenance'), h('div', {
      class: 'row'
    }, button('Backup now', async () => {
      const result = await api('/maintenance/backup', 'POST', {});
      text(results, 'Backup saved: ' + result.path);
    }), button('Clear cache', () => confirm('Move cache to trash?', 'Cached data will move to data/trash. Videos and settings stay in place.', async () => {
      const result = await api('/maintenance/clear-cache', 'POST', {});
      text(results, bytes(result.freed_bytes) + ' moved out of the cache.');
    })), button('Cleanup old downloads', () => confirm('Move old downloads to trash?', 'Old source files, temporary uploads and old logs selected by your cleanup settings will move to data/trash.', async () => {
      const result = await api('/maintenance/cleanup', 'POST', {});
      results.replaceChildren(h('p', {}, `${result.files.length} files · ${bytes(result.bytes)} moved to trash`), h('ul', {}, result.files.map(file => h('li', {}, file))));
    })), restart), results, h('h3', {}, 'Backups'), !backups.length && h('p', {
      class: 'empty'
    }, 'No backups yet.'), backups.map(b => h('p', {}, `${dateTime(b.date)} · ${bytes(b.size)} · ${b.name}`)), button('Open backups folder', () => openFolder({
      kind: 'backups'
    }))), h('section', {}, h('h2', {}, 'App logs'), logs.node));
    return {
      node,
      close: () => logs.close()
    };
  });
}
