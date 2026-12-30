# House Rules — Agent Context

## Purpose
Home Assistant custom integration replacing reflex automations (plugs kept on / timed off, light alerts, lights
following the vacuum, appliance resume, chimes, end of cycle, leak guard, presence lights, lock guard, physical buttons,
standby cut, load shedding, grid dimming, doorbell, cold guard, presence simulation, departure check) with rules
that keep their state, share global conditions, arbitrate the lights and log what they do.

## Architecture

```
custom_components/house_rules/
├── __init__.py      # actions (trigger, snooze, cancel, acknowledge, extend_timer, reload, export_yaml), entry setup
├── const.py         # domain, rule types, states, conditions, defaults
├── schema.py        # voluptuous: one schema per rule type (TYPE_SCHEMAS), ROOM, SETTINGS, validate_config
├── yamlsource.py    # pure file code: house_rules.yaml round-trip with ruamel (comments kept), ids generated,
│                    #   !secret / !include / !include_dir_merge_list, atomic write + .bak, ConflictError on hash change
├── source.py        # ConfigSource: YAML file when it exists (a broken file keeps the last good config), else Store
├── manager.py       # HouseRules: applies a raw config (validate, restart only changed rules), watches the file
│                    #   (WATCH_INTERVAL), conditions (quiet/away/alarm/vacation), LightArbiter, journal, notify, Store
├── rules/           # one class per type (base.Rule: gates, listeners, snooze, status, test/cancel)
│   ├── plugs.py     #   keep_on, auto_off (label durations duree_*)
│   ├── alerts.py    #   sensor_flash (Flasher, escalation), sensor_chime (play), leak_guard (blocks appliances)
│   ├── appliances.py#   appliance_resume (progress -> unavailable < 100 %), cycle_done
│   ├── rooms.py     #   vacuum_follow, vacuum_guard, presence_light (rooms table)
│   ├── security.py  #   lock_guard
│   ├── covers.py    #   cover_schedule (sun/time/darkness, wake-up, holds, per-cover switches, Smart Comfort)
│   ├── buttons.py   #   button_press (event entity / action sensor / bus event -> shortcuts, HA actions, ack/pause/nap)
│   ├── energy.py    #   standby_cut (power under a threshold), load_shedding (cut / restore in order, `during`)
│   ├── dimming.py   #   grid_dimming (§ 14a EnWG: groups told while above their limit, given back with the signal)
│   ├── guards.py    #   cold_guard (temperature / door, escalation), doorbell (pause, flash, chime, camera)
│   ├── house.py     #   departure_check (left on when everyone left, fix), presence_sim (recorder history replay)
│   └── evening.py   #   what presence_sim really did: a record per period, the last seven evenings
├── proof.py         # the signals of grid_dimming and the power of each minute, two years, own Store (never removed), CSV / zip
├── importer.py      # proposals from labels and automations.yaml (heuristics)
├── websocket.py     # house_rules/subscribe (any user; config for admins), action, timer, simulation/retry, proof/export, rule/save|delete|yaml,
│                    #   section/save, yaml/enable, reload, import/analyze|apply, vacation
├── panel.py         # static path, panel "house-rules" (admin), icon set + badge modules, cards as resources
├── entity.py / switch.py / sensor.py / button.py  # per-rule entities added/removed with the rules (SIGNAL_RULES)
├── frontend/house-rules-cards.js   # 6 cards + shared helpers (window.__houseRulesShared) the panel reuses
├── frontend/house-rules-panel.js   # panel: loads the cards module first, then draws its own content
├── frontend/house-rules-icons.js   # icon set house-rules:emblem
└── frontend/house-rules-badge.js   # sidebar badge: alerts (red) else timers (accent)
```

## Rules
- The raw configuration (as written) is what is saved; validation gives `cfg` (timedeltas, defaults). A rule restarts
  only when its raw dict changed (or the rooms table changed, for `depends_on_rooms` rules).
- Times use `dt_util.utcnow().timestamp()` (frozen in tests), never `time.time()`.
- Delayed actions: `Rule.later(seconds, async_fn)` with a coroutine function or `functools.partial` of one (a lambda
  would run as an executor job).
- Lights: rules that turn lights on go through `manager.arbiter.claim/release`; the flasher snapshots and restores.
- Runtime state (timers, attempts, snoozes, phases, journal, vacation, statistics) lives in Store `house_rules`, never
  in the YAML.
- Dry run (`dry_run: true`): `Rule._scope` sets the `DRY_RUN` context variable around the rule's listeners, timers
  and entry points (`track`, `every`, `later`, `at`, `listen`, test/cancel/acknowledge/fix); `manager.call` then logs
  `would_call` instead of calling. Register listeners through those helpers, never `async_track_*` directly.
- `every` never runs an action twice at once (a run still waiting skips the next); `later` drops its handle once
  fired. Both expect a coroutine function (or a partial of one) or a `@callback`.
- Notification buttons: a rule's `notify_buttons` (`ack`, `snooze`, `fix`) become Companion actions
  `house_rules:<kind>:<rule>`, handled by the manager's `mobile_app_notification_action` listener (`async_fix`).
- Statistics: `Rule.log` counts actions; `saving_start` / `saving_end` estimate the kWh a cut plug did not use
  (capped at SAVING_CAP), summed in `manager.totals` (`sensor.house_rules_energy_saved`).
