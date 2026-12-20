// The Load shedding tab: for each load_shedding rule with a limit, the day's power against the limit, the journal of
// what was shed and given back, and today's figures (loads shed, trips avoided, the peak). The rule keeps them in its
// attributes (`today`, reset each local day); the card house-rules-power-card shows the margin now.
import { hrpEsc, hrs } from "./helpers.js";
import { HouseRulesPanel } from "./panel.js";

// The tab's tones, the same as the power card's (and as its design): amber shed, green restored, red the limit.
const HRP_POWER_TONE = { amber: '#c27400', green: '#2b8a52', red: '#cc3b3b', indigo: '#4f46e5' };

/** The load_shedding rules the tab shows: those watching a limit. */
export function hrpShedRules(data) {
  return (data?.rules || []).filter((r) => r.type === 'load_shedding' && r.attributes?.max_power);
}

/** The day's curve as SVG points (x 0..w, y 0..h), the power scaled so the limit and the peak fit. */
export function hrpCurve(points, max, w, h) {
  if (!points?.length) return { line: '', area: '', top: h, ceil: max };
  const t0 = points[0][0];
  const t1 = Math.max(points[points.length - 1][0], t0 + 1);
  const ceil = Math.max(max, ...points.map((p) => p[1])) * 1.15;
  const xy = points.map(([t, v]) => [((t - t0) / (t1 - t0)) * w, h - (v / ceil) * h]);
  const line = xy.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  return { line, area: `0,${h} ${line} ${w},${h}`, top: h - (max / ceil) * h, ceil };
}

const HRP_POWER_METHODS = {
  // The journal: loads still off first (oldest first), then what came back (newest first); a load that came back
  // shows once, as "back", with how long it was off.
  powerJournal(a) {
    const events = a.today?.events || [];
    const shed = new Set(a.shed || []);
    const unit = a.unit || 'W';
    const power = hrs().power;
    const off = [];
    const done = [];
    events.forEach((e, i) => {
      const later = events.slice(i + 1).some((n) => n.entity_id === e.entity_id && n.action === 'restored');
      if ((e.action === 'shed' || e.action === 'paused') && !later && shed.has(e.entity_id)) off.push(e);
      else if (e.action === 'restored') done.push(e);
    });
    const row = (e, back) => {
      const tone = back ? 'green' : 'amber';
      const c = HRP_POWER_TONE[tone];
      const paused = e.action === 'paused';
      let why = '';
      if (back && e.off_for) why = this.t('ls_off_for', { d: this.dur(e.off_for) });
      // A pause tells only when (the appliance resumes by itself); a shed load how high the power went.
      else if (!back && !paused && e.house != null) why = this.t('ls_reached', { p: power(e.house, unit) });
      const sub = [this.time(e.ts), why].filter(Boolean).join(' · ');
      return `<div class="lsrow"><div class="lsico" style="background:color-mix(in srgb,${c} 16%,transparent);color:${c}"><ha-icon icon="${back ? 'mdi:power-plug' : paused ? 'mdi:pause' : 'mdi:power-plug-off'}"></ha-icon></div><div class="grow"><div class="lsn">${hrpEsc(this.t(back ? 'ls_back_ev' : paused ? 'ls_paused_ev' : 'ls_shed_ev', { name: e.name || e.entity_id }))}</div><div class="lsm">${hrpEsc(sub)}</div></div><span class="lsv" style="color:${c}">${hrpEsc(this.t(back ? 'ls_restored' : 'ls_still_off'))}</span></div>`;
    };
    const rows = [...off.map((e) => row(e, false)), ...done.reverse().map((e) => row(e, true))].join('');
    return rows || `<div class="lsrow"><div class="lsm">${hrpEsc(this.t('ls_none'))}</div></div>`;
  },

  powerCard(r) {
    const a = r.attributes;
    const unit = a.unit || 'W';
    const power = hrs().power;
    const max = Number(a.max_power);
    const margin = a.margin ?? null;
    const tone = margin == null ? 'indigo' : margin < 0 ? 'red' : margin < max * 0.2 ? 'amber' : 'green';
    const c = hrpCurve(a.today?.points, max, 332, 64);
    const limitTop = 8 + (c.top / 64) * 64;
    const chart = `<div class="lsbox lschart"><svg viewBox="0 0 332 64" width="100%" height="64" preserveAspectRatio="none" aria-hidden="true">${c.line ? `<polygon points="${c.area}" fill="${HRP_POWER_TONE.indigo}" opacity=".12"/><polyline points="${c.line}" fill="none" stroke="${HRP_POWER_TONE.indigo}" stroke-width="2" vector-effect="non-scaling-stroke"/>` : ''}</svg><div class="lslimit" style="top:${limitTop.toFixed(1)}px"></div><div class="lslabel" style="top:${(limitTop + 2).toFixed(1)}px">${hrpEsc(power(max, unit))}</div><div class="lsaxis"><span>00:00</span><span>12:00</span><span>${hrpEsc(this.t('ls_now'))}</span></div></div>`;
    const today = a.today || {};
    const tile = (label, value, color) => `<div class="lsbox lsfig"><div class="lsm">${hrpEsc(label)}</div><div class="lsbig" style="color:${color || 'inherit'}">${hrpEsc(value)}</div></div>`;
    const figures = `<div class="lsfigs">${tile(this.t('ls_shed'), String(today.shed || 0))}${tile(this.t('ls_avoided'), String(today.avoided || 0), HRP_POWER_TONE.green)}${tile(this.t('ls_peak'), today.peak != null ? power(today.peak, unit) : '—', today.peak > max ? HRP_POWER_TONE.red : '')}</div>`;
    const head = (title, right = '') => `<div class="lshead"><span class="lssec">${hrpEsc(title)}</span>${right}</div>`;
    const marginText = margin != null ? `<span class="lsmargin" style="color:${HRP_POWER_TONE[tone]}">${hrpEsc(this.t('ls_margin', { v: power(margin, unit) }))}</span>` : '';
    return `<div class="lswrap"><section class="card lscard"><div class="lspart">${head(`${this.t('ls_power')}${hrpShedRules(this._data).length > 1 ? ` · ${r.name}` : ''}`, marginText)}${chart}</div><div class="lspart">${head(this.t('ls_title'))}${this.powerJournal(a)}</div><div class="lspart lsend">${figures}</div></section><p class="lsnote">${hrpEsc(this.t('ls_note'))}</p></div>`;
  },

  tab_power() {
    const rules = hrpShedRules(this._data);
    if (!rules.length) return `<div class="empty">${hrpEsc(this.t('no_shedding'))}</div>`;
    return `<div class="lsgrid">${rules.map((r) => this.powerCard(r)).join('')}</div>`;
  },
};

Object.assign(HouseRulesPanel.prototype, HRP_POWER_METHODS);

export const HRP_POWER_CSS = `
  .lsgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 520px)); gap: 24px; align-items: start; }
  .lscard { display: block; overflow: hidden; }
  .lspart { padding: 4px 12px 12px; }
  .lspart:first-child { padding-top: 10px; }
  .lspart.lsend { padding: 0 12px 8px; }
  .lshead { display: flex; justify-content: space-between; align-items: center; margin: 4px 2px 8px; }
  .lssec { font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
  .lsmargin { font-size: 12px; font-weight: 700; }
  .lsbox { background: var(--hr-tile); border-radius: 10px; padding: 10px; }
  .lschart { padding: 8px; position: relative; }
  .lschart svg { display: block; }
  .lslimit { position: absolute; left: 8px; right: 8px; border-top: 1.5px dashed ${HRP_POWER_TONE.red}; }
  .lslabel { position: absolute; right: 12px; padding: 0 3px; border-radius: 4px; background: color-mix(in srgb, var(--hr-tile) 80%, transparent); font-size: 10.5px; font-weight: 700; color: ${HRP_POWER_TONE.red}; }
  .lsaxis { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); }
  .lsrow { display: flex; align-items: center; gap: 10px; padding: 7px 2px; border-bottom: 1px solid color-mix(in srgb, var(--primary-text-color, #212121) 7%, transparent); }
  .lsico { width: 30px; height: 30px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center; }
  .lsico ha-icon { --mdc-icon-size: 17px; }
  .lsn { font-weight: 600; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .lsm { font-size: 11.5px; color: var(--secondary-text-color); }
  .lsv { font-weight: 700; font-size: 13px; white-space: nowrap; }
  .lsfigs { display: flex; gap: 8px; }
  .lsfig { flex: 1; padding: 8px 10px; min-width: 0; }
  .lsfig .lsm { font-size: 11px; }
  .lsbig { font-weight: 700; font-size: 15px; white-space: nowrap; }
  .lsnote { margin: 10px 2px 0; font-size: 12px; line-height: 1.5; color: var(--secondary-text-color); }
`;
