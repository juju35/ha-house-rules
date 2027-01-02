"""The House Rules runtime: configuration, rules, shared conditions, light arbitration, journal and state."""

from __future__ import annotations

import asyncio
import copy
import logging
import re
from collections import deque
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from awesomeversion import AwesomeVersion, AwesomeVersionException
from homeassistant.const import STATE_ON
from homeassistant.core import Context, CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import translation
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.loader import IntegrationNotFound, async_get_integration
from homeassistant.util import dt as dt_util

from .const import (
    COND_ALARM,
    COND_AWAY,
    COND_CALENDAR,
    COND_NAP,
    COND_QUIET,
    COND_VACATION,
    DEFAULT_SETTINGS,
    DOMAIN,
    EVENT_FIRED,
    EVENT_VACUUM_ROOM,
    GRID_DIMMING,
    JOURNAL_DAYS,
    JOURNAL_SIZE,
    NOTIFY_ACTION_PREFIX,
    NOTIFY_ACTIONS,
    NOTIFY_HUB,
    NOTIFY_SNOOZE,
    SIGNAL_RULES,
    SIGNAL_UPDATE,
    STORAGE_KEY,
    STORAGE_VERSION,
    WATCH_INTERVAL,
    WEEKDAYS,
)
from .proof import Proof
from .schema import validate_config, validate_rule
from .source import ConfigSource

if TYPE_CHECKING:
    from .rules.base import Rule

HUB_RESOLVES_TAGS = AwesomeVersion("1.4.0")  # the first Notify Hub whose resolve takes a tag
_LOGGER = logging.getLogger(__name__)

# A change within this many seconds of our own action on the entity is ours (a late device report).
ACTED_GRACE = 15
NOTIFY_WAIT = 120  # Seconds a notification waits, during startup, for its notify service to appear.
# Titles of the notification buttons when the translations cannot be read.
BUTTON_TITLES = {"ack": "Acknowledge", "snooze": "Snooze 15 min", "fix": "Fix it"}
# Notify Hub's priority for a House Rules notification.
HUB_PRIORITY = {True: "critical", False: "alert"}


def in_window(now: datetime, start: Any, end: Any) -> bool:
    """`now` (local) between two times of day; a window may cross midnight."""
    t = now.time().replace(tzinfo=None)
    if start <= end:
        return start <= t < end
    return t >= start or t < end


class LightArbiter:
    """Who wants which light on. A light is turned off only when no rule wants it any more, and only if a rule turned
    it on (a light that was already on before stays on)."""

    def __init__(self, manager: HouseRules) -> None:
        self.manager = manager
        self.claims: dict[str, set[str]] = {}
        self.was_on: dict[str, bool] = {}

    def wanted(self, light: str) -> bool:
        return bool(self.claims.get(light))

    async def claim(self, owner: str, light: str, **params: Any) -> bool:
        """`owner` wants `light` on. True when this call turned it on (a rule in dry run claims nothing)."""
        if _dry(f"light.turn_on · {light}"):
            return True
        hass = self.manager.hass
        holders = self.claims.setdefault(light, set())
        first = not holders
        holders.add(owner)
        state = hass.states.get(light)
        if first:
            self.was_on[light] = bool(state and state.state == "on")
        if state and state.state == "on":
            return False
        return await self.manager.call("light", "turn_on", {"entity_id": light, **params})

    async def release(self, owner: str, light: str, **params: Any) -> bool:
        """`owner` no longer wants `light`. True when the light was turned off."""
        if _dry(f"light.turn_off · {light}"):
            return True
        holders = self.claims.get(light)
        if not holders or owner not in holders:
            return False
        holders.discard(owner)
        if holders:
            return False
        self.claims.pop(light, None)
        if self.was_on.pop(light, False):
            return False
        state = self.manager.hass.states.get(light)
        if state and state.state == "on":
            await self.manager.call("light", "turn_off", {"entity_id": light, **params})
            return True
        return False

    def adopt(self, owner: str, light: str) -> None:
        """`owner` takes over `light`, already on by hand: it goes off once no rule wants it any more."""
        if _dry(""):
            return
        holders = self.claims.setdefault(light, set())
        if not holders:
            self.was_on[light] = False
        holders.add(owner)

    def drop(self, owner: str, light: str) -> None:
        """`owner` gives `light` up as it is: nothing is turned off (another rule wanting it still decides)."""
        if (holders := self.claims.get(light)) and owner in holders:
            holders.discard(owner)
            if not holders:
                self.claims.pop(light, None)
                self.was_on.pop(light, None)

    def lit_by_rule(self, light: str) -> bool:
        """A rule wants `light` on, and turned it on: it will go off with the last rule wanting it."""
        return self.wanted(light) and not self.was_on.get(light)

    def holders(self, light: str) -> set[str]:
        return set(self.claims.get(light, ()))


class HouseRules:
    """Everything one config entry runs."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.source = ConfigSource(hass)
        self.store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.raw: dict[str, Any] = {"settings": {}, "rooms": {}, "rules": []}
        self.config: dict[str, Any] = {"settings": dict(DEFAULT_SETTINGS), "rooms": {}, "rules": []}
        self.rules: dict[str, Rule] = {}
        self.errors: dict[str, str] = {}
        self.arbiter = LightArbiter(self)
        self.proof = Proof(hass)
        self.journal: deque[dict[str, Any]] = deque(maxlen=JOURNAL_SIZE)
        self.state: dict[str, Any] = {}
        self.vacation = False
        # The players turn_on leaves off (a HomePod): their sounds no longer wait for them (see alerts.wake).
        self.stays_off: set[str] = set()
        # The master switch: off, no rule acts (they keep watching, and their timers keep running).
        self.master = True
        # Home Assistant is starting: the timers kept from before the restart are restored (see AutoOff).
        self.starting = False
        self.restored: dict[str, Any] | None = None
        # The rules paused (snooze) or stepping back at the last check: their end goes in the journal.
        self._paused: set[str] = set()
        # Rules suggested from the habits of the house (Suggestions tab), and those the user dismissed.
        self.suggestions: list[dict[str, Any]] = []
        # The history the wizard's preview of a simulation was last drawn from, and what it was read for.
        self.preview_past: tuple[tuple[Any, ...], dict[str, Any]] | None = None
        self.dismissed: list[str] = []
        self.blocked: dict[str, set[str]] = {}  # entity -> rule ids blocking it (leak guard)
        self.context_ids: deque[str] = deque(maxlen=200)
        # When House Rules last acted on each entity: a device reporting late (its state comes back without our
        # context) is not taken for a change by hand.
        self.acted: dict[str, float] = {}
        self.last_reload: dict[str, Any] | None = None
        # What the rules did, all of them, removed ones included: actions and energy kept from being used (kWh).
        self.totals: dict[str, float] = {"kwh": 0.0}
        self._unsubs: list[Any] = []
        self._started = False
        self._update_handle: asyncio.Handle | None = None
        # One change of the configuration at a time (written, read again, applied): two at once would write over each
        # other, or leave a rule running that nothing knows any more.
        self._changing = asyncio.Lock()
        self._stopped = False

    # ---------- lifecycle ----------
    async def async_start(self) -> None:
        stored = await self.store.async_load() or {}
        await self.proof.async_load()
        self.state = stored.get("state", {})
        self.vacation = bool(stored.get("vacation", False))
        self.master = bool(stored.get("master", True))
        self.suggestions = list(stored.get("suggestions", []))
        self.dismissed = list(stored.get("dismissed", []))
        self.totals = {"kwh": 0.0, **stored.get("totals", {})}
        cutoff = dt_util.utcnow().timestamp() - JOURNAL_DAYS * 86400
        self.journal.extend(e for e in stored.get("journal", []) if e.get("ts", 0) >= cutoff)
        await self.source.async_load()
        self.starting = True
        await self._apply(self.source.raw, initial=True)
        dimming = [rid for rid, r in self.rules.items() if r.type == GRID_DIMMING and not r.dry_run]
        self.proof.close_lost(dimming)
        self.starting = False
        self._unsubs.append(async_track_time_interval(self.hass, self._async_watch, timedelta(seconds=WATCH_INTERVAL)))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._on_notify_action))
        # The suggestions, read again each night.
        self._unsubs.append(async_track_time_change(self.hass, self._nightly, hour=4, minute=10, second=0))
        self._started = True

    async def async_stop(self) -> None:
        self._stopped = True
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        # A change being applied ends first: a rule it starts after this one would run on, with nothing to stop it.
        async with self._changing:
            for rule in list(self.rules.values()):
                await rule.async_stop()
        await self.async_save_now()
        await self.proof.async_flush()
        if self._update_handle is not None:
            self._update_handle.cancel()
            self._update_handle = None
        self._started = False

    def _data(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "vacation": self.vacation,
            "master": self.master,
            "suggestions": self.suggestions,
            "dismissed": self.dismissed,
            "journal": list(self.journal),
            "totals": self.totals,
        }

    @callback
    def save(self) -> None:
        self.store.async_delay_save(self._data, 5)

    async def async_save_now(self) -> None:
        await self.store.async_save(self._data())

    # ---------- configuration ----------
    async def _apply(self, raw: dict[str, Any], initial: bool = False) -> list[str]:
        """Validate and run a raw configuration; restart only the rules whose definition changed."""
        from .rules import build_rule
        from .rules.base import DRY_DATA

        self.raw = copy.deepcopy(raw)
        errors: dict[str, str] = {}
        try:
            base = validate_config({**raw, "rules": []})
        except vol.Invalid as err:
            errors["settings"] = str(err)
            base = {"settings": dict(DEFAULT_SETTINGS), "rooms": {}, "rules": []}
        rules: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in raw.get("rules") or []:
            rid = str(item.get("id", "?")) if isinstance(item, dict) else "?"
            try:
                rule = validate_rule(item)
            except vol.Invalid as err:
                errors[rid] = str(err)
                continue
            if rule["id"] in seen:
                errors[rid] = "duplicate id"
                continue
            seen.add(rule["id"])
            rules.append(rule)
        self.config = {"settings": {**DEFAULT_SETTINGS, **base["settings"]}, "rooms": base["rooms"], "rules": rules}
        self.errors = errors
        raw_by_id = {str(r.get("id")): r for r in raw.get("rules") or [] if isinstance(r, dict)}
        changed: list[str] = []
        new_ids = {r["id"] for r in rules}
        for rid in [r for r in self.rules if r not in new_ids]:
            gone = self.rules.pop(rid)
            # Deleted (or renamed): it puts back what it still holds (load_shedding's cut loads).
            await gone.async_removed()
            await gone.async_stop()
            # What it would have done goes with it (a rule of the same id later starts from a blank page).
            gone.shared.pop(DRY_DATA, None)
            changed.append(rid)
        for cfg in rules:
            rid = cfg["id"]
            current = self.rules.get(rid)
            unchanged = current is not None and current.raw == raw_by_id.get(rid)
            if unchanged and (not current.depends_on_rooms or current.rooms_snapshot == self.rooms):
                continue
            if current is not None:
                if cfg.get("dry_run") and not current.dry_run:
                    # Into dry run, the rule no longer acts: it gives back what it holds for real (load_shedding's
                    # cut loads), as when it is deleted, rather than leave it off with nothing to restore it.
                    await current.async_removed()
                    # A dry run starts from a blank page.
                    current.shared.pop(DRY_DATA, None)
                await current.async_stop()
            rule = build_rule(self, cfg, raw_by_id.get(rid, cfg))
            self.rules[rid] = rule
            await rule.async_setup_conditions()
            await rule.async_start()
            rule.watch_manual()
            changed.append(rid)
        # Keep the panel's order.
        self.rules = {r["id"]: self.rules[r["id"]] for r in rules if r["id"] in self.rules}
        self._sync_issues()
        if not initial:
            async_dispatcher_send(self.hass, SIGNAL_RULES)
        self.update_now()
        return changed

    @property
    def rooms(self) -> dict[str, Any]:
        return self.config["rooms"]

    @property
    def settings(self) -> dict[str, Any]:
        return self.config["settings"]

    async def async_reload(self) -> list[str]:
        async with self._changing:
            return await self._reload()

    async def async_change(self, write: Callable[[], Awaitable[None]]) -> list[str]:
        """Change the configuration: `write` it, then apply it, with no other change meanwhile."""
        async with self._changing:
            await write()
            return await self._reload()

    async def _reload(self) -> list[str]:
        if self._stopped:
            return []
        await self.source.async_load()
        changed = await self._apply(self.source.raw)
        self.last_reload = {"ts": dt_util.utcnow().timestamp(), "rules": changed, "error": self.source.info()["error"]}
        return changed

    async def _async_watch(self, _now: datetime) -> None:
        self._check_paused()
        if await self.source.async_changed():
            _LOGGER.debug("house_rules.yaml changed: reloading")
            await self.async_reload()

    def _sync_issues(self) -> None:
        if self.source.error is not None:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                "yaml_error",
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="yaml_error",
                translation_placeholders={
                    "file": str(self.source.error.file or self.source.path),
                    "line": str(self.source.error.line or "?"),
                    "error": str(self.source.error),
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "yaml_error")
        if self.errors:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                "invalid_rules",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="invalid_rules",
                translation_placeholders={"rules": ", ".join(f"{k}: {v}" for k, v in self.errors.items())},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "invalid_rules")

    async def async_save_rule(self, raw: dict[str, Any], previous_id: str | None = None) -> None:
        """Validate then write one rule (to the YAML file or storage) and apply it."""
        await self.async_change(lambda: self._write_rule(raw, previous_id))

    async def _write_rule(self, raw: dict[str, Any], previous_id: str | None = None) -> None:
        validate_rule(raw)
        others = [r for r in self.raw.get("rules", []) if r.get("id") not in {raw["id"], previous_id}]
        if previous_id != raw["id"] and any(r.get("id") == raw["id"] for r in others):
            raise vol.Invalid(f"duplicate rule id: {raw['id']}")
        await self.source.async_save_rule(raw, previous_id)

    async def async_delete_rule(self, rid: str) -> None:
        await self.async_change(lambda: self.source.async_delete_rule(rid))

    async def async_save_section(self, section: str, value: dict[str, Any]) -> None:
        async def write() -> None:
            validate_config({**self.raw, section: value, "rules": []})
            await self.source.async_save_section(section, value)

        await self.async_change(write)

    async def async_set_rule_enabled(self, rid: str, enabled: bool) -> None:
        # The rule is read once its turn comes: a change just before stays.
        await self.async_change(lambda: self._write_enabled(rid, enabled))

    async def _write_enabled(self, rid: str, enabled: bool) -> None:
        raw = next((dict(r) for r in self.raw.get("rules", []) if r.get("id") == rid), None)
        if raw is None:
            return
        if enabled:
            raw.pop("enabled", None)
        else:
            raw["enabled"] = False
        await self._write_rule(raw)

    # ---------- shared conditions ----------
    def quiet(self, now: datetime | None = None) -> bool:
        window = self.settings.get("quiet_hours")
        if not window:
            return False
        start, end = _as_time(window["start"]), _as_time(window["end"])
        return in_window(now or dt_util.now(), start, end)

    def away(self) -> bool:
        people = self.hass.states.async_all("person")
        return bool(people) and all(p.state != "home" for p in people)

    def alarm_armed(self) -> bool:
        entity = self.settings.get("alarm")
        state = self.hass.states.get(entity) if entity else None
        return bool(state and state.state.startswith("armed"))

    def blocked_by(self, respect: list[str]) -> str | None:
        """The first respected condition that stops the rule now (quiet hours only mute lights and sounds)."""
        if COND_VACATION in respect and self.vacation:
            return COND_VACATION
        if COND_AWAY in respect and self.away():
            return COND_AWAY
        if COND_ALARM in respect and self.alarm_armed():
            return COND_ALARM
        if COND_NAP in respect and self.napping():
            return COND_NAP
        if COND_CALENDAR in respect and self.calendar_event():
            return COND_CALENDAR
        return None

    def calendar_event(self) -> str | None:
        """The event running now in the settings' calendar(s) (matching `calendar_match` when set): its title."""
        calendars = self.settings.get("calendar") or []
        pattern = self.settings.get("calendar_match")
        for entity in [calendars] if isinstance(calendars, str) else calendars:
            state = self.hass.states.get(entity)
            if state is None or state.state != STATE_ON:
                continue
            title = str(state.attributes.get("message") or "")
            if not pattern or re.search(pattern, title, re.IGNORECASE):
                return title or entity
        return None

    def napping(self) -> list[str]:
        """The rooms having their nap now: a slot of now, or a nap entity that is on."""
        now = dt_util.now()
        day = WEEKDAYS[now.weekday()]
        return [
            name
            for name, room in self.rooms.items()
            if any(self._nap_now(nap, now, day) for nap in room.get("naps") or [])
        ]

    def _nap_now(self, nap: str | dict[str, Any], now: datetime, day: str) -> bool:
        if isinstance(nap, str):
            state = self.hass.states.get(nap)
            return state is not None and state.state == STATE_ON
        return (not nap.get("days") or day in nap["days"]) and in_window(now, nap["start"], nap["end"])

    def muted(self, respect: list[str]) -> bool:
        return COND_QUIET in respect and self.quiet()

    def conditions(self) -> dict[str, Any]:
        return {
            "quiet": self.quiet(),
            "away": self.away(),
            "alarm": self.alarm_armed(),
            "vacation": self.vacation,
            "napping": self.napping(),
            "calendar": self.calendar_event(),
            "people_home": sum(1 for p in self.hass.states.async_all("person") if p.state == "home"),
        }

    def _check_paused(self) -> None:
        """A pause (snooze) or a step back that ran out: the rule acts again, and the journal says so (and a
        notification, with the settings' notify_pause_end)."""
        now = {rid for rid, rule in self.rules.items() if rule.snoozed_until or rule.backoff_until}
        for rid in self._paused - now:
            rule = self.rules.get(rid)
            # Resumed by hand already logged it (and cleared the keys).
            if rule is not None and (rule.shared.get("snoozed_until") or rule.shared.get("backoff_until")):
                rule.shared.pop("snoozed_until", None)
                rule.shared.pop("backoff_until", None)
                rule.shared.pop("backoff_entity", None)
                rule.log("pause_end", "", "ok")
                if self.settings.get("notify_pause_end"):
                    self.hass.async_create_task(self._notify_pause_end(rule))
        self._paused = now

    async def async_clean_rooms(
        self, vacuum: str, rooms: list[str] | None = None, skip_closed: bool = True, skip_naps: bool = True
    ) -> dict[str, Any]:
        """Send the robot to clean rooms of the house (Home Assistant's vacuum.clean_area, by their `area`), leaving
        out those whose `door` is closed or that have their nap: each one left out fires house_rules_vacuum_room
        (`skipped`) and goes in the journal."""
        from .rules.rooms import find_room

        napping = set(self.napping()) if skip_naps else set()
        names = rooms or [name for name, room in self.rooms.items() if room.get("area")]
        areas: list[str] = []
        cleaned: list[str] = []
        skipped: dict[str, str] = {}
        for wanted in names:
            found = find_room(self.rooms, wanted)
            if found is None:
                skipped[wanted] = "unknown"
                continue
            name, room = found
            door = self.hass.states.get(room["door"]) if room.get("door") else None
            if not room.get("area"):
                skipped[name] = "no area"
            elif skip_closed and door is not None and door.state == "off":
                skipped[name] = "door closed"
            elif name in napping:
                skipped[name] = "nap"
            else:
                areas.append(room["area"])
                cleaned.append(name)
        for name, reason in skipped.items():
            self.hass.bus.async_fire(
                EVENT_VACUUM_ROOM, {"rule": None, "vacuum": vacuum, "room": name, "event": "skipped", "reason": reason}
            )
            self.log(None, "room_skipped", f"{name} · {reason}", "skipped")
        if areas:
            ok = await self.call(
                "vacuum", "clean_area", {"entity_id": vacuum, "cleaning_area_id": list(dict.fromkeys(areas))}
            )
            self.log(None, "clean_rooms", ", ".join(cleaned), "ok" if ok else "failed")
        return {"cleaned": cleaned, "skipped": skipped}

    async def _notify_pause_end(self, rule: Rule) -> None:
        from .intent import _text

        message = await _text(self.hass, "intent_resumed", rule=rule.name)
        await rule.notify(None, message, buttons=False)

    async def async_set_master(self, value: bool) -> None:
        """The master switch: off, no rule acts until it is back on."""
        if value == self.master:
            return
        self.master = value
        if not value:
            # The alerts running now end too (a leak's appliances stay cut: that is not an alert's light or sound).
            for rule in list(self.rules.values()):
                try:
                    await rule.async_quiet()
                except Exception as err:  # noqa: BLE001 - one rule must not keep the others going
                    _LOGGER.warning("%s: could not end its alert: %s", rule.id, err)
        self.log(None, "master_on" if value else "master_off", "", "ok")
        await self.async_save_now()
        self.update_now()

    async def _nightly(self, _now: datetime) -> None:
        await self.async_suggest()

    async def async_suggest(self) -> list[dict[str, Any]]:
        """Read the habits of the house again: the rules it suggests (Suggestions tab)."""
        from .suggestions import async_analyze
        from .yamlsource import dump

        found = await async_analyze(self)
        for item in found:
            item["yaml"] = dump(item["rule"])
        self.suggestions = [item for item in found if item["id"] not in self.dismissed]
        self.save()
        self.update()
        return self.suggestions

    def dismiss_suggestion(self, sid: str) -> None:
        """Never suggest it again (and drop it from the list)."""
        if sid not in self.dismissed:
            self.dismissed.append(sid)
        self.suggestions = [item for item in self.suggestions if item["id"] != sid]
        self.save()
        self.update()

    def note_restored(self, count: int = 1) -> None:
        """A rule restored timers kept from before the restart (the Activity tab says so)."""
        now = dt_util.utcnow().timestamp()
        if self.restored and now - self.restored["ts"] < 600:
            self.restored["count"] += count
        else:
            self.restored = {"ts": now, "count": count}

    async def async_set_vacation(self, value: bool) -> None:
        self.vacation = value
        self.save()
        self.update_now()

    # ---------- actions ----------
    def context(self) -> Context:
        ctx = Context()
        self.context_ids.append(ctx.id)
        return ctx

    def acted_recently(self, entity: str, seconds: float = ACTED_GRACE) -> bool:
        return dt_util.utcnow().timestamp() - self.acted.get(entity, 0) < seconds

    def ours(self, ctx: Context | None) -> bool:
        return bool(ctx and (ctx.id in self.context_ids or (ctx.parent_id and ctx.parent_id in self.context_ids)))

    async def call(self, domain: str, service: str, data: dict[str, Any], blocking: bool = True) -> bool:
        """A service call with our own context; False (logged) when it fails. A rule in dry run only logs it."""
        target = data.get("entity_id") or data.get("message") or ""
        now = dt_util.utcnow().timestamp()
        for entity in [target] if isinstance(target, str) else target:
            if "." in entity:
                self.acted[entity] = now
        if _dry(f"{domain}.{service} · {', '.join(target) if isinstance(target, list) else target}"):
            return True
        try:
            await self.hass.services.async_call(domain, service, data, blocking=blocking, context=self.context())
        except Exception as err:  # noqa: BLE001 - a failed action must not break the rule
            _LOGGER.warning("%s.%s failed: %s", domain, service, err)
            return False
        return True

    async def notify(
        self,
        target: str | None,
        title: str,
        message: str,
        critical: bool = False,
        tag: str | None = None,
        options: dict[str, Any] | None = None,
        rule: Rule | None = None,
        buttons: tuple[str, ...] = (),
    ) -> bool:
        """Send a notification. `options`: a rule's image / icon / url / data; `buttons`: its actionable buttons."""
        options = options or {}
        service = self._target(target)
        if not service:
            return False
        data: dict[str, Any] = {"title": title, "message": message}
        # One tag per rule: a rule's next notification replaces its previous one, never another rule's.
        extra: dict[str, Any] = {
            "url": options.get("url") or f"/{DOMAIN.replace('_', '-')}/activity",
            "tag": tag or DOMAIN,
        }
        if critical:
            extra["push"] = {"interruption-level": "critical", "sound": {"name": "default", "critical": 1, "volume": 1}}
        if image := options.get("image"):
            # iOS shows the attachment, Android the image.
            extra["image"] = image
            extra["attachment"] = {"url": image}
        if icon := options.get("icon"):
            extra["notification_icon"] = icon
        if rule is not None and buttons and self.settings.get("notify_actions", True):
            extra["actions"] = await self._buttons(rule, buttons)
        if service == NOTIFY_HUB:
            # Notify Hub files it under House Rules, by rule, at its priority (the rest goes to the phones as is).
            extra.update({"source": DOMAIN, "topic": rule.name if rule else title, "priority": HUB_PRIORITY[critical]})
        data["data"] = deep_merge(extra, options.get("data") or {})
        # While Home Assistant starts, the target (another integration's notify service) may not be there yet:
        # wait for it a little rather than lose the notification.
        for _ in range(NOTIFY_WAIT):
            if self.hass.state is CoreState.running or self.hass.services.has_service("notify", service):
                break
            await asyncio.sleep(1)
        return await self.call("notify", service, data)

    def notify_service(self, target: str | None) -> str | None:
        """The notify service a notification to `target` goes to now (see _target)."""
        return self._target(target)

    def _target(self, target: str | None) -> str | None:
        """The notify service a notification goes to (none set: the settings', then Notify Hub, which decides who
        gets what)."""
        if not target and self.quiet():
            target = self.settings.get("quiet_notify")
        target = target or self.settings.get("notify")
        if not target and self.hass.services.has_service("notify", NOTIFY_HUB):
            target = NOTIFY_HUB
        return target.removeprefix("notify.") if target else None

    async def clear_notification(self, target: str | None, tag: str) -> bool:
        """Take a notification back: off the phones (Companion app), or resolved in Notify Hub, which then stops its
        reminders (`notify_hub.resolve` by tag, Notify Hub 1.4.0 or later)."""
        service = self._target(target)
        if service == NOTIFY_HUB:
            if not await self._hub_resolves_tags():
                return False
            return await self.call(NOTIFY_HUB, "resolve", {"tag": tag})
        if not service or not self.hass.services.has_service("notify", service):
            return False
        return await self.call("notify", service, {"message": "clear_notification", "data": {"tag": tag}})

    async def _hub_resolves_tags(self) -> bool:
        """Notify Hub 1.4.0 or later is loaded (`notify_hub.resolve` takes a tag): an older one would refuse it."""
        if not self.hass.services.has_service(NOTIFY_HUB, "resolve"):
            return False
        try:
            integration = await async_get_integration(self.hass, NOTIFY_HUB)
        except IntegrationNotFound:
            return False
        try:
            return AwesomeVersion(str(integration.version)) >= HUB_RESOLVES_TAGS
        except AwesomeVersionException:
            return False

    async def _buttons(self, rule: Rule, buttons: tuple[str, ...]) -> list[dict[str, str]]:
        """The Companion app's buttons: `house_rules:<action>:<rule>`, titled in the language of Home Assistant."""
        try:
            strings = await translation.async_get_translations(
                self.hass, self.hass.config.language, "exceptions", {DOMAIN}
            )
        except Exception:  # noqa: BLE001 - titles in English rather than no button
            strings = {}
        return [
            {
                "action": f"{NOTIFY_ACTION_PREFIX}{kind}:{rule.id}",
                "title": strings.get(f"component.{DOMAIN}.exceptions.notify_{kind}.message") or BUTTON_TITLES[kind],
            }
            for kind in buttons
        ]

    async def _on_notify_action(self, event: Event) -> None:
        """A button of one of our notifications was pressed on a phone.

        Only a button the rule's notifications carry, while its alert is still on. Acknowledge is anyone's (as on
        the panel); Snooze and Fix it pause the rule or act on the house, so they take an administrator (the user
        the Companion app is signed in with), as the panel's snooze and cancel do."""
        action = str(event.data.get("action") or "")
        if not action.startswith(NOTIFY_ACTION_PREFIX):
            return
        kind, _, rid = action.removeprefix(NOTIFY_ACTION_PREFIX).partition(":")
        rule = self.rules.get(rid)
        if rule is None or kind not in NOTIFY_ACTIONS or kind not in rule.buttons():
            return
        refused = None
        if not rule.alert_active():
            refused = "no alert"
        elif kind != "ack" and not await self._admin(event.context.user_id):
            refused = "not an administrator"
        elif kind == "fix" and not rule.can_fix():
            refused = "no longer needed"
        if refused:
            _LOGGER.debug("%s: notification button %s ignored: %s", rid, kind, refused)
            self.log(rule, f"notify_{kind}", refused, "skipped")
            return
        if kind == "fix":
            await rule.async_fix()
        else:
            await rule.async_acknowledge()
            if kind == "snooze":
                rule.snooze(NOTIFY_SNOOZE)
        self.log(rule, f"notify_{kind}", "", "ok")

    async def _admin(self, user_id: str | None) -> bool:
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        return bool(user and user.is_active and user.is_admin)

    # ---------- statistics ----------
    def add_saving(self, kwh: float) -> None:
        self.totals["kwh"] = round(self.totals.get("kwh", 0.0) + kwh, 4)
        self.save()
        self.update()

    def stats(self) -> dict[str, Any]:
        """Per rule and in all: how many times the rules acted, the energy they kept from being used."""
        rules = {rid: rule.stats() for rid, rule in self.rules.items()}
        return {
            "count": sum(s["count"] for s in rules.values()),
            "kwh": round(self.totals.get("kwh", 0.0), 3),
        }

    # ---------- journal ----------
    def log(self, rule: Rule | None, action: str, detail: str = "", result: str = "ok") -> None:
        entry = {
            "ts": dt_util.utcnow().timestamp(),
            "rule": rule.id if rule else None,
            "type": rule.type if rule else None,
            "name": rule.name if rule else None,
            "action": action,
            "detail": detail,
            "result": result,
        }
        self.journal.append(entry)
        self.hass.bus.async_fire(EVENT_FIRED, entry)
        self.save()
        self.update()

    # ---------- leak guard blocking ----------
    def block(self, entity: str, rid: str) -> None:
        """`rid` keeps `entity` off (keep_on leaves it); a rule in dry run blocks nothing."""
        if _dry(""):
            return
        self.blocked.setdefault(entity, set()).add(rid)

    def unblock(self, entity: str, rid: str) -> None:
        if entity in self.blocked:
            self.blocked[entity].discard(rid)
            if not self.blocked[entity]:
                del self.blocked[entity]

    def is_blocked(self, entity: str) -> bool:
        return bool(self.blocked.get(entity))

    # ---------- status ----------
    @callback
    def update(self) -> None:
        """Tell the entities, the panel and the cards: once for all the changes made in one go."""
        if self._update_handle is None:
            self._update_handle = self.hass.loop.call_soon(self.update_now)

    @callback
    def update_now(self) -> None:
        """Without waiting: a switch turned by an action shows its state before the action ends."""
        if self._update_handle is not None:
            self._update_handle.cancel()
            self._update_handle = None
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    def alerts(self) -> list[dict[str, Any]]:
        return [r.status() for r in self.rules.values() if r.status()["state"] == "alert"]

    def timers(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for rule in self.rules.values():
            out.extend(rule.timers())
        return sorted(out, key=lambda t: t["ends"])

    def cycles(self) -> list[dict[str, Any]]:
        """The appliances running a cycle (cycle_done), with their estimated end when it is known."""
        out = [c for rule in self.rules.values() if (c := rule.cycle()) is not None]
        return sorted(out, key=lambda c: (c["ends"] is None, c["ends"] or 0))

    def presence(self) -> list[dict[str, Any]]:
        """The rooms lit by presence: counting down first (soonest off first), then those with someone there."""
        lit = [room for rule in self.rules.values() if (room := rule.lit_room())]
        return sorted(lit, key=lambda r: (r["ends"] is None, r["ends"] or 0, r["room"]))

    def snapshot(self) -> dict[str, Any]:
        """Everything the panel and the cards show."""
        return {
            "rules": [r.status() for r in self.rules.values()],
            "errors": self.errors,
            "raw": self.raw,
            "rooms": self.raw.get("rooms", {}),
            "settings": {**DEFAULT_SETTINGS, **(self.raw.get("settings") or {})},
            "timers": self.timers(),
            "restored": self.restored,
            "cycles": self.cycles(),
            "master": self.master,
            "suggestions": [s for s in self.suggestions if s["id"] not in self.rules],
            "presence": self.presence(),
            "alerts": self.alerts(),
            "journal": list(self.journal)[-100:],
            "conditions": self.conditions(),
            "source": {**self.source.info(), "last_reload": self.last_reload},
            "claims": {k: sorted(v) for k, v in self.arbiter.claims.items() if v},
            "stats": self.stats(),
        }


def _dry(what: str) -> bool:
    """A rule in dry run is running: True (and `what` it would do in its journal, when given)."""
    from .rules.base import DRY_RUN

    rule = DRY_RUN.get()
    if rule is not None and what:
        rule.would(what)
    return rule is not None


def _as_time(value: Any) -> Any:
    if isinstance(value, str):
        return dt_util.parse_time(value)
    return value


def deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """`base` with `extra` merged in, nested dicts merged key by key (extra wins)."""
    out = dict(base)
    for key, value in extra.items():
        out[key] = deep_merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out
