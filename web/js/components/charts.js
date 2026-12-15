import {
  h
} from '../dom.js';
export function chartData(history, kind) {
  const maximum = Math.max(1, history.limits[kind] || 0, ...history.days.map(d => d[kind] || 0));
  return history.days.map(day => ({
    day: day.day,
    value: day[kind] || 0,
    limit: history.limits[kind],
    fraction: (day[kind] || 0) / maximum
  }));
}
export function usageChart(history, kind, title) {
  const data = chartData(history, kind),
    width = 500,
    height = 120,
    step = width / Math.max(1, data.length);
  return h('section', {
    class: 'panel'
  }, h('h3', {}, title), h('p', {
    class: 'mu sm'
  }, 'Daily limit: ' + history.limits[kind]), h('svg', {
    viewBox: `0 0 ${width} ${height}`,
    role: 'img',
    'aria-label': title + ' over the last ' + data.length + ' days',
    class: 'usage-chart'
  }, h('title', {}, title), data.map((row, i) => h('rect', {
    x: i * step + 2,
    y: height - row.fraction * 100 - 10,
    width: Math.max(2, step - 5),
    height: Math.max(1, row.fraction * 100),
    fill: row.value >= row.limit ? 'var(--er)' : 'var(--ac)'
  }, h('title', {}, `${row.day}: ${row.value} of ${row.limit}`)))));
}
