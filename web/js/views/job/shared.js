import {
  h,
  button,
  errorPanel,
  readable
} from '../../dom.js';
import {
  api
} from '../../api.js';
import {
  confirm,
  modal
} from '../../components/modal.js';
export const endpoint = id => '/jobs/' + encodeURIComponent(id);
export const artifact = (id, stage) => api(endpoint(id) + '/stages/' + stage);
export const resume = (id, stage) => confirm('Re-run video?',
  `Re-run from ${stage.replaceAll('_',' ')}? Later steps will be checked and updated.`, () => api(endpoint(
    id) + '/resume', 'POST', {
    from_stage: stage
  }));
export function asyncTab(load) {
  const node = h('section', {}, h('p', {
    class: 'loading'
  }, 'Loading...'));
  let closed = false,
    busy = false,
    dirty = false,
    pending = false;
  async function refresh() {
    if (closed || dirty) return;
    if (busy) {
      pending = true;
      return;
    }
    pending = false;
    busy = true;
    try {
      const result = await load({
        dirty: v => dirty = v
      });
      if (!closed) node.replaceChildren(result);
    } catch (e) {
      if (!closed) node.replaceChildren(errorPanel(e, refresh));
    } finally {
      busy = false;
      if (pending && !closed && !dirty) queueMicrotask(refresh);
    }
  }
  refresh();
  return {
    node,
    refresh,
    isDirty: () => dirty,
    close() {
      closed = true;
    }
  };
}
export {
  qualityChecks as qc
}
from '../../components/qc.js';
