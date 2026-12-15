import {
  h,
  field,
  button,
  readable,
  text
} from '../../dom.js';
import {
  api
} from '../../api.js';
import {
  dropdown
} from '../../components/dropdown.js';
import {
  filepicker
} from '../../components/filepicker.js';
import {
  modal,
  confirm
} from '../../components/modal.js';
import {
  previewFile
} from '../../components/files.js';
import {
  asyncTab,
  artifact,
  endpoint,
  resume
} from './shared.js';
export function view(id) {
  const tab = asyncTab(async () => {
    const [plan, files, media] = await Promise.all([artifact(id, 'scene_plan'), api(endpoint(id) +
      '/files'), api(endpoint(id) + '/media')]);
    const scenes = plan.scenes || [],
      grid = h('div', {
        class: 'grid g3'
      });
    async function useImage(scene) {
      const choose = dropdown([{
          value: '',
          label: 'Choose uploaded media'
        }, ...media.map(m => ({
          value: m.file,
          label: m.file
        }))]),
        mode = dropdown([{
          value: 'as_is',
          label: 'Use as is'
        }, {
          value: 'restyle',
          label: 'Restyle'
        }, {
          value: 'reference',
          label: 'Reference'
        }], 'as_is'),
        own = h('input', {
          type: 'checkbox',
          checked: true
        }),
        error = h('p', {
          class: 'error'
        });
      let uploadId;
      const dialog = modal('Use my image', h('div', {}, field('Existing job media', choose),
        filepicker('Upload image', 'image', row => {
          uploadId = row.id;
          text(error, 'Uploaded ' + row.label);
        }, {
          accept: 'image/*'
        }), field('Mode', mode), field('This is my own footage', own,
          'Only footage you own may be used as is. Third-party frames must be restyled.'), error,
        button('Use image', async () => {
          try {
            if (uploadId) await api(endpoint(id) + `/scenes/${scene}/use-image`, 'POST', {
              upload_id: uploadId,
              mode: mode.value,
              own: own.checked
            });
            else if (choose.value) await api(endpoint(id) + '/media/' + encodeURIComponent(
              choose.value), 'PATCH', {
              scene,
              mode: mode.value,
              own: own.checked
            });
            else throw new Error('Upload or choose an image.');
            dialog.close();
            resume(id, 'visuals');
            tab.refresh();
          } catch (e) {
            text(error, e.message);
          }
        }, true)));
    }
    for (const scene of scenes) {
      const image = files.filter(f => f.path.endsWith('/' + scene.id + '/image.png')).at(-1);
      const visual = h('div', {}, image ? h('img', {
        class: 'media-image',
        src: image.url,
        alt: scene.id
      }) : h('p', {
        class: 'empty'
      }, 'Image not generated yet'));
      const status = h('p', {
        class: 'mu'
      });
      const card = h('section', {
        class: 'panel'
      }, visual, h('h2', {}, scene.id), h('p', {
          class: 'mu sm'
        },
        `${scene.duration_s||((scene.end_ms-scene.start_ms)/1000)||'Timing follows narration'} · ${scene.camera?.move||''} · ${scene.layout||''}`
      ), h('div', {
        class: 'readable sm'
      }, readable(scene.text_stack || scene.text_layers || [])), h('div', {
        class: 'row'
      }, button('Preview', async () => {
        text(status, 'Rendering preview...');
        try {
          const p = await api(endpoint(id) + `/scenes/${scene.id}/preview`, 'POST', {});
          await previewFile({
            url: p.url,
            path: p.url,
            type: p.url.endsWith('.mp4') ? 'mp4' : 'jpg'
          });
        } finally {
          text(status, '');
        }
      }), button('Regenerate', () => confirm('Regenerate scene?',
        `Regenerate ${scene.id} and check the later video steps?`, async () => {
          text(status, 'Generating...');
          card.setAttribute('aria-busy', 'true');
          try {
            await api(endpoint(id) + `/scenes/${scene.id}/regenerate`, 'POST', {});
            text(status, 'Scene updated');
            tab.refresh();
          } finally {
            card.removeAttribute('aria-busy');
          }
        })), button('Edit prompt', () => {
        const prompt = h('textarea', {
          value: scene.visual?.image_prompt || '',
          'aria-label': 'Image prompt'
        });
        const dialog = modal('Edit image prompt', h('div', {}, field('Prompt', prompt), button(
          'Save prompt', async () => {
            await api(endpoint(id) + `/scenes/${scene.id}/prompt`, 'PATCH', {
              prompt: prompt.value
            });
            dialog.close();
            resume(id, 'visuals');
          }), ));
      }), button('Use my image', () => useImage(scene.id))), status);
      grid.append(card);
    }
    const mediaList = h('section', {
      class: 'panel'
    }, h('h2', {}, 'Media'), h('p', {
      class: 'mu'
    }, 'Third-party frames must be restyled. Only assert ownership for your own footage.'));
    for (const item of media) {
      const mode = dropdown(['as_is', 'restyle', 'reference'], item.mode),
        scene = dropdown([{
          value: '',
          label: 'Auto assignment'
        }, ...scenes.map(s => ({
          value: s.id,
          label: s.id
        }))], item.scene_id || item.scene || ''),
        own = h('input', {
          type: 'checkbox',
          checked: !!item.own
        });
      mediaList.append(h('div', {
        class: 'panel'
      }, h('p', {}, item.file), field('Mode', mode), field('Assign scene', scene), field(
        'This is my own footage', own), h('div', {
        class: 'row'
      }, button('Save media', async () => {
        await api(endpoint(id) + '/media/' + encodeURIComponent(item.file), 'PATCH', {
          mode: mode.value,
          scene: scene.value || null,
          own: own.checked
        });
        resume(id, 'visuals');
      }), button('Remove media', () => confirm('Remove image?',
        'Remove this image from this job?', async () => {
          await api(endpoint(id) + '/media/' + encodeURIComponent(item.file), 'DELETE');
          tab.refresh();
        })))));
    }
    mediaList.append(filepicker('Upload job image', 'image', async row => {
      await api(endpoint(id) + '/media', 'POST', {
        upload_id: row.id,
        mode: 'as_is',
        own: true
      });
      tab.refresh();
    }, {
      accept: 'image/*',
      multiple: true
    }));
    let videoId;
    const link = h('input', {
        'aria-label': 'Video for frame extraction',
        placeholder: 'Video link (or leave empty for this job’s source)'
      }),
      count = h('input', {
        type: 'number',
        min: 1,
        max: 30,
        value: 5
      }),
      frameStatus = h('div');
    const frames = h('section', {
      class: 'panel'
    }, h('h2', {}, 'Cut frames from a video'), field('Video link', link), filepicker('Choose video',
      'video', row => {
        videoId = row.id;
        text(frameStatus, 'Uploaded ' + row.label);
      }, {
        accept: 'video/*'
      }), field('Frame count', count), h('p', {
      class: 'mu'
    }, 'Frames are picked automatically and added in restyle mode.'), button('Cut frames',
      async () => {
        text(frameStatus, 'Extracting frames...');
        try {
          const result = await api(endpoint(id) + '/media/frames', 'POST', {
            upload_id: videoId,
            video: link.value || undefined,
            count: Number(count.value),
            pick: 'auto'
          });
          frameStatus.replaceChildren(h('div', {
            class: 'readable'
          }, readable(result)));
          tab.refresh();
        } catch (e) {
          text(frameStatus, e.message);
        }
      }), frameStatus);
    return h('div', {
      class: 'stack'
    }, !scenes.length && h('p', {
      class: 'empty'
    }, 'No scenes planned yet.'), grid, mediaList, frames);
  });
  return tab;
}
