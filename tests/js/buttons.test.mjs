// ha-* charter: no filled button. Every button of the panel and the cards is an outline on a see-through face (18 %
// of the text colour at rest); the main or chosen one shows by an accent outline (or inset ring) and text, never a
// fill. The round frosted buttons of the panel's illustrated header are left out. Tiles have a 10 px radius.
// Reads the built files: node scripts/build-frontend.mjs first.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const built = (f) => readFileSync(new URL(`../../custom_components/house_rules/frontend/${f}`, import.meta.url), 'utf8');
const rules = (css) =>
  [...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}`;]*)\{([^{}]*)\}/g)].map(([, sel, body]) => [sel.trim(), body]);
const OUTLINE = /color-mix\(in srgb, var\(--primary-text-color, #212121\) 18%, transparent\)/;
const ACCENT = /color-mix\(in srgb, var\(--(?:primary-color|hr-red)\) 60%, transparent\)/;

for (const [file, classes] of [
  ['house-rules-panel.js', ['btn', 'chip', 'day']],
  ['house-rules-cards.js', ['btn', 'chip']],
]) {
  const all = rules(built(file));
  const re = new RegExp(`(?:^|\\s)[\\w-]*\\.(?:${classes.join('|')})(?![\\w-])[^\\s]*$`);
  const own = all.filter(([sel]) => sel.split(',').some((s) => re.test(s.trim())) && !/:hover|:focus/.test(sel));

  test(`${file}: no filled button, at rest or active`, () => {
    assert.ok(own.length);
    for (const [sel, body] of own) {
      const bg = body.match(/background(?:-color)?:\s*([^;]+)/);
      if (bg) assert.match(bg[1].trim(), /^(transparent|none)$/, `${sel} is filled: ${bg[1]}`);
    }
  });

  test(`${file}: the outline of reference at rest, an accent one when chosen or main`, () => {
    for (const cls of classes) {
      const rest = own.find(([sel]) => sel === `.${cls}`)?.[1] ?? '';
      assert.match(rest, OUTLINE, `.${cls}`);
      const on = own.filter(([sel]) => new RegExp(`^\\.${cls}\\.(on|primary|red)$`).test(sel));
      assert.ok(on.length || cls === 'btn', `.${cls} has an active look`);
      for (const [sel, body] of on) {
        assert.match(body, ACCENT, sel);
        assert.match(body, /color: color-mix\(in srgb, var\(--[\w-]+\) 40%, var\(--primary-text-color/, sel);
      }
    }
  });
}

test('tiles have a 10 px radius', () => {
  for (const [file, sels] of [
    ['house-rules-panel.js', ['.tile', '.rrow']],
    ['house-rules-cards.js', ['.tile', '.ring']],
  ]) {
    const all = rules(built(file));
    for (const sel of sels) {
      const radii = all.filter(([s]) => s === sel).map(([, b]) => b.match(/border-radius:\s*([^;]+)/)?.[1]).filter(Boolean);
      assert.ok(radii.length, `${file} ${sel}`);
      for (const r of radii) assert.equal(r.trim(), '10px', `${file} ${sel}`);
    }
  }
});
