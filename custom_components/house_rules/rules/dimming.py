"""grid_dimming: groups of appliances held under a power while the grid operator asks for it (§ 14a EnWG)."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.core import Event
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from ..const import GRID_DIMMING, ST_ACTIVE, ST_ALERT, ST_ARMED
from ..proof import AROUND
from .base import UNAVAILABLE, Rule, changed
from .energy import power_w

STEP = 5  # Seconds between two checks, besides those a signal calls for.
RETRY = (20, 20, 60, 300)  # A group still above its limit is told again after this long, then at the last pace.
ANSWER = 30  # Seconds an appliance has to take a command: beyond, it failed, and is tried again.
NUMBERS = ("number", "input_number")
MOVED = 50  # W: the panel and the cards are told of a power that moved this much, at most
PACE = 30  # every so many seconds while a signal is on,
IDLE_PACE = 60  # and this many otherwise (and once a minute anyway while a signal lasts: they say for how long).


class GridDimming(Rule):
    """While the signal of a group is on, its power is watched all along: above `limit`, the group is told to draw
    less, and told again until it does. It is given back when the signal ends (never before, unless `max_duration`).

    Each group goes on its own: an appliance that does not answer never holds the others."""

    type = GRID_DIMMING
    notify_buttons = ("ack",)

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        # A signal that changes and the check every few seconds never act at once on a group.
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._groups: dict[str, dict[str, Any]] = {g["name"]: g for g in self.cfg["groups"]}
        # Group -> the minute being measured, and the highest power seen in it.
        self._minute: dict[str, tuple[int, float | None]] = {}
        # Group -> its last minutes, for what came before a signal.
        self._before: dict[str, deque[tuple[int, float | None]]] = {}
        # Signals just over, whose next minutes are still kept.
        self._after: list[dict[str, Any]] = []
        self._told: tuple[Any, list[float], float] = (None, [], 0.0)

    # ---------- what it reads ----------
    @property
    def held(self) -> dict[str, dict[str, Any]]:
        """The groups whose signal is on, or that are still to be given back (persisted)."""
        return self.data.setdefault("held", {})

    def _signal_of(self, group: dict[str, Any]) -> str:
        return group.get("signal") or self.cfg["signal"]

    def signal(self, group: dict[str, Any]) -> bool | None:
        """Whether the grid operator asks this group for less; None when it cannot be told."""
        value = self.value(self._signal_of(group))
        return None if value in (None, *UNAVAILABLE) else value == self.cfg["signal_state"]

    def power(self, group: dict[str, Any]) -> float | None:
        watts = power_w(self, group["power"])
        return None if watts is None else round(watts, 1)

    def _event(self, name: str) -> dict[str, Any] | None:
        return None if self.dry_run else self.manager.proof.running(self.id, name)

    def _reachable(self, entity: str) -> bool:
        """Home Assistant skips an entity that is unavailable without an error: a command to it is not one."""
        st = self.state(entity)
        return st is not None and st.state != "unavailable"

    # ---------- lifecycle ----------
    async def async_start(self) -> None:
        self.data.setdefault("since", dt_util.utcnow().timestamp())
        for hold in self.held.values():
            self._block(hold, True)
        self.track({self._signal_of(g) for g in self._groups.values()}, self._on_signal)
        self.track({g["power"] for g in self._groups.values()}, self._on_power)
        commands = {g["command"] for g in self._groups.values()} | {h["command"] for h in self.held.values()}
        self.track(commands, self._on_command)
        # A group taken out of the rule is still to be given back.
        for name in dict.fromkeys([*self._groups, *self.held]):
            self.every(STEP, partial(self._check, name))

    async def async_stop(self) -> None:
        for hold in self.held.values():
            self._block(hold, False)
        await super().async_stop()

    async def async_removed(self) -> None:
        await asyncio.gather(*(self._removed(name) for name in list(self.held)))

    async def _removed(self, name: str) -> None:
        async with self._locks[name]:
            if name in self.held:
                await self._end(name, "removed")
                self.held.pop(name, None)

    def _block(self, hold: dict[str, Any], on: bool) -> None:
        """An appliance dimmed by being turned off is not turned back on by another rule (keep_on)."""
        if hold["invert"] and hold["asked"]:
            (self.manager.block if on else self.manager.unblock)(hold["command"], self.id)

    async def _on_signal(self, event: Event) -> None:
        concerned = [n for n, g in self._groups.items() if self._signal_of(g) == event.data["entity_id"]]
        await asyncio.gather(*(self._check(name) for name in concerned))

    async def _on_power(self, event: Event) -> None:
        now = dt_util.utcnow().timestamp()
        crossed = []
        for name, group in self._groups.items():
            if group["power"] == event.data["entity_id"]:
                watts = self.power(group)
                self._measure(name, now, watts)
                hold = self.held.get(name)
                if hold is not None and watts is not None and (watts > group["limit"]) != (hold["above"] is not None):
                    crossed.append(name)
        # Above its limit, or back under it, just now: seen at once, not at the next check.
        await asyncio.gather(*(self._check(name) for name in crossed))

    async def _on_command(self, event: Event) -> None:
        """An appliance that answers again is told at once what it missed."""
        old, new = changed(event)
        if new is None or new.state == "unavailable" or (old is not None and old.state != "unavailable"):
            return
        waiting = [n for n, h in self.held.items() if h["command"] == new.entity_id and h["failed"]]
        for name in waiting:
            self.held[name]["next"] = 0
        await asyncio.gather(*(self._check(name) for name in waiting))

    # ---------- the proof ----------
    def _measure(self, name: str, now: float, watts: float | None) -> None:
        """The highest power of the minute; a minute that ends goes to the proof of a signal, or waits for one."""
        minute = int(now // 60) * 60
        last, highest = self._minute.get(name, (minute, None))
        if minute != last:
            self._before.setdefault(name, deque(maxlen=AROUND)).append((last, highest))
            for event in [self._event(name), *(e for e in self._after if e["name"] == name)]:
                if event is not None:
                    self.manager.proof.sample(event, last, highest, now)
            self._after = [e for e in self._after if now - e["end"] < AROUND * 60 + 60]
            highest = None
        if watts is not None:
            highest = watts if highest is None else max(highest, watts)
        self._minute[name] = (minute, highest)

    # ---------- acting ----------
    async def _check(self, name: str, _now: datetime | None = None) -> None:
        async with self._locks[name]:
            now = dt_util.utcnow().timestamp()
            group = self._groups.get(name)
            if group is not None:
                self._measure(name, now, self.power(group))
                await self._follow(name, group, now)
            elif name in self.held:
                await self._end(name, "removed")
        self._tell(dt_util.utcnow().timestamp())

    def _tell(self, now: float) -> None:
        """The panel and the cards are drawn again when something they show changed, not at every reading."""
        groups = self.groups()
        states = [(g["name"], g["signal"], g["state"], g["since"]) for g in groups]
        watts = [g["power"] or 0.0 for g in groups]
        last_states, last_watts, at = self._told
        if states == last_states:
            on = any(g["since"] for g in groups)
            moved = any(abs(a - b) >= MOVED for a, b in zip(watts, last_watts, strict=True))
            if now - at < (PACE if on and moved else IDLE_PACE) or not (on or moved):
                return
        self._told = (states, watts, now)
        self.manager.update()

    async def _follow(self, name: str, group: dict[str, Any], now: float) -> None:
        hold = self.held.get(name)
        signal = self.signal(group) if self.enabled else False
        if signal is False:
            if hold is not None:
                await self._end(name, "signal" if self.enabled else "disabled")
            elif (event := self._event(name)) is not None:
                # Home Assistant stopped at once while the signal was on, and nobody saw it end.
                self.manager.proof.close(event, now, "interrupted")
            return
        if hold is None or hold["over"]:
            if not signal:
                return
            hold = await self._begin(name, group, now, hold)
        if hold["released"]:
            return
        moved = hold["command"] != group["command"]
        if moved and now >= hold["next"] and await self._give_back(name, hold):
            # The rule was edited meanwhile: what it had told is taken back, the new command takes over.
            hold.update(command=group["command"], invert=group["invert"], restore=None, tries=0, next=0)
        # The signal cannot be read any more: the group stays as it was told, a dimming is never ended on a doubt.
        longest = self.cfg.get("max_duration")
        if longest and now - hold["start"] >= longest.total_seconds() and not hold["back"]:
            hold.update(back="max_duration", tries=0, next=0)
        if hold["back"]:
            if now >= hold["next"]:
                await self._release(name, hold, now)
            return
        await self._watch(name, group, hold, now)

    async def _begin(self, name: str, group: dict[str, Any], now: float, last: dict[str, Any] | None) -> dict[str, Any]:
        """The signal comes on. `last`: the group was not given back yet since the one before."""
        watts = self.power(group)
        # Left open by a sudden stop: the same signal goes on, and so does what the group was told.
        event = self._event(name)
        hold = self.held[name] = {
            "start": event["start"] if event else now,
            "command": group["command"],
            "invert": group["invert"],
            "value": None,
            "asked": False,
            "restore": None,
            "tries": 0,
            "next": 0,
            "failed": False,  # The last command did not go through.
            "above": None,
            "late": False,
            "seen": False,  # Alert acknowledged.
            "over": False,  # Signal over, still to be given back.
            "released": False,  # Given back before the end of the signal (max_duration, Cancel),
            "back": None,  # or being so, and why: tried again until the appliance takes it.
        }
        if last is not None:
            hold.update({key: last[key] for key in ("command", "invert", "value", "asked", "restore")})
        elif event is not None:
            hold["asked"] = event["asked"] is not None
        if event is None and not self.dry_run:
            event = self.manager.proof.open(self.id, name, now, group["limit"], watts)
            for minute, highest in self._before.get(name, ()):
                self.manager.proof.sample(event, minute, highest, now)
        self.log("signal_on", f"{name} · {_watts(watts)}")
        if self.cfg["notify_signals"]:
            await self._notify(name, f"{name}: the grid operator asks for less ({_watts(watts)} now)")
        await self._keep()
        return hold

    async def _keep(self) -> None:
        """What a group was told is written at once: after a sudden stop, it must still be given back."""
        await self.manager.async_save_now()

    async def _watch(self, name: str, group: dict[str, Any], hold: dict[str, Any], now: float) -> None:
        watts, event, limit = self.power(group), self._event(name), group["limit"]
        proof = self.manager.proof
        if event is not None and event["limits"][-1][1] != limit:
            event["limits"].append([now, limit])
            proof.changed(event, now, soon=True)
        if event is not None and watts is not None:
            event["measured"] = True
        if watts is not None and watts <= limit:
            hold["above"] = None
            if event is not None and event["under"] is None:
                event["under"] = now
                proof.changed(event, now, soon=True)
            if hold["late"]:
                hold["late"] = False
                self.log("under_limit", f"{name} · {_watts(watts)}")
                await self._calm(name)
                self.manager.save()
            return
        if watts is not None and hold["above"] is None:
            # Around its limit, a group is not told at every reading.
            hold.update(above=now, tries=0, next=min(hold["next"], now + RETRY[0]))
        # A power that is not known is not a proof: the group is told once, to be on the safe side.
        again = not hold["asked"] or ((watts is not None or hold["failed"]) and not self.dry_run)
        if again and now >= hold["next"] and self.active():
            await self._ask(name, group, hold, now)
        within = self.cfg["comply_within"].total_seconds()
        if watts is None or hold["above"] is None or hold["late"] or self.dry_run or now - hold["above"] < within:
            return
        hold.update(late=True, seen=False)
        if event is not None:
            event["late"] = True
            proof.changed(event, now, soon=True)
        self.log("above_limit", f"{name} · {_watts(watts)} / {_watts(limit)}", "failed")
        if self.active():
            message = self.cfg.get("message") or "{{ group }}: {{ power }} W, above its limit of {{ limit }} W"
            await self._notify(name, message, power=round(watts), limit=round(limit))
        self.manager.save()

    async def _ask(self, name: str, group: dict[str, Any], hold: dict[str, Any], now: float) -> None:
        """Tell the group to draw less."""
        _later(hold, now)
        entity, again = hold["command"], hold["asked"]
        number = entity.split(".", 1)[0] in NUMBERS
        value = self._number(group) if number else None
        if not self._reachable(entity):
            why = f"{self.friendly(entity)} is unavailable"
        elif number and value is None:
            why = f"{self.friendly(entity)} is not in W or kW: set `value`"
        else:
            why = ""
            if number and not again:
                hold["restore"] = self._usual(entity)
            hold["value"] = value
            ok = await (self._set(entity, value) if number else self._turn(entity, not hold["invert"]))
            # Even refused: it may have failed after it reached the appliance, which is then given back too.
            hold["asked"] = True
            self._block(hold, True)
            if ok and (event := self._event(name)) is not None and event["asked"] is None:
                event["asked"] = now
                self.manager.proof.changed(event, now, soon=True)
            if not ok:
                why = _watts(self.power(group))
        failed, hold["failed"] = hold["failed"], bool(why)
        if not why and (not again or failed or hold["tries"] == 1):
            self.log("dimmed", f"{name} · {_watts(self.power(group))}")
        elif why and not failed:
            self.log("dimmed", f"{name} · {why}", "failed")
        if not again and hold["asked"]:
            await self._keep()

    def _number(self, group: dict[str, Any]) -> float | None:
        """What a number is set to: `value`, else the limit in the unit of the number (W or kW)."""
        if group.get("value") is not None:
            return group["value"]
        st = self.state(group["command"])
        unit = str(st.attributes.get("unit_of_measurement", "")).lower() if st else ""
        return {"w": group["limit"], "kw": group["limit"] / 1000}.get(unit)

    def _usual(self, entity: str) -> float | None:
        """What a number goes back to: its value now, or its highest one when it does not tell it."""
        value = self.number(entity)
        st = self.state(entity)
        return value if value is not None or st is None else st.attributes.get("max")

    def _by_hand(self, entity: str, ours: float | None) -> bool:
        """The number was changed by someone since the rule set it. An appliance rounds what it is given: not that."""
        value, st = self.number(entity), self.state(entity)
        if value is None or ours is None or st is None:
            return False
        return abs(value - ours) > max(float(st.attributes.get("step") or 0), abs(ours) * 0.02)

    async def _call(self, entity: str, service: str, **data: Any) -> bool:
        try:
            async with asyncio.timeout(ANSWER):
                return await self.manager.call(entity.split(".", 1)[0], service, {"entity_id": entity, **data})
        except TimeoutError:
            return False

    async def _set(self, entity: str, value: float | None) -> bool:
        return await self._call(entity, "set_value", value=value)

    async def _turn(self, entity: str, on: bool) -> bool:
        return await self._call(entity, "turn_on" if on else "turn_off")

    # ---------- giving back ----------
    async def _end(self, name: str, why: str) -> None:
        """The signal is over: the proof ends now, the group is given back (tried again while its command fails)."""
        hold = self.held[name]
        now = dt_util.utcnow().timestamp()
        if not hold["over"]:
            alerted = hold["late"]
            hold.update(over=True, late=False, next=0, tries=0, failed=False)
            if (event := self._event(name)) is not None:
                self.manager.proof.close(event, now, why)
                self._after.append(event)
            self.log("signal_off", name)
            if self.cfg["notify_signals"]:
                # In the place of the alert, if there is one.
                await self._notify(name, f"{name}: back to normal")
            elif alerted:
                await self._calm(name)
            self.manager.save()
        if hold["released"] or (now >= hold["next"] and await self._give_back(name, hold)):
            self.held.pop(name, None)
            await self._keep()

    async def _release(self, name: str, hold: dict[str, Any], now: float) -> None:
        """Given back while the signal is still on: it is not dimmed again before the next one."""
        if not await self._give_back(name, hold):
            return
        alerted = hold["late"]
        hold.update(released=True, late=False, above=None)
        if (event := self._event(name)) is not None:
            event["ended_by"] = hold["back"]
            self.manager.proof.changed(event, now, soon=True)
        if alerted:
            await self._calm(name)
        await self._keep()

    async def _give_back(self, name: str, hold: dict[str, Any]) -> bool:
        if not hold["asked"]:
            return True
        _later(hold, dt_util.utcnow().timestamp())
        entity, restore = hold["command"], hold["restore"]
        if not self._reachable(entity):
            ok = False
        elif entity.split(".", 1)[0] not in NUMBERS:
            ok = await self._turn(entity, hold["invert"])
        elif self._by_hand(entity, hold["value"]):
            ok = True  # Changed by someone meanwhile: left as it is.
        else:
            restore = self.state(entity).attributes.get("max") if restore is None else restore
            ok = restore is None or await self._set(entity, restore)
        failed, hold["failed"] = hold["failed"], not ok
        if ok:
            self._block(hold, False)
            hold["asked"] = False
        if ok or not failed:
            self.log("given_back", name, "ok" if ok else "failed")
        return ok

    # ---------- the notifications: one at a time for each group ----------
    async def _notify(self, name: str, message: str, **variables: Any) -> None:
        await self.notify(None, message, about=f"_{slugify(name)}", group=name, **variables)

    async def _calm(self, name: str) -> None:
        await self.clear_notification(f"_{slugify(name)}")

    def _late(self) -> list[str]:
        return [n for n, h in self.held.items() if h["late"]]

    async def async_acknowledge(self) -> None:
        late = [n for n in self._late() if not self.held[n]["seen"]]
        self.log("acknowledged", ", ".join(late))
        for name in late:
            self.held[name]["seen"] = True
            await self._calm(name)
        self.manager.save()
        self.manager.update()

    async def async_cancel(self) -> None:
        """Give every group back now, whatever the signal: the proof says so."""
        await asyncio.gather(*(self._cancel(name) for name in list(self.held)))
        self.manager.update()

    async def _cancel(self, name: str) -> None:
        async with self._locks[name]:
            hold = self.held.get(name)
            if hold is not None and not hold["over"] and not hold["released"]:
                hold.update(back="cancel", tries=0, next=0)
                await self._release(name, hold, dt_util.utcnow().timestamp())

    async def async_test(self) -> None:
        """Test: what each group draws against its limit (nothing is told to them)."""
        parts = [f"{n} {_watts(self.power(g))} / {_watts(g['limit'])}" for n, g in self._groups.items()]
        self.log("test", " · ".join(parts))

    # ---------- what it shows ----------
    def current_state(self) -> str:
        if any(not self.held[n]["seen"] for n in self._late()):
            return ST_ALERT
        return ST_ACTIVE if any(not h["over"] for h in self.held.values()) else ST_ARMED

    def groups(self) -> list[dict[str, Any]]:
        out = []
        longest = self.cfg.get("max_duration")
        for name, group in self._groups.items():
            hold = self.held.get(name)
            on = hold is not None and not hold["over"]
            signal, watts = self.signal(group), self.power(group)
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
            ends = hold["start"] + longest.total_seconds() if on and longest and not hold["released"] else None
            out.append(
                {
                    "name": name,
                    "signal": True if on else signal,
                    "since": hold["start"] if on else None,
                    "state": state,
                    "power": watts,
                    "limit": group["limit"],
                    "command": group["command"],
                    "power_entity": group["power"],
                    "ends": ends,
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


def _later(hold: dict[str, Any], now: float) -> None:
    """When a command is tried again, if it has to be."""
    hold["next"] = now + RETRY[min(hold["tries"], len(RETRY) - 1)]
    hold["tries"] += 1


def _watts(watts: float | None) -> str:
    return "?" if watts is None else f"{watts:.0f} W"
