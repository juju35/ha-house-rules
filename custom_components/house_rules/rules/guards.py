"""cold_guard (fridge / freezer too warm or left open) and doorbell (someone rang)."""

from __future__ import annotations

from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, callback
from homeassistant.util import dt as dt_util

from ..const import COLD_GUARD, DOORBELL, ST_ACTIVE, ST_ALERT, ST_ARMED, ST_WAITING, TICK
from .alerts import Flasher, Trigger, escalate, play
from .base import UNAVAILABLE, Rule, changed


class ColdGuard(Rule):
    """Too warm for `for` (above `above`), or the door open for `door_for`: flash, ring, notify, then escalate."""

    type = COLD_GUARD
    notify_buttons = ("ack", "snooze")

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.flasher = Flasher(self, self.cfg["lights"], self.cfg["color"], "1hz", True)
        self.warm_since: float | None = None
        self.open_since: float | None = None
        self.reason: str | None = None  # "temperature" / "door" while alerting
        self.acknowledged = False
        self.level = 0
        self._pending: list[CALLBACK_TYPE] = []

    async def async_start(self) -> None:
        self.track([self.cfg.get("temperature"), self.cfg.get("door")], self._on_change)
        if (door := self.cfg.get("door")) and (st := self.state(door)) and st.state == "on":
            self.open_since = st.last_changed.timestamp()
        self._measure()
        self.every(TICK, self._tick)

    async def async_stop(self) -> None:
        await self.flasher.stop()
        await self.stop_alert_notification(self.reason is not None)
        await super().async_stop()

    def temperature(self) -> float | None:
        return self.number(self.cfg.get("temperature"))

    def _measure(self) -> None:
        """Start / stop the clocks of what is wrong (the alert itself waits for the tick)."""
        now = dt_util.utcnow().timestamp()
        temp = self.temperature()
        if temp is not None and self.cfg.get("temperature"):
            limit = self.cfg["above"] - (self.cfg["hysteresis"] if self.reason == "temperature" else 0)
            self.warm_since = (self.warm_since or now) if temp > limit else None
        if door := self.cfg.get("door"):
            if self.value(door) == "on":
                self.open_since = self.open_since or now
            elif self.value(door) not in UNAVAILABLE:
                self.open_since = None

    @callback
    def _on_change(self, _event: Event) -> None:
        self._measure()
        self.hass.async_create_task(self._evaluate())

    async def _tick(self, _now: datetime) -> None:
        self._measure()
        await self._evaluate()

    def _wrong(self) -> str | None:
        """What is wrong now, long enough to alert."""
        now = dt_util.utcnow().timestamp()
        if self.warm_since is not None and now - self.warm_since >= self.cfg["for"].total_seconds():
            return "temperature"
        if self.open_since is not None and now - self.open_since >= self.cfg["door_for"].total_seconds():
            return "door"
        return None

    async def _evaluate(self) -> None:
        wrong = self._wrong()
        if wrong and self.reason is None:
            await self._alert(wrong)
        elif wrong is None and self.reason is not None and self.warm_since is None and self.open_since is None:
            await self._end("cleared")
        self.manager.update()

    def _what(self, reason: str) -> str:
        if reason == "temperature":
            temp = self.temperature()
            return self.friendly(self.cfg["temperature"]) + (f" {temp:g}°" if temp is not None else "")
        return self.friendly(self.cfg["door"])

    async def _alert(self, reason: str) -> None:
        if not self.active():
            return
        self.reason, self.level, self.acknowledged = reason, 1, False
        self.detail = self._what(reason)
        self.flasher.start()
        if self.cfg.get("chime") and self.cfg.get("media") and not self.muted():
            await play(self, self.cfg["chime"], self.cfg["media"], None)
        await self.notify(
            None,
            self.cfg.get("message") or self.detail,
            self.cfg["critical"] and reason == "temperature",
            reason=reason,
            temperature=self.temperature(),
        )
        for index, step in enumerate(self.cfg["escalation"]):
            self._pending.append(self.later(step["after"].total_seconds(), partial(self._escalate, index)))
        self.log("alert", f"{reason} · {self.detail}", "active")

    async def _escalate(self, index: int, _now: datetime) -> None:
        if self.reason is None or self.acknowledged:
            return
        self.level = index + 2
        await escalate(
            self, self.cfg["escalation"][index], self.level, reason=self.reason, temperature=self.temperature()
        )

    async def _stop_alert(self) -> None:
        for unsub in self._pending:
            self.cancel_later(unsub)
        self._pending.clear()
        await self.flasher.stop()

    async def _end(self, why: str) -> None:
        await self._stop_alert()
        if self.reason is not None:
            await self.clear_notification()
            self.log(why, self.detail, "ok")
        self.reason, self.level, self.acknowledged, self.detail = None, 0, False, ""
        self.manager.update()

    def alert_active(self) -> bool:
        return self.reason is not None

    async def async_acknowledge(self) -> None:
        """Stop the light, the sound and the escalation; the rule alerts again only once it is back to normal."""
        if self.reason is None:
            return
        self.acknowledged = True
        await self._stop_alert()
        self.log("acknowledged", self.detail, "ok")
        self.manager.update()

    async def async_cancel(self) -> None:
        await self.async_acknowledge()

    async def async_test(self) -> None:
        """Flash for 6 s (the flash stops by itself unless a real alert started meanwhile)."""
        self.flasher.start()
        self.log("test", "flash 6 s", "ok")

        async def stop(_now: datetime) -> None:
            if self.reason is None:
                await self.flasher.stop()

        self.later(6, stop)

    def current_state(self) -> str:
        if self.reason is not None:
            return ST_WAITING if self.acknowledged else ST_ALERT
        return ST_WAITING if self.warm_since or self.open_since else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {
            "temperature": self.temperature(),
            "above": self.cfg.get("above"),
            "door": self.cfg.get("door"),
            "reason": self.reason,
            "acknowledged": self.acknowledged,
            "level": self.level,
            "levels": 1 + len(self.cfg["escalation"]),
        }


class Doorbell(Rule):
    """Someone rang: pause the players, flash the lights (of the occupied rooms too), ring, notify with the camera."""

    type = DOORBELL
    depends_on_rooms = True

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        # From off by default: a doorbell restored "on" at start-up is not a ring (as for sensor_chime).
        self.trigger = Trigger({"from": "off", **self.cfg["trigger"]})
        self.event_entity = self.trigger.entity.startswith("event.")
        self.last_ring: float | None = None
        self.paused: list[str] = []
        self.flasher: Flasher | None = None
        self._flash_end: CALLBACK_TYPE | None = None

    async def async_start(self) -> None:
        self.track([self.trigger.entity], self._on_change)

    async def async_stop(self) -> None:
        if self.flasher:
            await self.flasher.stop()
        await super().async_stop()

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if self.event_entity:
            # An event entity: each new timestamp is a ring (never the state restored at start-up).
            rang = new is not None and new.state not in UNAVAILABLE and old is not None and old.state not in UNAVAILABLE
            rang = rang and old.state != new.state
        else:
            rang = self.trigger.entered(old, new)
        if rang:
            self.hass.async_create_task(self.async_ring())

    def room_lights(self) -> list[str]:
        """The lights of the rule's rooms where someone is now."""
        out: list[str] = []
        for name in self.cfg["rooms"]:
            room = self.manager.rooms.get(name)
            if not room:
                continue
            presence = room.get("presence") or []
            sensors = [presence] if isinstance(presence, str) else presence
            if any(self.value(s) == "on" for s in sensors):
                out.extend(room.get("lights") or [])
                if room.get("light"):
                    out.append(room["light"])
        return out

    async def async_ring(self, test: bool = False) -> None:
        now = dt_util.utcnow().timestamp()
        if not test:
            if self.last_ring is not None and now - self.last_ring < self.cfg["cooldown"].total_seconds():
                return
            if not self.active():
                self.skip(self.friendly(self.trigger.entity))
                return
        self.last_ring = now
        done: list[str] = []
        await self._pause()
        if self.paused:
            done.append(f"{len(self.paused)} paused")
        lights = list(dict.fromkeys([*self.cfg["lights"], *self.room_lights()]))
        if lights and not self.muted():
            await self._flash(lights)
            done.append(f"{len(lights)} lights")
        if self.cfg.get("chime") and not self.muted():
            await play(
                self, self.cfg["chime"], self.cfg.get("media"), self.cfg.get("script"), self.cfg.get("volume"), 20.0
            )
            done.append("chime")
        camera = self.cfg.get("camera")
        image = f"/api/camera_proxy/{camera}" if camera else None
        await self.notify(None, self.cfg.get("message") or self.friendly(self.trigger.entity), image=image)
        self.log("rang", " · ".join(done) or self.friendly(self.trigger.entity), "ok")
        self.manager.update()

    async def _pause(self) -> None:
        playing = [p for p in self.cfg["pause"] if self.value(p) == "playing"]
        for player in playing:
            await self.manager.call("media_player", "media_pause", {"entity_id": player})
        self.paused = playing
        if playing and self.cfg.get("resume_after"):
            self.later(self.cfg["resume_after"].total_seconds(), self._resume)

    async def _resume(self, _now: datetime | None = None) -> None:
        for player in self.paused:
            # Still paused: nobody did anything with it meanwhile.
            if self.value(player) == "paused":
                await self.manager.call("media_player", "media_play", {"entity_id": player})
        self.paused = []

    async def _flash(self, lights: list[str]) -> None:
        if self.flasher and self.flasher.running:
            return
        self.flasher = Flasher(self, lights, self.cfg["color"], "2hz", True)
        self.flasher.start()
        self._flash_end = self.later(self.cfg["flash_for"].total_seconds(), self._stop_flash)

    async def _stop_flash(self, _now: datetime | None = None) -> None:
        self.cancel_later(self._flash_end)
        self._flash_end = None
        if self.flasher:
            await self.flasher.stop()
        self.manager.update()

    async def async_test(self) -> None:
        await self.async_ring(test=True)

    async def async_cancel(self) -> None:
        await self._stop_flash()

    async def async_quiet(self) -> None:
        await self._stop_flash()

    def current_state(self) -> str:
        return ST_ACTIVE if self.flasher and self.flasher.running else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {
            "trigger": self.trigger.entity,
            "last_ring": self.last_ring,
            "paused": list(self.paused),
            "camera": self.cfg.get("camera"),
        }
