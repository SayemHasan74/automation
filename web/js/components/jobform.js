import {
  h,
  field,
  button,
  keyed,
  text,
  errorPanel
} from '../dom.js';
import {
  api
} from '../api.js';
import {
  filepicker
} from './filepicker.js';
import {
  dropdown
} from './dropdown.js';
import {
  toast
} from './toast.js';
import {confirm} from './modal.js';
import {
  navigate
} from '../router.js';
export function jobform(compact = false) {
  let disposed = false,
    saveTimer, checkTimer, loading = true,
    uploading = 0,
    media = [],
    uploads = [],
    overrides = {},
    revision = 0;
  const root = h('section', {
      class: compact ? 'ask' : 'panel'
    }),
    notes = h('textarea', {
      placeholder: 'What should we make? Paste a link or describe it...',
      'aria-label': 'Instructions'
    }),
    link = h('input', {
      type: 'url',
      placeholder: 'Paste video link',
      'aria-label': 'Video link'
    }),
    script = h('textarea', {
      'aria-label': 'Use my own script',
      placeholder: 'Paste your own narration here'
    }),
    warning = h('div', {
      class: 'sm wa'
    }),
    attachments = h('div', {
      class: 'stack'
    }),
    error = h('div', {
      class: 'form-error',
      role: 'alert',
      hidden: true
    }),
    summary = h('p', {
      class: 'sm mu'
    }),
    controls = h('div', {
      class: 'row'
    }),
    extras = h('div', {
      class: 'grid g2'
    }),
    status = h('small', {
      class: 'mu'
    }, 'Loading shared draft...');
  let style = dropdown([{
      value: 'auto',
      label: 'Loading styles...'
    }]),
    model = h('input', {
      'aria-label': 'Custom model name',
      placeholder: 'Type any model name'
    }),
    frameCount = h('input', {
      type: 'number',
      min: 1,
      max: 30,
      value: 5
    }),
    cut = h('input', {
      type: 'checkbox'
    });
  notes.disabled = link.disabled = script.disabled = true;
  const make = button('Make video', () => submit(), true);
  make.disabled = true;

  function progress(on) {
    uploading += on ? 1 : -1;
    make.disabled = uploading > 0;
  }

  function attachmentUI() {
    keyed(attachments, [...uploads, ...media.map((m, i) => ({
      ...m,
      purpose: 'image',
      key: 'media-' + i
    }))], r => r.key || r.id, r => h('div', {
      class: 'panel'
    }), (node, row) => {
      if (node.dataset.revision === String(revision)) return;
      node.dataset.revision = revision;
      node.replaceChildren(h('div', {
        class: 'row'
      }, h('span', {}, row.label || row.file?.split(/[\/]/).at(-1) || 'Image'), button('Remove',
        () => {
          if (row.purpose === 'image') media.splice(media.findIndex(m => m === row || m
            .upload_id === row.upload_id && m.draft_index === row.draft_index), 1);
          else uploads = uploads.filter(u => u.id !== row.id);
          changed();
          attachmentUI();
        })));
      if (row.purpose === 'image') {
        const original = media[Number(row.key.split('-')[1])];
        node.append(field('Image mode', dropdown([{
          value: 'as_is',
          label: 'Use as is'
        }, {
          value: 'restyle',
          label: 'Restyle'
        }, {
          value: 'reference',
          label: 'Reference'
        }], original.mode, v => {
          original.mode = v;
          changed();
        })), field('This is my own footage', h('input', {
          type: 'checkbox',
          checked: original.own,
          onChange: e => {
            original.own = e.target.checked;
            changed();
          }
        }), 'Only use footage as is when you own it. Third-party video frames must be restyled.'));
      }
    });
  }
  async function check() {
    warning.replaceChildren();
    if (!link.value) return;
    try {
      const result = await api('/check-link?url=' + encodeURIComponent(link.value));
      if (result.duplicate) warning.append(h('span', {}, 'This source was used before. '), h('a', {
        href: `#/job/${result.duplicate.id}/video`
      }, 'Open earlier job'), h('span', {}, ' · ' + result.duplicate.created_at));
      if (result.topic_warning) warning.append(h('p', {}, result.topic_warning));
    } catch (e) {
      text(warning, e.message);
    }
  }

  function body() {
    return {
      source: link.value,
      notes: notes.value,
      script: script.value,
      style: style.value,
      model_override: model.value,
      frame_count: cut.checked ? Number(frameCount.value) : null,
      overrides,
      media: media.map(m => ({
        upload_id: m.upload_id,
        draft_index: m.draft_index,
        mode: m.mode,
        own: m.own
      })),
      uploads
    };
  }
  async function save() {
    if (loading || disposed) return;
    try {
      await api('/draft', 'PUT', body());
      text(status, 'Draft saved · shared with Telegram');
    } catch (e) {
      text(status, e.message);
    }
  }

  function changed() {
    revision++;
    text(summary,
      `Draft: ${link.value||uploads.find(u=>u.purpose==='video')?.label||(script.value?'Owner script':notes.value?'Instructions':'No source')} · ${style.value} · model ${model.value||'default'} · ${media.length} images`
    );
    clearTimeout(saveTimer);
    saveTimer = setTimeout(save, 800);
  }

  function bind(input) {
    input.addEventListener('input', changed);
    input.addEventListener('change', changed);
    return input;
  }
  bind(cut);
  bind(frameCount);
  bind(notes);
  bind(link);
  bind(script);
  bind(model);
  link.addEventListener('input', () => {
    clearTimeout(checkTimer);
    checkTimer = setTimeout(check, 500);
  });
  notes.addEventListener('input', () => {
    const match = notes.value.match(/https?:\/\/[^\s]+/);
    if (match && !link.value) {
      link.value = match[0];
      notes.value = notes.value.replace(match[0], '').trim();
      check();
      changed();
    }
  });
  async function attached(row) {
    if (row.purpose === 'image') media.push({
      upload_id: row.id,
      label: row.label,
      mode: 'as_is',
      own: true
    });
    else {
      uploads = uploads.filter(r => r.purpose !== row.purpose);
      uploads.push(row);
    }
    changed();
    attachmentUI();
  }
  controls.append(button('+ Link', () => {
    link.hidden = false;
    link.focus();
  }), filepicker('+ Video', 'video', attached, {
    accept: 'video/*',
    progress
  }), filepicker('+ Screenshots', 'image', attached, {
    accept: 'image/*',
    multiple: true,
    progress
  }), filepicker('+ Script', 'script', attached, {
    accept: '.txt',
    progress
  }));
  const fileDrop = h('div', {
    class: 'drop',
    tabindex: 0,
    role: 'button',
    'aria-label': 'Upload a video',
    onClick: () => videoPicker.querySelector('input').click(),
    onKeydown: e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        videoPicker.querySelector('input').click();
      }
    },
    onDragover: e => e.preventDefault(),
    onDrop: async e => {
      e.preventDefault();
      const file = e.dataTransfer.files[0];
      if (file) {
        const {
          upload
        } = await import('../api.js');
        progress(true);
        try {
          await attached(await upload(file, 'video', () => {}));
        } finally {
          progress(false);
        }
      }
    }
  }, 'Drop a video here, or choose a file');
  const videoPicker = filepicker('Choose video', 'video', attached, {
    accept: 'video/*',
    progress
  });
  root.append(h('div', {}, field('Instructions', notes), controls, field('Video link', link), warning, !
    compact && fileDrop, !compact && videoPicker, attachments, !compact && field('Use my own script',
      script), extras, error, h('div', {
      class: 'row'
    }, make, button('Discard', async () => {
      clearTimeout(saveTimer);
      await api('/draft', 'PUT', {
        discard: true
      });
      notes.value = link.value = script.value = model.value = '';
      media = [];
      uploads = [];
      overrides = {};
      revision++;
      attachmentUI();
      changed();
      toast('Draft discarded');
    })), summary, status));

  function choice(label, options, value, key) {
    const select = dropdown(options, value, v => {
      if (v) overrides[key] = v;
      else delete overrides[key];
      changed();
    });
    extras.append(field(label, select));
    return select;
  }
  async function loadChoice(path, build) {
    try {
      const value = await api(path);
      if (!disposed) build(value);
    } catch (e) {
      const retry = h('div', {
        class: 'form-error'
      }, h('p', {}, e.message), button('Retry', () => {
        retry.remove();
        loadChoice(path, build);
      }));
      extras.append(retry);
    }
  }
  async function load() {
    try {
      const draft = await api('/draft');
      if (disposed) return;
      if (draft) {
        notes.value = draft.notes || '';
        link.value = draft.source || '';
        script.value = draft.script || '';
        model.value = draft.model_override || '';
        const data = JSON.parse(draft.files_json || '[]');
        media = (Array.isArray(data) ? data : data.media || []).map((m, i) => ({
          ...m,
          draft_index: i
        }));
        uploads = data.uploads || [];
        overrides = data.overrides || {};
        cut.checked = !!data.frame_count;
        frameCount.value = data.frame_count || 5;
        root.dataset.style = draft.style || 'auto';
      }
      loading = false;
      notes.disabled = link.disabled = script.disabled = false;
      revision++;
      attachmentUI();
      changed();
      make.disabled = false;
      text(status, 'Draft shared with Telegram');
    } catch (e) {
      root.append(errorPanel(e, load));
    }
    await loadChoice('/styles', rows => {
      const options = [{
        value: 'auto',
        label: 'Auto-pick'
      }, ...rows.map(r => ({
        value: r.name,
        label: r.name + (r.video_kind ? ' · ' + r.video_kind : '') + (r.description ? ' — ' + r
          .description : '')
      }))];
      style = dropdown(options, root.dataset.style || 'auto', changed);
      extras.prepend(field('Style', style));
      changed();
    });
    if (compact) return;
    await Promise.all([loadChoice('/models', data => {
      const select = dropdown([{
        value: '',
        label: 'Codex default'
      }, ...(data.choices || []).map(v => ({
        value: v,
        label: v
      }))], model.value, v => {
        model.value = v;
        changed();
      });
      extras.append(field('Codex model for this job', h('div', {
        class: 'stack'
      }, select, model)));
    }), loadChoice('/voices?lang=en', voices => {
      const voice = choice('Voice', [{
        value: '',
        label: 'Profile default'
      }, ...voices.map(v => ({
        value: v.name,
        label: `${v.name} · ${v.locale} · ${v.gender}`
      }))], overrides.voice || '', 'voice');
      const rate = bind(h('input', {
          type: 'range',
          min: -50,
          max: 50,
          value: parseInt(overrides.rate) || 0,
          'aria-label': 'Voice rate'
        })),
        pitch = bind(h('input', {
          type: 'range',
          min: -50,
          max: 50,
          value: parseInt(overrides.pitch) || 0,
          'aria-label': 'Voice pitch'
        }));
      rate.addEventListener('input', () => overrides.rate =
        `${Number(rate.value)>=0?'+':''}${rate.value}%`);
      pitch.addEventListener('input', () => overrides.pitch =
        `${Number(pitch.value)>=0?'+':''}${pitch.value}Hz`);
      extras.append(field('Rate', rate), field('Pitch', pitch), button('Play voice preview',
        async () => {
          const config = await api('/config/schema');
          const chosen = style.value === 'auto' ? (config.values.style.default_profile ||
            config.values.style.active) : style.value;
          const profile = await api('/styles/' + encodeURIComponent(chosen));
          const settings = JSON.parse(profile.files['voice.json']?.content || '{}');
          const result = await api('/voices/preview', 'POST', {
            voice: voice.value || settings.voice || config.values.tts.voice,
            rate: overrides.rate || settings.rate || config.values.tts.rate,
            pitch: overrides.pitch || settings.pitch || config.values.tts.pitch
          });
          const player = h('audio', {
            src: result.url,
            controls: true
          });
          extras.append(player);
          player.play();
        }));
    }), loadChoice('/assets', assets => {
      const background = choice('Background', [{
        value: '',
        label: 'Profile default'
      }, {
        value: 'none',
        label: 'None'
      }, ...assets.backgrounds.map(b => ({
        value: b.file,
        label: b.file
      }))], overrides.bg || '', 'bg');
      const preview = h('img', {
        class: 'media-image',
        alt: 'Selected background',
        hidden: true
      });
      background.addEventListener('change', () => {
        preview.hidden = !background.value || background.value === 'none';
        if (!preview.hidden) preview.src = '/api/assets/files/backgrounds/' +
          encodeURIComponent(background.value);
      });
      extras.append(preview);
      choice('Music track', [{
        value: '',
        label: 'Auto'
      }, ...assets.music.map(m => ({
        value: m.file,
        label: m.file
      }))], overrides.music || '', 'music');
      choice('Heading font', [{
        value: '',
        label: 'Profile default'
      }, ...assets.fonts], overrides.font_heading || '', 'font_heading');
      choice('Body font', [{
        value: '',
        label: 'Profile default'
      }, ...assets.fonts], overrides.font_body || '', 'font_body');
    }), loadChoice('/music-moods', moods => choice('Music mood', [{
      value: '',
      label: 'Auto'
    }, ...moods], overrides.music || '', 'music'))]);
    extras.append(field('Cut frames from video', cut), field('Frame count (pick automatically)',
      frameCount));
  }
  async function submit(force = false) {
    clearTimeout(saveTimer);
    error.hidden = true;
    if (!link.value && !script.value && !notes.value.trim() && !uploads.some(r => ['video', 'script']
        .includes(r.purpose))) {
      error.hidden = false;
      text(error, 'Add a video, a script, or instructions first.');
      return;
    }
    make.disabled = true;
    try {
      await save();
      const data = body();
      const result = await api('/jobs', 'POST', {
        link: link.value,
        notes: notes.value,
        script: script.value,
        style: style.value,
        overrides: {
          ...overrides,
          ...(model.value ? {
            model: model.value
          } : {})
        },
        file_id: uploads.find(u => u.purpose === 'video')?.id,
        script_file_id: uploads.find(u => u.purpose === 'script')?.id,
        draft_media: true,
        frame_count: cut.checked ? Number(frameCount.value) : undefined,
        force: force === true
      });
      await api('/draft', 'PUT', {
        discard: true
      });
      navigate(`/job/${result.id}/video`);
      toast('Video queued');
    } catch (e) {
      make.disabled = false;
      if (e.code === 'duplicate_source' || /^Source is a duplicate/.test(e.message)) {
        confirm('Make another version?', 'This source was used before. Make a new video using your selected style and current settings? Your earlier videos will stay saved.', () => submit(true));
        return;
      }
      error.hidden = false;
      text(error, e.message);
    }
  }
  load();
  return {
    node: root,
    close() {
      disposed = true;
      clearTimeout(saveTimer);
      clearTimeout(checkTimer);
    }
  };
}
