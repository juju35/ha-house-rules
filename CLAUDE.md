# Repository guide for agents

## Commits
- Write every commit message in **English**, following **Conventional Commits**:
  `type(scope): subject` — types: `feat`, `fix`, `chore`, `docs`, `style`, `refactor`,
  `perf`, `test`, `build`, `ci`, `revert`. Subject in imperative mood, lower case,
  no trailing period, ≤ 72 chars.
- Author identity must be **juju35** (`juju35 <julienstephan29@gmail.com>`), never an assistant identity.
- Messages are checked by **commitlint** (Conventional Commits) via the pre-commit
  `commit-msg` hook; run `pre-commit install` once so the hook is active locally.
- **External contributions**: add the contributor as a commit **co-author** (their GitHub
  noreply address) **only** when they supplied a patch/PR or a translation — never for a
  mere idea or feature issue.
- Keep history clean and linear: small, focused commits, one logical change each.
- `main` is protected by a ruleset: **squash-merge only**, the commit message is the PR
  **title + description** (not the commit list); tags follow a `v*` ruleset.

## Before opening a PR — run the checks locally
CI mirrors these; running them first avoids round-trips:
```sh
npm install --no-save --no-package-lock acorn@8.19.0 && node scripts/build-frontend.mjs
pre-commit run -a
vulture custom_components .vulture_whitelist.py --min-confidence 60
npx --yes jscpd@5.4.2 .
pytest
```

## Releasing — how it works here
**No merge publishes a release**, a `feat` or a `fix` included: a release is started by hand only, with the Release
workflow (`gh workflow run release.yml`), when the maintainer asks for it. It publishes the version of `main` if it
has no tag yet. The notes
gather the CHANGELOG sections of every version since the previous tag.
`release-notes.sh` opens them with a call for support (Buy Me a Coffee, a star): never write these in the CHANGELOG.
**Never create a tag by hand.**
Each published release also republishes the user manual on GitHub Pages (the `pages` job of release.yml calls
`pages.yml`); `gh workflow run pages.yml` republishes it without a release. Settings → Pages → Source: **GitHub Actions**.

The `Version consistency` check (validate.yml) requires the **same version in every place**,
or the release fails.

## Bumping the version
This is an **INTEGRATION** repo. A bump is complete only when **every** file below
carries the new version, updated together in one commit:
1. `CHANGELOG.md` → add a "## X.Y.Z - YYYY-MM-DD" section at the top (`### Features` | `Fixes` | `Performance` | `Maintenance`).
2. `custom_components/house_rules/manifest.json` → `"version": "X.Y.Z"`.
3. `src/house-rules-panel/constants.js` → `HOUSE_RULES_PANEL_VERSION` (checked by the Release
   workflow's "Read version" step: a mismatch silently skips the tag) and `src/house-rules-cards/core.js` → `HR_VERSION`.
- Bump rule: `fix` → patch, `feat` → minor, breaking change → major.
- **Bump only when what users install changes** (shipped code, translations, assets of the
  release). CI, workflows, tests, screenshots, README, lint config, CLAUDE.md: no bump, no
  CHANGELOG entry, no version in the title (e.g. `ci: …`, `docs: …`, `test: …`, `chore: …`).
- A change that waits for the next version goes under `## Unreleased` at the top of the changelog, without a
  bump; the next bump turns that heading into its own `## X.Y.Z - YYYY-MM-DD` section.
- A bumping PR/commit title carries the version in parentheses, e.g. `feat: new option (X.Y.Z)`.

## README layout
- Header order: H1, then the badge row, then the repo's **own logo** centered under the badges —
  `<p align="center"><img src=".../custom_components/house_rules/brand/icon.png" width="120"></p>`.
- Keep the call for support under the logo (the Buy Me a Coffee button and a star, short): the Marketplace hides the badge row.
- **Brand logos**: right after the own logo, a centered `<p align="center">` row of the
  vendor logo(s) this integration targets
  (`images/*.png|svg`), each linking to the brand site where relevant.
- Right under the logos: the **user manual** badge and the "New to House Rules?" tip linking to
  https://juju35.github.io/homeassistant-projects/projects/ha-house-rules/manual/ — keep them.
- Keep image `width`/`height` bounded so it doesn't render oversized (HACS/Marketplace).
- The README is consumed by the **homeassistant-projects** showcase site at build — keep its
  structure intact. Keep the **Marketplace** install section (badge/button, "Settings →
  Marketplace → Add from link", `/local/community/` resources) and the **Buy Me a Coffee**
  link; the public description must not mention the author's city.

## Documentation — keep the README and the user manual in sync, in the same PR
Two documents describe the integration, and **every change users can see updates both, in the PR that makes the
change** (never left for later): a new or renamed option, rule type, default, state, action, event, entity, panel tab or
button, card or card option, import source, or a changed behaviour.
- **README.md** is the full reference (every option of every rule type, entities, actions, events). Keep its layout:
  per rule type one sentence, an example, then its options table.
- **docs/content/*.md** is the user manual, read on the showcase site (https://juju35.github.io/homeassistant-projects/projects/ha-house-rules/manual/) and
  linked at the top of the README: getting started, key ideas, recipes, panel and card tour, everyday use, words used,
  troubleshooting. Plain words, task first, no option tables — it links to the README for the reference.
  - Built with Astro (`cd docs && npm ci && npm run build`, into `docs/dist/`, not committed) by `pages.yml`, with the
    layout shared by every ha-* user guide (`docs/src/`, shared: change only `docs/guide.config.mjs` and
    `docs/content/` here; see `docs/README.md` for the front matter and the Markdown it understands).
  - Each page opens with `> [!SUMMARY]` (in short), each feature gets a `> [!EXAMPLE]`; callouts `> [!TIP]` /
    `> [!NOTE]` / `> [!WARNING]`; captures `![alt](shot:<name>|<width>)` (dark twin switched with the theme).
  - A **recipe** (`recipes.md`) is one `## title`, the type, a sentence, then one rule as a ```` ```yaml ```` mapping
    (no leading `- `): users paste it into the panel's rule editor, which takes one rule. One recipe per rule type
    at least.
  - New panel tab or card: add it to `panel.md` / `cards.md` with its capture. A new question users ask, or a pitfall
    met in an issue: add it to `troubleshooting.md`.
- `tests/test_docs.py` checks both: every recipe and README rule example passes the rule schema (read with ruamel,
  like the integration), every rule type has a recipe and a README section, the manual's links between pages resolve
  and its captures exist. Run `pytest tests/test_docs.py` after any doc or schema change.
- Documentation-only changes are `docs:` — no bump, no CHANGELOG entry. The online manual is republished at each merge on
  `main` that touches `docs/` and at each release (or `gh workflow run pages.yml`).

## Supported integrations
This is a **standalone integration** (its own integration, panel and cards): it acts on any Home Assistant entity, not on top of a specific integration, so it has **no** `## Supported integrations` section.

## Source layout
- The big frontend files are written as ES modules in `src/house-rules-cards/` and `src/house-rules-panel/` (entry `index.js`, translations one file per
  language in `i18n/` where the file has a table). `scripts/build-frontend.mjs` assembles each into
  `custom_components/house_rules/frontend/<stem>.js` (scripts/bundle.mjs, needs acorn); those files are build output,
  git-ignored and **not committed** — build before pytest, the screenshots or `scripts/split-frontend.mjs`.
- The modules share one scope once assembled (a classic script): keep top-level names unique across them. A new module
  must be listed in its `index.js`, in load order. Smaller frontend files (`house-rules-badge.js`, `house-rules-icons.js`)
  stay committed as they are.
- `keep-drawn.js` draws the panel in place (`hrpDraw`): never set `innerHTML` nor remove by hand a part it draws, or the next
  drawing starts from markup that is no longer there; listeners are given once per element (`hrpUnbound`).
- The release adds a `.gz` next to each JavaScript file: Home Assistant serves it in the file's place. Replacing a file of an
  installed release by hand means removing its `.gz` too.
- The release minifies the frontend with `scripts/minify.mjs` (esbuild) before the zip; sources, tests and screenshots keep the readable files.
- **Only English is in the panel once released**, each other language is its own file (`scripts/split-frontend.mjs`). The panel is defined at once, never after its language file (Home Assistant would lose its values), and draws itself again in `languageLoaded()`: a text kept from an earlier drawing must be made again there.

## Translations
- English is the source. Keep every language in sync when a user-facing string changes.
- Languages to keep in sync: en, fr, de, es, it, nl, pt, pl, sr, sr-Latn, ro, da, sv, bg, ru, uk, hu, sk, cs, sl, lv, el (no Irish or Maltese). All of them ship since 1.1.0 (plus `pt-BR`, a copy of `pt`, for the integration strings).
- Integration strings: `custom_components/house_rules/translations/*.json` (all languages).
- Panel and card strings: `HRP_STRINGS` (panel) and `HR_STRINGS` (cards, also the type/state/result labels the panel reuses).

## Screenshots — do not edit or commit them by hand
The Screenshots workflow (`scripts/screenshots.py`, mock data) regenerates them on the PR branch and pushes them as the
GitHub App (secrets `APP_ID` / `APP_PRIVATE_KEY`), so the PR checks run on that commit like on any other (no `[skip ci]`).
Comparison is exact. They are English, with light/dark twins, neutral/mock data, and never
real family names. **One GIF per distinct animation/state/variant** (not one per repo).
No capture that serves no purpose: every file in `screenshots/` is shown in the README, and the README shows only captures the scripts render — `scripts/check_screenshots.py` (pre-commit hook `screenshots-used`, run in CI) fails otherwise. A capture no longer shown is removed from the screenshot list and deleted; a new one is added to the README with its twin. Tests on `screenshots/` flag only orphan files, never a capture just listed and not rendered yet (the workflow commits it after the first push).

## Cards — UX & rendering
- Check rendering under **WebKit/Safari** (a `subgrid`-at-`:hover` bug has bitten before).
- New card or visual rework: **propose design options to choose from** before implementing.
- Visual editor: a mini-card's editor also exposes the **full-card options its expanded view
  uses** (README marks them "both"); complex options (lists/objects) stay **YAML-only**,
  flagged in the README.

## Conventions
- Prefer YAML over UI configuration; keep configurations minimal; test iteratively.
- Keep `ha-*` repos **independent**: no shared/factored code across repos — duplication is fine.
- English-only README and screenshots; mock/neutral data in any published screenshot.
- Call it the **Marketplace** (Home Assistant 2026.11), not HACS, in docs, issue comments
  and user replies.
- Reply to GitHub issues in the **language of the issue / reporter**, not French by default.
