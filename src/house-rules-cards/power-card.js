import { hrCount, hrT } from "./core.js";
import { hrEsc } from "./subscription.js";
import { hrTime } from "./rings.js";
import { HouseRulesBase } from "./base-card.js";
import { rcOn } from "./in-place-redraw.js";

// The stacked bar's colours, biggest consumer first; the rest of the house in grey.
export const HR_POWER_COLORS = ['#c27400', '#2f6fc4', '#11849a', '#7c4fc9'];
// The card's own tones (the same in the light and dark themes, like its illustrated header).
export const HR_POWER_TONE = { amber: '#c27400', green: '#2b8a52', red: '#cc3b3b', indigo: '#4f46e5', grey: '#9aa1aa' };

/** A power in the rule's unit: 640 W, 1.6 kW (or VA / kVA for an apparent power sensor). */
export function hrPower(value, unit) {
  if (value == null || !Number.isFinite(Number(value))) return '—';
  const v = Number(value);
  if (Math.abs(v) >= 1000) return `${String(Number((v / 1000).toFixed(1)))} k${unit}`;
  return `${Math.round(v)} ${unit}`;
}

/** The power drawn and the limit, the unit once: 7.4 / 9 kVA (640 / 900 W). */
export function hrPowerPair(value, max, unit) {
  const limit = hrPower(max, unit);
  if (value == null || !Number.isFinite(Number(value))) return `— / ${limit}`;
  const kilo = Math.abs(Number(max)) >= 1000;
  return `${kilo ? hrKilo(value) : Math.round(Number(value))} / ${limit}`;
}

/** A power in thousands without its unit (the legend's figures: the unit is in the line above). */
export function hrKilo(value) {
  return String(Number((Number(value) / 1000).toFixed(1)));
}

/** The load_shedding rule the card shows: `rule` from its config, else the first one watching a limit. */
export function hrShedRule(data, id) {
  const rules = (data?.rules || []).filter((r) => r.type === 'load_shedding' && r.attributes?.max_power);
  return id ? rules.find((r) => r.id === id) : rules[0];
}

/** The tone of the margin: red over the limit, amber under a fifth of it, green otherwise. */
export function hrMarginTone(a) {
  if (a.margin == null) return 'grey';
  if (a.margin < 0) return 'red';
  return a.margin < Number(a.max_power) * 0.2 ? 'amber' : 'green';
}

// The header's scene: a wall and its parquet, the breaker board (one breaker red per load shed), the kVA meter with
// its needle at the power drawn and the electricity meter, the evening light dimmed in the dark theme.
function hrPowerScene(a, night, tone) {
  const wall = night ? ['#2a2f3a', '#232833', '#363b47', '#4a3a2c', '#3b2e23'] : ['#efe8de', '#e4dace', '#d2c6b6', '#b98f63', '#a07a52'];
  const boards = Array.from({ length: 10 }, (_, i) => `<rect x="${i * 38}" y="76" width=".6" height="8" fill="${wall[4]}"/>`).join('');
  const shed = Math.min((a.shed || []).length, 12);
  const red = new Set([2, 5, 8, 0, 11, 9, 3, 6, 1, 4, 7, 10].slice(0, shed));
  const breakers = Array.from({ length: 12 }, (_, i) => {
    const x = 64 + (i % 4) * 12;
    const y = 20 + Math.floor(i / 4) * 22;
    return `<rect x="${x}" y="${y}" width="9" height="16" rx="1.5" fill="${red.has(i) ? '#cc3b3b' : '#2b8a52'}"/>`;
  }).join('');
  // The gauge: a half dial from 0 to the limit, the needle at the power drawn (past the limit, pinned at its end).
  const share = Math.max(0, Math.min(1, (Number(a.power) || 0) / (Number(a.max_power) || 1)));
  const angle = Math.PI * (1 - share);
  const end = [160 + 20 * Math.cos(angle), 52 - 20 * Math.sin(angle)];
  const needle = [160 + 15 * Math.cos(angle), 46 - 15 * Math.sin(angle)];
  const arc = share > 0 ? `<path d="M140 52 A20 20 0 0 1 ${end[0].toFixed(1)} ${end[1].toFixed(1)}" fill="none" stroke="${HR_POWER_TONE[tone]}" stroke-width="6"/>` : '';
  const unit = a.unit === 'VA' ? 'kVA' : 'kW';
  return `<svg class="pscene" viewBox="0 0 380 90" preserveAspectRatio="xMaxYMax slice" aria-hidden="true"><defs><linearGradient id="hrpw" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${wall[0]}"/><stop offset="1" stop-color="${wall[1]}"/></linearGradient></defs><rect width="380" height="90" fill="url(#hrpw)"/><rect y="74" width="380" height="2" fill="${wall[2]}"/><rect y="76" width="380" height="8" fill="${wall[3]}"/>${boards}<g transform="translate(150 0)"><rect x="58" y="10" width="58" height="72" rx="4" fill="#f4f5f7" stroke="#c9ced6"/>${breakers}<circle cx="160" cy="42" r="26" fill="#fff" stroke="#c9ced6" stroke-width="2"/><path d="M140 52 a20 20 0 0 1 40 0" fill="none" stroke="#e4e6ea" stroke-width="6"/>${arc}<path d="M160 46 L${needle[0].toFixed(1)} ${needle[1].toFixed(1)}" stroke="#1d2330" stroke-width="2.4" stroke-linecap="round"/><circle cx="160" cy="46" r="3" fill="#1d2330"/><text x="160" y="66" font-size="8" text-anchor="middle" fill="#5d6472" font-family="inherit">${unit}</text><rect x="200" y="44" width="22" height="40" rx="3" fill="#e9edf2" stroke="#c9ced6"/><path d="M211 52 l-4 8 h6 l-4 9" stroke="${HR_POWER_TONE.amber}" stroke-width="2" fill="none"/></g>${night ? '<rect width="380" height="90" fill="#0b1426" opacity=".42"/>' : ''}<rect y="84" width="380" height="6" fill="#b9a58c"/></svg>`;
}

export class HouseRulesPowerCard extends HouseRulesBase {
  static PANEL_TAB = 'power';

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    return {
      schema: [
        { name: 'title', selector: { text: {} } },
        { name: 'rule', selector: { text: {} } },
        { name: 'animations', default: true, selector: { boolean: {} } },
      ],
    };
  }

  summary(rule) {
    const a = rule.attributes;
    const shed = (a.shed || []).length;
    const sub = `${hrPowerPair(a.power, a.max_power, a.unit)}`;
    if (shed) return { sub, status: hrCount(this._hass, 'shed', shed), tone: 'amber' };
    if (a.margin != null && a.margin < 0) return { sub, status: hrT(this._hass, 'over_limit'), tone: 'red' };
    return { sub, status: hrT(this._hass, 'margin_ok'), tone: 'green' };
  }

  // The illustrated header: the scene, the pylon and the title, the status pill in the top-right corner.
  powerHeader(title, a, s, tone) {
    const pill = `<span class="ppill"><i style="background:${HR_POWER_TONE[s.tone]}"></i><span style="color:${HR_POWER_TONE[s.tone]}">${hrEsc(s.status)}</span></span>`;
    const ico = `<div class="pico" style="width:40px;height:40px;background:color-mix(in srgb,${HR_POWER_TONE.indigo} 16%,transparent);color:${HR_POWER_TONE.indigo}"><ha-icon icon="mdi:transmission-tower" style="--mdc-icon-size:22px"></ha-icon></div>`;
    const open = this.openPanel();
    return `<div class="phd${open ? ' has-open' : ''}">${a ? hrPowerScene(a, this.night, tone) : ''}<div class="pttl">${ico}<div><div class="pt">${hrEsc(title)}</div><div class="ps">${hrEsc(s.sub)}</div></div></div><div class="ptop">${pill}</div>${open}</div>`;
  }

  // The house's power as a stacked bar against the limit: the biggest consumers, then the rest of the house.
  bar(a) {
    const max = Number(a.max_power) || 1;
    const top = (a.consumers || []).slice(0, 3);
    const parts = top.map((c, i) => ({ name: c.name, power: c.power, color: HR_POWER_COLORS[i] }));
    const rest = Math.max(0, (Number(a.power) || 0) - top.reduce((s, c) => s + c.power, 0));
    if (rest > 0) parts.push({ name: hrT(this._hass, 'rest'), power: rest, color: HR_POWER_TONE.grey });
    const segs = parts
      .map((p) => `<div style="width:${Math.min(100, (p.power / max) * 100).toFixed(1)}%;background:${p.color}" title="${hrEsc(p.name)}"></div>`)
      .join('');
    const legend = parts
      .map((p) => `<span class="lg"><i style="background:${p.color}"></i>${hrEsc(p.name)} ${hrEsc(hrKilo(p.power))}</span>`)
      .join('');
    return `<div class="pbar" role="img" aria-label="${hrEsc(hrPower(a.power, a.unit))} / ${hrEsc(hrPower(a.max_power, a.unit))}">${segs}</div><div class="legend">${legend}</div>`;
  }

  // The loads cut now, in the rule's priority order (its `loads`), with when, when they come back and what they drew.
  shedRows(a) {
    const info = a.shed_info || {};
    const back = a.restore_below != null ? hrT(this._hass, 'back_under', { max: hrPower(a.restore_below, a.unit) }) : '';
    const rows = (a.loads || [])
      .filter((e) => (a.shed || []).includes(e))
      .map((e) => {
        const st = this._hass.states?.[e];
        const name = st?.attributes?.friendly_name || e;
        const icon = st?.attributes?.icon || 'mdi:power-plug-off-outline';
        // An appliance put in pause (`mode: pause`) resumes by itself once the rule gives it back.
        const paused = info[e]?.mode === 'pause';
        const at = info[e]?.at ? hrT(this._hass, paused ? 'paused_at' : 'shed_at', { time: hrTime(this._hass, info[e].at) }) : '';
        const line = [at, paused ? hrT(this._hass, 'resumes_itself') : back].filter(Boolean).join(' · ');
        const drew = info[e]?.power != null ? hrPower(info[e].power, a.unit) : '';
        return `<div class="prow">${this.dot(icon, 'amber')}<div class="grow"><div class="pn">${hrEsc(name)}</div><div class="pm">${hrEsc(line)}</div></div><span class="pv">${hrEsc(drew)}</span></div>`;
      })
      .join('');
    return rows || `<div class="prow"><div class="pm">${hrT(this._hass, 'nothing_shed')}</div></div>`;
  }

  dot(icon, tone) {
    const c = HR_POWER_TONE[tone];
    return `<div class="pico" style="width:30px;height:30px;background:color-mix(in srgb,${c} 16%,transparent);color:${c}"><ha-icon icon="${icon}" style="--mdc-icon-size:17px"></ha-icon></div>`;
  }

  _render() {
    if (!this._config || !this._hass) return;
    const title = this._config.title || hrT(this._hass, 'power_title');
    const empty = (sub) => this.frame(`<style>${HR_POWER_CSS}</style>${this.powerHeader(title, null, { sub, status: '—', tone: 'grey' }, 'grey')}`);
    if (!this._data) return empty(this._data === null ? hrT(this._hass, 'not_loaded') : '…');
    const rule = hrShedRule(this._data, this._config.rule);
    if (!rule) return empty(hrT(this._hass, 'no_shedding'));
    const a = rule.attributes;
    const s = this.summary(rule);
    const over = a.margin != null && a.margin < 0;
    const tone = hrMarginTone(a);
    const big = `<div class="mbig"><span class="mval" style="color:${HR_POWER_TONE[tone]}">${hrEsc(hrPower(Math.abs(a.margin ?? 0), a.unit))}</span><span class="mtxt">${hrEsc(hrT(this._hass, over ? 'over_max' : 'left_before', { max: hrPower(a.max_power, a.unit) }))}</span></div>`;
    const shed = (a.shed || []).length;
    const buttons = `<div class="pbtns">${shed ? `<button class="pbtn" id="resume"><ha-icon icon="mdi:play" style="--mdc-icon-size:16px"></ha-icon><span>${hrT(this._hass, 'resume_all')}</span></button>` : ''}<button class="pbtn" id="priorities"><ha-icon icon="mdi:sort-variant" style="--mdc-icon-size:16px"></ha-icon><span>${hrT(this._hass, 'priorities')}</span></button></div>`;
    const body = `<div class="pmain">${big}${this.bar(a)}</div><div class="plist"><div class="sech"><span class="sec">${hrT(this._hass, 'shed_now')}</span><span class="pm2">${hrT(this._hass, 'in_priority')}</span></div>${this.shedRows(a)}</div>${buttons}`;
    this.frame(`<style>${HR_POWER_CSS}</style>${this.powerHeader(title, a, s, tone)}${body}`);
    rcOn(this.shadowRoot.getElementById('resume'), 'click', () => this.call({ type: 'house_rules/action', rule: rule.id, action: 'cancel' }));
    rcOn(this.shadowRoot.getElementById('priorities'), 'click', () => {
      history.pushState(null, '', '/house-rules/rules');
      window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
    });
  }

  frame(inner) {
    super.frame(inner);
    this.shadowRoot.querySelector?.('ha-card')?.classList.toggle('night', this.night);
  }

  getCardSize() {
    return 5;
  }
}

export const HR_POWER_CSS = `
  .phd { position: relative; height: 90px; overflow: hidden; background: var(--hr-sky); }
  .pscene { position: absolute; inset: 0; width: 100%; height: 100%; }
  .pttl { position: absolute; left: 14px; top: 14px; display: flex; gap: 10px; align-items: center; }
  .pt { font-weight: 700; font-size: 15px; color: #1d2330; }
  .ps { font-size: 12px; color: #4f5664; }
  ha-card.night .pt { color: #eef1f6; }
  ha-card.night .ps { color: #b8c1d1; }
  .ptop { position: absolute; top: 12px; right: 12px; }
  .phd.has-open .ptop { right: 36px; }
  .ppill { display: flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; background: rgba(255,255,255,.88); font-size: 12px; font-weight: 600; }
  .ppill i { width: 8px; height: 8px; border-radius: 50%; }
  ha-card.night .ppill { background: rgba(22,28,40,.85); }
  ha-card.night .ppill span { filter: brightness(1.6); }
  .pico { border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center; }
  .pmain { padding: 12px 14px 8px; }
  .mbig { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
  .mval { font-size: 30px; font-weight: 800; line-height: 36px; }
  .mtxt { font-weight: 600; font-size: 14px; color: var(--primary-text-color); }
  .pbar { display: flex; height: 16px; border-radius: 8px; overflow: hidden; margin: 10px 0 6px; background: #e4e6ea; }
  .legend { display: flex; gap: 4px 10px; flex-wrap: wrap; font-size: 11px; color: var(--secondary-text-color); }
  .lg { display: inline-flex; align-items: center; gap: 6px; }
  .lg i { width: 7px; height: 7px; border-radius: 50%; display: inline-block; flex: none; }
  .plist { padding: 4px 12px 12px; }
  .sech { display: flex; justify-content: space-between; align-items: center; margin: 4px 2px 8px; }
  .sec { font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
  .pm2 { font-size: 12px; color: var(--secondary-text-color); }
  .prow { display: flex; align-items: center; gap: 10px; padding: 7px 2px; border-bottom: 1px solid color-mix(in srgb, var(--primary-text-color, #212121) 7%, transparent); }
  .pn { font-weight: 600; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pm { font-size: 11.5px; color: var(--secondary-text-color); }
  .pv { font-weight: 700; font-size: 13px; color: ${HR_POWER_TONE.amber}; white-space: nowrap; }
  .pbtns { display: flex; gap: 8px; flex-wrap: wrap; padding: 0 12px 12px; }
  .pbtn { display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 12px; border-radius: 999px; border: 1px solid color-mix(in srgb, var(--primary-text-color, #212121) 18%, transparent); background: transparent; color: var(--primary-text-color); font: 500 12px inherit; font-family: inherit; cursor: pointer; }
  .pbtn:hover { background: color-mix(in srgb, var(--primary-color) 8%, transparent); }
`;
