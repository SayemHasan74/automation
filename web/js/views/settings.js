import {
  h,
  field,
  button,
  text,
  readable
} from '../dom.js';
import {
  api,
  copy
} from '../api.js';
import {
  store
} from '../store.js';
import {
  dropdown
} from '../components/dropdown.js';
import {
  toggle
} from '../components/switch.js';
import {
  schemaform,
  inferSchema,
  labels,
  patch
} from '../components/schemaform.js';
import {
  editor
} from '../components/editor.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  openFolder
} from '../components/files.js';
import {
  toast
} from '../components/toast.js';
import {
  managed,
  dateTime,
  yesConfirm
} from './manage_shared.js';
export function view(route) {
  return managed('Settings', async ({
    refresh,
    scope
  }) => {
    const [config, models, platforms, session, state, labelMap] = await Promise.all([api('/config/schema'), api('/models'), api('/platforms'), api('/session'), api('/state'), labels()]);
    const values = config.values,
      sections = h('div', {
        class: 'settings-sections'
      }),
      navigation = h('nav', {
        class: 'settings-nav',
        'aria-label': 'Settings sections'
      }),
      root = h('div', {
        class: 'settings-layout'
      }, navigation, sections),
      editors = [];
    let authTimers = [];

    function section(key, title) {
      const details = h('details', {
        class: 'panel settings-section',
        open: !route.id || route.id === key,
        id: 'settings-' + key
      }, h('summary', {}, h('h2', {}, title)));
      sections.append(details);
      navigation.append(button(title, () => {
        details.open = true;
        details.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }));
      return details;
    }
    async function save(body) {
      if (body.publish?.allow_public === true) {
        const answer = await yesConfirm('Allow public posting?', 'This enables publishing immediately after a video is approved. Type YES to enable it.', () => api('/settings', 'PUT', {
          ...body,
          confirm_text: 'YES'
        }));
        if (answer.cancelled) throw new Error('Change not saved.');
        return;
      }
      return api('/settings', 'PUT', body);
    }

    function form(container, prefix, current, schema) {
      let controls;
      const f = schemaform(schema || inferSchema(current), current, {
        rootSchema: config.schema,
        prefix,
        labels: labelMap,
        onChange: () => controls.changed()
      });
      controls = editor(() => f.value(), async next => {
        const change = patch(current, next);
        if (!change) return;
        try {
          await save(prefix ? {
            [prefix]: change
          } : change);
        } catch (e) {
          f.showError(e.message);
          throw e;
        }
      }, refresh, scope);
      editors.push(controls);
      container.append(f.node, controls.node);
      return f;
    }
    const modelSection = section('models', 'Models');
    for (const [task, model] of Object.entries(models)) {
      if (task === 'choices') continue;
      const name = h('input', {
          value: model.model || '',
          placeholder: 'Codex default (empty)',
          'aria-label': task + ' model'
        }),
        select = dropdown([{
          value: '',
          label: 'Codex default'
        }, ...(models.choices || []).map(v => ({
          value: v,
          label: v
        }))], model.model || '', v => {
          name.value = v;
          controls.changed();
        }),
        status = h('p', {
          class: 'mu'
        });
      const controls = editor(() => name.value, async value => {
        await api('/models/' + task, 'PUT', {
          name: value
        });
        text(status, 'Model saved');
      }, refresh, scope);
      editors.push(controls);
      name.addEventListener('input', controls.changed);
      modelSection.append(h('article', {
        class: 'panel'
      }, h('h3', {}, task === 'default' ? 'Default' : task.replaceAll('_', ' ')), h('p', {
        class: 'mu'
      }, 'From ' + model.source), h('div', {
        class: 'grid g2'
      }, field('Pick a model', select), field('Or type any name', name)), h('div', {
        class: 'row'
      }, controls.node, button('Test model', async () => {
        text(status, 'Checking...');
        const started = performance.now(),
          result = await api('/models/' + task + '/test', 'POST', {
            name: name.value
          });
        text(status, (result.ok ? 'OK' : 'Could not connect') + ' · ' + ((performance.now() - started) / 1000).toFixed(1) + ' seconds · ' + result.detail);
      })), status));
    }
    const limits = section('limits', 'Daily limits');
    form(limits, 'limits', values.limits, config.schema.$defs.Limits);
    limits.append(h('p', {
      class: 'mu'
    }, Object.entries(state.usage).map(([key, v]) => key.replaceAll('_', ' ') + ': ' + v.used + '/' + v.limit).join(' · ')));
    const connections = section('platforms', 'Platforms');
    let secretStates = {};
    if (session.local) secretStates = await api('/secrets');

    function secretField(key) {
      const status = h('span', {
          class: 'mu'
        }, secretStates[key] || 'not set'),
        input = h('input', {
          type: 'password',
          autocomplete: 'new-password',
          placeholder: session.local ? 'Enter a new value' : 'Do this on the PC',
          disabled: !session.local
        });
      return h('div', {
        class: 'field'
      }, h('label', {}, key.replaceAll('_', ' ')), h('div', {
        class: 'row'
      }, input, status, session.local && button('Save secret', async () => {
        await api('/secrets', 'PUT', {
          key,
          value: input.value
        });
        input.value = '';
        text(status, 'set');
        toast('Saved. Restart if this service is already running.');
      }), session.local && button('Remove secret', () => confirm('Remove this saved value?', 'The value will be removed from the PC’s .env file. You can enter it again later.', async () => {
        await api('/secrets/' + key, 'DELETE');
        text(status, 'not set');
      }))), !session.local && h('small', {
        class: 'mu'
      }, 'Use the PC’s own browser so credentials are not entered from another device.'));
    }
    for (const [platform, spec] of Object.entries(platforms)) {
      const enabled = h('input', {
          type: 'checkbox',
          checked: spec.enabled
        }),
        mode = dropdown(spec.modes, spec.default_mode),
        connection = h('p', {
          class: 'mu'
        }, 'Checking connection...'),
        card = h('article', {
          class: 'panel'
        }, h('h3', {}, platform), field('Enabled', enabled), field('Default posting mode', mode), button('Save platform', async () => {
          const names = new Set(values.platforms.enabled);
          if (enabled.checked) names.add(platform);
          else names.delete(platform);
          await api('/settings', 'PUT', {
            platforms: {
              enabled: [...names]
            },
            publish: {
              modes: {
                [platform]: mode.value
              }
            }
          });
          values.platforms.enabled = [...names];
          toast('Platform saved');
        }), connection);
      async function authStatus() {
        const status = await api('/auth/' + platform + '/status');
        text(connection, status.status + (status.expiry ? ' · expires ' + dateTime(status.expiry) : '') + (status.last_error ? ' · ' + status.last_error : ''));
        return status;
      }
      authStatus().catch(e => text(connection, e.message));
      if (['youtube', 'tiktok'].includes(platform)) {
        card.append(session.local ? button('Connect', async () => {
          await api('/auth/' + platform + '/start', 'POST', {});
          text(connection, 'Waiting for sign-in in the browser on the PC');
          const timer = setInterval(async () => {
            const status = await authStatus();
            if (status.status !== 'waiting for sign-in') clearInterval(timer);
          }, 2000);
          authTimers.push(timer);
        }) : h('p', {
          class: 'mu'
        }, 'Do this on the PC: sign-in opens a browser on that computer.'), session.local && button('Disconnect', () => confirm('Disconnect ' + platform + '?', 'The saved sign-in moves to data/trash. Existing posts are not changed.', async () => {
          await api('/auth/' + platform + '/disconnect', 'POST', {
            confirm: true
          });
          authStatus();
        })));
      }
      const keys = {
        youtube: ['YOUTUBE_CLIENT_SECRETS_FILE'],
        tiktok: ['TIKTOK_CLIENT_KEY', 'TIKTOK_CLIENT_SECRET'],
        facebook: ['FACEBOOK_PAGE_ID', 'FACEBOOK_PAGE_TOKEN'],
        instagram: ['INSTAGRAM_USER_ID', 'INSTAGRAM_ACCESS_TOKEN']
      } [platform];
      card.append(...keys.map(secretField));
      if (['facebook', 'instagram'].includes(platform)) card.append(h('ol', {}, h('li', {}, 'Create the platform app and allow the required publishing permissions.'), h('li', {}, 'Copy your page or account ID and access token into the fields above.'), h('li', {}, 'Save them, then choose a supported mode. Every video still needs approval.')), h('a', {
        href: '/api/help/publishing',
        target: '_blank',
        rel: 'noopener'
      }, 'Publishing setup instructions'));
      const limitValues = {
        ...spec.limits
      };
      let limitControls;
      const limitForm = schemaform(inferSchema(limitValues), limitValues, {
        onChange: () => limitControls.changed()
      });
      limitControls = editor(() => limitForm.value(), v => api('/platforms/' + platform + '/limits', 'PUT', {
        values: v
      }), refresh, scope);
      editors.push(limitControls);
      card.append(h('details', {}, h('summary', {}, 'Platform text limits'), limitForm.node, limitControls.node, button('Reset platform limits', () => confirm('Reset platform limits?', 'This removes machine-local limit overrides.', async () => {
        await api('/platforms/' + platform + '/limits', 'PUT', {
          reset: true
        });
        refresh();
      }))));
      connections.append(card);
    }
    const publicSwitch = toggle('Allow public publishing', values.publish.allow_public, on => {
      if (on) yesConfirm('Allow public publishing?', 'This permits immediate public posting after you approve a video. Type YES to enable it.', async () => {
        await api('/settings', 'PUT', {
          publish: {
            allow_public: true
          },
          confirm_text: 'YES'
        });
        refresh();
      });
      else confirm('Disable public publishing?', 'Public modes will become unavailable.', async () => {
        await api('/settings', 'PUT', {
          publish: {
            allow_public: false
          }
        });
        refresh();
      });
    });
    connections.append(publicSwitch);
    form(section('packaging', 'Posting text'), 'packaging', values.packaging, config.schema.$defs.Packaging);
    const telegram = section('telegram', 'Telegram');
    telegram.append(secretField('TELEGRAM_BOT_TOKEN'), secretField('TELEGRAM_ALLOWED_USER_ID'), h('p', {
      class: 'mu'
    }, 'Bot ' + (state.bot_connected === true ? 'connected' : state.bot_connected === false ? 'not connected' : 'status unknown')), h('ol', {}, h('li', {}, 'Create a bot with BotFather in Telegram.'), h('li', {}, 'Save the bot token and your allowed user ID above.'), h('li', {}, 'Restart GuideForge after changing the token, then start the bot on this PC.')), button('Restart app', () => confirm('Restart GuideForge?', 'Reconnects this page after restarting the app. Running work must finish first.', async () => {
      await api('/app/restart', 'POST', {});
    })));
    form(telegram, 'bot', values.bot, config.schema.$defs.Bot);
    const access = section('access', 'Dashboard access');
    if (session.local) {
      const data = await api('/dashboard/access');
      access.append(...data.addresses.map(address => h('p', {}, h('a', {
        href: address,
        target: '_blank',
        rel: 'noopener'
      }, address))), h('p', {
        class: 'mu'
      }, 'Allow access only from devices you trust. Use Tailscale when away from home. Changes to the listening address need a restart.'), toggle('Allow other devices on my network', data.remote, on => confirm('Change network access?', 'Changing this setting needs an app restart. Other devices will need the dashboard token.', async () => {
        await api('/dashboard/access', 'POST', {
          remote: on
        });
        refresh();
      })), data.remote && button('Reveal token once', async () => {
        const result = await api('/dashboard/token/reveal', 'POST', {});
        const token = h('code', {}, result.token);
        const dialog = modal('Dashboard token — shown once', h('div', {}, token, button('Copy token', () => copy(result.token))));
        dialog.addEventListener('close', () => token.textContent = '');
      }), data.remote && button('Rotate token', () => confirm('Replace the dashboard token?', 'Other devices must log in again with the new token.', async () => {
        await api('/dashboard/token/rotate', 'POST', {});
        refresh();
      })));
    } else access.append(h('p', {
      class: 'mu'
    }, 'Do this on the PC. Network access and tokens cannot be changed from another device.'));
    const notifications = section('notifications', 'Notifications');
    notifications.append(toggle('Notify this browser', values.dashboard.notifications, async on => {
      if (on) {
        if (!('Notification' in window)) {
          toast('This browser does not support notifications.', 'error');
          return;
        }
        if (await Notification.requestPermission() !== 'granted') {
          toast('Notifications were not allowed.', 'error');
          return;
        }
      }
      await api('/settings', 'PUT', {
        dashboard: {
          notifications: on
        }
      });
      toast(on ? 'Notifications enabled' : 'Notifications disabled');
    }), h('p', {
      class: 'mu'
    }, 'Default off. Notifications appear for review requests, failed videos and daily-run problems.'));
    const updates = section('updates', 'Updates'),
      updateStatus = h('div');
    async function checkUpdates() {
      const value = await api('/updates');
      const update = button('Update', () => confirm('Update the app?', 'Pull committed updates and install their requirements. Local changes will never be stashed or reset.', async () => {
        const result = await api('/updates/apply', 'POST', {});
        updateStatus.replaceChildren(h('pre', {
          class: 'diff-box'
        }, result.result), button('Restart app', () => api('/app/restart', 'POST', {})));
      }));
      update.disabled = !!state.current_job_id || value.dirty || !value.updates;
      update.title = value.dirty ? 'Resolve local changes first.' : state.current_job_id ? 'Wait for the video to finish.' : !value.updates ? 'No pending updates.' : '';
      updateStatus.replaceChildren(h('p', {}, `${state.version} · ${value.branch||''} · ${value.commit||'Commit unavailable'}`), h('ul', {}, (value.pending_commits || []).map(v => h('li', {}, v))), h('p', {
        class: 'mu'
      }, update.title), update);
    }
    updates.append(button('Check now', checkUpdates), updateStatus);
    checkUpdates();
    section('folders', 'Folders').append(h('div', {
      class: 'row'
    }, ...['data', 'exports', 'uploads', 'backups', 'style', 'assets', 'config'].map(kind => button('Open ' + kind, () => openFolder({
      kind
    })))));
    const advanced = section('advanced', 'Advanced');
    advanced.append(h('p', {
      class: 'banner'
    }, 'Folder, dashboard address and port changes need an app restart. Environment values take priority again after restart.'));
    let advancedTools;
    const advancedForm = schemaform(config.schema, values, {
      rootSchema: config.schema,
      labels: labelMap,
      origin: path => config.environment_keys?.some(p => path === p || path.startsWith(p + '.')) ? 'environment' : path.split('.').reduce((v, k) => v?.[k], config.local_overrides) !== undefined ? 'this PC' : 'defaults',
      reset: path => confirm('Reset this setting?', 'Remove the machine-local override for ' + path + '. Environment overrides, if present, still apply.', async () => {
        await api('/settings/reset', 'POST', {
          path
        });
        refresh();
      }),
      onChange: () => advancedTools.changed()
    });
    advancedTools = editor(() => advancedForm.value(), next => save(patch(values, next) || {}), refresh, scope);
    editors.push(advancedTools);
    advanced.append(advancedForm.node, advancedTools.node, h('details', {}, h('summary', {}, 'Current local.json (read only)'), h('pre', {
      class: 'diff-box'
    }, JSON.stringify(config.local_overrides, null, 2))));
    if (route.id) setTimeout(() => document.querySelector('#settings-' + CSS.escape(route.id))?.scrollIntoView(), 0);
    return {
      node: root,
      close() {
        editors.forEach(e => e.close());
        authTimers.forEach(clearInterval);
      }
    };
  });
}
