// ---------- presence simulation: the evening as it goes, and the ones before (the card and the panel's Activity tab) ----------
import { hrCount, hrLang, hrT } from "./core.js";
import { hrRoomKind } from "./house-scene.js";
import { hrHourCycle } from "./rings.js";
import { hrEsc } from "./subscription.js";

const HR_ROOM_ICONS = { bed: 'mdi:bed', bath: 'mdi:shower', office: 'mdi:desk', kitchen: 'mdi:silverware-fork-knife', hall: 'mdi:door', living: 'mdi:sofa', other: 'mdi:lightbulb-outline' };
const HR_HOUR = 3600;

/** Seconds since midnight as a time of day, on the clock set in the user's profile. */
export function hrClock(hass, seconds) {
  const s = ((Math.round(seconds) % 86400) + 86400) % 86400;
  return new Date(s * 1000).toLocaleTimeString(hass?.locale?.language || undefined, { hour: '2-digit', minute: '2-digit', timeZone: 'UTC', ...hrHourCycle(hass) });
}
const hrWeekday = (hass, day) => new Date(`${day}T12:00:00Z`).toLocaleDateString(hass?.locale?.language || undefined, { weekday: 'long', timeZone: 'UTC' });

/** The presence_sim rule to show: `id`, else one running, else the first. */
export function hrSimRule(data, id) {
  const rules = (data?.rules || []).filter((r) => r.type === 'presence_sim' && r.simulation);
  return id ? rules.find((r) => r.id === id) : rules.find((r) => r.attributes?.running) || rules[0];
}

/** What the drawings read in Home Assistant's states, as one text: drawn again when it changes. */
export const hrSimStates = (rules, states) => rules.flatMap((r) => Object.keys(r.simulation?.rooms || {})).map((e) => states?.[e]?.state).join();

/** The name of a light: its room, with its own name when the room has several (or none). */
function hrSimNames(hass, rooms) {
  const own = (light) => hass?.states?.[light]?.attributes?.friendly_name || light;
  const count = {};
  for (const room of Object.values(rooms)) if (room) count[room] = (count[room] || 0) + 1;
  return (light) => {
    const room = rooms[light];
    if (!room) return own(light);
    return count[room] > 1 ? `${room} · ${own(light)}` : room;
  };
}

function hrSimRow(hass, sim, light, now, failing, ours) {
  const t = (key, vars) => hrT(hass, key, vars);
  const clock = (s) => hrClock(hass, s);
  const mine = sim.today.filter((r) => r.light === light);
  const current = mine.filter((r) => r.closed === undefined).at(-1);
  const segments = [];
  for (const r of mine) {
    // Late, or not at all: from the start of the period to when it lit at last (or its end).
    if (r.reason) segments.push(['fail', r.start, r.spans[0]?.[0] ?? Math.min(r.closed ?? now, r.end)]);
    for (const [a, b] of r.spans) segments.push(['done', a, b ?? Math.max(a, Math.min(now, r.end))]);
  }
  const on = Boolean(current?.spans.length) && current.spans.at(-1)[1] === null;
  // On, but not by the rule (already on, or turned on again by someone): it will not turn it off.
  const stays = on && (current.hand || (ours !== undefined && !ours.includes(light)));
  const ahead = (sim.plan[light] || []).filter(([, b]) => b > now && !((current?.hand || stays) && b <= current.end));
  for (const [a, b] of ahead) segments.push(['plan', current ? Math.max(a, now) : a, b]);
  const state = hass?.states?.[light]?.state;
  // Within a period while the simulation does not run: nothing happened, the period is what was planned.
  const next = ahead.find(([a]) => a > now || !current);
  const spans = mine.flatMap((r) => r.spans).filter(([, b]) => b !== null);
  const last = spans.at(-1);
  const was = last ? t('sim_was_on', { from: clock(last[0]), to: clock(last[1]) }) : '';
  let row;
  if (failing.includes(light) || (on && state === 'unavailable')) {
    const reason = on ? 'unavailable' : current?.reason;
    row = ['bad', t(`sim_${reason || 'no_answer'}`), !on && current?.tries > 1 ? hrCount(hass, 'sim_tries', current.tries) : ''];
  } else if (on) row = ['on', t('sim_on'), stays ? t('sim_stays') : t('sim_until', { time: clock(current.end) })];
  else if (current?.hand) row = ['off', t('sim_by_hand'), was];
  else if (current) row = ['off', t('sim_at', { time: clock(current.start) }), ''];
  else if (next) row = ['off', t('sim_at', { time: clock(next[0]) }), was];
  else row = ['off', t(mine.length ? 'sim_over' : 'sim_none'), was];
  return { light, kind: hrRoomKind(`${sim.rooms[light] || ''} ${light}`), state: row[0], line: row[1], sub: row[2], lit: state === 'on', retry: failing.includes(light), next: next?.[0] > now ? next[0] : undefined, segments };
}

/** Everything shown of a presence_sim rule now. */
export function hrSim(hass, rule, now = Date.now()) {
  const sim = rule.simulation;
  const at = Math.max(0, Math.min(86400, now / 1000 - sim.midnight));
  const name = hrSimNames(hass, sim.rooms);
  const failing = rule.attributes?.failing || [];
  const rows = Object.keys(sim.rooms).map((light) => ({ ...hrSimRow(hass, sim, light, at, failing, rule.attributes?.lit), name: name(light) }));
  const times = rows.flatMap((r) => r.segments.flatMap(([, a, b]) => [a, b]));
  const from = times.length ? Math.floor(Math.min(...times) / HR_HOUR) : 18;
  const to = Math.max(from + 1, times.length ? Math.ceil(Math.max(...times) / HR_HOUR) : 24);
  const yesterday = new Date(Date.parse(sim.day) - 86400000).toISOString().slice(0, 10);
  return {
    rule,
    rows,
    at,
    from,
    to,
    name,
    running: Boolean(rule.attributes?.running),
    away: sim.away,
    when: sim.when,
    bad: rows.filter((r) => r.state === 'bad'),
    lit: rows.filter((r) => r.lit),
    next: rows.filter((r) => r.next !== undefined).sort((a, b) => a.next - b.next)[0],
    started: sim.today.length > 0,
    past: sim.past,
    last: sim.past[0]?.day === yesterday ? sim.past[0] : null,
  };
}

/** The rooms of the house drawn above: lit as their lights really are. */
export function hrSimHouse(sim) {
  const rooms = new Map();
  for (const r of sim.rows) {
    const key = sim.rule.simulation.rooms[r.light] || r.light;
    const room = rooms.get(key) || { kind: r.kind, lit: false, bad: false };
    room.lit ||= r.lit;
    room.bad ||= r.state === 'bad';
    rooms.set(key, room);
  }
  return [...rooms.values()];
}

const hrSimIcon = (kind, state) => `<span class="simico ${state}"><ha-icon icon="${HR_ROOM_ICONS[kind]}"></ha-icon></span>`;

/** A row per light: what it does now, and its evening on a common time line. */
export function hrSimRows(hass, sim) {
  const span = (sim.to - sim.from) * HR_HOUR;
  const pos = (s) => `${(((s - sim.from * HR_HOUR) / span) * 100).toFixed(2)}%`;
  const now = sim.at >= sim.from * HR_HOUR && sim.at <= sim.to * HR_HOUR ? `<i class="simnow" style="left:${pos(sim.at)}"></i>` : '';
  const label = { done: 'sim_done', plan: 'sim_planned', fail: 'sim_failed' };
  // Every row keeps the room of the button, so that the hours stay under one another.
  const ghost = sim.rows.some((r) => r.retry) ? `<span class="btn sm ghost" aria-hidden="true">${hrEsc(hrT(hass, 'sim_retry'))}</span>` : '';
  const rows = sim.rows.map((r) => {
    const bars = r.segments
      .map(([k, a, b]) => `<span class="simbar ${k}" style="left:${pos(a)};width:${(((b - a) / span) * 100).toFixed(2)}%" title="${hrEsc(`${hrT(hass, label[k])} · ${hrClock(hass, a)}–${hrClock(hass, b)}`)}"></span>`)
      .join('');
    const retry = r.retry ? `<button class="btn sm" data-sim-retry="${hrEsc(r.light)}" data-sim-rule="${hrEsc(sim.rule.id)}">${hrEsc(hrT(hass, 'sim_retry'))}</button>` : ghost;
    return `<div class="simrow ${r.state}">${hrSimIcon(r.kind, r.lit && r.state !== 'bad' ? 'on' : r.state)}<div class="simtxt"><div class="tname">${hrEsc(r.name)}</div><div class="tstate">${hrEsc(r.line)}</div>${r.sub ? `<div class="sub small">${hrEsc(r.sub)}</div>` : ''}</div><div class="simtrack">${bars}${now}</div><div class="simact">${retry}</div></div>`;
  });
  const step = Math.max(1, Math.ceil((sim.to - sim.from) / 8));
  const ticks = [];
  for (let h = sim.from; h <= sim.to; h += step) ticks.push(`<span style="left:${pos(h * HR_HOUR)}">${h % 24} h</span>`);
  const legend = Object.entries(label).map(([k, key]) => `<span><i class="simbar ${k}"></i>${hrEsc(hrT(hass, key))}</span>`).join('');
  return `<div class="sim">${rows.join('')}<div class="simrow simaxis"><div class="simticks">${ticks.join('')}</div><div class="simact">${ghost}</div></div><div class="simlegend">${legend}</div></div>`;
}

const hrSimScore = (hass, night) => hrT(hass, 'sim_score', { done: night.done, total: night.total });
const hrSimMissed = (hass, sim, f) => `${sim.name(f.light)} · ${hrT(hass, 'sim_at', { time: hrClock(hass, f.start) })} · ${hrT(hass, `sim_${f.reason || 'no_answer'}`)}`;

/** Last night: its score as the title, then what did not light; `open`: the evenings before it too. */
export function hrSimPast(hass, sim, open) {
  if (!sim.past.length) return null;
  const night = sim.last || sim.past[0];
  const title = `${sim.last ? hrT(hass, 'sim_last') : hrWeekday(hass, night.day)} · ${hrSimScore(hass, night)}`;
  const button = sim.past.length > 1 ? `<button class="btn sm" data-sim-history aria-expanded="${Boolean(open)}">${hrEsc(hrT(hass, 'sim_history'))}</button>` : '';
  const missed = night.failed.map((f, i) => {
    const kind = hrRoomKind(`${sim.rule.simulation.rooms[f.light] || ''} ${f.light}`);
    return `<div class="simrow past">${hrSimIcon(kind, 'bad')}<div class="simtxt"><div class="tname">${hrEsc(sim.name(f.light))}</div><div class="tstate bad">${hrEsc(hrT(hass, 'sim_failed'))} · ${hrEsc(`${hrClock(hass, f.start)}–${hrClock(hass, f.end)}`)}</div><div class="sub small">${hrEsc(hrT(hass, `sim_${f.reason || 'no_answer'}`))}</div></div><div class="simact">${i ? '' : button}</div></div>`;
  });
  if (!missed.length) missed.push(`<div class="simrow past"><span class="simico ok"><ha-icon icon="mdi:check"></ha-icon></span><div class="simtxt"><div class="tname">${hrEsc(hrT(hass, 'sim_perfect'))}</div>${night.from === null ? '' : `<div class="sub small">${hrEsc(`${hrClock(hass, night.from)}–${hrClock(hass, night.to)}`)}</div>`}</div><div class="simact">${button}</div></div>`);
  const nights = open
    ? sim.past
        .filter((p) => p !== night)
        .map((p) => `<li><span class="simdot ${p.failed.length ? 'bad' : 'ok'}"></span><div class="simtxt"><div class="tname">${hrEsc(hrWeekday(hass, p.day))}</div><div class="sub small">${hrEsc(p.failed.length ? p.failed.map((f) => hrSimMissed(hass, sim, f)).join(', ') : `${hrClock(hass, p.from)}–${hrClock(hass, p.to)}`)}</div></div><b>${hrEsc(hrSimScore(hass, p))}</b></li>`)
        .join('')
    : '';
  return { title, body: `<div class="sim">${missed.join('')}${nights ? `<ul class="simnights">${nights}</ul>` : ''}</div>` };
}

export const HR_SIM_CSS = `
  .sim { container-type: inline-size; display: flex; flex-direction: column; gap: 8px; }
  .simrow { display: grid; grid-template-columns: 40px minmax(120px, 150px) 1fr minmax(0, auto); gap: 12px; align-items: center; padding: 12px 14px; border-radius: 10px; background: var(--hr-tile); }
  .simrow.past { grid-template-columns: 40px 1fr auto; }
  .simico { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; color: var(--secondary-text-color); box-shadow: inset 0 0 0 1px var(--divider-color); --mdc-icon-size: 22px; }
  .simico.on { background: #ffe7a3; color: #8a5a00; box-shadow: 0 0 0 3px rgba(255, 215, 122, .33); }
  .simico.bad { background: var(--hr-amber-bg); color: var(--hr-amber); box-shadow: none; }
  .simico.ok { background: var(--hr-green-bg); color: var(--hr-green); box-shadow: none; }
  .simtxt { min-width: 0; flex: 1; }
  .simtxt .tstate { color: var(--secondary-text-color); white-space: normal; }
  .simrow.on .tstate { color: var(--hr-green); }
  .simrow.bad .tstate, .simtxt .tstate.bad { color: var(--hr-amber); }
  .simtrack { position: relative; height: 22px; border-radius: 7px; background: color-mix(in srgb, var(--primary-text-color, #212121) 5%, transparent); box-shadow: inset 0 0 0 1px var(--divider-color); }
  .simbar { border-radius: 4px; box-sizing: border-box; }
  .simtrack .simbar { position: absolute; top: 4px; bottom: 4px; min-width: 3px; }
  .simbar.done { background: #eda71c; }
  .simbar.plan { border: 1.5px dashed #b98a2c; background: rgba(237, 167, 28, .11); }
  .simbar.fail { background: repeating-linear-gradient(135deg, #dc5a3c 0 3px, rgba(220, 90, 60, .27) 3px 6px); }
  .simnow { position: absolute; top: -4px; bottom: -4px; width: 2px; margin-left: -1px; border-radius: 1px; background: var(--primary-text-color); }
  .simact { display: flex; justify-content: flex-end; }
  .simact .btn { min-height: 32px; }
  .simact .ghost { visibility: hidden; }
  .simaxis .ghost { min-height: 0; height: 0; border-top: 0; border-bottom: 0; }
  .simtxt .tstate.bad::first-letter { text-transform: uppercase; }
  .simaxis { padding: 0 14px; background: none; }
  .simticks { grid-column: 3; position: relative; height: 14px; font-size: 11px; color: var(--secondary-text-color); }
  .simticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .simlegend { display: flex; flex-wrap: wrap; gap: 4px 16px; padding: 0 14px; font-size: 12px; color: var(--secondary-text-color); }
  .simlegend span { display: inline-flex; align-items: center; gap: 6px; }
  .simlegend .simbar { width: 18px; height: 10px; }
  .simnights { margin: 0; }
  .simnights li { display: flex; gap: 10px; align-items: flex-start; padding: 9px 14px; font-size: 13px; }
  .simnights b { white-space: nowrap; font-size: 12px; }
  .simnights .tname::first-letter { text-transform: uppercase; }
  .simdot { width: 9px; height: 9px; margin-top: 5px; border-radius: 50%; flex: none; background: var(--hr-green); }
  .simdot.bad { background: var(--hr-amber); }
  .sim .small { font-size: 12px; line-height: 16px; }
  /* Narrow (a card, a phone): the time line under the text. */
  @container (max-width: 520px) {
    .simrow { grid-template-columns: 40px 1fr auto; gap: 10px 12px; }
    .simrow .simtrack { grid-column: 1 / -1; grid-row: 2; }
    .simaxis .simticks { grid-column: 1 / -1; }
    .simact .ghost, .simaxis .simact { display: none; }
  }
`;
