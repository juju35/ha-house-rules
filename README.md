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

<p align="center"><a href="https://juju35.github.io/ha-house-rules/"><img src="https://img.shields.io/badge/User%20manual-Start%20here-4f46e5?style=for-the-badge&logo=bookstack&logoColor=white" alt="User manual — start here" height="36"></a></p>

> [!TIP]
> **New to House Rules?** The **[user manual](https://juju35.github.io/ha-house-rules/)** takes you from installation to your first rule in ten minutes, with ready-to-use recipes (keep a plug on, turn the kettle off, flash a light on an open door, lights following the vacuum…). This README is the full reference.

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

And around the rules:

- **One switch, one state sensor and one test button per rule**
- **YAML both ways**: edit in the panel or in the file, the other side follows ([details](#yaml-both-ways))
- **Global conditions** a rule can respect: quiet hours, nobody home, alarm armed, vacation, nap
- **Lights shared fairly**: a light goes off only when no rule needs it any more, and never if it was already on before
- **Repairs** when a rule gives up or the YAML is invalid (the last valid configuration keeps running)
- **Import** of your existing automations and of Smart Comfort's presence lights
- **Sidebar panel** with a count badge, and 4 cards: overview, mini, timers, activity

## Screenshots

### Panel

| Activity tab: alerts in progress, timers, presence lights and every rule at a glance | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-activity.png" alt="Activity tab: alerts in progress, timers and every rule at a glance" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-activity-dark.png" alt="Activity tab: alerts in progress, timers and every rule at a glance, dark mode" width="700"> |

| Rules tab: rules by type, test, snooze, enable | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rules.png" alt="Rules tab: rules by type, test, snooze, enable" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rules-dark.png" alt="Rules tab: rules by type, test, snooze, enable, dark mode" width="700"> |

| Editing a rule as YAML from the Rules tab | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rule-edit.png" alt="Editing a rule as YAML from the Rules tab" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rule-edit-dark.png" alt="Editing a rule as YAML from the Rules tab, dark mode" width="700"> |

| Rooms tab: a folding card per room, its sections and the rules that use it | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rooms.png" alt="Rooms tab: a folding card per room, its sections and the rules that use it" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-rooms-dark.png" alt="Rooms tab: a folding card per room, its sections and the rules that use it, dark mode" width="700"> |

| Journal tab: what the rules did, by day | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-journal.png" alt="Journal tab: what the rules did, by day" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-journal-dark.png" alt="Journal tab: what the rules did, by day, dark mode" width="700"> |

| YAML tab: the whole house_rules.yaml, editable | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-yaml.png" alt="YAML tab: the whole house_rules.yaml, editable" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-yaml-dark.png" alt="YAML tab: the whole house_rules.yaml, editable, dark mode" width="700"> |

| Settings tab: configuration source, global conditions and import | Dark mode |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-settings.png" alt="Settings tab: configuration source, global conditions and import" width="700"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/panel-settings-dark.png" alt="Settings tab: configuration source, global conditions and import, dark mode" width="700"> |

### Cards

| Light | Dark |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card.png" alt="house-rules-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-dark.png" alt="house-rules-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini.png" alt="house-rules-mini-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-dark.png" alt="house-rules-mini-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-full.png" alt="house-rules-mini-card, expanded" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-mini-full-dark.png" alt="house-rules-mini-card, expanded, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-timers.png" alt="house-rules-timers-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-timers-dark.png" alt="house-rules-timers-card, dark mode" width="368"> |
| <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-activity.png" alt="house-rules-activity-card" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/card-activity-dark.png" alt="house-rules-activity-card, dark mode" width="368"> |

### Illustrated header

The header shows one object per configured family of rules (plugs, lights, robot vacuum, lock, chime, appliances, leak, covers), coloured by the worst state of its rules. Each state is animated:

| State | Light | Dark |
|---|---|---|
| Leak alert: the drop blinks. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-leak.gif" alt="Header, leak" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-leak-dark.gif" alt="Header, leak, dark mode" width="368"> |
| Lock alert: the lock blinks. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-lock.gif" alt="Header, lock" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-lock-dark.gif" alt="Header, lock, dark mode" width="368"> |
| A lamp lit by a rule glows. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-light.gif" alt="Header, light" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-light-dark.gif" alt="Header, light, dark mode" width="368"> |
| The robot vacuum rolls while it is cleaning. | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-vacuum.gif" alt="Header, vacuum" width="368"> | <img src="https://raw.githubusercontent.com/juju35/ha-house-rules/main/screenshots/header-vacuum-dark.gif" alt="Header, vacuum, dark mode" width="368"> |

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
| Activity | Follow alerts (acknowledge, snooze), running timers and lit rooms (**+15 min**, turn off), every rule's state and the latest runs |
| Rules | Browse rules by type, enable them, **Test** them, edit one as YAML |
| Rooms | Describe each room (lights, openings, presence, light level, covers, naps); **Discover** fills them from your Home Assistant areas |
| Journal | Search what the rules did, day by day |
| YAML | Edit the whole `house_rules.yaml` (read-only copy when the configuration is stored by the integration) |
| Settings | Configuration source, global conditions, notification target, import |

Editing is for administrators. **+15 min** and **turn off** on a timer or a lit room are open to every user.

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
| `notify` | none | Default notification target (`notify.family` or `family`) |
| `quiet_notify` | none | Target during quiet hours |
| `alarm` | none | `alarm_control_panel` used by the `alarm` condition |
| `repairs` | `true` | Create a repair when a rule gives up |

#### Rooms

Rooms are used by `presence_light`, `vacuum_follow`, `vacuum_guard` and `cover_schedule`. Their names must match what the vacuum's current-room sensor reports (or use `aliases`).

| Option | Description |
|---|---|
| `light` / `lights` | The room's light(s) — two rooms may share one |
| `opening` | Door/window `binary_sensor`(s) |
| `climate` | Air conditioner: while it runs, `vacuum_guard` lets the robot clean with the window open |
| `presence` | Presence/occupancy `binary_sensor`(s): someone is there while one is on |
| `illuminance` | Light level sensor (for `dark_below`) |
| `covers` | Shutters, blinds and curtains (**Discover** adds the area's shutters, blinds, curtains, shades and windows, not its garage doors, gates or awnings) |
| `naps` | Nap slots (`start`, `end`, optional `days`) and/or on/off entities (a nap while one is on) |
| `area` | The Home Assistant area, used by **Discover** |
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
| `respect` | `[]` | [Global conditions](#global-conditions) to respect: `quiet_hours`, `away`, `alarm`, `vacation`, `nap` |
| `conditions` | none | Home Assistant conditions, as in an automation: the rule acts only while they all hold |
| `notify` / `quiet_notify` | from `settings` | Notification targets of this rule |
| `message` | per type | Notification text; may be a template (`{{ rule }}`, `{{ detail }}` and the type's variables) |
| `image` / `icon` / `url` | none / none / the panel | Notification picture (`/local/…`, sent as `image` for Android and `attachment` for iOS), icon (`mdi:…`, Android), page opened on tap |
| `data` | none | Extra notification data, merged as is (e.g. `push: {sound: {volume: 0}}`) |

Template variables: `sensor_flash` → `entity`, `level`; `leak_guard` → `sensors`; `vacuum_guard` → `room`, `openings`; `appliance_resume` → `entity`, `progress`, `attempt`.

### Rule types

`entity_id` and `label` (every entity carrying a label, now and later) can be used together wherever entities are targeted.

#### `keep_on` — keep entities on

Turns the entities back on `delay` after they go off. After `max_attempts` within `window`, the rule gives up on that entity (state `failed`, repair); **Cancel** makes it try again, and an entity that stays on for a minute leaves the failures by itself (the repair names the entities still given up on, and goes with the last one). An entity cut by `leak_guard` stays off.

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

Turns the entities off `duration` after they were turned on. Timers survive restarts; turned back on, an entity starts a new timer; **+15 min** pushes the end back.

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

Plays a sound when the sensor turns on (from `off`, so a sensor coming back online doesn't ring), within `windows`. A slow or unresponsive speaker never blocks the rule.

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

#### `cycle_done` — end of a cycle

Detects the end of a cycle by power (above `start_above`, then below `done_below` for `done_for`) or by state, notifies, and with `door` + `reminder`, reminds until the door is opened.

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
| `message` / `critical` | rule name / `false` | Notification |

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

#### `vacuum_guard` — back to base when the room is open

Sends the robot back to its base, with a critical notification, when it is in a room whose window or door is open — unless the room's air conditioner is running.

| Option | Default | Description |
|---|---|---|
| `vacuum` / `room_sensor` | required | The robot and its current-room sensor |
| `message` | room · openings | Notification text |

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
| `transition` | none | Fade, in seconds |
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

- **The button**: an `event` entity (its `event_type` is the press; the panel's editor lists the presses it sends, from its `event_types`), or any entity whose state is the press (a Zigbee2MQTT `action` sensor). For a remote without entity (ZHA, deCONZ), listen to a bus `event` instead: its `event_data` must match, and the press is its `press_field`.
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

### YAML both ways

- **Panel → file**: only the saved rule's block is rewritten (found by `id`, in the file it comes from), comments kept, `!secret` values left as they are unless changed. The previous file is kept as `house_rules.yaml.bak`, the new one written atomically.
- **File → panel**: changes are picked up within 5 seconds (or with `house_rules.reload`); only the changed rules restart, the others keep their timers and alerts.
- **Conflict**: a save over a file changed meanwhile is refused and both versions are shown.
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

The rule's state shows why it is paused.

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

All cards share the illustrated header: up to four objects (plug, lamp, robot, lock, bell, appliance, drop…), the most urgent first, coloured and animated by state. Night look with a dark theme, or forced with `illustration_theme`.

| Card | Shows | Options |
|---|---|---|
| `custom:house-rules-card` | Alert banners (**Acknowledge**), then a tile per rule type | `title`, `illustration_theme` (`auto`/`day`/`night`), `types` (YAML only) |
| `custom:house-rules-mini-card` | The overview folded to its header; the corner button unfolds it | Same (both) |
| `custom:house-rules-timers-card` | A ring per running timer, with **+15** and turn off | `title` |
| `custom:house-rules-activity-card` | Latest runs, with filters | `title`, `limit` (`8`) |

```yaml
type: custom:house-rules-mini-card
---
type: custom:house-rules-activity-card
limit: 6
```

### Entities

One device per rule, plus the House Rules device:

| Entity | Description |
|---|---|
| `switch.<rule>_enabled` | Rule on/off (writes `enabled`) |
| `sensor.<rule>_state` | `disabled`, `snoozed`, `idle`, `armed`, `active`, `alert`, `waiting`, `failed` — attributes: `rule_id`, `rule_type`, `detail`, `blocked_by`, `snoozed_until`, `last_run` and the type's own |
| `button.<rule>_test` | Runs the rule's action once |
| `switch.house_rules_vacation_mode` | Vacation mode |
| `sensor.house_rules_active_alerts` | Rules in alert (`house_rules_alerts` attribute: which) |
| `sensor.house_rules_running_timers` | Running timers (`timers` attribute) |
| `button.house_rules_acknowledge_alerts` | Ends every alert |

### Actions

| Action | Fields | Description |
|---|---|---|
| `house_rules.trigger` | `rule` | Run rules once (Test) |
| `house_rules.snooze` | `rule`, `minutes` | Pause rules (0: resume) |
| `house_rules.cancel` | `rule` | Stop what a rule is doing, or forget its failures |
| `house_rules.acknowledge` | `rule` (optional) | End alerts (all without `rule`) |
| `house_rules.extend_timer` | `entity_id`, `minutes` (15) | Move timer ends (negative: sooner) |
| `house_rules.reload` | — | Reload `house_rules.yaml`; returns the reloaded rules |
| `house_rules.export_yaml` | — | Return the configuration as YAML |

### Events

`house_rules_fired` on every run, with `rule`, `type`, `name`, `action` (`turned_on`, `turned_off`, `alert`, `escalation`, `cleared`, `chime`, `resumed`, `recovered`, `done`, `light_on`, `light_off`, `returned`, `locked`, `leak`, `pressed`…), `detail` and `result` (`ok`, `skipped`, `active`, `failed`).

### Diagnostics

**Settings → Devices & services → House Rules → Download diagnostics**: configuration, rule states, conditions, light claims and latest runs (notification targets redacted).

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
3. Merge a `feat` or `fix` pull request: the **Release** workflow creates the tag and the GitHub release from the changelog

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
