import {
  h,
  field,
  button,
  text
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
  historyPanel
} from '../components/history.js';
import {
  filepicker
} from '../components/filepicker.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  openFolder
} from '../components/files.js';
import {
  managed,
  assetUrl
} from './manage_shared.js';
import {
  words
} from '../format.js';
export function view(route) {
  let tab = 'Writing rules',
    lastFile = 'style_guide.md',
    referenceOrder = [];
  const name = route.id;
  return managed('Edit style: ' + name, async ({
    scope,
    refresh
  }) => {
    const [profile, assets, config, labelMap] = await Promise.all([api('/styles/' + encodeURIComponent(name)), api('/assets'), api('/config/schema'), labels()]);
    const files = profile.files,
      changedFiles = {},
      body = h('div'),
      holder = h('div');
    const unsaved = h('p', {
      class: 'mu',
      role: 'status'
    });
    body.append(unsaved);
    const dirtyCheck = scope.add(() => Object.keys(changedFiles).length > 0);
    const dirtyTimer = setInterval(() => text(unsaved, Object.keys(changedFiles).length ? '● Unsaved changes' : ''), 250);
    let activeEditor, closeEditor = () => {};
    const get = file => changedFiles[file] ?? files[file]?.content ?? (file.endsWith('.json') ? '{}' : '');
    const saveFile = async (file, value) => {
      await api('/styles/' + encodeURIComponent(name) + '/files/' + file, 'PUT', {
        content: typeof value === 'string' ? value : JSON.stringify(value, null, 2)
      });
      files[file] = {
        ...files[file],
        content: typeof value === 'string' ? value : JSON.stringify(value, null, 2)
      };
      delete changedFiles[file];
    };
    const saveAll = async () => {
      for (const [file, value] of Object.entries(changedFiles)) {
        if (file.endsWith('.json')) JSON.parse(value);
      }
      for (const [file, value] of Object.entries(changedFiles)) await saveFile(file, value);
      refresh();
    };
    body.append(h('div', {
      class: 'row'
    }, h('span', {
      class: 'badge'
    }, profile.topic?.video_kind || ''), button('Activate', () => api('/styles/' + encodeURIComponent(name) + '/activate', 'POST', {})), button('Preview this look', async () => {
      const wait = modal('Preview this look', h('p', {}, 'Rendering one still...'));
      try {
        const result = await api('/styles/' + encodeURIComponent(name) + '/preview', 'POST', {});
        wait.close();
        modal('Style preview', h('img', {
          class: 'preview',
          src: result.url,
          alt: 'Rendered style preview'
        }));
      } catch (e) {
        wait.close();
        throw e;
      }
    }), button('Open style folder', () => openFolder({
      kind: 'style',
      id: name === 'default' ? '' : 'profiles/' + name
    })), button('Save all', saveAll, true), button('Discard', () => {
      if (scope.guard()) refresh();
    })));
    const tabs = ['Writing rules', 'Look', 'Voice', 'Reference images', 'Saved rules', 'Topic wording', 'History'];
    const nav = h('div', {
      class: 'tabs'
    }, tabs.map(title => button(title, () => {
      if (scope.guard()) {
        closeEditor();
        tab = title;
        draw();
      }
    })));
    body.append(nav, holder);
    let listEditors = [];
    async function draw() {
      listEditors.forEach(e => e.close());
      listEditors = [];
      holder.replaceChildren();
      const filename = {
        'Writing rules': 'style_guide.md',
        Look: 'visual.json',
        Voice: 'voice.json',
        'Saved rules': 'feedback_rules.md',
        'Topic wording': 'topic.json'
      } [tab];
      if (filename) lastFile = filename;

      function tools(file, getValue, node, onChanged) {
        const controls = editor(getValue, value => saveFile(file, value), refresh, scope);
        listEditors.push(controls);
        node.addEventListener('input', () => {
          try {
            const value = getValue();
            changedFiles[file] = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
          } catch {}
          controls.changed();
          onChanged?.();
        });
        node.addEventListener('change', () => {
          try {
            const value = getValue();
            changedFiles[file] = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
          } catch {}
          controls.changed();
        });
        return controls.node;
      }
      if (tab === 'Writing rules') {
        const input = h('textarea', {
            class: 'mono large',
            value: get(filename)
          }),
          count = h('p', {
            class: 'mu'
          });
        const countWords = () => text(count, `${input.value.split('\n').length} lines · ${words(input.value)} words`);
        countWords();
        holder.append(h('p', {
          class: 'mu'
        }, 'Writing, scene planning and posting-text steps read these rules.'), field('Writing rules', input), count, tools(filename, () => input.value, input, countWords));
        const pronunciation = JSON.parse(get('pronunciation.json')),
          rows = h('div'),
          addWritten = h('input'),
          addSpoken = h('input'),
          pronError = h('p', {
            class: 'error'
          });

        function pronunciationRows() {
          rows.replaceChildren(...Object.entries(pronunciation).map(([written, spoken]) => {
            const input = h('input', {
              value: spoken,
              onInput: () => {
                pronunciation[written] = input.value;
                changedFiles['pronunciation.json'] = JSON.stringify(pronunciation);
              }
            });
            return h('div', {
              class: 'row'
            }, h('span', {}, written), input, button('Listen', () => play({
              text: input.value
            })), button('Remove', () => {
              delete pronunciation[written];
              changedFiles['pronunciation.json'] = JSON.stringify(pronunciation);
              pronunciationRows();
            }));
          }));
        }
        pronunciationRows();
        holder.append(h('h2', {}, 'Pronunciation'), rows, h('div', {
          class: 'grid g2'
        }, field('Written as', addWritten), field('Say as', addSpoken)), pronError, button('Add pronunciation', () => {
          if (!addWritten.value.trim() || !addSpoken.value.trim() || pronunciation[addWritten.value]) {
            text(pronError, 'Use a unique written phrase and its pronunciation.');
            return;
          }
          pronunciation[addWritten.value] = addSpoken.value;
          changedFiles['pronunciation.json'] = JSON.stringify(pronunciation);
          pronunciationRows();
        }), button('Save pronunciation', () => saveFile('pronunciation.json', pronunciation)));
      } else if (tab === 'Look' || tab === 'Topic wording') {
        let current = JSON.parse(get(filename));
        const schema = inferSchema(current);
        if (tab === 'Look') {
          if (schema.properties.camera?.properties.intensity) Object.assign(schema.properties.camera.properties.intensity, {
            minimum: 0,
            maximum: 1
          });
          if (schema.properties.text3d?.properties.depth) Object.assign(schema.properties.text3d.properties.depth, {
            minimum: 0,
            maximum: 2
          });
          if (schema.properties.background?.properties.mode) schema.properties.background.properties.mode = {
            enum: ['fallback', 'always']
          };
        }
        const swatches = h('div', {
          class: 'chips'
        });
        const form = schemaform(schema, current, {
          labels: labelMap,
          choices: tab === 'Look' ? {
            'guide.map_mode': [{value:'auto',label:'Auto: source zoom or smooth map views'},{value:'discrete',label:'Separate held source screenshots'}],
            'guide.presentation.frame_fit': [{value:'cover',label:'Fill the card (reference look)'},{value:'contain',label:'Show the entire image'}],
            'guide.presentation.template': [{value:'stacked_editorial',label:'Reference: stacked 3D headlines'},{value:'basic',label:'Simple fixed layout'}],
            'fonts.heading': [{
              value: '',
              label: 'Default'
            }, ...assets.fonts],
            'fonts.body': [{
              value: '',
              label: 'Default'
            }, ...assets.fonts],
            'background.active': [{
              value: '',
              label: 'None'
            }, ...assets.backgrounds.map(b => b.file)],
            'background.file': [{
              value: '',
              label: 'None'
            }, ...assets.backgrounds.map(b => b.file)],
            'captions.style': [{
              value: 'pop3d',
              label: '3D pop'
            }, {
              value: 'flat',
              label: 'Flat'
            }, {
              value: 'off',
              label: 'Off'
            }]
          } : {},
          onChange: value => {
            current = value;
            changedFiles[filename] = JSON.stringify(value, null, 2);
            controls.changed();
            if (tab === 'Look') swatches.replaceChildren(...Object.entries(value.colors || {}).map(([key, color]) => h('span', {
              class: 'swatch',
              style: {
                background: color
              },
              title: key + ': ' + color
            })));
          }
        });
        const controls = editor(() => form.value(), value => saveFile(filename, value), refresh, scope);
        listEditors.push(controls);
        const raw = h('textarea', {
          class: 'mono large',
          value: JSON.stringify(current, null, 2)
        });
        holder.append(tab === 'Look' ? swatches : h('p', {
          class: 'mu'
        }, 'These words guide the audience, structure, scenes and posting language of new videos.'), form.node, controls.node, h('details', {}, h('summary', {}, 'Advanced JSON'), raw, button('Save advanced JSON', async () => {
          const value = JSON.parse(raw.value);
          await saveFile(filename, value);
          refresh();
        })));
        raw.addEventListener('input', () => {
          changedFiles[filename] = raw.value;
        });
        if (tab === 'Look') {
          for (const role of ['heading', 'body']) {
            const select = form.node.querySelector('[data-path="fonts.' + role + '"] select');
            if (!select) continue;
            const sample = h('p', {
              class: 'font-sample'
            }, 'Best supercar under $2M 0123456789 @');
            select.closest('.field').append(sample);
            const preview = async () => {
              const file = select.value || assets.selected[role];
              if (!file) {
                sample.style.fontFamily = '';
                return;
              }
              try {
                const family = 'StyleFont' + crypto.randomUUID().replaceAll('-', '');
                const face = await new FontFace(family, `url("${assetUrl('fonts',file)}")`).load();
                document.fonts.add(face);
                sample.style.fontFamily = family;
              } catch {
                text(sample, 'This font cannot be previewed in the browser.');
              }
            };
            select.addEventListener('change', preview);
            preview();
          }
        }
        if (tab === 'Look') swatches.replaceChildren(...Object.entries(current.colors || {}).map(([key, color]) => h('span', {
          class: 'swatch',
          style: {
            background: color
          },
          title: key + ': ' + color
        })));
      } else if (tab === 'Voice') {
        const values = JSON.parse(get(filename));
        let voices = [];
        try {
          voices = await api('/voices');
        } catch (e) {
          holder.append(h('p', {
            class: 'error'
          }, e.message), button('Retry voices', draw));
        }
        const voice = dropdown([{
          value: '',
          label: 'Profile default'
        }, ...voices.map(v => ({
          value: v.name,
          label: `${v.locale} · ${v.gender} · ${v.name}`
        }))], values.voice || '');
        const form = h('div', {}, field('Voice', voice));
        const sliders = {};
        for (const [key, unit, min, max] of [
            ['rate', '%', -50, 50],
            ['pitch', 'Hz', -30, 30],
            ['volume', '%', -50, 50]
          ]) {
          const slider = h('input', {
              type: 'range',
              min,
              max,
              value: parseInt(values[key]) || 0
            }),
            value = h('span', {}, slider.value + unit);
          slider.addEventListener('input', () => text(value, slider.value + unit));
          sliders[key] = slider;
          form.append(field(key, h('div', {
            class: 'row'
          }, slider, value)));
        }
        const read = () => ({
          voice: voice.value,
          ...Object.fromEntries(Object.entries(sliders).map(([key, input]) => [key, `${Number(input.value)>=0?'+':''}${input.value}${key==='pitch'?'Hz':'%'}`]))
        });
        holder.append(form, tools(filename, read, form), button('Play sample with these settings', () => play(read())));
      } else if (tab === 'Reference images') {
        const refs = Object.keys(files).filter(k => k.startsWith('refs/')).sort();
        referenceOrder = refs.map(r => r.split('/').at(-1));
        const grid = h('div', {
          class: 'grid g3'
        });
        for (const [index, file] of referenceOrder.entries()) {
          grid.append(h('article', {
            class: 'panel',
            draggable: true,
            onDragstart: e => e.dataTransfer.setData('text/plain', file),
            onDragover: e => e.preventDefault(),
            onDrop: async e => {
              e.preventDefault();
              const from = e.dataTransfer.getData('text/plain');
              if (!referenceOrder.includes(from)) return;
              const order = referenceOrder.filter(v => v !== from);
              order.splice(index, 0, from);
              await api('/styles/' + name + '/refs', 'PUT', {
                order
              });
              refresh();
            }
          }, h('img', {
            class: 'media-image',
            src: '/api/styles/' + name + '/file/refs/' + encodeURIComponent(file),
            alt: file
          }), h('div', {
            class: 'row'
          }, button('Move earlier', async () => {
            if (!index) return;
            const order = [...referenceOrder];
            [order[index - 1], order[index]] = [order[index], order[index - 1]];
            await api('/styles/' + name + '/refs', 'PUT', {
              order
            });
            refresh();
          }), button('Remove', () => confirm('Remove reference image?', 'The image moves to data/trash.', async () => {
            await api('/styles/' + name + '/refs/' + encodeURIComponent(file), 'DELETE');
            refresh();
          })))));
        }
        holder.append(h('p', {
          class: 'mu'
        }, 'The first two reference images are sent to every image generation. Drag to reorder, or use Move earlier. Maximum 12 JPG, PNG or WebP images.'), grid, filepicker('Upload reference images', 'image', async row => {
          await api('/styles/' + name + '/refs', 'POST', {
            upload_id: row.id
          });
          refresh();
        }, {
          multiple: true,
          accept: '.jpg,.jpeg,.png,.webp'
        }));
      } else if (tab === 'Saved rules') {
        const rules = get(filename).split('\n').filter(line => line.trim().startsWith('- ') && line.trim().length > 2).map(line => line.trim().slice(2)),
          list = h('div');
        const input = h('input');
        const value = () => '# Feedback rules\n\n' + rules.map(r => '- ' + r).join('\n') + '\n';

        function drawRules() {
          list.replaceChildren(...rules.map((rule, index) => h('div', {
            class: 'row'
          }, h('input', {
            value: rule,
            onInput: e => {
              rules[index] = e.target.value;
              changedFiles[filename] = value();
            }
          }), button('Move up', () => {
            if (index)[rules[index - 1], rules[index]] = [rules[index], rules[index - 1]];
            changedFiles[filename] = value();
            drawRules();
          }), button('Delete', () => {
            rules.splice(index, 1);
            changedFiles[filename] = value();
            drawRules();
          }))));
        }
        drawRules();
        holder.append(h('p', {
          class: 'mu'
        }, 'These rules apply to every new video made with this style.'), list, field('New rule', input), button('Add rule', () => {
          if (input.value.trim()) {
            rules.push(input.value.trim());
            input.value = '';
            changedFiles[filename] = value();
            drawRules();
          }
        }), tools(filename, value, list));
      } else {
        const file = dropdown(['style_guide.md', 'visual.json', 'voice.json', 'pronunciation.json', 'feedback_rules.md', 'topic.json'], lastFile, async v => {
          lastFile = v;
          holder.replaceChildren(file, await historyPanel('/styles/' + name + '/files/' + v, get(v), refresh));
        });
        holder.append(field('File history', file), await historyPanel('/styles/' + name + '/files/' + lastFile, get(lastFile), refresh));
      }
    }
    async function play(settings) {
      const voiceSettings = JSON.parse(files['voice.json']?.content || '{}');
      const result = await api('/voices/preview', 'POST', {
        voice: settings.voice || voiceSettings.voice || config.values.tts.voice,
        rate: settings.rate || voiceSettings.rate || config.values.tts.rate,
        pitch: settings.pitch || voiceSettings.pitch || config.values.tts.pitch,
        volume: settings.volume || voiceSettings.volume || config.values.tts.volume,
        text: settings.text
      });
      modal('Voice preview', h('audio', {
        src: result.url,
        controls: true,
        autoplay: true
      }));
    }
    await draw();
    return {
      node: body,
      close() {
        listEditors.forEach(e => e.close());
        clearInterval(dirtyTimer);
        dirtyCheck();
      }
    };
  });
}
