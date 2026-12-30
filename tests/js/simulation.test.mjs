// The presence simulation: what the card and the Activity tab say of the evening, and the house drawn above.
import assert from 'node:assert/strict';
import { test } from 'node:test';

globalThis.window = globalThis;
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = { innerHTML: '', querySelectorAll: () => [], querySelector: () => null, getElementById: () => null };
    return this.shadowRoot;
  }
};
const defined = {};
globalThis.customElements = { get: (t) => defined[t], define: (t, c) => (defined[t] = c) };
globalThis.document = { addEventListener() {}, removeEventListener() {} };
console.info = () => {};

await import('../../custom_components/house_rules/frontend/house-rules-cards.js');
await import('../../custom_components/house_rules/frontend/house-rules-panel.js');
const S = window.__houseRulesShared;

const H = 3600;
const MIDNIGHT = Date.parse('2026-11-20T00:00:00Z') / 1000;
const AT = (MIDNIGHT + 20.7 * H) * 1000;
const rec = (light, start, end, spans, more = {}) => ({ light, start, end, spans, reason: null, tries: 1, hand: false, ...more });
function simulation(over = {}, attributes = {}) {
  return {
    id: 'sim',
    name: 'Away lights',
    type: 'presence_sim',
    state: 'active',
    attributes: { running: true, failing: ['light.c'], source: 'habits', ...attributes },
    simulation: {
      day: '2026-11-20',
      midnight: MIDNIGHT,
      when: 'vacation',
      away: true,
      rooms: { 'light.a': 'Living room', 'light.b': 'Kitchen', 'light.c': 'Office', 'light.d': 'Bedroom' },
      plan: { 'light.a': [[19 * H, 22 * H]], 'light.b': [[19 * H, 20 * H], [22 * H, 23 * H]], 'light.c': [[20.5 * H, 21 * H]], 'light.d': [] },
      today: [
        rec('light.a', 19 * H, 22 * H, [[19 * H, null]]),
        rec('light.b', 19 * H, 20 * H, [[19 * H, 20 * H]], { closed: 20 * H }),
        rec('light.c', 20.5 * H, 21 * H, [], { reason: 'no_answer', tries: 3 }),
      ],
      past: [{ day: '2026-11-19', total: 6, done: 5, from: 18 * H, to: 23 * H, failed: [{ light: 'light.c', start: 21 * H, end: 21.5 * H, reason: 'unavailable' }] }],
      ...over,
    },
  };
}
const hass = (states = { 'light.a': 'on' }) => ({
  locale: { language: 'en', time_format: '24' },
  states: Object.fromEntries(Object.entries(states).map(([e, state]) => [e, { state, attributes: { friendly_name: `<${e}>` } }])),
  themes: {},
});
const read = (rule = simulation(), h = hass()) => S.sim.read(h, rule, AT);
const row = (sim, light) => sim.rows.find((r) => r.light === light);

test('each light: what it does now, and its evening', () => {
  const sim = read();
  assert.deepEqual(sim.rows.map((r) => [r.state, r.line, r.sub]), [
    ['on', 'On', 'until 22:00'],
    ['off', 'At 22:00', 'on from 19:00 to 20:00'],
    ['bad', 'No answer', 'asked 3 times'],
    ['off', 'Nothing planned today', ''],
  ]);
  assert.deepEqual(row(sim, 'light.c').segments.map(([k]) => k), ['fail', 'plan']);
  assert.deepEqual(row(sim, 'light.b').segments.map(([k]) => k), ['done', 'plan']);
  assert.ok(Math.abs(row(sim, 'light.a').segments[0][2] - 20.7 * H) < 1, 'still on: up to now');
  assert.equal(sim.next.light, 'light.b');
});

test('late, turned off by hand, lost once lit', () => {
  const late = read(simulation({ today: [rec('light.a', 19 * H, 22 * H, [[19.5 * H, null]], { reason: 'no_answer' })] }, { failing: [] }));
  assert.deepEqual(row(late, 'light.a').segments.map((s) => s[0]), ['fail', 'done', 'plan']);
  assert.equal(row(late, 'light.a').state, 'on');
  const hand = read(simulation({ today: [rec('light.a', 19 * H, 22 * H, [[19 * H, 20 * H]], { hand: true })] }, { failing: [] }), hass({ 'light.a': 'off' }));
  assert.equal(row(hand, 'light.a').line, 'Turned off by hand');
  assert.deepEqual(row(hand, 'light.a').segments.map((s) => s[0]), ['done'], 'not planned any more');
  // On, but not the rule's any more, or never: it will not be turned off.
  const theirs = read(simulation({ today: [rec('light.a', 19 * H, 22 * H, [[19 * H, null]], { hand: true })] }, { failing: [], lit: [] }));
  assert.deepEqual([row(theirs, 'light.a').line, row(theirs, 'light.a').sub], ['On', 'stays on']);
  assert.deepEqual(row(theirs, 'light.a').segments.map((s) => s[0]), ['done']);
  const evening = { today: [rec('light.a', 19 * H, 22 * H, [[19 * H, null]])] };
  assert.equal(row(read(simulation(evening, { failing: [], lit: [] })), 'light.a').sub, 'stays on', 'already on before');
  assert.equal(row(read(simulation(evening, { failing: [], lit: ['light.a'] })), 'light.a').sub, 'until 22:00');
  const lost = read(undefined, hass({ 'light.a': 'unavailable' }));
  assert.deepEqual([row(lost, 'light.a').line, row(lost, 'light.a').retry], ['Unreachable', false]);
});

test('not running within a period: what was planned, not nothing', () => {
  const sim = read(simulation({ today: [], away: false }, { running: false, failing: [] }));
  assert.equal(row(sim, 'light.a').line, 'At 19:00');
  assert.deepEqual(row(sim, 'light.a').segments, [['plan', 19 * H, 22 * H]]);
});

test('lights of one room carry their own name, and names are escaped', () => {
  const rule = simulation({ rooms: { 'light.a': '<i>Living room', 'light.b': '<i>Living room', 'light.c': null } });
  const h = hass({ 'light.a': 'on', 'light.c': 'off' });
  const sim = S.sim.read(h, rule, AT);
  assert.deepEqual(sim.rows.map((r) => r.name), ['<i>Living room · <light.a>', '<i>Living room · light.b', '<light.c>']);
  const html = S.sim.rows(h, sim) + S.sim.past(h, sim, true).body;
  assert.ok(!html.includes('<i>Living') && !html.includes('<light'));
  assert.equal(S.sim.house(sim).length, 2, 'one window for the room');
});

test('Retry only on the light that did not light; the others keep its room', () => {
  const html = S.sim.rows(hass(), read());
  assert.equal(html.split('data-sim-retry').length - 1, 1);
  assert.ok(html.includes('data-sim-retry="light.c" data-sim-rule="sim"'));
  assert.ok(!/NaN|undefined|null/.test(html));
});

test('last night, then the evenings before', () => {
  const rule = simulation();
  rule.simulation.past.push({ day: '2026-11-18', total: 4, done: 4, from: 18 * H, to: 23 * H, failed: [] });
  const sim = read(rule);
  const past = S.sim.past(hass(), sim, false);
  assert.equal(past.title, 'Last night · 5 of 6 lit');
  assert.ok(past.body.includes('Unreachable') && past.body.includes('data-sim-history') && !past.body.includes('Wednesday'));
  assert.ok(S.sim.past(hass(), sim, true).body.includes('Wednesday'));
  const older = read(simulation({ past: rule.simulation.past.slice(1) }));
  assert.match(S.sim.past(hass(), older).title, /^Wednesday · 4 of 4 lit$/);
  assert.ok(S.sim.past(hass(), older).body.includes('Everything as planned'));
  assert.equal(S.sim.past(hass(), read(simulation({ past: [] }))), null);
});

test('the house: a window per room, lit or marked, whatever the rooms', () => {
  for (const n of [true, false]) {
    const svg = S.house([{ kind: 'living', lit: true }, { kind: 'office', lit: false, bad: true }], n);
    assert.ok(svg.includes('data-room="living" data-lit="true"') && svg.includes('data-room="office" data-lit="false"'));
    assert.equal(svg.split('#f59e0b').length - 1, 1);
    assert.ok(!/NaN|undefined|null/.test(svg));
  }
  // Six rooms, four windows: the one to check and the lit ones first.
  const many = S.house([...['bed', 'bed', 'bath', 'hall'].map((kind) => ({ kind })), { kind: 'other', lit: true }, { kind: 'bath', bad: true }], true);
  assert.equal(many.split('data-room').length - 1, 4);
  assert.ok(many.includes('data-lit="true"') && many.includes('#f59e0b'));
  assert.ok(!S.house([], true).includes('data-room'));
});

function card(data, h = hass()) {
  const el = new defined['house-rules-simulation-card']();
  el.setConfig({});
  h.connection = { subscribeMessage: () => Promise.resolve(() => {}) };
  el._unsub = () => {};
  el._hass = h;
  el._update(data);
  return el;
}

test('the card: its states, and drawn again when a light changes', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: AT });
  const el = card({ rules: [simulation()] });
  assert.ok(el.shadowRoot.innerHTML.includes('1 to check') && el.shadowRoot.innerHTML.includes('Office · No answer'));
  let drawn = 0;
  const render = el._render.bind(el);
  el._render = () => {
    drawn++;
    render();
  };
  const other = hass({ 'light.a': 'on', 'light.zzz': 'on' });
  el.hass = other;
  drawn = 0;
  el.hass = hass({ 'light.a': 'on', 'light.zzz': 'off' });
  assert.equal(drawn, 0, 'not one of its lights');
  el.hass = hass({ 'light.a': 'off' });
  assert.equal(drawn, 1);
  assert.ok(card({ rules: [simulation({}, { failing: [] })] }).shadowRoot.innerHTML.includes('Running'));
  assert.ok(card({ rules: [simulation({ away: false, today: [] }, { running: false, failing: [] })] }).shadowRoot.innerHTML.includes('Starts with the vacation mode'));
  assert.ok(card({ rules: [] }).shadowRoot.innerHTML.includes('No presence simulation rule'));
  assert.ok(card(null).shadowRoot.innerHTML.includes('not loaded'));
});

function panel(rule) {
  const el = new defined['house-rules-panel']();
  el._hass = { ...hass(), entities: {}, devices: {}, areas: {} };
  el._data = { rules: [rule], journal: [] };
  el._ui.tab = 'activity';
  return el;
}

test('the panel: the house in its header while it runs, last night until noon', (t) => {
  t.mock.timers.enable({ apis: ['Date'], now: AT });
  const running = panel(simulation());
  assert.ok(running.scene().includes('data-scene="presence"'));
  assert.ok(running.top().includes('1 to check'));
  assert.ok(running.tab_activity().includes('Last night'));
  const idle = simulation({ today: [], away: false }, { running: false, failing: [] });
  assert.ok(panel(idle).scene().includes('data-scene="activity"'));
  assert.ok(!panel(idle).tab_activity().includes('simrow'), 'nothing left in the evening');
  t.mock.timers.setTime((MIDNIGHT + 9 * H) * 1000);
  const morning = panel(idle).tab_activity();
  assert.ok(morning.includes('Last night') && !morning.includes('simtrack'));
});
