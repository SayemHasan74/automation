import {
  h
} from '../../dom.js';
import {
  api
} from '../../api.js';
import {
  duration,
  bytes
} from '../../format.js';
import {
  asyncTab,
  artifact,
  endpoint,
  qc
} from './shared.js';
export function view(id) {
  return asyncTab(async () => {
    const [job, files] = await Promise.all([api(endpoint(id)), api(endpoint(id) + '/files')]);
    const video = job.quick_links.video;
    const render = job.pipeline.find(s => s.stage === 'render');
    const prefix = render?.version ? `09_render/v${render.version}/` : '';
    const current = files.filter(f => prefix && f.path.startsWith(prefix));
    const file = files.find(f => f.url === video),
      cover = job.quick_links.thumbnail,
      sheet = current.find(f => f.path.endsWith('render_sheet.jpg'));
    return h('div', {
      class: 'stack'
    }, video ? h('div', {}, h('video', {
      class: 'preview wide',
      src: video,
      controls: true,
      preload: 'metadata',
      poster: cover || ''
    }), h('div', {
      class: 'row'
    }, h('a', {
      class: 'btn p',
      href: video,
      download: 'final.mp4'
    }, 'Download final.mp4'), h('span', {
        class: 'mu'
      },
      `${duration(job.duration)} · ${job.snapshot.config.video.vertical.width} × ${job.snapshot.config.video.vertical.height} · ${bytes(file?.size)}`
    ))) : h('p', {
      class: 'empty'
    }, 'The final video will appear when rendering finishes.'), h('div', {
      class: 'grid g2'
    }, h('section', {
      class: 'panel'
    }, h('h2', {}, 'Quality checks'), qc(job.qc || {})), h('section', {
      class: 'panel'
    }, h('h2', {}, 'Cover'), cover ? h('img', {
      class: 'preview',
      src: cover,
      alt: 'Video cover'
    }) : h('p', {
      class: 'mu'
    }, 'No cover yet'))), sheet && h('section', {}, h('h2', {}, 'Render contact sheet'), h('img', {
      class: 'preview wide',
      src: sheet.url,
      alt: 'Rendered scene contact sheet'
    })));
  });
}
