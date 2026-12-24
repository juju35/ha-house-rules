// The panel's header scenes: one per tab, drawn from the panel's data.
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

const rule = (type, state, attributes = {}) => ({ id: type, name: type, type, state, attributes });
function scene(tab, data, { dark = false, states = {}, yaml } = {}) {
  const el = new defined['house-rules-panel']();
  el._hass = { locale: { language: 'en' }, states, entities: {}, devices: {}, areas: {}, themes: { darkMode: dark } };
  el._data = data;
  el._ui.tab = tab;
  el._ui.yaml = yaml;
  return el.scene().split('class="hr-scene"')[1];
}
const TABS = ['activity', 'power', 'rules', 'rooms', 'journal', 'suggestions', 'yaml', 'settings'];

test('each tab has its own scene, by day and by night, even before the data', () => {
  for (const data of [undefined, null, {}]) {
    for (const dark of [false, true]) {
      const all = TABS.map((tab) => scene(tab, data, { dark }));
      assert.equal(new Set(all).size, TABS.length);
      for (const svg of all) assert.ok(!/NaN|undefined|null|Infinity/.test(svg), svg.match(/.{40}(NaN|undefined|null|Infinity).{20}/)?.[0]);
    }
  }
});

test('Activity: the leak, the timer, and a sign for another family in alert', () => {
  const calm = scene('activity', { rules: [rule('leak_guard', 'armed')] });
  assert.ok(!calm.includes('hr-drip') && !calm.includes('hr-steam') && !calm.includes('hr-roll'));
  const busy = scene('activity', {
    rules: [rule('leak_guard', 'alert'), rule('vacuum_follow', 'active'), rule('lock_guard', 'alert')],
    timers: [{ ends: Date.now() / 1000 + 900, total: 1800 }],
  });
  assert.ok(busy.includes('hr-drip') && busy.includes('hr-roll'));
  assert.match(busy, /stroke-dasharray="(49\.9|50\.0) 100"/);
  assert.equal(busy.split('hr-blink').length - 1, 2, 'the leak and the lock');
});

test('Load shedding: the rule with the least margin, in the unit of its limit, its loads paused or served', () => {
  const shed = { max_power: 9000, power: 940, margin: 8060, unit: 'VA', loads: ['switch.water_heater', 'climate.office', 'switch.ev_charger', 'switch.x'], shed: ['switch.x'] };
  const svg = scene('power', { rules: [rule('load_shedding', 'active', shed), { ...rule('load_shedding', 'armed', { ...shed, power: 100, margin: 8900 }), id: 'b' }] });
  assert.ok(svg.includes('>0.9<') && svg.includes('>kVA / 9<'));
  assert.equal(svg.split('M-1.8 -2.4v4.8').length - 1, 1, 'the load shed is among the three shown');
  assert.equal(svg.split('M-2.8 .2l2 2.2').length - 1, 2);
  assert.ok(scene('power', { rules: [rule('load_shedding', 'armed', { max_power: 600, unit: 'W' })] }).includes('>—<'));
});

test('Rules: the levers go down with the rules, and all with the master switch', () => {
  const up = (svg) => svg.split('height="3.6" rx="0.8"').length - 1;
  const rules = [rule('keep_on', 'armed'), rule('lock_guard', 'disabled'), rule('leak_guard', 'alert')];
  assert.equal(up(scene('rules', { rules })), 2);
  assert.equal(up(scene('rules', { rules, master: false })), 0);
});

test('Rooms: a room lit by its light or its rule, and a nap', () => {
  const rooms = { Chambre: { lights: ['light.a'] }, Cellar: { light: 'light.b' } };
  const lit = (svg) => svg.split('#fff6d8').length - 1;
  assert.equal(lit(scene('rooms', { rooms })), 0);
  assert.equal(lit(scene('rooms', { rooms }, { states: { 'light.b': { state: 'on' } } })), 1, 'a room of no known kind has a place too');
  assert.equal(lit(scene('rooms', { rooms, presence: [{ room: 'Chambre', present: true }] })), 1);
  assert.ok(scene('rooms', { rooms, conditions: { napping: ['Chambre'] } }).includes('>z</text>'));
});

test('Journal, Suggestions, YAML, Settings follow their data', () => {
  assert.ok(scene('journal', { journal: [{ name: 'A', result: 'failed' }] }).includes('cx="112.5" cy="22" r="2.4" fill="#EF4444"'));
  const plus = (n) => scene('suggestions', { suggestions: Array(n).fill({ type: 'auto_off' }) }).split('M-2.6 0h5.2').length - 1;
  assert.deepEqual([0, 1, 9].map(plus), [0, 1, 4]);
  const bad = (data, yaml) => scene('yaml', data, { yaml }).includes('M-2 -2l4 4');
  assert.deepEqual([bad({}), bad({ errors: { x: 'y' } }), bad({ source: { error: 'e' } }), bad({}, { check: { valid: false } }), bad({}, { check: { valid: true } })], [false, true, true, true, false]);
  const night = scene('settings', { settings: { quiet_hours: { start: '22:30', end: '07:00:00' } }, conditions: { quiet: true } });
  assert.ok(night.includes('stroke-dasharray="510 1440"') && night.includes('rotate(225 280 32)') && night.includes('#242a5c'));
});

test('light / dark: the page is drawn again, or the header alone while a field is being used', () => {
  const el = new defined['house-rules-panel']();
  const hass = (dark) => ({ locale: { language: 'en' }, states: {}, themes: { darkMode: dark } });
  const drawn = [];
  el._hass = hass(false);
  el._data = {};
  el._render = () => drawn.push('page');
  el._drawScene = () => drawn.push('scene');
  el.classList = { toggle() {} };
  el.hass = hass(false);
  assert.deepEqual(drawn, []);
  el.hass = hass(true);
  assert.deepEqual(drawn, ['page']);
  el.shadowRoot.activeElement = { closest: () => ({}) };
  el.hass = hass(false);
  assert.deepEqual(drawn, ['page', 'scene']);
});
