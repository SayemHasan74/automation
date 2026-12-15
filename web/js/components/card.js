import {
  h,
  button,
  text
} from '../dom.js';
import {
  badge
} from './badge.js';
import {
  stages
} from './timeline.js';
import {
  api
} from '../api.js';
import {
  relative
} from '../format.js';
import {
  approve
} from './approve.js';
export function card(job) {
  const title = h('a', {
      class: 'vt'
    }),
    image = h('a', {
      class: 'vp'
    }),
    status = h('div'),
    meta = h('div', {
      class: 'mu sm'
    }),
    segments = stages.map(() => h('i')),
    actions = h('div', {
      class: 'row'
    });
  const node = h('article', {
    class: 'vc'
  }, image, h('div', {
    class: 'vi'
  }, status, title, meta, h('div', {
    class: 'seg'
  }, segments), actions));
  return Object.assign(node, {
    update(j) {
      node.className = 'vc ' + j.status;
      title.href = image.href = `#/job/${j.id}/video`;
      image.setAttribute('aria-label', 'Open ' + j.title);
      text(title, j.title);
      const thumb = j.thumbnail_url || j.quick_links?.thumbnail;
      if (image.dataset.src !== (thumb || '')) {
        image.dataset.src = thumb || '';
        image.replaceChildren(...(thumb ? [h('img', {
          src: thumb,
          alt: 'Video thumbnail',
          loading: 'lazy'
        })] : []));
      }
      if (status.dataset.status !== j.status) {
        status.dataset.status = j.status;
        status.replaceChildren(badge(j.status));
        actions.replaceChildren();
        if (j.status === 'awaiting_review') actions.append(button('Approve', () => approve(j.id), true));
        if (j.status === 'failed') actions.append(button('Retry', () => api(`/jobs/${j.id}/resume`,
          'POST', {})));
        actions.append(h('a', {
          class: 'btn',
          href: `#/job/${j.id}/video`
        }, 'Open'));
      }
      text(meta, `${j.style||j.style_name} · ${relative(j.created||j.created_at)}`);
      segments.forEach((s, i) => s.className = j.pipeline?.[i]?.status || 'pending');
    }
  });
}
