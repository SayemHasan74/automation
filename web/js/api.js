import {
  store
} from './store.js';
import {
  h
} from './dom.js';
import {
  toast
} from './components/toast.js';
export class ApiError extends Error {
  constructor(message, code, status) {
    super(message);
    this.code = code;
    this.status = status;
  }
}
export async function api(path, method = 'GET', body) {
  let response;
  try {
    response = await fetch('/api' + path, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? {} : {
        'Content-Type': 'application/json'
      },
      body: body === undefined ? undefined : JSON.stringify(body)
    });
  } catch {
    throw new ApiError('Lost connection to the app. Retrying...', 'offline', 0);
  }
  const data = await response.json();
  if (!response.ok) {
    const error = new ApiError(data.error?.message || 'That action could not finish.', data.error?.code,
      response.status);
    if (response.status === 401) window.dispatchEvent(new Event('login-needed'));
    else toast(error.message, 'error');
    throw error;
  }
  if (method !== 'GET' && path.startsWith('/jobs/')) window.dispatchEvent(new CustomEvent('job-mutated', {
    detail: {
      id: path.split('/')[2]
    }
  }));
  if (path === '/draft') store.set({
    drafts: data
  });
  if (method === 'GET' && /^\/jobs(?:\?|$)/.test(path) && Array.isArray(data)) {
    const jobs = new Map(store.get().jobs);
    for (const job of data) jobs.set(job.id, job);
    store.set({
      jobs
    });
  }
  return data;
}
export function upload(file, purpose, onProgress = () => {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/uploads?purpose=' + encodeURIComponent(purpose));
    xhr.upload.onprogress = e => onProgress(e.lengthComputable ? e.loaded / e.total : 0);
    xhr.onerror = () => reject(new Error('Upload failed. Check the connection and retry.'));
    xhr.onload = () => {
      let value;
      try {
        value = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error('Upload failed.'));
        return;
      }
      if (xhr.status >= 400) {
        const error = new ApiError(value.error?.message || 'Upload failed.', value.error?.code, xhr
          .status);
        toast(error.message, 'error');
        reject(error);
      } else resolve(value);
    };
    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}
export async function copy(value) {
  let copied = false;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(String(value));
      copied = true;
    }
  } catch {}
  if (!copied) {
    const previous = document.activeElement;
    const input = h('textarea', {
      value: String(value),
      style: {
        position: 'fixed',
        left: '-10000px'
      }
    });
    document.body.append(input);
    input.select();
    try {
      copied = !!document.execCommand?.('copy');
    } catch {}
    input.remove();
    previous?.focus();
  }
  toast(copied ? 'Copied' : 'Copy is unavailable in this browser. Select the text and copy it manually.', copied ? 'info' : 'error');
}
