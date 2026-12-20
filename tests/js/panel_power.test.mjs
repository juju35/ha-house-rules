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
