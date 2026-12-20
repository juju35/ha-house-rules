// The YAML tab, laid out as System Hub's: the band on top (checked or not, the lines changed, Discard, Check, Apply asked
// first), one line (where the document lives, Copy, Export, Import), the editor with, beside it, its plan (each top-level
// key, a click goes to it) and what the last check found (Before applying). house_rules/yaml/check reads the text without
// saving; house_rules/yaml/save applies it (house_rules.yaml, or the integration's storage without the file).
import { hrpEsc } from "./helpers.js";
import { HouseRulesPanel } from "./panel.js";

// The plan of a YAML document: each top-level key (its line, how many items it holds) and, under it, what matters in
// the configuration — each setting, each room, each rule (by its id, or its name, with its type) — each with its line
const HRP_PLAN_KEY = /^([A-Za-z_][\w-]*):(.*)$/;
const hrpPlanUnquote = (v) => String(v || '').replace(/\s+#.*$/, '').trim().replace(/^(['"])(.*)\1$/, '$2');

export function hrpYamlPlan(text) {
  const lines = String(text || '').split('\n');
  const blank = (l) => /^\s*(#.*)?$/.test(l);
  const indent = (l) => l.match(/^\s*/)[0].length;
  const plan = [];
  lines.forEach((line, i) => {
    const m = HRP_PLAN_KEY.exec(line);
    if (!m) return;
    const item = { key: m[1], path: m[1], line: i, count: null, children: [] };
    plan.push(item);
    const inline = hrpPlanUnquote(m[2]);
    if (inline.startsWith('[') && inline.endsWith(']')) {
      item.count = inline.slice(1, -1).trim() ? inline.slice(1, -1).split(',').length : 0;
      return;
    }
    if (inline) return;
    // The block under the key: up to the next top-level key
    let end = i + 1;
    while (end < lines.length && !HRP_PLAN_KEY.test(lines[end])) end += 1;
    const body = [];
    for (let j = i + 1; j < end; j++) if (!blank(lines[j])) body.push(j);
    if (!body.length) return;
    const lead = indent(lines[body[0]]);
    if (/^\s*- /.test(lines[body[0]])) {
      // A list (rules): an entry per item, named by its id (else its name), with its type
      const starts = body.filter((j) => indent(lines[j]) === lead && /^\s*- /.test(lines[j]));
      starts.forEach((start, n) => {
        const stop = starts[n + 1] ?? end;
        const fields = {};
        for (let j = start; j < stop; j++) {
          const f = /^\s*(?:- )?([A-Za-z_][\w-]*):\s*(.*)$/.exec(lines[j]);
          const at = j === start ? lead + 2 : indent(lines[j]);
          if (f && at === lead + 2 && !(f[1] in fields)) fields[f[1]] = hrpPlanUnquote(f[2]);
        }
        const name = fields.id || fields.name || `#${n + 1}`;
        item.children.push({ key: name, path: `${item.key}.${name}`, line: start, sub: fields.type || '' });
      });
      item.count = starts.length;
    } else {
      // A mapping (settings, rooms): an entry per key at its first indentation
      for (const j of body) {
        if (indent(lines[j]) !== lead) continue;
        const f = /^\s*((?:"[^"]*"|'[^']*'|[^:#][^:]*?)):(?:\s|$)/.exec(lines[j]);
        if (f) item.children.push({ key: hrpPlanUnquote(f[1]), path: `${item.key}.${hrpPlanUnquote(f[1])}`, line: j, sub: '' });
      }
      item.count = item.children.length;
    }
  });
  return plan;
}

// How many lines an edit changes: the common start and end set aside, the lines kept in between found by their longest
// common sequence; a line changed, added or removed counts once (an inserted line does not shift the count of the rest)
export function hrpYamlLines(a, b) {
  const x = String(a ?? '').split('\n');
  const y = String(b ?? '').split('\n');
  let start = 0;
  while (start < x.length && start < y.length && x[start] === y[start]) start += 1;
  let ex = x.length;
  let ey = y.length;
  while (ex > start && ey > start && x[ex - 1] === y[ey - 1]) {
    ex -= 1;
    ey -= 1;
  }
  const n = ex - start;
  const m = ey - start;
  if (!n || !m) return Math.max(n, m);
  // A very large edit (a whole file pasted): line by line, without the common sequence
  if (n * m > 4e6) return Math.max(n, m);
  let prev = new Uint32Array(m + 1);
  let row = new Uint32Array(m + 1);
  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) row[j] = x[start + i - 1] === y[start + j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], row[j - 1]);
    [prev, row] = [row, prev];
  }
  return Math.max(n, m) - prev[m];
}

export const HRP_YAML_CSS = `
  .ymband { padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; }
  .ymtiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }
  .ymtile { display: flex; flex-direction: column; justify-content: center; gap: 2px; min-height: 64px; padding: 10px 14px; border-radius: 10px; background: var(--hr-tile); box-sizing: border-box; }
  .ymtile .ymbig { font-size: 20px; font-weight: 600; line-height: 26px; }
  .ymtile:is(.good, .warn, .bad) .ymbig { color: var(--tone-fg); }
  .ymtile:is(.warn, .bad) { background: var(--tone-bg); }
  .btn[aria-busy='true'] { opacity: .5; cursor: progress; }
  .ymconfirm { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 12px; background: color-mix(in srgb, var(--primary-color) 10%, transparent); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--primary-color) 40%, transparent); font-size: 14px; }
  .ymhead { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .ymhead > .sub { flex: 1 1 300px; }
  .ymgrid { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
  .ymgrid textarea.file { min-height: max(480px, calc(100vh - 260px)); margin: 0; font-size: 13px; line-height: 20px; white-space: pre; }
  .ymside { position: sticky; top: 12px; display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .ymside .card { padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }
  .ymsec { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; }
  .ymsec .ico { width: 36px; height: 36px; }
  .ymsec .ico ha-icon { --mdc-icon-size: 20px; }
  .ymsec .cnt { margin-left: auto; font-size: 13px; font-weight: 600; color: var(--secondary-text-color); }
  .ymkeys { display: flex; flex-direction: column; gap: 2px; max-height: max(480px, calc(100vh - 380px)); overflow-y: auto; margin: 0 -4px; padding: 0 4px; }
  .ymkey { display: flex; align-items: baseline; gap: 2px; padding: 6px 8px; border: 0; border-radius: 8px; background: none; color: var(--primary-text-color); font: inherit; text-align: left; cursor: pointer; }
  .ymkey code { font: 13px var(--code-font-family, ui-monospace, monospace); }
  .ymkey .sub { font-size: 12px; }
  .ymkey.top { font-weight: 600; }
  .ymkey.top code { font-weight: 600; }
  .ymkey.child { padding: 4px 8px 4px 22px; gap: 6px; min-width: 0; }
  .ymkey.child code { font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
  .ymkey.child .sub { margin-left: auto; flex: none; max-width: 45%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ymkey:hover, .ymkey.on { background: var(--hr-tile); }
  .ymkey:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .ymrows { display: flex; flex-direction: column; gap: 6px; }
  .ymrow { display: flex; gap: 8px; align-items: flex-start; padding: 8px 10px; border-radius: 10px; background: var(--hr-tile); font-size: 12px; line-height: 16px; min-width: 0; --mdc-icon-size: 16px; }
  .ymrow > ha-icon { flex: none; color: var(--tone-fg, var(--secondary-text-color)); }
  .ymrow .grow { overflow-wrap: anywhere; }
  .ymgo { display: block; width: 100%; padding: 0; border: 0; border-radius: 10px; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
  .ymgo:hover .ymrow { box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--hr-red) 45%, transparent); }
  .ymgo:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  .ymrow code { font-size: 12px; font-weight: 600; }
  .ymrow .what { color: var(--secondary-text-color); }
  @media (max-width: 760px) { .ymgrid { grid-template-columns: minmax(0, 1fr); } .ymside { position: static; } .ymside .ymplan { display: none; } }
`;

const HRP_YAML_METHODS = {
  tab_yaml() {
    const y = this._ui.yaml;
    if (!y) {
      this.loadYaml();
      return '<div class="empty">…</div>';
    }
    const file = y.mode === 'yaml';
    const help = file ? this.t('yaml_file_help', { path: y.path || 'house_rules.yaml' }) : this.t('yaml_storage_help');
    const head = `<div class="ymhead">${this.pill(file ? this.t('source_yaml') : this.t('source_storage'), file ? 'indigo' : 'grey')}<div class="sub">${hrpEsc(help)}</div>${file ? '' : `<button class="btn" data-action="switch-yaml">${this.t('switch_yaml')}</button>`}<button class="btn" data-action="copy"><ha-icon icon="mdi:content-copy" style="--mdc-icon-size:16px"></ha-icon>${this.t('copy')}</button><button class="btn" data-ym="export"><ha-icon icon="mdi:download" style="--mdc-icon-size:16px"></ha-icon>${this.t('ym_export')}</button><button class="btn" data-ym="import"><ha-icon icon="mdi:upload" style="--mdc-icon-size:16px"></ha-icon>${this.t('ym_import')}</button></div>`;
    let notes = file && y.includes ? `<div class="note">${hrpEsc(this.t('yaml_includes'))}</div>` : '';
    if (y.error) notes += `<div class="note red" role="alert">${hrpEsc(y.error)}</div>`;
    const editor = `<textarea id="hrp-file" class="file ymtext" spellcheck="false" autocapitalize="off" autocomplete="off" aria-label="YAML">${hrpEsc(y.text)}</textarea>`;
    return `<div class="stack ymtab"><section class="card ymband">${this.ymBand()}</section><div class="stack">${head}${notes}<div class="ymgrid">${editor}<div class="ymside">${this.ymSide()}</div></div></div></div>`;
  },

  // The check of the text being edited, when it is the one checked (edited since, it is to do again)
  ymCheck() {
    const y = this._ui.yaml;
    return y?.check && y.check.text === y.text ? y.check : null;
  },

  ymTile(big, sub, tone) {
    const [fg, bg] = tone ? this.tone(tone) : [];
    const style = tone ? ` style="--tone-fg:${fg};--tone-bg:${bg}"` : '';
    return `<div class="ymtile ${tone ? { green: 'good', amber: 'warn', red: 'bad' }[tone] : ''}"${style}><div class="ymbig">${big}</div><div class="sub small">${hrpEsc(sub)}</div></div>`;
  },

  // The band on top: valid or not, the lines changed, Discard, Check, Apply (asked first)
  ymBand() {
    const y = this._ui.yaml;
    const edited = y.text !== y.original;
    const check = this.ymCheck();
    let state;
    if (!check) state = [this.t(edited ? 'ym_to_check' : 'ym_saved'), edited ? '' : 'green'];
    else state = check.valid ? [this.t('ym_valid'), 'green'] : [this.t('ym_invalid'), 'red'];
    const lines = edited ? hrpYamlLines(y.original, y.text) : 0;
    const tiles = `<div class="ymtiles">${this.ymTile(hrpEsc(state[0]), this.t(check ? 'ym_checked' : 'ym_not_checked'), state[1])}${this.ymTile(`<b>${lines}</b>`, this.t('ym_lines_changed'), lines ? 'amber' : '')}</div>`;
    const canApply = Boolean(check?.valid && (check.changes.length || edited));
    const busy = y.busy;
    // Ids: a redraw of the whole panel gives the focus back to the button that had it; Check and Apply stay focusable
    // while a request runs (aria-busy, a click then does nothing) so that the focus does not jump away from them
    const actions = `<div class="row end"><button class="btn" id="ym-revert" data-ym="revert" ${edited ? '' : 'disabled'}><ha-icon icon="mdi:undo" style="--mdc-icon-size:16px"></ha-icon>${this.t('ym_discard')}</button><button class="btn" id="ym-check" data-ym="check" ${busy ? 'aria-busy="true"' : ''}><ha-icon icon="mdi:check-decagram-outline" style="--mdc-icon-size:16px"></ha-icon>${this.t('ym_check')}</button><button class="btn primary" id="ym-ask" data-ym="ask" ${canApply ? '' : 'disabled'}><ha-icon icon="mdi:content-save-outline" style="--mdc-icon-size:16px"></ha-icon>${this.t('ym_apply')}</button></div>`;
    const n = check?.changes.length || 0;
    const confirm = y.ask
      ? `<div class="ymconfirm" role="alertdialog"><span class="grow">${hrpEsc(n ? this.count('ym_confirm', n) : this.t('ym_confirm_layout'))}</span><button class="btn primary" id="ym-apply" data-ym="apply" ${busy ? 'aria-busy="true"' : ''}>${this.t('ym_apply')}</button><button class="btn" id="ym-cancel" data-ym="cancel">${this.t('cancel')}</button></div>`
      : '';
    return `${tiles}${actions}${confirm}`;
  },

  ymValue(v) {
    if (v === undefined || v === null) return '—';
    return typeof v === 'string' ? v : JSON.stringify(v);
  },

  ymRow(icon, tone, path, what) {
    const style = tone ? ` style="--tone-fg:${this.tone(tone)[0]}"` : '';
    return `<div class="ymrow"${style}><ha-icon icon="${icon}"></ha-icon><div class="grow">${path ? `<code>${hrpEsc(path)}</code> ` : ''}<span class="what">${what}</span></div></div>`;
  },

  // Beside the editor: the plan, then what the last check found, path by path (Before applying)
  ymSide() {
    const y = this._ui.yaml;
    const check = this.ymCheck();
    const edited = y.text !== y.original;
    let before;
    if (!check) before = this.ymRow('mdi:information-outline', '', '', hrpEsc(this.t('ym_check_first')));
    else if (!check.valid)
      before = check.errors
        .map((e) => {
          const row = this.ymRow('mdi:alert-circle-outline', 'red', e.path || this.t('ym_document'), hrpEsc(`${e.message}${e.line ? ` (${this.t('ym_line', { n: e.line })})` : ''}`));
          // An error with its line: a click puts the editor on it
          return e.line ? `<button class="ymgo" data-ym="jump" data-line="${e.line - 1}" data-key="" title="${hrpEsc(this.t('ym_line', { n: e.line }))}">${row}</button>` : row;
        })
        .join('');
    else if (check.changes.length)
      before = `${check.changes.map((c) => this.ymRow('mdi:pencil-outline', 'amber', c.path, `${hrpEsc(this.ymValue(c.old))} → <b>${hrpEsc(this.ymValue(c.new))}</b>`)).join('')}<div class="sub small">${hrpEsc(this.t('ym_restart'))}</div>`;
    else before = this.ymRow('mdi:check-circle-outline', 'green', '', hrpEsc(this.t(edited ? 'ym_layout_only' : 'ym_no_change')));
    const count = check ? String(check.valid ? check.changes.length : check.errors.length) : '';
    const at = this._ui.ymAt;
    let n = 0;
    const key = (p, cls, label) => `<button id="ym-k${n++}" class="ymkey ${cls}${at === p.path ? ' on' : ''}" data-ym="jump" data-line="${p.line}" data-key="${hrpEsc(p.path)}" title="${hrpEsc(p.path)}">${label}</button>`;
    const plan = hrpYamlPlan(y.text)
      .map(
        (p) =>
          key(p, 'top', `<code>${hrpEsc(p.key)}</code>${p.count != null ? `<span class="sub"> · ${p.count}</span>` : ''}`) +
          p.children.map((c) => key(c, 'child', `<code>${hrpEsc(c.key)}</code>${c.sub ? `<span class="sub">${hrpEsc(c.sub)}</span>` : ''}`)).join(''),
      )
      .join('');
    const planCard = plan
      ? `<section class="card ymplan"><div class="ymsec">${this.icon('mdi:file-tree-outline', 'indigo', 36)}<span>${this.t('ym_plan')}</span></div><nav class="ymkeys" aria-label="${hrpEsc(this.t('ym_plan'))}">${plan}</nav></section>`
      : '';
    return `${planCard}<section class="card"><div class="ymsec">${this.icon('mdi:clipboard-check-outline', 'indigo', 36)}<span>${this.t('ym_before')}</span>${count ? `<span class="cnt">${count}</span>` : ''}</div><div class="ymrows">${before}</div></section>`;
  },

  // The band and the side drawn again in place while typing: the editor keeps its caret and its scroll
  ymRefresh() {
    const root = this.shadowRoot;
    const band = root?.querySelector('.ymband');
    const side = root?.querySelector('.ymside');
    // The button that had the focus (Check, a key of the plan…) gets it back once drawn again
    const focus = root?.activeElement?.closest?.('[data-ym]');
    const again = focus && (band?.contains(focus) || side?.contains(focus)) ? { ym: focus.dataset.ym, key: focus.dataset.key ?? null, line: focus.dataset.line ?? null } : null;
    if (band) band.innerHTML = this.ymBand();
    if (side) side.innerHTML = this.ymSide();
    if (again) {
      const same = [...root.querySelectorAll(`[data-ym="${again.ym}"]`)].find((b) => (b.dataset.key ?? null) === again.key && (b.dataset.line ?? null) === again.line);
      // Disabled meanwhile (Check while it runs): the band keeps the focus, on its next button that can take it
      (same && !same.disabled ? same : band?.querySelector('button:not([disabled])'))?.focus({ preventScroll: true });
    }
  },

  async loadYaml() {
    if (this._loadingYaml) return;
    this._loadingYaml = true;
    try {
      const res = await this.ws({ type: 'house_rules/yaml/get' });
      this._ui.yaml = { ...res, original: res.text, error: null, check: null, ask: false };
    } catch (err) {
      this._ui.yaml = { mode: 'storage', text: '', original: '', error: err?.message || String(err), check: null, ask: false };
    }
    this._loadingYaml = false;
    this._render();
  },

  // Check: what is wrong in the text, path by path, or what it changes; nothing is saved
  async checkYaml() {
    const y = this._ui.yaml;
    const text = y.text;
    y.busy = true;
    this.ymRefresh();
    try {
      const res = await this.ws({ type: 'house_rules/yaml/check', text });
      y.check = { ...res, text };
      y.error = null;
    } catch (err) {
      y.error = err?.message || String(err);
    }
    y.busy = false;
    y.ask = false;
    this._render();
  },

  // Apply: checked again by Home Assistant, written (a .bak copy kept), the rules that changed restarted
  async saveYaml() {
    const y = this._ui.yaml;
    y.busy = true;
    this.ymRefresh();
    try {
      await this.ws({ type: 'house_rules/yaml/save', text: y.text, hash: y.hash });
      this._ui.yaml = null;
      this.toast(this.t('ym_applied'));
      await this.loadYaml();
    } catch (err) {
      y.busy = false;
      y.ask = false;
      if (err?.code === 'conflict') {
        this._ui.conflict = { current: err.data?.current || '', mine: y.text, file: err.data?.file, whole: true, hash: err.data?.hash };
      } else {
        const line = err?.data?.line ? ` (${this.t('ym_line', { n: err.data.line })})` : '';
        y.error = `${err?.message || String(err)}${line}`;
      }
      this._render();
    }
  },

  ymExport() {
    const url = URL.createObjectURL(new Blob([this._ui.yaml?.text ?? ''], { type: 'text/yaml;charset=utf-8' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = 'house_rules.yaml';
    (this.shadowRoot || document.body).appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },

  // Import: a file in the editor, checked at once, applied only with Apply
  async ymImport() {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.yaml,.yml,text/yaml,text/plain';
    input.style.display = 'none';
    document.body.appendChild(input);
    const file = await new Promise((resolve) => {
      const done = (chosen) => {
        input.remove();
        window.removeEventListener('focus', back);
        resolve(chosen);
      };
      // The dialog closed without a file: 'cancel' where the browser sends it, else the window's focus coming back
      // (the file, when there is one, arrives first; a moment is left for it)
      const back = () => setTimeout(() => input.isConnected && !input.files?.length && done(null), 1000);
      input.onchange = () => done(input.files?.[0] || null);
      input.oncancel = () => done(null);
      window.addEventListener('focus', back);
      input.click();
    });
    if (!file || !this._ui.yaml) return;
    this._ui.yaml.text = await file.text();
    this._ui.yaml.check = null;
    this._render();
    await this.checkYaml();
  },

  // The editor on a key of the plan: its line at the top, the caret at its start
  // (an error: its whole line selected, two lines of context above it)
  ymJump(line, key) {
    const area = this.shadowRoot?.querySelector('.ymtext');
    if (!area || !Number.isInteger(line)) return;
    const rows = area.value.split('\n');
    const at = rows.slice(0, line).reduce((n, l) => n + l.length + 1, 0);
    const height = parseFloat(getComputedStyle(area).lineHeight) || 20;
    area.focus({ preventScroll: true });
    area.setSelectionRange(at, key ? at : at + (rows[line] || '').length);
    area.scrollTop = Math.max(0, key ? line : line - 2) * height;
    this._ui.ymAt = key;
    for (const b of this.shadowRoot.querySelectorAll('.ymkey')) b.classList.toggle('on', b.dataset.key === key);
  },

  async ymAction(name, el) {
    const y = this._ui.yaml;
    if (!y) return;
    try {
      switch (name) {
        case 'check':
          return y.busy ? undefined : await this.checkYaml();
        case 'ask':
          y.ask = true;
          return this.ymRefresh();
        case 'cancel':
          y.ask = false;
          return this.ymRefresh();
        case 'apply':
          return y.busy ? undefined : await this.saveYaml();
        case 'revert':
          y.text = y.original;
          y.check = null;
          y.ask = false;
          return this._render();
        case 'export':
          return this.ymExport();
        case 'import':
          return await this.ymImport();
        case 'jump':
          return this.ymJump(Number(el?.dataset.line), el?.dataset.key);
      }
    } catch (err) {
      this.toast(err?.message || String(err));
    }
  },

  // One listener on the tab (its band and side are drawn again in place), and the editor's input
  bindYaml(on) {
    on('.ymtab', 'click', (_el, ev) => {
      const button = ev.target?.closest?.('[data-ym]');
      if (!button || button.disabled) return;
      ev.preventDefault();
      this.ymAction(button.dataset.ym, button);
    });
    on('#hrp-file', 'input', (el) => {
      const y = this._ui.yaml;
      y.text = el.value;
      y.ask = false;
      this.ymRefresh();
    });
  },
};

Object.assign(HouseRulesPanel.prototype, HRP_YAML_METHODS);

// A redraw of the whole panel (each update of House Rules) keeps the editor where it was scrolled
{
  const render = HouseRulesPanel.prototype._render;
  HouseRulesPanel.prototype._render = function (...args) {
    const area = this.shadowRoot?.querySelector?.('.ymtext');
    const top = area ? area.scrollTop : null;
    const out = render.apply(this, args);
    const again = top != null ? this.shadowRoot?.querySelector?.('.ymtext') : null;
    if (again) again.scrollTop = top;
    return out;
  };
}
