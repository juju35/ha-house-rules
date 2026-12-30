"""grid_dimming: groups of appliances held under a power while the grid operator asks for it (§ 14a EnWG)."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime
from typing import Any

from homeassistant.core import Event
from homeassistant.util import dt as dt_util

from ..const import GRID_DIMMING, ST_ACTIVE, ST_ALERT, ST_ARMED
from ..proof import AROUND
from .base import UNAVAILABLE, Rule
from .energy import power_w

STEP = 5  # Seconds between two checks, besides those a signal calls for.
RETRY = (20, 20, 60, 300)  # A group still above its limit is told again after this long, then at the last pace.
NUMBERS = ("number", "input_number")
MOVED = 50  # W: what the panel and the cards are told of, at once while a signal is on, else once a minute.


class GridDimming(Rule):
    """While the signal of a group is on, its power is watched all along: above `limit`, the group is told to draw
    less, and told again until it does. It is given back when the signal ends (never before, unless `max_duration`)."""

    type = GRID_DIMMING
    notify_buttons = ("ack",)

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._lock = asyncio.Lock()  # A signal that changes and the check every few seconds never act at once.
        # Group -> the minute being measured, and the highest power seen in it.
        self._minute: dict[str, tuple[int, float | None]] = {}
        # Group -> its last minutes, for what came before a signal.
        self._before: dict[str, deque[list[Any]]] = {}
        # Signals just over, whose next minutes are still kept.
        self._after: list[dict[str, Any]] = []
        self._told: tuple[Any, list[float], float] = (None, [], 0.0)

    # ---------- what it reads ----------
    @property
    def held(self) -> dict[str, dict[str, Any]]:
        """The groups whose signal is on, or that are still to be given back (persisted)."""
        return self.data.setdefault("held", {})

    def signal(self, group: dict[str, Any]) -> bool | None:
        """Whether the grid operator asks this group for less; None when it cannot be told."""
        value = self.value(group.get("signal") or self.cfg.get("signal"))
        return None if value in (None, *UNAVAILABLE) else value == self.cfg["signal_state"]

    def power(self, group: dict[str, Any]) -> float | None:
        watts = power_w(self, group["power"])
        return None if watts is None else round(watts, 1)

    def _event(self, name: str) -> dict[str, Any] | None:
        return None if self.dry_run else self.manager.proof.running(self.id, name)

    # ---------- lifecycle ----------
    async def async_start(self) -> None:
        self.data.setdefault("since", dt_util.utcnow().timestamp())
        for hold in self.held.values():
            self._block(hold, True)
        groups = self.cfg["groups"]
        self.track({g.get("signal") or self.cfg.get("signal") for g in groups}, self._on_signal)
        self.track({g["power"] for g in groups}, self._on_power)
        self.every(STEP, self._tick)

    async def async_stop(self) -> None:
        for hold in self.held.values():
            self._block(hold, False)
        await super().async_stop()

    async def async_removed(self) -> None:
        async with self._lock:
            for name in list(self.held):
                await self._end(name, "removed")

    def _block(self, hold: dict[str, Any], on: bool) -> None:
        """An appliance dimmed by being turned off is not turned back on by another rule (keep_on)."""
        if hold["invert"] and hold["asked"]:
            (self.manager.block if on else self.manager.unblock)(hold["command"], self.id)

    async def _on_signal(self, _event: Event) -> None:
        await self._tick()

    async def _on_power(self, event: Event) -> None:
        now = dt_util.utcnow().timestamp()
        crossed = False
        for group in self.cfg["groups"]:
            if group["power"] == event.data["entity_id"]:
                watts = self.power(group)
                self._measure(group["name"], now, watts)
                hold = self.held.get(group["name"])
                if hold is not None and watts is not None:
                    crossed |= (watts > group["limit"]) != (hold["above"] is not None)
        if crossed:
            # Above its limit, or back under it, just now: seen at once, not at the next check.
            await self._tick()

    # ---------- the proof ----------
    def _measure(self, name: str, now: float, watts: float | None) -> None:
        """The highest power of the minute; a minute that ends goes to the proof of a signal, or waits for one."""
        minute = int(now // 60) * 60
        last, highest = self._minute.get(name, (minute, None))
        if minute != last:
            line = [last, highest]
            before = self._before.setdefault(name, deque(maxlen=AROUND))
            before.append(line)
            for event in [self._event(name), *(e for e in self._after if e["name"] == name)]:
                if event is not None:
                    event["samples"].append(line)
                    self.manager.proof.save(now)
            self._after = [e for e in self._after if now - e["end"] < AROUND * 60 + 60]
            highest = None
        if watts is not None:
            highest = watts if highest is None else max(highest, watts)
        self._minute[name] = (minute, highest)

    # ---------- acting ----------
    async def _tick(self, _now: datetime | None = None) -> None:
        async with self._lock:
            now = dt_util.utcnow().timestamp()
            groups = {g["name"]: g for g in self.cfg["groups"]}
            for name in [n for n in self.held if n not in groups]:
                await self._end(name, "removed")
            for name, group in groups.items():
                self._measure(name, now, self.power(group))
                await self._check(name, group, now)
        self._tell(now)

    def _tell(self, now: float) -> None:
        """The panel and the cards are drawn again when something they show changed, not at every reading."""
        groups = self.groups()
        states = [(g["name"], g["signal"], g["state"]) for g in groups]
        watts = [g["power"] or 0.0 for g in groups]
        last_states, last_watts, at = self._told
        if states == last_states:
            moved = any(abs(a - b) >= MOVED for a, b in zip(watts, last_watts, strict=True))
            if not moved or (now - at < 60 and not any(g["since"] for g in groups)):
                return
        self._told = (states, watts, now)
        self.manager.update()

    async def _check(self, name: str, group: dict[str, Any], now: float) -> None:
        hold = self.held.get(name)
        signal = self.signal(group) if self.enabled else False
        if hold is not None and signal is False:
            await self._end(name, "signal" if self.enabled else "disabled")
            return
        if not signal and hold is None:
            return
        if hold is None or (hold["over"] and signal):
            hold = await self._begin(name, group, now, hold)
        if hold["over"] or hold["released"]:
            return
        if hold["command"] != group["command"] and await self._give_back(name, hold):
            # The rule was edited meanwhile: what it had told is taken back, the new command takes over.
            hold.update(command=group["command"], invert=group["invert"], restore=None, tries=0, next=0)
        # The signal cannot be read any more: the group stays as it was told, a dimming is never ended on a doubt.
        if (longest := self.cfg.get("max_duration")) and now - hold["start"] >= longest.total_seconds():
            await self._release(name, hold, "max_duration")
            return
        await self._watch(name, group, hold, now)

    async def _begin(self, name: str, group: dict[str, Any], now: float, last: dict[str, Any] | None) -> dict[str, Any]:
        """The signal comes on. `last`: the group was not given back yet since the one before."""
        watts = self.power(group)
        hold = self.held[name] = {
            "start": now,
            "command": group["command"],
            "invert": group["invert"],
            "value": group.get("value"),
            "asked": bool(last and last["asked"]),
            "restore": last["restore"] if last else None,
            "tries": 0,
            "next": 0,
            "told": False,  # The last command went through.
            "above": None,
            "late": False,
            "seen": False,  # Alert acknowledged.
            "over": False,  # Signal over, still to be given back.
            "released": False,  # Given back before the end of the signal (max_duration, Cancel).
        }
        if not self.dry_run:
            event = self.manager.proof.open(self.id, name, now, group["limit"], watts)
            event["samples"].extend(self._before.get(name, ()))
        self.log("signal_on", f"{name} · {_watts(watts)}")
        if self.cfg["notify_signals"]:
            await self.notify(None, f"{name}: the grid operator asks for less ({_watts(watts)} now)", group=name)
        self.manager.save()
        return hold

    async def _watch(self, name: str, group: dict[str, Any], hold: dict[str, Any], now: float) -> None:
        watts, event = self.power(group), self._event(name)
        if watts is not None and watts <= group["limit"]:
            hold["above"] = None
            if event is not None and event["under"] is None:
                event["under"] = now
                self.manager.proof.save(now, soon=True)
            if hold["late"]:
                hold["late"] = False
                self.log("under_limit", f"{name} · {_watts(watts)}")
                await self._calm()
            return
        if watts is not None and hold["above"] is None:
            # Around its limit, a group is not told at every reading.
            hold.update(above=now, tries=0, next=min(hold["next"], now + RETRY[0]))
        # A power that is not known is not a proof: the group is told once, to be on the safe side.
        again = (watts is not None or not hold["told"]) and not self.dry_run and now >= hold["next"]
        if self.active() and (not hold["asked"] or again):
            await self._ask(name, group, hold, now, event)
        within = self.cfg["comply_within"].total_seconds()
        if watts is None or hold["above"] is None or hold["late"] or self.dry_run or now - hold["above"] < within:
            return
        hold.update(late=True, seen=False)
        if event is not None:
            event["late"] = True
            self.manager.proof.save(now, soon=True)
        self.log("above_limit", f"{name} · {_watts(watts)} / {_watts(group['limit'])}", "failed")
        if self.active():
            await self._warn(name, group, watts)
        self.manager.save()

    async def _warn(self, name: str, group: dict[str, Any], watts: float) -> None:
        message = self.cfg.get("message") or "{{ group }}: {{ power }} W, above its limit of {{ limit }} W"
        await self.notify(None, message, group=name, power=round(watts), limit=round(group["limit"]))

    async def _ask(self, name: str, group: dict[str, Any], hold: dict[str, Any], now: float, event: Any) -> None:
        """Tell the group to draw less."""
        hold["next"] = now + RETRY[min(hold["tries"], len(RETRY) - 1)]
        hold["tries"] += 1
        entity = hold["command"]
        if entity.split(".", 1)[0] in NUMBERS:
            value = self._number(group)
            if value is None:
                if hold["tries"] == 1:
                    self.log("dimmed", f"{name} · {self.friendly(entity)} is not in W or kW: set `value`", "failed")
                return
            if not hold["asked"]:
                hold["restore"] = self.number(entity)
            hold["value"] = value
            ok = await self._set(entity, value)
        else:
            ok = await self._turn(entity, not hold["invert"])
        # Even refused: the service may have failed after it reached the appliance, which is then given back too.
        first, hold["asked"], hold["told"] = not hold["asked"], True, ok
        self._block(hold, True)
        if event is not None and event["asked"] is None and ok:
            event["asked"] = now
            self.manager.proof.save(now, soon=True)
        if first or not ok or hold["tries"] == 1:
            self.log("dimmed", f"{name} · {_watts(self.power(group))}", "ok" if ok else "failed")
        self.manager.save()

    def _number(self, group: dict[str, Any]) -> float | None:
        """What a number is set to: `value`, else the limit in the unit of the number (W or kW)."""
        if group.get("value") is not None:
            return group["value"]
        st = self.state(group["command"])
        unit = str(st.attributes.get("unit_of_measurement", "")).lower() if st else ""
        return {"w": group["limit"], "kw": group["limit"] / 1000}.get(unit)

    async def _set(self, entity: str, value: float) -> bool:
        data = {"entity_id": entity, "value": value}
        return await self.manager.call(entity.split(".", 1)[0], "set_value", data)

    async def _turn(self, entity: str, on: bool) -> bool:
        return await self.manager.call(entity.split(".", 1)[0], "turn_on" if on else "turn_off", {"entity_id": entity})

    # ---------- giving back ----------
    async def _end(self, name: str, why: str) -> None:
        """The signal is over: the proof ends now, the group is given back (tried again while its command fails)."""
        hold = self.held[name]
        now = dt_util.utcnow().timestamp()
        if not hold["over"]:
            hold.update(over=True, next=0, tries=0)
            if (event := self._event(name)) is not None:
                event["end"] = now
                event["ended_by"] = event["ended_by"] or why
                self._after.append(event)
                self.manager.proof.save(now, soon=True)
            self.log("signal_off", name)
            if self.cfg["notify_signals"]:
                await self.notify(None, f"{name}: back to normal", group=name)
        if hold["released"] or now >= hold["next"]:
            if not hold["released"]:
                hold["next"] = now + RETRY[min(hold["tries"], len(RETRY) - 1)]
                hold["tries"] += 1
            if hold["released"] or await self._give_back(name, hold) or why == "removed":
                self.held.pop(name, None)
                await self._calm()
        self.manager.save()

    async def _release(self, name: str, hold: dict[str, Any], why: str) -> None:
        """Given back while the signal is still on: it is not dimmed again before the next one."""
        if not await self._give_back(name, hold):
            return
        hold.update(released=True, late=False, above=None)
        if (event := self._event(name)) is not None:
            event["ended_by"] = why
            self.manager.proof.save(dt_util.utcnow().timestamp(), soon=True)
        await self._calm()
        self.manager.save()

    async def _give_back(self, name: str, hold: dict[str, Any]) -> bool:
        if not hold["asked"]:
            return True
        entity = hold["command"]
        ok = True
        if entity.split(".", 1)[0] in NUMBERS:
            # Changed by someone meanwhile: left as it is.
            if hold["restore"] is not None and self.number(entity) in (hold["value"], None):
                ok = await self._set(entity, hold["restore"])
        else:
            ok = await self._turn(entity, hold["invert"])
        if ok:
            self._block(hold, False)
            hold["asked"] = False
        self.log("given_back", name, "ok" if ok else "failed")
        return ok

    # ---------- the alert ----------
    def _late(self) -> list[str]:
        return [n for n, h in self.held.items() if h["late"] and not h["over"]]

    async def _calm(self) -> None:
        """No group above its limit any more: the notification goes."""
        if not self._late() and self.data.get("notified_to"):
            await self.clear_notification()

    async def async_acknowledge(self) -> None:
        for name in self._late():
            self.held[name]["seen"] = True
        self.log("acknowledged", ", ".join(self._late()))
        await self.clear_notification()
        self.manager.save()
        self.manager.update()

    async def async_cancel(self) -> None:
        """Give every group back now, whatever the signal: the proof says so."""
        async with self._lock:
            for name, hold in list(self.held.items()):
                if not hold["over"] and not hold["released"]:
                    await self._release(name, hold, "cancel")
        self.manager.update()

    async def async_test(self) -> None:
        """Test: what each group draws against its limit (nothing is told to them)."""
        parts = [f"{g['name']} {_watts(self.power(g))} / {_watts(g['limit'])}" for g in self.cfg["groups"]]
        self.log("test", " · ".join(parts))

    # ---------- what it shows ----------
    def current_state(self) -> str:
        if any(not self.held[n]["seen"] for n in self._late()):
            return ST_ALERT
        return ST_ACTIVE if any(not h["over"] for h in self.held.values()) else ST_ARMED

    def groups(self) -> list[dict[str, Any]]:
        out = []
        for group in self.cfg["groups"]:
            hold = self.held.get(group["name"])
            on = hold is not None and not hold["over"]
            signal, watts = self.signal(group), self.power(group)
            longest = self.cfg.get("max_duration")
            if not on:
                state = "unknown" if signal is None else "idle"
            elif hold["released"]:
                state = "released"
            elif watts is None:
                state = "unmeasured"
            elif watts > group["limit"]:
                state = "late" if hold["late"] else "above"
            else:
                state = "dimmed" if hold["asked"] else "under"
            out.append(
                {
                    "name": group["name"],
                    "signal": True if on else signal,
                    "since": hold["start"] if on else None,
                    "state": state,
                    "power": watts,
                    "limit": group["limit"],
                    "command": group["command"],
                    "power_entity": group["power"],
                    "ends": hold["start"] + longest.total_seconds()
                    if on and longest and not hold["released"]
                    else None,
                    "again_at": hold["next"] if state in ("above", "late") else None,
                }
            )
        return out

    def attributes(self) -> dict[str, Any]:
        return {
            "groups": self.groups(),
            "signals_from": self.data.get("since"),
            **({"proof": None, "signals": []} if self.dry_run else self.manager.proof.summary(self.id)),
        }


def _watts(watts: float | None) -> str:
    return "?" if watts is None else f"{watts:.0f} W"
