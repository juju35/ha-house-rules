import { HRP_BACKOFF_TYPES, HRP_BACKOFFS, HRP_PAUSE_ACTIONS, HRP_PAUSES, HRP_ROOM_COVER_CLASSES, HRP_ROOM_FILTERS, HRP_ROOM_LABELS, HRP_ROOM_LISTS, HRP_ROOM_SECTIONS, HRP_WEEKDAYS } from "./constants.js";
import { HRP_RESULT_TONE, HRP_TEMPLATES, HRP_TYPES, hrpAddPress, hrpCopyText, hrpEsc, hrpGetKey, hrpHasPress, hrpSeconds, hrpSetButton, hrpSetKey, hrs } from "./helpers.js";
import { houseRulesPanelFold } from "./fold.js";
import { hrLive } from "../shared/live.js";
import { HOUSE_RULES_PHONE_CSS } from "./phone.js";
import { HRP_CSS } from "./styles.js";
import { HRP_YAML_CSS } from "./yaml-tab.js";
import { HRP_DIM_CSS, hrpDimRules } from "./dimming.js";
import { HRP_POWER_CSS, hrpShedRules } from "./power-tab.js";
import { HRP_WIZARD_CSS } from "./wizard.js";
import { hrpTickClock } from "./scene-kit.js";
import { HRP_SCENE_CSS, hrpLastNight, hrpRoomStates, hrpScene, hrpSims } from "./scenes.js";
import { HRP_STRINGS } from "./i18n/strings.js";

// Contrast (ha-* charter: soft-shadowed cards): the cards stand out from the page and their rows from the cards, in a
// light theme (deeper soft shadow, rows tinted from the text colour) as in a dark one (cards raised a step with a thin
// edge). An adopted stylesheet, so it survives every render and comes after the panel's own styles.
const HA_PANEL_CONTRAST_CSS = `:host { --ha-card-box-shadow:0 1px 3px rgba(31,35,40,.10), 0 12px 30px rgba(47,111,222,.16); --secondary-background-color:color-mix(in srgb, var(--primary-text-color, #1f2328) 7%, var(--card-background-color, #fff)); --hr-tile:var(--secondary-background-color); }
:host(.contrast-dark) { --card-background-color:color-mix(in srgb, #fff 12%, var(--primary-background-color, #111)); --ha-card-background:var(--card-background-color); --secondary-background-color:color-mix(in srgb, #fff 19%, var(--primary-background-color, #111)); --ha-card-box-shadow:inset 0 0 0 1px rgba(255,255,255,.08), 0 10px 26px rgba(0,0,0,.45); }
.card { box-shadow:var(--ha-card-box-shadow); }`;

/** Applies the contrast stylesheet once the shadow root exists, and follows Home Assistant's dark mode. */
function haPanelContrast(el, hass) {
  el.classList?.toggle("contrast-dark", Boolean(hass?.themes?.darkMode));
  const root = el.shadowRoot;
  if (el._contrastSheet) return;
  if (!root) {
    // The shadow root comes with the first render: try again right after it
    setTimeout(() => el.shadowRoot && !el._contrastSheet && haPanelContrast(el, hass), 0);
    return;
  }
  try {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(HA_PANEL_CONTRAST_CSS);
    root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet];
    el._contrastSheet = sheet;
  } catch (_err) {
    // No constructable stylesheet (tests): the panel keeps its own styles
  }
}

export class HouseRulesPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._data = undefined;
    this._ui = { tab: 'activity', filter: null, editing: null, wizard: null, search: '', jfilter: 'all', pausing: null, rooms: null, settings: null, room: null, secs: new Set(), moved: new Set() };
    // The configuration the drafts of the Rooms and Settings tabs were made from, as text.
    this._bases = {};
    this._roomStates = '';
  }

  set hass(hass) {
    haPanelContrast(this, hass);
    const first = !this._hass;
    const dark = this.dark;
    this._hass = hass;
    if (first) this._subscribe();
    else if (dark !== this.dark) this._followTheme();
    else this._followRooms();
  }

  /** Drawn in English until its language file is in (scripts/i18n-split.mjs), then again in that language. */
  languageLoaded() {
    this._render();
  }

  set route(route) {
    const tab = (route?.path || '').replace(/^\//, '').split('/')[0];
    if (tab && this.t('tabs')[tab] && tab !== this._ui.tab) {
      this._ui.tab = tab;
      this._ui.editing = null;
      this._ui.wizard = null;
      this._render();
    }
  }

  // Home Assistant's narrow layout (sidebar hidden): the menu button opens it.
  set narrow(value) {
    if (Boolean(value) === this._narrow) return;
    this._narrow = Boolean(value);
    this.shadowRoot?.querySelector('.page')?.classList.toggle('narrow', this._narrow);
  }
  set panel(_v) {}

  connectedCallback() {
    if (this._hass && !this._unsub) this._subscribe();
    this._tick ||= setInterval(() => this.tickRings(), 1000);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._tick = null;
    this._unsub?.();
    this._unsub = null;
    this._fold?.detach();
    this._fold = null;
  }

  /** The top bar folds on scroll into one bar with the tabs as icon pills (see houseRulesPanelFold). */
  _attachFold(folded = false) {
    this._fold?.detach();
    this._fold = houseRulesPanelFold(this, {
      top: '.hdr',
      tabs: '.tabs',
      tab: '.tab',
      key: (b) => b.dataset.tab,
      icons: {
        activity: 'mdi:pulse',
        power: 'mdi:transmission-tower',
        rules: 'mdi:format-list-checks',
        rooms: 'mdi:floor-plan',
        journal: 'mdi:history',
        suggestions: 'mdi:lightbulb-outline',
        yaml: 'mdi:code-tags',
        settings: 'mdi:cog',
      },
      badge: '.cnt',
      name: '.hdr .ttl',
      sub: '.hdr .sub',
      icon: '.hdr .ico',
      status: '.hdr .pill',
      acts: '.hdr .row .rbtn',
      accent: '#4f46e5',
      folded,
      menu: () => ({ hass: this._hass, narrow: this._narrow, show: Boolean(this._narrow) }),
    });
  }

  _subscribe() {
    if (!window.__houseRulesShared) {
      const url = new URL(`./house-rules-cards.js${new URL(import.meta.url).search}`, import.meta.url).href;
      import(url).then(() => this._render());
    }
    this._unsub = hrLive(this._hass.connection, (data) => {
      const before = this._data?.source?.modified;
      this._data = data;
      const y = this._ui.yaml;
      if (y && data?.source?.modified !== before && y.text === y.original) this._ui.yaml = null;
      // Not under an entity picker being used (a redraw would close it): drawn once it is left.
      if (this.shadowRoot.activeElement?.closest?.('.picker')) {
        this._ui.later = true;
        return;
      }
      this._render();
    });
  }

  // ---------- helpers ----------
  t(key, vars = {}) {
    const lang = this._hass?.locale?.language || 'en';
    const table = HRP_STRINGS[lang] || HRP_STRINGS[lang.split('-')[0]] || HRP_STRINGS.en;
    let text = table[key] ?? HRP_STRINGS.en[key];
    if (text === undefined) text = hrs() ? hrs().t(this._hass, key) : key;
    if (typeof text === 'string') for (const [k, v] of Object.entries(vars)) text = text.replace(`{${k}}`, () => v);
    return text;
  }

  count(key, n, none) {
    if (!n && none) return this.t(none);
    return this.t(n === 1 ? `${key}_one` : `${key}_other`, { n });
  }

  get dark() {
    return Boolean(this._hass?.themes?.darkMode);
  }

  tone(name) {
    const set = hrs().tones[this.dark ? 'dark' : 'light'];
    return set[name] || set.grey;
  }

  icon(icon, tone, size = 40) {
    const [fg, bg] = this.tone(tone);
    return `<div class="ico" style="width:${size}px;height:${size}px;background:${bg};color:${fg}"><ha-icon icon="${icon}"></ha-icon></div>`;
  }

  // Unsaved changes: a bar of its own under the tab, sticky at the bottom so it stays in reach (as on System Hub).
  // `moved`: what it edits changed elsewhere meanwhile, and saving would replace that.
  saveBar(reset, save, resetLabel = this.t('cancel'), moved = false) {
    const warn = moved ? `<span class="sub small" style="color:var(--hr-amber)">${hrpEsc(this.t('changed_elsewhere'))}</span>` : '';
    return `<div class="savebar" role="region" aria-label="${hrpEsc(this.t('unsaved'))}"><div class="grow"><div>${hrpEsc(this.t('unsaved'))}</div>${warn}</div><button class="btn" data-action="${reset}">${hrpEsc(resetLabel)}</button><button class="btn primary" data-action="${save}">${hrpEsc(this.t('save'))}</button></div>`;
  }

  pill(text, tone) {
    const [fg, bg] = this.tone(tone);
    return `<span class="pill" style="background:${bg};color:${fg}"><span class="dot"></span>${hrpEsc(text)}</span>`;
  }

  time(ts) {
    if (!ts) return '';
    // The clock as set in the user's profile: 24 h, 12 h, or the language's.
    const format = this._hass?.locale?.time_format;
    const cycle = format === '24' ? { hourCycle: 'h23' } : format === '12' ? { hour12: true } : {};
    return new Date(ts * 1000).toLocaleTimeString(this._hass?.locale?.language || undefined, {
      hour: '2-digit',
      minute: '2-digit',
      ...cycle,
    });
  }

  dur(seconds) {
    return hrs().duration(seconds);
  }

  ws(msg) {
    return this._hass.connection.sendMessagePromise(msg);
  }

  toast(message) {
    this.dispatchEvent(new CustomEvent('hass-notification', { detail: { message }, bubbles: true, composed: true }));
  }

  /** A tab opens on its own page: a rule being written or changed is left. */
  go(tab) {
    if (this._ui.wizard && tab === 'rules' && this._ui.tab === tab) return this.closeWizard();
    this._ui.tab = tab;
    this._ui.editing = null;
    this._ui.wizard = null;
    this._ui.show = null;
    this._ui.search = '';
    history.replaceState(null, '', `/house-rules/${tab}`);
    this._render();
  }

  // ---------- render ----------
  _render() {
    if (!this._hass || !hrs()) return;
    const focus = this.shadowRoot.activeElement;
    const keep = focus?.id ? { id: focus.id, start: focus.selectionStart, end: focus.selectionEnd } : null;
    const d = this._data;
    if (d) this._followDrafts();
    const elsewhere = this._shown !== undefined && this._shown !== this._ui.tab;
    this._shown = this._ui.tab;
    let content;
    if (d === undefined) content = '<div class="empty">…</div>';
    else if (d === null) content = '<div class="empty">House Rules is not loaded.</div>';
    else content = this[`tab_${this._ui.tab}`]();
    const folded = this.hasAttribute('pf-folded');
    this._keepHeight();
    this._phone?.();
    // In place: what shows the same keeps its focus and its scroll. Another tab is another <main>, drawn whole.
    hrpDraw(
      this.shadowRoot,
      `<style>${HRP_CSS}${HRP_YAML_CSS}${HRP_POWER_CSS}${HRP_DIM_CSS}${HRP_WIZARD_CSS}${hrs().animCss}${hrs().sim.css}${HRP_SCENE_CSS}${HOUSE_RULES_PHONE_CSS}</style><div class="page${this._narrow ? ' narrow' : ''}" style="${this.vars()}">${this.top()}<main data-shown="${this._ui.tab}">${content}</main>${this.dialog()}</div>`,
    );
    this.bind();
    const bar = this.shadowRoot.querySelector?.('.hdr');
    if (!this._fold || bar !== this._foldBar) this._attachFold(folded);
    this._foldBar = bar;
    if (this._ui.tab === 'rooms' && d) this.mountPickers();
    if (elsewhere) this._toTop();
    if (this._ui.show) this._showNew();
    if (keep) {
      const el = this.shadowRoot.getElementById(keep.id);
      if (el && el !== this.shadowRoot.activeElement) {
        el.focus({ preventScroll: true });
        if (el.setSelectionRange && keep.start != null) el.setSelectionRange(keep.start, keep.end);
      }
    }
  }

  // Another tab starts at its top, not where the one before was scrolled.
  _toTop() {
    if (this.getBoundingClientRect?.().top < 0) this.scrollIntoView({ block: 'start', behavior: 'instant' });
  }

  /** Whether the part `sel` is under the part `after` (a phone) rather than beside it. */
  _under(sel, after) {
    const [part, before] = [sel, after].map((x) => this.shadowRoot.querySelector(x)?.getBoundingClientRect());
    return Boolean(part && before && part.top >= before.bottom);
  }

  /** Goes to the part `sel` when it is under the part `after`, out of sight. */
  _reveal(sel, after) {
    if (!this._under(sel, after)) return;
    const calm = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    this.shadowRoot.querySelector(sel).scrollIntoView({ block: 'start', behavior: calm ? 'auto' : 'smooth' });
  }

  // The drafts of the Rooms and Settings tabs, when the configuration changed elsewhere (house_rules.yaml, another
  // window): one with nothing changed in it is made again; one being edited stays, and its bar says so.
  _followDrafts() {
    this.wzFollow();
    for (const [key, clean] of [
      ['rooms', (v) => this.cleanRooms(v)],
      ['settings', (v) => this.cleanSettings(v)],
    ]) {
      this._ui.moved.delete(key);
      const base = this._bases[key];
      const now = JSON.stringify(this._data[key] || {});
      if (!this._ui[key] || base === undefined || base === now) continue;
      const mine = JSON.stringify(clean(this._ui[key]));
      if ([base, now].some((text) => JSON.stringify(clean(JSON.parse(text))) === mine)) this._ui[key] = null;
      else this._ui.moved.add(key);
    }
  }

  /** The draft of `rooms` or `settings`: a copy of the configuration, made when it is first needed. */
  _draft(key) {
    if (!this._ui[key]) {
      this._bases[key] = JSON.stringify(this._data[key] || {});
      this._ui[key] = JSON.parse(this._bases[key]);
    }
    return this._ui[key];
  }

  // The page keeps its height until the next frame: the entity pickers of the Rooms tab come in after the rest, and the
  // page measured meanwhile, shorter, would move its scroll position.
  _keepHeight() {
    if (!this.style || !globalThis.requestAnimationFrame) return;
    this.style.minHeight = `${this.offsetHeight}px`;
    cancelAnimationFrame(this._heightFrame);
    this._heightFrame = requestAnimationFrame(() => {
      this.style.minHeight = '';
    });
  }

  vars() {
    const n = this.dark;
    return `--hr-sky:${n ? '#1E2533' : '#EEF2F8'};--hr-ground:${n ? '#4B5563' : '#C9CED6'};--hr-tile:${n ? 'color-mix(in srgb, #fff 5%, var(--primary-background-color, #111))' : '#F7F8FA'};--hr-red:${this.tone('red')[0]};--hr-red-bg:${this.tone('red')[1]};--hr-amber:${this.tone('amber')[0]};--hr-amber-bg:${this.tone('amber')[1]};--hr-green:${this.tone('green')[0]};--hr-green-bg:${this.tone('green')[1]};--hr-accent:${this.tone('indigo')[0]};`;
  }

  /** The header's drawing for the tab shown (scenes.js). */
  scene() {
    const states = this._hass?.states || {};
    this._roomStates = this._followed();
    // A presence simulation being written: the house as it would look at the time shown.
    const evening = this._ui.tab === 'rules' && this._ui.wizard?.rule && this.wzSim();
    if (evening) return hrpScene('activity', { d: this._data, n: this.dark, states, sims: [evening], name: (e) => this.friendly(e) });
    const sims = this._ui.tab === 'activity' ? hrpSims(this._data).map((r) => hrs().sim.read(this._hass, r)) : [];
    return hrpScene(this._ui.tab, { d: this._data, n: this.dark, states, sims, yaml: this._ui.yaml, name: (e) => this.friendly(e) });
  }

  /** What the tab shown draws from Home Assistant's states: the house of the header (Rooms, the presence simulation). */
  _followed() {
    const states = this._hass?.states || {};
    if (this._ui.tab === 'rooms') return hrpRoomStates(this._data?.rooms, states);
    if (this._ui.tab === 'rules') return this._ui.wizard ? this.wzStates(states) : '';
    return this._ui.tab === 'activity' ? hrs().sim.states(hrpSims(this._data), states) : '';
  }

  /** The house follows the lights, the presence and the shutters, without a new page. */
  _followRooms() {
    if (!this._data || !hrs() || this._followed() === this._roomStates) return;
    // Not under an entity picker being used: once it is left.
    if (this._ui.wizard && this.shadowRoot.activeElement?.closest?.('.picker')) {
      this._ui.later = true;
      return;
    }
    this._drawScene();
  }

  /** Switched between light and dark: a field being used keeps its text and its caret. */
  _followTheme() {
    if (!this.shadowRoot.activeElement?.closest?.('input, textarea, select, .picker')) {
      this._render();
      return;
    }
    this.shadowRoot.querySelector('.page')?.setAttribute('style', this.vars());
    this._drawScene();
  }

  /** The header's drawing followed: the page drawn again in place, where the drawing alone differs. */
  _drawScene() {
    if (this.shadowRoot.querySelector('.hr-scene')) this._render();
  }

  top() {
    const d = this._data || {};
    const alerts = d.alerts?.length || 0;
    const timers = d.timers?.length || 0;
    const sub = this.t('subtitle', {
      rules: d.rules?.length || 0,
      alerts: this.count('alerts', alerts, 'no_alert'),
      timers: this.count('timers', timers, 'no_timer'),
    });
    // The lights the presence simulation could not turn on
    const failing = (d.rules || []).reduce((n, r) => n + (r.type === 'presence_sim' ? r.attributes?.failing?.length || 0 : 0), 0);
    const status = alerts ? this.pill(this.count('alerts', alerts), 'red') : failing ? this.pill(this.count('sim_check', failing), 'amber') : this.pill(this.t('all_good'), 'green');
    // The Load shedding tab only once a rule watches a limit.
    const tabs = Object.entries(this.t('tabs'))
      .filter(([k]) => k !== 'power' || hrpShedRules(d).length || hrpDimRules(d).length || this._ui.tab === 'power')
      .map(
        ([k, label]) =>
          `<button class="tab ${k === this._ui.tab ? 'on' : ''}" data-tab="${k}" role="tab" aria-selected="${k === this._ui.tab}">${hrpEsc(label)}</button>`,
      )
      .join('');
    return `<header class="hdr">${this.scene()}<div class="hdrc"><button class="rbtn menu" data-action="menu" aria-label="Menu"><ha-icon icon="mdi:menu"></ha-icon></button>${this.icon('house-rules:emblem', alerts ? 'red' : 'indigo')}<div class="grow"><div class="ttl" style="font-size:20px;line-height:24px">House Rules</div><div class="sub">${hrpEsc(sub)}</div></div><div class="row">${status}${this.masterSwitch(d)}<button class="rbtn" data-action="reload" aria-label="${this.t('reload')}" title="${this.t('reload')}"><ha-icon icon="mdi:refresh"></ha-icon></button><button class="rbtn" data-action="new" aria-label="${this.t('new_rule')}" title="${this.t('new_rule')}"><ha-icon icon="mdi:plus"></ha-icon></button></div></div></header><nav class="tabs" role="tablist">${tabs}</nav>`;
  }

  // A block of a tab: a card with its icon and its title in small capitals, as on Smart Comfort.
  box(icon, title, body, extra = '') {
    return `<section class="card box"><h2 class="ch"><ha-icon icon="${icon}"></ha-icon><span>${hrpEsc(title)}</span>${extra}</h2>${body}</section>`;
  }

  // A state, on a light face of its own colour.
  tint(text, tone) {
    return `<span class="tint" style="--c:${this.tone(tone)[0]}">${hrpEsc(text)}</span>`;
  }

  ruleLine(r) {
    let text = this.t(`state.${r.state}`);
    if (r.blocked) text = this.t(`blocked.${r.blocked}`);
    if (r.state === 'snoozed' && r.snoozed_until) text = this.t('paused_until', { time: this.time(r.snoozed_until) });
    if (r.state === 'backoff' && r.backoff_until) {
      const entity = this._hass?.states?.[r.backoff_entity]?.attributes?.friendly_name || r.backoff_entity || '';
      text = this.t('backoff_until', { entity, time: this.time(r.backoff_until) });
    }
    if (r.detail) text += ` · ${r.detail}`;
    return text;
  }

  // The master switch, in the top bar: off, no rule acts.
  masterSwitch(d) {
    const on = d.master !== false;
    return `<span class="master" title="${hrpEsc(this.t('master_help'))}"><span class="mlabel">${hrpEsc(this.t('master'))}</span><label class="sw"><input type="checkbox" data-master ${on ? 'checked' : ''} aria-label="${hrpEsc(this.t('master'))}"><span></span></label></span>`;
  }

  // A rule paused or stepping back: Resume; else Pause, which opens its durations.
  pauseButtons(r) {
    if (r.state === 'disabled') return '';
    if (r.state === 'snoozed' || r.state === 'backoff') return `<button class="btn sm" data-unsnooze="${hrpEsc(r.id)}">${this.t('resume')}</button>`;
    return `<button class="btn sm" data-pause="${hrpEsc(r.id)}" aria-expanded="${this._ui.pausing === r.id}">${this.t('pause')}</button>`;
  }

  // The durations of a pause, at the top of the rule's row.
  pauseMenu(r) {
    if (this._ui.pausing !== r.id) return '';
    const chips = HRP_PAUSES.map((m) => `<button class="chip" data-pause-for="${hrpEsc(r.id)}|${m}">${hrpEsc(m < 60 ? `${m} min` : `${m / 60} h`)}</button>`).join('');
    return `<div class="pausemenu" role="group" aria-label="${hrpEsc(this.t('pause_for', { name: r.name }))}"><span class="sub small">${hrpEsc(this.t('pause_for', { name: r.name }))}</span><div class="chips">${chips}</div><button class="rbtn plain" data-pause="" aria-label="${this.t('close')}"><ha-icon icon="mdi:close"></ha-icon></button></div>`;
  }

  // presence_sim: the evening of each light, then what last night missed.
  simSection(r) {
    const shared = hrs().sim;
    const sim = shared.read(this._hass, r);
    const source = r.attributes.source ? ` · ${this.t(`sim_${r.attributes.source}`)}` : '';
    const past = hrpLastNight(r) ? shared.past(this._hass, sim, this._ui.simHistory) : null;
    const tonight = sim.running || sim.started ? this.box('mdi:home-lightbulb-outline', `${r.name}${source}`, shared.rows(this._hass, sim)) : '';
    return `${tonight}${past ? this.box('mdi:weather-night', past.title, past.body) : ''}`;
  }

  // An appliance's cycle: its ring (estimated end), or its icon.
  cycleTile(c) {
    const ring = c.ends && c.total ? this.ring({ ends: c.ends, total: c.total }) : this.icon('mdi:washing-machine', c.phase === 'done' ? 'red' : 'blue', 64);
    let line;
    if (c.phase === 'done') line = this.t('cycle_done_at', { time: this.time(c.done_at) });
    else if (c.ends) line = this.t('cycle_ends', { pct: c.progress ?? 0, time: this.time(c.ends) });
    else line = this.t('cycle_learning', { n: c.learnt || 0 });
    const parts = [];
    if (c.energy_kwh) parts.push(`${c.energy_kwh.toFixed(2)} kWh`);
    if (c.cost != null && c.energy_kwh) parts.push(c.cost.toFixed(2));
    parts.push(this.count('cycles', c.cycles || 0));
    const care = c.maintenance_in != null ? `<div class="sub small">${hrpEsc(this.count('maintenance_in', c.maintenance_in))}</div>` : '';
    return `<div class="crow">${ring}<div class="grow"><div class="tname">${hrpEsc(c.name)}</div><div class="tstate" style="color:${this.tone(c.phase === 'done' ? 'red' : 'blue')[0]}">${hrpEsc(line)}</div><div class="sub small">${hrpEsc(parts.join(' · '))}</div>${care}</div></div>`;
  }

  // "12 actions · 1.4 kWh saved": what the rule did since its statistics started.
  ruleStats(r) {
    const st = r.stats || {};
    const parts = [];
    if (st.count) parts.push(this.count('stat_actions', st.count));
    if (st.kwh >= 0.01) parts.push(this.t('stat_kwh', { kwh: st.kwh.toFixed(2) }));
    return parts.length ? ` · ${hrpEsc(parts.join(' · '))}` : '';
  }

  ring(timer, size = 64) {
    const left = Math.max(0, timer.ends - Date.now() / 1000);
    const pct = Math.max(0, Math.min(1, left / timer.total));
    const { r, c } = hrs().ring;
    return `<div data-ring-ends="${timer.ends}" data-ring-total="${timer.total}" style="position:relative;width:${size}px;height:${size}px;flex:none"><svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 64 64"><circle cx="32" cy="32" r="${r}" fill="none" stroke="var(--divider-color)" stroke-width="6"/><circle class="arc" cx="32" cy="32" r="${r}" fill="none" stroke="${this.tone('amber')[0]}" stroke-width="6" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${(c * (1 - pct)).toFixed(1)}" transform="rotate(-90 32 32)"/></svg><div class="ringlabel">${this.dur(left)}</div></div>`;
  }

  tickRings() {
    hrs()?.tickRings?.(this.shadowRoot);
    hrpTickClock(this.shadowRoot);
  }

  journalRow(e, wide = false) {
    const tone = HRP_RESULT_TONE[e.result] || 'grey';
    const icon = hrs().icons[e.type] || 'mdi:information-outline';
    if (!wide)
      return `<li>${this.icon(icon, tone, 32)}<div class="grow"><div class="lname">${hrpEsc(e.name || e.rule || '')}</div><div class="sub small">${hrpEsc(e.detail)}</div></div><span class="when">${this.time(e.ts)}</span></li>`;
    return `<div class="jrow"><span class="when">${this.time(e.ts)}</span>${this.icon(icon, tone, 32)}<div class="jname"><div class="lname">${hrpEsc(e.name || e.rule || '')}</div><div class="sub small">${hrpEsc(this.t(`type.${e.type}`))} · ${hrpEsc(e.action)}</div></div><div class="jwhat sub small">${hrpEsc(e.detail)}</div><div class="jres">${this.pill(this.t(`result.${e.result}`), tone)}</div></div>`;
  }

  // ---------- tab: activity ----------
  tab_activity() {
    const d = this._data;
    const alerts = (d.alerts || [])
      .map(
        (a) =>
          `<div class="banner">${this.icon(hrs().icons[a.type] || 'mdi:alarm-light-outline', 'red')}<div class="grow"><div class="tname wrap">${hrpEsc(a.name)}</div><div class="sub">${hrpEsc(a.detail || '')}${a.attributes?.levels ? ` · ${a.attributes.level}/${a.attributes.levels}` : ''}</div></div><div class="row"><button class="btn" data-snooze="${hrpEsc(a.id)}">${this.t('snooze15')}</button><button class="btn red" data-ack="${hrpEsc(a.id)}">${this.t('acknowledge')}</button></div></div>`,
      )
      .join('');
    const timers = (d.timers || [])
      .map(
        (t) =>
          `<div class="crow">${this.ring(t)}<div class="grow"><div class="tname">${hrpEsc(t.name)}</div><div class="sub small">${hrpEsc(t.entity_id)}</div><div class="row" style="margin-top:8px"><button class="btn sm" data-extend="${hrpEsc(t.entity_id)}">${this.t('extend')}</button><button class="btn sm" data-off="${hrpEsc(t.entity_id)}">${this.t('turn_off')}</button></div></div></div>`,
      )
      .join('');
    const lit = (d.presence || [])
      .map((p) => {
        const lead = p.ends ? this.ring(p) : this.icon('mdi:motion-sensor', 'blue', 64);
        const state = p.ends ? '' : `<div style="margin-top:4px">${this.pill(this.t('rm_someone'), 'blue')}</div>`;
        const extend = p.ends ? `<button class="btn sm" data-presence-extend="${hrpEsc(p.rule)}">${this.t('extend')}</button>` : '';
        return `<div class="crow">${lead}<div class="grow"><div class="tname">${hrpEsc(p.room)}</div><div class="sub small">${hrpEsc((p.names || []).join(', '))}</div>${state}<div class="row" style="margin-top:8px">${extend}<button class="btn sm" data-presence-off="${hrpEsc(p.rule)}">${this.t('turn_off')}</button></div></div></div>`;
      })
      .join('');
    const watch = (d.rules || [])
      .filter((r) => r.state !== 'alert')
      .map((r) => {
        const tone = hrs().tone[r.state] || 'grey';
        const resume = r.state === 'snoozed' || r.state === 'backoff' ? this.pauseButtons(r) : '';
        return `<div class="wrow">${this.icon(hrs().icons[r.type], tone)}<div class="tname grow">${hrpEsc(r.name)}</div>${this.tint(this.ruleLine(r), tone)}${resume}</div>`;
      })
      .join('');
    const cycles = (d.cycles || []).map((c) => this.cycleTile(c)).join('');
    const sims = hrpSims(d).map((r) => this.simSection(r)).join('');
    const restored = d.restored && Date.now() / 1000 - d.restored.ts < 3600 ? `${this.pill(this.t('restored', { time: this.time(d.restored.ts) }), 'blue')}` : '';
    const off = d.master === false ? `<div class="note red"><ha-icon icon="mdi:pause-circle-outline"></ha-icon><b>${hrpEsc(this.t('master_off'))}</b></div>` : '';
    const latest = [...(d.journal || [])]
      .reverse()
      .slice(0, 8)
      .map((e) => this.journalRow(e))
      .join('');
    const main = `${off}${alerts ? this.box('mdi:bell-alert-outline', this.t('in_progress'), alerts) : ''}${sims}${this.box('mdi:eye-outline', this.t('watch'), watch)}`;
    const side = [
      timers && this.box('mdi:timer-outline', `${this.t('timers')} · ${(d.timers || []).length}`, timers, restored),
      cycles && this.box('mdi:washing-machine', `${this.t('cycles_title')} · ${(d.cycles || []).length}`, cycles),
      lit && this.box('mdi:motion-sensor', `${this.t('presence_lights')} · ${(d.presence || []).length}`, lit),
      this.box('mdi:history', this.t('latest'), `<ul>${latest}</ul><button class="link" data-tab="journal">${this.t('see_journal')}</button>`),
    ];
    return `<div class="split"><div class="sgrid"><div class="scol">${main}</div><div class="scol">${side.filter(Boolean).join('')}</div></div></div>`;
  }

  // ---------- tab: rules ----------
  tab_rules() {
    if (this._ui.wizard) return this.wizardView();
    const d = this._data;
    const src = d.source || {};
    let banner = '';
    if (src.error) {
      const where = `${(src.error.file || '').split('/').pop()}${src.error.line ? `:${src.error.line}` : ''}`;
      banner = `<div class="note red">${hrpEsc(this.t('yaml_invalid', { where, error: src.error.message }))}</div>`;
    } else if (src.last_reload && Date.now() / 1000 - src.last_reload.ts < 300 && src.last_reload.rules?.length) {
      banner = `<div class="note"><ha-icon icon="mdi:refresh"></ha-icon><b>${hrpEsc(this.t('reloaded', { file: 'house_rules.yaml', time: this.time(src.last_reload.ts), n: src.last_reload.rules.length }))}</b> · ${hrpEsc(src.last_reload.rules.join(', '))}</div>`;
    }
    const used = HRP_TYPES.filter((t) => (d.rules || []).some((r) => r.type === t));
    const chips = [
      `<button class="chip ${!this._ui.filter ? 'on' : ''}" data-filter="">${this.t('all')} · ${(d.rules || []).length}</button>`,
      ...used.map(
        (t) =>
          `<button class="chip ${this._ui.filter === t ? 'on' : ''}" data-filter="${t}">${hrpEsc(this.t(`type.${t}`))} · ${(d.rules || []).filter((r) => r.type === t).length}</button>`,
      ),
    ].join('');
    const rows = used
      .filter((t) => !this._ui.filter || this._ui.filter === t)
      .flatMap((t) => (d.rules || []).filter((r) => r.type === t))
      .map((r) => {
        const tone = hrs().tone[r.state] || 'grey';
        const sel = this._ui.editing?.previous_id === r.id;
        return `${this.pauseMenu(r)}<div class="rrow${sel ? ' sel' : ''}">${this.icon(hrs().icons[r.type], tone)}<div class="rwho"><div class="tname">${hrpEsc(r.name)}${r.dry_run ? ` ${this.pill(this.t('dry_run'), 'blue')}` : ''}</div><div class="sub small">${hrpEsc(r.id)}${this.ruleStats(r)}</div></div><div class="rtype sub">${hrpEsc(this.t(`type.${r.type}`))}</div><div class="rstate">${this.tint(this.ruleLine(r), tone)}</div><div class="acts"><button class="btn sm" data-test="${hrpEsc(r.id)}"><ha-icon icon="mdi:play" style="--mdc-icon-size:14px"></ha-icon>${this.t('test')}</button>${this.pauseButtons(r)}<label class="sw"><input type="checkbox" data-enable="${hrpEsc(r.id)}" ${r.state !== 'disabled' ? 'checked' : ''} aria-label="${hrpEsc(r.name)}"><span></span></label><button class="btn sm" data-edit="${hrpEsc(r.id)}">${this.t('edit')}</button></div></div>`;
      })
      .join('');
    const errors = Object.entries(d.errors || {})
      .map(([k, v]) => `<div class="note red"><b>${hrpEsc(k)}</b> · ${hrpEsc(v)}</div>`)
      .join('');
    return `<div class="stack">${banner}${errors}<div class="cols"><section class="main card box rules"><div class="chips">${chips}</div><div class="rtable">${rows || `<div class="empty">${this.t('new_rule')} +</div>`}</div></section>${this.editor()}</div></div>`;
  }

  // button_press: pick the event entity, then add the presses it sends (its event_types) to the YAML.
  buttonHelper(text) {
    if (!/^type:\s*button_press\s*$/m.test(text)) return '';
    const states = this._hass?.states || {};
    const events = Object.keys(states)
      .filter((id) => id.startsWith('event.'))
      .sort();
    if (!events.length) return `<div class="note">${hrpEsc(this.t('button_none'))}</div>`;
    const current = (text.match(/^button:\s*(\S+)\s*$/m) || [])[1] || '';
    const options = ['', ...events]
      .map((id) => `<option value="${hrpEsc(id)}" ${id === current ? 'selected' : ''}>${hrpEsc(id ? states[id].attributes.friendly_name || id : '—')}</option>`)
      .join('');
    const chips = (states[current]?.attributes?.event_types || [])
      .map((k) => {
        const has = hrpHasPress(text, k);
        return `<button class="chip ${has ? 'on' : 'dashed'}" data-press="${hrpEsc(k)}" ${has ? 'disabled' : ''}>${hrpEsc(k)}</button>`;
      })
      .join('');
    return `<label class="field"><span>${hrpEsc(this.t('button_entity'))}</span><select id="hrp-button">${options}</select></label>${chips ? `<div class="field"><span>${hrpEsc(this.t('button_presses'))}</span><div class="chips">${chips}</div></div>` : ''}`;
  }

  // The 2.0.0 options as pickers: stepping back on manual control, a timer run out during a restart.
  optionHelper(kind, text) {
    const out = [];
    if (HRP_BACKOFF_TYPES.includes(kind)) {
      const current = hrpGetKey(text, 'manual_backoff');
      const options = ['', ...HRP_BACKOFFS]
        .map((v) => `<option value="${v}" ${v === current ? 'selected' : ''}>${hrpEsc(v ? this.dur(hrpSeconds(v)) : this.t('ed_backoff_none'))}</option>`)
        .join('');
      out.push(`<label class="field"><span>${hrpEsc(this.t('ed_backoff'))}</span><select data-opt="manual_backoff">${options}</select></label>`);
    }
    if (kind === 'auto_off') {
      const current = hrpGetKey(text, 'expired_on_restart') || 'turn_off';
      const options = ['turn_off', 'restart'].map((v) => `<option value="${v}" ${v === current ? 'selected' : ''}>${hrpEsc(this.t(`ed_restart_${v}`))}</option>`).join('');
      out.push(`<label class="field"><span>${hrpEsc(this.t('ed_restart'))}</span><select data-opt="expired_on_restart">${options}</select></label>`);
    }
    return out.join('');
  }

  editor() {
    const e = this._ui.editing;
    if (!e) return '';
    const kind = (e.text.match(/^type:\s*(\w+)/m) || [])[1];
    const types = HRP_TYPES.map((t) => `<option value="${t}" ${t === kind ? 'selected' : ''}>${hrpEsc(this.t(`type.${t}`))}</option>`).join('');
    const locked = this._data?.source?.error;
    return `<aside class="card side editor"><div class="row"><div class="grow"><div class="ttl">${hrpEsc(e.previous_id || this.t('new_rule'))}</div><div class="sub">${this.t('rule_yaml')}</div></div><button class="rbtn" data-action="close" aria-label="${this.t('close')}"><ha-icon icon="mdi:close"></ha-icon></button></div>${!e.previous_id ? `<label class="field"><span>Type</span><select id="hrp-type">${types}</select></label>` : ''}${locked ? '' : this.buttonHelper(e.text)}${locked ? '' : this.optionHelper(kind, e.text)}<label class="field"><span>YAML</span><textarea id="hrp-yaml" spellcheck="false" ${locked ? 'disabled' : ''}>${hrpEsc(e.text)}</textarea></label>${e.error ? `<div class="note red">${hrpEsc(e.error)}</div>` : ''}<div class="row end">${e.previous_id ? `<button class="btn red" data-action="delete">${this.t('delete')}</button>` : ''}<button class="btn" data-action="close">${this.t('cancel')}</button><button class="btn primary" data-action="save" ${locked ? 'disabled' : ''}>${this.t('save')}</button></div></aside>`;
  }

  // ---------- tab: rooms ----------
  // As on Smart Comfort's Rooms tab: the rooms on the left, each with its live state and the rules that use it, and the
  // sheet of the one picked: its sections (filled ones shown, empty ones offered as "+" chips), Home Assistant entity
  // pickers.
  tab_rooms() {
    const rooms = this.draftRooms();
    const entries = Object.entries(rooms);
    const picked = this.shownRoom();
    const unavailable = entries.reduce((n, [, room]) => n + this.roomUnavailable(room).length, 0);
    const fold = picked && this.roomSections(picked).some((s) => !this._ui.secs.has(`${picked}|${s.key}|folded`));
    const head = `<section class="card pad stack"><div class="row wrap">${this.icon('mdi:floor-plan', 'amber')}<div class="grow" style="flex-basis:220px"><div class="row wrap"><div class="ttl">${this.t('tabs').rooms}</div>${unavailable ? this.pill(this.count('rm_unavailable', unavailable), 'amber') : ''}</div><div class="sub small">${this.t('rooms_help')}</div></div>${fold ? `<button class="btn" data-action="rooms-collapse">${this.t('rm_collapse')}</button>` : ''}<button class="btn primary" data-action="rooms-discover">${this.t('rm_discover')}</button></div><p class="sub small" style="margin:0">${this.t('rm_discover_help')}</p></section>`;
    const items = entries.map(([name, room], i) => this.roomItem(name, room, i, name === picked)).join('');
    const free = this.freeAreas(rooms);
    const foot = `<section class="card freeareas">${free.length ? `<span class="sub small">${this.t('rm_areas_unused')}</span>` : ''}${free.map((a) => `<button class="chip" data-add-area="${hrpEsc(a.area_id)}">+ ${hrpEsc(a.name)}</button>`).join('')}<button class="chip dashed" data-action="add-room">+ ${this.t('rm_other_room')}</button></section>`;
    const sheet = picked ? this.roomSheet(picked, rooms[picked], Object.keys(rooms).indexOf(picked), entries.length) : '';
    const dirty = JSON.stringify(this.cleanRooms()) !== JSON.stringify(this.cleanRooms(this._data.rooms));
    return `<div class="stack">${head}<div class="roomb"><div class="rlist">${items}${foot}</div>${sheet}</div>${dirty ? this.saveBar('reset-rooms', 'save-rooms', undefined, this._ui.moved.has('rooms')) : ''}</div>`;
  }

  /** The room of the sheet: the one picked, else the first. */
  shownRoom() {
    const names = Object.keys(this.draftRooms());
    return names.includes(this._ui.room) ? this._ui.room : names[0];
  }

  /** Shows a room's sheet; with the sheet under the list (a phone), the page goes to it. */
  showRoom(name) {
    this._ui.room = name;
    this._render();
    this._reveal('.room', '.rlist');
  }

  draftRooms() {
    return this._draft('rooms');
  }

  // The values of a field of a room as a list ("lights" merges `light` and `lights`).
  roomValues(room, f) {
    if (f === 'lights') return [room.light, ...[].concat(room.lights || [])].filter((v) => v != null);
    return [].concat(room[f] ?? []);
  }

  setRoomValues(room, f, values) {
    if (f === 'lights') delete room.light;
    const list = HRP_ROOM_LISTS.includes(f);
    if (!values.length) delete room[f];
    else room[f] = list ? values : values[0];
  }

  roomEntities(room) {
    const ids = [...this.roomValues(room, 'lights'), ...this.roomValues(room, 'opening'), ...this.roomValues(room, 'presence'), ...this.roomValues(room, 'covers')];
    for (const f of ['illuminance', 'climate']) if (room[f]) ids.push(room[f]);
    for (const nap of room.naps || []) if (typeof nap === 'string') ids.push(nap);
    return ids.filter(Boolean);
  }

  roomUnavailable(room) {
    return this.roomEntities(room).filter((e) => ['unavailable', 'unknown', undefined].includes(this._hass.states[e]?.state));
  }

  // The rules that use a room: its presence_light and cover_schedule rules, the doorbells flashing its lights, the vacuum
  // rules when it has what they read.
  roomUsers(name, room) {
    const rules = this._data.raw?.rules || [];
    const lights = this.roomValues(room, 'lights').length;
    const openings = this.roomValues(room, 'opening').length;
    const users = rules.filter(
      (r) =>
        (['presence_light', 'cover_schedule'].includes(r.type) && r.room === name) ||
        (r.type === 'doorbell' && [].concat(r.rooms || []).includes(name)) ||
        (r.type === 'vacuum_follow' && lights) ||
        (r.type === 'vacuum_guard' && openings),
    );
    const pausing = (room.naps || []).length ? rules.filter((r) => [].concat(r.respect || []).includes('nap')).length : 0;
    return { users, pausing };
  }

  roomBadges(name, room) {
    const st = (e) => this._hass.states[e];
    const out = [];
    if (this.roomValues(room, 'presence').some((e) => st(e)?.state === 'on')) out.push(this.pill(this.t('rm_someone'), 'blue'));
    if ((this._data.conditions?.napping || []).includes(name)) out.push(this.pill(this.t('rm_napping'), 'amber'));
    const open = this.roomValues(room, 'opening').find((e) => st(e)?.state === 'on');
    if (open) out.push(this.pill(this.t('rm_open', { name: this.friendly(open) }), 'red'));
    const missing = this.roomUnavailable(room).length;
    if (missing) out.push(this.pill(this.count('rm_unavailable', missing), 'amber'));
    return out.join('');
  }

  friendly(entity) {
    return this._hass.states[entity]?.attributes?.friendly_name || entity;
  }

  // The Home Assistant area of a room: the one set, else the one of its name.
  roomArea(name, room) {
    return this._hass.areas?.[room.area] || Object.values(this._hass.areas || {}).find((a) => a.name.toLowerCase() === name.toLowerCase());
  }

  roomSections(name) {
    const room = this.draftRooms()[name];
    return HRP_ROOM_SECTIONS.filter((s) => this.sectionFilled(room, s) || this._ui.secs.has(`${name}|${s.key}`));
  }

  roomItem(name, room, i, on) {
    const { users, pausing } = this.roomUsers(name, room);
    const icons = HRP_ROOM_SECTIONS.filter((s) => this.sectionFilled(room, s))
      .map((s) => {
        const n = s.fields ? s.fields.reduce((k, f) => k + this.roomValues(room, f.f).filter(Boolean).length, 0) : (room.naps || []).length;
        return `<span class="ricon" title="${hrpEsc(this.t(`rm_${s.key}`))}"><ha-icon icon="${s.icon}"></ha-icon>${n > 1 ? n : ''}</span>`;
      })
      .join('');
    const meta = [users.length ? this.count('rm_rules', users.length) : '', pausing ? this.count('rm_pausing', pausing) : ''].filter(Boolean).join(' · ');
    return `<button class="ritem${on ? ' on' : ''}" data-pick-room="${i}" aria-current="${on}"><ha-icon icon="${hrpEsc(this.roomArea(name, room)?.icon || 'mdi:floor-plan')}"></ha-icon><span class="rname">${hrpEsc(name)}</span><span class="rmeta">${icons ? `<span class="ricons">${icons}</span>` : ''}${meta ? `<span class="sub small">${hrpEsc(meta)}</span>` : ''}${this.roomBadges(name, room)}</span></button>`;
  }

  roomSheet(name, room, i, total) {
    const area = this.roomArea(name, room);
    const { users, pausing } = this.roomUsers(name, room);
    const acts = `<div class="racts"><button class="rbtn plain" data-move-room="${i}|-1" ${i ? '' : 'disabled'} aria-label="${this.t('rm_up')}"><ha-icon icon="mdi:arrow-up"></ha-icon></button><button class="rbtn plain" data-move-room="${i}|1" ${i < total - 1 ? '' : 'disabled'} aria-label="${this.t('rm_down')}"><ha-icon icon="mdi:arrow-down"></ha-icon></button><button class="rbtn plain" data-remove-room="${i}" aria-label="${this.t('remove')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div>`;
    const areas = Object.values(this._hass.areas || {}).sort((a, b) => a.name.localeCompare(b.name));
    const used = users.length
      ? this.t('rm_used_by', { rules: users.map((r) => `<button class="link" data-edit="${hrpEsc(r.id)}">${hrpEsc(r.name || r.id)}</button>`).join(', ') })
      : this.t('rm_unused');
    const fields = `<div class="row wrap rfields"><label class="ffield grow"><span>${this.t('rm_name')}</span><input id="room-${i}-name" data-room-name="${i}" value="${hrpEsc(name)}"></label><label class="ffield grow"><span>${this.t('rm_area')}</span><select id="room-${i}-area" data-room-area="${i}"><option value="">${this.t('rm_area_none')}</option>${areas.map((a) => `<option value="${hrpEsc(a.area_id)}" ${a.area_id === (room.area || area?.area_id) ? 'selected' : ''}>${hrpEsc(a.name)}</option>`).join('')}</select></label></div><p class="sub small rhelp">${this.t('rm_name_help')} ${used}${pausing ? ` · ${hrpEsc(this.count('rm_pausing', pausing))}` : ''}</p>`;
    const shown = this.roomSections(name);
    const empty = HRP_ROOM_SECTIONS.filter((s) => !shown.includes(s));
    const sections = shown.map((s) => this.roomSection(name, room, i, s)).join('');
    const chips = empty.length ? `<div class="row wrap chips">${empty.map((s) => `<button class="chip dashed" data-open-sec="${i}|${s.key}">+ ${this.t(`rm_${s.key}`)}</button>`).join('')}</div>` : '';
    return `<section class="card room" aria-label="${hrpEsc(name)}">${acts}${fields}${sections}${chips}</section>`;
  }

  sectionFilled(room, s) {
    if (s.naps) return Boolean((room.naps || []).length);
    return s.fields.some((f) => this.roomValues(room, f.f).some(Boolean));
  }

  roomSection(name, room, i, s) {
    const key = `${name}|${s.key}`;
    const folded = this._ui.secs.has(`${key}|folded`);
    const summary = s.naps
      ? (room.naps || []).map((n) => (typeof n === 'string' ? this.friendly(n) : `${String(n.start).slice(0, 5)}–${String(n.end).slice(0, 5)}`)).join(', ')
      : s.fields.flatMap((f) => this.roomValues(room, f.f).filter(Boolean).map((e) => this.friendly(e))).join(', ');
    const head = `<button class="sechead" data-fold-sec="${i}|${s.key}" aria-expanded="${!folded}"><ha-icon icon="${s.icon}"></ha-icon><span class="grow">${this.t(`rm_${s.key}`)}</span><span class="sub small secsum">${hrpEsc(summary)}</span><ha-icon icon="mdi:chevron-${folded ? 'right' : 'down'}"></ha-icon></button>`;
    if (folded) return `<div class="sec">${head}</div>`;
    let body;
    if (s.naps) {
      const naps = (room.naps || [])
        .map((n, k) =>
          typeof n === 'string'
            ? `<div class="pickrow"><div class="picker" data-pick="${i}|naps|${k}"></div><button class="rbtn plain" data-del-nap="${i}|${k}" aria-label="${this.t('remove')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div>`
            : `<div class="pickrow nap"><label class="ffield"><span>${this.t('rm_nap_from')}</span><input type="time" data-nap="${i}|${k}|start" value="${hrpEsc(String(n.start).slice(0, 5))}"></label><label class="ffield"><span>${this.t('rm_nap_to')}</span><input type="time" data-nap="${i}|${k}|end" value="${hrpEsc(String(n.end).slice(0, 5))}"></label><span class="days">${HRP_WEEKDAYS.map((d, j) => `<button class="day ${(n.days || []).includes(d) ? 'on' : ''}" data-nap-day="${i}|${k}|${d}" aria-pressed="${(n.days || []).includes(d)}">${hrpEsc(this.weekday(j))}</button>`).join('')}</span><button class="rbtn plain" data-del-nap="${i}|${k}" aria-label="${this.t('remove')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div>`,
        )
        .join('');
      body = `${naps}<p class="sub small">${this.t('rm_nap_days_help')}</p><div class="row wrap chips"><button class="chip dashed" data-add-nap="${i}|slot">+ ${this.t('rm_nap')}</button><button class="chip dashed" data-add-nap="${i}|entity">+ ${this.t('rm_nap_schedule')}</button></div>`;
    } else {
      body = s.fields
        .map((f) => {
          const values = this.roomValues(room, f.f);
          const list = values.length ? values : [''];
          const pickers = list.map((_, k) => `<div class="pickrow"><div class="picker" data-pick="${i}|${f.f}|${k}"></div></div>`).join('');
          const add = f.list && values.some(Boolean) ? `<button class="chip dashed" data-add-value="${i}|${f.f}">+ ${this.t(f.label)}</button>` : '';
          return `<div class="flabel">${this.t(f.label)}</div>${pickers}${add}`;
        })
        .join('');
    }
    return `<div class="sec">${head}<div class="secbody">${body}</div></div>`;
  }

  weekday(j) {
    // 2024-01-01 is a Monday.
    return new Intl.DateTimeFormat(this._hass?.locale?.language || 'en', { weekday: 'short' }).format(new Date(2024, 0, 1 + j));
  }

  // After each draw of the Rooms tab: Home Assistant's entity pickers (a text field where there are none). Those that
  // stay only take the value of their field.
  mountPickers() {
    for (const box of this.shadowRoot.querySelectorAll('.picker[data-pick]')) {
      const [i, f, k] = box.dataset.pick.split('|');
      const [name, room] = Object.entries(this._ui.rooms)[Number(i)];
      const value = f === 'naps' ? room.naps[Number(k)] : this.roomValues(room, f)[Number(k)] || '';
      const filter = HRP_ROOM_FILTERS[f];
      const set = (v) => this.roomPick(Number(i), f, Number(k), v);
      let el = box.firstElementChild;
      if (el) {
        if (el.localName === 'ha-selector') el.hass = this._hass;
        if (el.value !== value && el !== this.shadowRoot.activeElement) el.value = value;
        continue;
      }
      if (customElements.get('ha-selector')) {
        el = document.createElement('ha-selector');
        el.hass = this._hass;
        el.selector = { entity: { filter } };
        el.value = value;
        el.addEventListener('value-changed', (ev) => set(ev.detail.value || ''));
      } else {
        el = document.createElement('input');
        el.className = 'cell';
        el.setAttribute('data-typed', '');
        el.value = value;
        el.placeholder = filter.map((x) => x.domain).join(' / ');
        el.setAttribute('aria-label', `${name} ${this.t(HRP_ROOM_LABELS[f])}`);
        el.addEventListener('change', () => set(el.value.trim()));
      }
      box.append(el);
    }
  }

  roomPick(i, f, k, value) {
    const room = Object.values(this._ui.rooms)[i];
    if (f === 'naps') {
      if (value) room.naps[k] = value;
      else room.naps.splice(k, 1);
    } else {
      const values = this.roomValues(room, f);
      values[k] = value;
      this.setRoomValues(room, f, values.filter(Boolean));
    }
    this._render();
  }

  // Rooms from the Home Assistant areas: what each area holds, by domain and device class (a room keeps what it has).
  areaRoom(areaId) {
    const ents = this._hass.entities || {};
    const devices = this._hass.devices || {};
    const room = { area: areaId };
    const add = (f, e) => {
      const values = this.roomValues(room, f);
      if (!values.includes(e)) this.setRoomValues(room, f, [...values, e]);
    };
    for (const [e, ent] of Object.entries(ents)) {
      if (ent.entity_category || ent.hidden) continue;
      if ((ent.area_id || devices[ent.device_id]?.area_id) !== areaId) continue;
      const domain = e.split('.')[0];
      const cls = this._hass.states[e]?.attributes?.device_class;
      for (const [f, filter] of Object.entries(HRP_ROOM_FILTERS)) {
        if (f === 'naps') continue;
        if (f === 'covers' && !HRP_ROOM_COVER_CLASSES.includes(cls)) continue;
        if (!filter.some((x) => x.domain === domain && (!x.device_class || x.device_class.includes(cls)))) continue;
        if (HRP_ROOM_LISTS.includes(f)) add(f, e);
        else room[f] ||= e;
      }
    }
    return room;
  }

  roomOfArea(rooms, area) {
    return Object.keys(rooms).find((n) => rooms[n].area === area.area_id || n.toLowerCase() === area.name.toLowerCase());
  }

  freeAreas(rooms) {
    return Object.values(this._hass.areas || {})
      .filter((a) => !this.roomOfArea(rooms, a))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  // Fills a room from its area: new values join, what is set stays.
  mergeArea(area) {
    const rooms = this.draftRooms();
    const found = this.areaRoom(area.area_id);
    const name = this.roomOfArea(rooms, area) || area.name;
    const room = (rooms[name] ||= {});
    room.area ||= area.area_id;
    for (const f of Object.keys(HRP_ROOM_FILTERS)) {
      if (f === 'naps') continue;
      const before = this.roomValues(room, f);
      const merged = [...new Set([...before, ...this.roomValues(found, f)])];
      if (merged.length > before.length) this.setRoomValues(room, f, merged);
    }
    return name;
  }

  // ---------- tab: journal ----------
  tab_journal() {
    const d = this._data;
    const today = new Date().toDateString();
    const journal = [...(d.journal || [])].reverse();
    const stat = (value, label) => `<div class="kpi"><b>${value}</b><span class="sub small">${hrpEsc(label)}</span></div>`;
    const stats = [
      stat(journal.filter((e) => new Date(e.ts * 1000).toDateString() === today).length, this.t('today')),
      stat((d.alerts || []).length, this.count('alerts', (d.alerts || []).length)),
      stat(journal.filter((e) => e.result === 'failed').length, this.t('failures')),
      stat(d.stats?.count || 0, this.t('actions_total')),
      stat(`${(d.stats?.kwh || 0).toFixed(2)} kWh`, this.t('energy_saved')),
    ].join('');
    const filters = {
      all: null,
      alerts: ['sensor_flash', 'leak_guard', 'vacuum_guard', 'cold_guard', 'departure_check'],
      plugs: ['keep_on', 'auto_off', 'standby_cut', 'load_shedding', 'grid_dimming'],
      lights: ['presence_light', 'presence_sim', 'vacuum_follow'],
      appliances: ['appliance_resume', 'cycle_done', 'cold_guard'],
      skipped: 'skipped',
      pauses: HRP_PAUSE_ACTIONS,
      failures: 'failed',
    };
    const labels = {
      all: this.t('all'),
      alerts: this.t('alerts'),
      plugs: this.t('plugs'),
      lights: this.t('lights'),
      appliances: this.t('appliances'),
      skipped: this.t('j_skipped'),
      pauses: this.t('j_pauses'),
      failures: this.t('failures'),
    };
    const chips = Object.keys(filters)
      .map((k) => `<button class="seg${this._ui.jfilter === k ? ' on' : ''}" aria-pressed="${this._ui.jfilter === k}" data-jfilter="${k}">${hrpEsc(labels[k])}</button>`)
      .join('');
    const f = filters[this._ui.jfilter];
    const q = this._ui.search.toLowerCase();
    const items = journal.filter((e) => {
      if (f === 'failed' && e.result !== 'failed') return false;
      if (f === 'skipped' && e.result !== 'skipped') return false;
      if (f === HRP_PAUSE_ACTIONS) return f.includes(e.action);
      if (Array.isArray(f) && !f.includes(e.type)) return false;
      return !q || `${e.name} ${e.rule} ${e.detail}`.toLowerCase().includes(q);
    });
    const days = {};
    for (const e of items) (days[new Date(e.ts * 1000).toLocaleDateString(this._hass.locale?.language)] ||= []).push(e);
    const tables = Object.entries(days)
      .map(([day, list]) => `<h2>${hrpEsc(day)}</h2><div>${list.map((e) => this.journalRow(e, true)).join('')}</div>`)
      .join('');
    const side = `<section class="card box jside"><input id="hrp-search" class="cell" placeholder="${this.t('search')}" value="${hrpEsc(this._ui.search)}" aria-label="${this.t('search')}"><div class="kpis">${stats}</div></section>`;
    return `<div class="split"><div class="sgrid journal">${side}<section class="card box"><div class="segs">${chips}</div>${tables || '<div class="empty">—</div>'}</section></div></div>`;
  }

  // ---------- tab: suggestions ----------
  /** A suggestion's title, and what it comes from. */
  suggestionText(s) {
    const name = (id) => this._hass?.states?.[id]?.attributes?.friendly_name || id;
    if (s.type === 'vacuum_follow') return [this.t('sg_vacuum', { name: name(s.entity_id) }), this.t('sg_vacuum_why', { n: s.count, sensor: name(s.sensor) })];
    if (s.type === 'auto_off') return [this.t('sg_auto_off', { name: name(s.entity_id), duration: this.dur(hrpSeconds(s.rule.duration)) }), this.t('sg_auto_off_why', { n: s.count, minutes: s.minutes })];
    return [this.t('sg_standby', { name: name(s.entity_id) }), this.t('sg_standby_why', { watts: s.watts, n: s.count, kwh: s.kwh_year })];
  }

  tab_suggestions() {
    const d = this._data;
    const list = d.suggestions || [];
    const cards = list
      .map((s) => {
        const [title, why] = this.suggestionText(s);
        return `<div class="card pad stack sugg">${this.pill(this.t(`type.${s.type}`), { auto_off: 'amber', vacuum_follow: 'blue' }[s.type] || 'green')}<div class="ttl">${hrpEsc(title)}</div><div class="sub small">${hrpEsc(why)}</div><pre class="code">${hrpEsc(s.yaml)}</pre><div class="row wrap"><button class="btn primary" data-sugg-create="${hrpEsc(s.id)}">${this.t('sg_create')}</button><button class="btn" data-sugg-dismiss="${hrpEsc(s.id)}">${this.t('sg_dismiss')}</button></div></div>`;
      })
      .join('');
    const head = `<section class="card pad stack"><div class="row wrap">${this.icon('mdi:lightbulb-outline', 'indigo')}<div class="grow" style="flex-basis:220px"><div class="ttl">${this.t('tabs').suggestions}</div><div class="sub small">${this.t('sg_help')}</div></div><button class="btn primary" data-action="suggest" ${this._ui.suggesting ? 'disabled' : ''}>${this.t(this._ui.suggesting ? 'sg_reading' : 'sg_analyze')}</button></div></section>`;
    return `<div class="stack">${head}${cards ? `<div class="suggs">${cards}</div>` : `<div class="empty">${this.t('sg_none')}</div>`}</div>`;
  }

  // ---------- tab: yaml: yaml-tab.js ----------

  // ---------- tab: settings ----------
  tab_settings() {
    const d = this._data;
    const src = d.source || {};
    const s = this._draft('settings');
    const row = (title, help, ctrl) =>
      `<div class="srow"><div class="grow" style="flex:1 1 300px"><div class="lname">${hrpEsc(title)}</div><div class="sub small">${hrpEsc(help)}</div></div>${ctrl}</div>`;
    const sourceBlock =
      src.mode === 'yaml'
        ? `<div class="srcbar">${this.pill(this.t('source_yaml'), 'indigo')}<code class="grow">${hrpEsc(src.path)}</code><span class="sub small">${src.modified ? hrpEsc(this.t('modified', { time: this.time(src.modified) })) : ''}${src.files?.length > 1 ? ` · ${src.files.length} files` : ''}</span><button class="btn sm" data-action="reload"><ha-icon icon="mdi:refresh" style="--mdc-icon-size:14px"></ha-icon>${this.t('reload')}</button></div>${src.error ? `<div class="note red">${hrpEsc(src.error.message)}</div>` : ''}<p class="sub small">${this.t('yaml_help')}</p>`
        : `<div class="srcbar">${this.pill(this.t('source_storage'), 'grey')}<span class="grow sub small">${this.t('switch_yaml_help')}</span><button class="btn primary" data-action="switch-yaml">${this.t('switch_yaml')}</button></div>`;
    const qh = s.quiet_hours || {};
    const dirty = this.settingsDirty();
    const proposals = this._ui.proposals;
    let importBody = `<button class="btn" data-action="analyze">${this.t('analyze')}</button>`;
    if (proposals) {
      importBody = proposals.length
        ? `${proposals
            .map(
              (p, i) =>
                `<label class="prow"><input type="checkbox" data-prop="${i}" ${p.checked ? 'checked' : ''}>${this.icon(hrs().icons[p.rule.type], 'indigo', 32)}<div class="grow"><div class="lname">${hrpEsc(p.rule.name || p.rule.id)}</div><div class="sub small">${hrpEsc(this.t(`type.${p.rule.type}`))} · ${hrpEsc(p.source === 'label' ? `label « ${p.label} »` : p.automation_entity || p.alias)}</div></div></label>`,
            )
            .join('')}<div class="row end"><button class="btn primary" data-action="import">${this.t('import_selected', { n: proposals.filter((p) => p.checked).length })}</button></div>`
        : `<div class="sub">${this.t('nothing_found')}</div>`;
    }
    const people = d.conditions?.people_home;
    return `<div class="split"><div class="setgrid">
      <section class="card pad"><div class="row">${this.icon('mdi:file-code-outline', 'indigo')}<div class="ttl">${this.t('source')}</div></div>${sourceBlock}
      </section>
      <section class="card pad sconds"><div class="row">${this.icon('mdi:filter-outline', 'indigo')}<div class="ttl">${this.t('conditions')}</div></div>
        ${row(this.t('quiet_hours'), this.t('quiet_help'), `<div class="row"><input type="time" class="cell" id="qh-start" value="${hrpEsc((qh.start || '').slice(0, 5))}" aria-label="start"><span>→</span><input type="time" class="cell" id="qh-end" value="${hrpEsc((qh.end || '').slice(0, 5))}" aria-label="end"></div>`)}
        ${row(this.t('vacation'), people ? this.t('people_home', { n: people }) : this.t('nobody_home'), `<label class="sw"><input type="checkbox" data-action="vacation" ${d.conditions?.vacation ? 'checked' : ''} aria-label="${this.t('vacation')}"><span></span></label>`)}
        ${row(this.t('alarm'), '', `<input class="cell" id="set-alarm" value="${hrpEsc(s.alarm || '')}" placeholder="alarm_control_panel.…" aria-label="${this.t('alarm')}">`)}
        ${row(this.t('notify'), '', `<input class="cell" id="set-notify" value="${hrpEsc(s.notify || '')}" placeholder="notify.…" aria-label="${this.t('notify')}">`)}
        ${row(this.t('repairs'), '', `<label class="sw"><input type="checkbox" id="set-repairs" ${s.repairs !== false ? 'checked' : ''} aria-label="${this.t('repairs')}"><span></span></label>`)}
        ${row(this.t('notify_actions'), this.t('notify_actions_help'), `<label class="sw"><input type="checkbox" id="set-notify-actions" ${s.notify_actions !== false ? 'checked' : ''} aria-label="${this.t('notify_actions')}"><span></span></label>`)}
        ${row(this.t('notify_pause_end'), this.t('notify_pause_end_help'), `<label class="sw"><input type="checkbox" id="set-notify-pause-end" ${s.notify_pause_end ? 'checked' : ''} aria-label="${this.t('notify_pause_end')}"><span></span></label>`)}
        ${row(this.t('phone_header'), '', `<select id="set-phone" aria-label="${this.t('phone_header')}">${['normal', 'tall'].map((v) => `<option value="${v}"${v === (s.phone_header || 'normal') ? ' selected' : ''}>${this.t(`phone_${v}`)}</option>`).join('')}</select>`)}
        ${row(this.t('calendar'), d.conditions?.calendar ? this.t('calendar_now', { event: d.conditions.calendar }) : this.t('calendar_help'), `<input class="cell" id="set-calendar" value="${hrpEsc([].concat(s.calendar || []).join(', '))}" placeholder="calendar.…" aria-label="${this.t('calendar')}">`)}
        ${row(this.t('calendar_match'), this.t('calendar_match_help'), `<input class="cell" id="set-calendar-match" value="${hrpEsc(s.calendar_match || '')}" placeholder="holiday|vacation" aria-label="${this.t('calendar_match')}">`)}
      </section>
      <section class="card pad"><div class="row">${this.icon('mdi:microphone', 'indigo')}<div class="ttl">Assist</div></div><p class="sub small">${this.t('assist_help')}</p><div class="row wrap"><button class="btn" data-action="assist">${this.t('assist_install')}</button>${this._ui.assist ? `<span class="sub small">${hrpEsc(this.t('assist_done', { files: this._ui.assist }))}</span>` : ''}</div></section>
      <section class="card pad"><div class="row">${this.icon('mdi:import', 'indigo')}<div class="ttl">${this.t('import')}</div></div><p class="sub small">${this.t('import_help')}</p>${importBody}</section>
    </div></div>${dirty ? this.saveBar('reset-settings', 'save-settings', undefined, this._ui.moved.has('settings')) : ''}`;
  }

  dialog() {
    const c = this._ui.conflict;
    if (!c) return '';
    return `<div class="scrim"><div class="card dlg" role="dialog" aria-modal="true" aria-label="${this.t('conflict_title')}"><div class="row">${this.icon('mdi:file-alert-outline', 'amber')}<div class="ttl grow">${this.t('conflict_title')}</div></div><div class="sub small">${hrpEsc(c.file || '')}</div><div class="grid2 tight"><div class="diff a"><b>${this.t('conflict_file')}</b><pre>${hrpEsc(c.current || '')}</pre></div><div class="diff b"><b>${this.t('conflict_panel')}</b><pre>${hrpEsc(c.mine || '')}</pre></div></div><div class="row end"><button class="btn" data-action="keep-file">${this.t('keep_file')}</button><button class="btn primary" data-action="keep-panel">${this.t('keep_panel')}</button></div></div></div>`;
  }

  // ---------- events ----------
  bind() {
    const root = this.shadowRoot;
    const on = (sel, ev, fn) => {
      for (const el of root.querySelectorAll(sel)) if (hrpUnbound(el, `${ev} ${sel}`)) el.addEventListener(ev, (e) => fn(el, e));
    };
    on('[data-proof]', 'click', (el) => this.dimExport(el.dataset.proof));
    on('[data-tab]', 'click', (el) => this.go(el.dataset.tab));
    on('[data-filter]', 'click', (el) => {
      this._ui.filter = el.dataset.filter || null;
      this._render();
    });
    on('[data-jfilter]', 'click', (el) => {
      this._ui.jfilter = el.dataset.jfilter;
      this._render();
    });
    on('#hrp-search', 'input', (el) => {
      this._ui.search = el.value;
      this._render();
    });
    on('[data-ack]', 'click', (el) => this.ws({ type: 'house_rules/action', rule: el.dataset.ack, action: 'acknowledge' }));
    on('[data-sim-retry]', 'click', (el) => this.ws({ type: 'house_rules/simulation/retry', rule: el.dataset.simRule, entity_id: el.dataset.simRetry }));
    on('[data-sim-history]', 'click', () => {
      this._ui.simHistory = !this._ui.simHistory;
      this._render();
    });
    on('[data-snooze]', 'click', (el) => this.ws({ type: 'house_rules/action', rule: el.dataset.snooze, action: 'snooze', minutes: 15 }));
    on('[data-unsnooze]', 'click', (el) => this.ws({ type: 'house_rules/action', rule: el.dataset.unsnooze, action: 'snooze', minutes: 0 }));
    on('[data-pause]', 'click', (el) => {
      this._ui.pausing = el.dataset.pause && this._ui.pausing !== el.dataset.pause ? el.dataset.pause : null;
      this._render();
    });
    on('[data-pause-for]', 'click', (el) => {
      const [rule, minutes] = el.dataset.pauseFor.split('|');
      this._ui.pausing = null;
      this.ws({ type: 'house_rules/action', rule, action: 'snooze', minutes: Number(minutes) });
    });
    on('input[data-master]', 'change', (el) => this.ws({ type: 'house_rules/master', value: el.checked }));
    on('[data-sugg-create]', 'click', (el) => {
      const s = (this._data.suggestions || []).find((x) => x.id === el.dataset.suggCreate);
      if (!s) return;
      this.openWizard(s.rule, 4);
    });
    on('[data-sugg-dismiss]', 'click', (el) => this.ws({ type: 'house_rules/suggestions/dismiss', suggestion: el.dataset.suggDismiss }));
    on('[data-test]', 'click', (el) => this.ws({ type: 'house_rules/action', rule: el.dataset.test, action: 'test' }));
    on('[data-extend]', 'click', (el) => this.ws({ type: 'house_rules/timer', entity_id: el.dataset.extend, action: 'extend', minutes: 15 }));
    on('[data-off]', 'click', (el) => this.ws({ type: 'house_rules/timer', entity_id: el.dataset.off, action: 'off' }));
    on('[data-presence-extend]', 'click', (el) => this.ws({ type: 'house_rules/presence', rule: el.dataset.presenceExtend, action: 'extend', minutes: 15 }));
    on('[data-presence-off]', 'click', (el) => this.ws({ type: 'house_rules/presence', rule: el.dataset.presenceOff, action: 'off' }));
    on('[data-enable]', 'change', (el) => this.toggleRule(el.dataset.enable, el.checked));
    on('[data-edit]', 'click', (el) => this.edit(el.dataset.edit));
    this.bindYaml(on);
    this.bindWizard(on);
    on('#hrp-yaml', 'input', (el) => {
      this._ui.editing.text = el.value;
    });
    on('#hrp-button', 'change', (el) => {
      this._ui.editing.text = hrpSetButton(this._ui.editing.text, el.value);
      this._render();
    });
    on('[data-press]', 'click', (el, ev) => {
      ev.preventDefault();
      this._ui.editing.text = hrpAddPress(this._ui.editing.text, el.dataset.press);
      this._render();
    });
    on('select[data-opt]', 'change', (el) => {
      const value = el.dataset.opt === 'expired_on_restart' && el.value === 'turn_off' ? '' : el.value;
      this._ui.editing.text = hrpSetKey(this._ui.editing.text, el.dataset.opt, value ? `"${value}"` : '');
      this._render();
    });
    on('#hrp-type', 'change', (el) => {
      this._ui.editing.text = HRP_TEMPLATES[el.value];
      this._render();
    });
    this.bindRooms(on);
    on('[data-prop]', 'change', (el) => {
      this._ui.proposals[Number(el.dataset.prop)].checked = el.checked;
      this._render();
    });
    on('#qh-start, #qh-end, #set-alarm, #set-notify, #set-calendar, #set-calendar-match', 'input', () => this.settingsInput(false));
    on('#qh-start, #qh-end, #set-alarm, #set-notify, #set-repairs, #set-notify-actions, #set-notify-pause-end, #set-phone, #set-calendar, #set-calendar-match', 'change', () =>
      this.settingsInput(true),
    );
    on('[data-action]', 'click', (el, ev) => {
      if (el.tagName === 'INPUT') return;
      ev.preventDefault();
      this.action(el.dataset.action);
    });
    on('input[data-action="vacation"]', 'change', (el) => this.ws({ type: 'house_rules/vacation', value: el.checked }));
  }

  async action(name) {
    try {
      if (name.startsWith('wz-')) return await this.wzAction(name.slice(3));
      switch (name) {
        case 'menu':
          this.dispatchEvent(new Event('hass-toggle-menu', { bubbles: true, composed: true }));
          break;
        case 'reload': {
          await this.ws({ type: 'house_rules/reload' });
          break;
        }
        case 'assist': {
          const res = await this.ws({ type: 'house_rules/assist/install' });
          this._ui.assist = (res.files || []).join(', ') || '—';
          this._render();
          break;
        }
        case 'suggest': {
          this._ui.suggesting = true;
          this._render();
          try {
            await this.ws({ type: 'house_rules/suggestions' });
          } finally {
            this._ui.suggesting = false;
            this._render();
          }
          break;
        }
        case 'new':
          this.openWizard();
          break;
        case 'close':
          this.closeEditor();
          break;
        case 'save':
          await this.saveRule();
          break;
        case 'delete': {
          const id = this._ui.editing.previous_id;
          if (!confirm(this.t('confirm_delete', { name: id }))) return;
          await this.ws({ type: 'house_rules/rule/delete', rule_id: id });
          this.closeEditor();
          break;
        }
        case 'keep-file': {
          const c = this._ui.conflict;
          this._ui.conflict = null;
          if (c.whole) {
            this._ui.yaml = null;
            await this.loadYaml();
            break;
          }
          await this.ws({ type: 'house_rules/reload' });
          if (this._ui.editing) this._ui.editing.text = c.current || this._ui.editing.text;
          this._ui.wizard = null;
          this._render();
          break;
        }
        case 'keep-panel':
          if (this._ui.conflict?.whole) {
            this._ui.yaml.hash = this._ui.conflict.hash;
            this._ui.conflict = null;
            await this.saveYaml();
            break;
          }
          this._ui.conflict = null;
          await this.ws({ type: 'house_rules/reload' });
          await (this._ui.wizard ? this.wzSave() : this.saveRule());
          break;
        case 'add-room': {
          const rooms = this.draftRooms();
          let n = 1;
          while (rooms[`${this.t('room')} ${n}`]) n++;
          rooms[`${this.t('room')} ${n}`] = {};
          this.showRoom(`${this.t('room')} ${n}`);
          break;
        }
        case 'rooms-collapse':
          for (const s of this.roomSections(this.shownRoom())) this._ui.secs.add(`${this.shownRoom()}|${s.key}|folded`);
          this._render();
          break;
        case 'rooms-discover': {
          const areas = Object.values(this._hass.areas || {});
          const before = JSON.stringify(this.draftRooms());
          for (const area of areas) this.mergeArea(area);
          this.toast(before === JSON.stringify(this._ui.rooms) ? this.t('rm_nothing_found') : this.t('rm_discovered'));
          this._render();
          break;
        }
        case 'reset-rooms':
          this._ui.rooms = null;
          this._render();
          break;
        case 'save-rooms':
          await this.ws({ type: 'house_rules/section/save', section: 'rooms', value: this.cleanRooms() });
          this._ui.rooms = null;
          this.toast(this.t('saved'));
          break;
        case 'reset-settings':
          this._ui.settings = null;
          this._render();
          break;
        case 'save-settings':
          await this.ws({ type: 'house_rules/section/save', section: 'settings', value: this.cleanSettings() });
          this._ui.settings = null;
          this.toast(this.t('saved'));
          break;
        case 'switch-yaml':
          await this.ws({ type: 'house_rules/yaml/enable' });
          break;
        case 'copy':
          await hrpCopyText(this._ui.yaml?.text || '', this.shadowRoot);
          this.toast(this.t('copied'));
          break;
        case 'analyze': {
          const res = await this.ws({ type: 'house_rules/import/analyze' });
          this._ui.proposals = (res.proposals || []).map((p) => ({ ...p, checked: true }));
          this._render();
          break;
        }
        case 'import': {
          const chosen = this._ui.proposals.filter((p) => p.checked);
          const rooms = {};
          for (const p of chosen) Object.assign(rooms, p.rooms || {});
          await this.ws({
            type: 'house_rules/import/apply',
            rules: chosen.map((p) => p.rule),
            rooms,
            automations: chosen.map((p) => p.automation_entity).filter(Boolean),
          });
          this._ui.proposals = null;
          this.toast(this.t('saved'));
          this.go('rules');
          break;
        }
      }
    } catch (err) {
      this.toast(err?.message || String(err));
    }
  }

  async toggleRule(id, enabled) {
    try {
      const res = await this.ws({ type: 'house_rules/rule/yaml', rule_id: id });
      let text = res.yaml || '';
      text = text.replace(/^enabled:.*\n?/m, '');
      if (!enabled) text = `${text.trimEnd()}\nenabled: false\n`;
      await this.ws({ type: 'house_rules/rule/save', yaml: text, previous_id: id });
    } catch (err) {
      this.toast(err?.message || String(err));
      this._render();
    }
  }

  /** A rule's sheet; its YAML when the panel cannot show it (its type is not known here). */
  async edit(id) {
    if (this.openSheet(id)) return;
    try {
      const res = await this.ws({ type: 'house_rules/rule/yaml', rule_id: id });
      this.openEditor({ previous_id: id, text: res.yaml || '', error: null });
    } catch (err) {
      this.toast(err?.message || String(err));
    }
  }

  /** The rule editor, on the Rules tab (from any tab); with it under the list (a phone), the page goes to it. */
  openEditor(editing) {
    if (this._ui.tab !== 'rules') {
      this._ui.tab = 'rules';
      history.replaceState(null, '', '/house-rules/rules');
    }
    this._ui.wizard = null;
    this._ui.editing = { ...editing, text: editing.text ?? HRP_TEMPLATES.keep_on };
    this._render();
    this._reveal('.editor', '.rules');
  }

  /** Closed under the list, the page goes back to the rule it was opened from. */
  closeEditor() {
    const id = this._ui.editing?.previous_id;
    const under = this._under('.editor', '.rules');
    this._ui.editing = null;
    this._render();
    if (under) this._toRule(id);
  }

  /** The rule in the middle of the list on the screen: where to come back to. */
  _middle() {
    const half = globalThis.innerHeight / 2;
    const rows = [...this.shadowRoot.querySelectorAll('.rrow')].filter((r) => r.getBoundingClientRect().bottom > 0);
    // The list still at its top: it opens there again.
    if (!(this.getBoundingClientRect().top < 0)) return null;
    return (rows.find((r) => r.getBoundingClientRect().bottom > half) || rows[0])?.querySelector('[data-edit]')?.dataset.edit || null;
  }

  /** A rule just made, once it is in the list (whatever type the list was showing). */
  _showNew() {
    const id = this._ui.show;
    const rule = id && !this._ui.wizard && this._ui.tab === 'rules' && (this._data?.rules || []).find((r) => r.id === id);
    if (!rule) return;
    this._ui.show = null;
    if (this._ui.filter && this._ui.filter !== rule.type) {
      this._ui.filter = null;
      this._render();
    }
    this._toRule(id);
  }

  /** Back to the row of a rule in the list; to the top without one. */
  _toRule(id) {
    const row = [...this.shadowRoot.querySelectorAll('.rrow [data-edit]')].find((b) => b.dataset.edit === id);
    if (row) row.closest('.rrow').scrollIntoView({ block: 'center', behavior: 'instant' });
    else this._toTop();
  }

  async saveRule() {
    const e = this._ui.editing;
    if (!e) return;
    try {
      await this.ws({ type: 'house_rules/rule/save', yaml: e.text, previous_id: e.previous_id || undefined });
      this.toast(this.t('saved'));
      this.closeEditor();
    } catch (err) {
      if (err?.code === 'conflict') {
        this._ui.conflict = { current: err.data?.current || '', mine: e.text, file: err.data?.file };
      } else {
        e.error = err?.message || String(err);
      }
      this._render();
    }
  }

  bindRooms(on) {
    const rooms = () => this.draftRooms();
    const at = (i) => Object.entries(rooms())[Number(i)];
    const redraw = () => this._render();
    on('[data-pick-room]', 'click', (el) => this.showRoom(at(el.dataset.pickRoom)[0]));
    on('[data-remove-room]', 'click', (el) => {
      const entries = Object.entries(rooms());
      const i = Number(el.dataset.removeRoom);
      const [[name]] = entries.splice(i, 1);
      this.renameSections(name);
      // The next room takes its place (the one before, after the last).
      this._ui.room = (entries[i] || entries[i - 1])?.[0] ?? null;
      this._ui.rooms = Object.fromEntries(entries);
      redraw();
    });
    on('[data-move-room]', 'click', (el) => {
      this._ui.room = this.shownRoom();
      const [i, step] = el.dataset.moveRoom.split('|').map(Number);
      const entries = Object.entries(rooms());
      const [item] = entries.splice(i, 1);
      entries.splice(i + step, 0, item);
      this._ui.rooms = Object.fromEntries(entries);
      redraw();
    });
    on('[data-room-name]', 'change', (el) => {
      const i = Number(el.dataset.roomName);
      const entries = Object.entries(rooms());
      const [old, room] = entries[i];
      const name = el.value.trim();
      if (!name || name === old || rooms()[name]) {
        el.value = old;
        return redraw();
      }
      entries[i] = [name, room];
      this._ui.rooms = Object.fromEntries(entries);
      this._ui.room = name;
      this.renameSections(old, name);
      redraw();
    });
    on('[data-room-area]', 'change', (el) => {
      const [, room] = at(el.dataset.roomArea);
      if (el.value) room.area = el.value;
      else delete room.area;
      redraw();
    });
    on('[data-open-sec]', 'click', (el) => {
      const [i, key] = el.dataset.openSec.split('|');
      const [name, room] = at(i);
      this._ui.secs.add(`${name}|${key}`);
      if (key === 'naps' && !(room.naps || []).length) room.naps = [{ start: '13:30', end: '15:00' }];
      redraw();
    });
    on('[data-fold-sec]', 'click', (el) => {
      const [i, key] = el.dataset.foldSec.split('|');
      const id = `${at(i)[0]}|${key}|folded`;
      if (!this._ui.secs.delete(id)) this._ui.secs.add(id);
      redraw();
    });
    on('[data-add-value]', 'click', (el) => {
      const [i, f] = el.dataset.addValue.split('|');
      const [, room] = at(i);
      this.setRoomValues(room, f, [...this.roomValues(room, f), '']);
      redraw();
    });
    on('[data-add-nap]', 'click', (el) => {
      const [i, kind] = el.dataset.addNap.split('|');
      const [, room] = at(i);
      room.naps = [...(room.naps || []), kind === 'slot' ? { start: '13:30', end: '15:00' } : ''];
      redraw();
    });
    on('[data-del-nap]', 'click', (el) => {
      const [i, k] = el.dataset.delNap.split('|');
      const [name, room] = at(i);
      room.naps.splice(Number(k), 1);
      if (!room.naps.length) {
        delete room.naps;
        this._ui.secs.delete(`${name}|naps`);
      }
      redraw();
    });
    on('[data-nap]', 'change', (el) => {
      const [i, k, part] = el.dataset.nap.split('|');
      at(i)[1].naps[Number(k)][part] = el.value;
      redraw();
    });
    on('[data-nap-day]', 'click', (el) => {
      const [i, k, day] = el.dataset.napDay.split('|');
      const nap = at(i)[1].naps[Number(k)];
      const days = new Set(nap.days || []);
      if (!days.delete(day)) days.add(day);
      if (days.size) nap.days = HRP_WEEKDAYS.filter((d) => days.has(d));
      else delete nap.days;
      redraw();
    });
    on('[data-add-area]', 'click', (el) => {
      const area = this._hass.areas?.[el.dataset.addArea];
      if (!area) return;
      this.showRoom(this.mergeArea(area));
    });
    on('.picker', 'focusout', () => {
      if (this._ui.later) {
        this._ui.later = false;
        setTimeout(redraw, 0);
      }
    });
  }

  /** What is folded or added in a room's sheet follows its new name; without one (removed), it is forgotten. */
  renameSections(old, name) {
    for (const key of [...this._ui.secs].filter((k) => k.startsWith(`${old}|`))) {
      this._ui.secs.delete(key);
      if (name) this._ui.secs.add(`${name}${key.slice(old.length)}`);
    }
  }

  cleanRooms(rooms = this._ui.rooms) {
    const out = {};
    for (const [name, room] of Object.entries(rooms || {})) {
      if (!name.trim()) continue;
      const clean = {};
      for (const [k, v] of Object.entries(room || {})) {
        const value = Array.isArray(v) ? v.filter((x) => x !== '' && x != null) : v;
        if (value === '' || value == null || (Array.isArray(value) && !value.length)) continue;
        clean[k] = value;
      }
      out[name.trim()] = clean;
    }
    return out;
  }

  settingsInput(render) {
    const r = this.shadowRoot;
    const s = this._ui.settings;
    const start = r.getElementById('qh-start').value;
    const end = r.getElementById('qh-end').value;
    s.quiet_hours = start && end ? { start, end } : null;
    s.alarm = r.getElementById('set-alarm').value.trim() || null;
    s.notify = r.getElementById('set-notify').value.trim() || null;
    s.repairs = r.getElementById('set-repairs').checked;
    s.notify_actions = r.getElementById('set-notify-actions').checked;
    s.notify_pause_end = r.getElementById('set-notify-pause-end').checked;
    s.phone_header = r.getElementById('set-phone').value;
    const calendars = r
      .getElementById('set-calendar')
      .value.split(',')
      .map((c) => c.trim())
      .filter(Boolean);
    s.calendar = calendars.length ? calendars : null;
    s.calendar_match = r.getElementById('set-calendar-match').value.trim() || null;
    // Typing only updates the draft (a redraw would drop the caret); the buttons appear once it differs.
    const shown = Boolean(r.querySelector('[data-action="save-settings"]'));
    const dirty = this.settingsDirty();
    if (render || shown !== dirty) this._render();
  }

  settingsDirty() {
    return JSON.stringify(this.cleanSettings()) !== JSON.stringify(this.cleanSettings(this._data.settings));
  }

  cleanSettings(settings = this._ui.settings) {
    // quiet_hours: null is kept (no quiet hours); other empty values go (their default applies).
    return Object.fromEntries(
      Object.entries(settings || {}).filter(([k, v]) => k === 'quiet_hours' || (v !== null && v !== '')),
    );
  }
}
