// An update of House Rules draws the panel in place (keep-drawn.js): what shows the same keeps its element, its focus and
// its text, and each button acts once (skipped without Chromium, but not in CI).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

let chromium;
try {
  ({ chromium } = await import('playwright'));
} catch (err) {
  if (process.env.CI) throw err;
}
const browser = await chromium?.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {}).catch((err) => {
  if (process.env.CI) throw err;
  return null;
});
test.after(() => browser?.close());

const ORIGIN = 'http://ha.test';
const frontend = new URL('../../custom_components/house_rules/frontend/', import.meta.url);

const open = async (tab) => {
  const page = await browser.newPage({ viewport: { width: 900, height: 400 } });
  await page.route(`${ORIGIN}/**`, (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.endsWith('.js')) return route.fulfill({ contentType: 'text/html', body: '<!doctype html><body style="margin:0"></body>' });
    return route.fulfill({ contentType: 'text/javascript', body: readFileSync(new URL(path.slice(1), frontend), 'utf8') });
  });
  await page.goto(ORIGIN);
  await page.addScriptTag({ url: '/house-rules-cards.js', type: 'module' });
  await page.addScriptTag({ url: '/house-rules-panel.js', type: 'module' });
  await page.evaluate((tab) => {
    const el = (window.el = document.createElement('house-rules-panel'));
    window.sent = [];
    el._subscribe = () => {};
    el._ui.tab = tab;
    el._data = { rules: [], rooms: { Kitchen: {}, Office: {} }, journal: [], settings: {}, alerts: [], timers: [], source: {} };
    document.body.append(el);
    el.hass = { states: {}, areas: {}, language: 'en', locale: { language: 'en' }, themes: {}, user: { is_admin: true }, connection: { sendMessagePromise: async (m) => window.sent.push(m) } };
    window.push = (more) => {
      el._data = { ...structuredClone(el._data), ...more };
      el._render();
    };
    push({});
  }, tab);
  return page;
};

test('Settings: the page stays in place and the text being typed too', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('settings');
  await page.locator('#set-calendar').pressSequentially('calendar.a,');
  const out = await page.evaluate(async () => {
    document.scrollingElement.style.overflowAnchor = 'none';
    const field = el.shadowRoot.getElementById('set-calendar');
    window.scrollTo(0, 1e6);
    const at = window.scrollY;
    push({ alerts: [{ id: 'x', type: 'leak', name: 'Leak' }] });
    await new Promise((r) => setTimeout(r, 100));
    return { moved: at - window.scrollY, scrolled: at > 0, same: el.shadowRoot.activeElement === field, text: field.value, pill: el.shadowRoot.querySelector('.hdr .pill').textContent };
  });
  assert.deepEqual(out, { moved: 0, scrolled: true, same: true, text: 'calendar.a,', pill: '1 alert' });
  await page.close();
});

test('a button keeps its focus and acts once, however often the page was drawn', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rooms');
  const out = await page.evaluate(() => {
    const root = el.shadowRoot;
    const button = root.querySelector('[data-action="reload"]');
    button.focus();
    for (let i = 0; i < 5; i++) push({ timers: Array.from({ length: i }, () => ({ name: 'T', entity_id: 'light.t' })) });
    const focused = root.activeElement === button;
    button.click();
    const shown = root.querySelector('main').innerHTML;
    root.drawnHtml = undefined;
    push({});
    return { focused, sent: window.sent.length, same: shown === root.querySelector('main').innerHTML };
  });
  assert.deepEqual(out, { focused: true, sent: 1, same: true });
  await page.close();
});

test('YAML tab: what is typed stays while the page follows it', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('yaml');
  await page.evaluate(() => {
    el._ui.yaml = { mode: 'file', text: 'rules:\n', original: 'rules:\n', error: null, check: null, ask: false };
    push({});
  });
  const field = page.locator('#hrp-file');
  if (await field.count()) {
    await field.focus();
    await page.keyboard.press('Control+End');
    await page.keyboard.type('rooms: {}');
    assert.equal(await field.inputValue(), 'rules:\nrooms: {}');
    assert.equal(await page.evaluate(() => el.shadowRoot.activeElement?.id), 'hrp-file');
  } else assert.fail('no editor');
  await page.close();
});
