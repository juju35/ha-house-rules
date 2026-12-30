// The page does not move when the panel is drawn again (skipped without Chromium, but not in CI): the entity pickers of the Rooms tab
// come in after the rest.
// Without the browser's scroll anchoring, which hides the jump in Chromium.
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

test('new data keeps the scroll of the Rooms tab', { skip: !browser && 'no Chromium' }, async () => {
  const page = await browser.newPage({ viewport: { width: 900, height: 400 } });
  await page.route(`${ORIGIN}/**`, (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/') return route.fulfill({ contentType: 'text/html', body: '<!doctype html><body style="margin:0"></body>' });
    if (!path.endsWith('.js')) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ contentType: 'text/javascript', body: readFileSync(new URL(path.slice(1), frontend), 'utf8') });
  });
  await page.goto(ORIGIN);
  await page.addScriptTag({ url: '/house-rules-cards.js', type: 'module' });
  await page.addScriptTag({ url: '/house-rules-panel.js', type: 'module' });
  const out = await page.evaluate(async () => {
    const frames = async (n) => {
      while (n--) await new Promise(requestAnimationFrame);
    };
    document.scrollingElement.style.overflowAnchor = 'none';
    const el = document.createElement('house-rules-panel');
    // The drawing itself: a page, and pickers put in it once it is drawn, without the data of Home Assistant
    Object.assign(el, { _subscribe() {}, bind() {} });
    el.tab_rooms = () => '<div style="height:900px"></div><div class="slot"></div>';
    el.mountPickers = () => {
      el.shadowRoot.querySelector('.slot').innerHTML = '<div style="height:150px"></div>';
    };
    document.body.append(el);
    el.hass = { states: {}, language: 'en', locale: { language: 'en' }, themes: {}, user: { is_admin: true } };
    el._ui.tab = 'rooms';
    el._data = { rules: [], rooms: [], journal: [] };
    el._render();
    await frames(4);
    window.scrollTo(0, 1e6);
    await frames(4);
    const drawn = el.shadowRoot.querySelector('.slot');
    const state = () => [window.scrollY, document.scrollingElement.scrollHeight, el.style.minHeight];
    const before = state();
    el._render();
    await frames(4);
    return { kept: drawn.isConnected, before, after: state() };
  });
  assert.ok(out.kept && out.before[0] > 0, 'drawn again in place, on a scrolled page');
  assert.deepEqual(out.after, out.before);
});
