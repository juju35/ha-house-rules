// The rule editor's 2.0.0 pickers rewrite one top-level key of the rule's YAML; the presence simulation timeline
// prints its hours.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { hrpGetKey, hrpHm, hrpSeconds, hrpSetKey } from '../../src/house-rules-panel/helpers.js';

const RULE = 'id: kettle\ntype: auto_off\nentity_id: switch.kettle\n';

test('a key is added, changed, then removed', () => {
  let text = hrpSetKey(RULE, 'manual_backoff', '"00:30:00"');
  assert.equal(text, `${RULE}manual_backoff: "00:30:00"\n`);
  assert.equal(hrpGetKey(text, 'manual_backoff'), '00:30:00');
  text = hrpSetKey(text, 'manual_backoff', '"01:00:00"');
  assert.equal(hrpGetKey(text, 'manual_backoff'), '01:00:00');
  assert.equal((text.match(/manual_backoff/g) || []).length, 1);
  assert.equal(hrpSetKey(text, 'manual_backoff', ''), RULE);
});

test('a nested key of the same name is left alone', () => {
  const text = 'id: a\ntype: presence_light\nslots:\n  - {start: "22:00", end: "06:00"}\n';
  assert.equal(hrpGetKey(text, 'start'), '');
});

test('times and durations', () => {
  assert.equal(hrpHm(19 * 3600 + 30 * 60), '19:30');
  assert.equal(hrpHm(86400 + 60), '00:01');
  assert.equal(hrpSeconds('01:30:00'), 5400);
});
