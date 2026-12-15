/** @typedef {{summary:object,jobs:Map,currentJob:object|null,drafts:object|null,connection:string,event:object|null}} State */
export function createStore() {
  let state = {
    summary: {},
    jobs: new Map(),
    currentJob: null,
    drafts: null,
    connection: 'Connecting...',
    event: null
  };
  const listeners = new Set();
  return {
    get: () => state,
    set(patch) {
      state = {
        ...state,
        ...patch
      };
      for (const listener of listeners) listener(state, patch);
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    }
  };
}
export const store = createStore();
