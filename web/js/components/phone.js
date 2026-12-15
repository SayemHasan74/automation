import {
  h
} from '../dom.js';
export function phone() {
  const node = h('div', {
    class: 'phone',
    'aria-label': 'Video preview'
  });
  let current = '';
  return {
    node,
    update(job, preview) {
      const video = job.quick_links?.video;
      const src = video || preview || job.quick_links?.thumbnail || '';
      const key = (video ? 'video:' : 'image:') + src;
      if (key !== current) {
        current = key;
        node.replaceChildren();
        if (src) node.append(video ? h('video', {
          src,
          controls: true,
          preload: 'metadata',
          poster: job.quick_links?.thumbnail || ''
        }) : h('img', {
          src,
          alt: 'Latest generated scene'
        }));
      }
      let scan = node.querySelector('.scan');
      if (job.status === 'running' && !video) {
        if (!scan) node.append(h('i', {
          class: 'scan',
          'aria-hidden': true
        }));
      } else scan?.remove();
    }
  };
}
