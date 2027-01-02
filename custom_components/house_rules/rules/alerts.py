"""sensor_flash (lights flash while a sensor is triggered, with escalation), sensor_chime and leak_guard."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.const import STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, State, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from ..const import LEAK_GUARD, SENSOR_CHIME, SENSOR_FLASH, ST_ALERT, ST_ARMED, ST_IDLE, ST_WAITING, TICK
from .base import UNAVAILABLE, Rule, changed

_LOGGER = logging.getLogger(__name__)

RATES = {"1hz": 0.5, "2hz": 0.25, "pulse": 1.0}
COLOR_MODES = {"hs", "xy", "rgb", "rgbw", "rgbww"}
SNAPSHOT_ATTRS = ("brightness", "rgb_color", "color_temp_kelvin", "hs_color", "xy_color", "effect")


class Flasher:
    """Flashes lights in a colour until stopped, then puts them back as they were (or off)."""

    def __init__(self, rule: Rule, lights: list[str], color: list[int], rate: str, restore: bool) -> None:
        self.rule = rule
        self.lights = lights
        self.color = color
        self.rate = rate
        self.restore = restore
        self.snapshot: dict[str, State | None] = {}
        self.task: asyncio.Task | None = None
        # Dry run: one journal entry per flash, not one per on/off (two a second, the journal gone in minutes).
        self.dry = False

    @property
    def running(self) -> bool:
        return self.dry or (self.task is not None and not self.task.done())

    def start(self) -> None:
        if self.running or not self.lights:
            return
        if self.rule.dry_run:
            self.dry = True
            self.rule.would("light.flash", ", ".join(self.lights))
            return
        self.snapshot = {light: self.rule.state(light) for light in self.lights}
        self.task = self.rule.hass.async_create_background_task(self._loop(), f"house_rules flash {self.rule.id}")

    async def _loop(self) -> None:
        call = self.rule.manager.call
        half = RATES.get(self.rate, 0.5)
        while True:
            if self.rule.muted():
                await asyncio.sleep(30)
                continue
            extra: dict[str, Any] = {"brightness": 255}
            if self.rate == "pulse":
                extra["transition"] = half
            colour, plain = self.split()
            if colour:
                await call("light", "turn_on", {"entity_id": colour, "rgb_color": self.color, **extra})
            if plain:
                await call("light", "turn_on", {"entity_id": plain, **extra})
            await asyncio.sleep(half)
            off: dict[str, Any] = {"entity_id": self.lights}
            if self.rate == "pulse":
                off["transition"] = half
            await call("light", "turn_off", off)
            await asyncio.sleep(half)

    def split(self) -> tuple[list[str], list[str]]:
        """Lights that take a colour, and the others (brightness only: no failing call at every flash)."""
        colour, plain = [], []
        for light in self.lights:
            st = self.rule.state(light)
            modes = set(st.attributes.get("supported_color_modes") or []) if st else set()
            (colour if modes & COLOR_MODES or not st else plain).append(light)
        return colour, plain

    async def stop(self) -> None:
        self.dry = False
        if self.task is None:
            return
        self.task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self.task
        self.task = None
        call = self.rule.manager.call
        for light, before in self.snapshot.items():
            if self.restore and before is not None and before.state == "on":
                params = {k: before.attributes[k] for k in SNAPSHOT_ATTRS if before.attributes.get(k) is not None}
                if "color_temp_kelvin" in params:
                    params.pop("rgb_color", None)
                    params.pop("hs_color", None)
                    params.pop("xy_color", None)
                elif "rgb_color" in params:
                    params.pop("hs_color", None)
                    params.pop("xy_color", None)
                await call("light", "turn_on", {"entity_id": light, **params})
            else:
                await call("light", "turn_off", {"entity_id": light})


class Trigger:
    """A `trigger:` block: entity in a state (optionally from another, for a while)."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        self.entity: str = cfg["entity_id"]
        self.to: str = cfg.get("to", "on")
        self.from_: str | None = cfg.get("from")
        self.for_: float = cfg["for"].total_seconds() if cfg.get("for") else 0.0

    def entered(self, old: State | None, new: State | None) -> bool:
        if not new or new.state != self.to:
            return False
        if old is not None and old.state == self.to:
            return False
        return self.from_ is None or (old is not None and old.state == self.from_)

    def left(self, new: State | None) -> bool:
        return not new or new.state != self.to


def flash_test(rule: SensorFlash | LeakGuard) -> None:
    """The Test of an alert rule: its lights flash for 6 s, or on if a real alert started meanwhile."""
    rule.flasher.start()
    rule.log("test", "flash 6 s", "ok")

    async def stop(_now: datetime) -> None:
        if not rule.alerting:
            await rule.flasher.stop()

    rule.later(6, stop)


class SensorFlash(Rule):
    """While the trigger holds: lights flash; escalation steps (chime, notification) follow after their delay."""

    type = SENSOR_FLASH
    notify_buttons = ("ack", "snooze")

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.trigger = Trigger(self.cfg["trigger"])
        self.flasher = Flasher(self, self.cfg["lights"], self.cfg["color"], self.cfg["rate"], self.cfg["restore"])
        self.since: float | None = None
        self.alerting = False
        self.level = 0
        self._pending: list[CALLBACK_TYPE] = []

    async def async_start(self) -> None:
        self.track([self.trigger.entity], self._on_change)
        st = self.state(self.trigger.entity)
        if st and st.state == self.trigger.to and self.trigger.from_ is None:
            elapsed = dt_util.utcnow().timestamp() - st.last_changed.timestamp()
            self._arm(st.last_changed.timestamp(), max(0.0, self.trigger.for_ - elapsed))

    async def async_stop(self) -> None:
        await self.flasher.stop()
        await self.stop_alert_notification(self.alerting)
        await super().async_stop()

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if self.trigger.entered(old, new):
            self._arm(dt_util.utcnow().timestamp(), self.trigger.for_)
        elif self.trigger.left(new) and (self.since is not None):
            self.hass.async_create_task(self._end("cleared"))

    def _arm(self, since: float, wait: float) -> None:
        self.since = since
        self._pending.append(self.later(wait, self._start))
        for index, step in enumerate(self.cfg["escalation"]):
            delay = max(0.0, since + step["after"].total_seconds() - dt_util.utcnow().timestamp())
            self._pending.append(self.later(delay, partial(self._escalate, index)))
        self.manager.update()

    async def _start(self, _now: datetime) -> None:
        if not self.active():
            self.skip(self.friendly(self.trigger.entity))
            return
        self.alerting, self.level = True, 1
        self.detail = self.friendly(self.trigger.entity)
        self.flasher.start()  # waits out the quiet hours by itself
        if self.cfg.get("message"):
            await self.notify(None, self.cfg["message"], self.cfg.get("critical", False), entity=self.detail)
        self.log("alert", f"{self.detail} · {', '.join(self.friendly(x) for x in self.cfg['lights'])}", "active")

    async def _escalate(self, index: int, _now: datetime) -> None:
        if not self.alerting:
            return
        self.level = index + 2
        await escalate(self, self.cfg["escalation"][index], self.level, entity=self.detail)

    async def _end(self, why: str) -> None:
        for unsub in self._pending:
            self.cancel_later(unsub)
        self._pending.clear()
        was = self.alerting
        self.alerting, self.level, self.since = False, 0, None
        await self.flasher.stop()
        if was:
            # The alert is over: its notification goes too, so no reminder says it still is.
            await self.clear_notification()
            self.log("cleared" if why == "cleared" else "acknowledged", self.detail, "ok")
        self.detail = ""
        self.manager.update()

    async def async_cancel(self) -> None:
        await self._end("acknowledged")

    async def async_test(self) -> None:
        """Flash for 6 s (returns at once; the flash stops by itself unless a real alert started meanwhile)."""
        flash_test(self)

    def current_state(self) -> str:
        if self.alerting:
            return ST_ALERT
        return ST_WAITING if self.since is not None else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {
            "trigger": self.trigger.entity,
            "lights": self.cfg["lights"],
            "since": self.since,
            "level": self.level,
            "levels": 1 + len(self.cfg["escalation"]),
            "escalation": [
                {"after": s["after"].total_seconds(), "chime": s.get("chime"), "notify": s.get("notify")}
                for s in self.cfg["escalation"]
            ],
        }


# How long a sleeping or disconnected player is given to come back after turn_on.
WAKE_TIMEOUT = 10.0


def _ready(st: State | None) -> bool:
    """Whether the player is on and answering: volume_set needs it, and wake() waits for it."""
    return st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, STATE_OFF)


async def wake(rule: Rule, player: str) -> State | None:
    """Turn a player that is off or unavailable on, and wait for it to come back. Returns its state.

    One still off after the whole wait is remembered until the next restart: it is no longer waited for."""
    st = rule.state(player)
    if st is None or _ready(st):
        return st
    known = rule.manager.stays_off
    if st.state == STATE_OFF and player in known:
        await rule.manager.call("media_player", "turn_on", {"entity_id": player}, blocking=False)
        return rule.state(player)
    done = asyncio.Event()

    @callback
    def _changed(event: Event) -> None:
        if _ready(event.data.get("new_state")):
            done.set()

    @callback
    def _timeout(_now: datetime) -> None:
        done.set()

    unsubs = [
        async_track_state_change_event(rule.hass, [player], _changed),
        async_call_later(rule.hass, WAKE_TIMEOUT, _timeout),
    ]
    try:
        await rule.manager.call("media_player", "turn_on", {"entity_id": player}, blocking=False)
        if not _ready(rule.state(player)):
            await done.wait()
    finally:
        for unsub in unsubs:
            unsub()
    after = rule.state(player)
    # Off from start to end: one that was unavailable may only be slow. In dry run, turn_on was not sent.
    if not rule.dry_run and st.state == STATE_OFF and after is not None and after.state == STATE_OFF:
        known.add(player)
    return after


def _reachable(st: State | None) -> bool:
    """A player that stays off can still play: a HomePod reads off while connected, and turn_on doesn't change it."""
    return st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)


async def play(
    rule: Rule, player: str, media: str | None, script: str | None, volume: float | None = None, duration: float = 20.0
) -> bool:
    """Play a sound on a media player (or run a script), at a volume restored afterwards. Never raises."""
    manager = rule.manager
    st = await wake(rule, player)
    ready = _ready(st)
    before = st.attributes.get("volume_level") if ready else None
    if volume is not None and ready:
        await manager.call("media_player", "volume_set", {"entity_id": player, "volume_level": volume})
    if script and rule.state(script) is None:
        # script.turn_on accepts a missing script without an error: the journal would say the sound was played.
        _LOGGER.warning("%s: %s does not exist, no sound played", rule.id, script)
        ok = False
    elif script:
        ok = await manager.call("script", "turn_on", {"entity_id": script}, blocking=False)
    elif media and _reachable(st):
        ok = await manager.call(
            "media_player",
            "play_media",
            {"entity_id": player, "media_content_id": media, "media_content_type": "music"},
            blocking=False,
        )
    else:
        ok = False
    if volume is not None and before is not None:

        async def restore(_now: datetime) -> None:
            await manager.call("media_player", "volume_set", {"entity_id": player, "volume_level": before})

        rule.later(duration, restore)
    return ok


async def escalate(rule: Rule, step: dict[str, Any], level: int, **variables: Any) -> None:
    """One step of an escalation: its sound (not in the quiet hours), its notification, a journal entry."""
    if step.get("chime") and not rule.muted():
        await play(rule, step["chime"], step.get("media"), None)
    if step.get("notify"):
        await rule.notify(
            None,
            step.get("message") or rule.cfg.get("message") or rule.detail,
            step["notify"] == "critical",
            level=level,
            **variables,
        )
    rule.log("escalation", f"{rule.detail} · level {level}", "active")
    rule.manager.update()


class SensorChime(Rule):
    """A sound when the trigger is entered, within the time windows."""

    type = SENSOR_CHIME

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.trigger = Trigger({"from": "off", **self.cfg["trigger"]})

    async def async_start(self) -> None:
        self.track([self.trigger.entity], self._on_change)

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if self.trigger.entered(old, new):
            self.hass.async_create_task(self._ring())

    async def _ring(self, test: bool = False) -> None:
        if not test and (not self.active() or self.muted() or not self.in_windows()):
            self.skip(self.friendly(self.trigger.entity))
            return
        ok = await play(
            self,
            self.cfg["media_player"],
            self.cfg.get("media"),
            self.cfg.get("script"),
            self.cfg.get("volume"),
            self.cfg["duration"].total_seconds(),
        )
        self.log("chime", f"{self.friendly(self.cfg['media_player'])}", "ok" if ok else "failed")

    async def async_test(self) -> None:
        await self._ring(test=True)

    def current_state(self) -> str:
        return ST_ARMED if self.in_windows() else ST_IDLE

    def attributes(self) -> dict[str, Any]:
        return {
            "trigger": self.trigger.entity,
            "media_player": self.cfg["media_player"],
            "in_window": self.in_windows(),
        }


class LeakGuard(Rule):
    """A leak: cut the appliances (and keep them from being turned back on), flash, ring and notify."""

    type = LEAK_GUARD
    notify_buttons = ("ack",)

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.flasher = Flasher(self, self.cfg["lights"], [255, 0, 0], "2hz", True)
        self.wet: list[str] = []
        self.alerting = False
        self._uncut: list[str] = []  # Still to turn off: the call failed, or the device could not be reached.
        self._skipped = False
        self._lock = asyncio.Lock()  # A leak and its end, close together, are handled one after the other.

    async def async_start(self) -> None:
        self.track(self.cfg["sensors"], self._on_change)
        self.every(TICK, self._tick)
        self._look()

    async def async_stop(self) -> None:
        await self.flasher.stop()
        for entity in self.cfg["cut"]:
            self.manager.unblock(entity, self.id)
        await self.stop_alert_notification(self.alerting)
        await super().async_stop()

    def _wet_now(self) -> list[str]:
        """The wet sensors. One lost while wet (drowned, its battery flat) is not dry: wet until it says otherwise."""
        lost = (None, *UNAVAILABLE)
        return [s for s in self.cfg["sensors"] if (value := self.value(s)) == "on" or (s in self.wet and value in lost)]

    @callback
    def _on_change(self, _event: Event) -> None:
        self._look()

    @callback
    def _look(self) -> None:
        """What the sensors say now: a leak starts, spreads or ends."""
        before, self.wet = self.wet, self._wet_now()
        if not self.wet:
            self._skipped = False
            if self.alerting:
                self.alerting = False
                self.hass.async_create_task(self._dry())
        elif self.alerting:
            if self.wet != before:
                self.detail = self._where()
                self.manager.update()
        elif self.active():
            self.alerting = True
            self.hass.async_create_task(self._leak())
        elif not self._skipped:
            # The rule may not act: the journal says why, once. It acts as soon as it may, while it is still wet.
            self._skipped = True
            self.skip(self._where())

    def _where(self) -> str:
        return ", ".join(self.friendly(s) for s in self.wet)

    async def _tick(self, _now: datetime) -> None:
        self._look()
        if self._uncut and self.alerting:
            async with self._lock:
                late = [e for e in list(self._uncut) if self.alerting and await self._cut(e)]
            if late:
                self.log("cut", ", ".join(map(self.friendly, late)), "ok")

    async def _cut(self, entity: str) -> bool:
        """Turn an appliance off; one that is not is tried again at each tick, for as long as it is wet."""
        ok = await self.manager.call("homeassistant", "turn_off", {"entity_id": entity})
        # Home Assistant says nothing of a device it cannot reach: the call did nothing.
        ok = ok and self.value(entity) not in UNAVAILABLE
        if ok and entity in self._uncut:
            self._uncut.remove(entity)
        elif not ok and entity not in self._uncut:
            self._uncut.append(entity)
        return ok

    async def _leak(self) -> None:
        async with self._lock:
            where = self.detail = self._where()
            self._uncut.clear()
            for entity in self.cfg["cut"]:
                self.manager.block(entity, self.id)
            done = [e for e in self.cfg["cut"] if await self._cut(e)]
            self.flasher.start()
            if not self.muted() and self.cfg.get("chime"):
                await play(self, self.cfg["chime"], self.cfg.get("media"), None)
            await self.notify(None, self.cfg.get("message") or where, self.cfg.get("critical", True), sensors=where)
            self.log("leak", f"{where} · {len(done)} cut", "active")
            if self._uncut:
                self.log("cut_failed", ", ".join(map(self.friendly, self._uncut)), "failed")

    async def _dry(self) -> None:
        async with self._lock:
            if self.alerting:
                return  # Wet again meanwhile.
            await self.flasher.stop()
            self._uncut.clear()
            for entity in self.cfg["cut"]:
                self.manager.unblock(entity, self.id)
            await self.clear_notification()
            self.log("dry", self.detail, "ok")
            self.detail = ""

    async def async_cancel(self) -> None:
        await self.flasher.stop()

    async def async_test(self) -> None:
        """Flash for 6 s (returns at once; the flash stops by itself unless a real alert started meanwhile)."""
        flash_test(self)

    def current_state(self) -> str:
        return ST_ALERT if self.alerting else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {"sensors": self.cfg["sensors"], "wet": self.wet, "cut": self.cfg["cut"], "not_cut": list(self._uncut)}
