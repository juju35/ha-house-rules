// The panel's Load shedding tab: the day's curve against the limit, the journal (still off, then back), the figures.
import assert from 'node:assert/strict';
import { test } from 'node:test';

globalThis.window = globalThis;
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = { innerHTML: '', querySelectorAll: () => [], getElementById: () => null };
    return this.shadowRoot;
  }
};
const defined = {};
globalThis.customElements = { get: (t) => defined[t], define: (t, c) => (defined[t] = c) };
globalThis.document = { addEventListener() {}, removeEventListener() {} };
console.info = () => {};

await import('../../custom_components/house_rules/frontend/house-rules-cards.js');
await import('../../custom_components/house_rules/frontend/house-rules-panel.js');

const event = (ts, action, name, extra = {}) => ({ ts, action, entity_id: `switch.${name.toLowerCase()}`, name, power: 2000, house: 9400, off_for: null, ...extra });

function panel(attributes) {
  const el = new defined['house-rules-panel']();
  el._hass = { locale: { language: 'en' }, states: {}, entities: {}, devices: {}, areas: {}, themes: { darkMode: false } };
  el._data = { rules: [{ id: 'ls', name: 'Load shedding', type: 'load_shedding', state: 'active', attributes }] };
  return el;
}

test('the Load shedding tab: the margin, the journal and the day figures', () => {
  const el = panel({
    max_power: 9000,
    margin: 1600,
    unit: 'VA',
    shed: ['switch.heater', 'switch.dryer'],
    today: {
      shed: 3,
      avoided: 1,
      peak: 9400,
      points: [[0, 3000], [300, 9400], [600, 7400]],
      events: [event(10, 'shed', 'Charger'), event(3130, 'restored', 'Charger', { off_for: 3120 }), event(5000, 'shed', 'Heater'), event(5100, 'paused', 'Dryer')],
    },
  });
  const html = el.tab_power();
  assert.ok(html.includes('margin 1.6 kVA'));
  assert.ok(html.includes('Heater shed') && html.includes('power reached 9.4 kVA') && html.includes('still off'));
  assert.ok(html.includes('Charger back') && html.includes('52 min off') && html.includes('restored'));
  assert.ok(!html.includes('Charger shed'), 'a load back shows once');
  assert.ok(html.includes('Dryer paused') && html.includes('mdi:pause'));
  assert.ok(html.indexOf('Heater shed') < html.indexOf('Charger back'), 'still off first');
  assert.ok(html.includes('>3<') && html.includes('>1<') && html.includes('9.4 kVA'));
  assert.ok(html.includes('9 kVA'), 'the limit labelled');
});

test('a quiet day: no curve, nothing shed', () => {
  const html = panel({ max_power: 1000, unit: 'W', today: { points: [] } }).tab_power();
  assert.ok(html.includes('Nothing shed today'));
  assert.ok(!html.includes('<polyline'));
});

test('the tab shows only with a load shedding rule watching a limit', () => {
  const el = panel({ max_power: 9000 });
  el._ui.tab = 'activity';
  assert.ok(el.top().includes('data-tab="power"'));
  el._data = { rules: [{ id: 'x', type: 'keep_on', state: 'armed', attributes: {} }] };
  assert.ok(!el.top().includes('data-tab="power"'));
});

const pump = { name: 'Heat pump', signal: true, since: 1000, state: 'dimmed', power: 3600, limit: 4800, command: 'switch.pump_dimming', power_entity: 'sensor.pump', ends: null, again_at: null };
const signal = { name: 'Heat pump', start: 1000, end: 7480, before: 6000, limit: 4800, under_after: 20, status: 'complied' };
function dimming(attributes) {
  const el = panel({});
  el._data = { rules: [{ id: 'gd', name: 'Grid dimming', type: 'grid_dimming', state: 'active', attributes }] };
  return el;
}

test('grid dimming: the groups, the proof and the signals', () => {
  const el = dimming({
    groups: [pump, { ...pump, name: '<b>Wallbox</b>', state: 'late', power: 5200, limit: 4200, again_at: Date.now() / 1000 + 60 }, { ...pump, name: 'Clim', state: 'idle', since: null, power: null }],
    proof: { signals: 23, complied: 22, late: 1, unknown: 0, years: [2027, 2026] },
    signals: [{ ...signal, end: null, status: 'running', under_after: null }, signal, { ...signal, before: 2100, under_after: 0 }, { ...signal, status: 'late' }, { ...signal, status: 'released' }, { ...signal, status: 'above' }],
  });
  const html = el.tab_power();
  assert.ok(html.includes('2 signals') && html.includes('Dimmed') && html.includes('3.6 kW / 4.8 kW'));
  assert.ok(html.includes('Above the limit') && html.includes('asked again at'));
  assert.ok(html.includes('No signal') && html.includes('— / 4.8 kW'));
  assert.ok(html.includes('&lt;b&gt;Wallbox') && !html.includes('<b>Wallbox'));
  assert.ok(html.includes('width:46.9%'), 'the limit is at 62.5 % of the bar');
  assert.ok(html.includes('data-proof="2027"') && html.includes('data-proof=""'));
  assert.ok(html.includes('In progress') && html.includes('1 h 48') && html.includes('already under') && html.includes('Late') && html.includes('Given back'));
  assert.ok(!html.includes('undefined') && !html.includes('NaN'));
  el._ui.tab = 'activity';
  assert.ok(el.top().includes('data-tab="power"'), 'the tab shows for it');
  el._ui.tab = 'power';
  assert.ok(el.top().includes('>5.2<'), 'the group with the least margin in the header');
});

test('grid dimming: no signal yet, and a dry run without a proof', () => {
  const none = dimming({ groups: [pump], proof: { signals: 0, complied: 0, late: 0, unknown: 0, years: [] }, signals: [] }).tab_power();
  assert.ok(none.includes('No signal yet') && !none.includes('data-proof'));
  const dry = dimming({ groups: [pump], proof: null, signals: [] }).tab_power();
  assert.ok(dry.includes('Heat pump') && !dry.includes('Proof'));
});

test('grid dimming: the export is saved as a file, a year or all of them', async () => {
  const el = dimming({ groups: [pump], proof: null, signals: [] });
  const asked = [];
  const saved = [];
  el.ws = async (msg) => (asked.push(msg), msg.year ? { csv: 'a,b\n' } : { zip: btoa('PK\u0003') });
  el.saveFile = (...args) => saved.push(args);
  await el.dimExport('2026');
  await el.dimExport('');
  assert.deepEqual(asked, [{ type: 'house_rules/proof/export', year: 2026 }, { type: 'house_rules/proof/export' }]);
  assert.deepEqual(saved.map((s) => s[1]), ['grid_dimming_2026.csv', 'grid_dimming.zip']);
  assert.equal(saved[0][0], '\ufeffa,b\n');
  assert.deepEqual([...saved[1][0]], [80, 75, 3]);
});
