import {
  h,
  button
} from '../dom.js';
import {
  upload
} from '../api.js';
export function filepicker(label, purpose, done, {
  multiple = false,
  accept = '',
  progress = () => {}
} = {}) {
  const input = h('input', {
    type: 'file',
    multiple,
    accept,
    hidden: true,
    onChange: async () => {
      for (const file of input.files) {
        progress(true);
        let bar = h('progress', {
          max: 1,
          value: 0,
          'aria-label': 'Uploading ' + file.name
        });
        host.append(bar);
        try {
          const saved = await upload(file, purpose, n => bar.value = n);
          await done(saved);
        } catch (e) {
          host.append(h('p', {
            class: 'error'
          }, e.message));
        } finally {
          bar.remove();
          progress(false);
        }
      }
      input.value = '';
    }
  });
  const host = h('div', {}, input, button(label, () => input.click()));
  return host;
}
