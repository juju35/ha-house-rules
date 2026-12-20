// The YAML tab, laid out as System Hub's: the plan of the document beside the editor (top-level keys, how many items),
// the band (checked or not, the lines changed, Apply only once checked valid) and Before applying (path by path).
import assert from 'node:assert/strict';
import { test } from 'node:test';

globalThis.window = globalThis;
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [], getElementById: () => null };
    return this.shadowRoot;
  }
};
const defined = {};
globalThis.customElements = { get: (t) => defined[t], define: (t, c) => (defined[t] = c) };
globalThis.document = { addEventListener() {}, removeEventListener() {}, body: { appendChild() {} }, activeElement: null };
window.__houseRulesShared = { esc: (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]), tones: { light: { grey: ['#666', '#eee'], green: ['#0a0', '#efe'], amber: ['#a60', '#fe9'], red: ['#a00', '#fee'], indigo: ['#44f', '#eef'] } } };

await import('../../custom_components/house_rules/frontend/house-rules-panel.js');

const TEXT = 'settings:\n  notify: notify.phone\n  repairs: true\nrooms:\n  Kitchen: {light: light.k}\nrules:\n- id: a\n  type: keep_on\n- id: b\n  type: keep_on\n';

function panel(yaml) {
  const el = new defined['house-rules-panel']();
  el._hass = { locale: { language: 'en' }, states: {}, themes: {} };
  el._ui = { ...(el._ui || {}), tab: 'yaml', yaml: { mode: 'yaml', path: '/config/house_rules.yaml', text: TEXT, original: TEXT, check: null, ...yaml } };
  el._render = () => {};
  return el;
}

test('the plan lists each top-level key with how many items it holds', () => {
  const side = panel().ymSide();
  for (const [key, n] of [['settings', 2], ['rooms', 1], ['rules', 2]]) {
    assert.match(side, new RegExp(`data-key="${key}"><code>${key}</code><span class="sub"> · ${n}</span>`));
  }
  assert.match(side, /Check the document to see what it changes/);
});

test('Apply waits for a check of the text being edited, valid', () => {
  const edited = TEXT.replace('notify.phone', 'notify.other');
  const el = panel({ text: edited });
  assert.match(el.ymBand(), /<b>1<\/b>/);
  assert.match(el.ymBand(), /data-ym="ask" disabled/);
  el._ui.yaml.check = { valid: true, errors: [], changes: [{ path: 'settings.notify', old: 'notify.phone', new: 'notify.other' }], text: edited };
  assert.doesNotMatch(el.ymBand(), /data-ym="ask" disabled/);
  assert.match(el.ymSide(), /<code>settings\.notify<\/code> <span class="what">notify\.phone → <b>notify\.other<\/b>/);
  // edited after the check: to check again
  el._ui.yaml.text = `${edited}# more\n`;
  assert.match(el.ymBand(), /data-ym="ask" disabled/);
  assert.match(el.ymBand(), /To check/);
});

test('a check that found errors lists them, path by path, and keeps Apply off', () => {
  const el = panel({ text: `${TEXT} `, check: { valid: false, errors: [{ path: 'rules.a.type', message: 'unknown type', line: null }], changes: [], text: `${TEXT} ` } });
  assert.match(el.ymBand(), /Not valid/);
  assert.match(el.ymBand(), /data-ym="ask" disabled/);
  assert.match(el.ymSide(), /<code>rules\.a\.type<\/code>/);
});
