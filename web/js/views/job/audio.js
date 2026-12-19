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
  confirm
} from '../../components/modal.js';
import {
  asyncTab,
  artifact,
  endpoint
} from './shared.js';
async function waveform(canvas, url) {
  try {
    const context = new AudioContext();
    try {
      const data = await fetch(url).then(r => r.arrayBuffer());
      const buffer = await context.decodeAudioData(data);
      if (!canvas.isConnected) return;
      const channel = buffer.getChannelData(0),
        ctx = canvas.getContext('2d');
      canvas.width = 720;
      canvas.height = 90;
      ctx.fillStyle = getComputedStyle(canvas).getPropertyValue('--ac');
      for (let i = 0; i < 120; i++) {
        let peak = 0;
        const start = Math.floor(i * channel.length / 120),
          end = Math.floor((i + 1) * channel.length / 120);
        for (let n = start; n < end; n += Math.max(1, Math.floor((end - start) / 100))) peak = Math.max(
          peak, Math.abs(channel[n]));
        const height = Math.max(2, peak * 80);
        ctx.fillRect(i * 6, 45 - height / 2, 4, height);
      }
    } finally {
      await context.close();
    }
  } catch {
    canvas.hidden = true;
  }
}
export function view(id) {
  return asyncTab(async () => {
    const [voice, files, assets, moods, job] = await Promise.all([artifact(id, 'voice'), api(endpoint(
        id) +
      '/files'), api('/assets'), api('/music-moods'), api(endpoint(id))]);
    let voices = [];
    let voiceError = null;
    try {
      voices = await api('/voices?lang=en');
    } catch (e) {
      voiceError = e;
    }
    const select = dropdown([{
        value: voice.voice,
        label: voice.voice
      }, ...voices.filter(v => v.name !== voice.voice).map(v => ({
        value: v.name,
        label: v.name
      }))], voice.voice),
      instruct = h('textarea', {}, voice.instruct || 'calm, steady, clear documentary narrator'),
      voiceStatus = h('p', {
        class: 'mu'
      });
    const update = () => text(voiceStatus,
      `${select.value} · Local narration`);

    select.addEventListener('change', update);
    update();
    const canvas = h('canvas', {
      class: 'waveform',
      'aria-label': 'Narration waveform'
    });
    setTimeout(() => waveform(canvas, voice.files.audio), 0);
    const voiceCard = h('section', {
      class: 'panel'
    }, h('h2', {}, 'Narration'), h('audio', {
      src: voice.files.audio,
      controls: true
    }), canvas, field('Voice', select), voiceError && h('p', {
      class: 'error'
    }, voiceError.message), field('Narrator instructions', instruct), voiceStatus, button(
      'Play voice preview', async () => {
        const p = await api('/voices/preview', 'POST', {
          voice: select.value,
          instruct: instruct.value
        });
        const audio = h('audio', {
          src: p.url,
          controls: true
        });
        voiceCard.append(audio);
        audio.play();
      }), button('Apply voice', () => confirm('Apply voice changes?',
      'The narration and later steps will be updated.', async () => {
        const result = await api(endpoint(id) + '/voice-override', 'PUT', {
          voice: select.value,
          instruct: instruct.value
        });
        await api(endpoint(id) + '/resume', 'POST', {
          from_stage: result.from_stage
        });
      }), true));
    const track = dropdown([{
        value: '',
        label: 'Keep current'
      }, ...assets.music.map(m => ({
        value: m.file,
        label: m.file
      }))]),
      mood = dropdown([{
        value: '',
        label: 'Keep current'
      }, ...moods]),
      musicGain = h('input', {
        type: 'range',
        min: -60,
        max: 12,
        value: job.snapshot.config.music.volume_db
      }),
      sfxGain = h('input', {
        type: 'range',
        min: -60,
        max: 12,
        value: job.snapshot.config.sfx.volume_db
      }),
      levels = h('p', {
        class: 'mu'
      });
    const gainUpdate = () => text(levels, `Music ${musicGain.value} dB · Effects ${sfxGain.value} dB`);
    musicGain.addEventListener('input', gainUpdate);
    sfxGain.addEventListener('input', gainUpdate);
    const audioFile = files.filter(f => f.path.endsWith('/audio.json')).at(-1);
    let report = {};
    if (audioFile) try {
      report = await fetch(audioFile.url).then(r => r.json());
    } catch {}
    musicGain.value = report.music_volume_db ?? job.snapshot.config.music.volume_db;
    sfxGain.value = report.sfx_volume_db ?? job.snapshot.config.sfx.volume_db;
    gainUpdate();
    const visuals = await artifact(id, 'visuals');
    return h('div', {
      class: 'grid g2'
    }, voiceCard, h('section', {
      class: 'panel'
    }, h('h2', {}, 'Music & sound effects'), report.track && h('p', {}, 'Current track: ' + report
      .track), field('Music track', track), field('Music mood', mood), field('Music gain',
      musicGain), field('Sound effects gain', sfxGain), levels, button('Apply audio mix', () =>
      confirm('Apply audio changes?', 'The video will be rendered with the new mix.',
        async () => {
          const result = await api(endpoint(id) + '/audio-override', 'PUT', {
            ...(track.value ? {
              music_track: track.value
            } : mood.value ? {
              music_mood: mood.value
            } : {}),
            music_gain_db: Number(musicGain.value),
            sfx_gain_db: Number(sfxGain.value)
          });
          await api(endpoint(id) + '/resume', 'POST', {
            from_stage: result.from_stage
          });
        }), true), h('h3', {}, 'Sound effects used'), h('div', {
      class: 'readable'
    }, readable(visuals.sfx || [])), h('div', {
      class: 'readable'
    }, readable(report))));
  });
}
