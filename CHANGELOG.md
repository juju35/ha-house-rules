# Changelog

## 2.11.3 - 2027-01-02

### Performance
- **Sounds**: a player that stays `off` once turned on, such as a HomePod, is waited for only once. House Rules remembers it until Home Assistant restarts, and its next sounds are played at once instead of 10 seconds later

## 2.11.2 - 2027-01-02

### Fixes
- **Sounds** (`sensor_chime`, `doorbell`, `leak_guard`, escalation steps…): `media` is now played on a player that stays `off` once turned on, such as a HomePod, which reads `off` while it is connected. Its volume is then left as it is. A player that stays unavailable is still skipped
- **Sounds with a `script`**: a script that no longer exists is now marked *failed* in the journal, with a warning in the logs, instead of *ok* with no sound

## 2.11.1 - 2027-01-02

### Fixes
- **Presence simulation**: cancelled while one of its lights is being turned on, it no longer lights the next ones in the same check (#105)

## 2.11.0 - 2027-01-01

### Features
- **Lights on presence, `transition_off`**: a fade of its own when the lights turn off, so they can come on fast and go off slowly. Without it, `transition` still applies to both.

## 2.10.0 - 2027-01-01

### Features
- **`animations: false`**: stops everything that moves in one card, its animations and its transitions, and keeps its states and its buttons. In YAML and in the visual editor, for every card. Nothing changes without it, and the reduced motion setting of the system still stops them everywhere.

## 2.9.4 - 2026-12-31

### Fixes
- **Panel, Settings tab**: on a wide screen, no more empty space under the configuration source: Assist and the import follow it, beside the global conditions

## 2.9.3 - 2026-12-31

### Fixes
- **Presence simulation**: a light turned off then on again by hand now stays on even when it was unavailable or unknown in between (#99)

## 2.9.2 - 2026-12-31

### Fixes
- **Presence simulation**: deleted, turned off, edited or cancelled while one of its lights is being turned on, it no longer leaves that light on, nor lights the next ones

## 2.9.1 - 2026-12-31

### Fixes
- **Presence simulation**: someone coming home while its lights are being turned on one after the other no longer has the next ones lit (#105)

## 2.9.0 - 2026-12-30

### Features
- **Grid dimming** (`grid_dimming`): holds the heat pump, the wallbox, the battery or the air conditioning under a power while the grid operator's signal is on (§ 14a EnWG in Germany), through a switch or a number, and gives them back with the end of the signal. Each signal is kept two years with the power of every minute, shown in the **Load shedding** tab and exported as CSV (juju35/ha-load-shedding-card#9)

### Fixes
- `house_rules.yaml` changed while House Rules is reloaded or stopped no longer leaves rules running twice

## 2.8.4 - 2026-12-30

### Fixes
- **Presence simulation**: it only turns off the lights it turned on itself. One already on before a restart, turned off and on again by hand, or turned on by someone after the rule failed to, now stays on, and the card and the Activity tab say so (#99)

## 2.8.3 - 2026-12-30

### Performance
- **Lighter panel and cards**: they load only the language shown, instead of carrying all 22: about half less to download. On a slow connection, the first opening of the panel may show English for an instant.

## 2.8.2 - 2026-12-30

### Fixes
- `keep_on` in dry run no longer ends up as failed (*gave up*, with a repair) while nothing was tried: the journal says once, each time the entity goes off, that it would be turned back on
- `appliance_resume` in dry run no longer counts attempts either
- `keep_on`: the repair goes away when the rule is switched into or out of dry run
- `keep_on`, `appliance_resume`: the repair goes away with the rule when it is deleted or renamed
- **Several rules changed at once** (a scene, one `switch.turn_off` for several rules, two windows): each change is written after the other. With `house_rules.yaml`, some were lost before; and a rule changed twice in a row could go on running in its former version
- `keep_on` gives a slow device time to answer: it is asked again after 1, 2, 5, then every 10 minutes while it stays off, no longer three times in twenty seconds before giving up
- `keep_on` with `manual_backoff`: turning the entity **on** by hand no longer makes the rule step back
- `presence_light`: a room that empties while its lights are coming on one after the other has them all turned off
- **Panel and cards**: they come back by themselves after a restart of Home Assistant, even when the browser is connected again before House Rules is loaded

### Performance
- **Cards**: a card out of the page is no longer drawn, and the browser stops following the rules ten seconds after the last card is gone
- **Panel**: the folded top bar only writes again what changed: its icons no longer blink, and the keyboard focus stays on its buttons

## 2.8.1 - 2026-12-30

### Fixes
- **Panel, Rules tab**: the tab opens on the list of the rules, no longer on the wizard or the sheet of a rule left open before

### Performance
- The JavaScript files of the release are minified: they are about a quarter smaller, so dashboards download and read them faster. Nothing else changes.

## 2.8.0 - 2026-12-30

### Features
- **Rule wizard**: **+** asks what the house should do, then with which devices and which settings, for each of the 19 types, without YAML. The rule reads as a sentence whose words lead to their setting, what the entities say now is shown beside, and what is missing is said before saving. A new rule starts in dry run unless you turn that off
- **Wizard, presence simulation**: the evening it would play, before anything is saved: each light on its time line, a slider through the evening that lights the house at the top, another draw, the lights without history, and vacation mode turned on from there
- **Wizard, timed off**: the last uses of the appliance, and how many the chosen delay would have cut short
- **Rule sheet**: **Edit** opens the settings of a rule on one page, with its sentence and its YAML. What the page does not show (`conditions`, `escalation`...) is kept as written, and named; **Write in YAML** still opens the editor
- **Suggestions**: **Create the rule** opens the wizard, filled in

## 2.7.0 - 2026-12-30

### Features
- **Presence simulation card** (`custom:house-rules-simulation-card`): the house as it looks from outside, its windows lit as the lights really are, the evening of each room on a time line (done, planned, not done and why) and what last night missed (#87)
- **Panel, Activity tab**: the same evening, room by room, in place of the timeline of the plan alone; the header shows the house while the simulation runs, and says how many lights are to check
- `presence_sim`: a light that does not answer is asked again (after 1, 2, 5, then every 10 minutes, or at once with **Retry**), one that is unreachable is lit as soon as it is back; the journal says it once (`sim_failed`), and the `failing` attribute lists them
- `presence_sim`: the last seven evenings are kept (**History**)
- **Panel**: the tabs take the look of Smart Comfort, with the same content: titled blocks in two columns (one on a phone), the rules as a table with their type and their state, the journal with its figures beside
- **Panel, Rooms tab**: the rooms are a list, and the one picked shows its sheet beside (under it on a phone)

### Fixes
- **Panel, Rooms and Settings tabs**: they follow a change made elsewhere (`house_rules.yaml`, another window) instead of showing the old version as an unsaved change; with changes of your own not saved yet, the bar says that saving replaces that version
- **Panel**: the rule editor opens in sight on a phone, and closing it goes back to the rule; the "Used by" links of the Rooms tab open it
- **Panel**: another tab starts at its top; a renamed room keeps its open sections, and a removed one leaves its place to the next
- A name with `$&` in it shows as written
- `presence_sim`: a light still unavailable right after a restart is no longer forgotten: it goes off at the end of its period
- `presence_sim`: the journal says a light was turned on once it really is
- `leak_guard`: a sensor that becomes unavailable while wet no longer ends the alert; an appliance that could not be cut is journaled (`cut_failed`) and tried again every 15 s; a rule switched off or paused does nothing, and acts once it may again if it is still wet
- `auto_off`: a device that does not go off is asked again at a slower and slower pace (1, 2, 5, then every 10 minutes), without filling the journal
- `load_shedding`: the margin follows the meter even when no other rule changes
- `house_rules.extend_timer` works again with a `presence_light` rule
- **Assist**: pausing and resuming a rule follow the rights of the user

### Performance
- The panel and the cards only receive an update when something changed, and a single one for changes made together
- The day's curve and the readings that move with the meter are no longer kept in the recorder's database by the sensors of the rules

## 2.6.5 - 2026-12-30

### Fixes
- The panel no longer redraws its whole page at each update: only what changed is drawn again, and a button keeps its focus
- **Settings**: the page no longer jumps to the field being edited when an update comes in

## 2.6.4 - 2026-12-29

### Performance
- The panel opens faster the first time after an update, away from home above all: Home Assistant now sends the files of the integration compressed, 130 KB instead of 490 KB

## 2.6.3 - 2026-12-27

### Fixes
- When a value changes, the card is updated in place instead of being written again: hover, focus, scroll and animations are kept.

## 2.6.2 - 2026-12-26

### Fixes
- **Panel**: the page no longer moves when new data comes in while the bottom of the **Rooms** tab is shown.

## 2.6.1 - 2026-12-26

### Fixes
- **Cards**: a card drawn again no longer leaves the page shorter for an instant, which could move the scroll position of the dashboard.

## 2.6.0 - 2026-12-25

### Features
- **Cards**: a round button at the top right of the header opens the panel on the tab of the card: Activity, Journal (activity card) or Load shedding (power margin card). Only the administrators see it, like the panel.

## 2.5.2 - 2026-12-24

### Fixes
- **Panel**: the header and the colours of the tiles follow a switch between the light and dark modes at once, without reloading the page.

## 2.5.1 - 2026-12-24

### Fixes
- The `trigger`, `cancel`, `snooze`, `reload` and `export_yaml` actions are for administrators, as in the panel; automations and scripts can still run them.
- Turning off or extending a countdown, and `clean_rooms`, need the right to control the entities they act on.
- The `ruamel.yaml` library is installed in the version tested with the integration.

## 2.5.0 - 2026-12-22

### Features
- **An illustrated header per tab** in the panel, in place of the same four objects everywhere, each drawn from the live data, by day in a light theme and by night in a dark one:
  - **Activity**: the living room now (the lamp lit by a rule, the next auto-off timer, the robot vacuum cleaning, the leak under the sink, any other family in alert or at work on the wall).
  - **Load shedding**: the pylon, the meter, the power against the limit, and the loads paused or served.
  - **Rules**: the board of the house, a module per family of rules with its lever and its light.
  - **Rooms**: the house cut open, its rooms lit, occupied, shuttered or napping as yours are, followed live.
  - **Journal**: the register open on the last seven entries, each with the colour of its result.
  - **Suggestions**: a card per suggestion on a cork board, the bulb lit while there is one.
  - **YAML**: the file and the screen in sync, a green check, or the line in red when the configuration has an error.
  - **Settings**: the workshop, with the quiet hours on its clock (dark while they last).

## 2.4.0 - 2026-12-22

### Features
- Add **Header on phones** to Settings: Tall gives phones a 118 px header, with the scene under the title and the buttons.
- Draw the header, the tabs and the folded bar up to the edges of the screen on phones with a status bar, a camera or a status capsule, their content staying clear of it.

## 2.3.0 - 2026-12-22

### Features
- Add detail to the household scene in the illustrated header.

## 2.2.1 - 2026-12-21

### Fixes
- An alert that is over (a `sensor_flash` trigger back to normal, such as a lock locked again, a `cold_guard` cold again, a `leak_guard` dry) or acknowledged takes its notification back. Sent through Notify Hub, it is resolved there (`notify_hub.resolve` by tag, Notify Hub 1.4.0 or later), so the hub no longer keeps reminding that the lock is open once it is locked; sent to a phone, it leaves the phone. `cycle_done`'s `clear_on_open` now resolves its Notify Hub notification too.
- A notification is taken back where it was sent, even when the quiet hours started or ended meanwhile (it went to the quiet-hours target instead).
- A rule edited, disabled or removed during its alert (`sensor_flash`, `cold_guard`, `leak_guard`) takes its notification back too; kept when Home Assistant stops, as the rule alerts again at the next start. With a Notify Hub older than 1.4.0, nothing is asked (no warning in the log).

## 2.2.0 - 2026-12-20

### Features
- **Power margin card** (`custom:house-rules-power-card`): what is left before a `load_shedding` rule's `max_power` (kVA with an apparent power sensor), a stacked bar of the biggest consumers and the rest of the house, the loads shed now in priority order (when, what they drew, the power under which they come back), **Resume everything** and **Priorities**; an illustrated header of its own (the breaker board, one breaker red per load shed, and the meter's needle at the power drawn). Options: `title`, `rule`.
- **Load shedding tab** in the panel, shown once a `load_shedding` rule has a `max_power`: today's power against the limit and the margin now, the day's journal (the loads still off, and those back after how long), the loads shed today, the trips avoided and the peak.
- **Margin sensors**: `sensor.<rule>_power_margin` (W or VA, below 0 over the limit) and `sensor.<rule>_loads_shed` (loads shed now; today's sheds, trips avoided and peak as attributes).
- **Appliances put in pause**: a load can be a mapping with `mode: pause` and its `pause` / `resume` actions (a button, a script, or a select and its option): the rule pauses it instead of turning it off and resumes it itself; the card shows « Paused at … · resumes by itself », the journal « paused ».
- **`consumers`**: the power sensors of the biggest consumers, for the margin's breakdown (by default, the power sensor of each load's device). New attributes: `unit`, `margin`, `consumers`, `shed_info`, `today` (kept over a restart, reset at local midnight).

## 2.1.0 - 2026-12-20

### Features
- **YAML tab, laid out as System Hub's**: a band on top (as saved, to check, valid or not; the lines an edit changes, a line added or removed counted once) with **Discard**, **Check** and **Apply** (asked first); **Copy**, **Export** (`house_rules.yaml`) and **Import** (a file put in the editor and checked, applied only with **Apply**); beside the editor, the **Plan** of the document (`settings` and each setting, `rooms` and each room, `rules` and each rule by its id with its type; a click goes to it) and **Before applying**.
- **Check before applying** (`house_rules/yaml/check`): what is wrong in the document, path by path (the line of a YAML error), or what it changes, option by option (`settings.notify`, `rooms.<room>.<option>`, `rules.<id>.<option>`, old → new, a `!secret` shown as `<hidden>`); nothing is saved.
- **The YAML tab edits the stored configuration too**: without `house_rules.yaml`, **Apply** saves the document in the integration's storage instead of showing it read only. `!secret` and `!include` need the file there (they would be stored resolved, a secret in clear): **Check** points to their line.
- **Errors with their line**: each error found by **Check** gives the line of its option (or of its rule, for an option missing); a click puts the editor on it, the line selected.

### Fixes
- A rule whose `type` is a list or a mapping is an invalid rule like any other, instead of stopping the whole reload of the configuration.

## 2.0.0 - 2026-12-20

### Features
- **Master switch**: *All rules* in the panel's top bar (`switch.house_rules_all_rules`) pauses every rule at once; the rules keep watching and their timers keep running, and the Journal logs `master_off` / `master_on`. Switched off, it ends the alerts running (lights, sounds, escalations, a doorbell's flash); what a leak cut stays cut. Kept over a restart.
- **Pause from the panel**: **Pause** on a rule's row, then 30 min to 24 h; **Resume** on the Rules and Activity tabs. A pause's start (`snoozed`) and its end, by itself or by hand (`pause_end`), go in the Journal; the rule's line says until when.
- **Step back on manual control** (`manual_backoff`, `manual_from`): a `keep_on`, `auto_off`, `standby_cut`, `presence_light` or `presence_sim` rule whose entity is switched by hand (not by House Rules, an automation or a script; `physical`: only the device itself; `user`: only a person through Home Assistant — the default of `keep_on`, so that a plug cutting out by itself is still turned back on) does nothing for that long — new state `backoff`, `backoff_until` / `backoff_entity` in the status, **Resume** ends it.
- **The Journal says why**: an action not done is logged as `skipped` with its reason (master switch, disabled, paused, stepping back, a respected condition, the rule's `conditions`) — once per occasion for `auto_off` and `presence_light`. New Journal filters: **Not done** and **Pauses**.
- **Restored timers**: after a restart, each `auto_off` timer kept is logged (`restored`, with the time left) and the Activity tab's timers carry a *Restored after the restart* badge; `expired_on_restart: restart` counts a timer that ran out during the restart again from the restart instead of turning its entity off at once.
- **`cycle_done` learns the cycle**: the median of the last 20 cycles gives each cycle's estimated end (attribute `ends`, Activity tab ring), `notify_before` notifies before it, `progress_notify` keeps one notification up to date during the cycle (progress bar on Android); the energy of each cycle and its cost (`price` / `price_entity`) go in the end notification (template variables `duration`, `energy`, `cost`); `maintenance_every` reminds of the maintenance every so many cycles; the door reminder stays on the phone and is cleared when the door opens (`clear_on_open`). A new cycle may start while the last one waits for its door.
- **Activity tab: cycles**: the appliances running a cycle, with their progress, estimated end, energy, cost, cycle count and next maintenance.
- **Vacuum**: `vacuum_follow` fires `house_rules_vacuum_room` (`entered` / `left`, with the time spent in the room) and logs each room; `vacuum_guard` `during_naps` sends the robot back when it goes into a room having its nap.
- **`presence_sim` learns the habits** (`mode: learned`, `weeks`, `duration_jitter`): the slots each light is usually on on this weekday over the last weeks, each period moved and stretched at random, drawn anew each evening; the `plan` attribute lists today's plan.
- **Solar surplus in `load_shedding`** (`surplus_entity`, `surplus_negative`, `surplus_loads`, `surplus_margin`, `surplus_off_after`): loads turned on in order while the house sends enough to the grid, off in the reverse order when it draws from it (never before their `min_on`), with the energy they used (`surplus_kwh`). Shedding becomes optional: a rule may do either or both.
- **Suggestions tab**: rules proposed from the recorder's last 30 days — `auto_off` for a switch turned off again and again about the same time after it was turned on, `standby_cut` for a switch whose power sensor shows standby night after night — read again each night or with **Analyze now**; **Create the rule** opens it in the editor, **Ignore** never proposes it again.
- **`house_rules.clean_rooms`**: sends the robot to clean the rooms of the house through Home Assistant's `vacuum.clean_area` (by their `area`), leaving out the rooms whose new `door` is closed or that have their nap (`house_rules_vacuum_room` `skipped`, journal `room_skipped`); the Rooms tab has the new *Door the robot goes in by* field.
- **Pause end notified** (setting `notify_pause_end`) and **Assist sentences in one click** (Settings → Assist: en, fr, de, es, it, nl written to `custom_sentences`, then reloaded).
- **Activity tab: tonight's presence simulation**, a timeline per light; the plan is ready each day before the simulation starts.
- **Rule editor pickers** for `manual_backoff` and `expired_on_restart`.
- The Suggestions tab also proposes `vacuum_follow` for a robot vacuum with a current-room sensor.
- **Assist**: intents `HouseRulesCycleStatus` (is the washing machine done, when), `HouseRulesPause`, `HouseRulesResume` and `HouseRulesWhy`, answered in the language of Home Assistant (sentences to add in `custom_sentences`, see the README).

## 1.12.1 - 2026-12-13

### Fixes
- **Copy the YAML over plain HTTP**: the Clipboard API exists only in a secure context, so with Home Assistant reached by its LAN address the panel's Copy button copied nothing yet still said *Copied*. It now falls back to a hidden text field and the browser's copy command, and reports an error when neither works.

## 1.12.0 - 2026-12-13

### Features
- New icon, in the shared style of the ha-* integrations: a rounded tile in the colour of its family, a white pictogram that says what it does and a round badge for the detail (mdi:home-automation + mdi:lightning-bolt). The sidebar entry now shows `mdi:home-automation` (was `house-rules:emblem`), the same pictogram as the icon.

## 1.11.7 - 2026-12-12

### Fixes
- Panel tiles (rules, rooms, activity rows) are opaque in a dark theme, with the same look as before on a plain page: with a theme that paints scenery behind the page (`ha-panel-background`, e.g. ha-seasons or ha-christmas), Santa, the tree or the moon no longer show through their text.

## 1.11.6 - 2026-12-12

### Fixes
- **Buttons follow the ha-* charter**: no filled button. The panel's buttons (Test, Edit, Save, Cancel, Delete…) and the cards' are an outline on a see-through face, radius 18 px, the same height as before: Save shows by its accent outline and text, Delete by red ones. The rule filters, the room chips and the days of the week no longer turn into a filled pill when chosen: an accent outline marks them. The rule rows and the activity card's rings take the 10 px tile radius.
- Folded top bar: the tab pills and the round buttons look as in the other ha-* panels — a thin grey outline at rest, the selected tab and the active button outlined in the accent (1.5 px) with the icon in the accent, without a tinted fill.

## 1.11.5 - 2026-12-09

### Fixes
- The page background a theme sets behind every page (`ha-panel-background`, e.g. the ha-christmas scenery) now really shows behind the panel: Home Assistant paints the custom panel's wrapper with the page color, which hid it; the panel makes that wrapper transparent.

## 1.11.4 - 2026-12-09

### Fixes
- The panel page is transparent, so the background a theme sets behind every page (`ha-panel-background`, Home Assistant 2026.12+, e.g. the ha-christmas scenery) shows behind the panel instead of being hidden by a flat color. Unchanged with themes that set no such background.

## 1.11.3 - 2026-12-05

### Fixes
- Dry run: editing a rule in dry run (or a restart) keeps what it would have done, instead of logging it all again; deleting a rule drops its dry run's state.
- `auto_off`: with one `power_entity` for several targets, each target turned off saves only the drop its own cut made, so no watt is counted twice and a target still off goes on saving once another is back on.

## 1.11.2 - 2026-12-05

### Fixes
- `load_shedding`: a load that fails to turn off no longer blocks the shedding — it is left alone for a minute while the next load is cut; a load that fails to turn back on stays cut (and blocked) and is tried again a minute later instead of being left off and forgotten.
- `load_shedding`: **Fix it** or **Cancel** while `during` matches (a red day) leaves the restored loads on until `during` ends, instead of shedding them again and notifying a few seconds later.
- Dry run: the Activity tab's **Turn off** and **+15 min**, buttons and rings now run in dry run too (a plug was really cut); what a rule in dry run would have done stays on paper and is dropped when the dry run ends, so leaving it on a red day sheds for real, and putting a rule into dry run first gives back the loads it shed.
- Dry run: a flashing alert writes one journal entry instead of two a second.
- `presence_sim`: the lights it turned on are remembered across a restart, and still turned off at the end of their period.
- Notification buttons: a button acts only if the rule's notifications carry it and its alert is still on; **Snooze** and **Fix it** need an administrator (as on the panel), and `departure_check`'s **Fix it** does nothing once someone is home.
- `standby_cut`: a power sensor in kW is converted to W (2 kW is no longer read as 2 W and cut while running).
- `auto_off`: the energy saved counts its `power_entity` once, not once per target turned off.

## 1.11.1 - 2026-12-05

### Fixes
- A rule's one-off timers (delays before off, flash ends, escalations…) no longer pile up for as long as Home Assistant runs: each leaves the rule once it has fired.

## 1.11.0 - 2026-12-05

### Features
- New rule type `standby_cut`: a plug drawing less than `below` W for `for` is turned off, and turned back on at `turn_on_at` and / or when someone comes home (only the plugs it turned off). A plug a `keep_on` rule keeps on is left alone; a plug in standby counts down on the Activity tab.
- New rule type `load_shedding`: above `max_power` (W, kW or kVA) the `loads` are cut one by one, in order, and restored last-first once the house draws less than `restore_below` for `restore_after`; every load is shed while `during` matches (a red Tempo day). Loads already off are left alone, a load turned back on by hand is no longer the rule's, `keep_on` doesn't fight a shed load, and the rule switched off, deleted or renamed gives back the loads it cut.
- New rule type `doorbell`: on a ring (binary sensor or `event` entity) the playing players are paused (and resumed after `resume_after`), the lights flash — the rule's and those of its `rooms` where someone is —, a chime plays and a notification carries the `camera`'s picture, with a `cooldown`.
- New rule type `cold_guard`: a fridge or freezer above `above` for `for`, or its door open for `door_for`: lights, sound, notification (critical for the temperature) and `escalation` steps, with a `hysteresis`.
- New rule type `presence_sim`: while on vacation (or nobody home), within the `windows`, the lights replay the recorder's history of `days_back` days before, shifted by up to `jitter` — random periods without history.
- New rule type `departure_check`: once everyone left for `delay`, what is left on, open or unlocked in `watch` is notified, with a **Fix it** button that turns it off, closes or locks it (`auto_fix`: at once).
- Dry run: `dry_run: true` on any rule logs what it would do in the journal (result `dry`) and does nothing; a *Dry run* badge in the Rules tab.
- Notification buttons (Companion app): **Acknowledge** / **Snooze 15 min** / **Fix it** on the alert notifications of `sensor_flash`, `leak_guard`, `cycle_done`, `cold_guard`, `departure_check` and `load_shedding`, in Home Assistant's language; `notify_actions` in the settings and per rule turns them off.
- `calendar` condition: rules that respect it pause while an event of `settings.calendar` is running (optionally only those matching `calendar_match`); set in the Settings tab.
- Statistics: each rule counts its actions, and `standby_cut` / `auto_off` (with `power_entity`) estimate the energy they saved — on the rule rows, in the rule sensors' `actions` / `energy_saved` attributes, in the Journal tab and in the new `sensor.house_rules_energy_saved` (kWh, for the Energy dashboard).
- Notify Hub: with no notification target set, notifications go to `notify.notify_hub` when it is installed, carrying its `source`, `topic` and `priority`.

### Fixes
- Periodic checks of every rule (timers, plugs, shedding…) never overlap: a check still waiting for a slow device makes the next one wait its turn, so a load is never cut twice.
- Journal tab: the filter chips read **Alerts**, **Plugs**, **Lights** and **Appliances** (no more lower-case "alerts", and "Keep on" / "Appliance resume" for filters that cover several types).

## 1.10.1 - 2026-12-04

- Turn a plug back on (`keep_on`): a plug given up on that stays on for a minute — turned on by hand, or back after a restart — leaves the `failed` state by itself. The repair names every plug still given up on (not only the last one) and goes with the last one. The rule no longer stays *failed* until **Cancel** while every plug is on; a plug that keeps cutting out still stays failed.
- Turn a plug back on (`keep_on`): a plug given up on that stays on again for a minute, or `delay` if longer (turned on by hand, or back after a restart), leaves the `failed` state by itself — a plug that keeps cutting out stays failed, and the repair goes with the last one — the rule no longer stays *failed* until **Cancel** while every plug is on.

## 1.10.0 - 2026-12-03

### Features
- New rule type `button_press`: what each press of a physical button does (single, double, long… as the device names them). The button is an `event` entity, an action sensor, or a bus event (`zha_event`, `deconz_event`…) with its `event_data`.
- A press runs shortcuts (`toggle`, `turn_on`, `turn_off`, `scene`, `script`), Home Assistant `actions`, and House Rules' own actions: `ack` (end the alerts), `pause` (pause rules for a while, a second press resumes them) and `nap` (start / end a room's nap, when it is an `input_boolean` or a `switch`). `actions` get the press, the button and the event's data as variables, and start over when pressed again while they run.
- Panel: the rule editor lists the button's presses (its `event_types`) to add them in one click; a remote joins the illustrated header.

## 1.9.2 - 2026-12-03

### Maintenance
- A user manual, published on GitHub Pages (https://juju35.github.io/ha-house-rules/) and linked at the top of the README: getting started in five steps, key ideas, a recipe for every rule type, a tour of the panel and the cards, everyday use and troubleshooting.
- README rewritten to be easier to follow (a table of the rule types, a quick start, one sentence, an example and the options for each type); the parts only useful on GitHub are hidden in the Marketplace.

## 1.9.1 - 2026-11-30

### Fixes
- Cover routine: a rule paused at the morning time opens once it may act again, but only until `open.latest` (noon without it) — later, that morning is skipped instead of opening the covers in the afternoon.
- Cover routine: a cover Smart Comfort shaded at the closing and opened by hand while Smart Comfort still held it is no longer closed again when Smart Comfort lets it go.

## 1.9.0 - 2026-11-30

### Features
- New rule type `cover_schedule` (#36): the daily routine of shutters, blinds and curtains. Closed in the evening at sunset (offset), at a time or when it gets dark, whichever comes first, never before `not_before`; opened in the morning at sunrise (offset) or at a time, not before a time on weekdays / weekends — or, for bedrooms, on wake-up (the room's presence turns off, a wake entity turns on, `latest` otherwise). The opening waits while a `hold_while` entity is on or the room has its nap, and a hot morning (`hot_above`, `outdoor_temperature`) keeps the covers closed for the day. Positions (closed / open / a percentage, per cover too), a switch per cover to pause the routine for it (and an optional `auto` entity of your own), covers moved by hand left alone until the next evening or morning, and journal entries.
- `cover_schedule` works with Smart Comfort's solar protection (2.5.0): a cover Smart Comfort holds closed for the sun or the wind is not opened in the morning but once Smart Comfort lets it go, and in the evening a cover Smart Comfort was shading at the closing is closed again once it puts it back after the sun.
- Rooms: a `covers` field (shutters, blinds and curtains), with its section in the Rooms tab and filled by **Discover** from the area's shutters, blinds, curtains, shades and windows.
- Illustrated header: a window with its shutter for the cover routines.

## 1.8.10 - 2026-11-29

### Fixes
- Contrast: the panel's cards stand out from the page with a deeper soft shadow (raised cards with a thin edge in a dark theme) and their rows from the cards, as in the other ha-* panels.

## 1.8.9 - 2026-11-28

### Fixes
- Panel on a phone: an active alert no longer squeezes its name into a narrow column — the Snooze / Acknowledge buttons move to their own line when the panel is too narrow.
- Panel on a phone (under 480 px): the illustrated scene is hidden so it no longer overlaps the title and the round buttons.

## 1.8.8 - 2026-11-27

### Fixes
- Tiles have the 10 px corner radius shared by the ha-* cards.
- Illustrated header (cards and panel): the ground bar is 10 px thick, like on the other ha-* cards.

## 1.8.7 - 2026-11-25

### Fixes
- Chimes and alert sounds: a media player that is unavailable, unknown or off (e.g. an Apple TV that dropped off the network) is first woken with `media_player.turn_on`, then given up to 10 s to come back. If it is still not there, `volume_set` and `play_media` are skipped instead of failing and logging a warning each time. A `script` chime still runs.

## 1.8.6 - 2026-11-24

### Maintenance
- The frontend sources (`house-rules-cards.js`, `house-rules-panel.js`) are split into ES modules (`src/house-rules-cards/`, `src/house-rules-panel/`, translations one file per language), assembled at build by `scripts/build-frontend.mjs` into the same single files, which are no longer committed. No behaviour change.

## 1.8.5 - 2026-11-23

### Fixes
- Presence lights: a light of the room itself (in `rooms:`) on by hand (switch, HomeKit, dashboard…) and wanted by no rule is now taken over as it is when someone comes in or leaves, so it goes off after the delay once the room is empty. It used to stay on until turned off by hand. A light shared with another room is left to that room's rule, and a light kept off during a nap and turned on by hand is left on.

## 1.8.4 - 2026-11-22

### Performance
- Card picker: the previews are back (`preview: true`), and light. Each card's preview is drawn only once it scrolls into view of Home Assistant's card picker, which otherwise builds the preview of every card at once: until then it holds Home Assistant's state (no render, no history request, no animation). On a dashboard or in the card editor the card is drawn as before.

## 1.8.3 - 2026-11-22

### Performance
- Card picker: the cards no longer ask Home Assistant for a live preview (`preview: false` in `window.customCards`). The picker drew every card at once (history requests, animations), which made the list slow to open; it now shows each card's description instead.

## 1.8.2 - 2026-11-22

### Fixes
- Panel, Activity tab: the countdown rings (Timed off, Presence lights) now tick every second instead of only moving when the data changed.
- Timers card: the rings tick in place rather than re-rendering the whole card every second (the buttons keep their hover and focus).

## 1.8.1 - 2026-11-22

### Fixes
- `cycle_done` with a `state_entity`: no more end of cycle when the entity appears at startup or comes back from unavailable/unknown already in a done state — only a real change (e.g. cleaning → charging) counts. Its conditions were checked on entities not set up yet ("unknown entity" warning) and the journal got a false "done".

## 1.8.0 - 2026-11-22

### Features
- Panel, Activity tab: a "Presence lights" section, like "Timed off" for the plugs — a tile per room whose lights a `presence_light` rule turned on: "Someone" while the room is occupied, then a ring counting down to the switch-off once it is empty, with +15 min and Turn off.
- New WebSocket command `house_rules/presence` (`rule`, `action: extend|off`, `minutes`); the snapshot gets a `presence` list.

## 1.7.0 - 2026-11-21

### Features
- Notifications: a rule's `quiet_notify` (and `settings.quiet_notify`) is the target during the quiet hours — e.g. one phone at night instead of the family.
- Notifications: `image` (Android image + iOS attachment), `icon`, `url` (opened on tap) and `data` (any other notification data, merged key by key) on every rule.
- Messages may be templates, with the rule's variables: `rule`, `detail`, and per type `entity` / `level` (`sensor_flash`), `sensors` (`leak_guard`), `room` / `openings` (`vacuum_guard`), `entity` / `progress` / `attempt` (`appliance_resume`, which gets a `message` option). A template that fails sends the raw text.
- Every rule takes `conditions` (Home Assistant conditions, as in an automation): it acts only while they hold. Invalid conditions keep the rule from acting.
- `cycle_done`: `critical` option.

## 1.6.0 - 2026-11-21

### Features
- `vacuum_follow`: a new `on_dock` option, actions (as in a script) run when the robot is back at its base after a run — e.g. the settings of its next run. Not after a restart (unavailable → docked) nor on an attribute update.
- Rooms: a new `aliases` option, other names of the room (case-insensitive) — the vacuum's current-room sensor may name it otherwise than the room's name.

### Fixes
- Notifications sent while Home Assistant starts wait (up to 2 minutes) for their notify service, which another integration may not have set up yet, instead of failing with "Action not found".
- Saving a rule from the panel no longer makes Home Assistant report blocking calls (`glob`, `scandir`) inside the event loop: the rule's YAML is parsed in the executor.

## 1.5.0 - 2026-11-21

### Features
- Panel: past 24 px of scroll the top bar folds into one sticky bar, as on the dashboards' illustrated headers (ha-dashboard-header) — the icon, title and line, the tabs as round icon pills with their counts, the status pill and the round buttons; back at the top it unfolds. The content does not move. On a narrow panel the pills get a row of their own under the bar, the status turns to a dot and only the first round button is kept.

## 1.4.2 - 2026-11-20

### Fixes
- Sidebar: the panel's icon no longer stays blank on a page's first load (until a reload). Home Assistant draws an icon whose set is not registered yet in a legacy mode it never leaves; the icon module now clears it and draws the icon again once the sidebar is there.

## 1.4.1 - 2026-11-20

### Fixes
- Rooms tab: a room's sections fold with the chevron pointing right when folded and down when open (it pointed down when folded and up when open).
- Mini card: the expand / fold button is the 24 px frosted corner button (`arrow-expand` / `arrow-collapse`) of the other mini cards, in the header's top-right corner, instead of a 36 px chevron next to the status pill.
- Diagnostics also redact the notification texts (`message`) and the rooms' presence entities (`presence`), which can carry people's names.
- Disabling or reloading the integration removes its sidebar panel (it stayed, showing "not loaded"); setup adds it back.

### Maintenance
- A test checks that the diagnostics redact the notification targets, texts and presence entities.
- Tests of the panel and card resources registration (panel.py coverage 27 % → 86 %).

## 1.4.0 - 2026-11-20

### Features
- **Rooms tab, as on Smart Comfort**: a folding card per room instead of a table of entity ids.
  - Its header: the room's area icon, its live state (someone there, a nap, an opening open, entities unavailable),
    what it holds and how many rules use it; move up / down and remove.
  - Inside: its name and Home Assistant area, the rules that use it (each opens its editor), then its sections —
    lights, windows and doors, presence and light level, devices, naps — with Home Assistant's entity pickers; the
    empty sections are offered as **+** chips. Naps: from / until and day buttons, or a nap schedule entity.
  - **Discover** fills the rooms from the Home Assistant areas (lights, openings, presence and light level sensors,
    air conditioner); a room keeps what it has and nothing is saved before **Save**. The areas without a room are
    offered at the end of the list.
- Rooms: a new optional `area` key, the room's Home Assistant area.

## 1.3.2 - 2026-11-20

### Fixes
- Import from Smart Comfort: a slot written with an unquoted `off: true` (read by YAML as a `false` key, then stored
  as `"false"` in Smart Comfort's config entry) is imported as kept off, instead of turning the light on.
- Imported rule ids fold the accents: `presence_entree` for the Entrée, no longer `presence_entr_e` (ids already
  imported stay as they are).
- `presence_light`: a nap that starts while the lights are on turns off those kept off during the naps
  (`not_during_naps`) — at once for a nap entity, within a minute for a nap slot. They used to stay on until the room
  was empty.

## 1.3.1 - 2026-11-20

### Fixes
- Panel: the unsaved changes of the Rooms, YAML and Settings tabs (Cancel / Save) gather in one bar, sticky at the
  bottom of the page, as on System Hub — no longer buttons in the tab's header row or at the end of a card.

## 1.3.0 - 2026-11-20

### Features
- Import from Smart Comfort: **Settings → Import → Analyze** proposes a `presence_light` rule per Smart Comfort room
  with lights on presence (read from its config entry), with its room — lights, presence sensors, light level sensor —
  and the naps of every room, as they are. `max_lux` → `dark_below`, `off_after` (minutes) → `off_delay`, slots with
  their `off_after` and `during_naps`. A room that already has a `presence_light` rule is not proposed again.

### Fixes
- Panel header: laid out by the width of the panel, not of the window — with the sidebar open, the title no longer
  wraps and the header is no longer cut. The menu button only shows when Home Assistant hides the sidebar, the title
  and summary end with an ellipsis, and the tabs scroll instead of wrapping on a narrow screen.

## 1.2.0 - 2026-11-20

### Features
- `presence_light` reaches what Smart Comfort's lights on presence do, so they can move here:
  - several sensors (`sensors`, or a list in the room's `presence`): someone is there while one of them is on;
  - `on_after`: a presence must last that long before the lights turn on (someone passing by doesn't count);
  - `transition`: fade when the lights turn on and off;
  - `slots`: per time slot (and days) — or `during_naps: true`, while a room of the house has its nap — some lights
    kept off, or turned on at a brightness and colour, with their own delay before off;
  - `lights`: the lights of the rule, other rooms' included (default: the room's);
  - a light turned off by hand while someone is there stays off until the room is empty; nothing is turned on while a
    light of the room is already on by hand.
- Naps: `rooms[].naps` (`start`, `end`, optional `days`). While a room of the house has its nap, the rules that
  respect the new `nap` condition are paused (a chime, a light alert…), and `presence_light` keeps its
  `not_during_naps` lights off. A nap may also be an on/off entity: a `schedule` helper shared with Smart Comfort
  (one definition for both integrations), an `input_boolean` for an unplanned nap. The Rooms tab edits them on one
  line (`13:30-15:00; sat,sun 14:00-16:00; schedule.nap_bedroom`).
- Rooms tab: several presence sensors separated by commas.

## 1.1.1 - 2026-11-20

### Fixes
- Panel, Rules tab: each rule keeps its buttons (Test, enable, Edit) on one line at the right, with its state under its
  name; the rows no longer wrap unevenly when the editor is open.

## 1.1.0 - 2026-11-20

### Features
- 20 new languages for the integration, the panel and the cards: German, Spanish, Italian, Dutch, Portuguese
  (and Brazilian Portuguese for the integration), Polish, Serbian (Cyrillic and Latin), Romanian, Danish, Swedish,
  Bulgarian, Russian, Ukrainian, Hungarian, Slovak, Czech, Slovenian, Latvian and Greek.

### Fixes
- Illustrated header (cards and panel): at most four objects, the most urgent families first (an alert is always
  shown), so the scene no longer runs under the title, the status or the panel's buttons when many rule types are set.

## 1.0.1 - 2026-11-20

### Fixes
- Appliance resume: only a power cut (the progress going unavailable) powers the appliance back on — a switch turned
  off by hand to cancel the programme no longer turns back on.
- Notifications: one tag per rule, so a rule's notification no longer replaces another rule's (an end of cycle no
  longer hides a leak alert).
- Timed off: an entity that left the rule (label removed, `entity_id` changed) drops its timer instead of showing a
  timer that never ends.
- Vacuum lights: room changes in quick succession are handled one at a time (no light left on or turned off by a race).
- Light alerts: an alert that starts during quiet hours starts flashing when they end; lights without colour flash in
  brightness only (no failing call at every flash). Tests return at once (the 6-second flash stops by itself).
- Presence light: getting dark while someone is in the room turns the lights on.
- End of cycle: restarted during a cycle with the power already low, the end is still detected.
- YAML: a file added to an `!include_dir_merge_list` folder is picked up without a manual reload.
- Rule devices follow a renamed rule or a changed type.
- Panel: typing in the Settings fields is no longer lost when an update arrives; quiet hours can be turned off; fonts
  of tabs, chips and buttons (an invalid CSS shorthand made them fall back to the default font).
- Cards: redrawn when House Rules, the theme or the language change — no longer at every state change of Home Assistant.
- WebSocket: Test, snooze, cancel and vacation mode for administrators; acknowledging alerts and the timers' buttons
  stay open to every user (cards).

### Maintenance
- Tests for every fix, the chime, the vacuum guard, end of cycle, the import; Node tests of the cards module (CI job
  "JS tests").

## 1.0.0 - 2026-11-20

### Features
- First release. Rule types: keep on, timed off (durations from the rule or from `duree_*` labels), light alert
  with escalation (chime, notification), chime, appliance resume (with scheduled power-on), end of cycle (power or
  state, reminders until the door opens), lights that follow the vacuum, vacuum guard (back to base when the room's
  opening is open), presence light, lock guard (lock after the door closes / the alarm is armed, optional disarm on
  unlock) and leak guard (cuts appliances and keeps them from being resumed).
- `house_rules.yaml` as the source of truth, edited both ways: the panel rewrites only the block of a rule (by `id`),
  comments and layout kept, `.bak` copy, atomic write; changes made in the file are picked up within seconds and only
  the changed rules restart; a write over a file changed meanwhile is refused and both versions are shown;
  `!secret`, `!include` and `!include_dir_merge_list` supported. Without the file, the configuration lives in
  storage and can be switched to YAML in one click.
- Global conditions (quiet hours, nobody home, alarm armed, vacation mode) that each rule may respect.
- Light arbitration: a light is turned off only when no rule wants it any more, and never when it was on before.
- Sidebar panel (Activity, Rules, Rooms, Journal, YAML — the whole file, editable —, Settings) with its emblem and a count badge; import of the
  `Rallumer Prise` / `Extinction automatique` labels and of recognised automations (turned off, never deleted).
- Cards: `house-rules-card`, `house-rules-mini-card`, `house-rules-timers-card`, `house-rules-activity-card`.
- Entities per rule (enabled switch, state sensor, test button), vacation switch, alerts and timers sensors;
  actions `trigger`, `snooze`, `cancel`, `acknowledge`, `extend_timer`, `reload`, `export_yaml`; repairs when a rule
  gives up or the YAML is invalid; diagnostics.
