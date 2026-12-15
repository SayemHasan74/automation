import {
  h,
  field,
  button,
  text
} from '../../dom.js';
import {
  api
} from '../../api.js';
import {
  words,
  duration
} from '../../format.js';
import {
  asyncTab,
  artifact,
  endpoint,
  resume
} from './shared.js';
export function view(id) {
  return asyncTab(async ({
    dirty
  }) => {
    const [script, job] = await Promise.all([artifact(id, 'script'), api(endpoint(id))]);
    let changed = false;
    const counter = h('p', {
        class: 'mu',
        'aria-live': 'polite'
      }),
      message = h('p', {
        role: 'status'
      }),
      inputs = [];
    const title = h('input', {
      value: script.title_idea,
      'aria-label': 'Script title'
    });
    const update = () => {
      changed = true;
      dirty(true);
      text(message, 'Unsaved changes');
      const count = words(inputs.map(i => i.value).join(' '));
      text(counter,
        `${count} words · about ${duration(count/(job.snapshot.config.script.words_per_second||2.5))} spoken`
      );
    };
    const content = h('div', {
      class: 'stack'
    }, field('Title idea', title), ...script.beats.map((beat, i) => {
      const input = h('textarea', {
        value: beat.text,
        'aria-label': beat.kind === 'hook' ? 'Hook' : beat.kind === 'closer' ?
          'Call to action' : 'Beat ' + i,
        onInput: update
      });
      inputs.push(input);
      return field(beat.kind === 'hook' ? 'Hook' : beat.kind === 'closer' ? 'Call to action' :
        'Beat ' + i, input);
    }), counter, message, button('Save script', async () => {
      const buttonNode = content.querySelector('button');
      buttonNode.disabled = true;
      try {
        await api(endpoint(id) + '/script', 'PATCH', {
          title_idea: title.value,
          beats: script.beats.map((b, i) => ({
            ...b,
            text: inputs[i].value
          }))
        });
        changed = false;
        dirty(false);
        text(message, 'Script saved. This changes the narration.');
        resume(id, 'scene_plan');
      } catch (e) {
        text(message, e.message);
      } finally {
        buttonNode.disabled = false;
      }
    }, true));
    title.addEventListener('input', update);
    update();
    changed = false;
    dirty(false);
    text(message, '');
    return content;
  });
}
