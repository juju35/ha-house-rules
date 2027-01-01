import { HouseRulesBase } from "./base-card.js";
import { hrCount, hrLang, hrT } from "./core.js";
import { hrHouse, hrHouseSky } from "./house-scene.js";
import { rcOn } from "./in-place-redraw.js";
import { HR_SIM_CSS, hrClock, hrSim, hrSimHouse, hrSimPast, hrSimRows, hrSimRule, hrSimStates } from "./simulation.js";
import { hrEsc } from "./subscription.js";

export class HouseRulesSimulationCard extends HouseRulesBase {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    return {
      schema: [
        { name: 'rule', selector: { text: {} } },
        { name: 'title', selector: { text: {} } },
        { name: 'illustration_theme', selector: { select: { mode: 'dropdown', options: ['auto', 'day', 'night'] } } },
        { name: 'animations', default: true, selector: { boolean: {} } },
      ],
    };
  }

  // The windows follow the lights, whoever turns them on.
  watched(hass) {
    const rule = hrSimRule(this._data, this._config?.rule);
    return rule ? hrSimStates([rule], hass?.states) : '';
  }

  // The line under the title and the status pill.
  summary(sim) {
    const t = (key, vars) => hrT(this._hass, key, vars);
    const names = (rows) => rows.map((r) => r.name).join(', ');
    if (sim.bad.length) return { sub: `${names(sim.bad)} · ${sim.bad[0].line}`, status: hrCount(this._hass, 'sim_check', sim.bad.length), tone: 'amber' };
    const next = sim.next ? t('sim_next', { room: sim.next.name, time: hrClock(this._hass, sim.next.next) }) : '';
    if (sim.running) return { sub: names(sim.lit) || next || t('sim_over'), status: t('sim_running'), tone: 'green' };
    if (sim.away) return { sub: next || t(sim.started ? 'sim_over' : 'sim_none'), status: t('state.waiting'), tone: 'grey' };
    return { sub: t(sim.when === 'vacation' ? 'sim_vacation' : 'sim_away'), status: t('state.idle'), tone: 'grey' };
  }

  simHeader(title, s, rooms) {
    const n = this.night;
    const open = this.openPanel();
    return `<div class="shd${open ? ' has-open' : ''}"><svg class="ssky" aria-hidden="true" width="1600" height="90">${hrHouseSky(n)}</svg><svg class="shouse" aria-hidden="true" viewBox="184 0 210 90">${hrHouse(rooms, n)}</svg>${this.icon('mdi:home-lightbulb-outline', 'indigo')}<div class="sttl" lang="${hrLang(this._hass)}"><div class="ttl">${hrEsc(title)}</div><div class="sub">${hrEsc(s.sub)}</div></div><div class="spill">${this.pill(s.status, s.tone)}</div>${open}</div>`;
  }

  _render() {
    if (!this._config || !this._hass) return;
    const title = this._config.title || hrT(this._hass, 'type.presence_sim');
    const css = `<style>${HR_SIM_CSS}${HR_SIM_CARD_CSS}</style>`;
    const rule = hrSimRule(this._data, this._config.rule);
    if (!rule) {
      const sub = this._data === undefined ? '…' : hrT(this._hass, this._data === null ? 'not_loaded' : 'sim_no_rule');
      this.frame(`${css}${this.simHeader(title, { sub, status: '—', tone: 'grey' }, [])}`);
      return;
    }
    const sim = hrSim(this._hass, rule);
    const past = hrSimPast(this._hass, sim, this._history);
    this.frame(`${css}${this.simHeader(title, this.summary(sim), hrSimHouse(sim))}<div class="sbody">${hrSimRows(this._hass, sim)}${past ? `<div class="slast"><div class="shead">${hrEsc(past.title)}</div>${past.body}</div>` : ''}</div>`);
    for (const el of this.shadowRoot.querySelectorAll('[data-sim-retry]')) rcOn(el, 'click', () => this.call({ type: 'house_rules/simulation/retry', rule: rule.id, entity_id: el.dataset.simRetry }));
    for (const el of this.shadowRoot.querySelectorAll('[data-sim-history]')) {
      rcOn(el, 'click', () => {
        this._history = !this._history;
        this._render();
      });
    }
  }

  frame(inner) {
    super.frame(inner);
    this.shadowRoot.querySelector?.('ha-card')?.classList.toggle('night', this.night);
  }

  getCardSize() {
    return 7;
  }
}

export const HR_SIM_CARD_CSS = `
  .shd { position: relative; height: 90px; overflow: hidden; container-type: inline-size; }
  .ssky { position: absolute; right: 0; top: 0; }
  .shouse { position: absolute; right: 0; bottom: 0; width: 210px; height: 90px; overflow: visible; }
  .shd > .ico { position: absolute; left: 12px; top: 12px; }
  .sttl { position: absolute; left: 62px; right: 213px; top: 13px; hyphens: auto; -webkit-hyphens: auto; overflow-wrap: anywhere; }
  .sttl .ttl { font-size: 15px; line-height: 17px; color: #1d2330; }
  .sttl .sub { font-size: 12px; line-height: 15px; color: #3d4452; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  ha-card.night .sttl .ttl { color: #fff; }
  ha-card.night .sttl .sub { color: #d7deec; }
  .spill { position: absolute; top: 5px; right: 8px; }
  .spill .pill { height: 22px; font-size: 11.5px; padding: 0 9px; }
  .shd.has-open .spill { right: 34px; }
  /* Narrow: the house a little smaller, still on the grass. */
  @container (max-width: 380px) {
    .shouse { width: 175px; height: 75px; bottom: 1px; }
    .shd > .ico { display: none; }
    .sttl { left: 14px; right: 178px; }
  }
  .sbody { padding: 8px 4px 12px; }
  .sbody .simrow { background: none; padding: 6px 12px; }
  .sbody .simaxis { padding: 0 12px; }
  .sbody .simlegend { padding: 0 12px; }
  .slast { margin: 12px 12px 0; padding-top: 12px; border-top: 1px solid var(--divider-color); }
  .slast .simrow, .slast .simnights li { padding-left: 0; padding-right: 0; }
  .shead { font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--secondary-text-color); }
`;
