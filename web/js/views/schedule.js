import {
  h,
  field,
  button,
  text,
  readable
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  dropdown
} from '../components/dropdown.js';
import {
  schemaform,
  inferSchema,
  labels
} from '../components/schemaform.js';
import {
  editor
} from '../components/editor.js';
import {
  confirm
} from '../components/modal.js';
import {
  managed,
  dateTime
} from './manage_shared.js';
export function view() {
  let topicQuery = '',
    topicTimer;
  return managed('Schedule and sources', async ({
    refresh,
    scope
  }) => {
    const [schedule, config, profiles, history, last, topics, state, labelMap] = await Promise.all([api('/schedule'), api('/config/schema'), api('/styles'), api('/schedule/history'), api('/discover/last'), api('/topics/count'), api('/state'), labels()]);
    const root = h('div', {
        class: 'stack'
      }),
      choices = [{
        value: 'auto',
        label: 'Auto-pick'
      }, ...profiles.map(p => p.name)];
    let tools;
    const weekdays = new Set(schedule.weekdays);
    const dailyValues = {
      ...schedule
    };
    delete dailyValues.weekdays;
    const daily = schemaform(inferSchema(dailyValues), dailyValues, {
      prefix: 'schedule',
      labels: labelMap,
      onChange: () => tools.changed()
    });
    tools = editor(() => ({
      ...daily.value(),
      weekdays: [...weekdays].sort()
    }), value => api('/schedule', 'PUT', value), refresh, scope);
    const jobs = h('div');
    root.append(h('section', {
      class: 'panel'
    }, h('h2', {}, 'Daily run'), h('p', {
      class: 'mu'
    }, 'Time zone: ' + state.timezone + ' · Next run: ' + dateTime(state.schedule_next_run)), daily.node, h('div', {
      class: 'row'
    }, ...['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day, index) => field(day, h('input', {
      type: 'checkbox',
      checked: weekdays.has(index),
      onChange: e => {
        if (e.target.checked) weekdays.add(index);
        else weekdays.delete(index);
        tools.changed();
      }
    })))), tools.node, button('Run now', () => confirm('Run the daily queue now?', 'Discovery will find candidates and queue videos within your daily limits. Nothing is approved or published automatically.', async () => {
      const result = await api('/schedule/run-now', 'POST', {});
      jobs.replaceChildren(h('p', {}, result.note || 'Daily run started.'), ...(result.jobs || []).map(id => h('a', {
        class: 'btn',
        href: '#/job/' + id + '/video'
      }, id)));
    })), jobs, h('p', {
      class: 'mu'
    }, 'Nothing is ever published automatically.')));
    let discoveryTools;
    const discovery = schemaform(config.schema.$defs.DiscoveryConfig || inferSchema(config.values.discovery), config.values.discovery, {
      prefix: 'discovery',
      rootSchema: config.schema,
      labels: labelMap,
      onChange: () => discoveryTools.changed()
    });
    discoveryTools = editor(() => discovery.value(), value => api('/settings', 'PUT', {
      discovery: value
    }), refresh, scope);
    root.append(h('section', {
      class: 'panel'
    }, h('h2', {}, 'Discovery settings'), discovery.node, discoveryTools.node));
    for (const [kind, title] of [
        ['sources', 'Sources'],
        ['searches', 'Searches'],
        ['mychannels', 'My channels']
      ]) {
      const rows = await api('/' + kind),
        input = h('input', {
          placeholder: kind === 'searches' ? 'Search words' : 'Channel or profile URL'
        }),
        style = dropdown(choices),
        list = h('div');
      for (const [index, row] of rows.entries()) {
        const value = typeof row === 'string' ? row : row.url || row.query,
          selected = dropdown(choices, row.style || 'auto', async value => {
            await api('/' + kind + '/' + (index + 1), 'PATCH', {
              style: value
            });
          });
        list.append(h('div', {
          class: 'file-row'
        }, h('span', {}, value), h('div', {
          class: 'row'
        }, selected, button('Remove', () => confirm('Remove source?', 'This removes it from discovery. You can add it again.', async () => {
          await api('/' + kind + '/' + (index + 1), 'DELETE');
          refresh();
        })))));
      }
      const section = h('section', {
        class: 'panel'
      }, h('h2', {}, title), list, !rows.length && h('p', {
        class: 'empty'
      }, 'No ' + title.toLowerCase() + ' added yet.'), h('div', {
        class: 'grid g2'
      }, field(kind === 'searches' ? 'Search' : 'URL', input), field('Style', style)), button('Add ' + (kind === 'searches' ? 'search' : 'source'), async () => {
        await api('/' + kind, 'POST', {
          [kind === 'searches' ? 'query' : 'url']: input.value,
          style: style.value
        });
        refresh();
      }));
      if (kind === 'mychannels') section.append(button('Sync now', async () => {
        await api('/mychannels/sync', 'POST', {});
        refresh();
      }), h('p', {}, topics.count + ' known titles'), ...topics.channels.map(channel => h('p', {
        class: 'mu sm'
      }, channel.url + ' · ' + channel.count + ' titles · Last sync: ' + dateTime(channel.last_sync))));
      root.append(section);
    }
    const topicResults = h('div'),
      topicInput = h('input', {
        value: topicQuery,
        placeholder: 'Search known topics',
        onInput: e => {
          topicQuery = e.target.value;
          clearTimeout(topicTimer);
          topicTimer = setTimeout(async () => {
            const rows = await api('/topics?q=' + encodeURIComponent(topicQuery));
            topicResults.replaceChildren(...rows.map(r => h('p', {}, r.title)));
          }, 300);
        }
      });
    root.append(h('section', {
      class: 'panel'
    }, h('h2', {}, 'Known topics'), field('Find a topic', topicInput), topicResults));
    const candidates = h('div');

    function show(result) {
      candidates.replaceChildren(...result.candidates.map(c => h('article', {
        class: 'panel'
      }, h('a', {
        href: c.url,
        target: '_blank',
        rel: 'noopener noreferrer'
      }, c.title), h('p', {
        class: 'mu'
      }, `${c.meta?.uploader||'Unknown uploader'} · ${c.meta?.views||'Unknown'} views · ${c.meta?.age_days??'Unknown'} days · score ${c.score}`), h('p', {}, c.meta?.reason || ''), h('p', {
        class: 'mu'
      }, 'Style: ' + (c.meta?.source_style || 'Auto-pick')), button('Make', async () => {
        const job = await api('/discover/make', 'POST', {
          link: c.url,
          notes: c.meta?.reason,
          style: c.meta?.source_style || 'auto'
        });
        location.hash = '/job/' + job.id + '/video';
      }))), h('details', {}, h('summary', {}, 'Dropped candidates (' + result.dropped.length + ')'), ...result.dropped.map(c => h('p', {}, (c.title || c.url || 'Candidate') + ': ' + c.reason))));
      if (!result.candidates.length) candidates.prepend(h('p', {
        class: 'empty'
      }, 'No discovery candidates yet.'));
    }
    show(last);
    root.append(h('section', {
      class: 'panel'
    }, h('h2', {}, 'Discovery'), button('Run discovery now', () => confirm('Run discovery?', 'Read your sources and rank new candidates. This does not publish anything.', async () => show(await api('/discover', 'POST', {})))), candidates), h('section', {
      class: 'panel'
    }, h('h2', {}, 'Daily history'), !history.length && h('p', {
      class: 'empty'
    }, 'No daily runs recorded yet.'), ...history.slice(0, 30).map(row => h('article', {}, h('h3', {}, dateTime(row.started_at)), h('p', {}, `${row.found} found · ${row.made} made · ${row.note}`)))));
    return {
      node: root,
      close() {
        tools.close();
        discoveryTools.close();
        clearTimeout(topicTimer);
      }
    };
  });
}
