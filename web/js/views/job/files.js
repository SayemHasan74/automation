import {
  h,
  button
} from '../../dom.js';
import {
  api,
  copy
} from '../../api.js';
import {
  bytes
} from '../../format.js';
import {
  openFolder,
  previewFile
} from '../../components/files.js';
import {
  asyncTab,
  endpoint
} from './shared.js';
export function view(id) {
  return asyncTab(async () => {
    const files = await api(endpoint(id) + '/files');
    return h('div', {}, h('h2', {}, 'Job files'), !files.length && h('p', {
      class: 'empty'
    }, 'No files yet.'), files.map(file => h('div', {
      class: 'file-row'
    }, h('div', {}, h('code', {}, file.path), h('p', {
      class: 'mu sm'
    }, `${bytes(file.size)} · ${file.type||'file'}`)), h('div', {
      class: 'row'
    }, button('Open folder', () => openFolder({
      kind: 'job',
      id,
      relative: file.path
    })), button('Copy path', () => copy(file.path)), h('a', {
      class: 'btn',
      href: file.url,
      download: file.path.split('/').at(-1)
    }, 'Download'), button('Preview', () => previewFile(file))))));
  });
}
