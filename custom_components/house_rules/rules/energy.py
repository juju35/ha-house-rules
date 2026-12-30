"""standby_cut (turn off a plug left in standby) and load_shedding (cut loads when the house draws too much)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import Event, callback
from homeassistant.util import dt as dt_util

from ..const import KEEP_ON, LOAD_SHEDDING, ST_ACTIVE, ST_ARMED, ST_WAITING, STANDBY_CUT, TICK
from .base import UNAVAILABLE, Rule, changed

ON_DOMAINS = ("switch", "light", "fan")
KILO_UNITS = ("kw", "kva")
# Seconds a load whose service call failed is left alone before it is tried again (the next load is tried meanwhile).
RETRY_AFTER = 60
# The day's power curve: one point every DAY_STEP seconds (288 a day); the day's journal keeps the last DAY_EVENTS.
DAY_STEP = 300
DAY_EVENTS = 40


def power_w(rule: Rule, entity: str | None) -> float | None:
    """A power sensor's value in W (a kW / kVA sensor converted)."""
    value = rule.number(entity)
    st = rule.state(entity)
    unit = str(st.attributes.get("unit_of_measurement", "")).lower() if st else ""
    return value * 1000 if value is not None and unit in KILO_UNITS else value


def _service_domain(entity: str) -> str:
    domain = entity.split(".", 1)[0]
    return domain if domain in ON_DOMAINS else "homeassistant"


class StandbyCut(Rule):
    """A plug drawing less than `below` W for `for` is turned off; turned back on at a time or on arrival."""

    type = STANDBY_CUT

    async def async_start(self) -> None:
        self.track([p["entity_id"] for p in self.cfg["plugs"]], self._on_plug)
        if self.cfg["on_arrival"]:
            self.track([p.entity_id for p in self.hass.states.async_all("person")], self._on_person)
        if at := self.cfg.get("turn_on_at"):
            self.at(at, self._scheduled)
        self.every(TICK, self._tick)

    def controlled(self) -> list[str]:
        return [p["entity_id"] for p in self.cfg["plugs"]]

    def _low(self) -> dict[str, float]:
        """Plug -> when its power went under the threshold."""
        return self.data.setdefault("low", {})

    def _cut(self) -> list[str]:
        """The plugs this rule turned off (the only ones it turns back on)."""
        return self.data.setdefault("cut", [])

    def _kept_on(self, entity: str) -> str | None:
        """A keep_on rule keeps this plug on: the two would fight, this one leaves it."""
        for rule in self.manager.rules.values():
            if rule.type == KEEP_ON and rule.enabled and entity in rule.targets():
                return rule.name
        return None

    def extend(self, entity: str, minutes: float) -> None:
        """+15 min on the Activity tab: the plug's standby countdown starts later."""
        low = self._low()
        if entity in low:
            low[entity] += minutes * 60
            self.manager.save()
            self.manager.update()

    async def async_turn_off(self, entity: str) -> None:
        """Turn off on the Activity tab: cut the plug in standby now."""
        plug = next((p for p in self.cfg["plugs"] if p["entity_id"] == entity), None)
        if plug is not None and self.value(entity) == "on":
            await self._turn_off(entity, power_w(self, plug["power"]) or 0.0)

    @callback
    def _on_plug(self, event: Event) -> None:
        _, new = changed(event)
        if new is None or new.state in UNAVAILABLE:
            return
        if new.state == "on":
            # Back on (by hand, a button, the morning): no longer ours to turn on, and its saving ends.
            if new.entity_id in self._cut():
                self._cut().remove(new.entity_id)
            self.saving_end(new.entity_id)
            self.manager.save()

    @callback
    def _on_person(self, event: Event) -> None:
        old, new = changed(event)
        if new is not None and new.state == "home" and (old is None or old.state != "home") and self._cut():
            self.hass.async_create_task(self._turn_on_cut("arrival"))

    async def _scheduled(self, _now: datetime) -> None:
        await self._turn_on_cut("time")

    async def _turn_on_cut(self, why: str) -> None:
        if not self.active():
            return
        for entity in list(self._cut()):
            if self.value(entity) == "off":
                ok = await self.manager.call(_service_domain(entity), "turn_on", {"entity_id": entity})
                self.log("turned_on", f"{self.friendly(entity)} · {why}", "ok" if ok else "failed")
            if entity in self._cut():
                self._cut().remove(entity)
        self.manager.save()
        self.manager.update()

    async def _tick(self, _now: datetime) -> None:
        self.savings_tick()
        now = dt_util.utcnow().timestamp()
        low = self._low()
        for plug in self.cfg["plugs"]:
            entity = plug["entity_id"]
            watts = power_w(self, plug["power"])
            below = plug.get("below", self.cfg["below"])
            # A plug a keep_on rule keeps on is never counted down (the two rules would fight).
            if self.value(entity) != "on" or watts is None or watts >= below or self._kept_on(entity):
                low.pop(entity, None)
                continue
            since = low.setdefault(entity, now)
            if now - since >= self.cfg["for"].total_seconds() and self.active():
                await self._turn_off(entity, watts)
        self.manager.update()

    async def _turn_off(self, entity: str, watts: float) -> None:
        ok = await self.manager.call(_service_domain(entity), "turn_off", {"entity_id": entity})
        self._low().pop(entity, None)
        if ok:
            if entity not in self._cut():
                self._cut().append(entity)
            self.saving_start(entity, watts)
        self.log("standby_off", f"{self.friendly(entity)} · {watts:g} W", "ok" if ok else "failed")
        self.manager.save()

    async def async_test(self) -> None:
        """Test: turn off the plugs in standby now (without waiting for `for`)."""
        done = 0
        for plug in self.cfg["plugs"]:
            watts = power_w(self, plug["power"])
            if (
                self.value(plug["entity_id"]) == "on"
                and watts is not None
                and watts < plug.get("below", self.cfg["below"])
            ):
                await self._turn_off(plug["entity_id"], watts)
                done += 1
        self.log("test", f"{done} in standby", "ok")

    async def async_cancel(self) -> None:
        """Turn back on what the rule turned off."""
        await self._turn_on_cut("cancel")

    def current_state(self) -> str:
        if self._low():
            return ST_WAITING
        return ST_ACTIVE if self._cut() else ST_ARMED

    def timers(self) -> list[dict[str, Any]]:
        """A plug in standby counts down to its cut (not while the rule is paused)."""
        if not self.active():
            return []
        total = self.cfg["for"].total_seconds()
        return [
            {
                "rule": self.id,
                "entity_id": entity,
                "name": self.friendly(entity),
                "started": since,
                "ends": since + total,
                "total": total,
                "kind": "standby",
            }
            for entity, since in self._low().items()
        ]

    def attributes(self) -> dict[str, Any]:
        return {
            "plugs": [p["entity_id"] for p in self.cfg["plugs"]],
            "standby": list(self._low()),
            "cut": list(self._cut()),
            "kept_on": [p["entity_id"] for p in self.cfg["plugs"] if self._kept_on(p["entity_id"])],
        }


class LoadShedding(Rule):
    """Above `max_power` for `shed_after`: cut the next load; under `restore_below` for `restore_after`: restore the
    last one cut. While `during` matches (a red Tempo day), every load is shed."""

    type = LOAD_SHEDDING
    notify_buttons = ("fix",)

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.above_since: float | None = None
        self.below_since: float | None = None
        # Load -> when it may be tried again: its last turn_off / turn_on failed (an offline device).
        self.failed: dict[str, float] = {}
        self.surplus_ok_since: float | None = None
        self.surplus_for: str | None = None
        self.surplus_low_since: float | None = None
        # Load -> the power sensor of its device, for the margin's breakdown.
        self._powers: dict[str, str | None] = {}
        self._told: tuple[float, float | None] = (0.0, None)  # The power last shown, and when.

    async def async_start(self) -> None:
        for entity in self._shed():
            self.manager.block(entity, self.id)
        self.track(self.loads(), self._on_load)
        self.track([load["entity_id"] for load in self.cfg["surplus_loads"]], self._on_surplus_load)
        self.every(5, self._tick)

    async def async_stop(self) -> None:
        for entity in self.loads():
            self.manager.unblock(entity, self.id)
        await super().async_stop()

    def loads(self) -> list[str]:
        """The loads' entities, in shedding order (a load is an entity, or a mapping with its `mode`)."""
        return [load if isinstance(load, str) else load["entity_id"] for load in self.cfg["loads"]]

    def _load(self, entity: str) -> dict[str, Any]:
        """A load's own options: `mode` (`off`, or `pause` with its `pause` / `resume` actions)."""
        for load in self.cfg["loads"]:
            if isinstance(load, dict) and load["entity_id"] == entity:
                return load
        return {"entity_id": entity, "mode": "off"}

    async def _switch(self, entity: str, on: bool) -> bool:
        """Turn a load off or back on; an appliance in `mode: pause` is paused and resumed instead."""
        load = self._load(entity)
        if load["mode"] != "pause":
            return await self.manager.call("homeassistant", "turn_on" if on else "turn_off", {"entity_id": entity})
        action = load["resume" if on else "pause"]
        if isinstance(action, dict):
            domain = action["entity_id"].split(".", 1)[0]
            data = {"entity_id": action["entity_id"], "option": action["option"]}
            return await self.manager.call(domain, "select_option", data)
        domain = action.split(".", 1)[0]
        return await self.manager.call(domain, "turn_on" if domain == "script" else "press", {"entity_id": action})

    def _shed(self) -> list[str]:
        """The loads cut, in the order they were cut (persisted: a restart restores them as usual)."""
        return self.data.setdefault("shed", [])

    def _kept(self) -> list[str]:
        """Loads turned back on while `during` matches (by hand, or by Cancel / Fix it): left on until it ends
        (persisted: a restart on a red day does not shed them again)."""
        return self.data.setdefault("kept", [])

    def _give_back_list(self) -> list[str]:
        """Cut loads to turn back on whatever the power (Cancel, Fix it, switched off): a load whose turn_on failed
        stays cut, blocked, and listed here until it comes back."""
        return self.data.setdefault("give_back", [])

    def _mark_give_back(self) -> None:
        give_back = self._give_back_list()
        give_back.extend(e for e in self._shed() if e not in give_back)

    async def _give_back(self, force: bool) -> None:
        """Turn back on the loads to give back, last cut first (`force`: even those failing just now)."""
        # Switched off, it only lets go of them; otherwise the user asked for them (Cancel / Fix it).
        why = "cancel" if self.enabled else "disabled"
        for entity in reversed(list(self._shed())):
            if entity in self._give_back_list() and (force or not self._waiting(entity)):
                await self._restore(entity, why)

    def power(self) -> float | None:
        """The house's power, in W (a kW sensor converted)."""
        return power_w(self, self.cfg.get("power_entity"))

    def restore_below(self) -> float:
        value = self.cfg.get("restore_below")
        return value if value is not None else self.cfg.get("max_power", 0) * 0.8

    # ---------- the margin and the day: what the power card and the panel show ----------
    def unit(self) -> str:
        """W, or VA for an apparent power sensor (a Linky): the margin is shown in it."""
        st = self.state(self.cfg.get("power_entity"))
        unit = str(st.attributes.get("unit_of_measurement", "")).lower() if st else ""
        return "VA" if "va" in unit else "W"

    def margin(self) -> float | None:
        """What is left before `max_power` (W or VA, < 0 above it)."""
        watts = self.power()
        if watts is None or not self.cfg.get("max_power"):
            return None
        return round(self.cfg["max_power"] - watts, 1)

    def _power_of(self, entity: str) -> str | None:
        """The power sensor of the same device as `entity` (a smart plug's, a heat pump's), if any."""
        # Only a sensor found is kept: one not there yet (its integration still loading) is looked for again.
        if not self._powers.get(entity):
            from homeassistant.helpers import entity_registry as er

            registry = er.async_get(self.hass)
            entry = registry.async_get(entity)
            found = None
            if entry and entry.device_id:
                for other in er.async_entries_for_device(registry, entry.device_id):
                    st = self.state(other.entity_id)
                    kind = (
                        (st.attributes.get("device_class") if st else None)
                        or other.device_class
                        or other.original_device_class
                    )
                    if other.domain == "sensor" and kind in ("power", "apparent_power"):
                        found = other.entity_id
                        break
            self._powers[entity] = found
        return self._powers[entity]

    def consumers(self) -> list[dict[str, Any]]:
        """The biggest consumers now, biggest first: `consumers` (power sensors), else the loads' own sensors."""
        sensors = self.cfg["consumers"] or [p for e in self.loads() if (p := self._power_of(e))]
        out = []
        for sensor in dict.fromkeys(sensors):
            watts = power_w(self, sensor)
            if watts is not None and watts > 0:
                out.append({"entity_id": sensor, "name": self.friendly(sensor), "power": round(watts, 1)})
        return sorted(out, key=lambda c: -c["power"])

    def _day(self) -> dict[str, Any]:
        """Today's figures (local day, persisted): loads shed, trips avoided, the peak, the power curve, the
        journal of what was shed and given back."""
        today = dt_util.now().date().isoformat()
        day = self.data.get("day")
        if not isinstance(day, dict) or day.get("date") != today:
            day = self.data["day"] = {
                "date": today,
                "shed": 0,
                "avoided": 0,
                "peak": None,
                "peak_at": None,
                "points": [],
                "events": [],
            }
        return day

    def _sample(self, now: float, watts: float) -> None:
        day = self._day()
        if day["peak"] is None or watts > day["peak"]:
            day["peak"], day["peak_at"] = round(watts, 1), now
        points = day["points"]
        if not points or now - points[-1][0] >= DAY_STEP:
            points.append([round(now), round(watts)])
            self.manager.save()

    def _event(self, action: str, entity: str, watts: float | None, since: float | None = None) -> None:
        """One line of today's journal: the load, what it drew, the house's power then, how long it was off."""
        events = self._day()["events"]
        now = dt_util.utcnow().timestamp()
        events.append(
            {
                "ts": now,
                "action": action,
                "entity_id": entity,
                "name": self.friendly(entity),
                "power": watts,
                "house": self.power(),
                "off_for": round(now - since) if since else None,
            }
        )
        del events[:-DAY_EVENTS]

    def _shed_info(self) -> dict[str, dict[str, Any]]:
        """Cut load -> when, and what it drew just before (persisted)."""
        return self.data.setdefault("shed_info", {})

    # ---------- solar surplus ----------
    def surplus(self) -> float | None:
        """What the house sends to the grid now (W): > 0 a surplus, < 0 drawn from the grid."""
        value = power_w(self, self.cfg.get("surplus_entity"))
        if value is None:
            return None
        return -value if self.cfg["surplus_negative"] else value

    def _surplus_on(self) -> dict[str, float]:
        """The surplus loads this rule turned on, and when (persisted)."""
        return self.data.setdefault("surplus_on", {})

    @callback
    def _on_surplus_load(self, event: Event) -> None:
        """A surplus load turned off by someone else: no longer ours."""
        _old, new = changed(event)
        if (
            new is not None
            and new.state == "off"
            and new.entity_id in self._surplus_on()
            and not self.manager.ours(new.context)
        ):
            self._surplus_on().pop(new.entity_id, None)
            self.log("taken_back", self.friendly(new.entity_id), "skipped")
            self.manager.save()

    def _count_surplus(self, now: float) -> None:
        """The energy the surplus loads used while on (their nominal power: an estimate)."""
        last = self.data.get("surplus_at") or now
        self.data["surplus_at"] = now
        powers = {load["entity_id"]: load["power"] for load in self.cfg["surplus_loads"]}
        watts = sum(powers.get(e, 0.0) for e in self._surplus_on())
        if watts and not self.dry_run:
            kwh = watts * max(0.0, min(now - last, 60)) / 3_600_000
            self.shared["surplus_kwh"] = round(self.shared.get("surplus_kwh", 0.0) + kwh, 4)

    async def _surplus_tick(self, now: float) -> None:
        self._count_surplus(now)
        surplus = self.surplus()
        if surplus is None:
            return
        margin = self.cfg["surplus_margin"]
        started = self._surplus_on()
        waiting = next(
            (
                load
                for load in self.cfg["surplus_loads"]
                if load["entity_id"] not in started
                and self.value(load["entity_id"]) == "off"
                and not self.manager.is_blocked(load["entity_id"])
            ),
            None,
        )
        if waiting is not None and surplus >= waiting["power"] + margin:
            self.surplus_low_since = None
            if self.surplus_ok_since is None or self.surplus_for != waiting["entity_id"]:
                self.surplus_ok_since, self.surplus_for = now, waiting["entity_id"]
            if now - self.surplus_ok_since >= waiting["for"].total_seconds():
                entity = waiting["entity_id"]
                ok = await self.manager.call(_service_domain(entity), "turn_on", {"entity_id": entity})
                if ok:
                    started[entity] = now
                self.log("surplus_on", f"{self.friendly(entity)} · {surplus:.0f} W", "ok" if ok else "failed")
                self.surplus_ok_since = None
                self.manager.save()
            return
        self.surplus_ok_since = None
        if surplus < -margin and started:
            self.surplus_low_since = self.surplus_low_since or now
            last = next(reversed(started))
            load = next((x for x in self.cfg["surplus_loads"] if x["entity_id"] == last), None)
            min_on = load["min_on"].total_seconds() if load else 0
            if (
                now - self.surplus_low_since >= self.cfg["surplus_off_after"].total_seconds()
                and now - started[last] >= min_on
            ):
                ok = await self.manager.call(_service_domain(last), "turn_off", {"entity_id": last})
                if ok:
                    started.pop(last, None)
                self.log("surplus_off", f"{self.friendly(last)} · {surplus:.0f} W", "ok" if ok else "failed")
                self.surplus_low_since = now
                self.manager.save()
        else:
            self.surplus_low_since = None

    def forced(self) -> bool:
        """`during` matches now: everything is shed."""
        during = self.cfg.get("during")
        return bool(during) and self.value(during["entity_id"]) in during["states"]

    @callback
    def _on_load(self, event: Event) -> None:
        old, new = changed(event)
        # A load turned back on by someone else (by hand, an automation): no longer ours.
        if (
            new is not None
            and new.state not in UNAVAILABLE
            and new.state != "off"
            and new.entity_id in self._shed()
            and old is not None
            and old.state == "off"
            and not self.manager.ours(new.context)
        ):
            self._shed().remove(new.entity_id)
            self._shed_info().pop(new.entity_id, None)
            if new.entity_id in self._give_back_list():
                self._give_back_list().remove(new.entity_id)
            self.manager.unblock(new.entity_id, self.id)
            if self.forced() and new.entity_id not in self._kept():
                self._kept().append(new.entity_id)
            self.log("taken_back", self.friendly(new.entity_id), "skipped")
            self.manager.save()

    async def _tick(self, _now: datetime) -> None:
        if not self.enabled and self._shed():
            # Switched off: it no longer manages the loads, so it gives back the ones it holds.
            self._mark_give_back()
        if self._give_back_list():
            # Loads to give back whose turn_on failed: tried again once their back-off is over.
            await self._give_back(force=False)
        if not self.active():
            self.above_since = self.below_since = None
            self.surplus_ok_since = self.surplus_low_since = None
            return
        now = dt_util.utcnow().timestamp()
        if (sampled := self.power()) is not None:
            self._sample(now, sampled)
        if sampled != self._told[1] and now - self._told[0] >= TICK:
            # The margin (its sensor, the card, the panel) follows the meter, at most every TICK.
            self._told = (now, sampled)
            self.manager.update()
        if not self._shed():
            self.data.pop("episode", None)
        if self.cfg["surplus_loads"]:
            await self._surplus_tick(now)
        if not self.loads():
            return
        if self.forced():
            # One pass (a load that fails to turn off waits RETRY_AFTER before it is tried again).
            for entity in [e for e in self.loads() if self._can_cut(e) and e not in self._kept()]:
                await self._cut(entity, "during")
            self.above_since = self.below_since = None
            return
        if self._kept():
            self._kept().clear()
            self.manager.save()
        watts = self.power()
        if watts is None:
            return
        if self.data.get("episode") and watts <= self.cfg["max_power"]:
            # The shedding brought the house back under its limit: a trip avoided.
            self.data.pop("episode", None)
            self._day()["avoided"] += 1
            self.manager.save()
        if watts > self.cfg["max_power"]:
            self.below_since = None
            self.above_since = self.above_since or now
            if now - self.above_since >= self.cfg["shed_after"].total_seconds():
                # A load that fails to turn off does not hold the others back: the next one is tried at once.
                while (entity := self._next()) is not None and not await self._cut(entity, f"{watts:.0f} W"):
                    pass
                # The next load waits shed_after again.
                self.above_since = now
        elif watts < self.restore_below() and self._shed():
            self.above_since = None
            self.below_since = self.below_since or now
            last = self._shed()[-1]
            # A failed restore keeps the load cut and the clock running: tried again after its back-off.
            if (
                now - self.below_since >= self.cfg["restore_after"].total_seconds()
                and not self._waiting(last)
                and await self._restore(last, f"{watts:.0f} W")
            ):
                self.below_since = now
        else:
            self.above_since = self.below_since = None

    async def _cut(self, entity: str, why: str) -> bool:
        first = not self._shed()
        sensor = self._power_of(entity)
        drew = power_w(self, sensor) if sensor else None
        ok = await self._switch(entity, False)
        if ok:
            self.failed.pop(entity, None)
            self._shed().append(entity)
            mode = self._load(entity)["mode"]
            self._shed_info()[entity] = {"at": dt_util.utcnow().timestamp(), "power": drew, "mode": mode}
            self.manager.block(entity, self.id)
            self._day()["shed"] += 1
            self._event("paused" if mode == "pause" else "shed", entity, drew)
            if why != "test":
                self.data["episode"] = True
        else:
            self.failed[entity] = dt_util.utcnow().timestamp() + RETRY_AFTER
        self.detail = ", ".join(self.friendly(e) for e in self._shed())
        self.log("shed", f"{self.friendly(entity)} · {why}", "ok" if ok else "failed")
        self.manager.save()
        if ok and first:
            # The start of a shedding is notified (its button restores everything).
            await self.notify(None, self.cfg.get("message") or self.detail, power=self.power())
        return ok

    def _waiting(self, entity: str) -> bool:
        """Its last service call failed less than RETRY_AFTER ago."""
        return self.failed.get(entity, 0) > dt_util.utcnow().timestamp()

    def _can_cut(self, entity: str) -> bool:
        """Not cut yet, on (a load already off is left alone, and never turned on later), not failing just now."""
        return (
            entity not in self._shed()
            and self.value(entity) not in ("off", None, *UNAVAILABLE)
            and not self._waiting(entity)
        )

    def _next(self) -> str | None:
        """The next load to cut."""
        return next((e for e in self.loads() if self._can_cut(e)), None)

    async def _restore(self, entity: str, why: str) -> bool:
        """Turn a cut load back on. It leaves the shed list only once that worked: a failure is tried again."""
        ok = await self._switch(entity, True)
        if ok:
            self.failed.pop(entity, None)
            for held in (self._shed(), self._give_back_list()):
                if entity in held:
                    held.remove(entity)
            info = self._shed_info().pop(entity, None) or {}
            self._event("restored", entity, info.get("power"), info.get("at"))
            self.manager.unblock(entity, self.id)
            if why == "cancel" and self.forced() and entity not in self._kept():
                # Cancel / Fix it during `during`: what the user put back stays on until `during` ends.
                self._kept().append(entity)
        else:
            self.failed[entity] = dt_util.utcnow().timestamp() + RETRY_AFTER
        self.detail = ", ".join(self.friendly(e) for e in self._shed())
        self.log("restored", f"{self.friendly(entity)} · {why}", "ok" if ok else "failed")
        self.manager.save()
        return ok

    async def async_test(self) -> None:
        """Test: shed the first load, restored by Cancel or once the power allows."""
        if entity := self._next():
            await self._cut(entity, "test")
        self.log("test", self.friendly(entity) if entity else "all shed", "ok")

    async def async_cancel(self) -> None:
        """Restore every load now (one failing to turn on is tried again at the next ticks)."""
        self._mark_give_back()
        await self._give_back(force=True)
        self.above_since = self.below_since = None
        self.manager.update()

    async def async_removed(self) -> None:
        """Deleted or renamed: its cut loads would stay off for good otherwise, and the loads the surplus turned on
        would stay on."""
        await self.async_cancel()
        for entity in list(self._surplus_on()):
            if await self.manager.call(_service_domain(entity), "turn_off", {"entity_id": entity}):
                self._surplus_on().pop(entity, None)
                self.log("surplus_off", f"{self.friendly(entity)} · removed", "ok")
        self.manager.save()

    async def async_acknowledge(self) -> None:
        """A shed load stays shed until the power allows: acknowledging only clears the notification."""

    def alert_active(self) -> bool:
        return bool(self._shed())

    async def async_fix(self) -> None:
        """The notification's button: restore every load now."""
        await self.async_cancel()

    def current_state(self) -> str:
        if self._shed() or self._surplus_on():
            return ST_ACTIVE
        return ST_WAITING if self.above_since or self.surplus_ok_since else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {
            "power": self.power(),
            "max_power": self.cfg.get("max_power"),
            "restore_below": self.restore_below(),
            "loads": self.loads(),
            "unit": self.unit(),
            "margin": self.margin(),
            "consumers": self.consumers(),
            "shed": list(self._shed()),
            "shed_info": {e: dict(i) for e, i in self._shed_info().items() if e in self._shed()},
            "today": {k: (list(v) if isinstance(v, list) else v) for k, v in self._day().items()},
            "kept": list(self._kept()),
            "forced": self.forced(),
            "surplus": self.surplus(),
            "surplus_on": list(self._surplus_on()),
            "surplus_kwh": round(self.shared.get("surplus_kwh", 0.0), 3),
        }
