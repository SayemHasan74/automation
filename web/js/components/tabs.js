import {
  h
} from '../dom.js';
export function tabs(job, current) {
  const names = [
    ['video', 'Video'],
    ['script', 'Script'],
    ['scenes', 'Scenes'],
    ['audio', 'Voice & audio'],
    ['texts', 'Texts'],
    ['versions', 'Versions'],
    ['files', 'Files']
  ];
  const items = names.map(([key, title]) => h('a', {
    href: `#/job/${job}/${key}`,
    class: current === key ? 'on' : '',
    role: 'tab',
    'aria-selected': current === key,
    tabindex: current === key ? 0 : -1,
    onKeydown: e => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
      e.preventDefault();
      const i = items.indexOf(e.currentTarget);
      const next = e.key === 'Home' ? 0 : e.key === 'End' ? items.length - 1 : (i + (e.key ===
        'ArrowRight' ? 1 : -1) + items.length) % items.length;
      items[next].focus();
      items[next].click();
    }
  }, title));
  return h('nav', {
    class: 'tabs',
    role: 'tablist',
    'aria-label': 'Job details'
  }, items);
}
