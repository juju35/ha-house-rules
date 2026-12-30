// The cards module in Node: shared helpers, scene, strings, and redraws only when needed.
import assert from 'node:assert/strict';
import { test } from 'node:test';

class FakeShadow {
  constructor() {
    this.innerHTML = '';
    this.renders = 0;
  }
  querySelectorAll() {
    return [];
  }
  getElementById() {
    return null;
  }
}
globalThis.window = globalThis;
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = new FakeShadow();
    return this.shadowRoot;
  }
};
const defined = {};
globalThis.customElements = { get: (t) => defined[t], define: (t, c) => (defined[t] = c) };
globalThis.document = { addEventListener() {}, removeEventListener() {}, createElement: () => ({}) };
console.info = () => {};

await import('../../custom_components/house_rules/frontend/house-rules-cards.js');
const S = window.__houseRulesShared;

test('the six cards are defined and listed', () => {
  for (const tag of ['house-rules-card', 'house-rules-mini-card', 'house-rules-timers-card', 'house-rules-activity-card', 'house-rules-power-card', 'house-rules-simulation-card']) {
    assert.ok(defined[tag], tag);
    assert.ok(window.customCards.some((c) => c.type === tag), tag);
  }
});

test('duration and escaping', () => {
  assert.equal(S.duration(134), '2:14');
  assert.equal(S.duration(47 * 60), '47 min');
  assert.equal(S.duration(5400), '1 h 30');
  assert.equal(S.esc('<b>"x"</b>'), '&lt;b&gt;&quot;x&quot;&lt;/b&gt;');
});

test('every language has the English keys', () => {
  const en = Object.keys(S.strings.en).sort();
  for (const [lang, table] of Object.entries(S.strings)) assert.deepEqual(Object.keys(table).sort(), en, lang);
});

test('the scene draws one object per configured family, coloured by the worst state', () => {
  const svg = S.scene(
    [
      { type: 'keep_on', state: 'armed' },
      { type: 'auto_off', state: 'active' },
      { type: 'leak_guard', state: 'alert' },
    ],
    false,
  );
  assert.equal((svg.match(/<g transform/g) || []).length, 2); // plug + drop
  assert.ok(svg.includes('#F59E0B')); // plug: amber (a timer runs)
  assert.ok(svg.includes('hr-blink')); // drop: alert blinks
});

test('the scene shows at most four families, the most urgent first, in their usual order', () => {
  const svg = S.scene(
    [
      { type: 'keep_on', state: 'armed' },
      { type: 'presence_light', state: 'idle' },
      { type: 'vacuum_follow', state: 'active' },
      { type: 'lock_guard', state: 'armed' },
      { type: 'sensor_chime', state: 'armed' },
      { type: 'cycle_done', state: 'waiting' },
      { type: 'leak_guard', state: 'alert' },
    ],
    false,
  );
  assert.equal((svg.match(/<g transform/g) || []).length, 4);
  // drop (red), robot (amber), appliance (blue), then the first green family in the usual order: the plug
  assert.ok(svg.includes('hr-blink'));
  assert.ok(svg.includes('hr-roll'));
  assert.ok(svg.indexOf('<rect x="0" y="50" width="26"') < svg.indexOf('hr-roll')); // plug drawn before the robot
  assert.ok(!svg.includes('M5,58 v-6')); // no lock
  assert.ok(!svg.includes('M2,72 a10,10')); // no bell
  assert.ok(!svg.includes('M2,48 h24')); // no lamp
});

test('a card redraws on its data, theme or language — not at every hass update', () => {
  const card = new defined['house-rules-card']();
  card.setConfig({});
  const conn = { subscribeMessage: () => Promise.resolve(() => {}) };
  let renders = 0;
  const original = card._render.bind(card);
  card._render = () => {
    renders += 1;
    original();
  };
  const hass = { connection: conn, locale: { language: 'en' }, themes: { darkMode: false }, states: {} };
  card.hass = hass;
  const after = renders;
  card.hass = { ...hass, states: { 'light.x': {} } };
  card.hass = { ...hass, states: { 'light.y': {} } };
  assert.equal(renders, after);
  card.hass = { ...hass, themes: { darkMode: true } };
  assert.equal(renders, after + 1);
});

test('a translation falls back to English, then to its key', () => {
  assert.equal(S.t({ locale: { language: 'fr-FR' } }, 'acknowledge'), 'Acquitter');
  assert.equal(S.t({ locale: { language: 'xx' } }, 'acknowledge'), 'Acknowledge');
  assert.equal(S.t({}, 'missing.key'), 'missing.key');
});

test('the mini card expand button is the 24 px corner button, out of the pill row', () => {
  const card = new defined['house-rules-mini-card']();
  card.setConfig({});
  card._hass = { locale: { language: 'en' }, themes: { darkMode: false }, states: {} };
  card._data = { rules: [], alerts: [], timers: [] };
  card._render();
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /<div class="hdr has-zoom">/);
  assert.match(html, /<button class="zoom" id="toggle"[^>]*aria-expanded="false"><ha-icon icon="mdi:arrow-expand">/);
  assert.ok(!html.split('<div class="hdrc">')[1].includes('id="toggle"'));
  card._expanded = true;
  card._hass = { ...card._hass, themes: { darkMode: true } };
  card._render();
  assert.match(card.shadowRoot.innerHTML, /<button class="zoom on-night" id="toggle"[^>]*aria-expanded="true"><ha-icon icon="mdi:arrow-collapse">/);
  const full = new defined['house-rules-card']();
  full.setConfig({});
  full._hass = card._hass;
  full._data = card._data;
  full._render();
  assert.ok(!full.shadowRoot.innerHTML.includes('id="toggle"'));
  assert.ok(full.shadowRoot.innerHTML.includes('<div class="hdr">'));
});

test('the power card shows the margin, the biggest consumers and the loads shed in priority order', () => {
  const card = new defined['house-rules-power-card']();
  card.setConfig({});
  card._hass = {
    locale: { language: 'en' },
    themes: { darkMode: false },
    states: { 'switch.dryer': { attributes: { friendly_name: 'Tumble dryer', icon: 'mdi:tumble-dryer' } } },
  };
  const attributes = {
    power: 7400,
    max_power: 9000,
    restore_below: 7000,
    unit: 'VA',
    margin: 1600,
    loads: ['switch.heater', 'switch.dryer'],
    consumers: [{ entity_id: 'sensor.oven', name: 'Oven', power: 2600 }],
    shed: ['switch.dryer'],
    shed_info: { 'switch.dryer': { at: 1, power: 2400 } },
  };
  card._data = { rules: [{ id: 'ls', type: 'load_shedding', state: 'active', attributes }] };
  card._render();
  const html = card.shadowRoot.innerHTML;
  assert.ok(html.includes('7.4 / 9 kVA'));
  assert.ok(html.includes('1.6 kVA') && html.includes('left before 9 kVA'));
  assert.ok(html.includes('#c27400')); // under a fifth of the limit left: amber
  assert.ok(html.includes('Oven 2.6') && html.includes('Rest 4.8'));
  assert.ok(html.includes('Tumble dryer') && html.includes('back under 7 kVA') && html.includes('2.4 kVA'));
  assert.ok(html.includes('1 load shed') && html.includes('Resume everything'));
  assert.ok(!html.includes('switch.heater')); // not shed: not listed
  card._data = { rules: [{ id: 'ls', type: 'load_shedding', state: 'armed', attributes: { ...attributes, margin: -300, power: 9300, shed: [] } }] };
  card._render();
  assert.ok(card.shadowRoot.innerHTML.includes('over 9 kVA') && card.shadowRoot.innerHTML.includes('Nothing shed'));
  card._data = { rules: [{ id: 'ls', type: 'load_shedding', state: 'active', attributes: { ...attributes, shed_info: { 'switch.dryer': { at: 1, power: 2400, mode: 'pause' } } } }] };
  card._hass = { ...card._hass, locale: { language: 'en', time_format: '24' } };
  card._render();
  assert.match(card.shadowRoot.innerHTML, /Paused at \d\d:\d\d · resumes by itself/);
  assert.equal(S.power(640, 'W'), '640 W');
  assert.equal(S.power(9000, 'VA'), '9 kVA');
});

test('the header button opens the panel on the tab of the card, only for a user who has the panel', () => {
  const TABS = {
    'house-rules-card': 'activity',
    'house-rules-mini-card': 'activity',
    'house-rules-timers-card': 'activity',
    'house-rules-activity-card': 'journal',
    'house-rules-power-card': 'power',
  };
  for (const [tag, tab] of Object.entries(TABS)) {
    const card = new defined[tag]();
    card._config = {};
    card._hass = { language: 'en', panels: { 'house-rules': {} } };
    const header = () => (tag === 'house-rules-power-card' ? card.powerHeader('T', null, { sub: '', status: '', tone: 'grey' }, 'grey') : card.header('T', '', '', 'grey'));
    assert.match(header(), new RegExp(`class="open-panel" href="/house-rules/${tab}" title="Open the panel" aria-label="Open the panel"`), tag);
    assert.match(header(), / has-open"/, tag);
    // Not an administrator: Home Assistant leaves the panel out of hass.panels
    card._hass = { language: 'en', panels: {} };
    assert.doesNotMatch(header(), /open-panel|has-open/, tag);
  }
});

test('a redraw keeps the same <ha-card>, never empty in between', () => {
  for (const tag of ['house-rules-card', 'house-rules-mini-card', 'house-rules-timers-card', 'house-rules-activity-card', 'house-rules-power-card', 'house-rules-simulation-card']) {
    const card = new defined[tag]();
    const root = card.shadowRoot;
    let drawn = null;
    let writes = 0;
    Object.defineProperty(root, 'innerHTML', {
      set: () => {
        writes += 1;
        drawn = { innerHTML: '', attributes: {}, classList: { toggle() {} }, setAttribute: (name, value) => (drawn.attributes[name] = value) };
      },
    });
    root.querySelector = (selector) => (selector === 'ha-card' ? drawn : null);
    card.frame('first');
    card.frame('second');
    assert.equal(writes, 1, tag);
    assert.equal(drawn.innerHTML, 'second', tag);
    assert.match(drawn.attributes.style, /--hr-sky/, tag);
  }
});

test('a card out of the page is not followed nor drawn, until it is back', () => {
  const card = new defined['house-rules-card']();
  card.setConfig({});
  let renders = 0;
  card._render = () => (renders += 1);
  const hass = { connection: { subscribeMessage: () => Promise.resolve(() => {}) }, locale: { language: 'en' }, themes: { darkMode: false }, states: {} };
  const { listeners } = window.__houseRulesHub;
  const before = listeners.size;
  card.isConnected = false;
  card.hass = hass;
  card.hass = { ...hass, themes: { darkMode: true } };
  assert.deepEqual([renders, listeners.size], [0, before]);
  card.isConnected = true;
  card.connectedCallback();
  assert.equal(listeners.size, before + 1);
  card.disconnectedCallback();
  assert.equal(listeners.size, before);
});
