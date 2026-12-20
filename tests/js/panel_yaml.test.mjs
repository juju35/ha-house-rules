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
const body = { children: [], appendChild(el) { this.children.push(el); el.isConnected = true; el.remove = () => { el.isConnected = false; this.children = this.children.filter((c) => c !== el); }; } };
let onClick = () => {};
globalThis.document = { addEventListener() {}, removeEventListener() {}, body, activeElement: null, createElement: () => ({ style: {}, files: null, click() { onClick(this); } }) };
globalThis.addEventListener = () => {};
globalThis.removeEventListener = () => {};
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

test('the plan lists each section with its settings, rooms and rules', () => {
  const side = panel().ymSide();
  for (const [key, n] of [['settings', 2], ['rooms', 1], ['rules', 2]]) {
    assert.match(side, new RegExp(`data-key="${key}" title="${key}"><code>${key}</code><span class="sub"> · ${n}</span>`));
  }
  for (const path of ['settings.notify', 'settings.repairs', 'rooms.Kitchen', 'rules.a', 'rules.b']) assert.match(side, new RegExp(`data-key="${path.replace('.', '\\.')}"`));
  assert.match(side, /data-key="rules\.a" title="rules\.a"><code>a<\/code><span class="sub">keep_on<\/span>/);
  assert.match(side, /Check the document to see what it changes/);
});

test('rules indented under their key, named by id (else name), rooms with spaces, comments left out', () => {
  const text = 'rooms:\n  # the house\n  "Living room":\n    light: light.l\n  Hallway: {light: light.h}\nrules:\n  - name: No id here\n    type: auto_off\n  - type: keep_on\n    id: fridge   # plugs\n    options:\n      id: nested\n';
  const side = panel({ text, original: text }).ymSide();
  assert.match(side, /data-key="rooms\.Living room"/);
  assert.match(side, /data-key="rooms\.Hallway"/);
  assert.match(side, /data-key="rules\.No id here"[^>]*><code>No id here<\/code><span class="sub">auto_off/);
  assert.match(side, /data-key="rules\.fridge"[^>]*><code>fridge<\/code><span class="sub">keep_on/);
  assert.doesNotMatch(side, /nested/);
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

test('lines changed: an inserted or removed line counts once, not every line after it', () => {
  assert.match(panel({ text: `# new\n${TEXT}` }).ymBand(), /<b>1<\/b>/);
  assert.match(panel({ text: TEXT.replace('  repairs: true\n', '') }).ymBand(), /<b>1<\/b>/);
  assert.match(panel({ text: TEXT.replace('notify.phone', 'notify.a').replace('light.k', 'light.b') }).ymBand(), /<b>2<\/b>/);
});

test('an error with its line is a button that puts the editor on that line', () => {
  const check = { valid: false, errors: [{ path: 'rules.a.type', message: 'unknown type', line: 8 }, { path: '', message: 'in an included file', line: null }], changes: [], text: TEXT };
  const side = panel({ check }).ymSide();
  assert.match(side, /<button class="ymgo" data-ym="jump" data-line="7" data-key=""/);
  assert.match(side, /unknown type \(line 8\)/);
  assert.equal((side.match(/class="ymgo"/g) || []).length, 1);
});

test('Import cancelled: the hidden input is removed and nothing changes', async () => {
  const el = panel();
  onClick = (input) => input.oncancel();
  await el.ymImport();
  assert.equal(body.children.length, 0);
  assert.equal(el._ui.yaml.text, TEXT);
});

test('while a check runs, Check keeps its place (and the focus) but a click does nothing', async () => {
  const el = panel({ busy: true });
  assert.match(el.ymBand(), /id="ym-check" data-ym="check" aria-busy="true"/);
  let asked = 0;
  el.checkYaml = async () => { asked += 1; };
  await el.ymAction('check');
  assert.equal(asked, 0);
});
