// What the rule wizard and the rule sheet ask, type by type. Per field: `f` its key in the rule (dotted when nested),
// `k` its kind of control, `l` its label, `def` the schema's default (left out of the rule when chosen; durations in
// seconds). `need`: the keys a rule cannot do without (one of each list); `with`: a key that calls for another; `start`:
// what a new rule starts from; `say`: the fields named in the rule's sentence (`ws.<type>`).
// JSON, read by tests/test_wizard.py too: each field is checked against the schema.
export const HRP_WIZARD = {
  "keep_on": {
    "devices": [
      {"f": "entity_id", "k": "entities", "l": "rm_devices", "domain": ["switch", "light", "fan", "input_boolean", "humidifier", "media_player", "climate"]}
    ],
    "settings": [
      {"f": "delay", "k": "dur", "l": "wf_wait", "def": 10},
      {"f": "max_attempts", "k": "num", "l": "wf_attempts", "def": 3, "min": 1, "max": 20}
    ],
    "more": [
      {"f": "manual_backoff", "k": "dur", "l": "ed_backoff"},
      {"f": "respect", "k": "respect", "l": "wf_respect"},
      {"f": "notify", "k": "text", "l": "wf_notify"}
    ],
    "need": [["entity_id", "label"]],
    "say": {"what": "entity_id", "after": "delay"}
  },
  "auto_off": {
    "devices": [
      {"f": "entity_id", "k": "entities", "l": "rm_devices", "domain": ["switch", "light", "fan", "input_boolean", "humidifier", "media_player", "climate"]}
    ],
    "settings": [
      {"f": "duration", "k": "dur", "l": "wf_off_after", "presets": [300, 900, 1800, 3600, 7200]}
    ],
    "more": [
      {"f": "expired_on_restart", "k": "choice", "l": "ed_restart", "options": ["turn_off", "restart"], "texts": ["ed_restart_turn_off", "ed_restart_restart"], "def": "turn_off"},
      {"f": "manual_backoff", "k": "dur", "l": "ed_backoff"},
      {"f": "power_entity", "k": "entity", "l": "wf_power", "domain": ["sensor"], "cls": ["power"]},
      {"f": "power_above", "k": "num", "l": "wf_power_above", "unit": "W", "min": 0},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["entity_id", "label"], ["duration", "label"]],
    "start": {"duration": "00:05:00"},
    "say": {"what": "entity_id", "after": "duration"}
  },
  "standby_cut": {
    "devices": [
      {"f": "plugs", "k": "plugs", "l": "wf_plugs"}
    ],
    "settings": [
      {"f": "below", "k": "num", "l": "wf_standby_below", "def": 5, "unit": "W", "min": 0},
      {"f": "for", "k": "dur", "l": "wf_for", "def": 900, "presets": [300, 900, 1800, 3600]},
      {"f": "turn_on_at", "k": "time", "l": "wf_on_at"},
      {"f": "on_arrival", "k": "bool", "l": "wf_on_arrival", "def": false}
    ],
    "more": [
      {"f": "manual_backoff", "k": "dur", "l": "ed_backoff"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["plugs"]],
    "say": {"what": "plugs", "below": "below", "after": "for"}
  },
  "load_shedding": {
    "devices": [
      {"f": "power_entity", "k": "entity", "l": "wf_house_power", "domain": ["sensor"], "cls": ["power", "apparent_power"]},
      {"f": "loads", "k": "entities", "l": "wf_loads", "domain": ["switch", "light", "fan", "input_boolean", "humidifier", "media_player", "climate", "water_heater"]}
    ],
    "settings": [
      {"f": "max_power", "k": "num", "l": "wf_limit", "unit": "W", "min": 1},
      {"f": "shed_after", "k": "dur", "l": "wf_off_after", "def": 10},
      {"f": "restore_after", "k": "dur", "l": "wf_restore_after", "def": 300}
    ],
    "more": [
      {"f": "message", "k": "text", "l": "wf_message"},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["power_entity", "surplus_entity"], ["loads", "surplus_loads"], ["max_power", "surplus_entity"]],
    "say": {"limit": "max_power", "what": "loads"}
  },
  "grid_dimming": {
    "devices": [
      {"f": "groups", "k": "groups", "l": "wf_gd_groups"},
      {"f": "signal", "k": "entity", "l": "wf_gd_shared", "domain": ["binary_sensor", "input_boolean", "switch", "sensor"]}
    ],
    "settings": [
      {"f": "comply_within", "k": "dur", "l": "wf_comply", "def": 60},
      {"f": "notify_signals", "k": "bool", "l": "wf_notify_signals", "def": false}
    ],
    "more": [
      {"f": "max_duration", "k": "dur", "l": "wf_max_for"},
      {"f": "signal_state", "k": "text", "l": "wf_state", "def": "on"},
      {"f": "message", "k": "text", "l": "wf_message"},
      {"f": "notify", "k": "text", "l": "wf_notify"}
    ],
    "need": [["groups"]],
    "say": {"what": "groups"}
  },
  "sensor_flash": {
    "devices": [
      {"f": "trigger.entity_id", "k": "entity", "l": "wf_sensor", "domain": ["binary_sensor", "input_boolean"]},
      {"f": "lights", "k": "entities", "l": "rm_lights", "domain": ["light"]}
    ],
    "settings": [
      {"f": "trigger.for", "k": "dur", "l": "wf_for"},
      {"f": "color", "k": "color", "l": "wf_color", "def": [255, 0, 0]},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "trigger.to", "k": "text", "l": "wf_state", "def": "on"},
      {"f": "critical", "k": "bool", "l": "wf_critical", "def": false},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["trigger.entity_id"], ["lights"]],
    "say": {"what": "trigger.entity_id", "lights": "lights"}
  },
  "sensor_chime": {
    "devices": [
      {"f": "trigger.entity_id", "k": "entity", "l": "wf_sensor", "domain": ["binary_sensor", "input_boolean"]},
      {"f": "media_player", "k": "entity", "l": "wf_speaker", "domain": ["media_player"]}
    ],
    "settings": [
      {"f": "media", "k": "text", "l": "wf_sound"},
      {"f": "volume", "k": "pct", "l": "wf_volume"},
      {"f": "windows", "k": "windows", "l": "wf_windows"}
    ],
    "more": [
      {"f": "trigger.to", "k": "text", "l": "wf_state", "def": "on"},
      {"f": "trigger.for", "k": "dur", "l": "wf_for"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["trigger.entity_id"], ["media_player"], ["media", "script"]],
    "say": {"what": "trigger.entity_id", "where": "media_player"}
  },
  "doorbell": {
    "devices": [
      {"f": "trigger.entity_id", "k": "entity", "l": "wf_bell", "domain": ["event", "binary_sensor"]},
      {"f": "camera", "k": "entity", "l": "wf_camera", "domain": ["camera"]},
      {"f": "lights", "k": "entities", "l": "rm_lights", "domain": ["light"]},
      {"f": "pause", "k": "entities", "l": "wf_pause", "domain": ["media_player"]}
    ],
    "settings": [
      {"f": "message", "k": "text", "l": "wf_message"},
      {"f": "flash_for", "k": "dur", "l": "wf_flash_for", "def": 10},
      {"f": "color", "k": "color", "l": "wf_color", "def": [0, 120, 255]}
    ],
    "more": [
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["trigger.entity_id"]],
    "say": {"what": "trigger.entity_id"}
  },
  "appliance_resume": {
    "devices": [
      {"f": "switch", "k": "entity", "l": "wf_appliance", "domain": ["switch"]},
      {"f": "progress", "k": "entity", "l": "wf_progress", "domain": ["sensor"]}
    ],
    "settings": [
      {"f": "delay", "k": "dur", "l": "wf_wait", "def": 5},
      {"f": "max_attempts", "k": "num", "l": "wf_attempts", "def": 2, "min": 1, "max": 10},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["switch"]],
    "say": {"what": "switch", "after": "delay"}
  },
  "cycle_done": {
    "devices": [
      {"f": "power_entity", "k": "entity", "l": "wf_power", "domain": ["sensor"], "cls": ["power"]},
      {"f": "door", "k": "entity", "l": "wf_door", "domain": ["binary_sensor"]}
    ],
    "settings": [
      {"f": "done_below", "k": "num", "l": "wf_done_below", "def": 3, "unit": "W", "min": 0},
      {"f": "done_for", "k": "dur", "l": "wf_for", "def": 180},
      {"f": "reminder", "k": "dur", "l": "wf_remind"},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "start_above", "k": "num", "l": "wf_started_above", "def": 10, "unit": "W", "min": 0},
      {"f": "notify_before", "k": "dur", "l": "wf_before_end"},
      {"f": "critical", "k": "bool", "l": "wf_critical", "def": false},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["power_entity", "state_entity"]],
    "say": {"what": "power_entity", "below": "done_below", "after": "done_for"}
  },
  "cold_guard": {
    "devices": [
      {"f": "temperature", "k": "entity", "l": "wf_temperature", "domain": ["sensor"], "cls": ["temperature"]},
      {"f": "door", "k": "entity", "l": "wf_door", "domain": ["binary_sensor"]},
      {"f": "lights", "k": "entities", "l": "rm_lights", "domain": ["light"]}
    ],
    "settings": [
      {"f": "above", "k": "num", "l": "wf_too_warm", "unit": "°", "step": 0.5},
      {"f": "for", "k": "dur", "l": "wf_for", "def": 600},
      {"f": "door_for", "k": "dur", "l": "wf_door_open", "def": 120},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "critical", "k": "bool", "l": "wf_critical", "def": true},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["temperature", "door"]],
    "start": {"above": -12},
    "say": {"what": "temperature|door", "after": "for"},
    "with": {"temperature": "above"}
  },
  "vacuum_follow": {
    "devices": [
      {"f": "vacuum", "k": "entity", "l": "wg_robot", "domain": ["vacuum"]},
      {"f": "room_sensor", "k": "entity", "l": "wf_robot_room", "domain": ["sensor"]}
    ],
    "settings": [
      {"f": "transition", "k": "num", "l": "wf_fade", "def": 10, "unit": "s", "min": 0, "max": 300},
      {"f": "dark_below", "k": "num", "l": "wf_dark", "unit": "lx", "min": 0},
      {"f": "off_at_dock", "k": "bool", "l": "wf_dock_off", "def": true}
    ],
    "more": [
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["vacuum"], ["room_sensor"]],
    "say": {"what": "vacuum"}
  },
  "vacuum_guard": {
    "devices": [
      {"f": "vacuum", "k": "entity", "l": "wg_robot", "domain": ["vacuum"]},
      {"f": "room_sensor", "k": "entity", "l": "wf_robot_room", "domain": ["sensor"]}
    ],
    "settings": [
      {"f": "during_naps", "k": "bool", "l": "wf_guard_naps", "def": false},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["vacuum"], ["room_sensor"]],
    "say": {"what": "vacuum"}
  },
  "presence_light": {
    "devices": [
      {"f": "room", "k": "room", "l": "room"}
    ],
    "settings": [
      {"f": "dark_below", "k": "num", "l": "wf_dark", "unit": "lx", "min": 0},
      {"f": "on_after", "k": "dur", "l": "wf_on_after", "def": 0},
      {"f": "off_delay", "k": "dur", "l": "wf_empty_for", "def": 30},
      {"f": "brightness", "k": "num", "l": "wf_brightness", "unit": "%", "min": 1, "max": 100}
    ],
    "more": [
      {"f": "windows", "k": "windows", "l": "wf_windows"},
      {"f": "manual_backoff", "k": "dur", "l": "ed_backoff"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["room"]],
    "say": {"what": "room", "after": "off_delay"}
  },
  "presence_sim": {
    "devices": [
      {"f": "when", "k": "choice", "l": "wf_when", "options": ["vacation", "away"], "texts": ["wo_vacation", "wo_away"], "helps": ["wo_vacation_help", "wo_away_help"], "def": "vacation"},
      {"f": "lights", "k": "entities", "l": "rm_lights", "domain": ["light"], "rooms": "lights"}
    ],
    "settings": [
      {"f": "mode", "k": "choice", "l": "wf_mode", "options": ["learned", "replay"], "texts": ["wo_learned", "wo_replay"], "helps": ["wo_learned_help", "wo_replay_help"], "def": "replay"},
      {"f": "windows", "k": "windows", "l": "wf_windows"},
      {"f": "jitter", "k": "dur", "l": "wf_shift", "def": 900, "presets": [0, 300, 900, 1800]}
    ],
    "more": [
      {"f": "duration_jitter", "k": "num", "l": "wf_length", "def": 25, "unit": "%", "min": 0, "max": 90},
      {"f": "manual_backoff", "k": "dur", "l": "ed_backoff"}
    ],
    "need": [["lights"]],
    "start": {"mode": "learned", "windows": [{"start": "18:00", "end": "23:30"}]},
    "say": {"when": "when", "hours": "windows", "what": "lights", "mode": "mode"}
  },
  "lock_guard": {
    "devices": [
      {"f": "lock", "k": "entity", "l": "wf_lock", "domain": ["lock"]},
      {"f": "door", "k": "entity", "l": "wf_door", "domain": ["binary_sensor"]}
    ],
    "settings": [
      {"f": "lock_after", "k": "dur", "l": "wf_lock_after", "def": 30}
    ],
    "more": [
      {"f": "alarm", "k": "entity", "l": "alarm", "domain": ["alarm_control_panel"]},
      {"f": "disarm_on_unlock", "k": "bool", "l": "wf_disarm", "def": false},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["lock"]],
    "say": {"what": "lock", "after": "lock_after"}
  },
  "departure_check": {
    "devices": [
      {"f": "watch", "k": "entities", "l": "wf_watch", "domain": ["switch", "light", "fan", "input_boolean", "humidifier", "media_player", "climate", "lock", "cover", "binary_sensor", "water_heater", "vacuum"]},
      {"f": "people", "k": "entities", "l": "wf_people", "domain": ["person"]}
    ],
    "settings": [
      {"f": "delay", "k": "dur", "l": "wf_gone_for", "def": 120},
      {"f": "auto_fix", "k": "bool", "l": "wf_fix", "def": false},
      {"f": "message", "k": "text", "l": "wf_message"}
    ],
    "more": [
      {"f": "critical", "k": "bool", "l": "wf_critical", "def": false},
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["watch"]],
    "say": {"after": "delay", "what": "watch"}
  },
  "leak_guard": {
    "devices": [
      {"f": "sensors", "k": "entities", "l": "wf_leak", "domain": ["binary_sensor"], "cls": ["moisture"]},
      {"f": "cut", "k": "entities", "l": "wf_cut", "domain": ["switch", "valve"]},
      {"f": "lights", "k": "entities", "l": "rm_lights", "domain": ["light"]}
    ],
    "settings": [
      {"f": "message", "k": "text", "l": "wf_message"},
      {"f": "critical", "k": "bool", "l": "wf_critical", "def": true}
    ],
    "more": [
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["sensors"]],
    "say": {"what": "sensors"}
  },
  "cover_schedule": {
    "devices": [
      {"f": "room", "k": "room", "l": "room"},
      {"f": "covers", "k": "entities", "l": "rm_covers", "domain": ["cover"], "rooms": "covers"}
    ],
    "settings": [
      {"f": "close.sunset", "k": "offset", "l": "wf_sunset"},
      {"f": "close.at", "k": "time", "l": "wf_close_at", "min": "12:00"},
      {"f": "open.sunrise", "k": "offset", "l": "wf_sunrise"},
      {"f": "open.at", "k": "time", "l": "wf_open_at"},
      {"f": "open.not_before", "k": "time", "l": "wf_open_from"}
    ],
    "more": [
      {"f": "close.not_before", "k": "time", "l": "wf_close_from", "min": "12:00"},
      {"f": "open.not_before_weekend", "k": "time", "l": "wf_open_weekend"},
      {"f": "hot_above", "k": "num", "l": "wf_hot", "unit": "°"},
      {"f": "outdoor_temperature", "k": "entity", "l": "wf_outdoor", "domain": ["sensor"], "cls": ["temperature"]},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["covers", "room"], ["close.sunset", "close.at", "close.dark_below", "open.sunrise", "open.at", "open.on_wake"]],
    "start": {"close": {"sunset": 15}, "open": {"sunrise": 10}},
    "say": {"what": "covers|room"},
    "with": {"hot_above": "outdoor_temperature"}
  },
  "button_press": {
    "devices": [
      {"f": "button", "k": "entity", "l": "button_entity", "domain": ["event"]}
    ],
    "settings": [
      {"f": "presses", "k": "presses", "l": "wf_presses"}
    ],
    "more": [
      {"f": "notify", "k": "text", "l": "wf_notify"},
      {"f": "respect", "k": "respect", "l": "wf_respect"}
    ],
    "need": [["button", "event"], ["presses"]],
    "say": {"what": "button"}
  }
};

// The needs of the first step, by family.
export const HRP_NEEDS = [
  ["wg_away", ["presence_sim", "departure_check"]],
  ["wg_plugs", ["auto_off", "standby_cut", "keep_on", "cycle_done", "appliance_resume", "load_shedding", "grid_dimming"]],
  ["wg_lights", ["presence_light", "cover_schedule", "button_press"]],
  ["wg_alerts", ["leak_guard", "cold_guard", "lock_guard", "sensor_flash", "sensor_chime", "doorbell"]],
  ["wg_robot", ["vacuum_follow", "vacuum_guard"]],
];
