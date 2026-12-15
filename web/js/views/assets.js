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
  dropzone
} from '../components/dropzone.js';
import {
  modal,
  confirm
} from '../components/modal.js';
import {
  toast
} from '../components/toast.js';
import {
  managed,
  assetUrl
} from './manage_shared.js';
import {
  bytes,
  duration
} from '../format.js';
export function view() {
  let tab = 'Backgrounds',
    moodFilter = '';
  return managed('Assets', async ({
    refresh
  }) => {
    const [assets, styles, moods] = await Promise.all([api('/assets'), api('/styles'), api('/music-moods')]);
    let playing = null;
    const root = h('div'),
      body = h('div');
    root.append(h('div', {
      class: 'panel'
    }, h('h2', {}, 'Asset check'), assets.warnings.length ? h('ul', {}, assets.warnings.map(w => h('li', {
      class: 'wa'
    }, w))) : h('p', {
      class: 'success'
    }, 'All required assets are available.')), h('div', {
      class: 'tabs'
    }, ...['Backgrounds', 'Music', 'Sound effects', 'Fonts'].map(title => button(title, () => {
      playing?.pause();
      tab = title;
      refresh();
    }))), body);

    function remove(kind, file) {
      confirm('Move asset to trash?', 'The file will move to the PC’s data/trash folder.', async () => {
        const result = await api('/assets/' + kind + '/' + encodeURIComponent(file), 'DELETE');
        toast('Moved to ' + result.path);
        refresh();
      });
    }
    const audio = file => {
      const player = h('audio', {
        src: file,
        controls: true,
        preload: 'none',
        onPlay: e => {
          if (playing && playing !== e.target) playing.pause();
          playing = e.target;
        }
      });
      return player;
    };
    if (tab === 'Backgrounds') {
      body.append(h('div', {
        class: 'grid g3'
      }, assets.backgrounds.map(item => {
        const video = /\.(mp4|mov|webm)$/i.test(item.file);
        const preview = video ? h('video', {
          class: 'media-image',
          src: assetUrl('backgrounds', item.file),
          muted: true,
          loop: true,
          playsinline: true,
          controls: true,
          preload: 'metadata',
          onMouseenter: e => e.target.play().catch(() => {}),
          onMouseleave: e => e.target.pause()
        }) : h('img', {
          class: 'media-image',
          src: assetUrl('backgrounds', item.file),
          alt: item.file,
          loading: 'lazy'
        });
        const profile = dropdown(styles.map(s => s.name));
        return h('article', {
          class: 'panel'
        }, preview, h('h2', {}, item.file), h('p', {
          class: 'mu'
        }, bytes(item.size) + (item.duration ? ' · ' + duration(item.duration) : '')), item.active && h('span', {
          class: 'badge b-published'
        }, 'Global background'), ...(item.used_by || []).map(p => h('span', {
          class: 'chip'
        }, p)), h('div', {
          class: 'row'
        }, button('Set globally', async () => {
          await api('/assets/selection', 'PUT', {
            background: item.file
          });
          refresh();
        }), profile, button('Set for profile', async () => {
          await api('/assets/selection', 'PUT', {
            background: item.file,
            profile: profile.value
          });
          refresh();
        }), button('Clear', async () => {
          await api('/assets/selection', 'PUT', {
            background: 'none',
            profile: profile.value
          });
          refresh();
        }), button('Delete', () => remove('backgrounds', item.file))));
      })), dropzone('Upload backgrounds', 'image', async file => {
        await api('/assets/backgrounds', 'POST', {
          upload_id: file.id
        });
        refresh();
      }, 'image/*'), dropzone('Upload background videos', 'video', async file => {
        await api('/assets/backgrounds', 'POST', {
          upload_id: file.id
        });
        refresh();
      }, 'video/*'));
      if (!assets.backgrounds.length) body.prepend(h('p', {
        class: 'empty'
      }, 'Add your first background image or video.'));
    } else if (tab === 'Music') {
      const filter = dropdown([{
        value: '',
        label: 'All moods'
      }, ...moods.map(m => ({
        value: m,
        label: m + ' (' + assets.music.filter(t => t.moods?.includes(m)).length + ')'
      }))], moodFilter, value => {
        moodFilter = value;
        refresh();
      });
      const mood = dropdown(moods, moods[0]);
      body.append(field('Filter by mood', filter), button('Analyze all untagged', () => confirm('Analyze untagged music?', 'Read the sound files to estimate their tempo and energy.', async () => {
        for (const track of assets.music.filter(t => !t.energy)) await api('/assets/music/' + encodeURIComponent(track.file) + '/analyze', 'POST', {});
        refresh();
      })), ...assets.music.filter(t => !moodFilter || t.moods?.includes(moodFilter)).map(track => {
        const select = dropdown(moods, track.moods?.[0] || moods[0], async value => {
          await api('/assets/music/' + encodeURIComponent(track.file) + '/mood', 'PUT', {
            mood: value
          });
          refresh();
        });
        return h('article', {
          class: 'panel'
        }, h('h2', {}, track.file), audio(assetUrl('music', track.file)), h('p', {
          class: 'mu'
        }, `${track.energy||'Not analysed'} · ${track.bpm||'—'} BPM · ${duration(track.duration)}`), track.used_recently && h('span', {
          class: 'chip'
        }, 'Used recently'), field('Mood', select), track.suggested_mood && h('div', {
          class: 'row'
        }, h('span', {
          class: 'chip'
        }, 'Suggested: ' + track.suggested_mood), button('Accept suggested mood', async () => {
          await api('/assets/music/' + encodeURIComponent(track.file) + '/mood', 'PUT', {
            mood: track.suggested_mood
          });
          refresh();
        })), h('div', {
          class: 'row'
        }, button('Analyze', async () => {
          await api('/assets/music/' + encodeURIComponent(track.file) + '/analyze', 'POST', {});
          refresh();
        }), button('Delete', () => remove('music', track.file))));
      }), h('section', {
        class: 'panel'
      }, field('Mood for new tracks', mood), dropzone('Upload music', 'audio', async file => {
        await api('/assets/music', 'POST', {
          upload_id: file.id,
          mood: mood.value
        });
        refresh();
      }, 'audio/*')));
      if (!assets.music.length) body.prepend(h('p', {
        class: 'empty'
      }, 'No music installed yet.'));
    } else if (tab === 'Sound effects') {
      const explanations = {
        whoosh: 'For movement and transitions.',
        hit: 'For a strong reveal.',
        ding: 'For a useful point or confirmation.',
        riser: 'For building anticipation.'
      };
      body.append(h('div', {
        class: 'grid g2'
      }, ...Object.keys(explanations).map(slot => {
        const files = assets.sfx.filter(file => file.replace(/\.[^.]+$/, '') === slot || file.startsWith(slot + '_'));
        return h('section', {
          class: 'panel'
        }, h('h2', {}, slot), h('span', {
          class: 'badge ' + (files.length ? 'b-published' : 'b-review')
        }, files.length ? 'Loaded' : 'Missing'), h('p', {
          class: 'mu'
        }, explanations[slot]), ...files.map(file => h('div', {}, h('p', {}, file), audio(assetUrl('sfx', file)), button('Delete', () => remove('sfx', file)))), dropzone('Upload ' + slot, 'audio', async file => {
          await api('/assets/sfx/' + slot, 'PUT', {
            upload_id: file.id
          });
          refresh();
        }, 'audio/*'));
      })));
    } else {
      const heading = dropdown(assets.fonts, assets.selected.heading || assets.fonts[0]),
        bodyFont = dropdown(assets.fonts, assets.selected.body || assets.fonts[0]),
        sample = h('p', {
          class: 'font-sample'
        }, 'Best supercar under $2M 0123456789 @'),
        sampleBody = h('p', {
          class: 'font-sample'
        }, 'Best supercar under $2M 0123456789 @');
      async function fontPreview(select, node) {
        if (!select.value) return;
        try {
          const family = 'GuideForge' + Math.random().toString(36).slice(2);
          const face = await new FontFace(family, `url("${assetUrl('fonts',select.value)}")`).load();
          document.fonts.add(face);
          node.style.fontFamily = family;
        } catch (e) {
          text(node, 'Font preview unavailable: ' + e.message);
        }
      }
      heading.addEventListener('change', () => fontPreview(heading, sample));
      bodyFont.addEventListener('change', () => fontPreview(bodyFont, sampleBody));
      body.append(h('section', {
        class: 'panel'
      }, h('div', {
        class: 'grid g2'
      }, field('Heading font', heading), field('Body font', bodyFont)), sample, sampleBody, button('Save font selection', async () => {
        await api('/assets/selection', 'PUT', {
          heading: heading.value,
          body: bodyFont.value
        });
        toast('Fonts saved');
      }), button('Test 3D glyphs', async () => {
        const dialog = modal('3D font test', h('p', {}, 'Rendering one glyph-test image...'));
        try {
          const result = await api('/fonts/test', 'POST', {
            heading: heading.value,
            body: bodyFont.value,
            text: sample.textContent
          });
          dialog.close();
          modal('3D font test', h('div', {}, h('img', {
            class: 'preview',
            src: result.url,
            alt: 'Rendered glyph test'
          }), h('p', {
            class: result.missing_glyphs.length ? 'wa' : 'success'
          }, result.missing_glyphs.length ? 'Missing glyphs: ' + result.missing_glyphs.join(' ') : 'No missing sample glyphs.')));
        } catch (e) {
          dialog.close();
          throw e;
        }
      })), h('p', {
        class: 'mu'
      }, assets.font_licenses), ...assets.fonts.map(file => h('div', {
        class: 'file-row'
      }, h('span', {}, file), button('Delete', () => remove('fonts', file)))), dropzone('Upload fonts', 'font', async file => {
        await api('/assets/fonts', 'POST', {
          upload_id: file.id
        });
        refresh();
      }, '.ttf,.otf,.woff,.woff2'));
      setTimeout(() => {
        fontPreview(heading, sample);
        fontPreview(bodyFont, sampleBody);
      }, 0);
    }
    return {
      node: root,
      close() {
        playing?.pause();
        body.querySelectorAll('video').forEach(v => v.pause());
      }
    };
  });
}
