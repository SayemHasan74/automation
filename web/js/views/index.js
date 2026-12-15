export const routes = {
  home: () => import('./home.js'),
  new: () => import('./new.js'),
  jobs: () => import('./jobs.js'),
  job: () => import('./job.js'),
  login: () => import('./login.js'),
  ideas: () => import('./ideas.js'),
  styles: () => import('./styles.js'),
  assets: () => import('./assets.js'),
  schedule: () => import('./schedule.js'),
  health: () => import('./health.js'),
  settings: () => import('./settings.js')
};
