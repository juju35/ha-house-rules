// The panel's illustrated header, one scene per tab, drawn from the panel's data: `hrpScene(tab, state)` gives the
// backdrop (as wide as the header, anchored to the right and the bottom) and the scene itself (320 × 88, on the right).
// Nothing in it is only decoration when it looks like a state: see each scene's notes.
import { HRP_RESULT_TONE, hrs } from "./helpers.js";
import { hrpDimRules, hrpDimScene } from "./dimming.js";
import { hrpShedRules } from "./power-tab.js";
import { HS_GROUND, HS_TONE, hsAt, hsBadge, hsCloud, hsDot, hsFade, hsGlow, hsHands, hsId, hsLine, hsMoon, hsPath, hsPerson, hsPlant, hsRect, hsReset, hsShadow, hsSign, hsSteam, hsTree, hsWindow } from "./scene-kit.js";

const HS_W = 2600;
const HS_H = 240;
const HS_FLOOR = HS_H - 10;

// ---------- backdrops ----------
function hsWall(top, bottom, pattern, skirting) {
  const [def, fill] = hsFade([[top], [bottom]], [HS_FLOOR - 108, HS_FLOOR]);
  const id = hsId();
  const tile = pattern ? `<defs><pattern id="${id}" width="${pattern[0]}" height="${pattern[1]}" patternUnits="userSpaceOnUse">${pattern[2]}</pattern></defs>${hsRect(0, 0, HS_W, HS_FLOOR, `url(#${id})`)}` : '';
  const skirt = skirting ? hsRect(0, HS_FLOOR - 5.6, HS_W, 0.8, '#000', 0, 'opacity=".12"') + hsRect(0, HS_FLOOR - 5, HS_W, 5, skirting) : '';
  return def + hsRect(0, 0, HS_W, HS_H, fill) + tile + skirt;
}
function hsFloor(colour, edge, planks) {
  let s = hsRect(0, HS_FLOOR, HS_W, 10, colour) + hsRect(0, HS_FLOOR, HS_W, 1.2, edge);
  if (planks) s += hsLine(Array.from({ length: Math.floor(HS_W / 46) }, (_, i) => `M${20 + i * 46} ${HS_FLOOR + 1}v9`).join(''), edge, 0.8, 'opacity=".6"');
  return s;
}
// Stars and clouds stay clear of the title: hidden when the header gets too narrow for them (styles, .hs-far / .hs-wide).
const hsStars = () => `<g class="hs-far" fill="#fff" opacity=".7">${Array.from({ length: 34 }, (_, i) => `<circle cx="${HS_W - 720 + ((i * 67) % 720)}" cy="${HS_FLOOR - 82 + ((i * 29) % 46)}" r="${i % 3 ? 0.7 : 1.1}"/>`).join('')}</g>`;
const hsClouds = () => hsCloud(HS_W - 694, HS_FLOOR - 54, 0.8, 'class="hs-far"') + hsCloud(HS_W - 1000, HS_FLOOR - 62, 0.6, 'class="hs-wide"');

const HS_BACK = {
  activity: (n) => hsWall(n ? '#2a2a3a' : '#f8f1e4', n ? '#1f2130' : '#efe3cd', [18, 80, hsRect(0, 0, 9, 80, '#fff', 0, `opacity="${n ? 0.025 : 0.32}"`)], n ? '#3b3c4f' : '#fffaf0') + hsFloor(n ? '#5a4030' : '#c8955f', n ? '#6f5140' : '#b07f4c', true),
  power: (n) => {
    const hill = (y, step, rise) => `M0 ${HS_FLOOR - y}${`q${step / 4} ${-rise} ${step / 2} ${-rise / 3}t${step / 2} ${rise / 3}`.repeat(Math.ceil(HS_W / step))}V${HS_FLOOR}H0Z`;
    return `${hsWall(n ? '#111d38' : '#a9d8f7', n ? '#2c4468' : '#e9f6fd')}${n ? hsStars() : hsClouds()}${hsPath(hill(12, 170, 16), n ? '#223d47' : '#b9dda0')}${hsPath(hill(4, 230, 13), n ? '#2a5140' : '#97cd75')}${hsFloor(n ? '#33543c' : '#6fae4c', n ? '#47704f' : '#8ac765')}`;
  },
  rules: (n) => hsWall(n ? '#1c2c33' : '#e6f2ef', n ? '#17242b' : '#cfe4df', [32, 16, `<path d="M0 .5H32M0 8.5H32M8 0V8M24 8V16" stroke="${n ? '#fff' : '#5d8f86'}" stroke-opacity="${n ? 0.045 : 0.13}" fill="none"/>`]) + hsFloor(n ? '#3f4a52' : '#a9b8bb', n ? '#52606a' : '#8fa1a5'),
  rooms: (n) => {
    const hedge = `M0 ${HS_FLOOR}${Array.from({ length: Math.ceil(HS_W / 22) }, (_, i) => `a11 ${7 + ((i * 5) % 4)} 0 0 1 22 0`).join('')}Z`;
    return `${hsWall(n ? '#1d1b3c' : '#d9d3f5', n ? '#46395f' : '#fbe9e4')}${n ? hsStars() : hsClouds()}${hsPath(hedge, n ? '#2b3f4d' : '#b7d5a5')}${hsFloor(n ? '#34513f' : '#86bf62', n ? '#48694f' : '#a2d57c')}`;
  },
  // Tonight's simulation: the dusk or the night over the garden
  presence: (n) => {
    const hill = (y, step, rise) => `M0 ${HS_FLOOR - y}${`q${step / 4} ${-rise} ${step / 2} ${-rise / 3}t${step / 2} ${rise / 3}`.repeat(Math.ceil(HS_W / step))}V${HS_FLOOR}H0Z`;
    return `${hsWall(n ? '#101a36' : '#cfdcf2', n ? '#3c4777' : '#fbc9a2')}${n ? hsStars() : hsClouds()}${hsPath(hill(9, 230, 9), n ? '#1d2b4d' : '#c9b7c6', 'opacity=".75"')}${hsPath(hill(4, 290, 7), n ? '#17233f' : '#a9b79b')}${hsFloor(n ? '#2c4438' : '#7fae6c', n ? '#3d5c4a' : '#9cc784')}`;
  },
  journal: (n) => {
    const dot = (x) => hsDot(x, x, 1.3, n ? '#fff' : '#5b8a5b', `opacity="${n ? 0.05 : 0.16}"`);
    return hsWall(n ? '#22302b' : '#dfeadd', n ? '#1a2622' : '#c8dac6', [24, 24, dot(6) + dot(18)], n ? '#33443d' : '#f4f8f2') + hsFloor(n ? '#4b382c' : '#b48457', n ? '#5f4838' : '#9b6e45', true);
  },
  suggestions: (n) => hsWall(n ? '#332c1d' : '#fff6d6', n ? '#272117' : '#fbe7ac', [28, 28, `<path d="M14 9v10M9 14h10" stroke="${n ? '#fff' : '#c99a1e'}" stroke-width="1.3" stroke-opacity="${n ? 0.05 : 0.2}" stroke-linecap="round"/>`], n ? '#453c29' : '#fffdf3') + hsFloor(n ? '#54402a' : '#d2a26a', n ? '#6a5237' : '#b98953', true),
  yaml: (n) => hsWall(n ? '#1a2338' : '#e3e9f8', n ? '#141b2c' : '#ccd6ee', [20, 20, `<path d="M20 0H0V20" stroke="${n ? '#8fb0ff' : '#5672b8'}" stroke-opacity="${n ? 0.09 : 0.14}" fill="none"/>`], n ? '#2a3654' : '#f5f7fd') + hsFloor(n ? '#3b4256' : '#a7afc3', n ? '#4d566e' : '#8d97af'),
  settings: (n) => hsWall(n ? '#30272b' : '#f6e6df', n ? '#241d21' : '#ebd1c6', [40, 80, hsRect(0, 0, 1, 80, n ? '#fff' : '#a86a55', 0, `opacity="${n ? 0.05 : 0.18}"`) + hsRect(1, 0, 1, 80, '#fff', 0, `opacity="${n ? 0.02 : 0.5}"`)]) + hsFloor(n ? '#454049' : '#a59b9f', n ? '#5a545f' : '#8b8186'),
};

// ---------- what the scenes read ----------
const HS_SIGN_FAMILIES = ['lock', 'bell', 'appliance', 'plug', 'robot', 'shutter', 'remote'];
const HS_BRIGHT = { amber: ['#c77700', '#fbbf4b'], red: ['#dc2626', '#ff7b7b'], green: ['#15803d', '#5fd38a'], blue: ['#2563eb', '#7fb0ff'], grey: ['#8b95a3', '#9aa3b1'] };
const hsInk = (tone, n) => (HS_BRIGHT[tone] || HS_BRIGHT.grey)[n ? 1 : 0];
/** The family (plug, lamp, robot…) of a rule type. */
export const hrpFamilyOf = (type) => Object.entries(hrs().families).find(([, types]) => types.includes(type))?.[0] || 'plug';
const hsTones = (rules) => Object.fromEntries(Object.keys(hrs().families).map((f) => [f, hrs().familyTone(rules, f)]));

// ---------- Activity: the living room and the kitchen sink, now ----------
// The lamp is lit while a light rule acts (red in alert), the ring over the kettle is the next auto-off timer, the
// robot leaves its dock while it cleans, the pipe leaks during a leak alert; the sign on the wall is any other family
// in alert (it blinks), else one at work.
function hsActivity({ d, n, now }) {
  const tones = hsTones(d.rules || []);
  const lamp = tones.lamp === 'red' ? '#ff6b5e' : tones.lamp === 'amber' || d.presence?.length ? '#ffc34d' : '';
  let s = hsWindow(8, 10, 42, 36, n);
  if (lamp) {
    const [def, light] = hsFade([[lamp, 0.55], [lamp, 0.04]]);
    s += `<g class="${tones.lamp === 'red' ? 'hr-blink' : ''}">${hsGlow(76, 24, 34, lamp, 0.75)}${def}${hsPath('M66 31L52 86H102L86 31Z', light)}</g>`;
  }
  const metal = n ? '#a7adb9' : '#7b6a58';
  s += hsShadow(76, 9) + hsLine('M76 31V84', metal, 2) + hsRect(69, 83.5, 14, 2.5, metal, 1) + hsPath('M70 15H82L88 31H64Z', lamp || (n ? '#6d7080' : '#e6ddcf')) + hsPath('M70 15H75L71 31H64Z', '#fff', 'opacity=".28"');
  // The picture and the sofa
  s += hsRect(108, 14, 30, 20, n ? '#8a6a48' : '#a9794a', 1) + hsRect(110, 16, 26, 16, n ? '#2d3f55' : '#dcebf4') + hsPath('M110 32l8 -9 6 6 4 -4 8 7Z', n ? '#4c7a6a' : '#7fb59a') + hsDot(130, 20.5, 2.2, n ? '#f1ecd2' : '#ffc93a');
  const [sofa, seat, arm, seam] = n ? ['#3b6673', '#4b8090', '#457583', '#2f5561'] : ['#5a9aa8', '#76b6c4', '#69aab8', '#478593'];
  s += hsShadow(122, 31) + hsRect(94, 54, 56, 24, sofa, 6) + hsLine('M122 56V68', seam, 1) + hsRect(92, 62, 9, 20, arm, 4) + hsRect(143, 62, 9, 20, arm, 4) + hsRect(100, 67, 44, 12, seat, 3) + hsLine('M122 68v10', sofa, 1) + hsRect(96, 82, 3, 4, '#5b4230') + hsRect(145, 82, 3, 4, '#5b4230') + hsAt(108, 60, hsRect(-6, -6, 12, 12, n ? '#c98a3c' : '#f0b25a', 3, 'transform="rotate(12)"'));
  // The console, its kettle and the next timer
  const wood = n ? '#80583a' : '#a8744a';
  s += hsShadow(180, 17) + hsRect(163, 64, 34, 3, wood, 1) + hsLine('M166 67V86M194 67V86', wood, 2) + hsRect(166, 74, 28, 2, n ? '#6d4a30' : '#93633d') + hsPath('M173 63.5l1.5 -12h9l1.5 12Z', n ? '#c7ced8' : '#eef2f6', 'stroke="#8793a3" stroke-width=".9"') + hsLine('M185 54q5 1 1.5 7', '#5a6473', 1.8) + hsLine('M174.5 54l-3.5 -2', '#8793a3', 1.6) + hsRect(177, 49.5, 4, 2, '#5a6473', 1);
  const timer = d.timers?.[0];
  if (timer) {
    const left = Math.min(1, Math.max(0.02, (timer.ends - now.getTime() / 1000) / (timer.total || 1)));
    s += hsSteam('M176 46q-2 -3 0 -5M181 46q2 -3 0 -6', n) + hsDot(180, 26, 9.5, n ? '#1f2130' : '#fff') + hsDot(180, 26, 8, 'none', `stroke="${n ? '#4a4d63' : '#e6e0d2'}" stroke-width="2.6"`) + `<circle cx="180" cy="26" r="8" fill="none" stroke="${HS_TONE.amber}" stroke-width="2.6" stroke-linecap="round" pathLength="100" stroke-dasharray="${(left * 100).toFixed(1)} 100" transform="rotate(-90 180 26)"/>` + hsLine('M180 21.5V26l3 2', n ? '#fff' : '#4a3b28', 1.4);
  }
  // The robot vacuum, once a rule follows it
  const cleaning = tones.robot === 'amber';
  if (tones.robot) {
    const robot = hsShadow(0, 15, 0) + hsPath('M-15 -3q0 -5 5 -5.5h20q5 .5 5 5.5q0 2 -3 2h-24q-3 0 -3 -2Z', n ? '#d5dbe5' : '#fff', 'stroke="#7d8898"') + hsRect(-5, -11.6, 10, 3.4, n ? '#aeb8c8' : '#dfe5ec', 1.5, 'stroke="#7d8898" stroke-width=".8"') + hsRect(-15, -4.6, 30, 1.4, '#7d8898') + hsDot(9, -6.4, 1.4, HS_TONE[tones.robot]);
    s += cleaning ? `<g class="hr-roll">${hsLine('M206 84.5H220', n ? '#7fb6ff' : '#8fbcf5', 1.6, 'stroke-dasharray="3 3"')}${hsAt(237, 86, robot)}</g>` : hsRect(224, 70, 20, 16, n ? '#4a5266' : '#cfd6df', 3) + hsAt(234, 86, robot);
  }
  const sign = HS_SIGN_FAMILIES.find((f) => tones[f] === 'red') || (d.cycles?.length ? 'appliance' : HS_SIGN_FAMILIES.find((f) => f !== 'robot' && f !== 'plug' && ['amber', 'blue'].includes(tones[f])));
  if (sign) {
    const tone = tones[sign] === 'red' ? 'red' : tones[sign] === 'blue' ? 'blue' : 'amber';
    s += `<g class="${tone === 'red' ? 'hr-blink' : ''}">${tone === 'red' ? hsGlow(228, 32, 22, HS_TONE.red, 0.6) : ''}${hsDot(228, 32, 11, n ? '#1f2130' : '#fff', `stroke="${HS_TONE[tone]}" stroke-width="1.8"`)}${hsSign(sign, hsInk(tone, n), 228, 32, 1.05)}</g>`;
  }
  // The sink
  const leak = tones.drop === 'red';
  const [door, line, top] = n ? ['#46566b', '#36455a', '#a9adb8'] : ['#cfdfe6', '#aac0ca', '#8d99a6'];
  s += hsRect(262, 8, 50, 18, door, 2) + hsLine('M287 8V26', line, 1) + hsDot(284, 21, 1, '#74808f') + hsDot(290, 21, 1, '#74808f') + hsShadow(287, 29) + hsRect(260, 52, 54, 34, door, 1.5) + hsRect(257, 49, 60, 4, top, 1) + hsLine('M282 49V39q0 -4 4 -4t4 4v2', n ? '#d9dee7' : '#7d8998', 2.2) + hsRect(289, 56, 22, 28, 'none', 1, `stroke="${line}"`);
  if (leak) s += hsRect(263, 56, 23, 28, n ? '#1b2432' : '#50606e', 1) + hsLine('M270 56v6q0 3 4 3t4 3v4', n ? '#8b97a8' : '#c1cbd5', 2.4) + hsPath('M286 56l9 3v28l-9 -3Z', n ? '#5a6c84' : '#b9ced7') + hsGlow(275, 74, 20, HS_TONE.red, 0.75) + hsPath('M278 71s3 3.6 3 6a3 3 0 0 1 -6 0c0 -2.4 3 -6 3 -6Z', '#5db4ff', 'class="hr-drip"') + hsPath('M262 86q2 -3 13 -3t16 3Z', '#5db4ff') + `<g class="hr-blink">${hsBadge(309, 40, HS_TONE.red, 'bang', 7)}</g>`;
  else s += hsRect(263, 56, 22, 28, 'none', 1, `stroke="${line}"`) + hsDot(282, 68, 1.1, '#74808f') + hsDot(292, 68, 1.1, '#74808f');
  return s;
}

// ---------- Load shedding: from the grid to the loads ----------
// The gauge is the power drawn against the limit (the red end) of the rule with the least margin; up to three of its
// loads, in priority order (those shed first when there are more), with a pause while shed and a check while served.
const HS_LOADS = [
  [/ev[_ ]?|wallbox|charger|borne|car\b|voiture|vehicle/, 'charger'],
  [/dry|wash|dish|linge|vaisselle|machine|oven|four\b/, 'drum'],
  [/water|boiler|heater|ballon|chauffe|cumulus|tank/, 'tank'],
  [/climate|radiat|heat|chauff|towel|clim|pump|pac\b/, 'radiator'],
];
export function hrpLoadKind(entity, name = '') {
  const text = `${entity} ${name}`.toLowerCase();
  if (entity.startsWith('climate.')) return 'radiator';
  return HS_LOADS.find(([re]) => re.test(text))?.[1] || 'plug';
}
const HS_LOAD_TOP = { tank: 29, drum: 48, charger: 42, radiator: 50, plug: 47 };
function hsLoad(kind, x, shed, n) {
  const post = n ? '#a9b6cb' : '#5e6f86';
  const face = n ? '#cfd6e1' : '#fff';
  const edge = 'stroke="#8a97a8" stroke-width="1.2"';
  const led = shed ? HS_TONE.grey : HS_TONE.green;
  const draw = {
    tank: () => hsShadow(0, 11) + hsRect(-10, 34, 20, 46, face, 7, edge) + hsRect(-7.5, 37, 3.5, 38, n ? '#e6ebf3' : '#eef2f7', 1.7) + hsRect(-3, 62, 7, 9, n ? '#4a5870' : '#dfe5ec', 1.5) + hsDot(0.5, 66.5, 1.6, led) + hsLine('M-5 80v5M5 80v5', post, 2),
    drum: () => hsShadow(0, 14) + hsRect(-13, 54, 26, 32, face, 2.5, edge) + hsLine('M-13 61H13', '#8a97a8', 1) + hsDot(0, 73, 8.5, n ? '#33415c' : '#dbe7f1', 'stroke="#8a97a8" stroke-width="1.5"') + hsPath('M-7 75q3.5 -4 7 -1t7 -1q-1 7 -7 7t-7 -5Z', n ? '#c98a3c' : '#f0b25a') + hsDot(9, 57.5, 1.2, led),
    charger: () => hsShadow(0, 8) + hsRect(-6, 48, 12, 38, n ? '#46566f' : '#3d4d63', 3) + hsRect(-3.5, 51.5, 7, 7, '#0f1a2b', 1) + hsPath('M.6 52l-2.4 3.5h1.8l-.8 2.7 2.6 -3.7h-1.8Z', led) + hsLine('M6 66q5 4 1 9t-3 5', n ? '#8fa0b8' : '#1c2a3f', 1.4),
    radiator: () => hsShadow(0, 13) + [-11, -5.5, 0, 5.5].map((k) => hsRect(k, 56, 5, 25, face, 2, 'stroke="#8a97a8" stroke-width=".9"')).join('') + hsLine('M-9 81v4M9 81v4', post, 2) + hsDot(8, 60, 1.3, led),
    plug: () => hsShadow(0, 11) + hsRect(-10, 54, 20, 24, face, 4, edge) + hsDot(0, 65, 6.5, 'none', 'stroke="#8a97a8"') + hsDot(-2.4, 65, 1.2, '#5a6473') + hsDot(2.4, 65, 1.2, '#5a6473') + hsDot(0, 74.5, 1.3, led) + hsLine('M0 78v7', post, 2),
  };
  return hsAt(x, 0, draw[kind]() + hsBadge(0, HS_LOAD_TOP[kind], shed ? HS_TONE.amber : HS_TONE.green, shed ? 'pause' : 'check', 6.5));
}
function hsPower({ d, n, name }) {
  const rules = hrpShedRules(d);
  const left = (r) => r.attributes.margin ?? Number.POSITIVE_INFINITY;
  const dimmed = rules.length ? null : hrpDimRules(d)[0];
  const a = dimmed ? hrpDimScene(dimmed) : [...rules].sort((x, y) => left(x) - left(y))[0]?.attributes || {};
  const max = Number(a.max_power) || 0;
  const known = a.power != null && max > 0;
  const margin = a.margin ?? (known ? max - a.power : null);
  const tone = !known ? 'grey' : margin < 0 ? 'red' : margin < max * 0.2 ? 'amber' : 'green';
  const colour = HS_TONE[tone];
  const steel = n ? '#a9b6cb' : '#5e6f86';
  let s = n ? hsMoon(128, 14) : hsGlow(128, 15, 20, '#ffdf70', 0.8) + hsDot(128, 15, 6.5, '#ffc02e');
  // The pylon, and the power coming in
  s += hsShadow(24, 14) + hsLine('M14 86L21 30L24 8L27 30L34 86M15.5 74L32 60M32.5 74L16 60M17 60L30.5 46M31 60L17.5 46M19 46L28 34M29 46L20 34M8 22H40M10 34H38M24 8L8 22M24 8L40 22', steel) + [[8, 22], [40, 22], [10, 34], [38, 34]].map(([x, y]) => hsRect(x - 1, y, 2, 4, n ? '#dfe7f3' : '#3c4d64', 1)).join('') + hsLine('M40 26Q62 44 84 40M38 38Q60 54 84 48', steel, 1.3) + (known ? hsLine('M40 26Q62 44 84 40', colour, 2, 'stroke-dasharray="3 9" class="hr-flow"') : '');
  // The house and its meter
  const wall = n ? '#7f8797' : '#fbf4e8';
  s += hsShadow(112, 32) + hsRect(84, 42, 54, 44, wall) + hsRect(84, 42, 8, 44, '#000', 0, 'opacity=".07"') + hsPath('M78 44L111 18L144 44L140 47L111 24L82 47Z', n ? '#7a4335' : '#c9603f') + hsPath('M84 44.5L111 24L138 44.5Z', wall) + hsDot(111, 36, 3.6, n ? '#ffd36b' : '#8fc6ea', 'stroke="#fff" stroke-width="1.2"') + hsRect(90, 52, 13, 13, n ? '#ffd36b' : '#8fc6ea', 1, 'stroke="#fff" stroke-width="1.5"') + hsLine('M96.5 52v13M90 58.5h13', '#fff', 1) + hsRect(108, 62, 12, 24, n ? '#5c3a2a' : '#9a6240', 1) + hsDot(117, 75, 1, '#ffd36b') + hsRect(124, 54, 10, 14, n ? '#cfe08a' : '#c6d94f', 1.5, 'stroke="#7f8f2c" stroke-width=".8"') + hsRect(125.8, 57, 6.4, 4, '#2b3a1c', 0.6) + hsDot(129, 65, 1.1, colour);
  // The gauge: the limit at nine tenths of the dial
  const arc = (from, to, c) => `<path d="M158 62A26 26 0 0 1 210 62" fill="none" stroke="${c}" stroke-width="6" pathLength="100" stroke-dasharray="${((to - from) * 100).toFixed(1)} 200" stroke-dashoffset="${(-from * 100).toFixed(1)}"/>`;
  // The power in the unit of the limit (0.9 of 9 kVA), as on the power margin card
  const [limit, unit = ''] = max ? hrs().power(max, a.unit || 'W').split(' ') : [''];
  const value = !known ? '—' : max >= 1000 ? String(Number((a.power / 1000).toFixed(1))) : String(Math.round(a.power));
  s += hsPath('M150 68V62a34 34 0 0 1 68 0V68q0 4 -4 4h-60q-4 0 -4 -4Z', n ? '#182339' : '#fff', 'stroke="#0b1a2e" stroke-opacity=".12"') + hsRect(181, 72, 6, 14, steel) + hsRect(174, 84, 20, 2, steel, 1) + arc(0, 1, n ? '#34425e' : '#e3e8ef') + arc(0.9, 1, HS_TONE.red) + (known && a.power > 0 ? arc(0, Math.min(1, (a.power / max) * 0.9), colour) : '') + hsLine('M203.9 55.5L213.5 52.4', n ? '#fff' : '#7f1d1d', 1.6);
  s += `<text x="184" y="59" text-anchor="middle" font-size="${value.length > 3 ? 12.5 : 15}" font-weight="700" fill="${n ? '#fff' : '#1c2a3f'}">${hrs().esc(value)}</text><text x="184" y="68.5" text-anchor="middle" font-size="7.5" font-weight="600" fill="${n ? '#b9c5d9' : '#55637a'}">${hrs().esc(limit ? `${unit} / ${limit}` : '')}</text>`;
  // The loads on their cable
  const shed = new Set(a.shed || []);
  const all = a.loads || [];
  const keep = all.length > 3 ? new Set([...all.filter((e) => shed.has(e)), ...all.filter((e) => !shed.has(e))].slice(0, 3)) : null;
  const loads = keep ? all.filter((e) => keep.has(e)) : all;
  const spots = [241, 276, 306].slice(0, loads.length);
  if (spots.length) {
    s += hsLine(`M218 80H${spots[spots.length - 1]}`, n ? '#53637f' : '#7c8ba0', 2);
    if (loads.some((e) => !shed.has(e))) s += hsLine(`M218 80H${spots[spots.length - 1]}`, HS_TONE.green, 2, 'stroke-dasharray="3 9" class="hr-flow"');
  }
  loads.forEach((e, i) => {
    s += hsLoad(hrpLoadKind(e, name(e)), spots[i], shed.has(e), n);
  });
  return s;
}

// ---------- Rules: the board of the house ----------
// One module per family: its lever up while one of its rules is enabled, its light in the tone of the worst state;
// a family without a rule is a blank module. The master switch off puts every lever down.
function hsRules({ d, n }) {
  const rules = d.rules || [];
  const tones = hsTones(rules);
  let s = [40, 60, 262, 282].map((x) => hsRect(x - 2, 0, 4, 12, n ? '#8794a0' : '#b9c5c9') + hsRect(x - 3, 7, 6, 2, n ? '#6c7985' : '#94a4aa')).join('');
  s += hsRect(8, 10, 304, 69, '#0b1a2e', 6, 'opacity=".18"') + hsRect(8, 8, 304, 69, n ? '#3a4652' : '#f7fafb', 6, `stroke="${n ? '#5a6978' : '#b4c2c8'}" stroke-width="1.2"`) + hsRect(13, 13, 294, 59, n ? '#242e38' : '#dfe8ea', 3) + hsRect(13, 38, 294, 7, n ? '#6d7a87' : '#b3bfc6') + hsRect(13, 40.5, 294, 1.2, '#000', 0, 'opacity=".15"');
  Object.entries(hrs().families).forEach(([family, types], i) => {
    const x = 17 + i * 32.2;
    const m = x + 14.5;
    const face = hsRect(x, 16, 29, 53, n ? '#4a5764' : '#fff', 2.5, `stroke="${n ? '#66758a' : '#b9c6cc'}" stroke-width=".9"`);
    const tone = tones[family];
    if (tone === null) {
      s += `<g opacity=".55">${face}${hsLine(`M${m - 7} 30h14M${m - 7} 55h14`, n ? '#66758a' : '#c4d0d5', 1.4)}</g>`;
      return;
    }
    const on = d.master !== false && rules.some((r) => types.includes(r.type) && r.state !== 'disabled' && r.state !== 'snoozed');
    const colour = on ? HS_TONE[tone] : HS_TONE.grey;
    const alert = on && tone === 'red';
    s += face + (alert ? hsGlow(m, 25, 17, HS_TONE.red, 0.7) : '') + hsSign(family, hsInk(on ? tone : 'grey', n), m, 26, 1.12) + hsRect(m - 6, 37, 12, 20, n ? '#1c252e' : '#46555f', 2);
    s += on ? hsRect(m - 4.5, 38.5, 9, 8.5, '#fff', 1.5) + hsRect(m - 4.5, 45, 9, 2, '#c4ced6', 1) + hsRect(m - 3, 50, 6, 3.6, colour, 0.8) : hsRect(m - 4.5, 47, 9, 8.5, '#b9c3cc', 1.5) + hsRect(m - 4.5, 47, 9, 2, '#dde4ea', 1);
    s += hsDot(m, 63, 2.2, on ? colour : n ? '#6b7785' : '#b5bfc7', alert ? 'class="hr-blink"' : '') + (on ? hsGlow(m, 63, 6, colour, 0.55) : '');
  });
  return s + hsRect(152, 77, 16, 9, n ? '#8794a0' : '#b9c5c9') + hsRect(150, 79, 20, 2, n ? '#6c7985' : '#94a4aa');
}

// ---------- Rooms: the house cut open ----------
// Six rooms, given to the configured ones by their name (the others take what is left, those with something on first):
// lit while one of their lights is on, someone while their presence sensor sees one, the shutter as their cover, z's
// during a nap.
/** The configured room shown in each of the six cells: { bed: name | undefined, … }. */
export function hrpRoomCells(rooms, busy = () => false) {
  const left = Object.keys(rooms || {}).sort((a, b) => Number(busy(b)) - Number(busy(a)));
  const cells = {};
  for (const [cell, re] of hrs().roomKinds) {
    const i = left.findIndex((name) => re.test(`${name} ${rooms[name]?.area || ''}`));
    if (i >= 0) cells[cell] = left.splice(i, 1)[0];
  }
  for (const [cell] of hrs().roomKinds) if (!cells[cell] && left.length) cells[cell] = left.shift();
  return cells;
}
/** What the scene reads in Home Assistant's states, as one text: the header is drawn again when it changes. */
export const hrpRoomStates = (rooms, states) =>
  Object.values(rooms || {})
    .flatMap((r) => ['light', 'lights', 'presence', 'cover', 'covers'].flatMap((k) => [].concat(r?.[k] || [])))
    .map((e) => states[e]?.state)
    .join();
function hsRooms({ d, n, states }) {
  const rooms = d.rooms || {};
  const list = (room, ...keys) => keys.flatMap((k) => [].concat(room?.[k] || []));
  const isOn = (e) => states[e]?.state === 'on';
  const present = (name) => list(rooms[name], 'presence').some(isOn) || (d.presence || []).some((p) => p.room === name && p.present);
  const lights = (name) => list(rooms[name], 'light', 'lights').some(isOn) || (d.presence || []).some((p) => p.room === name);
  const cells = hrpRoomCells(rooms, (name) => lights(name) || present(name));
  const lit = Object.fromEntries(hrs().roomKinds.map(([c]) => [c, Boolean(cells[c]) && lights(cells[c])]));
  const seen = (c) => Boolean(cells[c]) && present(cells[c]);
  const nap = (c) => (d.conditions?.napping || []).includes(cells[c]);
  const covers = (c) => list(rooms[cells[c]], 'cover', 'covers');
  const shut = (c) => covers(c).length > 0 && covers(c).every((e) => states[e]?.state === 'closed');
  const trim = n ? '#d3cbd8' : '#fff';
  const dim = n ? '#2b2f45' : '#aeb7cc';
  let s = hsTree(22, 1.15, n) + hsTree(302, 1, n) + hsShadow(162, 116) + hsPath('M46 24L150 3H174L278 24Z', n ? '#6a4058' : '#b35d6c') + hsLine('M46 24L150 3H174L278 24', n ? '#875670' : '#cf7d8a', 2) + hsRect(232, 2, 11, 16, n ? '#8a6a70' : '#c98b86') + hsRect(230, 1, 15, 3, n ? '#a5868b' : '#e0a9a3', 1) + hsRect(54, 23, 216, 63, trim);
  const cell = (key, x, y, w, h, colour, k) => {
    const on = lit[key];
    let r = hsRect(x, y, w, h, on ? colour : dim) + hsRect(x, y + h - 2, w, 2, on ? '#b98a5a' : n ? '#3d4058' : '#8d95ab');
    if (on) {
      const [def, light] = hsFade([['#ffd978', 0.85], ['#ffd978', 0.05]]);
      r += def + hsPath(`M${k - 3} ${y + 5}L${k - 15} ${y + h - 2}H${k + 15}L${k + 3} ${y + 5}Z`, light);
    }
    return r + hsLine(`M${k} ${y}v4`, '#6b7280', 1) + hsPath(`M${k - 4} ${y + 7}l2 -3.5h4l2 3.5Z`, on ? '#ffb020' : '#7b8296') + (on ? hsDot(k, y + 7.5, 1.8, '#fff6d8') : '');
  };
  const pane = (x, y, w, h, closed) => hsRect(x, y, w, h, n ? '#22335a' : '#cfe6f7', 1, `stroke="${trim}" stroke-width="1.6"`) + (closed ? Array.from({ length: Math.floor((h - 1) / 3) }, (_, i) => hsRect(x + 1, y + 1 + i * 3.1, w - 2, 2.4, n ? '#7e87a6' : '#e8ecf5', 0.5, 'stroke="#9aa3bb" stroke-width=".3"')).join('') : hsLine(`M${x + w / 2} ${y}v${h}`, trim, 1));
  // Upstairs: a bedroom, a bathroom, an office
  s += cell('bed', 57, 26, 72, 27, '#e9e6f8', 94) + cell('bath', 132, 26, 54, 27, '#e3f1f5', 162) + cell('office', 189, 26, 78, 27, '#e8f0e6', 230);
  s += hsRect(63, 41, 30, 9, n ? '#5868a0' : '#7f93d6', 2) + hsRect(62, 37, 3, 14, '#7a5a42', 1) + hsRect(65, 38.5, 9, 4, '#fff', 2) + pane(106, 29, 18, 17, shut('bed'));
  if (nap('bed')) s += hsDot(71, 38, 2.6, '#e8b48c') + `<g fill="${n || !lit.bed ? '#dfe5ff' : '#3949a3'}" font-weight="700"><text x="79" y="37" font-size="7" class="hr-steam">z</text><text x="85" y="33.5" font-size="5.5">z</text></g>`;
  else if (seen('bed')) s += hsPerson(99, 51.5, 0.78, '#8b6fd1');
  s += hsRect(138, 44, 24, 7, '#fff', 3, 'stroke="#9fb0c0" stroke-width=".8"') + hsLine('M140 44v-5h3', '#7d8998', 1.3) + pane(171, 31, 10, 12, shut('bath')) + (seen('bath') ? hsPerson(168, 51.5, 0.74, '#2f9e8f') : '');
  s += hsRect(196, 43, 26, 2, '#8a6a48') + hsLine('M198 45v6M220 45v6', '#8a6a48', 1.4) + hsRect(203, 34, 13, 8, lit.office ? '#39435c' : '#4a5470', 1) + hsRect(208.5, 42, 2, 1.5, '#39435c') + pane(244, 29, 17, 16, shut('office')) + (seen('office') ? hsPerson(230, 51.5, 0.78, '#3b82f6') : '');
  // Downstairs: a kitchen, the hallway, a living room
  s += cell('kitchen', 57, 56, 64, 30, '#fdf0d5', 92) + cell('hall', 124, 56, 46, 30, '#fbe6d8', 150) + cell('living', 173, 56, 94, 30, '#f6ead9', 217);
  const dark = (key, day, night) => (n && !lit[key] ? night : day);
  s += hsRect(60, 73, 24, 11, dark('kitchen', '#8fb3a8', '#46506e'), 1) + hsRect(59, 71.5, 26, 2, '#6f7a80') + hsLine('M66 71.5v-3h5v3', '#8a97a8', 1.3) + hsRect(108, 62, 10, 22, dark('kitchen', '#e9eef2', '#565f7b'), 1.5, 'stroke="#8a97a8" stroke-width=".8"') + hsLine('M108 70h10', '#8a97a8', 0.8) + (seen('kitchen') ? hsPerson(96, 84.5, 0.82, '#e0813a') : '');
  s += hsRect(127, 62, 12, 22, dark('hall', '#b56a48', '#5c4a4a'), 1) + hsDot(136.5, 73.5, 1, '#ffd36b') + (seen('hall') ? hsPerson(155, 84.5, 0.82, '#3B82F6') + hsLine('M143 66a5 5 0 0 1 5 -4M141 62.5a9 9 0 0 1 7 -5', HS_TONE.amber, 1.2) : '');
  s += hsRect(180, 71, 30, 9, dark('living', '#6aa4b2', '#3f4c68'), 3) + hsRect(178, 75, 34, 8, dark('living', '#7cb6c4', '#4a5876'), 3) + hsRect(230, 70, 26, 14, dark('living', '#a8794f', '#4d4456'), 1) + hsRect(233, 58, 20, 11, '#263248', 1) + (lit.living ? hsRect(234, 59, 18, 9, '#7fc4ff', 0.5) : '') + (seen('living') ? hsPerson(196, 83, 0.62, '#ef7f5a') : '');
  return s + hsRect(54, 53, 216, 3, trim);
}

// ---------- Journal: the open register ----------
// Its lines are the last seven entries, the latest first, each with the dot of its result; the clock is on time.
function hsJournal({ d, n, now }) {
  const [wood, edge] = n ? ['#7a5236', '#5f3f29'] : ['#a56f43', '#87572f'];
  const ticks = Array.from({ length: 12 }, (_, i) => `<rect x="29.5" y="15.5" width="1" height="${i % 3 ? 1.6 : 3}" fill="#4a3b28" transform="rotate(${i * 30} 30 28)"/>`).join('');
  let s = hsDot(30, 28, 17, n ? '#8a6a48' : '#8b5e3c') + hsDot(30, 28, 14, n ? '#e6e2d6' : '#fffdf6') + ticks + hsHands(30, 28, 7, 10.5, '#2c2318', now);
  s += hsRect(252, 26, 58, 3, wood, 1) + [[256, 14, 5, '#c65b4b'], [262, 11, 4, '#4b7fb5'], [267, 15, 6, '#d9a441'], [274, 12, 4, '#5a8f6b'], [279, 13, 5, '#7d6bb0']].map(([x, y, w, c]) => hsRect(x, y, w, 26 - y, c, 0.6) + hsRect(x, y + 3, w, 1.2, '#fff', 0, 'opacity=".5"')).join('') + hsPlant(298, 26, 0.52, n);
  s += hsShadow(166, 92) + hsRect(72, 66, 188, 5, wood, 1.5) + hsRect(72, 69.5, 188, 1.5, edge) + hsRect(80, 71, 5, 15, edge) + hsRect(247, 71, 5, 15, edge) + hsRect(196, 71, 46, 12, wood, 1) + hsRect(214, 75.5, 10, 2, '#e2c08a', 1);
  const [def, light] = hsFade([['#ffdf8a', n ? 0.6 : 0.45], ['#ffdf8a', 0.03]]);
  const arm = n ? '#c7ced8' : '#3d5a4c';
  s += def + hsPath('M221 31L108 66H206L231 37Z', light) + hsRect(236, 63.5, 16, 2.5, arm, 1) + hsLine('M245 63L250 44L234 31', arm, 2.2) + hsDot(250, 44, 2, n ? '#9aa5b3' : '#2a4236') + hsPath('M220 32l12 -10 7 9 -6 8Z', n ? '#d2a24a' : '#3f7a5f');
  s += hsPath('M98 64L104 18Q128 11 150 18Q172 11 196 18L202 64Q174 58 150 65Q126 58 98 64Z', n ? '#5e3b33' : '#7c3f35') + hsPath('M102 61L107.5 17Q130 10.5 150 18V62.5Q126 55.5 102 61Z', n ? '#e9e2d0' : '#fffdf5') + hsPath('M198 61L192.5 17Q170 10.5 150 18V62.5Q174 55.5 198 61Z', n ? '#ddd5c1' : '#f8f3e4') + hsLine('M150 18V62.5', '#b9ab8c', 1.2);
  const last = (d.journal || []).slice(-7).reverse();
  if (!last.length) s += hsLine('M112 24h30M158 24h30M112 31h30M158 31h30M112 38h30M158 38h30M112 45h30M158 45h30', '#d8ccb0', 1);
  if (last.length > 1) s += hsLine(`M112.5 22V${22 + (Math.min(4, last.length) - 1) * 8.5}`, '#d8ccb0', 1);
  if (last.length > 5) s += hsLine(`M158.5 22V${22 + (last.length - 5) * 8.5}`, '#d8ccb0', 1);
  const long = (text, min) => Math.min(24, Math.max(min, String(text || '').length)).toFixed(0);
  last.forEach((e, i) => {
    const x = i < 4 ? 112.5 : 158.5;
    const y = 22 + (i % 4) * 8.5;
    s += hsDot(x, y, 2.4, HS_TONE[HRP_RESULT_TONE[e.result] || 'grey']) + hsLine(`M${x + 6} ${y - 0.8}h${long(e.name, 10)}`, '#4a4438', 1.7) + hsLine(`M${x + 6} ${y + 2.4}h${long(e.detail, 6)}`, '#b3a890', 1.2);
  });
  s += hsAt(180, 58, hsPath('M0 0l3 -5 18 -15 4 4.5 -18 15Z', n ? '#3b6ea8' : '#2f5f96') + hsPath('M0 0l3 -5 4 4.5Z', '#e8c9a0') + hsLine('M17.5 -17.5l4 4.5', '#fff', 1.2)) + hsPath('M138 62v9l3 -2.5 3 2.5v-8', HS_TONE.red);
  return s + hsRect(80, 56, 12, 10, n ? '#c2cbd6' : '#fff', 2, 'stroke="#8a97a8" stroke-width=".9"') + hsLine('M80 58.5q-5 0 -4 3t4 2.5', n ? '#c2cbd6' : '#8a97a8') + hsSteam('M84 53q-2 -3 0 -5M88 53q2 -3 0 -5', n) + hsPlant(44, 86, 1.05, n);
}

// ---------- Suggestions: the cork board ----------
// A card per suggestion (four at most), with the sign of its family; the bulb is lit while there is one.
const HS_CARDS = [
  [44, 34, -4, '#fff7b8', '#e5484d', '#b45309'],
  [92, 36, 3, '#d3ecff', '#2f7fd1', '#1d5fae'],
  [140, 34, -2, '#dcf5d6', '#e5484d', '#2f7d32'],
  [188, 36, 4, '#ffdfd3', '#7b54c4', '#b4452a'],
];
function hsSuggestions({ d, n }) {
  const list = (d.suggestions || []).slice(0, 4);
  let s = hsRect(15, 7.5, 206, 60, '#0b1a2e', 3, 'opacity=".16"') + hsRect(14, 5, 206, 60, n ? '#7a5638' : '#a9744a', 3) + hsRect(18, 9, 198, 52, n ? '#a57c50' : '#dcae78', 1.5);
  s += `<g opacity=".5">${Array.from({ length: 44 }, (_, i) => hsDot(20 + ((i * 53) % 194), 11 + ((i * 23) % 48), 0.8, i % 2 ? '#8a5f36' : '#f0cfa0')).join('')}</g>`;
  list.forEach((sg, i) => {
    const [x, y, turn, paper, pin, ink] = HS_CARDS[i];
    s += `<g transform="translate(${x} ${y}) rotate(${turn})">${hsRect(-18, -16.2, 38, 40, '#000', 1.5, 'opacity=".18"')}${hsRect(-19, -18, 38, 40, paper, 1.5)}${hsSign(hrpFamilyOf(sg.type), ink, -7, -4, 1.25)}${hsLine('M4 -8h10M4 -3.5h8M4 1h10', '#5b5342', 1.4, 'opacity=".55"')}${hsRect(-14, 9.5, 17, 7.5, '#fff', 3.7, `stroke="${ink}"`)}${hsLine('M-10 13.2h9', ink, 1.3)}${hsBadge(12, 13.2, HS_TONE.green, 'plus', 5.2)}${hsDot(0, -15.5, 2.6, pin)}${hsDot(-0.8, -16.3, 0.8, '#fff', 'opacity=".8"')}</g>`;
  });
  s += HS_CARDS.slice(list.length).map(([x, , , , pin], i) => hsDot(x, 20 + (i % 2) * 3, 2.6, pin)).join('');
  if (!list.length) s += hsRect(100, 30, 34, 22, '#fff', 1.5, 'opacity=".92"') + hsLine('M111 41l4 4.5 8 -9.5', HS_TONE.green, 2.6);
  // The bulb
  const lit = list.length > 0;
  s += hsLine('M262 0V14', n ? '#c7ced8' : '#5b5342');
  if (lit) s += hsGlow(262, 36, 44, '#ffc62e', 0.85) + `<g class="hr-glow">${[-150, -110, -70, -30, 30, 70, 110, 150, 180].map((a) => `<path d="M262 57.5v5" stroke="${n ? '#ffd25e' : '#e89f00'}" stroke-width="2" stroke-linecap="round" transform="rotate(${a} 262 37)"/>`).join('')}</g>`;
  s += hsRect(256.5, 13, 11, 9, n ? '#aab3c0' : '#77818f', 1.5) + hsLine('M257 16h10M257 19h10', '#4e5866', 1) + hsPath('M256.5 22c0 4 -8.5 6.5 -8.5 15.5a14 14 0 0 0 28 0c0 -9 -8.5 -11.5 -8.5 -15.5Z', lit ? '#ffd84a' : n ? '#6e6a5c' : '#f3efe2', `stroke="${lit ? '#eaa600' : '#a79f8a'}" stroke-width="1.2"`) + hsLine('M258 22v8l-3 6 3.5 -2 3.5 3 3.5 -3 3.5 2 -3 -6v-8', lit ? '#fff8dc' : '#948c78') + hsLine('M252.5 40a9.5 9.5 0 0 0 5 7', '#fff', 1.8, 'opacity=".8"');
  // The sideboard and the plants
  const [wood, top, edge] = n ? ['#80583a', '#946947', '#5f4029'] : ['#b98350', '#d09a64', '#93632f'];
  return s + hsShadow(160, 62) + hsRect(100, 70, 120, 12, wood, 1.5) + hsRect(98, 68, 124, 3, top, 1) + hsLine('M140 71v11M180 71v11', edge, 1) + [136, 144, 184].map((x) => hsDot(x, 76.5, 1, '#ffe2a8')).join('') + hsRect(106, 82, 3, 4, '#5b4230') + hsRect(211, 82, 3, 4, '#5b4230') + hsPlant(300, 86, 1.25, n) + hsPlant(36, 86, 0.7, n);
}

// ---------- YAML: the desk ----------
// A green check while the configuration is valid; a red line and a cross for an error in the file, in a rule, or found
// by Check. The arrows (both ways in sync) take their colours when a house_rules.yaml is used, grey without one.
export const hrpConfigValid = (d, yaml) => !d.source?.error && !yaml?.error && !Object.keys(d.errors || {}).length && (!yaml?.check || Boolean(yaml.check.valid));
function hsYaml({ d, n, yaml }) {
  const ok = hrpConfigValid(d, yaml);
  const file = d.source?.mode === 'yaml';
  const line = n ? '#9aa8c2' : '#6f7f9e';
  const keys = [['#7c3aed', 19, 8, 22, 6], ['#0f766e', 23, 12, 28, 10], ['#0f766e', 23, 9, 34, 6], ['#c2410c', 23, 14, 40, 6]];
  let s = `<g opacity="${file ? 1 : 0.45}">${hsRect(15.5, 13, 45, 54, '#0b1a2e', 3, 'opacity=".16"')}${hsPath('M17 10H49L60 21V62q0 3 -3 3H17q-3 0 -3 -3V13q0 -3 3 -3Z', n ? '#e4e9f4' : '#fff', `stroke="${line}"`)}${hsPath('M49 10V21H60Z', n ? '#b9c4d9' : '#d5deef')}${keys.map(([c, x, w, y, rest]) => hsLine(`M${x} ${y}h${w}`, c, 1.9) + hsLine(`M${x + w + 4} ${y}h${rest}`, '#93a0b8', 1.9)).join('')}${hsRect(18, 46, 30, 12, ok ? '#4F46E5' : HS_TONE.red, 2.5)}<text x="33" y="55" text-anchor="middle" font-size="8.5" font-weight="700" fill="#fff">YAML</text></g>`;
  s += hsLine('M68 32H86M82 28l4 4 -4 4', !file ? HS_TONE.grey : ok ? HS_TONE.green : HS_TONE.red, 2.4) + hsLine('M88 44H70M74 40l-4 4 4 4', file && ok ? HS_TONE.blue : HS_TONE.grey, 2.4);
  const [desk, leg] = n ? ['#5b6680', '#454f67'] : ['#e9edf6', '#aab5cc'];
  s += hsShadow(190, 104) + hsRect(84, 71, 218, 4.5, desk, 1.5, `stroke="${leg}" stroke-width=".8"`) + hsRect(92, 75, 4, 11, leg) + hsRect(290, 75, 4, 11, leg);
  // The screen
  if (n) s += hsGlow(158, 36, 66, ok ? '#5b8dff' : '#ff6b6b', 0.45);
  s += hsRect(150, 60, 16, 9, leg) + hsRect(140, 68.5, 36, 3, leg, 1.5) + hsRect(98, 3, 120, 59, n ? '#0c111c' : '#25304a', 4) + hsRect(101, 6, 114, 52, n ? '#141c2e' : '#fbfcff', 2) + hsRect(101, 6, 114, 7, n ? '#222d47' : '#e3e8f4', 2) + hsDot(105.5, 9.5, 1.3, '#ff6058') + hsDot(109.8, 9.5, 1.3, '#ffbd2e') + hsDot(114.1, 9.5, 1.3, '#29c941');
  const [key, text, number, faint] = n ? ['#c4a1ff', '#6fe0c8', '#ffb27a', '#5d6c8c'] : ['#7c3aed', '#0f766e', '#c2410c', '#9aa6bd'];
  [[0, 14, 0], [4, 10, 20, text], [8, 14, 16, number], [8, 20, 26, text], [4, 10, 14, text], [8, 16, 22, number], [8, 12, 18, text]].forEach(([indent, w, rest, colour], i) => {
    const y = 18 + i * 5.7;
    const bad = !ok && i === 4;
    const x = 113 + indent;
    s += (bad ? hsRect(101, y - 2.8, 114, 5.6, HS_TONE.red, 0, 'opacity=".2"') : '') + hsLine(`M105.5 ${y}h2`, faint, 1.4) + hsLine(`M${x} ${y}h${w}`, key, 2) + hsDot(x + w + 3, y, 0.8, faint) + (rest ? hsLine(`M${x + w + 7} ${y}h${rest}`, bad ? HS_TONE.red : colour, 2) : '');
  });
  s += hsBadge(206, 49, ok ? HS_TONE.green : HS_TONE.red, ok ? 'check' : 'cross', 7.5);
  s += hsPath('M176 71l2 -4.5h32l2 4.5Z', n ? '#aab6cd' : '#c3ccde') + hsLine('M180 69h28', n ? '#6d7a95' : '#8f9bb4', 1, 'stroke-dasharray="2 1.5"') + hsRect(225, 61, 10, 10, HS_TONE.amber, 2) + hsLine('M225 63.5q-4.5 0 -3.5 2.8t3.5 2.2', HS_TONE.amber) + hsSteam('M228 58q-2 -2.5 0 -4.5M232 58q2 -2.5 0 -4.5', n);
  // The server
  s += hsLine('M218 34Q228 34 230 42T240 50', line) + hsRect(240, 30, 50, 41, n ? '#2b364f' : '#4a5a7c', 3) + [0, 1, 2].map((i) => hsRect(243, 33 + i * 12.3, 44, 10, n ? '#3b4968' : '#64759b', 1.5) + hsDot(248, 38 + i * 12.3, 1.5, i === 1 && !ok ? HS_TONE.red : '#43c97a') + hsDot(253, 38 + i * 12.3, 1.5, '#43c97a') + hsLine(`M262 ${36.3 + i * 12.3}h20M262 ${39.7 + i * 12.3}h20`, n ? '#24304a' : '#46577a', 1.3)).join('');
  return s + hsPlant(265, 30, 0.6, n);
}

// ---------- Settings: the workshop ----------
// The clock is on time, the quiet hours as its blue arc, its dial dark while they last; the two switches of the panel
// are the notifications of Home Assistant's repairs and the buttons of the notifications.
function hsSettings({ d, n, now }) {
  const st = d.settings || {};
  const [metal, joint] = n ? ['#d5dce6', '#9aa7b8'] : ['#8794a5', '#66748a'];
  const holes = hsId();
  let s = hsRect(9, 7.5, 150, 53, '#0b1a2e', 3, 'opacity=".16"') + hsRect(8, 5, 150, 53, n ? '#4f5a68' : '#f2f5f8', 3, `stroke="${n ? '#6c7a8b' : '#c3ccd6'}"`) + `<defs><pattern id="${holes}" width="7" height="7" patternUnits="userSpaceOnUse" x="11" y="8"><circle cx="3.5" cy="3.5" r=".9" fill="${n ? '#2c3541' : '#a9b5c2'}"/></pattern></defs>${hsRect(11, 8, 144, 47, `url(#${holes})`)}`;
  s += `<g transform="translate(28 31) rotate(20)">${hsPath('M-3 -8h6v26a3 3 0 0 1 -6 0Z', metal)}${hsPath('M-3 -7.5a8 8 0 0 1 -1.5 -13.5v7.5l4.5 2.6 4.5 -2.6v-7.5a8 8 0 0 1 -1.5 13.5Z', metal)}${hsDot(0, 17.5, 1.3, joint)}</g>`;
  s += [[52, '#e5484d'], [66, '#2f7fd1']].map(([x, c]) => hsRect(x - 3.5, 11, 7, 17, c, 3) + hsLine(`M${x - 1.2} 14v11M${x + 1.2} 14v11`, '#fff', 0.8, 'opacity=".5"') + hsRect(x - 2, 28, 4, 2.5, joint) + hsRect(x - 1.1, 30.5, 2.2, 18, metal) + hsPath(`M${x - 1.8} 48.5h3.6l-.8 3h-2Z`, joint)).join('');
  s += hsRect(87, 18, 4.5, 34, n ? '#b07b4d' : '#c58b58', 2) + hsPath('M78 11h17q5 0 6 5h-4v4h-19Z', joint) + hsRect(75, 11.5, 4, 8, metal, 1);
  s += hsLine('M118 30L112.5 51M121 30L126.5 51', '#e79a1f', 4) + hsPath('M114.5 27q-1.5 -9 4 -16.5l1 13ZM124.5 27q1.5 -9 -4 -16.5l-1 13Z', metal) + hsDot(119.5, 28, 3.8, metal) + hsDot(119.5, 28, 1.3, joint);
  s += hsRect(134, 24, 17, 17, '#f2b824', 4) + hsDot(142.5, 32.5, 5, '#fff') + hsDot(142.5, 32.5, 2, joint) + hsRect(148, 39, 3, 11, '#ffe39a') + hsLine('M148 42h1.5M148 45h1.5M148 48h1.5', '#7a5a00', 0.8);
  // The control panel
  s += hsRect(173, 10.5, 66, 50, '#0b1a2e', 5, 'opacity=".18"') + hsRect(172, 8, 66, 50, n ? '#1d2431' : '#fff', 5, `stroke="${n ? '#5a6678' : '#c9bfc0'}"`);
  s += [[18, 0.62, HS_TONE.blue], [28.5, 0.35, HS_TONE.amber], [39, 0.8, HS_TONE.green]].map(([y, v, c]) => hsLine(`M180 ${y}h50`, n ? '#3b475b' : '#e2e6ec', 3) + hsLine(`M180 ${y}h${50 * v}`, c, 3) + hsDot(180 + 50 * v, y, 4, '#fff', `stroke="${c}" stroke-width="1.8"`)).join('');
  s += [[180, st.repairs !== false], [202, st.notify_actions !== false]].map(([x, on]) => hsRect(x, 46.5, 15, 8, on ? HS_TONE.blue : n ? '#4a566b' : '#c5ccd6', 4) + hsDot(on ? x + 11 : x + 4, 50.5, 3, '#fff')).join('');
  const cog = (x, y, scale, colour, teeth) => hsAt(x, y, hsDot(0, 0, 5.4, 'none', `stroke="${colour}" stroke-width="3.6"`) + Array.from({ length: teeth }, (_, k) => `<rect x="-1.6" y="-9.2" width="3.2" height="3.6" rx=".6" fill="${colour}" transform="rotate(${(k * 360) / teeth})"/>`).join(''), scale);
  s += cog(226.5, 50.5, 0.52, joint, 6);
  // The clock and the quiet hours (a turn of the dial is twelve hours)
  const quiet = Boolean(d.conditions?.quiet);
  const at = (text) => String(text || '').split(':').slice(0, 2).map(Number);
  const [h0, m0 = 0] = at(st.quiet_hours?.start);
  const [h1, m1 = 0] = at(st.quiet_hours?.end);
  const from = h0 * 60 + m0;
  const minutes = st.quiet_hours?.start && st.quiet_hours?.end ? (h1 * 60 + m1 - from + 1440) % 1440 : 0;
  s += (quiet ? hsGlow(280, 32, 36, '#8c9bff', 0.6) : '') + hsDot(280, 32, 24, n ? '#4a4f7a' : '#5a61a8') + hsDot(280, 32, 21, quiet ? '#242a5c' : n ? '#e4e2ee' : '#fffdfb');
  if (minutes) s += `<circle cx="280" cy="32" r="18" fill="none" stroke="#6d78e0" stroke-width="4.2" pathLength="720" stroke-dasharray="${Math.min(720, minutes)} 1440" transform="rotate(${(from % 720) / 2 - 90} 280 32)"/>`;
  s += Array.from({ length: 12 }, (_, k) => `<rect x="279.5" y="17" width="1" height="2" fill="${quiet ? '#cdd3ff' : '#4a4660'}" transform="rotate(${k * 30} 280 32)"/>`).join('') + hsPath('M281.5 36a5 5 0 1 0 5 6.5a4.2 4.2 0 0 1 -5 -6.5Z', quiet ? '#ffe08a' : '#6d78e0') + hsHands(280, 32, 7.5, 12, quiet ? '#fff' : '#2c2940', now);
  // The bench
  const [wood, edge] = n ? ['#8a6040', '#6a472d'] : ['#c08a5a', '#98683d'];
  return s + hsShadow(160, 140) + hsRect(16, 70, 288, 5, wood, 1) + hsRect(16, 74, 288, 1.5, edge) + hsRect(26, 75.5, 7, 10.5, edge) + hsRect(287, 75.5, 7, 10.5, edge) + hsRect(110, 75.5, 60, 9, wood, 1) + hsRect(134, 79, 12, 2, '#e2c08a', 1) + hsRect(247, 62, 34, 8, '#d9423f', 1.5) + hsRect(245, 60, 38, 3.5, '#b5302e', 1) + hsRect(261, 64, 6, 3, '#ffd36b', 0.6) + cog(165, 63.4, 0.72, metal, 8) + cog(176, 66, 0.46, '#d9a441', 6);
}

// ---------- Activity while the presence simulation runs: the house from outside ----------
/** The simulations whose evening the Activity tab shows: running, or already started today. */
export const hrpSims = (d) => (d?.rules || []).filter((r) => r.type === 'presence_sim' && r.simulation && (r.attributes?.running || r.simulation.today.length || hrpLastNight(r)));
/** Last night's evening is still shown until noon (and while the simulation runs). */
export const hrpLastNight = (r, now = Date.now()) => {
  const last = r.simulation.past[0];
  const yesterday = new Date(Date.parse(r.simulation.day) - 86400000).toISOString().slice(0, 10);
  return last?.day === yesterday && (r.attributes?.running || now / 1000 - r.simulation.midnight < 43200);
};
const hsPresence = ({ n, sims }) => `<g transform="translate(-78 5)">${hrs().house(sims.filter((sim) => sim.running).flatMap((sim) => hrs().sim.house(sim)), n)}</g>`;

const HS_SCENES = { presence: hsPresence, activity: hsActivity, power: hsPower, rules: hsRules, rooms: hsRooms, journal: hsJournal, suggestions: hsSuggestions, yaml: hsYaml, settings: hsSettings };

/**
 * The header's drawing for a tab. `state`: `d` (the panel's data), `n` (dark theme), `states` (hass.states), `yaml`
 * (the YAML tab's editor), `name` (entity id → its name), `now`.
 */
export function hrpScene(tab, state) {
  const key = tab === 'activity' && state.sims?.some((sim) => sim.running) ? 'presence' : HS_SCENES[tab] ? tab : 'activity';
  const s = { states: {}, sims: [], name: (e) => e, now: new Date(), ...state, d: state.d || {} };
  hsReset();
  return `<svg class="hs-back" aria-hidden="true" width="${HS_W}" height="${HS_H}" viewBox="0 0 ${HS_W} ${HS_H}">${HS_BACK[key](s.n)}</svg><svg class="hr-scene" aria-hidden="true" data-scene="${key}" viewBox="0 0 320 ${HS_GROUND + 2}">${HS_SCENES[key](s)}</svg>`;
}

export const HRP_SCENE_CSS = `
  .hs-back { position: absolute; right: 0; bottom: 0; pointer-events: none; }
  .hdr .hr-scene { position: absolute; right: 6px; bottom: 8px; width: min(320px, 31cqw); height: auto; overflow: visible; pointer-events: none; }
  /* The scene's sky and walls are tinted: the second line darker than on a card, to stay readable */
  .hdrc .sub { color: color-mix(in srgb, var(--primary-text-color, #212121) 80%, transparent); }
  @container (max-width: 1330px) { .hs-wide { display: none; } }
  @container (max-width: 1000px) { .hs-far { display: none; } }
  .hr-flow { animation: hr-flow 1.5s linear infinite; }
  @keyframes hr-flow { to { stroke-dashoffset: -24; } }
  .hr-drip { animation: hr-drip 1.5s ease-in infinite; }
  @keyframes hr-drip { from { transform: translateY(-3px); } to { transform: translateY(7px); opacity: 0; } }
  .hr-steam { animation: hr-steam 3s ease-in-out infinite; }
  @keyframes hr-steam { 50% { transform: translateY(-1.5px); opacity: .5; } }
  @media (prefers-reduced-motion: reduce) { .hr-flow, .hr-drip, .hr-steam { animation: none; } }
`;
