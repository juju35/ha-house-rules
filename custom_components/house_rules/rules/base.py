"""What every rule has: lifecycle, listeners, snooze, state for the sensor and the panel, journal."""

from __future__ import annotations

import copy
import inspect
import logging
from collections.abc import Callable, Iterable
from contextvars import ContextVar
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.exceptions import TemplateError
from homeassistant.helpers import condition
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.entity_registry import async_entries_for_label
from homeassistant.helpers.entity_registry import async_get as async_get_er
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.template import Template
from homeassistant.util import dt as dt_util

from ..const import (
    BLOCK_BACKOFF,
    BLOCK_CONDITIONS,
    BLOCK_DISABLED,
    BLOCK_MASTER,
    BLOCK_SNOOZED,
    DOMAIN,
    RESULT_DRY,
    SAVING_CAP,
    ST_ALERT,
    ST_ARMED,
    ST_BACKOFF,
    ST_DISABLED,
    ST_SNOOZED,
)

if TYPE_CHECKING:
    from ..manager import HouseRules

_LOGGER = logging.getLogger(__name__)

UNAVAILABLE = ("unavailable", "unknown")
# Key of a rule's persisted state holding its dry-run state (see Rule.data).
DRY_DATA = "dry_run_state"

# The rule in dry run whose code runs now: the manager logs its service calls instead of making them. Set by the
# rule's listeners, timers and entry points (see Rule._scope); copied into the tasks they start.
DRY_RUN: ContextVar[Rule | None] = ContextVar("house_rules_dry_run", default=None)

# Journal entries that are not something the rule did (not counted in its statistics).
NOT_COUNTED = (
    "test",
    "skipped",
    "would_call",
    "recovered",
    "cleared",
    "acknowledged",
    "escalation",
    "checked",
    "back_home",
    "all_off",
    "notify_ack",
    "notify_snooze",
    "notify_fix",
    "snoozed",
    "pause_end",
    "backoff",
    "backoff_end",
    "restored",
    "sim_failed",
    "cut_failed",
    "room_entered",
    "room_left",
    "before_end",
    "progress",
    "maintenance",
    "signal_on",
    "signal_off",
    "under_limit",
    "given_back",
)
# The rule's own entry points, run in its dry-run scope (async_stop too: what it puts back on stop is not done).
# Every method the panel, the services or a notification button call goes here, or it would really act in dry run
# (the Activity tab's "Turn off" and "+15 min", a button pressed, a ring).
ENTRY_POINTS = (
    "async_start",
    "async_stop",
    "async_removed",
    "async_test",
    "async_cancel",
    "async_acknowledge",
    "async_fix",
    "async_turn_off",
    "extend",
    "async_retry",
    "async_press",
    "async_ring",
    "async_quiet",
)

# Rule data: the notify service its last notification went to (taken back there).
NOTIFIED_TO = "notified_to"


class Rule:
    """Base class of the rule types."""

    type: str = ""
    depends_on_rooms = False
    # What counts as "by hand" for manual_backoff when the rule doesn't say (manual_from).
    manual_default = "any"

    def __init__(self, manager: HouseRules, cfg: dict[str, Any], raw: dict[str, Any]) -> None:
        self.manager = manager
        self.hass: HomeAssistant = manager.hass
        self.cfg = cfg
        self.raw = copy.deepcopy(raw)
        self.id: str = cfg["id"]
        self.name: str = cfg.get("name") or cfg["id"].replace("_", " ").capitalize()
        self.respect: list[str] = list(cfg.get("respect") or [])
        self.rooms_snapshot = copy.deepcopy(manager.rooms)
        self._unsubs: list[CALLBACK_TYPE] = []
        self.last_run: float | None = None
        self.detail = ""
        self._conditions: Callable[[Any], bool] | None = None
        self.dry_run: bool = bool(cfg.get("dry_run"))
        # A dry run's page goes when it ends. It is kept while the rule is rebuilt in dry run (an edit, its rooms
        # changed, a restart); the manager gives it a blank one as the rule goes into dry run.
        if not self.dry_run:
            self.shared.pop(DRY_DATA, None)
        else:
            for name in ENTRY_POINTS:
                if hasattr(self, name):
                    setattr(self, name, self._scope(getattr(self, name)))

    # ---------- persistent per-rule state ----------
    @property
    def shared(self) -> dict[str, Any]:
        """What the rule keeps whatever its mode: statistics, snooze, energy savings."""
        return self.manager.state.setdefault(self.id, {})

    @property
    def data(self) -> dict[str, Any]:
        """The rule's working state (what it cut, its timers...). In dry run, a state of its own on paper: what it
        would have done never mixes with what it really did, and is dropped when the dry run ends."""
        if self.dry_run:
            return self.shared.setdefault(DRY_DATA, {})
        return self.shared

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled", True))

    @property
    def snoozed_until(self) -> float | None:
        until = self.shared.get("snoozed_until")
        if until and until > dt_util.utcnow().timestamp():
            return until
        return None

    def snooze(self, seconds: float | None) -> None:
        """Pause the rule for `seconds`; none (0) resumes it now, and ends a step back too."""
        if seconds:
            until = dt_util.utcnow().timestamp() + seconds
            self.shared["snoozed_until"] = until
            self.log("snoozed", dt_util.as_local(dt_util.utc_from_timestamp(until)).strftime("%H:%M"), "ok")
        else:
            was = self.snoozed_until or self.backoff_until
            self.shared.pop("snoozed_until", None)
            self.shared.pop("backoff_until", None)
            self.shared.pop("backoff_entity", None)
            if was:
                self.log("pause_end", "", "ok")
        self.manager.save()
        self.manager.update()

    # ---------- stepping back on manual control (manual_backoff) ----------
    @property
    def backoff_until(self) -> float | None:
        until = self.shared.get("backoff_until")
        if until and until > dt_util.utcnow().timestamp():
            return until
        return None

    def controlled(self) -> list[str]:
        """The entities the rule drives: operated by hand, the rule steps back (`manual_backoff`)."""
        return []

    def watch_manual(self) -> None:
        """Follow the driven entities when the rule steps back on manual control (called after async_start)."""
        if self.cfg.get("manual_backoff"):
            self.track(self.controlled(), self._on_manual)

    @callback
    def _on_manual(self, event: Event) -> None:
        old, new = changed(event)
        if old is None or new is None or old.state == new.state:
            return
        if new.state in UNAVAILABLE or old.state in UNAVAILABLE or not self.takes_over(new.state):
            return
        ctx = new.context
        # Ours (also a late report of our own action), or an automation / script (a parent context): not by hand.
        if self.manager.ours(ctx) or ctx.parent_id is not None or self.manager.acted_recently(new.entity_id):
            return
        how = self.cfg.get("manual_from") or self.manual_default
        # `physical`: only the device itself (no user behind the change: not the app, not the dashboard);
        # `user`: only a person through Home Assistant (a device cutting out by itself is not by hand).
        if (how == "physical" and ctx.user_id is not None) or (how == "user" and ctx.user_id is None):
            return
        until = dt_util.utcnow().timestamp() + self.cfg["manual_backoff"].total_seconds()
        self.shared["backoff_until"] = until
        self.shared["backoff_entity"] = new.entity_id
        local = dt_util.as_local(dt_util.utc_from_timestamp(until)).strftime("%H:%M")
        self.log("backoff", f"{self.friendly(new.entity_id)} · {local}", "ok")
        self.manager.save()
        self.manager.update()

    def takes_over(self, _state: str) -> bool:
        """Switched to `_state` by hand, an entity is taken over: the rule steps back."""
        return True

    def why_not(self) -> str | None:
        """Why the rule does not act now: master, disabled, snoozed, backoff, a respected condition, conditions."""
        if not self.manager.master:
            return BLOCK_MASTER
        if not self.enabled:
            return BLOCK_DISABLED
        if self.snoozed_until:
            return BLOCK_SNOOZED
        if self.backoff_until:
            return BLOCK_BACKOFF
        if blocked := self.manager.blocked_by(self.respect):
            return blocked
        if not self.conditions_hold():
            return BLOCK_CONDITIONS
        return None

    def skip(self, detail: str = "") -> None:
        """A journal entry for an action not done, with the reason (the journal's "why")."""
        reason = self.why_not()
        self.log("skipped", " · ".join(x for x in (detail, reason) if x), "skipped")

    # ---------- lifecycle ----------
    async def async_start(self) -> None:
        """Subscribe to what the rule watches (subclasses call super last)."""

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    # ---------- gates ----------
    def active(self) -> bool:
        """The rule may act now: master switch on, enabled, not snoozed nor stepping back, no condition stopping it."""
        if not self.manager.master or not self.enabled or self.snoozed_until or self.backoff_until:
            return False
        return self.manager.blocked_by(self.respect) is None and self.conditions_hold()

    def in_windows(self) -> bool:
        """Now within the rule's `windows` (none: always)."""
        from ..manager import in_window

        windows = self.cfg.get("windows") or []
        now = dt_util.now()
        return not windows or any(in_window(now, w["start"], w["end"]) for w in windows)

    def muted(self) -> bool:
        """Quiet hours (when respected): no light, no sound — notifications only."""
        return self.manager.muted(self.respect)

    # ---------- dry run ----------
    def _scope(self, action: Callable[..., Any]) -> Callable[..., Any]:
        """`action` run as this rule in dry run (no-op when the rule is not): keeps it a callback or a coroutine."""
        if not self.dry_run:
            return action
        if _is_coroutine(action):

            async def run(*args: Any, **kwargs: Any) -> Any:
                token = DRY_RUN.set(self)
                try:
                    return await action(*args, **kwargs)
                finally:
                    DRY_RUN.reset(token)

            return run

        @callback
        def run_callback(*args: Any, **kwargs: Any) -> Any:
            token = DRY_RUN.set(self)
            try:
                return action(*args, **kwargs)
            finally:
                DRY_RUN.reset(token)

        return run_callback

    def would(self, what: str, detail: str = "") -> None:
        """Dry run: what the rule would have done, in the journal."""
        self.log("would_call", f"{what} · {detail}" if detail else what, RESULT_DRY)

    # ---------- helpers ----------
    def track(self, entities: Iterable[str], action: Callable[[Event], Any]) -> None:
        entities = [e for e in entities if e]
        if entities:
            self._unsubs.append(async_track_state_change_event(self.hass, entities, self._scope(action)))

    def every(self, seconds: float, action: Callable[[datetime], Any]) -> None:
        """`action` every `seconds`. Home Assistant does not wait for a run to end before the next one: a run still
        going (a slow device answering a service call) makes the next one skip, so two runs never act at once."""
        if _is_coroutine(action):
            running = False

            async def exclusive(now: datetime) -> None:
                nonlocal running
                if running:
                    return
                running = True
                try:
                    await action(now)
                finally:
                    running = False

            job: Callable[[datetime], Any] = exclusive
        else:
            job = action
        self._unsubs.append(async_track_time_interval(self.hass, self._scope(job), timedelta(seconds=seconds)))

    def later(self, seconds: float, action: Callable[[datetime], Any]) -> CALLBACK_TYPE:
        """`action` once, in `seconds`. Once it has run, it leaves the rule's listeners (a busy rule would pile them
        up for as long as Home Assistant runs)."""
        scoped = self._scope(action)
        handle: list[CALLBACK_TYPE] = []

        def forget() -> None:
            if handle and handle[0] in self._unsubs:
                self._unsubs.remove(handle[0])

        if _is_coroutine(action):

            async def fire(now: datetime) -> Any:
                forget()
                return await scoped(now)

        else:

            @callback
            def fire(now: datetime) -> Any:
                forget()
                return scoped(now)

        unsub = async_call_later(self.hass, seconds, fire)
        handle.append(unsub)
        self._unsubs.append(unsub)
        return unsub

    def at(self, when: Any, action: Callable[[datetime], Any]) -> None:
        """Every day at `when` (a time of day)."""
        self._unsubs.append(
            async_track_time_change(
                self.hass, self._scope(action), hour=when.hour, minute=when.minute, second=when.second
            )
        )

    def listen(self, event_type: str, action: Callable[[Event], Any]) -> None:
        """An event of the bus."""
        self._unsubs.append(self.hass.bus.async_listen(event_type, self._scope(action)))

    def cancel_later(self, unsub: CALLBACK_TYPE | None) -> None:
        if unsub is None:
            return
        unsub()
        if unsub in self._unsubs:
            self._unsubs.remove(unsub)

    def state(self, entity: str | None) -> State | None:
        return self.hass.states.get(entity) if entity else None

    def value(self, entity: str | None) -> str | None:
        st = self.state(entity)
        return st.state if st else None

    def number(self, entity: str | None) -> float | None:
        try:
            return float(self.value(entity))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    def targets(self) -> list[str]:
        """entity_id plus the entities carrying `label` (by id or name)."""
        out = list(self.cfg.get("entity_id") or [])
        label = self.cfg.get("label")
        if label:
            registry = lr.async_get(self.hass)
            found = registry.async_get_label(label) or next(
                (lb for lb in registry.async_list_labels() if lb.name.casefold() == label.casefold()), None
            )
            if found:
                out.extend(e.entity_id for e in async_entries_for_label(async_get_er(self.hass), found.label_id))
        return list(dict.fromkeys(out))

    def log(self, action: str, detail: str = "", result: str = "ok") -> None:
        """A journal entry. In dry run, what went "ok" is what would have been done."""
        if self.dry_run and result == "ok" and action != "test":
            result = RESULT_DRY
        self.last_run = dt_util.utcnow().timestamp()
        if action not in NOT_COUNTED and result in ("ok", "active"):
            stats = self.stats()
            stats["count"] += 1
            stats["last"] = self.last_run
        self.manager.log(self, action, detail, result)

    # ---------- statistics ----------
    def stats(self) -> dict[str, Any]:
        """How many times the rule acted, and the energy it kept from being used (kWh, an estimate), since `since`."""
        stats = self.shared.setdefault("stats", {})
        stats.setdefault("count", 0)
        stats.setdefault("kwh", 0.0)
        stats.setdefault("since", dt_util.utcnow().timestamp())
        return stats

    def saving_start(self, entity: str, watts: float | None) -> None:
        """`entity` was cut while drawing `watts`: the energy it does not use from now on counts as saved."""
        if watts is None or watts <= 0 or self.dry_run:
            return
        self.shared.setdefault("savings", {})[entity] = {"ts": dt_util.utcnow().timestamp(), "watts": watts}

    def saving_end(self, entity: str, now: float | None = None) -> None:
        """`entity` is back on (or the cut lasted SAVING_CAP): what it did not use goes to the statistics."""
        cut = self.shared.get("savings", {}).pop(entity, None)
        if not cut:
            return
        now = now or dt_util.utcnow().timestamp()
        hours = max(0.0, min(now - cut["ts"], SAVING_CAP)) / 3600
        kwh = cut["watts"] * hours / 1000
        self.stats()["kwh"] = round(self.stats()["kwh"] + kwh, 4)
        self.manager.add_saving(kwh)

    def savings_tick(self) -> None:
        """Close the cuts that reached SAVING_CAP, and those whose entity is back on."""
        now = dt_util.utcnow().timestamp()
        for entity, cut in list(self.shared.get("savings", {}).items()):
            if now - cut["ts"] >= SAVING_CAP or self.value(entity) == "on":
                self.saving_end(entity, now)

    def friendly(self, entity: str | None) -> str:
        st = self.state(entity)
        return (st.attributes.get("friendly_name") if st else None) or (entity or "")

    # Buttons of the rule's notifications (Companion app), when the settings' and the rule's notify_actions allow.
    notify_buttons: tuple[str, ...] = ()

    def buttons(self) -> tuple[str, ...]:
        """The buttons the rule's notifications carry (none when the rule's notify_actions is off)."""
        return self.notify_buttons if self.cfg.get("notify_actions", True) else ()

    def alert_active(self) -> bool:
        """A notification of the rule still calls for an answer: its buttons do nothing otherwise (a late tap)."""
        return self.current_state() == ST_ALERT

    def can_fix(self) -> bool:
        """The notification's "fix" may run now (departure_check: only while the house is still empty)."""
        return True

    async def notify(
        self,
        title: str | None,
        message: str,
        critical: bool = False,
        *,
        image: str | None = None,
        extra: dict[str, Any] | None = None,
        buttons: bool = True,
        about: str = "",
        **variables: Any,
    ) -> bool:
        """Notify with the rule's target, picture (or `image`), icon and link; `message` may be a template.

        `extra`: more notification data (progress bar, sticky...), merged under the rule's own `data`.
        `about`: what it is about, when the rule has several at once: each stays, replaced by its own next one only."""
        from ..manager import deep_merge

        message = self.render(message, variables)
        options: dict[str, Any] = {**self.cfg, "image": image} if image and not self.cfg.get("image") else self.cfg
        if extra:
            options = {**options, "data": deep_merge(extra, self.cfg.get("data") or {})}
        target = self.target()
        # Where it went, for taking it back later: the quiet hours may have started or ended meanwhile.
        self.data[NOTIFIED_TO + about] = self.manager.notify_service(target)
        return await self.manager.notify(
            target,
            title or self.name,
            message,
            critical,
            tag=f"{DOMAIN}_{self.id}{about}",
            options=options,
            rule=self,
            buttons=self.buttons() if buttons else (),
        )

    def target(self) -> str | None:
        """The rule's notification target now (its quiet-hours one while they run)."""
        quiet = self.cfg.get("quiet_notify") if self.manager.quiet() else None
        return quiet or self.cfg.get("notify")

    async def clear_notification(self, about: str = "") -> None:
        """Take the rule's last notification back (off the phones, resolved in Notify Hub), where it was sent."""
        target = self.data.pop(NOTIFIED_TO + about, None) or self.target()
        await self.manager.clear_notification(target, f"{DOMAIN}_{self.id}{about}")

    async def stop_alert_notification(self, alerting: bool) -> None:
        """The rule stops (edited, disabled, removed) while its alert is on: its notification goes too, or nothing
        would end it. Kept when Home Assistant stops: the rule alerts again at the next start if it still has to."""
        if alerting and not self.hass.is_stopping:
            await self.clear_notification()

    def render(self, text: str, variables: dict[str, Any]) -> str:
        """A message with `{{ … }}` / `{% … %}`: rendered with the rule's variables; the raw text if it fails."""
        if "{{" not in text and "{%" not in text:
            return text
        values = {"rule": self.name, "detail": self.detail, **variables}
        try:
            return str(Template(text, self.hass).async_render(values, parse_result=False))
        except TemplateError as err:
            _LOGGER.warning("%s: message template failed: %s", self.id, err)
            return text

    async def async_setup_conditions(self) -> None:
        """Build the rule's `conditions` (Home Assistant conditions) before it starts."""
        self._conditions = None
        if not self.cfg.get("conditions"):
            return
        try:
            config = await condition.async_validate_conditions_config(self.hass, self.cfg["conditions"])
            self._conditions = await condition.async_conditions_from_config(self.hass, config, _LOGGER, self.name)
        except Exception as err:  # noqa: BLE001 - invalid conditions keep the rule from acting
            _LOGGER.warning("%s: invalid conditions, the rule will not act: %s", self.id, err)
            self._conditions = lambda _variables: False

    def conditions_hold(self) -> bool:
        checker = self._conditions
        if checker is None:
            return True
        try:
            return bool(checker({}))
        except Exception as err:  # noqa: BLE001 - a broken condition stops the rule, never the integration
            _LOGGER.warning("%s: conditions failed: %s", self.id, err)
            return False

    # ---------- what the rule shows ----------
    def current_state(self) -> str:
        """The rule's state when it is enabled and not snoozed (subclasses refine)."""
        return ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {}

    def timers(self) -> list[dict[str, Any]]:
        return []

    def cycle(self) -> dict[str, Any] | None:
        """cycle_done: the cycle running now (see CycleDone)."""
        return None

    def lit_room(self) -> dict[str, Any] | None:
        """presence_light: the room it keeps lit (see PresenceLight)."""
        return None

    def status(self) -> dict[str, Any]:
        if not self.enabled:
            state = ST_DISABLED
        elif self.snoozed_until:
            state = ST_SNOOZED
        elif self.backoff_until:
            state = ST_BACKOFF
        else:
            state = self.current_state()
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "state": state,
            "detail": self.detail,
            "blocked": BLOCK_MASTER if not self.manager.master else self.manager.blocked_by(self.respect),
            "snoozed_until": self.snoozed_until,
            "backoff_until": self.backoff_until,
            "backoff_entity": self.shared.get("backoff_entity") if self.backoff_until else None,
            "last_run": self.last_run or self.shared.get("last_run"),
            "dry_run": self.dry_run,
            "stats": dict(self.stats()),
            "attributes": self.attributes(),
        }

    # ---------- user actions ----------
    async def async_test(self) -> None:
        """The panel's / button's Test: run the rule's action once."""
        self.log("test", "no test action for this rule type", "skipped")

    async def async_quiet(self) -> None:
        """The master switch went off: end the alert running now (lights, sound, escalation). What a rule cut or
        holds for safety (a leak's appliances) stays as it is."""
        if self.current_state() == ST_ALERT:
            await self.async_acknowledge()

    async def async_cancel(self) -> None:
        """Stop what the rule is doing (alert, timer...)."""

    async def async_acknowledge(self) -> None:
        await self.async_cancel()

    async def async_removed(self) -> None:
        """The rule was deleted or renamed (not restarted): put back what it still holds."""

    async def async_fix(self) -> None:
        """The "fix" button of a notification: put things right (departure_check turns off what was left on)."""
        await self.async_acknowledge()


def _is_coroutine(action: Callable[..., Any]) -> bool:
    """A coroutine function, also behind functools.partial."""
    while isinstance(action, partial):
        action = action.func
    return inspect.iscoroutinefunction(action)


@callback
def changed(event: Event) -> tuple[State | None, State | None]:
    return event.data.get("old_state"), event.data.get("new_state")


def is_on(st: State | None, to: str = "on") -> bool:
    return bool(st and st.state == to)
