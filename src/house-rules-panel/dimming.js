// The Load shedding tab, for a grid_dimming rule: each group against its limit now, the proof kept for two years (its
// figures and its export), and the last signals of the grid operator. All of it comes from the rule's attributes.
import { hrpEsc } from "./helpers.js";
import { HouseRulesPanel } from "./panel.js";
import { HRP_POWER_TONE } from "./power-tab.js";
import { hrwSpan } from "./wizard-rule.js";

const HRP_DIM_TONE = { dimmed: 'green', under: 'green', above: 'amber', late: 'red', unmeasured: 'amber', unknown: 'amber' };
const HRP_DIM_TEXT = { late: 'gd_above' };
const HRP_DIM_STATUS = { complied: ['gd_complied', 'green'], late: ['gd_late', 'red'], released: ['gd_released', 'grey'], above: ['gd_above', 'amber'], running: ['in_progress', 'amber'], unknown: ['gd_unmeasured', 'amber'] };
const HRP_DIM_FULL = 1.6; // The end of a bar: 1.6 times the limit, whose mark is always at the same place.

// What a group is, from its name and what dims it, for its icon.
const HRP_DIM_ICONS = [
  ['mdi:ev-station', /\bev\b|wallbox|charger|charging|borne|recharge|voiture|\bcar\b|\bauto\b|ladestation|laadpaal|elbil|зарядн/],
  ['mdi:water-boiler', /water.?heater|chauffe.?eau|cumulus|ballon|boiler|warmwasser|termo|scaldabagno|бойлер|vattenvärm|varmtvand/],
  ['mdi:home-battery', /batter|\bakku|\baccu\b|speicher|batería|bateria|батаре|батери|акумул|аккумул|μπαταρ|akumul/],
  ['mdi:air-conditioner', /air.?con|\bclim\b|climatis|klimaanlage|klimaanl|\bairco\b|aire.acond|ar.condic|condizionator|klimatyz|klimatiz|кондиц|κλιματισ|légkond|aer.condi/],
  ['mdi:heat-pump', /heat.?pump|pompe.?[aà].?chaleur|\bpac\b|w[aä]rmepumpe|\bhvac\b|bomba.de.calor|pompa.di.calore|warmtepomp|värmepump/],
];
export function hrpDimIcon(group) {
  const text = `${group.name} ${String(group.command || '').replace(/[._]/g, ' ')}`.toLowerCase();
  return HRP_DIM_ICONS.find(([, re]) => re.test(text))?.[0] || 'mdi:power-plug';
}

/** The grid_dimming rules the tab shows. */
export function hrpDimRules(data) {
  return (data?.rules || []).filter((r) => r.type === 'grid_dimming' && r.attributes?.groups?.length);
}

/** The groups of a rule as the loads of the header's scene: the gauge is the one with the least margin. */
export function hrpDimScene(rule) {
  const { groups } = rule.attributes;
  const known = groups.filter((g) => g.power != null);
  const worst = [...known].sort((a, b) => a.limit - a.power - (b.limit - b.power))[0];
  return {
    ...(worst ? { max_power: worst.limit, power: worst.power, margin: worst.limit - worst.power } : {}),
    unit: 'W',
    loads: groups.map((g) => g.command),
    shed: groups.filter((g) => g.state === 'dimmed').map((g) => g.command),
  };
}

/** How long, to the second under ten minutes: "20 s", "34 min", "1 h 48". */
const hrpDimSpan = (seconds) => hrwSpan(seconds < 600 ? Math.max(0, Math.round(seconds)) : Math.round(seconds / 60) * 60);
const kw = (watts) => (watts == null ? '—' : `${(watts / 1000).toFixed(1)} kW`);

const HRP_DIM_METHODS = {
  dimGroup(g) {
    const tone = HRP_DIM_TONE[g.state];
    const c = tone ? HRP_POWER_TONE[tone] : 'var(--secondary-text-color)';
    const width = g.power == null ? 0 : Math.min(100, (Math.max(0, g.power) / g.limit / HRP_DIM_FULL) * 100);
    const again = g.again_at > Date.now() / 1000 ? this.t('gd_again', { time: this.time(g.again_at) }) : '';
    // On one line, whatever it says: the page does not move each time a group is asked again.
    const since = again ? this.time(g.since) : g.since ? this.t('gd_since', { time: this.time(g.since), d: hrpDimSpan(Date.now() / 1000 - g.since) }) : '';
    const sub = [since, again].filter(Boolean).join(' · ');
    return `<div class="lsrow"><div class="lsico" style="background:color-mix(in srgb,${c} 16%,transparent);color:${c}"><ha-icon icon="${hrpDimIcon(g)}"></ha-icon></div><div class="grow gdg"><div class="gdl"><span class="lsn">${hrpEsc(g.name)}</span><span class="lsv" style="color:${c}">${hrpEsc(this.t(HRP_DIM_TEXT[g.state] || `gd_${g.state}`))}</span></div><div class="gdbar" aria-hidden="true"><b style="width:${width.toFixed(1)}%;background:${c}"></b><i></i></div><div class="gdl lsm"><span class="gds">${hrpEsc(sub)}</span><span class="gdw">${kw(g.power)} / ${kw(g.limit)}</span></div></div></div>`;
  },

  dimProof(a) {
    const proof = a.proof;
    if (!proof) return '';
    const tile = (label, value, color) => `<div class="kpi"><b style="color:${color || 'inherit'}">${value}</b><span class="sub small">${hrpEsc(this.t(label))}</span></div>`;
    const button = (year, text, icon = '') => `<button class="btn sm" data-proof="${year}">${icon}${hrpEsc(text)}</button>`;
    const icon = '<ha-icon icon="mdi:download" style="--mdc-icon-size:16px"></ha-icon>';
    const buttons = proof.years.length ? `<div class="chips gdx">${button(proof.years[0], this.t('gd_export', { year: proof.years[0] }), icon)}${button('', this.t('gd_all_years'))}</div>` : '';
    return this.box('mdi:shield-check-outline', this.t('gd_proof'), `<div class="lsfigs">${tile('gd_signals', proof.signals)}${tile('gd_complied', proof.complied, HRP_POWER_TONE.green)}${tile('gd_late', proof.late, proof.late ? HRP_POWER_TONE.red : '')}</div><p class="lsnote">${hrpEsc(this.t('gd_proof_help'))}</p>${buttons}`);
  },

  dimSignals(a) {
    const heads = ['gd_signal', 'gd_group', 'gd_before', 'gd_lasted', 'gd_after'].map((key) => this.t(key));
    const day = (ts) => new Date(ts * 1000).toLocaleDateString(this._hass?.locale?.language || undefined, { weekday: 'short', day: 'numeric', month: 'short' });
    const rows = a.signals.map((s) => {
      const [text, tone] = HRP_DIM_STATUS[s.status];
      const already = s.before != null && s.before <= s.limit && !s.under_after;
      const after = s.under_after == null ? '—' : already ? this.t('gd_already') : hrpDimSpan(s.under_after);
      const cells = [`${day(s.start)} ${this.time(s.start)}`, s.name, kw(s.before), hrpDimSpan((s.end || Date.now() / 1000) - s.start), after];
      return `<tr>${cells.map((cell, i) => `<td class="c${i}" data-l="${i === 4 && already ? '' : hrpEsc(heads[i])}">${hrpEsc(cell)}</td>`).join('')}<td class="c5"><span class="lsv" style="color:${HRP_POWER_TONE[tone] || 'var(--secondary-text-color)'}">${hrpEsc(this.t(text))}</span></td></tr>`;
    });
    const table = `<table class="gdt"><thead><tr>${heads.map((head) => `<th>${hrpEsc(head)}</th>`).join('')}<th></th></tr></thead><tbody>${rows.join('')}</tbody></table>`;
    return this.box('mdi:history', this.t('gd_signals'), rows.length ? table : `<div class="lsm">${hrpEsc(this.t('gd_none'))}</div>`);
  },

  dimCard(r) {
    const a = r.attributes;
    const on = a.groups.filter((g) => g.since).length;
    const count = on ? `<span class="lsmargin" style="color:${HRP_POWER_TONE.amber}">${hrpEsc(this.count('gd_active', on))}</span>` : '';
    const title = `${this.t('gd_now')}${hrpDimRules(this._data).length > 1 ? ` · ${r.name}` : ''}`;
    const now = this.box('mdi:transmission-tower', title, a.groups.map((g) => this.dimGroup(g)).join(''), count);
    return `<div class="gd"><div class="split"><div class="sgrid power">${now}${this.dimProof(a)}</div></div>${a.proof ? this.dimSignals(a) : ''}</div>`;
  },

  /** The signals begun in `year`, minute by minute, as a CSV file; '' for all the years, a file each in a zip. */
  async dimExport(year) {
    let answer;
    try {
      answer = await this.ws({ type: 'house_rules/proof/export', ...(year ? { year: Number(year) } : {}) });
    } catch (err) {
      this.toast(err?.message || String(err));
      return;
    }
    // The mark at the start tells a spreadsheet that the names are in UTF-8.
    if (year) this.saveFile(`\ufeff${answer.csv}`, `grid_dimming_${year}.csv`, 'text/csv;charset=utf-8');
    else this.saveFile(Uint8Array.from(atob(answer.zip), (c) => c.charCodeAt(0)), 'grid_dimming.zip', 'application/zip');
  },
};

Object.assign(HouseRulesPanel.prototype, HRP_DIM_METHODS);

export const HRP_DIM_CSS = `
  .gd { display: flex; flex-direction: column; gap: 16px; }
  .gdg { min-width: 0; }
  .gdl { display: flex; justify-content: space-between; gap: 8px; }
  .gds { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .gdw { white-space: nowrap; }
  .gdbar { position: relative; height: 8px; border-radius: 4px; margin: 5px 0 4px; background: color-mix(in srgb, var(--primary-text-color, #212121) 12%, transparent); }
  .gdbar b { display: block; height: 100%; border-radius: 4px; }
  .gdbar i { position: absolute; left: ${100 / HRP_DIM_FULL}%; top: -3px; width: 2px; height: 14px; background: var(--primary-text-color); }
  .gd .lsfigs { margin-top: 0; }
  .gdx { margin-top: 12px; }
  .gdt { width: 100%; border-collapse: collapse; font-size: 13px; }
  .gdt th { text-align: start; font-weight: 500; font-size: 11.5px; color: var(--secondary-text-color); padding: 4px 8px 6px 2px; }
  .gdt td { padding: 9px 8px 9px 2px; border-top: 1px solid color-mix(in srgb, var(--primary-text-color, #212121) 7%, transparent); overflow-wrap: anywhere; }
  .gdt .c1 { font-weight: 600; }
  .gdt .c5 { text-align: end; }
  @media (max-width: 600px) {
    .gdt, .gdt tbody { display: block; }
    .gdt thead { display: none; }
    .gdt tr { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 12px; padding: 9px 2px; border-top: 1px solid color-mix(in srgb, var(--primary-text-color, #212121) 7%, transparent); }
    .gdt tr:first-child { border-top: 0; }
    .gdt td { padding: 0; border: 0; }
    .gdt .c0, .gdt .c2, .gdt .c3, .gdt .c4 { font-size: 11.5px; color: var(--secondary-text-color); }
    .gdt .c1 { order: -2; font-size: 14px; }
    .gdt .c5 { order: -1; }
    .gdt .c3, .gdt .c2 { text-align: end; }
    .gdt .c2::before, .gdt .c4::before { content: attr(data-l) " "; }
    .gdt .c4 { order: 1; } .gdt .c2 { order: 2; }
  }
`;
