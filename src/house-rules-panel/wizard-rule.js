// ---------- the rule wizard: the rule being written (reading, writing, checking it, its YAML), without the page ----------
import { HRP_WIZARD } from "./wizard-types.js";

// A dotted path; a press may have a dot in its name, written %2E there.
const hrwKeys = (path) => path.split('.').map((key) => key.replaceAll('%2E', '.'));
export const hrwKey = (name) => String(name).replaceAll('.', '%2E');

/** The value at `path` (`trigger.entity_id`, `plugs.0.power`), or undefined. */
export const hrwGet = (rule, path) => hrwKeys(path).reduce((at, key) => (at === null || typeof at !== 'object' ? undefined : at[key]), rule);

/** Whether two rules say the same, whatever the order of their keys (an option taken away, then put back). */
export function hrwSame(a, b) {
  const sorted = (value) => (hrwIsMap(value) ? Object.fromEntries(Object.keys(value).sort().map((k) => [k, sorted(value[k])])) : Array.isArray(value) ? value.map(sorted) : value);
  return JSON.stringify(sorted(a)) === JSON.stringify(sorted(b));
}

const hrwEmpty = (value) => value === undefined || value === null || value === '' || (Array.isArray(value) ? !value.length : typeof value === 'object' && !Object.keys(value).length);

/** Sets the value at `path`; an empty one is taken away, with the mapping it leaves empty. */
export function hrwSet(rule, path, value) {
  const keys = hrwKeys(path);
  const last = keys.pop();
  const parents = [rule];
  for (const key of keys) {
    const at = parents.at(-1);
    if (at[key] === null || typeof at[key] !== 'object') at[key] = {};
    parents.push(at[key]);
  }
  if (!hrwEmpty(value)) parents.at(-1)[last] = value;
  else {
    delete parents.at(-1)[last];
    for (let i = keys.length - 1; i >= 0; i--) if (hrwEmpty(parents[i + 1]) && !Array.isArray(parents[i + 1]) && !Array.isArray(parents[i])) delete parents[i][keys[i]];
  }
  return rule;
}

/** A duration of a rule (seconds, "00:05:00" or "00:05") in seconds; null when it is written otherwise. */
export function hrwSeconds(value) {
  if (typeof value === 'number') return value;
  const m = /^(-?)(\d+):(\d\d)(?::(\d\d))?$/.exec(String(value ?? ''));
  if (m) return (m[1] ? -1 : 1) * (Number(m[2]) * 3600 + Number(m[3]) * 60 + Number(m[4] || 0));
  return /^\d+$/.test(String(value ?? '')) ? Number(value) : null;
}
export function hrwHms(seconds) {
  const s = Math.max(0, Math.round(seconds));
  return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, '0')).join(':');
}
/** A duration as read in a sentence: "10 s", "5 min", "1 h 30". */
export function hrwSpan(seconds) {
  if (seconds < 60) return `${seconds} s`;
  if (seconds < 3600) return seconds % 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60}` : `${seconds / 60} min`;
  const m = Math.floor((seconds % 3600) / 60);
  return `${Math.floor(seconds / 3600)} h${m ? ` ${String(m).padStart(2, '0')}` : ''}`;
}
/** An offset from the sun, in minutes: a number is minutes there, not seconds. */
export const hrwOffset = (value) => (typeof value === 'number' ? value : hrwSeconds(value) === null ? null : Math.round(hrwSeconds(value) / 60));

/** A time of day: "18:00" as written, or the seconds since midnight YAML 1.1 reads in an unquoted 18:00:00. */
export const hrwTime = (value) => (typeof value === 'number' ? hrwHms(value).slice(0, 5) : String(value ?? '').slice(0, 5));

export const hrwList = (value) => (hrwEmpty(value) ? [] : [].concat(value));
const hrwTexts = (value) => hrwList(value).every((x) => typeof x === 'string');
const hrwPlain = (value) => value === undefined || ['string', 'number'].includes(typeof value);

/** The one simple thing a press does ([what, entity]), or null when it does more: that is written in YAML. */
export function hrwPress(press) {
  const [first, ...more] = Object.entries(press || {});
  if (!first || more.length) return null;
  const [what, value] = first;
  if (what === 'ack') return value === true ? ['ack', ''] : null;
  if (!['toggle', 'turn_on', 'turn_off', 'scene', 'script'].includes(what) || hrwList(value).length > 1) return null;
  return [what, hrwList(value)[0] || ''];
}

// Whether a control can show the value the rule has: one written otherwise (a list with options of its own...) is kept
// as it is, and changed in YAML.
const HRW_FITS = {
  entity: hrwPlain,
  entities: hrwTexts,
  respect: hrwTexts,
  dur: (v) => v === undefined || hrwSeconds(v) !== null,
  offset: (v) => v === undefined || hrwOffset(v) !== null,
  color: (v) => v === undefined || (Array.isArray(v) && v.length === 3),
  windows: (v) => hrwList(v).every((w) => w && typeof w === 'object' && Object.keys(w).every((k) => ['start', 'end'].includes(k))),
  plugs: (v) => hrwList(v).every((p) => p && typeof p === 'object' && Object.keys(p).every((k) => ['entity_id', 'power'].includes(k))),
  groups: (v) => hrwList(v).every(hrwIsMap),
  presses: () => true,
  bool: (v) => v === undefined || typeof v === 'boolean',
};
export const hrwFits = (field, value) => (value === null ? false : (HRW_FITS[field.k] || hrwPlain)(value));

export const hrwFields = (type) => ['devices', 'settings', 'more'].flatMap((part) => HRP_WIZARD[type][part].map((field) => ({ ...field, part })));

/** What the rule holds that no field of its type shows: kept as it is. */
export function hrwOthers(rule) {
  const shown = hrwFields(rule.type).map((field) => field.f);
  const out = [];
  for (const [key, value] of Object.entries(rule)) {
    if (['id', 'type', 'name', 'enabled', 'dry_run'].includes(key) || shown.includes(key)) continue;
    if (!shown.some((f) => f.startsWith(`${key}.`))) out.push(key);
    else for (const inner of Object.keys(value || {})) if (!shown.includes(`${key}.${inner}`)) out.push(`${key}.${inner}`);
  }
  return out;
}

/** The labels of what the rule still lacks. */
export function hrwMissing(rule) {
  const spec = HRP_WIZARD[rule.type];
  const label = (path) => hrwFields(rule.type).find((field) => field.f === path)?.l;
  const has = (path) => !hrwEmpty(hrwGet(rule, path));
  const out = spec.need.filter((group) => !group.some(has)).map((group) => label(group[0]));
  for (const [key, other] of Object.entries(spec.with || {})) if (has(key) && !has(other)) out.push(label(other));
  if (hrwList(rule.plugs).some((plug) => !plug.entity_id || !plug.power)) out.push('wf_plugs');
  if (hrwList(rule.groups).some((g) => !g.name || !g.power || !g.command || !(g.signal || rule.signal))) out.push('wf_gd_groups');
  if (rule.type === 'button_press' && Object.values(rule.presses || {}).some((p) => hrwPress(p) && !['ack'].includes(hrwPress(p)[0]) && !hrwPress(p)[1])) out.push('wf_presses');
  if (hrwList(rule.windows).some((w) => !w.start || !w.end)) out.push(label('windows') || 'wf_windows');
  return [...new Set(out)];
}

/** The rule as it is saved: a routine without a time of its own to open (or close) does not. */
export function hrwClean(rule) {
  const out = structuredClone(rule);
  if (out.type === 'cover_schedule') {
    for (const [key, times] of [['close', ['sunset', 'at', 'dark_below']], ['open', ['sunrise', 'at', 'on_wake']]]) if (out[key] && !times.some((k) => k in out[key])) delete out[key];
  }
  return out;
}

/** An id for a new rule: its type and what it acts on, then a number when it is taken. */
export function hrwId(rule, taken) {
  const what = HRP_WIZARD[rule.type].say.what?.split('|').map((path) => hrwList(hrwGet(rule, path))[0]).find(Boolean);
  const thing = String(what?.entity_id || what?.name || what || '').split('.').at(-1);
  const plain = thing.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^_+|_+$/g, '');
  const id = `${rule.type}${plain ? `_${plain}` : ''}`.slice(0, 60);
  let out = id;
  for (let n = 2; taken.includes(out); n++) out = `${id}_${n}`;
  return out;
}

// ---------- the rule as YAML ----------
// Read as text by every YAML parser without quotes: not a word YAML gives another meaning (on, no, null...), no number.
const HRW_PLAIN = /^(?!(?:y|n|yes|no|on|off|true|false|null)$)[\p{L}_](?:[\p{L}\p{N}_./ -]*[\p{L}\p{N}_])?$/iu;
const hrwScalar = (value) => (typeof value === 'string' && HRW_PLAIN.test(value) ? value : JSON.stringify(value));
const hrwIsMap = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const hrwInner = (value) => value !== null && typeof value === 'object';

function hrwLines(map, pad) {
  return Object.entries(map).flatMap(([name, value]) => {
    const key = `${pad}${hrwScalar(name)}:`;
    if (!hrwInner(value) || hrwEmpty(value)) return [`${key} ${hrwScalar(value)}`];
    if (hrwIsMap(value)) return [key, ...hrwLines(value, `${pad}  `)];
    // A colour stays on its line; the rest one by one, a mapping between braces.
    if (value.every((x) => typeof x === 'number')) return [`${key} [${value.join(', ')}]`];
    return [key, ...value.map((x) => `${pad}  - ${hrwIsMap(x) && Object.values(x).every((v) => !hrwInner(v)) ? `{${Object.entries(x).map(([k, v]) => `${hrwScalar(k)}: ${hrwScalar(v)}`).join(', ')}}` : hrwScalar(x)}`)];
  });
}

/** The rule as YAML: its id, name and type first. */
export function hrwYaml(rule) {
  const { id, name, type, ...rest } = rule;
  return `${hrwLines({ ...(id ? { id } : {}), ...(name ? { name } : {}), type, ...rest }, '').join('\n')}\n`;
}
