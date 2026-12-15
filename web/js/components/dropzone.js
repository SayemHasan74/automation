import {
  h,
  text
} from '../dom.js';
import {
  filepicker
} from './filepicker.js';
import {
  upload
} from '../api.js';
export function dropzone(label, purpose, done, accept) {
  const status = h('div', {
      role: 'status'
    }),
    picker = filepicker(label, purpose, done, {
      accept,
      multiple: true
    });
  return h('div', {
    class: 'drop',
    onDragover: e => e.preventDefault(),
    onDrop: async e => {
      e.preventDefault();
      for (const file of e.dataTransfer.files) {
        const progress = h('progress', {
          max: 1,
          value: 0,
          'aria-label': 'Uploading ' + file.name
        });
        status.replaceChildren(h('p', {}, file.name), progress);
        try {
          const result = await upload(file, purpose, n => progress.value = n);
          await done(result);
          text(status, 'Uploaded ' + file.name);
        } catch (error) {
          text(status, error.message);
        }
      }
    }
  }, h('p', {
    class: 'mu'
  }, 'Drop files here, or choose files below.'), picker, status);
}
