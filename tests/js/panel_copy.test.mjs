// The panel's YAML copy over plain HTTP: the Clipboard API is missing there, so the copy falls back to a hidden
// textarea and execCommand('copy'); "Copied" shows only when one of them worked.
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
const body = { children: [], appendChild(el) { this.children.push(el); el.remove = () => (this.children = this.children.filter((c) => c !== el)); } };
let copyWorks = true;
globalThis.document = {
  addEventListener() {},
  removeEventListener() {},
  body,
  activeElement: null,
  createElement: () => ({ style: {}, focus() {}, select() {} }),
  execCommand: (cmd) => cmd === 'copy' && copyWorks,
};

await import('../../custom_components/house_rules/frontend/house-rules-panel.js');

function panel() {
  const el = new defined['house-rules-panel']();
  el._hass = { locale: { language: 'en' }, states: {}, entities: {}, devices: {}, areas: {} };
  el._ui = { ...(el._ui || {}), yaml: { text: 'house_rules:\n' } };
  el.toasts = [];
  el.toast = (m) => el.toasts.push(m);
  el._render = () => {};
  return el;
}

test('copy over plain http: the textarea fallback copies and says so', async () => {
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true });
  copyWorks = true;
  const el = panel();
  await el.action('copy');
  assert.deepEqual(el.toasts, [el.t('copied')]);
  assert.equal(body.children.length, 0, 'no textarea left behind');
});

test('copy with neither the Clipboard API nor execCommand: no false "Copied"', async () => {
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true });
  copyWorks = false;
  const el = panel();
  await el.action('copy');
  assert.equal(el.toasts.length, 1);
  assert.notEqual(el.toasts[0], el.t('copied'));
  assert.equal(body.children.length, 0);
});

test('copy in a secure context: the Clipboard API', async () => {
  let written = null;
  Object.defineProperty(globalThis, 'navigator', { value: { clipboard: { writeText: async (t) => (written = t) } }, configurable: true });
  const el = panel();
  await el.action('copy');
  assert.equal(written, 'house_rules:\n');
  assert.deepEqual(el.toasts, [el.t('copied')]);
});
