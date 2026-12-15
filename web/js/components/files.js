import {
  h,
  button
} from '../dom.js';
import {
  api,
  copy
} from '../api.js';
import {
  modal
} from './modal.js';
import {
  toast
} from './toast.js';
export async function openFolder(body) {
  const result = await api('/open', 'POST', body);
  if (result.opened) toast('Opened folder');
  else modal('Folder on the PC', h('div', {}, h('p', {}, 'This folder is on the PC running GuideForge.'), h(
    'code', {}, result.path), button('Copy path', () => copy(result.path))));
}
export async function previewFile(file) {
  const extension = file.type || file.path.split('.').at(-1);
  let content;
  if (['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(extension)) content = h('img', {
    class: 'preview',
    src: file.url,
    alt: file.path
  });
  else if (['mp4', 'webm', 'mov'].includes(extension)) content = h('video', {
    class: 'preview',
    src: file.url,
    controls: true
  });
  else if (['mp3', 'wav', 'm4a', 'ogg', 'flac'].includes(extension)) content = h('audio', {
    src: file.url,
    controls: true
  });
  else {
    const response = await fetch(file.url, {
      headers: {
        Range: 'bytes=0-131071'
      }
    });
    let value = await response.text();
    if (extension === 'json') {
      try {
        value = JSON.stringify(JSON.parse(value), null, 2);
      } catch {}
    }
    content = h('div', {}, h('pre', {
      class: 'diff-box'
    }, value.slice(0, 131072)), (value.length >= 131072 || file.size > 131072) && h('p', {
      class: 'mu'
    }, 'Large file truncated. Download it to read everything.'));
  }
  modal(file.path, content);
}
