// ---------- the house seen from its garden: a window per room, lit while the room's light really is ----------
// Drawn for the presence simulation (its card and the panel's header). hrHouse() gives SVG text in a 400 × 90 box, the
// ground at y 81, the house from x 190 on; hrHouseSky() the sky, the hills and the grass behind it, as wide as asked.

/** The kinds of room, told by their name, in the languages of the integration; the panel's Rooms tab reads them too. */
export const HR_ROOM_KINDS = [
  ['bed', /bed|chambre|nurser|schlaf|kinder|dormi|camera|slaap|sypial|sov|спал|hál|spáln|spaln/i],
  ['bath', /bath|shower|toilet|salle.?de.?b|douche|wc|bad|ba[ñn]o|bagno|łazien|ванн|fürd|koupel|kopal/i],
  ['office', /office|desk|study|bureau|büro|oficina|ufficio|kantoor|biur|kontor|кабин|iroda|pracov/i],
  ['kitchen', /kitchen|cuisine|küche|cocina|cucina|keuken|kuchn|kök|køkken|кухн|konyh|kuchy|kuhin/i],
  ['hall', /hall|entr|couloir|corridor|flur|diele|pasillo|ingresso|gang|przedpok|коридор|előszob|chodb|hodnik|stair|escalier/i],
  ['living', /living|lounge|salon|s[ée]jour|wohn|sal[oó]n|soggiorno|woon|stue|vardag|гостин|nappali|ob[ýy]v|dnevn/i],
];
export const hrRoomKind = (name) => HR_ROOM_KINDS.find(([, re]) => re.test(name || ''))?.[0] || 'other';

let hhUid = 0;
const hhId = () => `hh${hhUid++}`;
const hhRect = (x, y, w, h, fill, r = 0, extra = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" ${extra}/>`;
const hhPath = (d, fill, extra = '') => `<path d="${d}" fill="${fill}" ${extra}/>`;
const hhLine = (d, colour, width = 1, extra = '') => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
const hhDot = (x, y, r, fill, extra = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
const hhFade = (stops) => {
  const id = hhId();
  return [`<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">${stops.map(([at, c]) => `<stop offset="${at}" stop-color="${c}"/>`).join('')}</linearGradient></defs>`, `url(#${id})`];
};
const hhGlow = (x, y, r, colour = '#ffd982', o = 0.75) => {
  const id = hhId();
  return `<defs><radialGradient id="${id}"><stop offset="0" stop-color="${colour}" stop-opacity="${o}"/><stop offset=".5" stop-color="${colour}" stop-opacity="${(o * 0.33).toFixed(2)}"/><stop offset="1" stop-color="${colour}" stop-opacity="0"/></radialGradient></defs>${hhDot(x, y, r, `url(#${id})`)}`;
};

// What is seen through the windows, by kind of room, in a w × h box: k(lit, dark) picks the colour.
const HH_LAMP = '#fff6cf';
const HH_ROOMS = {
  living: (w, h, k, lit) =>
    hhRect(w * 0.44, 8, 13, 9, k('#fffaf0', '#36425f'), 0.6) + hhRect(w * 0.44 + 1.1, 9.1, 10.8, 6.8, k('#7fb3c8', '#2a3553')) + hhPath(`M${w * 0.44 + 1.1} 15.9l3.4 -3.6 2.6 2.2 2 -1.6 2.8 3Z`, k('#4f8a6b', '#33405f')) +
    hhRect(w * 0.36, h - 15, w * 0.58, 8, k('#3f8f8c', '#33405f'), 2.4) + hhRect(w * 0.33, h - 11, w * 0.64, 7.5, k('#4fa5a1', '#3a486a'), 2) + hhRect(w * 0.33, h - 12.5, 4.4, 9, k('#378380', '#2f3b5b'), 1.8) + hhRect(w * 0.97 - 4.4, h - 12.5, 4.4, 9, k('#378380', '#2f3b5b'), 1.8) + hhRect(w * 0.62, h - 15.5, 6, 5.5, k('#f2a65a', '#46527a'), 1.2) +
    hhLine(`M${w * 0.2} ${h - 4}V17M${w * 0.2 - 3} ${h - 3.8}h6`, k('#6b4a34', '#46527a'), 1.2) + (lit ? hhGlow(w * 0.2, 17, 17, HH_LAMP, 0.95) : '') + hhPath(`M${w * 0.2 - 3} 10.5h6l2.2 7h-10.4Z`, k('#fffbe6', '#3d4a6d')),
  office: (w, h, k, lit) =>
    hhRect(3, 10, 15, 1.3, k('#9a6238', '#3d4a6d')) + ['#c8553d', '#3f7cac', '#e0a33a', '#5a8f5c', '#7b5ea7'].map((c, i) => hhRect(4 + i * 2.3, 4 + (i % 2), 1.8, 6 - (i % 2), k(c, '#36425f'))).join('') +
    hhRect(4, h - 14, w - 8, 1.9, k('#9a6238', '#46527a'), 0.5) + hhLine(`M6.5 ${h - 12}V${h - 4}M${w - 6.5} ${h - 12}V${h - 4}`, k('#7d4c29', '#3d4a6d'), 1.4) + hhRect(w * 0.42, h - 26, 15, 10, k('#26324a', '#3d4a6d'), 1) + hhRect(w * 0.42 + 1, h - 25, 13, 8, k('#7cc4e8', '#2a3553'), 0.5) + hhRect(w * 0.42 + 6.3, h - 16, 2.4, 2, k('#26324a', '#3d4a6d')) +
    (lit ? hhLine(`M${w * 0.42 + 2.6} ${h - 22.4}h6M${w * 0.42 + 2.6} ${h - 20}h8.4`, '#e8f7ff', 0.9) + hhGlow(10.5, h - 19, 12, HH_LAMP, 1) : '') + hhLine(`M8.5 ${h - 14.4}l-1.4 -6 3.6 -3.2`, k('#c8553d', '#46527a'), 1.2) + hhPath(`M8.6 ${h - 24.6}l4.2 1.3 -1.6 3.4 -4 -1.4Z`, k('#e0694f', '#46527a')),
  bed: (w, h, k, lit) =>
    hhRect(w * 0.42, 8, 9, 10, k('#fffaf0', '#36425f'), 0.6) + hhRect(w * 0.42 + 1.1, 9.1, 6.8, 7.8, k('#c98fa8', '#2a3553')) +
    hhRect(w * 0.3, h - 19, w * 0.66, 13, k('#a8683c', '#36425f'), 2) + hhRect(w * 0.36, h - 14.5, 8.5, 5, k('#fff', '#4a587f'), 1.8) + hhRect(w * 0.36 + 10, h - 14.5, 8.5, 5, k('#fff', '#4a587f'), 1.8) + hhRect(w * 0.29, h - 11, w * 0.69, 7.4, k('#7a8fd0', '#3d4a6d'), 1.8) + hhRect(w * 0.29, h - 11, w * 0.69, 2.3, k('#eef1fb', '#4a587f'), 1) +
    hhRect(2.5, h - 11, 7.4, 7, k('#9a6238', '#36425f'), 0.7) + (lit ? hhGlow(6.2, h - 16, 14, HH_LAMP, 1) : '') + hhLine(`M6.2 ${h - 11}v-3`, k('#7d4c29', '#46527a'), 1.1) + hhPath(`M4 ${h - 18.6}h4.4l1.7 4.7h-7.8Z`, k('#fffbe6', '#46527a')),
  kitchen: (w, h, k, lit) =>
    hhRect(w - 15, 6, 13, 9, k('#e9f0f0', '#36425f'), 0.8) + hhLine(`M${w - 8.5} 6.4v8.2`, k('#a9bcbc', '#25304f'), 0.7) + hhRect(0, h - 14, w, 1.8, k('#7d4c29', '#46527a')) + hhRect(0, h - 12.2, w, 8.2, k('#e9f0f0', '#33405f')) + hhLine(`M${w / 3} ${h - 12}v8M${(w * 2) / 3} ${h - 12}v8`, k('#a9bcbc', '#25304f'), 0.7) +
    hhPath(`M${w - 13} ${h - 14}l1 -5.4h6l1 5.4Z`, k('#c8553d', '#46527a')) + hhLine(`M${w - 12} ${h - 20}q3 -3 6 0`, k('#a63d2a', '#46527a')) + hhRect(4, h - 18.6, 3.4, 4.6, k('#5a8f5c', '#3d4a6d'), 0.7) + hhRect(8.2, h - 17.4, 3.4, 3.4, k('#e0a33a', '#3d4a6d'), 0.7) +
    hhLine(`M${w * 0.4} 0v8`, k('#6b4a34', '#46527a'), 0.9) + (lit ? hhGlow(w * 0.4, 13, 17, HH_LAMP, 0.95) : '') + hhPath(`M${w * 0.4 - 5} 12.6a5 5 0 0 1 10 0Z`, k('#e0a33a', '#3d4a6d')),
  // Any other room: a mirror, a console with a plant, a ceiling light.
  other: (w, h, k, lit) =>
    hhDot(w * 0.62, 15, 6, k('#fffaf0', '#36425f')) + hhDot(w * 0.62, 15, 4.8, k('#cfe4ef', '#2a3553')) + hhRect(w * 0.34, h - 15, w * 0.56, 1.8, k('#9a6238', '#46527a')) + hhLine(`M${w * 0.4} ${h - 13}V${h - 4}M${w * 0.84} ${h - 13}V${h - 4}`, k('#7d4c29', '#3d4a6d'), 1.3) + hhRect(w * 0.7, h - 19, 4.6, 4, k('#c8553d', '#46527a'), 0.8) + hhDot(w * 0.7 + 1, h - 21, 2.3, k('#5a8f5c', '#3d4a6d')) + hhDot(w * 0.7 + 3.8, h - 21.6, 2.4, k('#6fa86c', '#3d4a6d')) +
    hhLine(`M${w * 0.3} 0v6`, k('#6b4a34', '#46527a'), 0.9) + (lit ? hhGlow(w * 0.3, 11, 17, HH_LAMP, 0.95) : '') + hhDot(w * 0.3, 9, 3.4, k('#fffbe6', '#3d4a6d')),
};
const HH_WALL = { living: '#f8d48b', office: '#f3cd8d', bed: '#f7cfa0', kitchen: '#f9dc97', other: '#f6d69a' };

/** A window of the house, w × h: the room behind it, its curtains, its frame, and a mark when its light failed. */
function hhWindow(x, y, width, height, scale, room, frame, day) {
  const w = width / scale;
  const h = height / scale;
  const lit = Boolean(room?.lit);
  const kind = HH_ROOMS[room?.kind] ? room.kind : 'other';
  const k = (on, off) => (lit ? on : off);
  const clip = hhId();
  const [def, wall] = hhFade([[0, k('#fff0c4', '#1a2440')], [1, k(HH_WALL[kind], '#25304f')]]);
  const [cloth, fold, o] = lit ? ['#fff7e2', '#d9b878', 0.8] : ['#4a587f', '#36425f', 0.55];
  const curtain = hhPath(`M0 0h6.2q-.6 ${h * 0.5} -4 ${h * 0.72}q1 ${h * 0.14} .8 ${h * 0.28}H0Z`, cloth, `opacity="${o}"`) + hhLine(`M2.2 0q0 ${h * 0.4} -1 ${h * 0.68}`, fold, 0.5, 'opacity=".7"');
  const inside = `${def}${hhRect(0, 0, w, h, wall)}${hhRect(0, h - 4, w, 4, k('#b9793f', '#1a2138'))}${HH_ROOMS[kind](w, h, k, lit)}${curtain}<g transform="translate(${w} 0) scale(-1 1)">${curtain}</g>${lit ? '' : hhPath(`M${w * 0.18} ${h}L${w * 0.55} 0h${w * 0.16}L${w * 0.34} ${h}Z`, '#fff', `opacity="${day ? 0.16 : 0.07}"`)}`;
  const mark = room?.bad ? `${hhDot(w - 0.5, 0.5, 7, '#f59e0b', 'stroke="#fff" stroke-width="1.4"')}${hhLine(`M${w - 0.5} -2.8v3.6M${w - 0.5} 3.6v.1`, '#fff', 1.9)}` : '';
  return `<g transform="translate(${x} ${y}) scale(${scale})" ${room ? `data-room="${kind}" data-lit="${lit}"` : ''}><clipPath id="${clip}"><rect width="${w}" height="${h}"/></clipPath>${hhRect(-2.4, -2.4, w + 4.8, h + 4.8, '#0b1326', 1.4, 'opacity=".28"')}<g clip-path="url(#${clip})">${inside}</g><rect x="-1" y="-1" width="${w + 2}" height="${h + 2}" fill="none" stroke="${frame}" stroke-width="2.2" rx=".8"/>${hhLine(`M${w / 2} 0V${h}M0 ${h * 0.3}H${w}`, frame, 1.1)}${hhRect(-4, h + 1.2, w + 8, 2.6, frame, 0.8)}${mark}</g>`;
}

// The four windows: the kind of room each suits best, its place, its size and the scale of what is seen in it.
const HH_WINDOWS = [
  ['bed', 236, 19.5, 24, 18.5, 0.514],
  ['office', 221, 49, 23, 22, 0.611],
  ['kitchen', 289, 50, 24, 22, 0.611],
  ['living', 320, 50, 40, 24, 0.8],
];
/** The room shown in each window: its own kind first, then the others where there is room left; when there are more than
 * four, those that failed, then the lit ones, first. */
export function hrHouseRooms(rooms) {
  const left = [...rooms].sort((a, b) => Number(Boolean(b.bad)) - Number(Boolean(a.bad)) || Number(Boolean(b.lit)) - Number(Boolean(a.lit))).slice(0, HH_WINDOWS.length);
  const take = (match) => {
    const i = left.findIndex(match);
    return i < 0 ? null : left.splice(i, 1)[0];
  };
  const own = HH_WINDOWS.map(([kind]) => take((r) => r.kind === kind));
  // The biggest windows first for the others.
  for (const i of [3, 2, 1, 0]) own[i] ||= take(() => true);
  return own;
}

const hhTree = (x, scale, n) => {
  const [a, b, c] = n ? ['#1f4a38', '#28604a', '#163629'] : ['#5f9f5c', '#79b872', '#4c8a4d'];
  return `<g transform="translate(${x} 81) scale(${scale})">${hhPath('M-1.6 0L-1 -18H1L1.6 0Z', '#4b2f22')}${hhDot(-7, -20, 8, c)}${hhDot(7, -19, 8, a)}${hhDot(0, -30, 9.5, a)}${hhDot(-2, -25, 8, b)}${hhLine('M-7 -31a7 7 0 0 1 5 -4', b, 1.2)}</g>`;
};

/** The house in its garden. `rooms`: [{ kind, lit, bad }], `n`: by night. */
export function hrHouse(rooms, n) {
  hhUid = 0;
  const shown = hrHouseRooms(rooms || []);
  const frame = n ? '#cfd6e4' : '#fff';
  const [wall, shade, roof, tiles, base] = n ? ['#4d5674', '#3f4763', '#232c46', '#1a2238', '#2c3349'] : ['#fbf4ea', '#ecdcc8', '#59677d', '#48566b', '#b8a48c'];
  const bush = (list) => list.map(([x, r]) => hhDot(x, 78, r, n ? '#24523c' : '#5d9a5b')).join('');
  let s = n ? hhGlow(190, 18, 14, '#dfe8ff', 0.4) + hhDot(190, 18, 5, '#f1ecd2') + hhDot(188.4, 17, 1.2, '#d6cfae') : '';
  s += hhTree(200, 0.95, n) + hhTree(382, 0.85, n);
  // The gable, then the wing
  s += hhPath('M214 81V34L248 9L282 34V81Z', wall) + hhPath('M248 9L282 34V81H274V31Z', shade, 'opacity=".5"') + hhPath('M207 37L248 6L289 37L286 41L248 12.5L210 41Z', roof) + hhLine('M209 38.6L248 9.2L287 38.6', tiles, 0.8);
  s += hhRect(282, 42, 84, 39, wall) + hhPath('M278 43L286 33H364L372 43Z', roof) + hhLine('M283 38.6H368', tiles, 0.8) + hhRect(277, 42, 96, 2.2, n ? '#7b86a3' : '#e8ebf0', 1) + hhRect(214, 76.6, 152, 4.4, base);
  HH_WINDOWS.forEach(([, x, y, w, h, scale], i) => {
    const lit = shown[i]?.lit;
    if (lit) s += hhGlow(x + w / 2, y + h / 2, 28, '#ffd173', n ? 0.55 : 0.35);
    s += hhWindow(x, y, w, h, scale, shown[i], frame, !n);
    // Its light on the grass
    if (lit && y > 30) s += hhPath(`M${x - 1} 81h${w + 2}l8 9h-${w + 18}Z`, '#ffd982', `opacity="${n ? 0.38 : 0.3}"`);
  });
  // The door, its lamp and the path
  s += hhRect(254, 53, 14, 24, n ? '#7a4030' : '#b4533c', 1) + hhRect(256.6, 56, 8.8, 7, n ? '#ffd982' : '#cfe4ef', 0.6) + hhDot(265.5, 66.5, 0.9, '#ffdf9a') + hhRect(251, 76.6, 20, 4.4, n ? '#6b7694' : '#d9d2c6', 0.6) + hhPath('M252 81h18l10 9h-38Z', n ? '#4a5570' : '#d9cdb9');
  s += (n ? hhGlow(272.6, 54, 8, '#ffe1a0', 0.9) : '') + hhRect(271.4, 52, 2.4, 4, n ? '#ffe9b8' : '#48566b', 0.8);
  return s + bush([[216, 4.4], [222, 3.6], [284, 4], [362, 4.6], [368, 4]]);
}

/** What is behind the house in a card's header: 90 px high, as wide as `w`, the right end over the house. */
export function hrHouseSky(n, w = 1600) {
  const id = n ? 'hhsn' : 'hhsd';
  const [top, mid, low] = n ? ['#101a36', '#26345f', '#3c4777'] : ['#cfdcf2', '#f6dfd6', '#fbc9a2'];
  // Clear of the title: the stars at the very top, the clouds near the house.
  const far = n
    ? Array.from({ length: 40 }, (_, i) => hhDot(w - 8 - ((i * 137) % (w - 16)), 4 + ((i * 7) % 7), i % 3 ? 0.6 : 0.9, '#fff', 'opacity=".6"')).join('')
    : [[w - 172, 14, 20], [w - 158, 10, 13], [w - 520, 12, 24]].map(([x, y, r]) => `<ellipse cx="${x}" cy="${y}" rx="${r}" ry="2.6" fill="#fff" opacity=".6"/>`).join('');
  const hill = (y, step, rise) => `M0 ${y}${`q${step / 4} ${-rise} ${step / 2} ${-rise / 3}t${step / 2} ${rise / 3}`.repeat(Math.ceil(w / step))}V81H0Z`;
  return `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${top}"/><stop offset=".6" stop-color="${mid}"/><stop offset="1" stop-color="${low}"/></linearGradient></defs>${hhRect(0, 0, w, 90, `url(#${id})`)}${far}${hhPath(hill(72, 230, 9), n ? '#1d2b4d' : '#c9b7c6', 'opacity=".75"')}${hhPath(hill(77, 290, 7), n ? '#17233f' : '#a9b79b')}${hhRect(0, 80, w, 10, n ? '#2c4438' : '#7fae6c')}${hhRect(0, 80, w, 1.4, n ? '#3d5c4a' : '#9cc784')}`;
}
