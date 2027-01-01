"""Validation of the configuration: the same shape in house_rules.yaml, in storage and in the panel."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.helpers import config_validation as cv

from .const import (
    APPLIANCE_RESUME,
    AUTO_OFF,
    BUTTON_PRESS,
    COLD_GUARD,
    CONDITIONS,
    COVER_SCHEDULE,
    CYCLE_DONE,
    DEPARTURE_CHECK,
    DOORBELL,
    GRID_DIMMING,
    KEEP_ON,
    LEAK_GUARD,
    LOAD_SHEDDING,
    LOCK_GUARD,
    PRESENCE_LIGHT,
    PRESENCE_SIM,
    RULE_TYPES,
    SENSOR_CHIME,
    SENSOR_FLASH,
    STANDBY_CUT,
    VACUUM_FOLLOW,
    VACUUM_GUARD,
    WEEKDAYS,
)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
ENTITIES = vol.All(cv.ensure_list, [cv.entity_id])
DURATION = vol.All(cv.time_period, cv.positive_timedelta)
TIME = cv.time
RGB = vol.All(vol.ExactSequence((cv.byte, cv.byte, cv.byte)), vol.Coerce(list))
RESPECT = vol.All(cv.ensure_list, [vol.In(CONDITIONS)])
WINDOW = vol.Schema({vol.Required("start"): TIME, vol.Required("end"): TIME})
PERCENT = vol.All(vol.Coerce(int), vol.Range(min=1, max=100))
DELAY = vol.All(cv.time_period, vol.Range(min=timedelta(0)))
# A nap of a room: start, end and optionally the days (every day when none) - or an on/off entity (a `schedule`
# helper shared with other integrations, an input_boolean for an unplanned nap...): a nap while it is on.
NAP_SLOT = vol.Schema(
    {
        vol.Required("start"): TIME,
        vol.Required("end"): TIME,
        vol.Optional("days"): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)]),
    }
)
NAP = vol.Any(cv.entity_id, NAP_SLOT)


def _slot_when(value: dict[str, Any]) -> dict[str, Any]:
    """A slot has its hours, or applies during the naps of the house (`during_naps`)."""
    if not value.get("during_naps") and not ("start" in value and "end" in value):
        raise vol.Invalid("a slot needs start and end, or during_naps: true")
    return value


# A time slot of presence lights - or `during_naps: true`, while a room of the house has its nap: some lights (all
# when none) kept off, or turned on at a brightness / colour, with their own delay before off. The first slot that
# applies to a light decides.
SLOT = vol.All(
    vol.Schema(
        {
            vol.Optional("start"): TIME,
            vol.Optional("end"): TIME,
            vol.Optional("during_naps", default=False): cv.boolean,
            vol.Optional("days"): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)]),
            vol.Optional("lights"): ENTITIES,
            vol.Optional("off", default=False): cv.boolean,
            vol.Optional("brightness"): PERCENT,
            vol.Optional("color"): RGB,
            vol.Optional("off_delay"): DURATION,
        }
    ),
    _slot_when,
)


POSITION = vol.All(vol.Coerce(int), vol.Range(min=0, max=100))
# An offset from sunset / sunrise: "00:15:00", "-00:30:00", or minutes.
OFFSET = vol.Any(vol.All(vol.Coerce(int), lambda m: timedelta(minutes=m)), cv.time_period)


def _cover_item(value: Any) -> dict[str, Any]:
    """A cover of a routine: its entity id, or a mapping with its own `auto` entity and positions."""
    if isinstance(value, str):
        value = {"entity_id": value}
    return COVER_ITEM(value)


COVER_ITEM = vol.Schema(
    {
        vol.Required("entity_id"): vol.All(cv.entity_id, cv.entity_domain("cover")),
        # An on/off entity of the user (an "auto" input_boolean): the routine moves the cover only while it is on.
        vol.Optional("auto"): cv.entity_id,
        vol.Optional("close_position"): POSITION,
        vol.Optional("open_position"): POSITION,
    }
)


def _evening(value: Any) -> Any:
    """A closing time is an evening one: one after midnight would end the day before the morning opening."""
    value = TIME(value)
    if value.hour < 12:
        raise vol.Invalid("an evening time: from 12:00 to 23:59")
    return value


# Evening: at sunset (with an offset), at a time or when it gets dark, whichever comes first; never before not_before.
COVER_CLOSE = vol.Schema(
    {
        vol.Optional("sunset"): OFFSET,
        vol.Optional("at"): _evening,
        vol.Optional("dark_below"): vol.Coerce(float),
        vol.Optional("illuminance"): cv.entity_id,
        vol.Optional("not_before"): _evening,
        vol.Optional("position", default=0): POSITION,
    }
)

# Morning: at sunrise (with an offset) or at a time, whichever comes first, not before a time on weekdays / weekends;
# or on wake-up (the room's presence turns off, a wake entity turns on), at `latest` otherwise.
COVER_OPEN = vol.Schema(
    {
        vol.Optional("sunrise"): OFFSET,
        vol.Optional("at"): TIME,
        vol.Optional("not_before"): TIME,
        vol.Optional("not_before_weekend"): TIME,
        vol.Optional("on_wake", default=False): cv.boolean,
        vol.Optional("presence"): ENTITIES,
        vol.Optional("wake"): ENTITIES,
        vol.Optional("latest"): TIME,
        vol.Optional("position", default=100): POSITION,
    }
)


def _cover_schedule(data: dict[str, Any]) -> dict[str, Any]:
    if "close" not in data and "open" not in data:
        raise vol.Invalid("close or open is required")
    if not data.get("covers") and not data.get("room"):
        raise vol.Invalid("covers or room is required")
    if data.get("hot_above") is not None and not data.get("outdoor_temperature"):
        raise vol.Invalid("hot_above needs outdoor_temperature")
    return data


def rule_id(value: Any) -> str:
    value = cv.string(value)
    if not ID_RE.match(value):
        raise vol.Invalid("id: lower case letters, digits and _ only (max 64)")
    return value


def _targets(data: dict[str, Any]) -> dict[str, Any]:
    """A rule acting on entities takes entity_id and/or label."""
    if not data.get("entity_id") and not data.get("label"):
        raise vol.Invalid("entity_id or label is required")
    return data


TRIGGER = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("to", default="on"): cv.string,
        vol.Optional("from"): cv.string,
        vol.Optional("for"): DURATION,
    }
)

ESCALATION_STEP = vol.Schema(
    {
        vol.Required("after"): DURATION,
        vol.Optional("chime"): cv.entity_id,
        vol.Optional("media"): cv.string,
        vol.Optional("notify"): vol.In(("normal", "critical")),
        vol.Optional("message"): cv.string,
    }
)

COMMON = {
    vol.Required("id"): rule_id,
    vol.Required("type"): vol.In(RULE_TYPES),
    vol.Optional("name"): cv.string,
    vol.Optional("enabled", default=True): cv.boolean,
    vol.Optional("respect", default=list): RESPECT,
    vol.Optional("notify"): cv.string,
    # Notification target while the quiet hours run (overrides `notify` / settings' `quiet_notify`).
    vol.Optional("quiet_notify"): cv.string,
    # The rule's notifications: picture, icon, link, and any other data merged as is.
    vol.Optional("image"): cv.string,
    vol.Optional("icon"): cv.icon,
    vol.Optional("url"): cv.string,
    vol.Optional("data"): dict,
    # Home Assistant conditions: the rule acts only while they hold.
    vol.Optional("conditions"): cv.CONDITIONS_SCHEMA,
    # Dry run: the rule logs what it would do in the journal, and does nothing.
    vol.Optional("dry_run", default=False): cv.boolean,
    # The buttons of its notifications (Companion app), when the settings' notify_actions is on.
    vol.Optional("notify_actions", default=True): cv.boolean,
    # Step back when an entity the rule drives is operated by hand: the rule does nothing for this long.
    vol.Optional("manual_backoff"): DURATION,
    # What counts as "by hand": any change not made by House Rules nor an automation / script, only the device itself
    # (physical), or only a person through Home Assistant (user: the app, a dashboard). None: per type (see Rule).
    vol.Optional("manual_from"): vol.In(("any", "physical", "user")),
}

# What one press of a button does: shortcuts, Home Assistant actions and House Rules' own actions, run in this order.
PRESS_KEYS = ("toggle", "turn_on", "turn_off", "scene", "script", "actions", "ack", "pause", "nap")


def _press(value: Any) -> dict[str, Any]:
    if not any(key in (value or {}) for key in PRESS_KEYS):
        raise vol.Invalid("a press needs an action: " + ", ".join(PRESS_KEYS))
    if "for" in value and "pause" not in value:
        raise vol.Invalid("for goes with pause")
    return value


PRESS = vol.All(
    vol.Schema(
        {
            vol.Optional("toggle"): ENTITIES,
            vol.Optional("turn_on"): ENTITIES,
            vol.Optional("turn_off"): ENTITIES,
            vol.Optional("scene"): vol.All(cv.entity_id, cv.entity_domain("scene")),
            vol.Optional("script"): vol.All(cv.entity_id, cv.entity_domain("script")),
            vol.Optional("actions"): cv.SCRIPT_SCHEMA,
            # Stop the alerts running now (flashing, chimes, escalations) - all of them, or these rules'.
            vol.Optional("ack"): vol.Any(cv.boolean, vol.All(cv.ensure_list, [rule_id])),
            # Pause these rules for `for` (1 h by default); a press while they are paused resumes them.
            vol.Optional("pause"): vol.All(cv.ensure_list, [rule_id]),
            vol.Optional("for"): DURATION,
            # Start / end the nap of a room whose nap is an on/off entity (an input_boolean...).
            vol.Optional("nap"): cv.string,
        }
    ),
    _press,
)


def _presses(value: Any) -> dict[str, Any]:
    """Press names as the device sends them (`double_push`, `1002`...): kept as text."""
    if not isinstance(value, dict) or not value:
        raise vol.Invalid("presses: at least one press")
    return {str(name): PRESS(press) for name, press in value.items()}


def _button_source(data: dict[str, Any]) -> dict[str, Any]:
    if bool(data.get("button")) == bool(data.get("event")):
        raise vol.Invalid("button or event is required (not both)")
    return data


WATTS = vol.All(vol.Coerce(float), vol.Range(min=0))


# A plug of standby_cut: its switch and the sensor of its power.
PLUG = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("power"): cv.entity_id,
        vol.Optional("below"): WATTS,
    }
)

# An entity in one of these states (load_shedding's `during`: a red Tempo day...).
STATE_MATCH = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("states"): vol.All(cv.ensure_list, [cv.string]),
    }
)


# A load of the solar surplus mode: turned on, in this order, once the surplus covers its power for `for`.
SURPLUS_LOAD = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("power"): vol.All(vol.Coerce(float), vol.Range(min=1)),
        vol.Optional("for", default="00:05:00"): DELAY,
        # Left on at least this long once turned on (an appliance is not switched on and off every minute).
        vol.Optional("min_on", default="00:10:00"): DELAY,
    }
)


def _paused_load(load: dict[str, Any]) -> dict[str, Any]:
    if load["mode"] == "pause" and not (load.get("pause") and load.get("resume")):
        raise vol.Invalid("a load in mode pause needs pause and resume")
    return load


# A paused appliance's pause and resume: a button (pressed), a script (run), or a select and the option to pick.
LOAD_ACTION = vol.Any(
    vol.All(cv.entity_id, cv.entity_domain(("button", "input_button", "script"))),
    vol.Schema(
        {vol.Required("entity_id"): cv.entity_domain(("select", "input_select")), vol.Required("option"): cv.string}
    ),
)
# A load: an entity turned off (the default), or an appliance put in pause (`mode: pause`) and resumed by the rule.
LOAD = vol.Any(
    cv.entity_id,
    vol.All(
        vol.Schema(
            {
                vol.Required("entity_id"): cv.entity_id,
                vol.Optional("mode", default="off"): vol.In(("off", "pause")),
                vol.Optional("pause"): LOAD_ACTION,
                vol.Optional("resume"): LOAD_ACTION,
            }
        ),
        _paused_load,
    ),
)


def _load_shedding(data: dict[str, Any]) -> dict[str, Any]:
    shedding = [k for k in ("power_entity", "max_power", "loads") if data.get(k)]
    if shedding and len(shedding) < 3:
        raise vol.Invalid("power_entity, max_power and loads go together")
    if bool(data.get("surplus_entity")) != bool(data.get("surplus_loads")):
        raise vol.Invalid("surplus_entity and surplus_loads go together")
    if not shedding and not data.get("surplus_loads"):
        raise vol.Invalid("loads (shedding) or surplus_loads (solar surplus) is required")
    if data.get("restore_below") is not None and data["restore_below"] >= data.get("max_power", 0):
        raise vol.Invalid("restore_below must be below max_power")
    return data


# A group of grid_dimming: its signal (else the one of the rule), its power, the most it may draw, and what dims it: a
# switch turned on (`invert`: turned off), or a number set to the limit (`value`: to this instead, for amperes).
DIMMED_GROUP = vol.Schema(
    {
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional("signal"): cv.entity_id,
        vol.Required("power"): cv.entity_id,
        vol.Optional("limit", default=4200.0): vol.All(vol.Coerce(float), vol.Range(min=1)),
        vol.Required("command"): vol.All(
            cv.entity_id, cv.entity_domain(("switch", "input_boolean", "number", "input_number"))
        ),
        vol.Optional("invert", default=False): cv.boolean,
        vol.Optional("value"): vol.Coerce(float),
    }
)


def _grid_dimming(data: dict[str, Any]) -> dict[str, Any]:
    names = [group["name"] for group in data["groups"]]
    if len(set(names)) < len(names):
        raise vol.Invalid("each group needs a name of its own")
    if not data.get("signal") and not all(group.get("signal") for group in data["groups"]):
        raise vol.Invalid("signal is required, for the rule or for each group")
    return data


def _cold_guard(data: dict[str, Any]) -> dict[str, Any]:
    if not data.get("temperature") and not data.get("door"):
        raise vol.Invalid("temperature or door is required")
    if data.get("temperature") and data.get("above") is None:
        raise vol.Invalid("temperature needs above")
    return data


def _doorbell(data: dict[str, Any]) -> dict[str, Any]:
    if data.get("chime") and not (data.get("media") or data.get("script")):
        raise vol.Invalid("chime needs media or script")
    return data


TYPE_SCHEMAS: dict[str, vol.Schema] = {
    KEEP_ON: vol.All(
        vol.Schema(
            {
                **COMMON,
                vol.Optional("entity_id", default=list): ENTITIES,
                vol.Optional("label"): cv.string,
                vol.Optional("delay", default="00:00:10"): DURATION,
                vol.Optional("max_attempts", default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=20)),
                vol.Optional("window", default="01:00:00"): DURATION,
            }
        ),
        _targets,
    ),
    AUTO_OFF: vol.All(
        vol.Schema(
            {
                **COMMON,
                vol.Optional("entity_id", default=list): ENTITIES,
                vol.Optional("label"): cv.string,
                vol.Optional("duration"): DURATION,
                vol.Optional("power_entity"): cv.entity_id,
                vol.Optional("power_above"): vol.Coerce(float),
                # A timer kept from before a restart that ran out meanwhile: turn off at once, or count again.
                vol.Optional("expired_on_restart", default="turn_off"): vol.In(("turn_off", "restart")),
            }
        ),
        _targets,
    ),
    STANDBY_CUT: vol.Schema(
        {
            **COMMON,
            vol.Required("plugs"): vol.All(cv.ensure_list, [PLUG], vol.Length(min=1)),
            # A plug drawing less than this (W) for `for` is in standby: it is turned off.
            vol.Optional("below", default=5.0): WATTS,
            vol.Optional("for", default="00:15:00"): DURATION,
            # Turned back on (only the plugs this rule turned off): at a time, and / or when someone comes home.
            vol.Optional("turn_on_at"): TIME,
            vol.Optional("on_arrival", default=False): cv.boolean,
        }
    ),
    LOAD_SHEDDING: vol.All(
        vol.Schema(
            {
                **COMMON,
                # The power of the whole house (W, kW or VA: a Linky's apparent power).
                vol.Optional("power_entity"): cv.entity_id,
                vol.Optional("max_power"): vol.All(vol.Coerce(float), vol.Range(min=1)),
                vol.Optional("restore_below"): WATTS,
                # In shedding order: the first is cut first, restored last. An entity (turned off), or a mapping with
                # `mode: pause` and the `pause` / `resume` actions of an appliance that can wait.
                vol.Optional("loads", default=list): vol.All(cv.ensure_list, [LOAD]),
                # The power sensors shown as the biggest consumers (default: the loads' own power sensors).
                vol.Optional("consumers", default=list): ENTITIES,
                # Solar surplus: the power sent to the grid (W, kW), or the grid's power where < 0 is sent
                # (surplus_negative). The surplus loads are turned on in this order, off in the reverse one.
                vol.Optional("surplus_entity"): cv.entity_id,
                vol.Optional("surplus_negative", default=False): cv.boolean,
                vol.Optional("surplus_loads", default=list): [SURPLUS_LOAD],
                vol.Optional("surplus_margin", default=200.0): WATTS,
                vol.Optional("surplus_off_after", default="00:05:00"): DELAY,
                vol.Optional("shed_after", default="00:00:10"): DELAY,
                vol.Optional("restore_after", default="00:05:00"): DURATION,
                # Every load is shed while this entity is in one of these states (a red Tempo day...).
                vol.Optional("during"): STATE_MATCH,
                vol.Optional("message"): cv.string,
            }
        ),
        _load_shedding,
    ),
    GRID_DIMMING: vol.All(
        vol.Schema(
            {
                **COMMON,
                vol.Required("groups"): vol.All(cv.ensure_list, vol.Length(min=1), [DIMMED_GROUP]),
                # The signal shared by the groups that have none of their own, and its state while it is on.
                vol.Optional("signal"): cv.entity_id,
                vol.Optional("signal_state", default="on"): cv.string,
                # How long a group may stay above its limit before it is told late.
                vol.Optional("comply_within", default="00:01:00"): DURATION,
                # Given back after this long even if the signal lasts (preventive control only).
                vol.Optional("max_duration"): DURATION,
                vol.Optional("notify_signals", default=False): cv.boolean,
                vol.Optional("message"): cv.string,
            }
        ),
        _grid_dimming,
    ),
    SENSOR_FLASH: vol.Schema(
        {
            **COMMON,
            vol.Required("trigger"): TRIGGER,
            vol.Required("lights"): ENTITIES,
            vol.Optional("color", default=[255, 0, 0]): RGB,
            vol.Optional("rate", default="1hz"): vol.In(("1hz", "2hz", "pulse")),
            vol.Optional("restore", default=True): cv.boolean,
            vol.Optional("message"): cv.string,
            vol.Optional("critical", default=False): cv.boolean,
            vol.Optional("escalation", default=list): [ESCALATION_STEP],
        }
    ),
    SENSOR_CHIME: vol.Schema(
        {
            **COMMON,
            vol.Required("trigger"): TRIGGER,
            vol.Required("media_player"): cv.entity_id,
            vol.Optional("media"): cv.string,
            vol.Optional("script"): cv.entity_id,
            vol.Optional("volume"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1)),
            vol.Optional("duration", default="00:00:20"): DURATION,
            vol.Optional("windows", default=list): [WINDOW],
        }
    ),
    DOORBELL: vol.All(
        vol.Schema(
            {
                **COMMON,
                # A doorbell's binary sensor (on: someone rang), or its event entity (each new event is a ring).
                vol.Required("trigger"): TRIGGER,
                vol.Optional("pause", default=list): ENTITIES,
                vol.Optional("resume_after"): DURATION,
                vol.Optional("lights", default=list): ENTITIES,
                # The lights of these rooms flash too, when someone is in them.
                vol.Optional("rooms", default=list): vol.All(cv.ensure_list, [cv.string]),
                vol.Optional("color", default=[0, 120, 255]): RGB,
                vol.Optional("flash_for", default="00:00:10"): DURATION,
                vol.Optional("chime"): cv.entity_id,
                vol.Optional("media"): cv.string,
                vol.Optional("script"): cv.entity_id,
                vol.Optional("volume"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1)),
                # A camera: its picture goes with the notification.
                vol.Optional("camera"): vol.All(cv.entity_id, cv.entity_domain("camera")),
                vol.Optional("message"): cv.string,
                vol.Optional("cooldown", default="00:00:30"): DELAY,
            }
        ),
        _doorbell,
    ),
    APPLIANCE_RESUME: vol.Schema(
        {
            **COMMON,
            vol.Required("switch"): cv.entity_id,
            vol.Optional("progress"): cv.entity_id,
            vol.Optional("delay", default="00:00:05"): DURATION,
            vol.Optional("max_attempts", default=2): vol.All(vol.Coerce(int), vol.Range(min=1, max=10)),
            vol.Optional("power_on_at"): TIME,
            vol.Optional("message"): cv.string,
        }
    ),
    CYCLE_DONE: vol.Schema(
        {
            **COMMON,
            vol.Optional("power_entity"): cv.entity_id,
            vol.Optional("start_above", default=10.0): vol.Coerce(float),
            vol.Optional("done_below", default=3.0): vol.Coerce(float),
            vol.Optional("done_for", default="00:03:00"): DURATION,
            vol.Optional("state_entity"): cv.entity_id,
            vol.Optional("done_states", default=list): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional("door"): cv.entity_id,
            vol.Optional("reminder"): DURATION,
            vol.Optional("max_reminders", default=3): vol.All(vol.Coerce(int), vol.Range(min=0, max=20)),
            vol.Optional("message"): cv.string,
            vol.Optional("critical", default=False): cv.boolean,
            # The price of a kWh (a number, or an entity giving it): the cost of each cycle.
            vol.Optional("price"): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional("price_entity"): cv.entity_id,
            # A notification this long before the estimated end (learnt from the past cycles).
            vol.Optional("notify_before"): DURATION,
            vol.Optional("before_message"): cv.string,
            # One notification kept up to date during the cycle (progress bar on Android), every `progress_every`.
            vol.Optional("progress_notify", default=False): cv.boolean,
            vol.Optional("progress_every", default="00:10:00"): DURATION,
            # Every this many cycles, a maintenance reminder (clean the filter...).
            vol.Optional("maintenance_every"): vol.All(vol.Coerce(int), vol.Range(min=1, max=10000)),
            vol.Optional("maintenance_message"): cv.string,
            # The door opened: the reminder leaves the phone (Companion app).
            vol.Optional("clear_on_open", default=True): cv.boolean,
        }
    ),
    COLD_GUARD: vol.All(
        vol.Schema(
            {
                **COMMON,
                vol.Optional("temperature"): cv.entity_id,
                vol.Optional("above"): vol.Coerce(float),
                vol.Optional("for", default="00:10:00"): DELAY,
                vol.Optional("hysteresis", default=1.0): vol.All(vol.Coerce(float), vol.Range(min=0)),
                vol.Optional("door"): cv.entity_id,
                vol.Optional("door_for", default="00:02:00"): DELAY,
                vol.Optional("lights", default=list): ENTITIES,
                vol.Optional("color", default=[0, 120, 255]): RGB,
                vol.Optional("chime"): cv.entity_id,
                vol.Optional("media"): cv.string,
                vol.Optional("message"): cv.string,
                vol.Optional("critical", default=True): cv.boolean,
                vol.Optional("escalation", default=list): [ESCALATION_STEP],
            }
        ),
        _cold_guard,
    ),
    VACUUM_FOLLOW: vol.Schema(
        {
            **COMMON,
            vol.Required("vacuum"): cv.entity_id,
            vol.Required("room_sensor"): cv.entity_id,
            vol.Optional("transition", default=10): vol.All(vol.Coerce(float), vol.Range(min=0, max=300)),
            vol.Optional("dark_below"): vol.Coerce(float),
            vol.Optional("off_at_dock", default=True): cv.boolean,
            # Actions run when the robot is back at its base (settings for its next run…).
            vol.Optional("on_dock"): cv.SCRIPT_SCHEMA,
        }
    ),
    VACUUM_GUARD: vol.Schema(
        {
            **COMMON,
            vol.Required("vacuum"): cv.entity_id,
            vol.Required("room_sensor"): cv.entity_id,
            vol.Optional("message"): cv.string,
            # The robot going into a room that has its nap is sent back to its base too.
            vol.Optional("during_naps", default=False): cv.boolean,
        }
    ),
    PRESENCE_LIGHT: vol.Schema(
        {
            **COMMON,
            vol.Required("room"): cv.string,
            vol.Optional("sensors"): ENTITIES,
            vol.Optional("lights"): ENTITIES,
            vol.Optional("dark_below"): vol.Coerce(float),
            vol.Optional("hysteresis", default=5.0): vol.Coerce(float),
            vol.Optional("on_after", default=0): DELAY,
            vol.Optional("off_delay", default="00:00:30"): DURATION,
            vol.Optional("transition"): vol.All(vol.Coerce(float), vol.Range(min=0)),
            # The fade when the lights go off; `transition` when not set.
            vol.Optional("transition_off"): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional("windows", default=list): [WINDOW],
            vol.Optional("brightness"): PERCENT,
            vol.Optional("brightness_entity"): cv.entity_id,
            vol.Optional("slots", default=list): [SLOT],
            vol.Optional("not_during_naps"): vol.Any(cv.boolean, ENTITIES),
        }
    ),
    PRESENCE_SIM: vol.Schema(
        {
            **COMMON,
            vol.Required("lights"): ENTITIES,
            # While the vacation mode is on, or while nobody is home.
            vol.Optional("when", default="vacation"): vol.In(("vacation", "away")),
            vol.Optional("windows", default=lambda: [{"start": "17:00", "end": "23:30"}]): [WINDOW],
            # The lights replay what they did this many days ago (at random when there is no history).
            vol.Optional("days_back", default=7): vol.All(vol.Coerce(int), vol.Range(min=1, max=28)),
            vol.Optional("jitter", default="00:15:00"): DELAY,
            # learned: the habits of the same weekday over the last `weeks`, each evening drawn anew (each period
            # moved by up to `jitter`, its length changed by up to `duration_jitter` %) - instead of one day replayed.
            vol.Optional("mode", default="replay"): vol.In(("replay", "learned")),
            vol.Optional("weeks", default=4): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
            vol.Optional("duration_jitter", default=25): vol.All(vol.Coerce(int), vol.Range(min=0, max=90)),
        }
    ),
    LOCK_GUARD: vol.Schema(
        {
            **COMMON,
            vol.Required("lock"): cv.entity_id,
            vol.Optional("door"): cv.entity_id,
            vol.Optional("lock_after", default="00:00:30"): DURATION,
            vol.Optional("alarm"): cv.entity_id,
            vol.Optional("lock_on_arm_after", default="00:01:00"): DURATION,
            vol.Optional("disarm_on_unlock", default=False): cv.boolean,
        }
    ),
    DEPARTURE_CHECK: vol.Schema(
        {
            **COMMON,
            # Everyone gone: these people (every person when none).
            vol.Optional("people", default=list): vol.All(ENTITIES, [cv.entity_domain("person")]),
            # What should be off, closed or locked when the house is empty.
            vol.Required("watch"): vol.All(ENTITIES, vol.Length(min=1)),
            # What the notification's "fix" button puts right (every watched entity that can be, when none).
            vol.Optional("fix"): ENTITIES,
            # Put right at once, without asking.
            vol.Optional("auto_fix", default=False): cv.boolean,
            vol.Optional("delay", default="00:02:00"): DELAY,
            vol.Optional("message"): cv.string,
            vol.Optional("critical", default=False): cv.boolean,
        }
    ),
    LEAK_GUARD: vol.Schema(
        {
            **COMMON,
            vol.Required("sensors"): ENTITIES,
            vol.Optional("cut", default=list): ENTITIES,
            vol.Optional("lights", default=list): ENTITIES,
            vol.Optional("chime"): cv.entity_id,
            vol.Optional("media"): cv.string,
            vol.Optional("message"): cv.string,
            vol.Optional("critical", default=True): cv.boolean,
        }
    ),
    COVER_SCHEDULE: vol.All(
        vol.Schema(
            {
                **COMMON,
                vol.Optional("room"): cv.string,
                vol.Optional("covers", default=list): vol.All(cv.ensure_list, [_cover_item]),
                vol.Optional("close"): vol.Any(None, COVER_CLOSE),
                vol.Optional("open"): vol.Any(None, COVER_OPEN),
                # The opening waits while one of these is on (someone asleep, do not disturb…).
                vol.Optional("hold_while", default=list): ENTITIES,
                # A hot morning: above this outdoor temperature the covers stay closed for the day.
                vol.Optional("hot_above"): vol.Coerce(float),
                vol.Optional("outdoor_temperature"): cv.entity_id,
                vol.Optional("not_during_naps", default=True): cv.boolean,
                # A cover Smart Comfort holds closed for the sun is opened once it lets it go.
                vol.Optional("smart_comfort", default=True): cv.boolean,
            }
        ),
        _cover_schedule,
    ),
    BUTTON_PRESS: vol.All(
        vol.Schema(
            {
                **COMMON,
                # An event entity (its event_type is the press) or any entity whose state is the press (an action
                # sensor)...
                vol.Optional("button"): cv.entity_id,
                # ... or an event of the bus (zha_event, deconz_event...): its `event_data` must match, the press is
                # its `press_field`.
                vol.Optional("event"): cv.string,
                vol.Optional("event_data", default=dict): dict,
                vol.Optional("press_field", default="command"): cv.string,
                vol.Required("presses"): _presses,
            }
        ),
        _button_source,
    ),
}


def validate_rule(data: dict[str, Any]) -> dict[str, Any]:
    """One rule, checked against the schema of its type."""
    if not isinstance(data, dict):
        raise vol.Invalid("a rule is a mapping")
    kind = data.get("type")
    # Not a name (a list, a mapping): unknown, as a type it does not know — it is not hashable either
    if not isinstance(kind, str) or kind not in TYPE_SCHEMAS:
        raise vol.Invalid(f"unknown type: {kind}")
    return TYPE_SCHEMAS[kind](dict(data))


ROOM = vol.Schema(
    {
        vol.Optional("light"): cv.entity_id,
        vol.Optional("lights", default=list): ENTITIES,
        vol.Optional("opening"): ENTITIES,
        vol.Optional("climate"): cv.entity_id,
        vol.Optional("covers", default=list): vol.All(ENTITIES, [cv.entity_domain("cover")]),
        vol.Optional("presence"): vol.Any(cv.entity_id, ENTITIES),
        vol.Optional("illuminance"): cv.entity_id,
        # The door the robot vacuum goes in by: closed, house_rules.clean_rooms leaves the room out.
        vol.Optional("door"): cv.entity_id,
        vol.Optional("naps", default=list): vol.All(cv.ensure_list, [NAP]),
        # The Home Assistant area of the room (the Rooms tab finds its entities there).
        vol.Optional("area"): cv.string,
        # Other names of the room (the vacuum's room sensor may call it otherwise than the room's name).
        vol.Optional("aliases", default=list): vol.All(cv.ensure_list, [cv.string]),
    },
    extra=vol.ALLOW_EXTRA,
)


def _regex(value: Any) -> str:
    """A regular expression, kept as text."""
    value = cv.string(value)
    cv.is_regex(value)
    return value


SETTINGS = vol.Schema(
    {
        vol.Optional("quiet_hours"): vol.Any(None, WINDOW),
        vol.Optional("notify"): vol.Any(None, cv.string),
        vol.Optional("quiet_notify"): vol.Any(None, cv.string),
        vol.Optional("alarm"): vol.Any(None, cv.entity_id),
        vol.Optional("repairs", default=True): cv.boolean,
        # Buttons on the notifications (Companion app): acknowledge, snooze 15 min, fix.
        vol.Optional("notify_actions", default=True): cv.boolean,
        # A notification when a pause (snooze) or a step back runs out by itself.
        vol.Optional("notify_pause_end", default=False): cv.boolean,
        # The panel's header on phones: 96 px, or 118 px with the scene under the title.
        vol.Optional("phone_header", default="normal"): vol.In(("normal", "tall")),
        # The `calendar` condition: an event of these calendars is running (whose title matches calendar_match).
        vol.Optional("calendar"): vol.Any(None, vol.All(cv.ensure_list, [cv.entity_domain("calendar")])),
        vol.Optional("calendar_match"): vol.Any(None, _regex),
    },
    extra=vol.ALLOW_EXTRA,
)


def validate_config(data: dict[str, Any] | None) -> dict[str, Any]:
    """The whole configuration: settings, rooms and rules; rule ids unique."""
    data = dict(data or {})
    out: dict[str, Any] = {
        "settings": SETTINGS(dict(data.get("settings") or {})),
        "rooms": {cv.string(k): ROOM(dict(v or {})) for k, v in (data.get("rooms") or {}).items()},
        "rules": [],
    }
    seen: set[str] = set()
    for raw in data.get("rules") or []:
        rule = validate_rule(raw)
        if rule["id"] in seen:
            raise vol.Invalid(f"duplicate rule id: {rule['id']}")
        seen.add(rule["id"])
        out["rules"].append(rule)
    return out
