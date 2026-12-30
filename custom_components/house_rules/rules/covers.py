"""cover_schedule: shutters, blinds and curtains closed in the evening, opened in the morning or on wake-up."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, time, timedelta
from typing import Any

from homeassistant.components.cover import CoverEntityFeature
from homeassistant.core import Event, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from ..const import COVER_SCHEDULE, ST_ACTIVE, ST_ARMED, ST_IDLE, ST_WAITING, WEEKDAYS
from .base import UNAVAILABLE, Rule, changed
from .rooms import find_room

_LOGGER = logging.getLogger(__name__)

CHECK = 30  # Seconds between two checks of the schedule (the entities it reads are followed at once).
SETTLE = 120  # Seconds a cover we moved may take to report its new state (not a move by hand).
# A closing on darkness only in the second half of the day (a dark morning is not an evening).
DARK_FROM = time(12, 0)
# Smart Comfort's targets of a cover: held closed for the sun / the wind, or put back after it (kept until its next
# decision, so a "restore" may be hours old).
SC_PLATFORM = "smart_comfort"
SC_HOLDING = frozenset({"shade", "shade_open", "wind"})
SC_RESTORE = "restore"
MOVING = ("opening", "closing")
# Smart Comfort's sensor may say it puts a cover back a little after the cover moved: a move of a cover it shades
# longer than this before it lets it go is a move by hand.
SC_LAG = 60


def _at(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=dt_util.get_default_time_zone())


class CoverSchedule(Rule):
    """The daily routine of a room's covers.

    Evening: closed at sunset (offset), at a time or when it gets dark, whichever comes first, never before
    `close.not_before`. Morning: opened at sunrise (offset) or at a time, whichever comes first, not before
    `open.not_before` (weekdays) / `open.not_before_weekend`; with `open.on_wake`, only once the room's presence turns
    off or a wake entity turns on (`open.latest` otherwise). The opening waits while a `hold_while` entity is on or the
    room has its nap; on a hot morning (`hot_above`) the covers stay closed for the day. A cover Smart Comfort holds
    closed for the sun is opened once it lets it go; in the evening, a cover Smart Comfort puts back after the sun is
    closed again. A cover moved by hand is left as it is until the next evening or morning. Each cover has its own
    switch (and optionally the user's `auto` entity) to pause the routine for it.
    """

    type = COVER_SCHEDULE
    depends_on_rooms = True

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._moved: dict[str, float] = {}
        self._sc: list[str] = []
        # When a cover Smart Comfort shaded at the closing moved while Smart Comfort still held it (by hand, or its own
        # restore reported late): told apart once Smart Comfort lets it go (see SC_LAG).
        self._moved_while_held: dict[str, float] = {}
        # The checks (every CHECK seconds and on each change it follows) one at a time.
        self._lock = asyncio.Lock()

    # ---------- configuration ----------
    @property
    def room_name(self) -> str | None:
        return self.cfg.get("room")

    @property
    def room(self) -> dict[str, Any]:
        found = find_room(self.manager.rooms, self.room_name)
        return found[1] if found else {}

    def cover_items(self) -> list[dict[str, Any]]:
        items = list(self.cfg.get("covers") or [])
        if not items:
            items = [{"entity_id": c} for c in self.room.get("covers") or []]
        return list({i["entity_id"]: i for i in items}.values())

    def covers(self) -> list[str]:
        return [i["entity_id"] for i in self.cover_items()]

    @property
    def close_cfg(self) -> dict[str, Any] | None:
        return self.cfg.get("close")

    @property
    def open_cfg(self) -> dict[str, Any] | None:
        return self.cfg.get("open")

    def illuminance(self) -> str | None:
        close = self.close_cfg or {}
        return close.get("illuminance") or self.room.get("illuminance")

    def presence(self) -> list[str]:
        if (self.open_cfg or {}).get("presence"):
            return list(self.open_cfg["presence"])
        presence = self.room.get("presence") or []
        return [presence] if isinstance(presence, str) else list(presence)

    # ---------- per-cover state (Store) ----------
    def _set(self, key: str) -> set[str]:
        return set(self.data.get(key) or [])

    def _store(self, key: str, values: set[str]) -> None:
        if values:
            self.data[key] = sorted(values)
        else:
            self.data.pop(key, None)
        self.manager.save()

    def paused(self, cover: str) -> bool:
        return cover in self._set("paused")

    def set_paused(self, cover: str, paused: bool) -> None:
        values = self._set("paused")
        values = values | {cover} if paused else values - {cover}
        self._store("paused", values)
        self.log("cover_paused" if paused else "cover_resumed", self.friendly(cover), "ok")
        self.manager.update_now()

    def auto_on(self, item: dict[str, Any]) -> bool:
        return not item.get("auto") or self.value(item["auto"]) == "on"

    # ---------- times of the day ----------
    def _sun(self, event: str, day: date) -> datetime | None:
        value = get_astral_event_date(self.hass, event, day)
        return dt_util.as_local(value) if value else None

    def close_time(self, day: date) -> datetime | None:
        """When the covers close that day (darkness aside): None without a close time (a closing on darkness only)."""
        close = self.close_cfg
        if close is None:
            return None
        times = []
        if close.get("sunset") is not None or (close.get("at") is None and close.get("dark_below") is None):
            sunset = self._sun("sunset", day)
            if sunset is not None:
                times.append(sunset + (close.get("sunset") or timedelta(0)))
        if close.get("at") is not None:
            times.append(_at(day, close["at"]))
        if not times:
            return None
        when = min(times)
        if close.get("not_before") is not None:
            when = max(when, _at(day, close["not_before"]))
        return when

    def open_time(self, day: date) -> datetime | None:
        """When the morning starts that day: the covers open then (on wake-up from then on with `on_wake`)."""
        opening = self.open_cfg
        if opening is None:
            return None
        times = []
        if opening.get("sunrise") is not None or opening.get("at") is None:
            sunrise = self._sun("sunrise", day)
            if sunrise is not None:
                times.append(sunrise + (opening.get("sunrise") or timedelta(0)))
        if opening.get("at") is not None:
            times.append(_at(day, opening["at"]))
        if not times:
            return None
        when = min(times)
        weekend = WEEKDAYS[day.weekday()] in ("sat", "sun")
        floor = (opening.get("not_before_weekend") if weekend else None) or opening.get("not_before")
        if floor is not None:
            when = max(when, _at(day, floor))
        return when

    def latest_time(self, day: date) -> datetime | None:
        latest = (self.open_cfg or {}).get("latest")
        return _at(day, latest) if latest is not None else None

    # ---------- lifecycle ----------
    async def async_start(self) -> None:
        now = dt_util.now()
        today = now.date().isoformat()
        # First run: what is already past today is not caught up (nothing moves when the rule is added).
        if "closed" not in self.data and "opened" not in self.data:
            close_at, open_at = self.close_time(now.date()), self.open_time(now.date())
            if close_at is not None and now >= close_at:
                self.data["closed"] = today
                self.data["phase"] = "closed"
            if open_at is not None and now >= open_at:
                self.data["opened"] = today
            self.manager.save()
        watched = [
            self.illuminance(),
            *self.presence(),
            *((self.open_cfg or {}).get("wake") or []),
            *self.cfg.get("hold_while", []),
            *(i["auto"] for i in self.cover_items() if i.get("auto")),
            *(n for n in self.room.get("naps") or [] if isinstance(n, str)),
        ]
        self.track(watched, self._on_change)
        self.track(self.covers(), self._on_cover)
        self._sc = self._sc_sensors()
        self._sc_unsub = None
        self._track_sc()
        if (self.close_cfg or {}).get("dark_below") is not None and not self.illuminance():
            _LOGGER.warning("%s: dark_below without a light level sensor (close.illuminance or the room's)", self.id)
        self.every(CHECK, self._tick)
        self.hass.async_create_task(self._check())

    def _track_sc(self) -> None:
        """Smart Comfort's room sensors, followed at once (they may appear after House Rules starts)."""
        if self._sc_unsub is not None:
            self.cancel_later(self._sc_unsub)
            self._sc_unsub = None
        if self.cfg.get("smart_comfort") and self._sc:
            self.track(self._sc, self._on_change)
            self._sc_unsub = self._unsubs[-1]

    @callback
    def _tick(self, _now: datetime) -> None:
        if self.cfg.get("smart_comfort") and (sensors := self._sc_sensors()) != self._sc:
            self._sc = sensors
            self._track_sc()
        self.hass.async_create_task(self._check())

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        entity = event.data.get("entity_id")
        # Wake-up: the room's presence turns off, or a wake entity turns on.
        if new is not None and old is not None and old.state != new.state and self._morning():
            presence = entity in self.presence() and old.state == "on" and new.state == "off"
            wake = entity in ((self.open_cfg or {}).get("wake") or []) and new.state == "on"
            if presence or wake:
                self.data["woke"] = dt_util.now().date().isoformat()
                self.manager.save()
        self.hass.async_create_task(self._check())

    def _morning(self) -> bool:
        now = dt_util.now()
        open_at = self.open_time(now.date())
        return open_at is not None and now >= open_at and self.data.get("opened") != now.date().isoformat()

    # ---------- the routine ----------
    async def _check(self) -> None:
        async with self._lock:
            await self._check_locked()

    async def _check_locked(self) -> None:
        now = dt_util.now()
        today = now.date().isoformat()
        if self.data.get("phase") == "closed":
            await self._evening_guard()
        if self.data.get("closed") == today:
            self._set_detail(now)
            return
        if self._closing_due(now):
            await self._close(now)
            self._set_detail(now)
            return
        open_at = self.open_time(now.date())
        if open_at is not None and now >= open_at and self.data.get("opened") != today:
            await self._morning_check(now)
        elif self.data.get("opened") == today and self._set("held_sc"):
            await self._released_by_smart_comfort()
        self._set_detail(now)

    def _closing_due(self, now: datetime) -> bool:
        close = self.close_cfg
        if close is None:
            return False
        close_at = self.close_time(now.date())
        if close_at is not None and now >= close_at:
            return True
        threshold, sensor = close.get("dark_below"), self.illuminance()
        if threshold is None or not sensor:
            return False
        floor = close.get("not_before") or DARK_FROM
        lux = self.number(sensor)
        return now.time() >= floor and lux is not None and lux < threshold

    def _wait_reason(self, now: datetime) -> str | None:
        """Why the opening waits now: on_wake, hold_while, a nap of the room."""
        opening = self.open_cfg or {}
        today = now.date().isoformat()
        latest = self.latest_time(now.date())
        past_latest = latest is not None and now >= latest
        watching = self.presence() or opening.get("wake")
        if opening.get("on_wake") and watching and self.data.get("woke") != today and not past_latest:
            return "wake"
        held = [e for e in self.cfg.get("hold_while") or [] if self.value(e) == "on"]
        if held:
            return f"hold:{', '.join(map(self.friendly, held))}"
        if self.cfg.get("not_during_naps") and self._napping(now):
            return "nap"
        return None

    def _napping(self, now: datetime) -> bool:
        day = WEEKDAYS[now.weekday()]
        return any(self.manager._nap_now(nap, now, day) for nap in self.room.get("naps") or [])

    def _hot(self) -> float | None:
        threshold, entity = self.cfg.get("hot_above"), self.cfg.get("outdoor_temperature")
        if threshold is None or not entity:
            return None
        st = self.state(entity)
        value = st.attributes.get("temperature") if st and entity.startswith("weather.") else self.number(entity)
        try:
            value = float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
        return value if value > threshold else None

    def _opening_deadline(self, now: datetime) -> datetime:
        """Until when a paused rule's opening may still happen that day: `open.latest`, else noon."""
        return self.latest_time(now.date()) or _at(now.date(), DARK_FROM)

    async def _morning_check(self, now: datetime) -> None:
        today = now.date().isoformat()
        if not self.active():
            # Paused (snoozed, a condition…): opened once it may act again — not in the afternoon, though.
            if now >= self._opening_deadline(now):
                self._new_event("opened", today)
                self.log("opened", "rule paused", "skipped")
            return
        if (hot := self._hot()) is not None:
            self._new_event("opened", today)
            self.log("kept_closed", f"{hot:g} °C outdoors", "skipped")
            return
        reason = self._wait_reason(now)
        if reason is not None:
            if self.data.get("waiting") != reason:
                self.data["waiting"] = reason
                self.manager.save()
                self.manager.update()
            return
        self._new_event("opened", today)
        held_sc: set[str] = set()
        moved = []
        for item in self.cover_items():
            cover = item["entity_id"]
            if not self._may_move(item):
                continue
            if self._sc_target(cover) in SC_HOLDING:
                held_sc.add(cover)
                continue
            if await self._move(item, "open"):
                moved.append(cover)
        self._store("held_sc", held_sc)
        detail = ", ".join(map(self.friendly, moved)) or "-"
        if held_sc:
            detail += f" · Smart Comfort: {', '.join(map(self.friendly, sorted(held_sc)))}"
        self.log("opened", detail, "ok" if moved or held_sc else "skipped")

    async def _released_by_smart_comfort(self) -> None:
        held = self._set("held_sc")
        released = [c for c in held if self._sc_target(c) not in SC_HOLDING]
        if not released or not self.active():
            return
        items = {i["entity_id"]: i for i in self.cover_items()}
        moved = []
        for cover in released:
            held.discard(cover)
            item = items.get(cover)
            if item and cover not in self._set("manual") and self._may_move(item) and await self._move(item, "open"):
                moved.append(cover)
        self._store("held_sc", held)
        if moved:
            self.log("opened", f"{', '.join(map(self.friendly, moved))} · after Smart Comfort", "ok")

    async def _close(self, now: datetime) -> None:
        if not self.active():
            return  # Paused (snoozed, a condition…): closed once it may act again that evening.
        self._new_event("closed", now.date().isoformat())
        moved = [i["entity_id"] for i in self.cover_items() if self._may_move(i) and await self._move(i, "close")]
        # Closed while Smart Comfort shades them: it will put them back after the sun, they are closed again then.
        self._store("sc_shaded", {c for c in self.covers() if self._sc_target(c) in SC_HOLDING})
        self.log("closed", ", ".join(map(self.friendly, moved)) or "-", "ok" if moved else "skipped")

    async def _evening_guard(self) -> None:
        """The evening wins: a cover Smart Comfort shaded at the closing and has let go since is closed again, once.

        Read from Smart Comfort's state rather than from the cover's move, which may come before Smart Comfort's sensor
        says it is putting the cover back; and only those covers, so a cover opened by hand later in the evening stays.
        """
        shaded = self._set("sc_shaded")
        released = {c for c in shaded if self._sc_target(c) not in SC_HOLDING}
        if not released:
            return
        self._store("sc_shaded", shaded - released)
        now = dt_util.utcnow().timestamp()
        manual = self._set("manual")
        for cover in sorted(released):
            moved_at = self._moved_while_held.pop(cover, None)
            if moved_at is not None and now - moved_at > SC_LAG and cover not in manual:
                manual.add(cover)  # Moved while Smart Comfort still held it, well before it let it go: by hand.
                self._store("manual", manual)
                self.log("cover_by_hand", self.friendly(cover), "skipped")
        if not self.active():
            return
        items = {i["entity_id"]: i for i in self.cover_items()}
        for cover in sorted(released):
            item = items.get(cover)
            if item and cover not in manual and self._may_move(item) and await self._move(item, "close"):
                self.log("closed_again", f"{self.friendly(cover)} · after Smart Comfort", "ok")

    def _new_event(self, key: str, today: str) -> None:
        """The evening or the morning: what was moved by hand or held is forgotten."""
        self.data[key] = today
        self.data["phase"] = "closed" if key == "closed" else "open"
        for k in ("manual", "held_sc", "sc_shaded", "waiting"):
            self.data.pop(k, None)
        self._moved_while_held.clear()
        self.manager.save()
        self.manager.update()

    def _may_move(self, item: dict[str, Any]) -> bool:
        cover = item["entity_id"]
        return not self.paused(cover) and self.auto_on(item) and self.value(cover) not in (*UNAVAILABLE, None)

    def position(self, item: dict[str, Any], action: str) -> int:
        if action == "close":
            return item.get("close_position", (self.close_cfg or {}).get("position", 0))
        return item.get("open_position", (self.open_cfg or {}).get("position", 100))

    async def _move(self, item: dict[str, Any], action: str) -> bool:
        cover = item["entity_id"]
        position = self.position(item, action)
        st = self.state(cover)
        features = int(st.attributes.get("supported_features", 0)) if st else 0
        current = st.attributes.get("current_position") if st else None
        if current is not None and current == position:
            return False
        if (
            current is None
            and st is not None
            and st.state == ("closed" if position == 0 else "open")
            and position
            in (
                0,
                100,
            )
        ):
            return False
        self._moved[cover] = dt_util.utcnow().timestamp()
        if position not in (0, 100) and features & CoverEntityFeature.SET_POSITION:
            return await self.manager.call("cover", "set_cover_position", {"entity_id": cover, "position": position})
        service = "close_cover" if position < 50 else "open_cover"
        return await self.manager.call("cover", service, {"entity_id": cover})

    # ---------- covers moved by others ----------
    @callback
    def _on_cover(self, event: Event) -> None:
        old, new = changed(event)
        cover = event.data.get("entity_id")
        if old is None or new is None or new.state in (*UNAVAILABLE, *MOVING):
            return
        if old.state == new.state and old.attributes.get("current_position") == new.attributes.get("current_position"):
            return
        if self.manager.ours(new.context):
            return
        if dt_util.utcnow().timestamp() - self._moved.get(cover, 0) < SETTLE:
            return
        # Smart Comfort's own moves are not moves by hand (a cover it shaded at the closing: see _evening_guard).
        target = self._sc_target(cover)
        if cover in self._set("sc_shaded"):
            if target in SC_HOLDING:
                self._moved_while_held.setdefault(cover, dt_util.utcnow().timestamp())
            self.hass.async_create_task(self._check())
            return
        if target in (*SC_HOLDING, SC_RESTORE):
            self.hass.async_create_task(self._check())
            return
        manual = self._set("manual")
        if cover not in manual:
            self._store("manual", manual | {cover})
            self.log("cover_by_hand", self.friendly(cover), "skipped")

    # ---------- Smart Comfort ----------
    def _sc_sensors(self) -> list[str]:
        registry = er.async_get(self.hass)
        return [e.entity_id for e in registry.entities.values() if e.platform == SC_PLATFORM and e.domain == "sensor"]

    def _sc_target(self, cover: str) -> str | None:
        """What Smart Comfort does with the cover (its room sensors list the devices it drives), None if nothing."""
        if not self.cfg.get("smart_comfort"):
            return None
        for sensor in self._sc:
            st = self.state(sensor)
            devices = st.attributes.get("devices") if st else None
            if isinstance(devices, dict) and isinstance(devices.get(cover), dict):
                return devices[cover].get("target")
        return None

    # ---------- what the rule shows ----------
    def _next(self, now: datetime) -> tuple[str, datetime | None]:
        """The next event: the morning opening (today's, else tomorrow's) or the evening closing."""
        today = now.date()
        closed, opened = self.data.get("closed") == today.isoformat(), self.data.get("opened") == today.isoformat()
        if self.open_cfg is not None and not closed and not opened:
            return "open", self.open_time(today)
        if self.close_cfg is not None and not closed:
            return "close", self.close_time(today)
        return ("open", self.open_time(today + timedelta(days=1))) if self.open_cfg is not None else ("close", None)

    def _set_detail(self, now: datetime) -> None:
        kind, when = self._next(now)
        waiting = self.data.get("waiting")
        if waiting and self._morning():
            detail = {"wake": "waiting for wake-up", "nap": "nap"}.get(waiting) or waiting.removeprefix("hold:")
        elif when is not None:
            detail = f"{kind} {dt_util.as_local(when).strftime('%H:%M')}"
        else:
            detail = kind
        if detail != self.detail:
            self.detail = detail
            self.manager.update()

    def current_state(self) -> str:
        if self.data.get("waiting") and self._morning():
            return ST_WAITING
        if self._set("held_sc"):
            return ST_ACTIVE
        return ST_IDLE if self.data.get("phase") == "closed" else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        now = dt_util.now()
        kind, when = self._next(now)
        manual, held = self._set("manual"), self._set("held_sc")
        return {
            "room": self.room_name,
            "phase": self.data.get("phase"),
            "next": kind,
            "next_at": when.isoformat() if when else None,
            "waiting": self.data.get("waiting") if self._morning() else None,
            "covers": [
                {
                    "entity_id": i["entity_id"],
                    "paused": self.paused(i["entity_id"]) or not self.auto_on(i),
                    "by_hand": i["entity_id"] in manual,
                    "smart_comfort": i["entity_id"] in held,
                }
                for i in self.cover_items()
            ],
        }

    async def async_test(self) -> None:
        """Test: the next event now (the evening closing, else the morning opening, its conditions aside)."""
        kind, _when = self._next(dt_util.now())
        moved = [i["entity_id"] for i in self.cover_items() if self._may_move(i) and await self._move(i, kind)]
        self.log("test", f"{kind} · {', '.join(map(self.friendly, moved)) or '-'}", "ok")

    async def async_cancel(self) -> None:
        """Cancel: no opening waits any more this morning, no cover held by Smart Comfort is opened later."""
        for k in ("waiting", "held_sc"):
            self.data.pop(k, None)
        if self._morning():
            self.data["opened"] = dt_util.now().date().isoformat()
        self.manager.save()
        self.manager.update()
