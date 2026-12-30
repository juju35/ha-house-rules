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

test('Rooms: a room picked shows its sheet, and only its own; on a phone the page goes to it', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rooms');
  const look = () =>
    page.evaluate(() => {
      const root = el.shadowRoot;
      return { names: [...root.querySelectorAll('[data-room-name]')].map((f) => f.value), on: root.querySelector('.ritem.on .rname').textContent };
    });
  assert.deepEqual(await look(), { names: ['Kitchen'], on: 'Kitchen' }, 'the first one until one is picked');
  await page.locator('[data-pick-room="1"]').click();
  assert.deepEqual(await look(), { names: ['Office'], on: 'Office' });
  await page.locator('[data-room-name]').fill('Study');
  await page.locator('[data-room-name]').blur();
  assert.deepEqual(await look(), { names: ['Study'], on: 'Study' }, 'still picked under its new name');
  await page.locator('[data-move-room="1|-1"]').click();
  assert.deepEqual(await look(), { names: ['Study'], on: 'Study' }, 'still picked once moved');
  await page.locator('[data-remove-room="0"]').click();
  assert.deepEqual(await look(), { names: ['Kitchen'], on: 'Kitchen' });
  await page.locator('[data-action="rooms-collapse"]').count().then((n) => assert.equal(n, 0, 'nothing to fold'));

  await page.setViewportSize({ width: 390, height: 500 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator('[data-pick-room="0"]').click();
  assert.ok(await page.evaluate(() => window.scrollY > 0));
  await page.close();
});

test('every tab fits its width: nothing sticks out, on a phone nor on a desktop', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rules');
  await page.evaluate(() =>
    push({
      rules: ['armed', 'snoozed', 'alert', 'disabled'].map((state, i) => ({ id: `rule_with_a_long_id_${i}`, type: 'keep_on', name: `<b>Rule ${i}</b> with quite a long name`, state, dry_run: i === 0, attributes: {} })),
      journal: [{ ts: 1, rule: 'x', name: '<b>Rule</b>', type: 'keep_on', action: 'turn on', detail: 'A long explanation of what was done and why', result: 'ok' }],
    }),
  );
  for (const width of [390, 700, 1100]) {
    await page.setViewportSize({ width, height: 800 });
    for (const tab of ['activity', 'rules', 'rooms', 'journal', 'settings']) {
      const out = await page.evaluate((tab) => {
        el._ui.tab = tab;
        el._render();
        const main = el.shadowRoot.querySelector('main');
        return { over: main.scrollWidth - main.clientWidth, html: main.querySelectorAll('.tname b, .lname b').length };
      }, tab);
      assert.ok(out.over <= 0, `${tab} at ${width}: ${out.over}px too wide`);
      assert.equal(out.html, 0, `${tab}: names are text`);
    }
  }
  await page.close();
});

const viewOf = (sel) => {
  const box = el.shadowRoot.querySelector(sel)?.getBoundingClientRect();
  return box && { top: Math.round(box.top), inSight: box.top >= 0 && box.top < innerHeight };
};

test('Rooms and Settings follow a change made elsewhere; a draft being edited stays, with a warning', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rooms');
  const look = () =>
    page.evaluate(() => {
      const bar = el.shadowRoot.querySelector('.savebar');
      return { names: [...el.shadowRoot.querySelectorAll('.rname')].map((n) => n.textContent), bar: bar && (bar.textContent.includes('Changed elsewhere') ? 'warned' : 'plain') };
    });
  await page.evaluate(() => push({ rooms: { Kitchen: {}, Office: {}, Attic: {} } }));
  assert.deepEqual(await look(), { names: ['Kitchen', 'Office', 'Attic'], bar: null }, 'nothing edited: the new room shows, nothing to save');
  await page.locator('[data-room-name]').fill('Cellar');
  await page.locator('[data-room-name]').blur();
  assert.deepEqual((await look()).bar, 'plain');
  await page.evaluate(() => push({ rooms: { Kitchen: {}, Garden: {} } }));
  assert.deepEqual(await look(), { names: ['Cellar', 'Office', 'Attic'], bar: 'warned' });
  await page.locator('[data-action="reset-rooms"]').click();
  assert.deepEqual(await look(), { names: ['Kitchen', 'Garden'], bar: null });
  const alarm = await page.evaluate(() => {
    el.go('settings');
    push({ settings: { alarm: 'alarm_control_panel.a' } });
    return { value: el.shadowRoot.getElementById('set-alarm').value, bar: Boolean(el.shadowRoot.querySelector('.savebar')) };
  });
  assert.deepEqual(alarm, { value: 'alarm_control_panel.a', bar: false });
  await page.close();
});

test('Rooms: a renamed room keeps its open sections; a removed one leaves its place to the next', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rooms');
  await page.evaluate(() => push({ rooms: { A: {}, B: {}, C: {} } }));
  await page.locator('[data-pick-room="1"]').click();
  await page.locator('[data-open-sec="1|lights"]').click();
  await page.locator('[data-room-name]').fill('B2');
  await page.locator('[data-room-name]').blur();
  assert.equal(await page.locator('[data-fold-sec="1|lights"]').count(), 1);
  await page.locator('[data-remove-room="1"]').click();
  assert.equal(await page.locator('[data-room-name]').inputValue(), 'C');
  await page.close();
});

test('the rule editor opens in sight from any tab, and closing it goes back to the rule', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('rules');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.setViewportSize({ width: 390, height: 700 });
  await page.evaluate(() => {
    el._hass.connection.sendMessagePromise = async () => ({ yaml: 'id: r5' });
    const rules = Array.from({ length: 20 }, (_, i) => ({ id: `r${i}`, type: 'keep_on', name: `Rule ${i}`, state: 'armed', attributes: {} }));
    push({ rules, raw: { rules: [{ id: 'p', type: 'presence_light', room: 'Kitchen', name: 'Cost $& more' }] } });
  });
  await page.locator('.rrow [data-edit="r5"]').click();
  await page.waitForFunction(() => el.shadowRoot.querySelector('.editor'));
  assert.ok((await page.evaluate(viewOf, '.editor')).inSight);
  await page.locator('.editor [data-action="close"]').first().click();
  assert.ok(await page.evaluate(() => {
    const box = el.shadowRoot.querySelector('.rrow [data-edit="r5"]').getBoundingClientRect();
    return box.top > 0 && box.bottom < innerHeight;
  }));
  await page.evaluate(() => el.go('rooms'));
  assert.equal(await page.evaluate(() => Math.round(window.scrollY)), 0, 'another tab starts at its top');
  assert.match(await page.locator('.rhelp').textContent(), /Used by Cost \$& more\./);
  await page.locator('.room [data-edit]').click();
  await page.waitForFunction(() => el.shadowRoot.querySelector('.wz'));
  assert.equal(await page.evaluate(() => el._ui.tab), 'rules');
  assert.ok((await page.evaluate(viewOf, '.wzhead')).inSight);
  await page.close();
});

test('the folded bar only writes what changed: its icons and the focused button stay', { skip: !browser && 'no Chromium' }, async () => {
  const page = await open('settings');
  const out = await page.evaluate(async () => {
    const root = el.shadowRoot;
    const wait = () => new Promise((r) => setTimeout(r, 100));
    window.scrollTo(0, 1e6);
    await wait();
    const [pill, button] = [root.querySelector('.pf-pill'), root.querySelector('.pf-acts button')];
    button.focus();
    push({ alerts: [{ id: 'x', type: 'leak', name: 'Leak' }] });
    await wait();
    const kept = [el.hasAttribute('pf-folded'), pill.isConnected, root.activeElement === button];
    button.click();
    return { kept, status: root.querySelector('.pf-stat').textContent, sent: window.sent.length };
  });
  assert.deepEqual(out, { kept: [true, true, true], status: '1 alert', sent: 1 });
  await page.close();
});
