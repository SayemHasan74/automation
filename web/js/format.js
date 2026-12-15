import {
  store
} from './store.js';
export function duration(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(+seconds)) return '—';
  const n = Math.max(0, Math.round(seconds));
  return `${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`;
}
export function bytes(n) {
  if (n == null) return '—';
  if (n < 1024) return `${n} B`;
  const unit = Math.min(3, Math.floor(Math.log(n) / Math.log(1024)));
  return `${(n/1024**unit).toFixed(1)} ${['B','KB','MB','GB'][unit]}`;
}
export function relative(value, now = Date.now()) {
  const seconds = Math.max(0, (now - new Date(value).getTime()) / 1000);
  if (!Number.isFinite(seconds)) return '—';
  if (seconds < 60) return 'Just now';
  if (seconds < 3600) return `${Math.floor(seconds/60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds/3600)}h ago`;
  return `${Math.floor(seconds/86400)}d ago`;
}
export const words = text => String(text || '').trim().split(/\s+/).filter(Boolean).length;
export const label = s => String(s || '').replaceAll('_', ' ');
export function limitState(value, max, count = null) {
  const used = count ?? String(value ?? '').length;
  return {
    used,
    max,
    over: !!max && used > max,
    near: !!max && used >= max * .8,
    className: max && used > max ? 'er' : max && used >= max * .8 ? 'wa' : 'mu'
  };
}
export function diffItems(report) {
  if (!report.items && report.changes) return Object.entries(report.changes).flatMap(([stage, value]) =>
    diffItems({
      ...value,
      stage
    }));
  return (report.items || []).map(v => ({
    ...v,
    stage: v.stage || report.stage,
    area: v.area || v.item?.split('.')[0] || '',
    label: v.label || v.item || 'Change'
  }));
}

export function zonedTime(value, zone = store.get().summary.timezone || 'Asia/Dhaka') {
  return new Intl.DateTimeFormat(undefined, {
    timeZone: zone,
    dateStyle: 'medium',
    timeStyle: 'short'
  }).format(new Date(value));
}
