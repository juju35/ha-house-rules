"""Constants of House Rules."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "house_rules"
TITLE: Final = "House Rules"
PANEL_URL: Final = "house-rules"
PANEL_ICON: Final = "mdi:home-automation"

YAML_FILE: Final = "house_rules.yaml"
STORAGE_KEY: Final = DOMAIN
STORAGE_VERSION: Final = 1

SIGNAL_UPDATE: Final = f"{DOMAIN}_update"
SIGNAL_RULES: Final = f"{DOMAIN}_rules"
EVENT_FIRED: Final = f"{DOMAIN}_fired"
# vacuum_follow: the robot came into a room / left it (data: rule, vacuum, room, event, duration).
EVENT_VACUUM_ROOM: Final = f"{DOMAIN}_vacuum_room"

# Rule types, in the order the panel lists them.
KEEP_ON: Final = "keep_on"
AUTO_OFF: Final = "auto_off"
SENSOR_FLASH: Final = "sensor_flash"
SENSOR_CHIME: Final = "sensor_chime"
APPLIANCE_RESUME: Final = "appliance_resume"
CYCLE_DONE: Final = "cycle_done"
VACUUM_FOLLOW: Final = "vacuum_follow"
VACUUM_GUARD: Final = "vacuum_guard"
PRESENCE_LIGHT: Final = "presence_light"
LOCK_GUARD: Final = "lock_guard"
LEAK_GUARD: Final = "leak_guard"
COVER_SCHEDULE: Final = "cover_schedule"
BUTTON_PRESS: Final = "button_press"
STANDBY_CUT: Final = "standby_cut"
LOAD_SHEDDING: Final = "load_shedding"
GRID_DIMMING: Final = "grid_dimming"
DOORBELL: Final = "doorbell"
COLD_GUARD: Final = "cold_guard"
PRESENCE_SIM: Final = "presence_sim"
DEPARTURE_CHECK: Final = "departure_check"

RULE_TYPES: Final = (
    KEEP_ON,
    AUTO_OFF,
    STANDBY_CUT,
    LOAD_SHEDDING,
    GRID_DIMMING,
    SENSOR_FLASH,
    SENSOR_CHIME,
    DOORBELL,
    APPLIANCE_RESUME,
    CYCLE_DONE,
    COLD_GUARD,
    VACUUM_FOLLOW,
    VACUUM_GUARD,
    PRESENCE_LIGHT,
    PRESENCE_SIM,
    LOCK_GUARD,
    DEPARTURE_CHECK,
    LEAK_GUARD,
    COVER_SCHEDULE,
    BUTTON_PRESS,
)

# Global conditions a rule may respect.
COND_QUIET: Final = "quiet_hours"
COND_AWAY: Final = "away"
COND_ALARM: Final = "alarm"
COND_VACATION: Final = "vacation"
WEEKDAYS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
# A nap in a room of the house (rooms[].naps).
COND_NAP: Final = "nap"
# An event of the settings' calendar(s) is running (a bank holiday, the holidays...).
COND_CALENDAR: Final = "calendar"
CONDITIONS: Final = (COND_QUIET, COND_AWAY, COND_ALARM, COND_VACATION, COND_NAP, COND_CALENDAR)

# Rule states, shown by the rule sensor and the panel.
ST_DISABLED: Final = "disabled"
ST_SNOOZED: Final = "snoozed"
ST_IDLE: Final = "idle"
ST_ARMED: Final = "armed"
ST_ACTIVE: Final = "active"
ST_ALERT: Final = "alert"
ST_WAITING: Final = "waiting"
ST_FAILED: Final = "failed"
# Stepped back: one of the entities it drives was operated by hand (manual_backoff), it waits before acting again.
ST_BACKOFF: Final = "backoff"
STATES: Final = (ST_DISABLED, ST_SNOOZED, ST_BACKOFF, ST_IDLE, ST_ARMED, ST_ACTIVE, ST_ALERT, ST_WAITING, ST_FAILED)

# Why a rule does not act now (beside the respected conditions): the master switch is off, it steps back.
BLOCK_MASTER: Final = "master"
BLOCK_BACKOFF: Final = "backoff"
BLOCK_SNOOZED: Final = "snoozed"
BLOCK_DISABLED: Final = "disabled"
BLOCK_CONDITIONS: Final = "conditions"


JOURNAL_SIZE: Final = 300
JOURNAL_DAYS: Final = 14

# How often the YAML file is checked for changes (seconds).
WATCH_INTERVAL: Final = 5
# Timers and periodic checks (seconds).
TICK: Final = 15

SERVICE_TRIGGER: Final = "trigger"
SERVICE_SNOOZE: Final = "snooze"
SERVICE_CANCEL: Final = "cancel"
SERVICE_EXTEND: Final = "extend_timer"
SERVICE_RELOAD: Final = "reload"
SERVICE_EXPORT: Final = "export_yaml"
SERVICE_ACKNOWLEDGE: Final = "acknowledge"
SERVICE_CLEAN_ROOMS: Final = "clean_rooms"

DEFAULT_SETTINGS: Final = {
    "quiet_hours": {"start": "00:00", "end": "08:00"},
    "notify": None,
    "alarm": None,
    "repairs": True,
    "notify_actions": True,
    "notify_pause_end": False,
    "phone_header": "normal",
    "calendar": None,
    "calendar_match": None,
}

# Journal result of a rule in dry run: what it would have done, not done.
RESULT_DRY: Final = "dry"

# Buttons of an actionable notification (Companion app): `house_rules:<action>:<rule id>`.
NOTIFY_ACTION_PREFIX: Final = f"{DOMAIN}:"
NOTIFY_ACTIONS: Final = ("ack", "snooze", "fix")
NOTIFY_SNOOZE: Final = 15 * 60
# Notify Hub (ha-notify-hub): its notify action, used when no target is set, and the keys it reads in `data`.
NOTIFY_HUB: Final = "notify_hub"

# An estimate of the energy a rule kept from being used, counted at most this long per cut (seconds).
SAVING_CAP: Final = 24 * 3600
