# ha-house-rules

<!-- ha-marketplace:exclude-start -->
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![HACS Validation](https://github.com/juju35/ha-house-rules/actions/workflows/hacs.yml/badge.svg)](https://github.com/juju35/ha-house-rules/actions/workflows/hacs.yml)
[![Validate](https://github.com/juju35/ha-house-rules/actions/workflows/validate.yml/badge.svg)](https://github.com/juju35/ha-house-rules/actions/workflows/validate.yml)
[![Lint](https://github.com/juju35/ha-house-rules/actions/workflows/lint.yml/badge.svg)](https://github.com/juju35/ha-house-rules/actions/workflows/lint.yml)
[![Release](https://img.shields.io/github/v/release/juju35/ha-house-rules)](https://github.com/juju35/ha-house-rules/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/juju35/ha-house-rules/blob/main/LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/julienstep9)
<!-- ha-marketplace:exclude-end -->

<p align="center"><img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/custom_components/house_rules/brand/icon.png" alt="House Rules" width="120"></p>

<p align="center">💛 <b>Free and open source.</b> Support my work with a coffee or a <a href="https://github.com/juju35/ha-house-rules">star on GitHub ⭐</a><br>
<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="36"></a></p>

<p align="center"><a href="https://juju35.github.io/homeassistant-projects/projects/ha-house-rules/manual/"><img src="https://img.shields.io/badge/User%20manual-Start%20here-4f46e5?style=for-the-badge&logo=bookstack&logoColor=white" alt="User manual — start here" height="36"></a></p>

> [!TIP]
> **New to House Rules?** The **[user manual](https://juju35.github.io/homeassistant-projects/projects/ha-house-rules/manual/)** takes you from installation to your first rule in ten minutes, with ready-to-use recipes (keep a plug on, turn the kettle off, flash a light on an open door, lights following the vacuum…). This README is the full reference.

Home Assistant integration for the **small reflexes of your home**, without writing one automation per reflex: keep a plug on, turn the kettle off after 5 minutes, flash a light while a door stays open, light the rooms the robot vacuum goes through, power an appliance back on after a power cut, remind you when the washing machine is done…

Each reflex is a **rule**. Rules survive restarts (timers included), share the same conditions (quiet hours, nobody home, alarm armed, vacation, naps), never fight over a light, and log everything they do. They are managed from a **sidebar panel** or from **`/config/house_rules.yaml`** — both stay in sync — and shown on **Lovelace cards**.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-house-rules&category=integration)
<!-- ha-marketplace:exclude-end -->

## Features

| Rule | What it does |
|---|---|
| [`keep_on`](#keep_on--keep-entities-on) | Turns an entity back on when it goes off |
| [`auto_off`](#auto_off--turn-off-after-a-while) | Turns an entity off some time after it was turned on |
| [`sensor_flash`](#sensor_flash--light-alert-with-escalation) | Flashes lights while a sensor is triggered, then rings, then sends a critical notification |
| [`sensor_chime`](#sensor_chime--a-sound-on-a-sensor) | Plays a sound when a sensor triggers |
| [`appliance_resume`](#appliance_resume--power-an-appliance-back-on) | Powers an appliance back on when it was cut mid-programme |
| [`cycle_done`](#cycle_done--end-of-a-cycle) | Notifies at the end of a cycle, with reminders until the door is opened |
| [`vacuum_follow`](#vacuum_follow--lights-follow-the-vacuum) | Lights follow the robot vacuum from room to room |
| [`vacuum_guard`](#vacuum_guard--back-to-base-when-the-room-is-open) | Sends the robot back to its base when it enters a room with a window open |
| [`presence_light`](#presence_light--lights-on-presence) | Lights on presence, with time slots and naps |
| [`lock_guard`](#lock_guard--lock-and-alarm) | Locks the door after it closes or when the alarm is armed |
| [`leak_guard`](#leak_guard--water-leak) | On a water leak: cuts appliances, flashes lights, rings, notifies |
| [`cover_schedule`](#cover_schedule--shutters-blinds-and-curtains) | Daily routine of shutters, blinds and curtains |
| [`button_press`](#button_press--physical-buttons) | What each press of a physical button does: single, double, long… |
| [`standby_cut`](#standby_cut--plugs-left-in-standby) | Turns off a plug left in standby, back on in the morning or when you come home |
| [`load_shedding`](#load_shedding--too-much-power-at-once) | Cuts loads one by one when the house draws too much (or on a red Tempo day), then restores them |
| [`grid_dimming`](#grid_dimming--when-the-grid-operator-asks-for-less) | Holds the heat pump, the wallbox or the battery under a power while the grid operator asks for it (§ 14a EnWG in Germany), and keeps the proof two years |
| [`doorbell`](#doorbell--someone-at-the-door) | On a ring: pauses the players, flashes the lights where someone is, notifies with the camera picture |
| [`cold_guard`](#cold_guard--fridge-and-freezer) | Fridge or freezer too warm, or its door left open: light, sound, notification, escalation |
| [`presence_sim`](#presence_sim--as-if-someone-were-home) | On vacation, the lights replay what they did a week before |
| [`departure_check`](#departure_check--leaving-home) | When everyone has left: what was left on, open or unlocked, with a button to put it right |

And around the rules:

- **One switch, one state sensor and one test button per rule**, and a **master switch** that pauses every rule at once
- **Pause** a rule for 30 min to a day from the panel (or by voice), the end of the pause logged
- **Steps back when you take over**: a rule whose entity you switch by hand waits a while before acting again (`manual_backoff`)
- **The journal says why**: a rule that does not act logs the reason (master switch, paused, stepping back, a condition)
- **Suggestions**: rules proposed from the habits of the house (a plug always turned off after an hour, a plug drawing standby power all night)
- **Assist**: ask whether the washing machine is done, pause a rule or ask why it does nothing ([details](#assist))
- **YAML both ways**: edit in the panel or in the file, the other side follows ([details](#yaml-both-ways))
- **Global conditions** a rule can respect: quiet hours, nobody home, alarm armed, vacation, nap, a calendar event
- **Dry run**: a rule can log what it would do, without doing it — handy right after an import
- **Buttons on the notifications** (Companion app): acknowledge, snooze 15 minutes, fix it
- **Statistics**: how many times each rule acted, and an estimate of the energy it saved (`sensor.house_rules_energy_saved`)
- **[Notify Hub](https://github.com/juju35/ha-notify-hub)** used when no notification target is set
- **Lights shared fairly**: a light goes off only when no rule needs it any more, and never if it was already on before
- **Repairs** when a rule gives up or the YAML is invalid (the last valid configuration keeps running)
- **Import** of your existing automations and of Smart Comfort's presence lights
- **Power margin**: what is left before the subscribed power, the biggest consumers, the loads shed and today's curve, journal and peak (`load_shedding`)
- **Sidebar panel** with a count badge, and 5 cards: overview, mini, timers, activity, power margin

## Screenshots

### Panel

| Activity tab: alerts in progress, timers, presence lights and every rule at a glance | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-activity.png" alt="Activity tab: alerts in progress, timers and every rule at a glance" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-activity-dark.png" alt="Activity tab: alerts in progress, timers and every rule at a glance, dark mode" width="700"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-simulation.png" alt="Activity tab, a presence simulation running" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-simulation-dark.png" alt="Activity tab, a presence simulation running" width="700"> |

| Rules tab: rules by type, test, snooze, enable | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rules.png" alt="Rules tab: rules by type, test, snooze, enable" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rules-dark.png" alt="Rules tab: rules by type, test, snooze, enable, dark mode" width="700"> |

| Rule wizard: what the house should do, and what was spotted in it | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-wizard.png" alt="Rule wizard: what the house should do, and what was spotted in it" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-wizard-dark.png" alt="Rule wizard: what the house should do, and what was spotted in it, dark mode" width="700"> |

| Rule wizard: a presence simulation, and the evening it would play | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-wizard-simulation.png" alt="Rule wizard: a presence simulation, and the evening it would play" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-wizard-simulation-dark.png" alt="Rule wizard: a presence simulation, and the evening it would play, dark mode" width="700"> |

| The sheet of a rule: its settings, what its entities say now, its YAML | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rule-edit.png" alt="The sheet of a rule: its settings, what its entities say now, its YAML" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rule-edit-dark.png" alt="The sheet of a rule: its settings, what its entities say now, its YAML, dark mode" width="700"> |

| Rooms tab: the list of the rooms and the sheet of the one picked, its sections and the rules that use it | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rooms.png" alt="Rooms tab: the list of the rooms and the sheet of the one picked, its sections and the rules that use it" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rooms-dark.png" alt="Rooms tab: the list of the rooms and the sheet of the one picked, its sections and the rules that use it, dark mode" width="700"> |

| Load shedding tab: today's power against the limit, what was shed and given back, the day's figures | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-power.png" alt="Load shedding tab: today's power against the limit, what was shed and given back" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-power-dark.png" alt="Load shedding tab: today's power against the limit, what was shed and given back, dark mode" width="700"> |

| Load shedding tab with a grid operator's signal: each group against its limit, the proof kept two years, the signals | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-dimming.png" alt="Load shedding tab with a grid operator's signal: each group against its limit, the proof kept two years, the signals" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-dimming-dark.png" alt="Load shedding tab with a grid operator's signal: each group against its limit, the proof kept two years, the signals, dark mode" width="700"> |

| Journal tab: what the rules did, by day | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-journal.png" alt="Journal tab: what the rules did, by day" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-journal-dark.png" alt="Journal tab: what the rules did, by day, dark mode" width="700"> |

| Suggestions tab: rules proposed from the habits of the house | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-suggestions.png" alt="Suggestions tab: rules proposed from the habits of the house" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-suggestions-dark.png" alt="Suggestions tab: rules proposed from the habits of the house, dark mode" width="700"> |

| YAML tab: the whole configuration, checked before it is applied | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-yaml.png" alt="YAML tab: the whole configuration, checked before it is applied" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-yaml-dark.png" alt="YAML tab: the whole configuration, checked before it is applied, dark mode" width="700"> |

| Settings tab: configuration source, global conditions and import | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-settings.png" alt="Settings tab: configuration source, global conditions and import" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-settings-dark.png" alt="Settings tab: configuration source, global conditions and import, dark mode" width="700"> |

On a phone, with the normal header, then the tall one (**Header on phones** in Settings):

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/phone.png" alt="On a phone" width="260"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/phone-dark.png" alt="On a phone, dark" width="260"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/phone-tall.png" alt="On a phone, tall header" width="260"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/phone-tall-dark.png" alt="On a phone, tall header, dark" width="260"> |

### Cards

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card.png" alt="house-rules-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-dark.png" alt="house-rules-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini.png" alt="house-rules-mini-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-dark.png" alt="house-rules-mini-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-full.png" alt="house-rules-mini-card, expanded" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-full-dark.png" alt="house-rules-mini-card, expanded, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-timers.png" alt="house-rules-timers-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-timers-dark.png" alt="house-rules-timers-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-activity.png" alt="house-rules-activity-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-activity-dark.png" alt="house-rules-activity-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-power.png" alt="house-rules-power-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-power-dark.png" alt="house-rules-power-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-simulation.png" alt="house-rules-simulation-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-simulation-dark.png" alt="house-rules-simulation-card, dark mode" width="368"> |

### Illustrated header

The header of the cards shows one object per configured family of rules (plugs, lights, robot vacuum, lock, chime, appliances, leak, covers), coloured by the worst state of its rules. Each state is animated:

| State | Light | Dark |
|---|---|---|
| Leak alert: the drop blinks. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-leak.gif" alt="Header, leak" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-leak-dark.gif" alt="Header, leak, dark mode" width="368"> |
| Lock alert: the lock blinks. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-lock.gif" alt="Header, lock" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-lock-dark.gif" alt="Header, lock, dark mode" width="368"> |
| A lamp lit by a rule glows. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-light.gif" alt="Header, light" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-light-dark.gif" alt="Header, light, dark mode" width="368"> |
| The robot vacuum rolls while it is cleaning. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-vacuum.gif" alt="Header, vacuum" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-vacuum-dark.gif" alt="Header, vacuum, dark mode" width="368"> |

In the panel, each tab has its own scene, drawn from the live data, by day in a light theme and by night in a dark one:

| Tab | What its header shows |
|---|---|
| Activity | The living room now: the lamp is lit while a light rule acts (red in alert), the ring over the kettle is the next auto-off timer, the robot vacuum leaves its dock while it cleans, the pipe leaks during a leak alert. The sign on the wall is another family of rules in alert (it blinks) or at work |
| Load shedding | The power drawn against the limit of the rule with the least margin (green, amber under 20 % of margin, red over the limit), and up to three of its loads: a pause while shed, a check while served |
| Rules | The board of the house, a module per family of rules: the lever is up while one of its rules is enabled, the light has the colour of its worst state. The **All rules** switch puts every lever down |
| Rooms | The house cut open: six of your rooms, placed by their name, lit while a light is on, with someone while their presence sensor sees one, their shutter closed, z's during a nap |
| Journal | The last seven entries, the latest first, each with the colour of its result |
| Suggestions | A card per suggestion (four at most); the bulb is lit while there is one |
| YAML | A green check while the configuration is valid, the line in red when the file or a rule has an error; the arrows are grey without a `house_rules.yaml` |
| Settings | The quiet hours, in blue on the clock, its dial dark while they last; the two switches are `repairs` and `notify_actions` |

| Animation | Light | Dark |
|---|---|---|
| Activity: the leak drips, the robot vacuum rolls, the alert blinks. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-panel-activity.gif" alt="Panel header, Activity" width="332"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-panel-activity-dark.gif" alt="Panel header, Activity, dark" width="332"> |
| Load shedding: the current flows from the grid to the loads served. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-panel-power.gif" alt="Panel header, Load shedding" width="332"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-panel-power-dark.gif" alt="Panel header, Load shedding, dark" width="332"> |

The screenshots are generated with mock data by `scripts/screenshots.py`; the Screenshots workflow refreshes them on each pull request.

## Prerequisites

- Home Assistant 2024.12 or newer
- A notify action for the notifications (the [Companion app](https://companion.home-assistant.io/) for critical alerts)

<!-- ha-marketplace:exclude-start -->
## Installation

### Via the Marketplace (recommended)

Click the button below to add the repository directly:

[![Add to the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-house-rules&category=integration)

Then click **Install** and restart Home Assistant.

Or manually:

1. Open **Settings → Marketplace → Add from link** (top right; this needs a GitHub account connected)
2. Add `https://github.com/juju35/ha-house-rules` — Type: **Integration**
3. Open **House Rules** and click **Install**
4. Restart Home Assistant

### Manual

Copy `custom_components/house_rules/` to `/config/custom_components/house_rules/`, then restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

### Quick start

1. [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=house_rules) — or **Settings → Devices & services → Add integration → House Rules**
2. Open the **House Rules** panel in the sidebar, then **Settings → Import → Analyze** to turn your existing automations into rules — or write your first rule:

```yaml
# /config/house_rules.yaml
settings:
  notify: notify.family

rules:
  - id: kettle
    type: auto_off
    entity_id: switch.kettle
    duration: "00:05:00"
```

The file is picked up within a few seconds, no restart needed. The cards are added to the dashboard resources automatically (`/house_rules_static/house-rules-cards.js`; with resources in YAML, they are loaded as an extra module).

### Panel

| Tab | What you do there |
|---|---|
| Activity | Follow alerts (acknowledge, snooze), tonight's presence simulation (room by room: done, planned, not done and why, with **Retry**, then what last night missed and the **History** of the last seven evenings; the header shows the house and its lit windows), the appliances' cycles (estimated end, energy, cost, maintenance), running timers (restored after a restart) and lit rooms (**+15 min**, turn off), every rule's state (**Resume** a paused one) and the latest runs |
| Load shedding | Shown once a `load_shedding` rule has a `max_power`: today's power against the limit (and the margin now), the journal of the loads shed and given back (still off, or back after how long), the loads shed today, the trips avoided (a shedding that brought the house back under the limit) and the peak. Also shown with a `grid_dimming` rule: each group against its limit now, the proof (signals, complied, late) with its **export as CSV**, and the last 40 signals |
| Rules | Browse rules by type, enable them, **Test** them, **Pause** them (30 min to 24 h) or **Resume** them. **+** opens the wizard: the need, the devices, the settings, a check (`dry_run` on unless you turn it off), with a preview of a `presence_sim` evening and of what an `auto_off` delay would have cut. **Edit** opens the rule's sheet; what it does not show is kept as written. **Write in YAML** opens the text editor from both. Going to another tab, or clicking **Rules** again, leaves them without saving |
| Rooms | Describe each room (lights, openings, presence, light level, covers, naps); **Discover** fills them from your Home Assistant areas |
| Journal | Search what the rules did, day by day — and what they did not do, and why (**Not done**, **Pauses**) |
| Suggestions | Rules proposed from the habits of the house over the last 30 days (read again each night, or **Analyze now**) — `auto_off`, `standby_cut`, and `vacuum_follow` for a robot vacuum with a current-room sensor once rooms with lights are described: **Create the rule** opens it in the wizard, **Ignore** never proposes it again |
| YAML | Edit the whole configuration — `house_rules.yaml` as written, or the integration's storage without the file: **Check** lists what is wrong or what changes, path by path (`rules.<id>.<option>`, secrets hidden), **Apply** (asked first) saves it; a **Plan** lists each setting, each room and each rule (by id, with its type) and jumps to it; **Copy**, **Export**, **Import** |
| Settings | Configuration source, global conditions, notification target, Assist sentences, import |

The **All rules** switch of the top bar pauses every rule (`switch.house_rules_all_rules`); switched off, it also ends the alerts running (flashing lights, chimes, escalations, a doorbell's flash) — what a leak cut stays cut. Editing is for administrators. **+15 min** and **turn off** on a timer or a lit room are open to every user.

### house_rules.yaml

Three sections: `settings`, `rooms` and `rules`.

```yaml
settings:
  quiet_hours: {start: "00:00", end: "08:00"}
  notify: notify.family
  alarm: alarm_control_panel.alarmo

rooms:
  Kitchen:
    light: light.kitchen
    opening: binary_sensor.kitchen_french_window
  Hallway:
    light: light.hallway
    presence: binary_sensor.hallway_occupancy
    illuminance: sensor.hallway_illuminance

rules: !include_dir_merge_list house_rules/
```

- Any section can live in its own file with `!include file.yaml`; `rules` can be spread over a folder with `!include_dir_merge_list folder` (one list per file). `!secret` works anywhere.
- Durations: `"HH:MM:SS"` or seconds. Times of day: `"HH:MM"`. Time windows may cross midnight.
- Without the file, the configuration is stored by the integration; **Settings → Switch to YAML** writes it out.

#### Settings

| Option | Default | Description |
|---|---|---|
| `quiet_hours` | `{start: "00:00", end: "08:00"}` | During these hours, rules that respect `quiet_hours` only notify (no light, no sound). `null`: none |
| `notify` | none | Default notification target (`notify.family` or `family`). None set and [Notify Hub](https://github.com/juju35/ha-notify-hub) installed: `notify.notify_hub` |
| `quiet_notify` | none | Target during quiet hours |
| `alarm` | none | `alarm_control_panel` used by the `alarm` condition |
| `repairs` | `true` | Create a repair when a rule gives up |
| `notify_actions` | `true` | Buttons on the alert notifications (Companion app), see [Notification buttons](#notification-buttons) |
| `notify_pause_end` | `false` | A notification (with the rule's target) when a pause or a step back runs out by itself |
| `phone_header` | `normal` | The panel's header on phones: `normal` (96 px) or `tall` (118 px, with the scene under the title and the buttons) |
| `calendar` | none | `calendar` entities read by the `calendar` condition |
| `calendar_match` | none | Only the events whose title matches this regular expression count (case-insensitive), e.g. `holiday\|férié` |

#### Rooms

Rooms are used by `presence_light`, `vacuum_follow`, `vacuum_guard`, `cover_schedule` and `doorbell`. Their names must match what the vacuum's current-room sensor reports (or use `aliases`).

| Option | Description |
|---|---|
| `light` / `lights` | The room's light(s) — two rooms may share one |
| `opening` | Door/window `binary_sensor`(s) |
| `climate` | Air conditioner: while it runs, `vacuum_guard` lets the robot clean with the window open |
| `presence` | Presence/occupancy `binary_sensor`(s): someone is there while one is on |
| `illuminance` | Light level sensor (for `dark_below`) |
| `covers` | Shutters, blinds and curtains (**Discover** adds the area's shutters, blinds, curtains, shades and windows, not its garage doors, gates or awnings) |
| `naps` | Nap slots (`start`, `end`, optional `days`) and/or on/off entities (a nap while one is on) |
| `area` | The Home Assistant area, used by **Discover** and by [`house_rules.clean_rooms`](#actions) |
| `door` | The door the robot vacuum goes in by: closed (`off`), `house_rules.clean_rooms` leaves the room out |
| `aliases` | Other names of the room, case-insensitive (YAML only) |

While **any** room has its nap, rules that respect `nap` are paused. To share naps with Smart Comfort, define them once as a `schedule` helper and point both integrations at it:

```yaml
# configuration.yaml
schedule:
  nap_bedroom:
    name: Bedroom nap
    monday: [{from: "13:30:00", to: "15:00:00"}]

# house_rules.yaml
rooms:
  Bedroom:
    naps: [schedule.nap_bedroom, input_boolean.unplanned_nap]
```

#### Options of every rule

| Option | Default | Description |
|---|---|---|
| `id` | from `name` or `type` | Unique: lower case letters, digits, `_` (64 max); written back to the file when generated |
| `type` | required | One of the [rule types](#rule-types) |
| `name` | from the id | Display name |
| `enabled` | `true` | `false` pauses the rule (the rule's switch writes it) |
| `respect` | `[]` | [Global conditions](#global-conditions) to respect: `quiet_hours`, `away`, `alarm`, `vacation`, `nap`, `calendar` |
| `conditions` | none | Home Assistant conditions, as in an automation: the rule acts only while they all hold |
| `dry_run` | `false` | The rule does nothing: it logs what it would do in the journal (result `dry`), and its statistics don't count it. **Test** and the Activity tab's buttons run in dry run too. What it would have done (a load shed, a plug cut) stays on paper and is forgotten when the dry run ends; switched into dry run, it first gives back what it holds (`load_shedding` turns its cut loads back on, `grid_dimming` gives its groups back) |
| `notify_actions` | `true` | `false`: no buttons on this rule's notifications |
| `notify` / `quiet_notify` | from `settings` | Notification targets of this rule |
| `message` | per type | Notification text; may be a template (`{{ rule }}`, `{{ detail }}` and the type's variables) |
| `image` / `icon` / `url` | none / none / the panel | Notification picture (`/local/…`, sent as `image` for Android and `attachment` for iOS), icon (`mdi:…`, Android), page opened on tap |
| `data` | none | Extra notification data, merged as is (e.g. `push: {sound: {volume: 0}}`) |
| `manual_backoff` | none | Step back when an entity the rule drives is switched by hand: the rule does nothing for this long (state `backoff`, **Resume** ends it). For `keep_on`, `auto_off`, `standby_cut`, `presence_light` and `presence_sim`; the wizard and the rule's sheet have it under *More options*. A change within 15 s of House Rules' own action on the entity is never taken for one by hand (a device reporting late). `keep_on` only steps back when an entity is turned **off** by hand |
| `manual_from` | `any` (`keep_on`: `user`) | What counts as by hand: `any` change not made by House Rules nor an automation or script (the device, the app, a dashboard), only the device itself (`physical`), or only a person through Home Assistant (`user`: the app, a dashboard). `keep_on` takes `user` by default: a plug that cuts out by itself looks just like one switched off at the plug, and must be turned back on |

Template variables: `sensor_flash` → `entity`, `level`; `leak_guard` → `sensors`; `vacuum_guard` → `room`, `openings`; `appliance_resume` → `entity`, `progress`, `attempt`; `cold_guard` → `reason` (`temperature` / `door`), `temperature`, `level`; `departure_check` → `left`, `fixed` (with `auto_fix`); `load_shedding` → `power`; `grid_dimming` → `group`, `power`, `limit`; `cycle_done` → `duration` (minutes), `energy` (kWh), `cost` at the end, `minutes` before it (`before_message`), `cycles` (`maintenance_message`).

### Rule types

`entity_id` and `label` (every entity carrying a label, now and later) can be used together wherever entities are targeted.

#### `keep_on` — keep entities on

Turns the entities back on `delay` after they go off. One that stays off is asked again after 1, 2, 5, then every 10 minutes (a slow device has time to answer); one that comes on, then goes off again, is turned back on after `delay`. After `max_attempts` within `window`, the rule gives up on that entity (state `failed`, repair); **Cancel** makes it try again, and an entity that stays on for a minute leaves the failures by itself (the repair names the entities still given up on, and goes with the last one). An entity cut by `leak_guard` stays off. In dry run nothing is tried, so it never gives up: the journal says once, each time the entity goes off, that it would be turned back on.

```yaml
- id: fridge_plug
  type: keep_on
  entity_id: [switch.fridge_plug, switch.freezer_plug]
```

| Option | Default | Description |
|---|---|---|
| `entity_id` / `label` | — | Entities to keep on (anything `homeassistant.turn_on` handles); one of them is required |
| `delay` | `00:00:10` | Time off before turning back on |
| `max_attempts` | `3` | Attempts per entity within `window` |
| `window` | `01:00:00` | Period over which attempts are counted |

#### `auto_off` — turn off after a while

Turns the entities off `duration` after they were turned on. Timers survive restarts: each timer kept is restored in the journal (`restored`) and the Activity tab says so; one that ran out while Home Assistant was off turns its entity off at once, or counts again from the restart (`expired_on_restart: restart`). Turned back on, an entity starts a new timer; **+15 min** pushes the end back.

```yaml
- id: kettle
  type: auto_off
  entity_id: switch.kettle
  duration: "00:05:00"
```

| Option | Default | Description |
|---|---|---|
| `entity_id` / `label` | — | Entities to turn off |
| `duration` | — | Time before turning off. Without it, taken from a label per entity (`duree_5min`, `duree_1h30`, `duration_1h`…); entities with none are listed in the `no_duration` attribute |
| `power_entity` / `power_above` | none | Not turned off while this power sensor reads more than this many watts |
| `expired_on_restart` | `turn_off` | A timer that ran out during a restart: `turn_off` at once, or `restart` (counts again from the restart) |

#### `sensor_flash` — light alert with escalation

While the trigger holds, the lights flash; when it ends (or is acknowledged), they go back to how they were. During quiet hours, only the notifications go out. Escalation steps run `after` the trigger started.

```yaml
- id: electrical_panel
  type: sensor_flash
  trigger: {entity_id: binary_sensor.electrical_panel_door, to: "on", for: "00:02:00"}
  lights: [light.hallway_night_light]
  respect: [quiet_hours]
  message: The electrical panel is open
  escalation:
    - {after: "00:05:00", chime: media_player.living_room_speaker, media: media-source://media_source/local/chime.mp3}
    - {after: "00:10:00", notify: critical}
```

| Option | Default | Description |
|---|---|---|
| `trigger` | required | `entity_id`, `to` (`on`), optional `from` and `for` |
| `lights` | required | Lights to flash |
| `color` | `[255, 0, 0]` | RGB |
| `rate` | `1hz` | `1hz`, `2hz` or `pulse` |
| `restore` | `true` | Restore the lights afterwards (else off) |
| `message` / `critical` | none / `false` | Notification when the alert starts |
| `escalation` | `[]` | Steps: `after` (required), `chime` + `media`, `notify` (`normal` / `critical`), `message` |

#### `sensor_chime` — a sound on a sensor

Plays a sound when the sensor turns on (from `off`, so a sensor coming back online doesn't ring), within `windows`. A slow or unresponsive speaker never blocks the rule. A player that is off is turned on first and given 10 seconds; if it still reads `off` (a HomePod does, even connected), the sound is played anyway, at its current volume, and the next ones without waiting (until Home Assistant restarts).

```yaml
- id: front_door_chime
  type: sensor_chime
  trigger: {entity_id: binary_sensor.front_door}
  media_player: media_player.living_room_speaker
  script: script.doorbell_chime
  volume: 0.4
  windows: [{start: "09:00", end: "21:00"}]
```

| Option | Default | Description |
|---|---|---|
| `trigger` | required | `entity_id`, `to` (`on`), `from` (`off`) |
| `media_player` | required | The player |
| `media` / `script` | — | What to play (`media-source://…`, URL), or a script to run instead (started without waiting) |
| `volume` / `duration` | none / `00:00:20` | Volume (0–1) set for the sound, restored after `duration` |
| `windows` | always | Time windows |

#### `appliance_resume` — power an appliance back on

If the appliance's progress becomes unavailable (or its plug turns off) mid-programme (between 0 and 100 %), the plug is turned back on and a critical notification says at which percentage. Not while `leak_guard` has cut it.

```yaml
- id: dishwasher
  type: appliance_resume
  switch: switch.dishwasher_plug
  progress: sensor.dishwasher_programme_progress
  power_on_at: "19:30"
```

| Option | Default | Description |
|---|---|---|
| `switch` | required | The appliance's plug |
| `progress` | — | Programme progress sensor (%) |
| `delay` | `00:00:05` | Wait before powering back on |
| `max_attempts` | `2` | Per programme (reset when the progress reaches 0 or 100 %) |
| `power_on_at` | none | Also turn the plug on every day at this time |
| `message` | the appliance | Notification text (template: `entity`, `progress`, `attempt`) |

#### `cycle_done` — end of a cycle

Detects the end of a cycle by power (above `start_above`, then below `done_below` for `done_for`) or by state, notifies, and with `door` + `reminder`, reminds until the door is opened — the reminder stays on the phone and goes once the door opens (`clear_on_open`). It learns how long a cycle lasts (the median of the last 20, once 3 are known) to estimate its end: shown on the Activity tab, notified `notify_before` it, and in a notification kept up to date during the cycle (`progress_notify`, a progress bar on Android). Each cycle's energy (from the power sensor) and cost (`price`) go in the end notification; every `maintenance_every` cycles, a maintenance reminder.

```yaml
- id: washing_machine
  type: cycle_done
  power_entity: sensor.washing_machine_power
  door: binary_sensor.washing_machine_door
  reminder: "00:30:00"
  message: The washing machine is done
```

| Option | Default | Description |
|---|---|---|
| `power_entity` | — | Power sensor (W) |
| `start_above` / `done_below` / `done_for` | `10` / `3` / `00:03:00` | Started above, done below… for this long |
| `state_entity` / `done_states` | — | Or a state meaning "done" (`charging`, `finished`…) |
| `door` | none | Door sensor: opened = emptied |
| `reminder` / `max_reminders` | none / `3` | Reminder interval and count |
| `message` / `critical` | name · length · energy · cost / `false` | Notification |
| `price` / `price_entity` | none | Price of a kWh (a number, or an entity giving it): the cost of each cycle |
| `notify_before` / `before_message` | none / name · minutes | A notification this long before the estimated end |
| `progress_notify` / `progress_every` | `false` / `00:10:00` | One notification kept up to date during the cycle, with its progress and its end |
| `maintenance_every` / `maintenance_message` | none / name · cycles | Every this many cycles, a maintenance reminder (the Activity tab counts down) |
| `clear_on_open` | `true` | The door opened: the reminder leaves the phone (Companion app), or is resolved in Notify Hub (1.4.0 or later) |

Attributes: `ends` (estimated end), `expected_minutes`, `energy_kwh` and `cost` of the cycle so far, `cycles`, `maintenance_in`, `last_cycle` (minutes, kWh, cost).

#### `vacuum_follow` — lights follow the vacuum

While the robot cleans, the lights of its current room turn on and those of the room it left turn off — unless they were already on, or another rule still needs them; between two rooms sharing a light, nothing changes. At the dock, its lights go off.

```yaml
- id: vacuum_lights
  type: vacuum_follow
  vacuum: vacuum.robot
  room_sensor: sensor.robot_current_room
```

| Option | Default | Description |
|---|---|---|
| `vacuum` / `room_sensor` | required | The robot and its current-room sensor (state = room name) |
| `transition` | `10` | Seconds |
| `dark_below` | none | Lux: only when the room is darker |
| `off_at_dock` | `true` | Turn its lights off at the dock |
| `on_dock` | none | Actions (as in a script) run when the robot is back after a run — not after a restart (YAML only) |

Each room the robot comes into or leaves fires `house_rules_vacuum_room` (`rule`, `vacuum`, `room`, `event`: `entered` / `left`, `duration`: seconds spent there) and goes in the journal — a trigger for your own automations or rules.

#### `vacuum_guard` — back to base when the room is open

Sends the robot back to its base, with a critical notification, when it is in a room whose window or door is open — unless the room's air conditioner is running — or, with `during_naps`, a room having its nap.

```yaml
- id: vacuum_guard
  type: vacuum_guard
  vacuum: vacuum.robot
  room_sensor: sensor.robot_current_room
  during_naps: true
```

| Option | Default | Description |
|---|---|---|
| `vacuum` / `room_sensor` | required | The robot and its current-room sensor |
| `message` | room · openings | Notification text |
| `during_naps` | `false` | Also back to base when the robot goes into a room whose nap is on |

#### `presence_light` — lights on presence

Turns the room's lights on when someone is there and it's dark, and off after the room has been empty for `off_delay`.

```yaml
- id: hallway_presence
  type: presence_light
  room: Hallway
  dark_below: 50
  on_after: 5                    # someone just passing by doesn't count
  off_delay: "00:00:30"
  not_during_naps: [light.hallway]
  slots:
    - {start: "20:00", end: "09:00", lights: [light.hallway_night_light], brightness: 30}
    - {start: "20:00", end: "09:00", lights: [light.hallway], off: true}
```

- **Slots**: the first matching slot decides for each light — kept off (`off: true`) or on at a `brightness` / `color`, with its own `off_delay`. A slot without `lights` applies to all; `days` limits it.
- **By hand**: a light turned off by hand stays off until the room is empty. A light of the room turned on by hand (or by another app) is taken over and turned off once the room is empty — except one kept off during a nap.
- **Shared lights** stay on while another rule still needs them.

| Option | Default | Description |
|---|---|---|
| `room` | required | A room (its presence, lights and light level) |
| `sensors` / `lights` | the room's | Presence sensors and lights to use instead (any light can be added) |
| `dark_below` / `hysteresis` | none / `5` | Lux threshold, plus margin once on |
| `on_after` / `off_delay` | `0` / `00:00:30` | Presence needed before on, absence before off |
| `transition` / `transition_off` | none / same as `transition` | Fade in seconds, when the lights turn on / off |
| `windows` | always | When lights may be turned on |
| `brightness` / `brightness_entity` | light's own / none | Brightness in %, or read from an entity |
| `slots` | none | `start`/`end` or `during_naps: true` (the hours following naps), optional `days`, `lights`, then `off: true` or `brightness`/`color`, optional `off_delay` |
| `not_during_naps` | none | Lights kept off during naps (`true`: all) |

#### `lock_guard` — lock and alarm

Locks the door `lock_after` it closes, and `lock_on_arm_after` the alarm is armed. `disarm_on_unlock` disarms the alarm on **any** unlock, from the app too.

| Option | Default | Description |
|---|---|---|
| `lock` | required | The lock |
| `door` | none | Door sensor |
| `lock_after` | `00:00:30` | After the door closed |
| `alarm` / `lock_on_arm_after` | none / `00:01:00` | After the alarm was armed |
| `disarm_on_unlock` | `false` | Disarm when unlocked |

#### `leak_guard` — water leak

On a leak, cuts the `cut` entities (kept off until every sensor is dry), flashes the lights, rings and sends a critical notification. Once dry, the lights are restored; cut appliances stay off.

An appliance that could not be cut (its plug unreachable) is in the journal and is tried again every 15 s. A sensor lost while wet counts as wet until it is back and dry. Like any rule, it does nothing while it is switched off, paused or held by a condition it respects; still wet when it may act again, it acts.

```yaml
- id: kitchen_leak
  type: leak_guard
  sensors: [binary_sensor.sink_leak, binary_sensor.dishwasher_leak]
  cut: [switch.dishwasher_plug]
  lights: [light.hallway_night_light]
```

| Option | Default | Description |
|---|---|---|
| `sensors` | required | Leak sensors |
| `cut` / `lights` | `[]` | Entities to turn off, lights to flash |
| `chime` / `media` | none | Player and sound |
| `message` / `critical` | wet sensors / `true` | Notification |

#### `cover_schedule` — shutters, blinds and curtains

Closes the covers in the evening and opens them in the morning.

```yaml
- id: bedroom_covers
  type: cover_schedule
  room: Bedroom                  # its covers, presence sensor and naps
  close: {sunset: 0}
  open: {on_wake: true, not_before: "07:00", not_before_weekend: "09:00", latest: "10:30"}
  hold_while: [input_boolean.do_not_disturb]
  hot_above: 24
  outdoor_temperature: sensor.outdoor_temperature
```

- **Evening**: at sunset (± offset), at a time or when it gets dark (from noon on), whichever comes first — never before `close.not_before`.
- **Morning**: at sunrise (± offset) or at a time, whichever comes first — not before `not_before` (weekdays) / `not_before_weekend`.
- **Wake-up** (`on_wake`, for bedrooms): opens when the room's presence turns off or a `wake` entity turns on, at `latest` otherwise.
- **Held** while a `hold_while` entity is on or the room has its nap; kept closed all day on a hot morning (`hot_above`).
- **Per cover**: its own pause switch (`switch.<rule>_routine_<cover>`), an optional `auto` entity it follows, its own positions (set with `set_cover_position` when the cover supports it). A cover moved by hand (not by House Rules or Smart Comfort) is left alone until the next evening or morning.
- **Smart Comfort** (2.5.0): a cover its solar protection holds closed is not opened in the morning, and is opened once Smart Comfort lets it go; a cover it was shading at closing time is closed again once it puts it back — the evening wins, once (opened by hand afterwards, it stays). Read from Smart Comfort's room sensors; `smart_comfort: false` ignores it.
- Nothing is caught up the day a rule is added; after a pause or a restart, a missed event is run if still in time (opening until `latest`, noon by default; closing the same evening).
- **Test** on the panel runs the next event now (conditions aside); **Cancel** stops an opening that waits.

| Option | Default | Description |
|---|---|---|
| `room` / `covers` | — | A room (its covers, presence, light level, naps) and/or covers: entity ids or `{entity_id, auto, close_position, open_position}`; one is required |
| `close` | at sunset | `sunset` (offset: `"00:15:00"`, `"-00:30:00"` or minutes), `at` (from 12:00), `dark_below` + `illuminance` (default: the room's), `not_before` (from 12:00), `position` (`0`) |
| `open` | at sunrise | `sunrise` (offset), `at`, `not_before`, `not_before_weekend`, `position` (`100`), `on_wake`, `presence`, `wake`, `latest`. `close` or `open` is required |
| `hold_while` | `[]` | Entities holding the opening while on |
| `hot_above` / `outdoor_temperature` | none | °C above which covers stay closed, and the sensor or `weather` entity to read |
| `not_during_naps` | `true` | No opening during the room's nap |
| `smart_comfort` | `true` | Follow Smart Comfort's solar protection |

#### `button_press` — physical buttons

Runs actions on each press of a physical button — single, double, long press, as the device names them. One rule per button.

```yaml
- id: living_button
  type: button_press
  button: event.living_button      # an event entity (Hue, Shelly, Zigbee2MQTT, Matter…)
  presses:
    single_push:
      toggle: light.living_room
    double_push:
      scene: scene.movie
    long_push:
      ack: true                    # stop the alerts running now
```

- **The button**: an `event` entity (its `event_type` is the press; the panel lists the presses it sends, from its `event_types`), or any entity whose state is the press (a Zigbee2MQTT `action` sensor). For a remote without entity (ZHA, deCONZ), listen to a bus `event` instead: its `event_data` must match, and the press is its `press_field`.
- **Press names** are the device's own (`single_push` / `double_push` / `long_push` on Shelly, `single` / `double` / `hold` on Zigbee2MQTT, `remote_button_double_press` on ZHA, `1002` on deCONZ…). A press the rule doesn't list does nothing.
- **A press** runs, in this order: `toggle` / `turn_on` / `turn_off`, `scene`, `script`, `actions` (Home Assistant actions, with `press`, `button`, `rule` and `event_data` — the bus event's data or the event entity's attributes — as variables; pressed again while they still run, they start over), then House Rules' own actions: `ack` ends the alerts (all of them, or these rules'), `pause` pauses rules for `for` (a press while they are paused resumes them), `nap` starts / ends the nap of a room whose nap is an `input_boolean` or a `switch` (a `schedule` helper or a time slot can't be switched: the press is logged as failed).
- A press is **your own action**: the rules treat what it switches like a hand switch (a light turned on by a button is turned off by `presence_light` once the room is empty).
- An entity just added, restored at start-up or back from unavailable is not a press.
- Global conditions and `conditions` apply: a press while the rule is paused is logged as skipped. **Test** runs the first press.

| Option | Default | Description |
|---|---|---|
| `button` | — | The button's `event` entity, or an entity whose state is the press |
| `event` / `event_data` / `press_field` | — / `{}` / `command` | Or a bus event (`zha_event`, `deconz_event`…), the data it must carry, and the field holding the press. `button` or `event` is required |
| `presses` | required | Press name → actions: `toggle` / `turn_on` / `turn_off` (entities), `scene`, `script`, `actions` (Home Assistant actions), `ack` (`true` or rule ids), `pause` (rule ids) + `for` (`01:00:00`, only with `pause`), `nap` (a room) |

#### `standby_cut` — plugs left in standby

Turns a plug off once it draws less than `below` watts for `for` (a TV, a games console, a hi-fi left in standby). Only the plugs it turned off are turned back on — at `turn_on_at` and / or when someone comes home (`on_arrival`) — and turned on by hand, a plug is no longer the rule's. A plug that a `keep_on` rule keeps on is left alone. While a plug is under the threshold, the Activity tab and the timers card show its countdown: **+15 min** pushes it back, **Turn off** cuts the plug now.

```yaml
- id: tv_standby
  type: standby_cut
  plugs:
    - entity_id: switch.tv_plug
      power: sensor.tv_plug_power
    - entity_id: switch.console_plug
      power: sensor.console_plug_power
      below: 15
  for: "00:20:00"
  turn_on_at: "07:00"
  on_arrival: true
```

| Option | Default | Description |
|---|---|---|
| `plugs` | required | `entity_id` (the plug) and `power` (its power sensor, W), optionally its own `below` |
| `below` | `5` | Watts under which a plug is in standby (a sensor in kW is converted) |
| `for` | `00:15:00` | How long in standby before it is turned off |
| `turn_on_at` | none | Time of day the plugs it turned off are turned back on |
| `on_arrival` | `false` | Turn them back on when someone comes home |

The energy a plug drew in standby counts as saved until it is back on (at most 24 h per cut) — see [Statistics](#statistics).

#### `load_shedding` — too much power at once

Above `max_power` for `shed_after`, the next load of the list is turned off (and the next one `shed_after` later, while it is still too much); once the house draws less than `restore_below` for `restore_after`, the last load cut is turned back on, then the one before. While `during` matches (a red Tempo day, a peak tariff…), every load is shed. A load already off is left alone and never turned on; one turned back on by someone else is no longer the rule's (while `during` matches, it is left on until `during` ends, as are the loads restored by **Cancel** or **Fix it**). A load that fails to turn off is left alone for a minute while the next one is cut; one that fails to turn back on stays cut and is tried again a minute later. `keep_on` doesn't turn a shed load back on. The start of a shedding is notified, with a button that restores everything.

```yaml
- id: load_shedding
  type: load_shedding
  power_entity: sensor.linky_apparent_power   # W, kW or VA
  max_power: 6000
  restore_below: 4500
  loads: [switch.water_heater, climate.office, switch.dryer]   # cut in this order
  during:
    entity_id: sensor.tempo_today
    states: [red, Rouge]
```

| Option | Default | Description |
|---|---|---|
| `power_entity` | required | The whole house's power (W; kW and kVA are converted) |
| `max_power` | required | Above this, loads are cut |
| `restore_below` | 80 % of `max_power` | Under this, loads come back |
| `loads` | required | Entities to turn off, in order (anything `homeassistant.turn_off` handles: switches, climates, water heaters…); or, for an appliance that can wait, a mapping `entity_id`, `mode: pause`, `pause` and `resume` (see below) |
| `consumers` | the loads' power sensors | Power sensors of the biggest consumers, for the margin's breakdown (the power card's stacked bar); by default the power sensor of each load's device |
| `shed_after` | `00:00:10` | How long above `max_power` before each cut |
| `restore_after` | `00:05:00` | How long under `restore_below` before each restore |
| `during` | none | `entity_id` and `states`: every load is shed while the entity is in one of them |
| `message` | the loads cut | Notification text |

**Cancel** (or the notification's button) restores every load now. Switched off, deleted or renamed, the rule gives back the loads it cut.

**Appliances put in pause.** A dryer or a dishwasher that can pause is better paused than cut: with `mode: pause`, the rule runs its `pause` action instead of turning it off, and its `resume` action instead of turning it back on — the appliance carries on where it stopped. `pause` and `resume` are each a `button` or `input_button` (pressed), a `script` (run), or a `select` / `input_select` with the `option` to pick. `entity_id` is the appliance entity the rule watches: it is paused only while it is not `off`. The card shows it as « Paused at … · resumes by itself », the journal as paused.

```yaml
- id: power_margin
  type: load_shedding
  power_entity: sensor.linky_apparent_power
  max_power: 9000
  loads:
    - switch.water_heater
    - entity_id: sensor.tumble_dryer_state
      mode: pause
      pause: button.tumble_dryer_pause
      resume: button.tumble_dryer_start
    - entity_id: sensor.dishwasher_state
      mode: pause
      pause: {entity_id: select.dishwasher_programme_control, option: pause}
      resume: {entity_id: select.dishwasher_programme_control, option: resume}
```

**The margin.** With `max_power`, the rule shows what is left before the limit (`margin`, in the power sensor's unit: VA for an apparent power, else W) as its own sensor, `sensor.<rule>_power_margin`, and counts the loads shed now in `sensor.<rule>_loads_shed`. It keeps today's figures (reset at local midnight, kept over a restart): the loads shed, the **trips avoided** (a shedding that brought the house back under `max_power`), the peak, the power every 5 minutes and the journal of what was shed and given back. The [power card](#cards) and the panel's **Load shedding** tab show them.

Attributes: `power`, `max_power`, `restore_below`, `unit`, `margin`, `consumers` (`entity_id`, `name`, `power`, biggest first), `shed`, `shed_info` (per load shed: `at`, `power` it drew), `today` (`shed`, `avoided`, `peak`, `peak_at`, `points`, `events`).

**Solar surplus.** With `surplus_entity` and `surplus_loads`, the rule also does the opposite: once the house sends enough to the grid to cover the next load's `power` (plus `surplus_margin`) for its `for`, that load is turned on; while the house draws from the grid (more than `surplus_margin`) for `surplus_off_after`, the last one turned on goes off — never before its `min_on`. Only the loads it turned on are turned off; one turned off by hand is no longer its own. A rule may do both, or only one (shedding needs `power_entity`, `max_power` and `loads`).

```yaml
- id: solar_surplus
  type: load_shedding
  surplus_entity: sensor.grid_power   # < 0 when sending to the grid
  surplus_negative: true
  surplus_loads:
    - {entity_id: switch.water_heater, power: 1200, min_on: "00:30:00"}
    - {entity_id: switch.pool_pump, power: 750}
```

| Option | Default | Description |
|---|---|---|
| `surplus_entity` | — | The power sent to the grid (W, kW), or the grid's power with `surplus_negative` |
| `surplus_negative` | `false` | `surplus_entity` is the grid's power: below 0 is a surplus |
| `surplus_loads` | — | In order: `entity_id`, `power` (W, required), `for` (`00:05:00`: surplus that long first), `min_on` (`00:10:00`) |
| `surplus_margin` | `200` | W kept in hand both ways |
| `surplus_off_after` | `00:05:00` | How long drawing from the grid before the last load goes off |

Attributes: `surplus` (W now), `surplus_on` (the loads it turned on), `surplus_kwh` (energy they used, an estimate from their `power`).

#### `grid_dimming` — when the grid operator asks for less

In Germany (§ 14a EnWG), the grid operator may ask heat pumps, wallboxes, batteries and air conditioners to draw less for a while, through a signal at the meter. While the signal of a group is on, the rule watches the group's power: as soon as it is above `limit`, the group is told to draw less, and told again (after 20 s, 40 s, 100 s, then every 5 minutes) until it does. A group already under its limit is left alone. When the signal ends, the group is given back, never before: a signal that cannot be read any more changes nothing. An appliance that is unavailable, or takes more than 30 seconds to answer, is tried again (at once when it is back) and never holds the other groups.

```yaml
- id: grid_dimming
  type: grid_dimming
  groups:
    - name: Heat pump
      signal: binary_sensor.heat_pump_signal
      power: sensor.heat_pump_power
      command: switch.heat_pump_dimming   # turned on to dim
      limit: 4800
    - name: Wallbox
      signal: binary_sensor.wallbox_signal
      power: sensor.wallbox_power
      command: number.wallbox_power_limit   # set to the limit, then back
```

| Option | Default | Description |
|---|---|---|
| `groups` | required | The groups held under a limit, each with the options below |
| `signal` | — | The signal shared by the groups that have none of their own |
| `signal_state` | `on` | The state of the signal while the grid operator asks for less |
| `comply_within` | `00:01:00` | Above its limit for this long, a group is late: it is notified, and its signal is marked **Late** in the proof |
| `max_duration` | none | Give the group back after this long even if the signal lasts. Only for a preventive control, the one limited to 2 hours a day: any other lasts as long as the operator needs |
| `notify_signals` | `false` | Also notify when a signal starts and ends |
| `message` | the power and the limit | Notification text of a group above its limit |

| Option of a group | Default | Description |
|---|---|---|
| `name` | required | Its name, different for each group (the proof is kept under it) |
| `power` | required | The power of the group (W, or kW converted) |
| `command` | required | What dims it: a `switch` or an `input_boolean`, turned on while dimmed; or a `number` or an `input_number`, set to the limit, then back to the value it had, or to its highest one when it did not tell it (left alone if someone changed it meanwhile, by more than one step) |
| `signal` | the rule's `signal` | The grid operator's signal for this group |
| `limit` | `4200` | The most it may draw, in W. 4.2 kW is the least the German rules leave to a device; a heat pump over 11 kW gets 40 % of its rated power, and several devices behind one energy manager follow a formula: ask your installer |
| `invert` | `false` | The switch is turned **off** to dim (an appliance cut altogether); `keep_on` doesn't turn it back on |
| `value` | the limit in the unit of the number (W or kW) | What the number is set to instead (`6` for a wallbox set in amperes) |

**Cancel** gives every group back now, until the next signal. Switched off, deleted or renamed, the rule gives back the groups it holds. The [global conditions](#global-conditions), a pause or the master switch keep it from telling anything: better leave `respect` empty on this rule.

**The proof.** The operator may ask to see that its signals were followed, two years back. Each signal is kept for two years with the highest power of the group in each minute, from 5 minutes before to 5 minutes after, a minute without a measure left empty. The panel's **Load shedding** tab exports it as CSV, one line per minute, for a year, or for all of them as a zip with a file for each (administrators only). It is a file of its own, `.storage/house_rules_dimming`: it stays when the rule is deleted, and even when House Rules is removed; it is part of Home Assistant's backups. The rule records what Home Assistant saw; whether it is enough for your grid operator is theirs to say. A signal is **Complied** when the group went under its limit in time and stayed there, **Late** when it was above for `comply_within`, **Given back** when the rule was cancelled, stopped or reached `max_duration` before the end, **Above the limit** when the signal was over before the group obeyed, and **Not measured** when more than a tenth of its minutes (and more than two) have no measure, or nobody saw it end. A rule in `dry_run` keeps no proof.

Attributes: `groups` (`name`, `signal`, `since`, `state`, `power`, `limit`, `command`, `power_entity`, `ends`, `again_at`), `signals_from`, `signals` (the last 40: `name`, `start`, `end`, `before`, `limit`, `under_after`, `status`), `proof` (`signals`, `complied`, `late`, `released`, `above`, `unknown`, `years`). The state of a group: `idle`, `under`, `above`, `late`, `dimmed`, `released`, `unmeasured`, `unknown`. The [Load Shedding Card](https://github.com/juju35/ha-load-shedding-card) shows the rule on a dashboard.

#### `doorbell` — someone at the door

When the doorbell rings: the players that are playing are paused (and resumed after `resume_after`, if still paused), the lights flash for `flash_for` — the rule's `lights` and the lights of its `rooms` where someone is —, a chime plays and a notification goes out with the camera's picture. Quiet hours (when respected) keep the light and the sound off; `cooldown` ignores a second ring right after the first.

```yaml
- id: doorbell
  type: doorbell
  trigger:
    entity_id: event.doorbell        # or binary_sensor.doorbell
  pause: [media_player.living_room]
  resume_after: "00:02:00"
  rooms: [Living room, Office]
  camera: camera.front_door
  message: Someone at the door
```

| Option | Default | Description |
|---|---|---|
| `trigger` | required | The doorbell: an `event` entity (each event is a ring) or an entity going from `from` (`off`) to `to` (`on`) |
| `pause` / `resume_after` | `[]` / none | Players paused on a ring, and resumed this long after |
| `lights` / `rooms` | `[]` / `[]` | Lights flashed, and rooms whose lights flash when someone is in them (room `presence`) |
| `color` / `flash_for` | `[0, 120, 255]` / `00:00:10` | Flash colour and length |
| `chime` / `media` / `script` / `volume` | none | Sound, as for `sensor_chime` (`chime` needs `media` or `script`) |
| `camera` | none | Its picture goes with the notification |
| `message` | the doorbell's name | Notification text |
| `cooldown` | `00:00:30` | Rings ignored after a ring |

#### `cold_guard` — fridge and freezer

Alerts when the temperature stays above `above` for `for`, or the door stays open for `door_for`: lights, sound, notification (critical for the temperature), then the `escalation` steps, as for `sensor_flash` — their `after` counts from the alert. The alert ends once the temperature is back under `above - hysteresis` and the door is closed; acknowledged, it stays quiet until then.

```yaml
- id: freezer
  type: cold_guard
  temperature: sensor.freezer_temperature
  above: -12
  for: "00:15:00"
  door: binary_sensor.freezer_door
  door_for: "00:02:00"
  lights: [light.kitchen]
  escalation:
    - after: "00:30:00"
      notify: critical
      message: "Freezer still at {{ temperature }}°"
```

| Option | Default | Description |
|---|---|---|
| `temperature` / `above` | none | The temperature sensor, and the limit (°) — `temperature` or `door` is required |
| `for` / `hysteresis` | `00:10:00` / `1` | How long above before alerting; how far under `above` it must come back |
| `door` / `door_for` | none / `00:02:00` | The door sensor, and how long open before alerting |
| `lights` / `color` | `[]` / `[0, 120, 255]` | Lights flashed |
| `chime` / `media` | none | Sound played (with `media`) |
| `message` | what is wrong | Notification text (template: `reason`, `temperature`) |
| `critical` | `true` | Critical notification for the temperature (never for the door) |
| `escalation` | `[]` | Steps, as for `sensor_flash` |

#### `presence_sim` — as if someone were home

While the vacation mode is on (or nobody is home, `when: away`), within the `windows`, the lights replay what they did `days_back` days before, from the recorder's history, shifted by up to `jitter` — the same shift all day, a new one each day. With `mode: learned`, they follow the habits of this weekday instead: the 5-minute slots each light was on in at least half of the last `weeks` same weekdays, each period moved by up to `jitter` and made longer or shorter by up to `duration_jitter` %, drawn anew each evening. Without history, each light gets a random period in each window. Lights lit by the simulation go off when it stops, and only those.

```yaml
- id: away_lights
  type: presence_sim
  lights: [light.living_room, light.kitchen, light.bedroom]
  windows:
    - {start: "18:00", end: "23:30"}
```

| Option | Default | Description |
|---|---|---|
| `lights` | required | Lights to replay |
| `when` | `vacation` | `vacation` (vacation mode on) or `away` (every person away) |
| `windows` | `17:00`–`23:30` | Time windows of the simulation |
| `days_back` | `7` | Which day is replayed |
| `jitter` | `00:15:00` | Random shift, up to this, either way |
| `mode` | `replay` | `replay` (one day replayed) or `learned` (the weekday's habits) |
| `weeks` | `4` | `learned`: how many past same weekdays are read (1–8) |
| `duration_jitter` | `25` | `learned`: each period longer or shorter by up to this % |

**Test** writes today's plan to the journal; the `plan` attribute lists it per light (`periods`: in seconds since midnight), and `failing` the lights that should be on now and did not light.

**What really happens.** Each light is checked every minute within its periods. One that does not answer is asked again after 1, 2, 5, then every 10 minutes; one that is unreachable is lit as soon as it is back. The journal says it once (`sim_failed`), and **Retry** asks at once (a user needs the control of the light). A light turned off by hand is left alone until its next period. Before each light, the rule checks that it still has to run: once someone is home (`when: away`), no other light comes on, and those it lit go off at the next check. The simulation only turns off what it turned on: a light already on, or turned on again by you or an automation, stays on, even if it was unavailable in between. One that comes on by itself within 15 s of being asked, with no user or automation behind the change, counts as lit by the rule, even if the call failed: a device may answer late. The Activity tab and the [presence simulation card](#cards) show the evening room by room and what last night missed; the last seven evenings are kept. The room is the one of House Rules the light belongs to, else its Home Assistant area.

#### `departure_check` — leaving home

Once everyone has left (the `people`, or every person) for `delay`, checks the `watch` list: what was left on, open or unlocked is notified, with a **Fix it** button that turns it off, closes it or locks it (`auto_fix`: at once, without asking). Sensors (a window) are listed but can't be put right. Someone coming home ends it.

```yaml
- id: leaving_home
  type: departure_check
  watch:
    - switch.iron
    - light.living_room
    - binary_sensor.kitchen_window
    - lock.front_door
    - cover.garage_door
  delay: "00:02:00"
```

| Option | Default | Description |
|---|---|---|
| `people` | every person | Whose departure counts |
| `watch` | required | What should be off, closed or locked (locks: `unlocked`; covers: `open`; climates and water heaters: not `off`; players: on / playing / paused; others: `on`) |
| `fix` | every watched entity that can be | What **Fix it** puts right |
| `auto_fix` | `false` | Put right at once |
| `delay` | `00:02:00` | How long everyone must be gone |
| `message` | what was left on | Notification text (template: `left`, `fixed`) |
| `critical` | `false` | Critical notification |

### YAML both ways

- **Panel → file**: only the saved rule's block is rewritten (found by `id`, in the file it comes from), comments kept, `!secret` values left as they are unless changed. The previous file is kept as `house_rules.yaml.bak`, the new one written atomically.
- **File → panel**: changes are picked up within 5 seconds (or with `house_rules.reload`); only the changed rules restart, the others keep their timers and alerts.
- **Conflict**: a save over a file changed meanwhile is refused and both versions are shown.
- **YAML tab**: **Check** reads the edited document without saving — what is wrong in it (path and message, the line of a YAML error) or what it changes (`settings.notify`, `rooms.Kitchen.light`, `rules.<id>.<option>`, old → new, a `!secret` shown as `<hidden>`); **Apply** is offered once the text checked is valid, asks first, then writes the file (a `.bak` copy kept) or, without `house_rules.yaml`, the integration's storage — where `!secret` and `!include` are refused (they need the file). Each error comes with its line; a click on it puts the editor there. Comments or order alone are applied too, without restarting a rule. **Import** puts a file in the editor and checks it; nothing is applied before **Apply**.
- **Invalid file**: the last valid configuration keeps running, a repair points to the line and editing in the panel is paused until the file is fixed; an invalid rule alone is skipped (repair listing it).
- Runtime state (timers, attempts, snoozes, journal) is never written to the YAML.

### Global conditions

| Condition | The rule is paused when | |
|---|---|---|
| `quiet_hours` | inside `settings.quiet_hours` | Notifications only (no light, no sound) |
| `away` | every `person` is away | Does nothing |
| `alarm` | `settings.alarm` is armed | Does nothing |
| `vacation` | `switch.house_rules_vacation_mode` is on | Does nothing |
| `nap` | a room has its nap | Does nothing |
| `calendar` | an event of `settings.calendar` is running (matching `calendar_match`) | Does nothing |

The rule's state shows why it is paused.

### Notification buttons

Alert notifications carry buttons on the Companion app: **Acknowledge** and **Snooze 15 min** (acknowledge, then pause the rule) on `sensor_flash` and `cold_guard`; **Acknowledge** on `leak_guard` (stops the flashing; the appliances stay cut while it is wet), `cycle_done` (no more reminders) and `grid_dimming` (the group goes on being told); **Fix it** and **Acknowledge** on `departure_check` (the check runs when the house becomes empty, not when someone already away moves between zones); **Fix it** (restore every load) on `load_shedding`. Their titles follow Home Assistant's language. A button works only while its alert is still on (a late tap does nothing, and **Fix it** of `departure_check` does nothing once someone is home); **Acknowledge** is anyone's, while **Snooze** and **Fix it** need the phone's Companion app to be signed in with an administrator, as on the panel — a refused tap is journaled as `skipped`. `settings.notify_actions: false` removes them everywhere, a rule's `notify_actions: false` from that rule.

The buttons send `house_rules:<ack|snooze|fix>:<rule id>` as the `mobile_app_notification_action` event's `action`: an automation can react to them too.

### Statistics

Each rule counts what it did (journal entries that are actions — not tests, skips or dry runs), shown on its row in the Rules tab and as the `actions` and `energy_saved` attributes of its state sensor. `standby_cut` and `auto_off` (with `power_entity`) also count the energy a plug would have drawn: what it drew when cut, until it is back on, at most 24 h per cut — an estimate (`auto_off` reads its one `power_entity` for all its targets: each target cut keeps only the drop its own cut made, so no watt counts twice). `sensor.house_rules_energy_saved` (kWh, total increasing) adds it all up and can go on the Energy dashboard; the Journal tab shows both totals.

### Notify Hub

With no `notify` target set, notifications go to [Notify Hub](https://github.com/juju35/ha-notify-hub) when it is installed. Sent to `notify.notify_hub` (by default or by name), a notification carries the hub's keys: `source: house_rules`, `topic`: the rule's name, `priority`: `critical` for critical notifications, `alert` otherwise — the hub routes it by its own rules.

When an alert is over — the trigger of a `sensor_flash` back to normal (the lock locked again), a `cold_guard` cold again, a `leak_guard` dry — or acknowledged, its notification is taken back: off the phones (Companion app), or resolved in Notify Hub (`notify_hub.resolve` by tag, Notify Hub 1.4.0 or later; an older hub is left alone), which then stops its reminders. It is taken back where it was sent, even if the quiet hours started or ended meanwhile, and also when the rule is edited, disabled or removed during its alert (not when Home Assistant stops: the rule alerts again at the next start if it still has to).


### Assist

House Rules answers four intents. Home Assistant matches sentences of `config/custom_sentences/<language>/` to them: **Settings → Assist → Add the Assist sentences** in the panel writes `house_rules.yaml` there for English and the language of Home Assistant (en, fr, de, es, it, nl) and has Assist read them again — edit them freely, the button only writes them again when pressed. For another language, write the file yourself on this model. The answers are in the language of Home Assistant; `name` is any part of a rule's name.

```yaml
# config/custom_sentences/en/house_rules.yaml
language: en
intents:
  HouseRulesCycleStatus:
    data:
      - sentences:
          - "is the {name} (done|finished)"
          - "when will the {name} be (done|finished)"
  HouseRulesPause:
    data:
      - sentences:
          - "pause [the] {name} [for {minutes} minutes]"
  HouseRulesResume:
    data:
      - sentences:
          - "resume [the] {name}"
  HouseRulesWhy:
    data:
      - sentences:
          - "why (is|does) [the] {name} (not working|do nothing)"
lists:
  name:
    wildcard: true
  minutes:
    range:
      from: 1
      to: 1440
```

| Intent | Slots | Answer |
|---|---|---|
| `HouseRulesCycleStatus` | `name` (optional with one `cycle_done` rule) | Minutes left and estimated end, done (and whether the door was opened), or not running |
| `HouseRulesPause` | `name`, `minutes` (60) | Pauses the rule, says until when |
| `HouseRulesResume` | `name` | Resumes it (ends a step back too) |
| `HouseRulesWhy` | `name` | Why it does nothing: master switch, paused, stepping back (and after which entity), a condition — or its state |

### Import

**Settings → Import → Analyze** proposes rules from:

- the labels `Rallumer Prise` / `keep on` (→ `keep_on`) and `Extinction automatique` / `auto off` (→ `auto_off`, durations from the `duree_*` labels);
- automations of `automations.yaml` that look like a light alert, lights following the vacuum, a vacuum guard, an appliance resume, a lock after the door closed or a chime — with the rooms found in them;
- the presence lights of [Smart Comfort](https://github.com/juju35/ha-smart-comfort): one `presence_light` per room, with its lights, sensors and naps. Remove `presence:` from Smart Comfort afterwards so only one acts.

| Smart Comfort (`rooms[].presence`) | House Rules |
|---|---|
| `sensors`, `lux` | room `presence`, `illuminance` |
| `lights` | rule `lights` (default: the room's) |
| `max_lux` | `dark_below` |
| `on_after` (seconds), `off_after` (minutes) | `on_after`, `off_delay` |
| `transition`, `not_during_naps` | the same |
| `slots` (`off_after` in minutes, `during_naps`) | `slots` (`off_delay`, `during_naps`) |
| `rooms[].naps` | `rooms.<room>.naps` |

Smart Comfort follows the brightness of the moment (adaptive lighting); House Rules uses the slot or rule `brightness`, else the light's own.

Pick what to import: rules are added, rooms merged, and imported automations **turned off, never deleted**.

### Cards

The presence simulation card has the house as its header; the others share an illustrated header: up to four objects (plug, lamp, robot, lock, bell, appliance, drop…; the new rule types join their family: standby and shedding the plug, the simulation the lamp, the departure check the lock, the doorbell the bell, the cold guard the appliance), the most urgent first, coloured and animated by state. Night look with a dark theme, or forced with `illustration_theme`.

The round button at the top right of the header opens the panel on the tab of the card: **Activity**, **Journal** for the activity card, **Load shedding** for the power margin card (administrators, like the panel).

Every card takes `animations` (`true` by default): `false` stops everything that moves in that card, its animations and its transitions, as the reduced motion setting of the system does for all of them.

| Card | Shows | Options |
|---|---|---|
| `custom:house-rules-card` | Alert banners (**Acknowledge**), then a tile per rule type | `title`, `illustration_theme` (`auto`/`day`/`night`), `types` (YAML only) |
| `custom:house-rules-mini-card` | The overview folded to its header; the corner button unfolds it | Same (both) |
| `custom:house-rules-timers-card` | A ring per running timer, with **+15** and turn off | `title` |
| `custom:house-rules-activity-card` | Latest runs, with filters | `title`, `limit` (`8`) |
| `custom:house-rules-power-card` | The margin before `max_power` of a `load_shedding` rule, a stacked bar of the biggest consumers, the loads shed now in priority order, **Resume everything** (Cancel, administrators) and **Priorities** (the Rules tab) | `title`, `rule` (a rule id; the first `load_shedding` rule with `max_power`) |
| `custom:house-rules-simulation-card` | A `presence_sim` rule: the house at dusk or by night, its windows lit as the lights really are (up to four rooms: those to check, then the lit ones, first), each room's evening on a time line, **Retry** on a light that did not light, last night and its **History** | `title`, `rule` (a rule id; the one running, else the first `presence_sim` rule), `illustration_theme` (`auto`/`day`/`night`) |

```yaml
type: custom:house-rules-mini-card
---
type: custom:house-rules-activity-card
limit: 6
---
type: custom:house-rules-power-card
rule: load_shedding
---
type: custom:house-rules-simulation-card
rule: away_lights
```

### Entities

One device per rule, plus the House Rules device:

| Entity | Description |
|---|---|
| `switch.<rule>_enabled` | Rule on/off (writes `enabled`) |
| `sensor.<rule>_state` | `disabled`, `snoozed`, `backoff`, `idle`, `armed`, `active`, `alert`, `waiting`, `failed` — attributes: `rule_id`, `rule_type`, `detail`, `blocked_by` (a condition, or `master`), `snoozed_until`, `last_run`, `dry_run`, `actions`, `energy_saved` and the type's own |
| `button.<rule>_test` | Runs the rule's action once |
| `sensor.<rule>_power_margin` | `load_shedding` with `max_power`: what is left before it (W or VA; below 0 over the limit) — attributes: `max_power`, `power` |
| `sensor.<rule>_loads_shed` | `load_shedding` with `max_power`: loads shed now — attributes: `loads`, `shed_today`, `trips_avoided_today`, `peak_today` |
| `switch.house_rules_all_rules` | Master switch: off, no rule acts and the running alerts end; a leak's appliances stay cut (kept over a restart) |
| `switch.house_rules_vacation_mode` | Vacation mode |
| `sensor.house_rules_active_alerts` | Rules in alert (`house_rules_alerts` attribute: which) |
| `sensor.house_rules_running_timers` | Running timers (`timers` attribute) |
| `sensor.house_rules_energy_saved` | Energy the rules kept from being used, kWh (estimate; `actions` attribute: actions in all) |
| `button.house_rules_acknowledge_alerts` | Ends every alert |

### Actions

| Action | Fields | Description |
|---|---|---|
| `house_rules.trigger` | `rule` | Run rules once (Test). Administrators and automations only, like `snooze`, `cancel`, `reload` and `export_yaml` |
| `house_rules.snooze` | `rule`, `minutes` | Pause rules (0: resume, and end a step back) |
| `house_rules.cancel` | `rule` | Stop what a rule is doing, or forget its failures |
| `house_rules.acknowledge` | `rule` (optional) | End alerts (all without `rule`) |
| `house_rules.extend_timer` | `entity_id`, `minutes` (15) | Move timer ends (negative: sooner) |
| `house_rules.reload` | — | Reload `house_rules.yaml`; returns the reloaded rules |
| `house_rules.export_yaml` | — | Return the configuration as YAML |
| `house_rules.clean_rooms` | `vacuum`, `rooms` (all with an `area`), `skip_closed` (`true`), `skip_naps` (`true`) | Send the robot to clean rooms through Home Assistant's `vacuum.clean_area` (their `area`; map the vacuum's segments to areas first), leaving out a room whose `door` is closed or that has its nap — each one left out fires `house_rules_vacuum_room` (`skipped`, with its `reason`) and goes in the journal. Returns `cleaned` and `skipped` |

### Events

`house_rules_vacuum_room` when the robot comes into or leaves a room ([`vacuum_follow`](#vacuum_follow--lights-follow-the-vacuum)), or a room is left out of `house_rules.clean_rooms` (`skipped`, `reason`: `door closed`, `nap`, `no area`, `unknown`).

`house_rules_fired` on every run, with `rule`, `type`, `name`, `action` (`turned_on`, `turned_off`, `alert`, `escalation`, `cleared`, `chime`, `resumed`, `recovered`, `done`, `light_on`, `light_off`, `returned`, `locked`, `leak`, `cut`, `cut_failed`, `pressed`, `standby_off`, `shed`, `restored`, `rang`, `left_on`, `fixed`, `sim_on`, `sim_off`, `sim_failed`, `would_call`, `notify_ack`, `skipped` (the reason in `detail`), `snoozed`, `pause_end`, `backoff`, `master_off`, `master_on`, `room_entered`, `room_left`, `before_end`, `progress`, `maintenance`, `surplus_on`, `surplus_off`…), `detail` and `result` (`ok`, `skipped`, `active`, `failed`, `dry`).

### Diagnostics

**Settings → Devices & services → House Rules → Download diagnostics**: configuration, rule states, conditions, light claims and latest runs (notification targets and texts, presence sensors, the people of departure checks and the running calendar event redacted).

## How it works

- Rules react to state changes (no polling, apart from a 15-second tick for timers).
- Every action is logged in the journal (14 days, 300 entries) and fired as a `house_rules_fired` event.
- A light turned on by a rule is *claimed*: it goes off only when no rule claims it any more, and never if it was on before. Flashing alerts snapshot the lights and restore them.
- All times follow Home Assistant's time zone.

## Development

The frontend is written as ES modules in `src/house-rules-cards/` and `src/house-rules-panel/` and assembled by `scripts/build-frontend.mjs` into `custom_components/house_rules/frontend/` (not committed: build before running Home Assistant, the tests or the screenshots). Modules share one scope once assembled, so top-level names must stay unique; a new module is listed in its `index.js`.

```bash
npm install --no-save --no-package-lock acorn@8.19.0 && node scripts/build-frontend.mjs
pip install -r requirements_test.txt && pytest
node --test tests/js/*.test.mjs   # cards and panel tests
```

### Releasing

1. Bump the version in `custom_components/house_rules/manifest.json`, `HOUSE_RULES_PANEL_VERSION` (`src/house-rules-panel/constants.js`) and `HR_VERSION` (`src/house-rules-cards/core.js`)
2. Add a `## <version>` section at the top of [CHANGELOG.md](https://github.com/juju35/ha-house-rules/blob/main/CHANGELOG.md)
3. Merge to `main`, then run the **Release** workflow by hand (`gh workflow run release.yml`): it creates the tag and the GitHub release from the changelog

## Translations

The integration follows the language of Home Assistant. Currently supported:

| Language | Code |
|---|---|
| English | `en` |
| Français | `fr` |
| Deutsch | `de` |
| Español | `es` |
| Italiano | `it` |
| Nederlands | `nl` |
| Português | `pt`, `pt-BR` |
| Polski | `pl` |
| Српски | `sr` |
| Srpski (latinica) | `sr-Latn` |
| Română | `ro` |
| Dansk | `da` |
| Svenska | `sv` |
| Български | `bg` |
| Русский | `ru` |
| Українська | `uk` |
| Magyar | `hu` |
| Slovenčina | `sk` |
| Čeština | `cs` |
| Slovenščina | `sl` |
| Latviešu | `lv` |
| Ελληνικά | `el` |

The integration (config flow, entities, actions, repairs), the panel and the cards are translated in every language above. Corrections and new languages are welcome!

## License

[MIT](https://github.com/juju35/ha-house-rules/blob/main/LICENSE)

## Support

If you find this project useful, you can support its development:

<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
