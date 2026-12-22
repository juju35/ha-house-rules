// The drawing kit of the panel's header scenes (scenes.js): shapes, light, and the objects several scenes share.
// Everything returns SVG text. A scene is drawn in a 320 × 88 box, its ground line at y 86.
export const HS_TONE = { red: '#EF4444', amber: '#F59E0B', blue: '#3B82F6', green: '#22A455', grey: '#9AA3B1' };
export const HS_GROUND = 86;
let hsUid = 0;
/** Ids restart at each drawing, so that the same state always gives the same picture. */
export const hsReset = () => {
  hsUid = 0;
};
export const hsId = () => `hs${hsUid++}`;

export const hsRect = (x, y, w, h, fill, r = 0, extra = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" ${extra}/>`;
export const hsDot = (x, y, r, fill, extra = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
export const hsPath = (d, fill = 'none', extra = '') => `<path d="${d}" fill="${fill}" ${extra}/>`;
export const hsLine = (d, colour, width = 1.5, extra = '') =>
  `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
export const hsAt = (x, y, svg, scale = 1) => `<g transform="translate(${x} ${y}) scale(${scale})">${svg}</g>`;
export const hsShadow = (x, w, y = HS_GROUND) => `<ellipse cx="${x}" cy="${y}" rx="${w}" ry="1.8" fill="#0b1a2e" opacity=".22"/>`;
/** A vertical gradient: [definition, its fill]. `box`: the y range it spans in the drawing, instead of the shape's own. */
export const hsFade = (stops, box = null) => {
  const id = hsId();
  const span = box ? `gradientUnits="userSpaceOnUse" x1="0" y1="${box[0]}" x2="0" y2="${box[1]}"` : 'x1="0" y1="0" x2="0" y2="1"';
  const list = stops.map(([c, o = 1], i) => `<stop offset="${i / (stops.length - 1)}" stop-color="${c}" stop-opacity="${o}"/>`).join('');
  return [`<defs><linearGradient id="${id}" ${span}>${list}</linearGradient></defs>`, `url(#${id})`];
};
export const hsGlow = (x, y, r, colour, o = 0.6) => {
  const id = hsId();
  return `<defs><radialGradient id="${id}"><stop offset="0" stop-color="${colour}" stop-opacity="${o}"/><stop offset=".45" stop-color="${colour}" stop-opacity="${(o * 0.35).toFixed(2)}"/><stop offset="1" stop-color="${colour}" stop-opacity="0"/></radialGradient></defs><circle cx="${x}" cy="${y}" r="${r}" fill="url(#${id})"/>`;
};

const HS_MARKS = { pause: 'M-1.8 -2.4v4.8M1.8 -2.4v4.8', check: 'M-2.8 .2l2 2.2 3.6 -4.2', cross: 'M-2 -2l4 4M2 -2l-4 4', plus: 'M-2.6 0h5.2M0 -2.6v5.2', bang: 'M0 -3v3.4M0 2.8v.1' };
export const hsBadge = (x, y, colour, mark, r = 6) =>
  hsAt(x, y, hsDot(0, 0, r, colour, 'stroke="#fff" stroke-width="1.2"') + hsLine(HS_MARKS[mark], '#fff', 1.7));

export const hsPlant = (x, y, s, n) =>
  hsAt(x, y, hsPath('M-6 -9h12l-1.6 9h-8.8Z', n ? '#9a5a3c' : '#c9774f') + hsRect(-6.8, -10.5, 13.6, 2.6, n ? '#ad6a4a' : '#dc8a62', 1) + hsPath('M0 -10C-1 -18 -9 -19 -11 -24C-4 -24 0 -19 0 -13C0 -21 2 -28 7 -31C9 -24 5 -17 1 -12C4 -17 9 -19 13 -18C11 -13 5 -11 0 -10Z', n ? '#3f7d4c' : '#58a765') + hsLine('M0 -10C0 -17 3 -23 6 -28M0 -11C-2 -16 -6 -20 -9 -22', n ? '#5d9d68' : '#83c78c', 0.8), s);
export const hsMoon = (x, y) => hsGlow(x, y, 16, '#dfe8ff', 0.4) + hsDot(x, y, 6, '#f1ecd2') + hsDot(x - 2, y - 1, 1.4, '#d6cfae') + hsDot(x + 2, y + 2, 1.7, '#d6cfae');
export const hsCloud = (x, y, s, extra = '') =>
  `<g ${extra}>${hsAt(x, y, '<g fill="#fff"><circle cx="-14" cy="0" r="6"/><circle cx="-5" cy="-6" r="8.5"/><circle cx="7" cy="-7" r="9.5"/><circle cx="17" cy="-1" r="7"/><rect x="-20" y="-2" width="44" height="8" rx="4"/></g><path d="M-6 3a7 7 0 0 1 9 -5M8 3a7 7 0 0 1 8 -5" stroke="#b9d0e8" stroke-width="1.3" fill="none"/>', s)}</g>`;
export const hsTree = (x, s, n) =>
  hsAt(x, HS_GROUND, hsShadow(0, 10, 0) + hsPath('M-1.6 0L-1 -16H1L1.6 0Z', n ? '#4b2f22' : '#7a4a30') + `<g fill="${n ? '#2f5f42' : '#74b843'}"><circle cx="-7" cy="-20" r="7.5"/><circle cx="7" cy="-19" r="8"/><circle cx="0" cy="-29" r="9"/><circle cx="0" cy="-21" r="8"/></g>` + hsLine('M-8 -31a7 7 0 0 1 5 -4.5M3 -23a6 6 0 0 1 6 0M-12 -23a5 5 0 0 1 3 -3', n ? '#4d8a63' : '#b5e07a', 1.1), s);
/** A window on the garden: sun and cloud, or the moon in a dark theme. */
export const hsWindow = (x, y, w, h, n) => {
  const [def, sky] = hsFade(n ? [['#0f1d3a'], ['#2b4066']] : [['#8fcbf3'], ['#dff2fd']]);
  const clip = hsId();
  const frame = n ? '#c5cbd6' : '#fff';
  const out = n
    ? hsMoon(x + w * 0.7, y + 10) + hsDot(x + 6, y + 8, 0.8, '#fff') + hsDot(x + 13, y + 16, 0.7, '#fff') + hsDot(x + 9, y + 24, 0.6, '#fff')
    : hsGlow(x + w * 0.72, y + 9, 13, '#ffdf70', 0.8) + hsDot(x + w * 0.72, y + 9, 4, '#ffc93a') + hsCloud(x + w * 0.33, y + 15, 0.42);
  return `${def}<clipPath id="${clip}"><rect x="${x}" y="${y}" width="${w}" height="${h}"/></clipPath>${hsRect(x - 2.5, y - 2.5, w + 5, h + 5, frame, 1.5)}${hsRect(x, y, w, h, sky)}<g clip-path="url(#${clip})">${out}${hsPath(`M${x} ${y + h - 6}q${w * 0.3} -6 ${w * 0.6} -1t${w * 0.4} 0V${y + h}H${x}Z`, n ? '#24472f' : '#8ccb6d')}</g>${hsLine(`M${x + w / 2} ${y}V${y + h}M${x} ${y + h / 2}H${x + w}`, frame, 1.5)}${hsRect(x - 4.5, y + h + 2.2, w + 9, 2.4, n ? '#9ba3b2' : '#e2e6ec', 1)}`;
};
export const hsPerson = (x, y, s, colour) =>
  hsAt(x, y, hsDot(0, -22, 3.6, '#e8b48c') + hsPath('M-3.7 -22.6a3.7 3.7 0 0 1 7.4 0q-3 -1.6 -7.4 0Z', '#4a3427') + hsPath('M-3.6 -17.5q3.6 -1.8 7.2 0l.6 9h-8.4Z', colour) + hsLine('M-1 -9L-3.6 -.6M1.2 -9L3.8 -.6', '#33415c', 2.5) + hsLine('M-3.2 -16L-5.6 -10.5M3.2 -16L6 -11.5', colour, 1.9), s);
export const hsSteam = (d, n) => hsLine(d, n ? '#cdd6e4' : '#9fb0c2', 1.1, 'class="hr-steam"');
/** The hands of a clock at the hour of day, kept on time by hrpTickClock. */
export const hsHands = (x, y, hour, minute, colour, now) => {
  const [h, m] = hrpClockAngles(now);
  return `<g transform="translate(${x} ${y})"><path class="hs-hour" d="M0 0V${-hour}" stroke="${colour}" stroke-width="2.2" stroke-linecap="round" transform="rotate(${h})"/><path class="hs-minute" d="M0 0V${-minute}" stroke="${colour}" stroke-width="1.5" stroke-linecap="round" transform="rotate(${m})"/><circle r="1.7" fill="${HS_TONE.red}"/></g>`;
};
export function hrpClockAngles(now) {
  const m = now.getMinutes();
  return [((now.getHours() % 12) + m / 60) * 30, m * 6];
}
/** Moves the clocks of the header (Journal, Settings) to the time it is; touches the page once a minute only. */
export function hrpTickClock(root) {
  const [h, m] = hrpClockAngles(new Date());
  for (const [cls, angle] of [['hs-hour', h], ['hs-minute', m]]) {
    for (const hand of root?.querySelectorAll?.(`.${cls}`) || []) {
      if (hand.getAttribute('transform') !== `rotate(${angle})`) hand.setAttribute('transform', `rotate(${angle})`);
    }
  }
}

// One small sign per family of rules, centred, about 12 px.
const HS_SIGNS = {
  plug: (c) => hsLine('M-2.5 -5v3M2.5 -5v3M-4 -2h8v2.5a4 4 0 0 1 -8 0ZM0 4.5V6.5', c, 1.4),
  lamp: (c) => hsPath('M-2.5 -5.5h5l2.3 5.5h-9.6Z', c) + hsLine('M0 0v6M-2.5 6h5', c, 1.3),
  robot: (c) => hsDot(0, 0, 5, 'none', `stroke="${c}" stroke-width="1.4"`) + hsDot(0, -1, 1.5, c) + hsLine('M-3 3h6', c, 1),
  lock: (c) => hsRect(-4, -1, 8, 6.5, c, 1.2) + hsLine('M-2.5 -1v-2a2.5 2.5 0 0 1 5 0v2', c, 1.4),
  bell: (c) => hsPath('M-4.5 3c1.5 -1.5 1 -3.5 1.2 -5a3.4 3.4 0 0 1 6.6 0c.2 1.5 -.3 3.5 1.2 5Z', c) + hsDot(0, 5, 1.3, c),
  appliance: (c) => hsRect(-4.5, -5.5, 9, 11, 'none', 1, `stroke="${c}" stroke-width="1.3"`) + hsDot(0, 1, 2.6, 'none', `stroke="${c}" stroke-width="1.2"`) + hsLine('M-2.8 -3.4h2.5', c, 1.1),
  drop: (c) => hsPath('M0 -6s4.5 5 4.5 8a4.5 4.5 0 0 1 -9 0c0 -3 4.5 -8 4.5 -8Z', c),
  shutter: (c) => hsRect(-5, -5.5, 10, 2, c) + hsLine('M-4 -2h8M-4 .5h8M-4 3h8M-4 5.5h8', c, 1.2),
  remote: (c) => hsRect(-3, -6, 6, 12, 'none', 1.5, `stroke="${c}" stroke-width="1.3"`) + hsDot(0, -2.6, 1.4, c) + hsDot(0, 1.6, 1.1, c),
};
export const hsSign = (family, colour, x, y, s = 1) => hsAt(x, y, HS_SIGNS[family](colour), s);
