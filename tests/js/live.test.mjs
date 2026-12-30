// The data followed by the panel and the cards: it comes back after a restart of Home Assistant, and is no longer asked
// for once nothing shows it.
import assert from 'node:assert/strict';
import { mock, test } from 'node:test';
import { hrLive } from '../../src/shared/live.js';

mock.timers.enable({ apis: ['setTimeout'] });
const turns = async () => {
  for (let i = 0; i < 5; i++) await Promise.resolve();
};

// A connection as home-assistant-js-websocket's: `refuse` as long as House Rules is not loaded.
const connection = () => {
  const on = new Set();
  return {
    refuse: false,
    asked: [],
    ended: 0,
    options: null,
    addEventListener: (_type, fn) => on.add(fn),
    removeEventListener: (_type, fn) => on.delete(fn),
    ready: () => [...on].map((fn) => fn()),
    subscribeMessage(push, _msg, options) {
      this.options = options;
      if (this.refuse) return Promise.reject({ code: 'unknown_command' });
      this.asked.push(push);
      return Promise.resolve(() => {
        this.ended += 1;
      });
    },
  };
};

test('connected again before House Rules is loaded: asked again until it answers, what was shown staying', async () => {
  const conn = connection();
  const got = [];
  const end = hrLive(conn, (d) => got.push(d));
  conn.asked[0]('one');
  assert.equal(conn.options.resubscribe, false);
  conn.refuse = true;
  conn.ready();
  await turns();
  mock.timers.tick(2000);
  await turns();
  assert.deepEqual(got, ['one']);
  conn.refuse = false;
  mock.timers.tick(4000);
  await turns();
  assert.equal(conn.asked.length, 2);
  conn.asked[1]('two');
  conn.asked[0]('late');
  assert.deepEqual(got, ['one', 'two']);
  end();
  await turns();
  conn.asked[1]('after');
  conn.ready();
  assert.deepEqual(got, ['one', 'two']);
  assert.equal(conn.ended, 1);
  assert.equal(conn.asked.length, 2);
});

test('never there: said once', async () => {
  const conn = connection();
  conn.refuse = true;
  const got = [];
  const end = hrLive(conn, (d) => got.push(d));
  await turns();
  assert.deepEqual(got, [null]);
  end();
});

test('the cards share one subscription, ended once none is left for a while', async () => {
  globalThis.window = globalThis;
  const { hrSubscribe } = await import('../../src/house-rules-cards/subscription.js');
  const conn = connection();
  const first = hrSubscribe({ connection: conn }, () => {});
  const second = hrSubscribe({ connection: conn }, () => {});
  assert.equal(conn.asked.length, 1);
  first();
  second();
  mock.timers.tick(5000);
  const third = hrSubscribe({ connection: conn }, () => {});
  mock.timers.tick(60000);
  await turns();
  assert.deepEqual([conn.asked.length, conn.ended], [1, 0]);
  third();
  mock.timers.tick(10000);
  await turns();
  assert.equal(conn.ended, 1);
  hrSubscribe({ connection: conn }, () => {})();
  assert.equal(conn.asked.length, 2);
});
