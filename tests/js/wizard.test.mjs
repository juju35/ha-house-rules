// The rule wizard: the rule it writes (wizard-rule.js), then its pages in Chromium (skipped without it, but not in CI).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { hrwClean, hrwFits, hrwGet, hrwHms, hrwId, hrwMissing, hrwOffset, hrwOthers, hrwPress, hrwSeconds, hrwSet, hrwSpan, hrwYaml } from '../../src/house-rules-panel/wizard-rule.js';
import { HRP_NEEDS, HRP_WIZARD } from '../../src/house-rules-panel/wizard-types.js';

test('every type is a need of the first step, once', () => {
  const needs = HRP_NEEDS.flatMap(([, types]) => types);
  assert.deepEqual([...needs].sort(), Object.keys(HRP_WIZARD).sort());
  for (const [type, spec] of Object.entries(HRP_WIZARD)) {
    const known = [...spec.devices, ...spec.settings, ...spec.more].map((f) => f.f);
    for (const path of Object.values(spec.say)) for (const p of path.split('|')) assert.ok(known.includes(p), `${type}: ${p}`);
    for (const group of spec.need) assert.ok(known.includes(group[0]), `${type}: ${group[0]}`);
  }
});

test('a value is set where it belongs, and leaves nothing empty behind', () => {
  const rule = { type: 'cover_schedule' };
  hrwSet(rule, 'close.sunset', 15);
  assert.deepEqual(rule, { type: 'cover_schedule', close: { sunset: 15 } });
  hrwSet(rule, 'close.sunset', undefined);
  assert.deepEqual(rule, { type: 'cover_schedule' });
  hrwSet(rule, 'presses.1%2E5.toggle', 'light.a');
  assert.deepEqual(rule.presses, { 1.5: { toggle: 'light.a' } });
  assert.equal(hrwGet(rule, 'presses.1%2E5.toggle'), 'light.a');
  assert.equal(hrwGet(rule, 'open.sunrise'), undefined);
  // false and 0 are values
  assert.deepEqual(hrwSet({ a: 1 }, 'b', false), { a: 1, b: false });
});

test('durations and offsets', () => {
  assert.deepEqual(['00:05:00', '01:30', 90, '90', '-00:30:00', 'soon', undefined].map(hrwSeconds), [300, 5400, 90, 90, -1800, null, null]);
  assert.deepEqual([15, '-00:30:00', '00:15'].map(hrwOffset), [15, -30, 15]);
  assert.equal(hrwHms(5405), '01:30:05');
  assert.deepEqual([10, 300, 90, 5400, 7200].map(hrwSpan), ['10 s', '5 min', '1 min 30', '1 h 30', '2 h']);
});

test('what a rule still lacks', () => {
  assert.deepEqual(hrwMissing({ type: 'auto_off' }), ['rm_devices', 'wf_off_after']);
  assert.deepEqual(hrwMissing({ type: 'auto_off', label: 'kettle' }), []);
  assert.deepEqual(hrwMissing({ type: 'cold_guard', temperature: 'sensor.a' }), ['wf_too_warm']);
  assert.deepEqual(hrwMissing({ type: 'cold_guard', door: 'binary_sensor.a' }), []);
  assert.deepEqual(hrwMissing({ type: 'standby_cut', plugs: [{ entity_id: 'switch.a', power: '' }] }), ['wf_plugs']);
  assert.deepEqual(hrwMissing({ type: 'button_press', button: 'event.a', presses: { single: { toggle: '' } } }), ['wf_presses']);
  assert.deepEqual(hrwMissing({ type: 'button_press', button: 'event.a', presses: { single: { ack: true } } }), []);
});

test('what the form cannot show is kept, and said', () => {
  const [covers] = HRP_WIZARD.cover_schedule.devices.filter((f) => f.f === 'covers');
  assert.ok(hrwFits(covers, ['cover.a']));
  assert.ok(!hrwFits(covers, ['cover.a', { entity_id: 'cover.b', auto: 'input_boolean.b' }]));
  assert.deepEqual(hrwOthers({ id: 'a', type: 'cover_schedule', name: 'A', close: { sunset: 1, dark_below: 5 }, conditions: [] }), ['close.dark_below', 'conditions']);
  assert.equal(hrwPress({ toggle: 'light.a', ack: true }), null);
  assert.deepEqual(hrwPress({ turn_on: ['light.a'] }), ['turn_on', 'light.a']);
});

test('a routine without a time to open does not open', () => {
  const rule = { type: 'cover_schedule', close: { sunset: 15 }, open: { not_before: '07:00' } };
  assert.deepEqual(hrwClean(rule), { type: 'cover_schedule', close: { sunset: 15 } });
  assert.ok('open' in rule);
});

test('an id for a new rule', () => {
  const rule = { type: 'auto_off', entity_id: ['switch.kettle'] };
  assert.equal(hrwId(rule, []), 'auto_off_kettle');
  assert.equal(hrwId(rule, ['auto_off_kettle', 'auto_off_kettle_2']), 'auto_off_kettle_3');
  assert.equal(hrwId({ type: 'standby_cut', plugs: [{ entity_id: 'switch.tv' }] }, []), 'standby_cut_tv');
  assert.equal(hrwId({ type: 'presence_light', room: 'Séjour & cuisine' }, []), 'presence_light_sejour_cuisine');
});

test('the YAML of a rule', () => {
  const yaml = hrwYaml({ type: 'sensor_flash', id: 'a', name: 'Porte: entrée', trigger: { entity_id: 'binary_sensor.door', to: 'on', for: '00:02:00' }, lights: ['light.hall'], color: [255, 0, 0], windows: [{ start: '09:00', end: '21:00' }], critical: true });
  assert.equal(yaml, 'id: a\nname: "Porte: entrée"\ntype: sensor_flash\ntrigger:\n  entity_id: binary_sensor.door\n  to: "on"\n  for: "00:02:00"\nlights:\n  - light.hall\ncolor: [255, 0, 0]\nwindows:\n  - {start: "09:00", end: "21:00"}\ncritical: true\n');
});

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
const skip = !browser && 'no Chromium';
const frontend = new URL('../../custom_components/house_rules/frontend/', import.meta.url);
const KETTLE = { id: 'kettle', type: 'auto_off', name: 'Kettle', entity_id: ['switch.kettle'], duration: '00:05:00', conditions: [{ condition: 'state' }] };

const open = async (data = {}) => {
  const page = await browser.newPage({ viewport: { width: 1100, height: 700 } });
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  await page.route('http://ha.test/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (!path.endsWith('.js')) return route.fulfill({ contentType: 'text/html', body: '<!doctype html><body style="margin:0"></body>' });
    return route.fulfill({ contentType: 'text/javascript', body: readFileSync(new URL(path.slice(1), frontend), 'utf8') });
  });
  await page.goto('http://ha.test');
  await page.addScriptTag({ url: '/house-rules-cards.js', type: 'module' });
  await page.addScriptTag({ url: '/house-rules-panel.js', type: 'module' });
  await page.evaluate((more) => {
    const el = (window.el = document.createElement('house-rules-panel'));
    window.sent = [];
    const state = (name, value = 'off', attributes = {}) => ({ state: value, attributes: { friendly_name: name, ...attributes } });
    const answers = {
      'house_rules/simulation/preview': (m) => ({ plan: Object.fromEntries(m.rule.lights.map((l) => [l, [[70000, 80000]]])), rooms: Object.fromEntries(m.rule.lights.map((l) => [l, 'Kitchen'])), random: [] }),
      'house_rules/usage': () => ({ count: 4, seconds: [240, 280, 700, 200] }),
      'house_rules/rule/yaml': () => ({ yaml: '# mine\nid: kettle\n' }),
    };
    el._subscribe = () => {};
    el._ui.tab = 'rules';
    el._data = { rules: [], raw: { rules: [] }, rooms: { Kitchen: { lights: ['light.kitchen', 'light.hob'] } }, journal: [], settings: {}, alerts: [], timers: [], source: {}, conditions: {}, suggestions: [], ...more };
    document.body.append(el);
    el.hass = {
      states: {
        'switch.kettle': state('Kettle'),
        'light.kitchen': state('Ceiling'),
        'light.hob': state('Hob'),
        'event.button': state('Button', 'unknown', { event_types: ['single', 'double'] }),
      },
      areas: {}, entities: {}, language: 'en', locale: { language: 'en', time_format: '24' }, themes: {}, user: { is_admin: true },
      connection: { sendMessagePromise: async (m) => {
        window.sent.push(structuredClone(m));
        return answers[m.type]?.(m) || {};
      } },
    };
    el._render();
  }, data);
  const $ = (sel) => page.locator(`house-rules-panel ${sel}`);
  const saved = () => page.evaluate(() => window.sent.filter((m) => m.type === 'house_rules/rule/save'));
  return { page, $, saved, errors };
};

test('an appliance turned off after a delay, from the need to the rule saved', { skip }, async () => {
  const { page, $, saved, errors } = await open();
  await $('.hdr [data-action="new"]').click();
  await $('#hrp-wzq').pressSequentially('timed');
  assert.equal(await $('[data-wz-type]').count(), 1);
  await $('[data-wz-type="auto_off"]').click();
  await $('[data-wz-pick="entity_id"] input').fill('switch.kettle');
  await $('[data-wz-pick="entity_id"] input').press('Enter');
  assert.match(await $('.wzsay').textContent(), /Kettle is turned off after 5 min/);
  await $('.wzuses').waitFor();
  assert.match(await $('.wzlook').textContent(), /1 use out of 4/);
  await $('[data-wz-go][data-wz-step="3"]').click();
  await $('[data-wz-preset="duration|900"]').click();
  assert.match(await $('.wzlook').textContent(), /No recent use/);
  await $('[data-wz-go][data-wz-step="4"]').click();
  await $('[data-action="wz-save"]').click();
  assert.deepEqual(await saved(), [{ type: 'house_rules/rule/save', rule: { id: 'auto_off_kettle', name: 'Timed off · Kettle', type: 'auto_off', duration: '00:15:00', entity_id: ['switch.kettle'], dry_run: true }, previous_id: undefined }]);
  assert.equal(await $('.wz').count(), 0);
  assert.deepEqual(errors, []);
  await page.close();
});

test('the presence simulation: the lights of the rooms, the evening, another draw', { skip }, async () => {
  const { page, $, errors } = await open();
  await $('.hdr [data-action="new"]').click();
  await $('[data-wz-type="presence_sim"]').click();
  await $('[data-wz-all="lights"]').click();
  await $('.simtrack').first().waitFor();
  assert.equal(await $('.simrow.on').count(), 2);
  assert.equal(await $('.hr-scene[data-scene="presence"]').count(), 1);
  // Later in the evening, the lights are off again
  await $('#hrp-wzat').evaluate((el) => {
    el.value = 82800;
    el.dispatchEvent(new Event('input'));
  });
  assert.equal(await $('.simrow.on').count(), 0);
  await $('[data-action="wz-draw"]').click();
  assert.deepEqual(await page.evaluate(() => window.sent.map((m) => m.draw)), [0, 1]);
  await $('.wzsteps [data-wz-step="4"]').click();
  await $('[data-action="wz-vacation"]').click();
  assert.deepEqual(await page.evaluate(() => window.sent.at(-1)), { type: 'house_rules/vacation', value: true });
  assert.deepEqual(errors, []);
  await page.close();
});

test('a button: each press it sends, and what is missing is said', { skip }, async () => {
  const { page, $, saved } = await open();
  await $('.hdr [data-action="new"]').click();
  await $('[data-wz-type="button_press"]').click();
  await $('[data-wz-pick="button"] input').fill('event.button');
  await $('[data-wz-pick="button"] input').press('Enter');
  await $('[data-wz-go][data-wz-step="3"]').click();
  await $('[data-wz-press="single"]').selectOption('toggle');
  await $('[data-wz-press="double"]').selectOption('ack');
  await $('.wzsteps [data-wz-step="4"]').click();
  assert.match(await $('.wzbar').textContent(), /To fill in: What each press does/);
  assert.ok(await $('[data-action="wz-save"]').isDisabled());
  await $('.wzsteps [data-wz-step="3"]').click();
  await $('[data-wz-pick="presses.single.toggle"] input').fill('light.hob');
  await $('[data-wz-pick="presses.single.toggle"] input').press('Enter');
  await $('.wzsteps [data-wz-step="4"]').click();
  await $('[data-action="wz-save"]').click();
  assert.deepEqual((await saved())[0].rule.presses, { single: { toggle: 'light.hob' }, double: { ack: true } });
  await page.close();
});

test('the sheet of a rule: a change keeps what it does not show', { skip }, async () => {
  const { page, $, saved } = await open({ raw: { rules: [KETTLE] } });
  await page.evaluate(() => el.edit('kettle'));
  assert.ok(await $('[data-action="wz-save"]').isDisabled());
  assert.match(await $('.wzform').textContent(), /Kept as set in YAML: conditions/);
  await $('[data-wz-preset="duration|1800"]').click();
  assert.match(await $('pre.code').textContent(), /duration: "00:30:00"/);
  await $('[data-action="wz-save"]').click();
  assert.deepEqual(await saved(), [{ type: 'house_rules/rule/save', rule: { ...KETTLE, duration: '00:30:00' }, previous_id: 'kettle' }]);
  // Not changed, its YAML is the one of the file, with its comments
  await page.evaluate(() => el.edit('kettle'));
  await $('[data-action="wz-yaml"]').click();
  await $('#hrp-yaml').waitFor();
  assert.equal(await $('#hrp-yaml').inputValue(), '# mine\nid: kettle\n');
  await page.close();
});

test('an update of House Rules leaves the page being filled in alone', { skip }, async () => {
  const { page, $ } = await open();
  await $('.hdr [data-action="new"]').click();
  await $('[data-wz-type="keep_on"]').click();
  await $('[data-wz-pick="entity_id"] input').pressSequentially('switch.ke');
  await page.evaluate(() => {
    el._data = { ...el._data, alerts: [{ id: 'x', type: 'leak_guard', name: 'Leak' }] };
    el._render();
  });
  assert.equal(await $('[data-wz-pick="entity_id"] input').inputValue(), 'switch.ke');
  await page.close();
});
