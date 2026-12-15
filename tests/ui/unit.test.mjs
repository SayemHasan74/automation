import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ansiTokens
} from '../../web/js/ansi.js';
import {
  duration,
  bytes,
  relative,
  limitState,
  diffItems
} from '../../web/js/format.js';
import {
  createStore
} from '../../web/js/store.js';
import {
  parseRoute
} from '../../web/js/router.js';
import {
  reduceLog
} from '../../web/js/components/logpanel.js';
import {
  h,field
} from '../../web/js/dom.js';
test('ANSI supports SGR, reset, bright and ignores non SGR controls', () => {
  const rows = ansiTokens('\x1b[31;1mred\x1b[0mplain\x1b[94;4mblue\x1b[2J');
  assert.deepEqual(rows[0].classes, ['ansi-fg-1', 'ansi-bold']);
  assert.deepEqual(rows[1].classes, []);
  assert.ok(rows[2].classes.includes('ansi-fg-12'));
  assert.ok(rows[2].classes.includes('ansi-underline'));
  assert.equal(rows.map(r => r.text).join(''), 'redplainblue');
  assert.equal(ansiTokens('\x1b]0;bad\x07safe').map(r => r.text).join(''), 'safe');
});
test('formatting and limit thresholds', () => {
  assert.equal(duration(92), '1:32');
  assert.equal(duration(null), '—');
  assert.equal(bytes(2048), '2.0 KB');
  assert.equal(relative('2026-01-01T00:00:00Z', Date.parse('2026-01-01T00:02:00Z')), '2m ago');
  assert.equal(limitState('abc', 2).over, true);
  assert.equal(limitState('', 100, 80).near, true);
  assert.equal(limitState('', 100, 100).over, false);
});
test('store subscriptions are isolated and unsubscribe', () => {
  const store = createStore();
  let calls = 0;
  const stop = store.subscribe((s, p) => {
    calls++;
    assert.equal(s.connection, p.connection);
  });
  store.set({
    connection: 'Live'
  });
  stop();
  store.set({
    connection: 'Lost'
  });
  assert.equal(calls, 1);
  assert.equal(createStore().get().connection, 'Connecting...');
});
test('route parser supports deep links', () => {
  assert.deepEqual(parseRoute('#/job/abc/script'), {
    view: 'job',
    id: 'abc',
    tab: 'script'
  });
  assert.equal(parseRoute('').view, 'home');
});
test('logs replace by key, dedupe and reorder after reconnect', () => {
  const rows = reduceLog([{
    id: 2,
    key: 'render',
    message: '40%'
  }, {
    id: 1,
    message: 'start'
  }], [{
    id: 3,
    key: 'render',
    message: '90%'
  }, {
    id: 1,
    message: 'start'
  }]);
  assert.deepEqual(rows.map(r => r.id), [1, 3]);
  assert.equal(rows[1].message, '90%');
});
test('changes adapter normalizes existing report schema', () => {
  assert.equal(diffItems({
    stage: 'script',
    items: [{
      item: 'beats[1].text',
      before: 'a',
      after: 'b'
    }]
  })[0].label, 'beats[1].text');
});
class Node {
  constructor(tag, text = '') {
    this.tagName = tag;
    this.children = [];
    this.attributes = {};
    this.textContent = text;
    this.style = {
      setProperty() {}
    };
  }
  append(child) {
    this.children.push(child);
  }
  setAttribute(k, v) {
    this.attributes[k] = v;
  }
  addEventListener() {}
}
test('XSS stays text in DOM and ANSI builders', () => {
  globalThis.document = {
    createElement: tag => new Node(tag),
    createTextNode: text => new Node('#text', text)
  };
  const payload = '<img src=x onerror=alert(1)>';
  const node = h('p', {}, payload);
  assert.equal(node.children.length, 1);
  assert.equal(node.children[0].tagName, '#text');
  assert.equal(node.children[0].textContent, payload);
  assert.equal(ansiTokens(payload)[0].text, payload);
  assert.equal(node.children.some(c => c.tagName === 'img'), false);
});

test('field labels also work when randomUUID is unavailable on remote HTTP',()=>{const descriptor=Object.getOwnPropertyDescriptor(globalThis,'crypto');Object.defineProperty(globalThis,'crypto',{value:{},configurable:true});try{const input=new Node('input');input.matches=()=>true;const result=field('Instructions',input);assert.ok(input.id.startsWith('field-'));assert.equal(result.children[0].attributes.for,input.id);}finally{if(descriptor)Object.defineProperty(globalThis,'crypto',descriptor);}});
