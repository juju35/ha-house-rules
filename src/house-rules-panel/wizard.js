// ---------- Rules tab: a rule written step by step (the wizard), or changed on one page (its sheet) ----------
import { hrpEsc, hrs } from "./helpers.js";
import { HouseRulesPanel } from "./panel.js";
import { HRP_NEEDS, HRP_WIZARD } from "./wizard-types.js";
import { hrwClean, hrwFields, hrwFits, hrwGet, hrwHms, hrwId, hrwKey, hrwList, hrwMissing, hrwOffset, hrwOthers, hrwPress, hrwSame, hrwSeconds, hrwSet, hrwSpan, hrwTime, hrwYaml } from "./wizard-rule.js";

const HRW_RESPECT = [['quiet_hours', 'quiet_hours'], ['nap', 'rm_nap'], ['away', 'nobody_home'], ['vacation', 'vacation'], ['alarm', 'wo_alarm'], ['calendar', 'calendar']];
const HRW_PRESSES = [['', 'wo_none'], ['toggle', 'wo_toggle'], ['turn_on', 'wo_turn_on'], ['turn_off', 'turn_off'], ['scene', 'wo_scene'], ['script', 'wo_script'], ['ack', 'wo_ack']];
const HRW_ACTED = ['light', 'switch', 'fan', 'cover', 'media_player', 'input_boolean', 'climate', 'lock'];
const HRW_UNITS = [[1, 's'], [60, 'min'], [3600, 'h']];
const HRW_NIGHT = [18, 24];
// What the evening is drawn from: the name of the rule or its notifications change nothing in it.
const HRW_EVENING = ['id', 'type', 'lights', 'windows', 'mode', 'weeks', 'days_back', 'jitter', 'duration_jitter'];
const HRW_BAR = 80; // px: the folded top bar covers what is above
const HRW_PAUSE = 250; // ms without a change before the evening is asked again
const hrwBare = (text) => String(text).toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
const hrwHex = (rgb) => `#${rgb.map((n) => Number(n).toString(16).padStart(2, '0')).join('')}`;

export const HRP_WIZARD_CSS = `
  .wz { display: flex; flex-direction: column; gap: 16px; }
  .wzhead { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .wzhead .grow { flex: 1 1 120px; }
  .wzhead h1, .wz h3 { margin: 0; font-weight: 600; }
  .wzhead h1 { font-size: 20px; line-height: 26px; outline: 0; }
  .wz h3 { font-size: 18px; line-height: 24px; outline: 0; }
  .wzsteps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); container-type: inline-size; }
  .wzstep { display: flex; align-items: center; gap: 10px; min-height: 52px; min-width: 0; padding: 4px 10px; border: 0; border-bottom: 3px solid transparent; background: none; color: var(--primary-text-color); font: inherit; text-align: left; cursor: pointer; }
  .wzstep.on { border-bottom-color: var(--hr-accent); }
  .wzstep[disabled] { cursor: default; opacity: .6; }
  .wzstep i { flex: none; width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; font-style: normal; font-size: 13px; font-weight: 600; background: var(--hr-tile); --mdc-icon-size: 16px; }
  .wzstep.done i { background: var(--hr-green-bg); color: var(--hr-green); }
  .wzstep > span { min-width: 0; }
  .wzstep b, .wzstep small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wzstep b { font-size: 14px; font-weight: 600; }
  .wzstep small { font-size: 12px; line-height: 16px; color: var(--secondary-text-color); }
  @container (max-width: 560px) { .wzstep { justify-content: center; } .wzstep > span { display: none; } }
  .wzfind { flex: 1 1 260px; max-width: 420px; height: 44px; border-radius: 22px; padding: 0 16px; font-size: 15px; }
  .wzneeds { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr)); gap: 8px; }
  .wzneed, .wzchoice { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 12px 6px 8px; border-radius: 10px; border: 1px solid var(--divider-color); background: var(--card-background-color); color: var(--primary-text-color); font: inherit; font-size: 14px; text-align: left; cursor: pointer; }
  .wzneed:hover, .wzchoice:hover { border-color: color-mix(in srgb, var(--primary-color) 45%, transparent); }
  .wzneed .sub { display: block; margin-top: 2px; }
  .wzneed.hint { border-color: color-mix(in srgb, var(--primary-color) 60%, transparent); background: color-mix(in srgb, var(--primary-color) 8%, var(--card-background-color)); }
  .wzneed:focus-visible, .wzchoice:focus-visible, .wztok:focus-visible, .wzstep:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .wzchoice { flex: 1 1 210px; flex-direction: column; align-items: flex-start; justify-content: flex-start; gap: 4px; padding: 12px 14px; }
  .wzchoice b { font-size: 15px; font-weight: 600; }
  .wzchoice.on { border-color: color-mix(in srgb, var(--primary-color) 70%, transparent); background: color-mix(in srgb, var(--primary-color) 8%, var(--card-background-color)); }
  .wzsay { margin: 0; font-size: 19px; line-height: 36px; text-wrap: pretty; }
  .wztok { display: inline; padding: 3px 8px; border-radius: 9px; border: 1px solid transparent; background: color-mix(in srgb, var(--primary-color) 10%, transparent); color: color-mix(in srgb, var(--primary-color) 40%, var(--primary-text-color, #212121)); font: inherit; font-weight: 600; line-height: 24px; cursor: pointer; }
  .wztok.on { border-color: color-mix(in srgb, var(--primary-color) 60%, transparent); }
  .wzcols { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; }
  .wzform { flex: 1.25 1 340px; }
  .wzlook { flex: 1 1 340px; display: flex; flex-direction: column; gap: 16px; }
  .wzform, .wzlook { min-width: 0; }
  .wzlook:empty { display: none; }
  .wzform.card { padding: 20px; box-sizing: border-box; display: flex; flex-direction: column; gap: 18px; }
  .wzf { display: flex; flex-direction: column; gap: 8px; min-width: 0; scroll-margin: 88px 0; }
  .wzf > .lab { font-size: 13px; color: var(--secondary-text-color); }
  .wzf.line { flex-direction: row; align-items: center; gap: 12px; min-height: 44px; }
  .wzf.line > .lab { flex: 1; font-size: 14px; color: var(--primary-text-color); }
  .wzf .row { flex-wrap: wrap; }
  .wzf > .picker { flex: none; }
  .wzf .row .picker { flex: 1 1 200px; }
  .wzf .row:has(> .wzchoice) { align-items: stretch; }
  .wzf .cell { height: 44px; font-size: 15px; }
  .wzf input[type=number] { width: 96px; }
  .wzf input[type=color] { width: 64px; padding: 4px; }
  .wzf input[type=text] { width: 100%; }
  .wzf .chip { min-height: 36px; }
  .wzgroup { display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px solid var(--divider-color); border-radius: 10px; }
  .wzgroup .row { align-items: flex-end; flex-wrap: nowrap; }
  .wzgroup .row > .wzf { flex: 1; }
  .wzmore { border-top: 1px solid var(--divider-color); }
  .wzmore > summary { line-height: 44px; font-weight: 600; cursor: pointer; }
  .wzmore > div { display: flex; flex-direction: column; gap: 18px; padding: 8px 0 4px; }
  .wzbar { position: sticky; bottom: 12px; z-index: 2; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 12px; background: var(--ha-card-background, var(--card-background-color, #fff)); box-shadow: 0 4px 16px rgba(0, 0, 0, .18); border: 1px solid var(--divider-color); }
  .wzbar .btn { min-height: 40px; padding: 0 18px; }
  .wzbar .grow { font-size: 13px; text-align: right; }
  .wzwarn { background: var(--hr-amber-bg); color: var(--hr-amber); }
  .wzok { background: var(--hr-green-bg); color: var(--hr-green); }
  .wz .sim .simlegend { display: none; }
  .wzat { grid-column: 3; width: calc(100% + 16px); height: 32px; margin: 0 -8px; accent-color: var(--primary-color); }
  @container (max-width: 520px) { .wzat { grid-column: 1 / -1; } }
  .wzuses { position: relative; display: flex; align-items: flex-end; gap: 8px; height: 140px; border-bottom: 1px solid var(--divider-color); }
  .wzuses > span { flex: 1; min-height: 2px; box-sizing: border-box; border: 1px solid #b98a2c; border-bottom: 0; border-radius: 4px 4px 0 0; background: rgba(237, 167, 28, .22); }
  .wzuses > span.cut { background: #eda71c; }
  .wzuses > i { position: absolute; left: 0; right: 0; border-top: 2px dashed var(--primary-color); }
  .wzusel { display: flex; gap: 8px; margin-top: 4px; font-size: 12px; text-align: center; color: var(--secondary-text-color); }
  .wzusel span { flex: 1; min-width: 0; }
`;

const HRP_WIZARD_METHODS = {
  // ---------- opening, moving, closing ----------
  /** A new rule: `rule` when it is known already (a suggestion), else the need to pick first. */
  openWizard(rule = null, step = 1) {
    this._ui.wizard = { id: null, step, from: this._middle(), rule: rule ? structuredClone(rule) : null, name: rule?.name || null, dry: true, q: '', at: 0, draw: 0, units: {}, look: {}, error: null };
    this.wzShow();
  },

  /** The sheet of a rule: false when the panel does not hold it (its YAML is edited then). */
  openSheet(id) {
    const raw = (this._data?.raw?.rules || []).find((r) => r.id === id);
    if (!raw || !HRP_WIZARD[raw.type]) return false;
    this._ui.wizard = { id, step: 0, rule: structuredClone(raw), base: structuredClone(raw), at: 0, draw: 0, units: {}, look: {}, error: null };
    this.wzShow();
    return true;
  },

  wzShow() {
    this._ui.editing = null;
    if (this._ui.tab !== 'rules') {
      this._ui.tab = 'rules';
      history.replaceState(null, '', '/house-rules/rules');
    }
    this.wzDraw(true);
  },

  /** Back to the list, where it was left; `saved`: at a new rule, once House Rules lists it. */
  closeWizard(saved = null) {
    const { id, from } = this._ui.wizard;
    this._ui.wizard = null;
    this._ui.show = saved;
    if (saved) setTimeout(() => this._ui.show === saved && (this._ui.show = null), 5000);
    this._render();
    if (this._ui.show !== null || !saved) this._toRule(id || from);
  },

  /** The sheet follows its rule changed elsewhere (house_rules.yaml, another window) while nothing is changed in it;
   * otherwise its bar says so before that version is replaced. */
  wzFollow() {
    const w = this._ui.wizard;
    if (!w?.id) return;
    const raw = (this._data?.raw?.rules || []).find((r) => r.id === w.id);
    w.moved = !raw || !hrwSame(raw, w.base);
    if (!raw || !w.moved || !hrwSame(w.rule, w.base)) return;
    w.rule = structuredClone(raw);
    w.base = structuredClone(raw);
    w.moved = false;
    setTimeout(() => this.wzLook(), 0);
  },

  /** Drawn again, then what it shows of the house is read again when it changed. `step`: another page, whose question
   * is brought in sight when it is not. */
  wzDraw(step = false) {
    this._render();
    if (step) {
      const title = this.shadowRoot.querySelector('.wz h3') || this.shadowRoot.querySelector('.wz h1');
      const at = title?.getBoundingClientRect?.().top;
      if (!(at > HRW_BAR && at < globalThis.innerHeight * 0.6)) this._toTop();
      title?.focus?.({ preventScroll: true });
    }
    this.wzLook();
  },

  /** To a step; `path`: to the field of that step a word of the sentence stands for. */
  wzGo(step, path) {
    const w = this._ui.wizard;
    const other = w.step !== step;
    w.step = step;
    if (!path) return this.wzDraw(other);
    this.wzDraw();
    const field = path.split('|').map((f) => this.shadowRoot.querySelector(`[data-wz-field="${f}"]`)).find(Boolean);
    field?.scrollIntoView({ block: 'nearest', behavior: 'instant' });
    field?.querySelector('button, input, select, ha-selector')?.focus?.({ preventScroll: true });
  },

  /** Drawn once per screen refresh, however fast the slider goes. */
  wzSoon() {
    this._wzFrame ||= requestAnimationFrame(() => {
      this._wzFrame = 0;
      this._render();
    });
  },

  wzPut(path, value, field) {
    const w = this._ui.wizard;
    const same = field && 'def' in field && JSON.stringify(field.k === 'dur' ? hrwSeconds(value) : value) === JSON.stringify(field.def);
    hrwSet(w.rule, path, same ? undefined : value);
    w.error = null;
    this.wzDraw();
  },

  wzField(path) {
    return hrwFields(this._ui.wizard.rule.type).find((field) => field.f === path);
  },

  // ---------- reading the house ----------
  /** What the preview shows: the evening of a simulation, the last uses of an appliance. Asked once for each question. */
  async wzLook() {
    const w = this._ui.wizard;
    if (!w?.rule) return;
    const { type } = w.rule;
    let ask = null;
    if (type === 'presence_sim' && hrwList(w.rule.lights).length) {
      const rule = Object.fromEntries(Object.entries(this.wzRule()).filter(([k]) => HRW_EVENING.includes(k)));
      ask = { type: 'house_rules/simulation/preview', rule, draw: w.draw };
    }
    if (type === 'auto_off' && hrwList(w.rule.entity_id).length) ask = { type: 'house_rules/usage', entity_id: hrwList(w.rule.entity_id)[0] };
    const key = JSON.stringify(ask);
    if (w.look.key === key) return;
    // What was shown stays until the answer comes: no empty block in between, that would move the page.
    const before = w.look.data;
    const again = w.look.key && w.look.key !== 'null';
    w.look = { key, data: ask ? before : null };
    if (!ask) {
      if (before) this._render();
      return;
    }
    const current = () => this._ui.wizard === w && w.look.key === key;
    if (again && type === 'presence_sim') {
      await new Promise((done) => setTimeout(done, HRW_PAUSE));
      if (!current()) return;
    }
    let answer;
    try {
      answer = { data: await this.ws(ask) };
    } catch (err) {
      answer = { data: null, error: err?.message || String(err) };
    }
    if (!current()) return;
    Object.assign(w.look, answer);
    this._render();
  },

  /** The rule as it would be saved now. */
  wzRule() {
    const w = this._ui.wizard;
    const rule = hrwClean(w.rule);
    if (w.id) return rule;
    const taken = (this._data?.raw?.rules || []).map((r) => r.id);
    const { id, name: _name, type, ...rest } = rule;
    return { id: id && !taken.includes(id) ? id : hrwId(rule, taken), name: w.name?.trim() || this.wzName(), type, ...rest, ...(w.dry ? { dry_run: true } : {}) };
  },

  /** The name proposed: the type, and what it acts on. */
  wzName() {
    const { rule } = this._ui.wizard;
    const what = rule.type === 'presence_sim' ? '' : this.wzSaid(HRP_WIZARD[rule.type].say.what);
    return `${this.t(`type.${rule.type}`)}${what ? ` · ${what}` : ''}`;
  },

  // ---------- the rule in a sentence ----------
  /** The value of a field as read ('' when it has none). `path`: "temperature|door", the first that has one. */
  wzSaid(path) {
    const { rule } = this._ui.wizard;
    const f = path.split('|').find((p) => hrwList(hrwGet(rule, p)).length) || path.split('|')[0];
    const field = this.wzField(f);
    const value = hrwGet(rule, f) ?? field?.def;
    if (value === undefined || value === null || !field) return '';
    if (['entity', 'entities', 'plugs', 'groups', 'room'].includes(field.k)) {
      const names = hrwList(value).map((v) => (field.k === 'groups' ? v.name : this.friendly(v?.entity_id || v))).filter(Boolean);
      return `${names.slice(0, 2).join(', ')}${names.length > 2 ? ` +${names.length - 2}` : ''}`;
    }
    if (!hrwFits(field, value)) return '…';
    if (field.k === 'dur') return hrwSpan(hrwSeconds(value));
    if (field.k === 'windows') return hrwList(value).map((x) => `${hrwTime(x.start)}–${hrwTime(x.end)}`).join(', ');
    if (field.k === 'choice') return this.t(field.texts[field.options.indexOf(value)]);
    return `${value}${field.unit ? ` ${field.unit}` : ''}`;
  },

  wzSentence() {
    const w = this._ui.wizard;
    const { say } = HRP_WIZARD[w.rule.type];
    const parts = this.t(`ws.${w.rule.type}`).split(/(\{\w+\})/);
    const html = parts.map((part) => {
      const path = say[part.slice(1, -1)];
      if (!part.startsWith('{') || !path) return hrpEsc(part);
      const said = hrpEsc(this.wzSaid(path) || '…');
      if (w.id) return `<b>${said}</b>`;
      const step = this.wzField(path.split('|')[0]).part === 'devices' ? 2 : 3;
      return `<button class="wztok${step === w.step ? ' on' : ''}" data-wz-step="${step}" data-wz-tok="${hrpEsc(path)}">${said}</button>`;
    });
    return `<p class="wzsay">${html.join('')}</p>`;
  },

  // ---------- the fields ----------
  wzControl(field) {
    const w = this._ui.wizard;
    const value = hrwGet(w.rule, field.f);
    const label = this.t(field.l);
    const attr = `data-wz="${field.f}" aria-label="${hrpEsc(label)}"`;
    const wrap = (body, line = false) => `<div class="wzf${line ? ' line' : ''}" data-wz-field="${field.f}"><span class="lab">${hrpEsc(label)}</span>${body}</div>`;
    if (!hrwFits(field, value)) return wrap(`<span class="sub small">${hrpEsc(this.t('wz_in_yaml'))}</span>`);
    const chip = (on, data, text) => `<button class="chip${on ? ' on' : ''}" aria-pressed="${Boolean(on)}" ${data}>${hrpEsc(text)}</button>`;
    const shown = value ?? field.def;
    switch (field.k) {
      case 'entity':
        return wrap(this.wzPicker(field.f, field));
      case 'entities':
        return wrap(`${this.wzRooms(field, hrwList(value))}${this.wzPicker(field.f, field, true)}`);
      case 'bool':
        return wrap(`<label class="sw"><input type="checkbox" ${attr} ${shown ? 'checked' : ''}><span></span></label>`, true);
      case 'text':
        return wrap(`<input type="text" class="cell" ${attr} value="${hrpEsc(shown ?? '')}">`);
      case 'time':
        return wrap(`<input type="time" class="cell" ${attr} value="${hrpEsc(hrwTime(value))}">`, true);
      case 'color':
        return wrap(`<input type="color" class="cell" ${attr} value="${hrwHex(shown)}">`, true);
      case 'num':
      case 'pct':
      case 'offset': {
        const n = field.k === 'pct' ? (value === undefined ? '' : Math.round(value * 100)) : field.k === 'offset' ? (hrwOffset(value ?? '') ?? '') : (shown ?? '');
        const limits = field.k === 'pct' ? { min: 0, max: 100 } : field;
        return wrap(`<span class="row"><input type="number" class="cell" ${attr} value="${n}" step="${field.step || 1}"${'min' in limits ? ` min="${limits.min}"` : ''}${'max' in limits ? ` max="${limits.max}"` : ''}><span class="sub">${{ pct: '%', offset: 'min' }[field.k] || field.unit || ''}</span></span>`, true);
      }
      case 'dur':
        return wrap(this.wzDuration(field, shown, chip));
      case 'choice':
        if (!field.helps) return wrap(`<select ${attr}>${field.options.map((o, i) => `<option value="${o}" ${o === shown ? 'selected' : ''}>${hrpEsc(this.t(field.texts[i]))}</option>`).join('')}</select>`);
        return wrap(`<div class="row">${field.options.map((o, i) => `<button class="wzchoice${o === shown ? ' on' : ''}" aria-pressed="${o === shown}" data-wz-choice="${field.f}|${o}"><b>${hrpEsc(this.t(field.texts[i]))}</b><span class="sub">${hrpEsc(this.t(field.helps[i]))}</span></button>`).join('')}</div>`);
      case 'respect':
        return wrap(`<div class="chips">${HRW_RESPECT.map(([key, text]) => chip(hrwList(value).includes(key), `data-wz-respect="${key}"`, this.t(text))).join('')}</div>`);
      case 'room': {
        const rooms = Object.keys(this._data?.rooms || {});
        if (value && !rooms.includes(value)) rooms.unshift(value);
        if (!rooms.length) return HRP_WIZARD[w.rule.type].need.some((group) => group[0] === 'room') ? wrap(`<div class="note"><span class="grow">${hrpEsc(this.t('wz_no_room'))}</span><button class="btn" data-tab="rooms">${this.t('tabs').rooms}</button></div>`) : '';
        return wrap(`<select ${attr}>${['', ...rooms].map((r) => `<option value="${hrpEsc(r)}" ${r === (value || '') ? 'selected' : ''}>${hrpEsc(r || '—')}</option>`).join('')}</select>`);
      }
      case 'windows':
        return wrap(`${hrwList(value).map((x, i) => `<div class="row">${['start', 'end'].map((k) => `<input type="time" class="cell" data-wz-window="${field.f}|${i}|${k}" aria-label="${hrpEsc(this.t(k === 'start' ? 'rm_nap_from' : 'rm_nap_to'))}" value="${hrpEsc(hrwTime(x[k]))}">`).join('<span aria-hidden="true">–</span>')}${this.wzRemove(`${field.f}|${i}`)}</div>`).join('')}<div>${chip(false, `data-wz-add="${field.f}"`, `+ ${this.t('wz_add')}`)}</div>`);
      case 'plugs':
        return wrap(`${hrwList(value).map((_, i) => `<div class="row">${this.wzPicker(`${field.f}.${i}.entity_id`, { domain: ['switch', 'light'] })}${this.wzPicker(`${field.f}.${i}.power`, { domain: ['sensor'], cls: ['power'] })}${this.wzRemove(`${field.f}|${i}`)}</div>`).join('')}<div>${chip(false, `data-wz-add="${field.f}"`, `+ ${this.t('wz_add')}`)}</div>`);
      case 'groups':
        return wrap(`${hrwList(value).map((group, i) => this.wzGroup(field.f, group, i)).join('')}<div>${chip(false, `data-wz-add="${field.f}"`, `+ ${this.t('wz_add')}`)}</div>`);
      case 'presses':
        return wrap(this.wzPresses(value || {}));
    }
    return '';
  },

  /** A group of grid_dimming: its name, its signal, its power, what dims it and its limit. */
  wzGroup(path, group, i) {
    const text = (key, label, attrs) => `<label class="wzf"><span class="lab">${hrpEsc(this.t(label))}</span><input class="cell" data-wz-in="${path}.${i}.${key}" ${attrs} value="${hrpEsc(group[key] ?? '')}"></label>`;
    const pick = (key, label, filter) => `<div class="wzf"><span class="lab">${hrpEsc(this.t(label))}</span>${this.wzPicker(`${path}.${i}.${key}`, filter)}</div>`;
    return `<div class="wzgroup"><div class="row">${text('name', 'rm_name', 'type="text"')}${this.wzRemove(`${path}|${i}`)}</div>${pick('signal', 'wf_gd_signal', { domain: ['binary_sensor', 'input_boolean', 'switch', 'sensor'] })}${pick('power', 'wf_power', { domain: ['sensor'], cls: ['power'] })}${pick('command', 'wf_gd_command', { domain: ['switch', 'number', 'input_boolean', 'input_number'] })}${text('limit', 'wf_limit', 'type="number" min="1" step="100" placeholder="4200"')}</div>`;
  },

  wzRemove(what) {
    return `<button class="rbtn plain" data-wz-remove="${hrpEsc(what)}" aria-label="${hrpEsc(this.t('remove'))}"><ha-icon icon="mdi:close"></ha-icon></button>`;
  },

  wzDuration(field, shown, chip) {
    const w = this._ui.wizard;
    const seconds = shown === undefined ? null : hrwSeconds(shown);
    const auto = seconds === null ? 60 : (HRW_UNITS.findLast(([u]) => seconds >= u && seconds % u === 0)?.[0] ?? 60);
    const unit = seconds !== null && seconds % (w.units[field.f] || auto) ? auto : w.units[field.f] || auto;
    const presets = (field.presets || []).map((s) => chip(s === seconds, `data-wz-preset="${field.f}|${s}"`, hrwSpan(s))).join('');
    return `${presets ? `<div class="chips">${presets}</div>` : ''}<span class="row"><input type="number" class="cell" min="0" data-wz="${field.f}" data-unit="${unit}" aria-label="${hrpEsc(this.t(field.l))}" value="${seconds === null ? '' : seconds / unit}"><select data-wz-unit="${field.f}" aria-label="${hrpEsc(this.t('wz_unit'))}">${HRW_UNITS.map(([u, text]) => `<option value="${u}" ${u === unit ? 'selected' : ''}>${text}</option>`).join('')}</select></span>`;
  },

  /** The lights (or shutters) of the rooms described, one press away. */
  wzRooms(field, chosen) {
    if (!field.rooms) return '';
    const known = Object.values(this._data?.rooms || {}).flatMap((room) => [...hrwList(room?.[field.rooms]), ...(field.rooms === 'lights' ? hrwList(room?.light) : [])]);
    const all = [...new Set(known)].filter((e) => typeof e === 'string');
    if (!all.length) return '';
    const every = all.every((e) => chosen.includes(e)) ? '' : `<button class="chip dashed" data-wz-all="${field.f}">${hrpEsc(this.t('wz_all'))}</button>`;
    return `<div class="chips">${all.map((e) => `<button class="chip${chosen.includes(e) ? ' on' : ''}" aria-pressed="${chosen.includes(e)}" data-wz-toggle="${field.f}|${hrpEsc(e)}">${hrpEsc(this.friendly(e))}</button>`).join('')}${every}</div>`;
  },

  wzPresses(presses) {
    const { rule } = this._ui.wizard;
    const told = this._hass?.states?.[rule.button]?.attributes?.event_types || [];
    const names = [...new Set([...told, ...Object.keys(presses)])];
    if (!names.length) return `<div class="note">${hrpEsc(this.t('wz_no_press'))}</div>`;
    return names
      .map((name) => {
        const press = presses[name];
        const simple = press ? hrwPress(press) : ['', ''];
        const head = `<span class="lab" style="flex:0 1 130px;overflow-wrap:anywhere">${hrpEsc(name)}</span>`;
        if (!simple) return `<div class="row">${head}<span class="sub small">${hrpEsc(this.t('wz_in_yaml'))}</span></div>`;
        const [what] = simple;
        const path = `presses.${hrwKey(name)}.${what}`;
        const target = what && what !== 'ack' ? this.wzPicker(path, { domain: ['scene', 'script'].includes(what) ? [what] : HRW_ACTED }) : '';
        return `<div class="row">${head}<select data-wz-press="${hrpEsc(name)}" aria-label="${hrpEsc(name)}">${HRW_PRESSES.map(([key, text]) => `<option value="${key}" ${key === what ? 'selected' : ''}>${hrpEsc(this.t(text))}</option>`).join('')}</select>${target}</div>`;
      })
      .join('');
  },

  /** Where an entity picker goes: put in by wzMount, so that a page drawn again leaves it alone. */
  wzPicker(path, { domain, cls }, many = false) {
    return `<div class="picker" data-wz-pick="${hrpEsc(path)}" data-domain="${domain.join()}" data-cls="${(cls || []).join()}"${many ? ' data-many' : ''}></div>`;
  },

  /** Home Assistant's entity pickers; without them (not loaded yet), a field that lists the entities. */
  wzMount() {
    const w = this._ui.wizard;
    if (!w?.rule) return;
    for (const box of this.shadowRoot.querySelectorAll('.picker[data-wz-pick]')) {
      const { wzPick: path, domain, cls } = box.dataset;
      const many = 'many' in box.dataset;
      const value = hrwList(hrwGet(w.rule, path));
      const set = (v) => this.wzPicked(path, many ? v : v[0]);
      const filter = domain.split(',').map((d) => ({ domain: d, ...(cls ? { device_class: cls.split(',') } : {}) }));
      if (!customElements.get('ha-selector')) {
        this.wzTyped(box, value, filter, many, set);
        continue;
      }
      let el = box.firstElementChild;
      if (!el) {
        el = document.createElement('ha-selector');
        el.selector = { entity: { filter, ...(many ? { multiple: true } : {}) } };
        el.required = false;
        el.addEventListener('value-changed', (ev) => {
          ev.stopPropagation();
          set(hrwList(ev.detail.value));
        });
        box.append(el);
      }
      el.hass = this._hass;
      const next = many ? value : value[0] || '';
      if (JSON.stringify(el.value ?? '') !== JSON.stringify(next)) el.value = next;
    }
  },

  wzTyped(box, value, filter, many, set) {
    const drawn = JSON.stringify(value);
    if (box.wzDrawn === drawn) return;
    box.wzDrawn = drawn;
    const states = this._hass?.states || {};
    const fits = (id) => filter.some((f) => id.startsWith(`${f.domain}.`) && (!f.device_class || f.device_class.includes(states[id].attributes?.device_class)));
    const list = `wz-${box.dataset.wzPick}`;
    const options = Object.keys(states).filter(fits).sort().map((id) => `<option value="${hrpEsc(id)}">${hrpEsc(this.friendly(id))}</option>`).join('');
    const chips = many ? value.map((id) => `<button class="chip on" data-drop="${hrpEsc(id)}" aria-label="${hrpEsc(`${this.t('remove')} ${this.friendly(id)}`)}">${hrpEsc(this.friendly(id))} ×</button>`).join('') : '';
    box.innerHTML = `${chips ? `<div class="chips" style="margin-bottom:8px">${chips}</div>` : ''}<input class="cell" style="width:100%" data-typed list="${hrpEsc(list)}" value="${many ? '' : hrpEsc(value[0] || '')}" placeholder="${filter.map((f) => f.domain).slice(0, 3).join(' / ')}"><datalist id="${hrpEsc(list)}">${options}</datalist>`;
    box.querySelector('input').addEventListener('change', (ev) => {
      const id = ev.target.value.trim();
      set(many ? [...new Set([...value, id].filter(Boolean))] : [id]);
    });
    for (const button of box.querySelectorAll('[data-drop]')) button.addEventListener('click', () => set(value.filter((id) => id !== button.dataset.drop)));
  },

  wzPicked(path, value) {
    const w = this._ui.wizard;
    // The shortcut of a press keeps its place while no entity is picked.
    if (path.startsWith('presses.') && !value) value = undefined;
    const plug = /^plugs\.(\d+)\.entity_id$/.exec(path);
    if (plug) {
      // The power sensor of the plug itself, when there is one.
      const { entities = {}, states = {} } = this._hass;
      const device = entities[value]?.device_id;
      const power = device && Object.keys(entities).find((e) => entities[e].device_id === device && states[e]?.attributes?.device_class === 'power');
      w.rule.plugs[plug[1]] = { ...w.rule.plugs[plug[1]], entity_id: value || '', ...(power ? { power } : {}) };
      return this.wzPut('plugs', w.rule.plugs);
    }
    if (/^(plugs|groups)\./.test(path)) value ||= undefined;
    if (path === 'button' && value !== w.rule.button) delete w.rule.presses;
    return path.startsWith('presses.') && value === undefined ? this.wzDraw() : this.wzPut(path, value);
  },

  // ---------- the preview ----------
  wzSim() {
    const w = this._ui.wizard;
    const data = w.look.data;
    if (w.rule.type !== 'presence_sim' || !data?.plan) return null;
    const hours = hrwList(w.rule.windows).flatMap((x) => [hrwSeconds(hrwTime(x.start)), hrwSeconds(hrwTime(x.end))]).filter((s) => s !== null);
    const times = [...hours, ...Object.values(data.plan).flat(2)];
    const [from, to] = times.length ? [Math.floor(Math.min(...times) / 3600), Math.ceil(Math.max(...times) / 3600)] : HRW_NIGHT;
    const last = Math.max(from + 1, to);
    const at = w.at && w.at >= from * 3600 && w.at <= last * 3600 ? w.at : ((from + last) / 2) * 3600;
    const kinds = hrs().roomKinds;
    const alone = (room) => Object.values(data.rooms).filter((r) => r === room).length === 1;
    const rows = Object.entries(data.plan).map(([light, periods]) => {
      const room = data.rooms[light];
      const on = periods.find(([a, b]) => at >= a && at < b);
      const next = periods.find(([a]) => a > at);
      const line = on ? this.t('sim_on') : next ? this.t('sim_at', { time: this.wzClock(next[0]) }) : this.t(periods.length ? 'sim_over' : 'sim_none');
      return {
        light,
        kind: kinds.find(([, re]) => re.test(`${room || ''} ${light}`))?.[0] || 'other',
        name: room && alone(room) ? room : this.friendly(light),
        state: on ? 'on' : 'off',
        line,
        sub: on ? this.t('sim_until', { time: this.wzClock(on[1]) }) : '',
        lit: Boolean(on),
        segments: periods.map((p) => [p === on ? 'done' : 'plan', ...p]),
      };
    });
    return { rows, at, from, to: last, running: true, rule: { id: '', simulation: { rooms: data.rooms } } };
  },

  wzClock(seconds) {
    const midnight = new Date();
    midnight.setHours(0, 0, 0, 0);
    return this.time(midnight.getTime() / 1000 + seconds);
  },

  wzPreview() {
    const w = this._ui.wizard;
    if (w.rule.type === 'presence_sim') return this.wzEvening();
    return `${w.rule.type === 'auto_off' ? this.wzUses() : ''}${this.wzNow()}`;
  },

  wzEvening() {
    const w = this._ui.wizard;
    const sim = this.wzSim();
    const icon = 'mdi:home-lightbulb-outline';
    if (!hrwList(w.rule.lights).length) return this.box(icon, this.t('wz_evening'), `<p class="sub">${hrpEsc(this.t('wz_no_light'))}</p>`);
    if (!sim) return this.box(icon, this.t('wz_evening'), w.look.error ? `<div class="note red">${hrpEsc(w.look.error)}</div>` : '<div class="empty">…</div>');
    const title = this.t(w.draw ? 'wz_other_evening' : 'wz_tonight', { time: this.wzClock(sim.at) });
    const again = `<span style="flex:1"></span><button class="btn sm" data-action="wz-draw"><ha-icon icon="mdi:dice-multiple-outline" style="--mdc-icon-size:16px"></ha-icon>${hrpEsc(this.t('wz_draw'))}</button>`;
    const guessed = (w.look.data.random || []).map((e) => this.friendly(e));
    const note = guessed.length ? `<p class="sub small">${hrpEsc(this.t('wz_random', { names: guessed.join(', ') }))}</p>` : '';
    const slide = `<div class="sim"><div class="simrow simaxis"><input type="range" class="wzat" id="hrp-wzat" aria-label="${hrpEsc(this.t('wz_scrub'))}" aria-valuetext="${hrpEsc(this.wzClock(sim.at))}" min="${sim.from * 3600}" max="${sim.to * 3600}" step="300" value="${sim.at}"></div></div>`;
    return this.box(icon, title, `${hrs().sim.rows(this._hass, sim)}${slide}${note}`, again);
  },

  wzUses() {
    const w = this._ui.wizard;
    const uses = w.look.data?.seconds || [];
    const after = hrwSeconds(w.rule.duration ?? '');
    const icon = 'mdi:timer-outline';
    if (!hrwList(w.rule.entity_id).length) return '';
    if (!w.look.data && !w.look.error) return this.box(icon, this.t('wz_uses'), '<div class="empty">…</div>');
    if (!uses.length || !after) return this.box(icon, this.t('wz_uses'), `<p class="sub">${hrpEsc(this.t('wz_uses_none'))}</p>`);
    const cut = uses.filter((s) => s > after).length;
    const top = Math.max(after, ...uses) * 1.1;
    const pct = (s) => `${((s / top) * 100).toFixed(1)}%`;
    const verdict = cut ? this.t(cut === 1 ? 'wz_cut_one' : 'wz_cut_other', { n: cut, total: uses.length }) : this.t('wz_cut_none');
    const bars = uses.map((s) => `<span class="${s > after ? 'cut' : ''}" style="height:${pct(s)}" title="${hrwSpan(s)}"></span>`).join('');
    return this.box(icon, this.t('wz_uses'), `<div class="ttl" style="margin-bottom:12px">${hrpEsc(verdict)}</div><div class="wzuses" aria-hidden="true">${bars}<i style="bottom:${pct(after)}"></i></div><div class="wzusel">${uses.map((s) => `<span>${s < 60 ? `${s} s` : Math.round(s / 60)}</span>`).join('')}</div><p class="sub small">${hrpEsc(this.t('wz_uses_help'))}</p>`);
  },

  /** The entities of the rule. */
  wzEntities() {
    const { rule } = this._ui.wizard;
    const ids = hrwFields(rule.type)
      .filter((field) => ['entity', 'entities', 'plugs', 'groups'].includes(field.k))
      .flatMap((field) => hrwList(hrwGet(rule, field.f)))
      .flatMap((v) => (typeof v === 'string' ? [v] : [v?.entity_id, v?.signal, v?.power, v?.command]))
      .filter(Boolean);
    return [...new Set(ids)];
  },

  /** What the page shows of their states, as one text: drawn again when it changes. */
  wzStates(states) {
    const { rule } = this._ui.wizard;
    if (!rule || rule.type === 'presence_sim') return '';
    return this.wzEntities().map((id) => `${id} ${states[id]?.state} ${states[id]?.attributes?.event_types || ''}`).join();
  },

  /** What the entities of the rule say now: a wrong one, or one that does not answer, is seen before saving. */
  wzNow() {
    const rows = this.wzEntities().map((id) => {
      const st = this._hass?.states?.[id];
      const bad = !st || ['unavailable', 'unknown'].includes(st.state);
      const text = !st ? this.t('wz_missing') : this._hass.formatEntityState?.(st) || `${st.state}${st.attributes?.unit_of_measurement ? ` ${st.attributes.unit_of_measurement}` : ''}`;
      return `<div class="wrow"><div class="grow"><div class="tname wrap">${hrpEsc(this.friendly(id))}</div><div class="sub small">${hrpEsc(id)}</div></div>${this.tint(text, bad && !id.startsWith('event.') ? 'amber' : 'grey')}</div>`;
    });
    return rows.length ? this.box('mdi:eye-outline', this.t('wz_now'), rows.join('')) : '';
  },

  // ---------- the pages ----------
  wizardView() {
    const w = this._ui.wizard;
    if (w.id) return this.wzSheet();
    const names = [this.t('wz_need'), this.t('rm_devices'), this.t('tabs').settings, this.t('ym_check')];
    const steps = names
      .map((name, i) => {
        const n = i + 1;
        const done = w.rule && n < w.step;
        const sub = n === 1 && w.rule ? this.t(`type.${w.rule.type}`) : '';
        return `<button class="wzstep${n === w.step ? ' on' : ''}${done ? ' done' : ''}" data-wz-step="${n}" ${n === w.step ? 'aria-current="step"' : ''} aria-label="${hrpEsc(`${n}. ${name}`)}" ${w.rule ? '' : 'disabled'}><i>${done ? '<ha-icon icon="mdi:check"></ha-icon>' : n}</i><span><b>${hrpEsc(name)}</b>${sub ? `<small>${hrpEsc(sub)}</small>` : ''}</span></button>`;
      })
      .join('');
    const head = this.wzHead(w.rule ? this.t(`type.${w.rule.type}`) : this.t('new_rule'), this.t('wz_step', { n: w.step }));
    return `<div class="wz">${head}<nav class="card wzsteps">${steps}</nav>${w.step === 1 || !w.rule ? this.wzNeeds() : this.wzStep()}</div>`;
  },

  wzHead(title, sub) {
    return `<div class="wzhead"><div class="grow"><h1 tabindex="-1">${hrpEsc(title)}</h1><div class="sub">${hrpEsc(sub)}</div></div><button class="btn" data-action="wz-yaml">${hrpEsc(this.t('wz_yaml'))}</button><button class="rbtn" data-action="wz-close" aria-label="${hrpEsc(this.t('close'))}"><ha-icon icon="mdi:close"></ha-icon></button></div>`;
  },

  wzNeeds() {
    const w = this._ui.wizard;
    const q = hrwBare(w.q.trim());
    const found = (group, type) => !q || hrwBare(`${this.t(`wn.${type}`)} ${this.t(`type.${type}`)} ${this.t(group)}`).includes(q);
    const groups = HRP_NEEDS.map(([group, types]) => [group, types.filter((type) => found(group, type))]).filter(([, types]) => types.length);
    const cards = groups.map(([group, types]) => `<section><h2>${hrpEsc(this.t(group))}</h2><div class="wzneeds">${types.map((type) => `<button class="wzneed" data-wz-type="${type}">${this.icon(hrs().icons[type], 'indigo')}<span class="tname wrap">${hrpEsc(this.t(`wn.${type}`))}</span></button>`).join('')}</div></section>`).join('');
    const hints = q ? [] : (this._data.suggestions || []).filter((s) => s.rule && HRP_WIZARD[s.type]).slice(0, 3);
    const spotted = hints.map((s) => {
      const [title, why] = this.suggestionText(s);
      return `<button class="wzneed hint" data-wz-hint="${hrpEsc(s.id)}">${this.icon(hrs().icons[s.type], 'amber')}<span><b>${hrpEsc(title)}</b><span class="sub">${hrpEsc(why)}</span></span></button>`;
    });
    return `<div class="wzhead"><h3 class="grow" tabindex="-1">${hrpEsc(this.t('wz_what'))}</h3><input type="search" class="cell wzfind" id="hrp-wzq" value="${hrpEsc(w.q)}" placeholder="${hrpEsc(this.t('wz_search'))}" aria-label="${hrpEsc(this.t('wz_search'))}"></div>${spotted.length ? `<section><h2>${hrpEsc(this.t('wz_spotted'))}</h2><div class="wzneeds">${spotted.join('')}</div></section>` : ''}${cards || `<div class="empty">${hrpEsc(this.t('wz_no_need'))}</div>`}`;
  },

  wzStep() {
    const w = this._ui.wizard;
    const spec = HRP_WIZARD[w.rule.type];
    let form;
    if (w.step === 2) form = `<h3 tabindex="-1">${hrpEsc(this.t('wz_devices'))}</h3>${this.wzFields(spec.devices)}`;
    else if (w.step === 3) form = `<h3 tabindex="-1">${hrpEsc(this.t('wz_settings'))}</h3>${this.wzFields(spec.settings)}${this.wzMore(spec.more)}`;
    else form = this.wzCheck();
    const missing = hrwMissing(w.rule).map((l) => this.t(l));
    const locked = Boolean(this._data?.source?.error);
    const last = w.step === 4;
    const say = last && missing.length ? this.t('wz_to_fill', { fields: missing.join(', ') }) : '';
    const go = last ? `<button class="btn primary" data-action="wz-save" ${missing.length || locked || w.busy ? 'disabled' : ''}>${this.t('save')}</button>` : `<button class="btn primary" data-wz-step="${w.step + 1}" data-wz-go>${hrpEsc(this.t('wz_continue'))}</button>`;
    return `${this.wzSentence()}<div class="wzcols"><section class="card wzform">${form}</section><div class="wzlook">${this.wzPreview()}</div></div><div class="wzbar"><button class="btn" data-wz-step="${w.step - 1}" data-wz-go>${hrpEsc(this.t('wz_back'))}</button><span class="grow">${hrpEsc(say)}</span>${go}</div>`;
  },

  wzFields(fields) {
    return fields.map((field) => this.wzControl(field)).join('');
  },

  wzMore(fields) {
    const others = hrwOthers(this._ui.wizard.rule);
    const kept = others.length ? `<p class="sub small">${hrpEsc(this.t('wz_kept', { keys: others.join(', ') }))}</p>` : '';
    return `<details class="wzmore" ${this._ui.wizard.more ? 'open' : ''}><summary data-wz-more>${hrpEsc(this.t('wz_more'))}</summary><div>${this.wzFields(fields)}</div></details>${kept}`;
  },

  /** On vacation mode, and it is off: the rule would wait without a word. */
  wzVacation() {
    const { rule } = this._ui.wizard;
    if (rule.type !== 'presence_sim' || (rule.when || 'vacation') !== 'vacation') return '';
    if (this._data.conditions?.vacation) return `<div class="note wzok">${hrpEsc(this.t('wz_vacation_on'))}</div>`;
    return `<div class="note wzwarn"><span class="grow">${hrpEsc(this.t('wz_vacation_off'))}</span><button class="btn" data-action="wz-vacation">${hrpEsc(this.t('wz_turn_on'))}</button></div>`;
  },

  wzCheck() {
    const w = this._ui.wizard;
    return `<h3 tabindex="-1">${hrpEsc(this.t('ym_check'))}</h3>${this.wzVacation()}${this.wzNamed(w.name ?? this.wzName())}${this.wzDry(w.dry)}<details class="wzmore"><summary>YAML</summary><pre class="code">${hrpEsc(hrwYaml(this.wzRule()))}</pre></details>${this.wzError()}`;
  },

  wzNamed(name) {
    return `<label class="wzf"><span class="lab">${hrpEsc(this.t('wz_name'))}</span><input type="text" class="cell" id="hrp-wzname" value="${hrpEsc(name)}"></label>`;
  },

  wzDry(on) {
    return `<label class="wzf line"><span class="lab">${hrpEsc(this.t('dry_run'))}<span class="sub small" style="display:block">${hrpEsc(this.t('wz_dry_help'))}</span></span><span class="sw"><input type="checkbox" id="hrp-wzdry" ${on ? 'checked' : ''}><span></span></span></label>`;
  },

  wzError() {
    const { error } = this._ui.wizard;
    return error ? `<div class="note red">${hrpEsc(error)}</div>` : '';
  },

  wzSheet() {
    const w = this._ui.wizard;
    const spec = HRP_WIZARD[w.rule.type];
    const rule = this.wzRule();
    const missing = hrwMissing(w.rule).map((l) => this.t(l));
    const changed = !hrwSame(w.rule, w.base);
    const say = missing.length ? this.t('wz_to_fill', { fields: missing.join(', ') }) : changed ? this.t(w.moved ? 'changed_elsewhere' : 'unsaved') : '';
    const ready = changed && !w.busy && !missing.length && !this._data?.source?.error;
    const form = `${this.wzVacation()}${this.wzNamed(w.rule.name || '')}${this.wzFields([...spec.devices, ...spec.settings])}${this.wzMore(spec.more)}${this.wzDry(w.rule.dry_run)}${this.wzError()}`;
    const head = this.wzHead(w.rule.name || w.id, `${this.t(`type.${w.rule.type}`)} · ${w.id}`);
    return `<div class="wz">${head}${this.wzSentence()}<div class="wzcols"><section class="card wzform">${form}</section><div class="wzlook">${this.wzPreview()}${this.box('mdi:code-tags', 'YAML', `<pre class="code">${hrpEsc(hrwYaml(rule))}</pre>`)}</div></div><div class="wzbar"><button class="btn red" data-action="wz-delete">${this.t('delete')}</button><span class="grow"${changed && w.moved ? ' style="color:var(--hr-amber)"' : ''}>${hrpEsc(say)}</span><button class="btn" data-action="wz-close">${this.t('cancel')}</button><button class="btn primary" data-action="wz-save" ${ready ? '' : 'disabled'}>${this.t('save')}</button></div></div>`;
  },

  // ---------- what the buttons do ----------
  async wzAction(name) {
    const w = this._ui.wizard;
    switch (name) {
      case 'close':
        this.closeWizard();
        break;
      case 'draw':
        w.draw += 1;
        this.wzDraw();
        break;
      case 'vacation':
        await this.ws({ type: 'house_rules/vacation', value: true });
        break;
      case 'yaml':
        await this.wzToYaml();
        break;
      case 'save':
        await this.wzSave();
        break;
      case 'delete':
        if (!confirm(this.t('confirm_delete', { name: w.rule.name || w.id }))) return;
        await this.ws({ type: 'house_rules/rule/delete', rule_id: w.id });
        if (this._ui.wizard === w) this.closeWizard();
        break;
    }
  },

  /** Goes on in the YAML editor: the rule as written in its file while nothing changed, with its comments. */
  async wzToYaml() {
    const w = this._ui.wizard;
    let text = w.rule ? hrwYaml(this.wzRule()) : null;
    if (w.id && hrwSame(w.rule, w.base)) text = (await this.ws({ type: 'house_rules/rule/yaml', rule_id: w.id })).yaml || text;
    if (this._ui.wizard !== w) return;
    this._ui.wizard = null;
    this.openEditor({ previous_id: w.id, text, error: null });
  },

  async wzSave() {
    const w = this._ui.wizard;
    if (w.busy) return;
    const rule = this.wzRule();
    w.busy = true;
    this._render();
    try {
      await this.ws({ type: 'house_rules/rule/save', rule, previous_id: w.id || undefined });
      this.toast(this.t('saved'));
      if (this._ui.wizard === w) this.closeWizard(w.id ? null : rule.id);
    } catch (err) {
      w.busy = false;
      if (err?.code === 'conflict') this._ui.conflict = { current: err.data?.current || '', mine: hrwYaml(rule), file: err.data?.file };
      else w.error = err?.message || String(err);
      this._render();
    }
  },

  wzStart(type) {
    const w = this._ui.wizard;
    if (w.rule?.type !== type) {
      w.rule = { type, ...structuredClone(HRP_WIZARD[type].start || {}) };
      w.name = null;
      w.look = {};
      w.units = {};
      w.more = false;
    }
    w.step = 2;
    this.wzDraw(true);
  },

  /** A control's value, in the rule's own words. */
  wzChanged(el) {
    const field = this.wzField(el.dataset.wz);
    const text = el.value.trim();
    const n = Number(text);
    let value = text;
    if (field.k === 'bool') value = el.checked;
    else if (field.k === 'dur') value = text === '' ? undefined : hrwHms(n * Number(el.dataset.unit));
    else if (field.k === 'pct') value = text === '' ? undefined : n / 100;
    else if (['num', 'offset'].includes(field.k)) value = text === '' ? undefined : n;
    else if (field.k === 'color') value = [1, 3, 5].map((i) => Number.parseInt(text.slice(i, i + 2), 16));
    this.wzPut(field.f, value, field);
  },

  bindWizard(on) {
    const ui = () => this._ui.wizard;
    const list = (path) => hrwList(hrwGet(ui().rule, path));
    const flip = (path, value) => this.wzPut(path, list(path).includes(value) ? list(path).filter((x) => x !== value) : [...list(path), value]);
    on('[data-wz-type]', 'click', (el) => this.wzStart(el.dataset.wzType));
    on('[data-wz-hint]', 'click', (el) => {
      const s = (this._data.suggestions || []).find((x) => x.id === el.dataset.wzHint);
      if (s) this.openWizard(s.rule, 4);
    });
    on('[data-wz-step]', 'click', (el) => {
      this.wzGo(Number(el.dataset.wzStep), el.dataset.wzTok);
    });
    on('#hrp-wzq', 'input', (el) => {
      ui().q = el.value;
      this._render();
    });
    on('#hrp-wzname', 'change', (el) => {
      if (ui().id) this.wzPut('name', el.value.trim());
      else {
        ui().name = el.value.trim() || null;
        this._render();
      }
    });
    on('#hrp-wzdry', 'change', (el) => {
      if (ui().id) this.wzPut('dry_run', el.checked || undefined);
      else {
        ui().dry = el.checked;
        this._render();
      }
    });
    on('#hrp-wzat', 'input', (el) => {
      ui().at = Number(el.value);
      this.wzSoon();
    });
    on('[data-wz]', 'change', (el) => this.wzChanged(el));
    on('[data-wz-in]', 'change', (el) => this.wzPut(el.dataset.wzIn, el.type === 'number' ? (el.value === '' ? undefined : Number(el.value)) : el.value.trim()));
    on('[data-wz-unit]', 'change', (el) => {
      const field = this.wzField(el.dataset.wzUnit);
      const seconds = hrwSeconds(hrwGet(ui().rule, field.f) ?? field.def ?? '');
      const input = el.closest('.wzf').querySelector('[data-wz]');
      ui().units[field.f] = Number(el.value);
      this.wzPut(field.f, seconds === null ? undefined : hrwHms((seconds / Number(input.dataset.unit)) * Number(el.value)), field);
    });
    on('[data-wz-preset]', 'click', (el) => {
      const [path, seconds] = el.dataset.wzPreset.split('|');
      delete ui().units[path];
      this.wzPut(path, hrwHms(Number(seconds)), this.wzField(path));
    });
    on('[data-wz-choice]', 'click', (el) => {
      const [path, value] = el.dataset.wzChoice.split('|');
      this.wzPut(path, value, this.wzField(path));
    });
    on('[data-wz-respect]', 'click', (el) => flip('respect', el.dataset.wzRespect));
    on('[data-wz-toggle]', 'click', (el) => flip(...el.dataset.wzToggle.split('|')));
    on('[data-wz-all]', 'click', (el) => {
      const near = [...el.parentElement.querySelectorAll('[data-wz-toggle]')].map((b) => b.dataset.wzToggle.split('|')[1]);
      this.wzPut(el.dataset.wzAll, [...new Set([...list(el.dataset.wzAll), ...near])]);
    });
    on('[data-wz-add]', 'click', (el) => {
      const path = el.dataset.wzAdd;
      this.wzPut(path, [...list(path), path === 'plugs' ? { entity_id: '', power: '' } : path === 'groups' ? { name: '' } : { start: '18:00', end: '23:00' }]);
    });
    on('[data-wz-remove]', 'click', (el) => {
      const [path, i] = el.dataset.wzRemove.split('|');
      this.wzPut(path, list(path).filter((_, k) => k !== Number(i)));
    });
    on('[data-wz-window]', 'change', (el) => {
      const [path, i, key] = el.dataset.wzWindow.split('|');
      this.wzPut(path, list(path).map((x, k) => (k === Number(i) ? { ...x, [key]: el.value } : x)));
    });
    on('[data-wz-press]', 'change', (el) => {
      const { rule } = ui();
      const presses = { ...rule.presses };
      const name = el.dataset.wzPress;
      const [, entity] = hrwPress(presses[name]) || ['', ''];
      const kept = !['scene', 'script'].includes(el.value) || entity.startsWith(`${el.value}.`) ? entity : '';
      if (!el.value) delete presses[name];
      else presses[name] = { [el.value]: el.value === 'ack' ? true : kept };
      this.wzPut('presses', presses);
    });
    // Folded or open, it stays so on the next drawing.
    on('[data-wz-more]', 'click', (el, ev) => {
      ev.preventDefault();
      ui().more = !el.closest('details').open;
      this._render();
    });
    this.wzMount();
  },
};

Object.assign(HouseRulesPanel.prototype, HRP_WIZARD_METHODS);
