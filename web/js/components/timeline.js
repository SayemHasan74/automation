import {
  h,
  text
} from '../dom.js';
import {
  duration,
  label
} from '../format.js';
import {
  progress
} from './progress.js';
export const stages = ['ingest', 'transcribe', 'understand', 'research_factcheck', 'script', 'scene_plan',
  'voice', 'visuals', 'render', 'qc', 'packaging', 'review_gate', 'publish'
];
const stageLabel = s => ({
  research_factcheck: 'Fact check',
  review_gate: 'Review',
  scene_plan: 'Scene plan'
} [s] || label(s));
export function timeline(click = () => {}) {
  const marker = h('span', {
      class: 'mk'
    }),
    fill = h('i', {
      class: 'fill'
    });
  const ticks = stages.map((s, i) => h('b', {
    class: 'tk',
    style: {
      left: (i + .5) / 13 * 100 + '%'
    }
  }));
  const buttons = stages.map((s, i) => {
    const info = h('small');
    const node = h('button', {
      class: 'stage-button',
      type: 'button',
      onClick: () => click(s)
    }, `${String(i+1).padStart(2,'0')} ${stageLabel(s)}`, info);
    return {
      node,
      info
    };
  });
  const summary = h('p', {
      class: 'sm mu',
      'aria-live': 'polite'
    }),
    bar = progress();
  const node = h('section', {}, h('div', {
    class: 'ticks'
  }, stages.map((s, i) => h('span', {
    style: {
      left: (i + .5) / 13 * 100 + '%'
    }
  }, stageLabel(s)))), h('div', {
    class: 'trk',
    style: {
      '--c': 'var(--ac)'
    }
  }, h('div', {
    class: 'rail'
  }, fill, ticks, marker)), bar.node, summary, h('div', {
    class: 'stage-grid'
  }, buttons.map(b => b.node)));
  return {
    node,
    update(job) {
      const percent = job.overall_percent || 0;
      fill.style.width = percent + '%';
      marker.className = 'mk' + (percent > 75 ? ' r' : percent < 15 ? ' q' : '');
      marker.style.left = Math.max(7, Math.min(93, percent)) + '%';
      text(marker, `${label(job.current_stage||job.status)} · ${percent}%`);
      bar.update(percent);
      text(summary, `${percent}% complete · ETA ${duration(job.eta_seconds)}`);
      for (let i = 0; i < stages.length; i++) {
        const step = job.pipeline?.find(s => s.stage === stages[i]) || {};
        buttons[i].node.className = 'stage-button ' + (step.status || 'pending');
        text(buttons[i].info,
          `${step.status||'pending'} · ${duration(step.seconds)}${step.version?' · v'+step.version:''}${step.cache_hit?' · reused':''}${step.warnings?' · '+step.warnings+' warnings':''}`
        );
        ticks[i].classList.toggle('on', ['done', 'cached', 'skipped'].includes(step.status));
      }
    }
  };
}
