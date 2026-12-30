"""keep_on (turn a plug back on) and auto_off (turn it off a while after it was turned on)."""

from __future__ import annotations

import re
from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.core import Event, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.entity_registry import async_get as async_get_er
from homeassistant.util import dt as dt_util

from ..const import AUTO_OFF, DOMAIN, KEEP_ON, ST_ACTIVE, ST_ARMED, ST_FAILED, ST_IDLE, TICK
from .base import UNAVAILABLE, Rule, changed

# Seconds between two tries at turning on or off what does not follow (then the last one, again and again).
RETRY = (60, 120, 300, 600)
RECOVER_AFTER = 60  # seconds an entity given up on stays on before it leaves the failures


class KeepOn(Rule):
    """Turns the target entities back on when they go off (after `delay`), at most `max_attempts` per `window`."""

    type = KEEP_ON
    # A plug that cuts out by itself looks like one switched off at the plug: only a person through Home Assistant
    # (the app, a dashboard) counts as "by hand", unless the rule says otherwise.
    manual_default = "user"

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        # Dry run: entities it would have turned back on, until they are seen on.
        self._on_paper: set[str] = set()
        # Entity asked to come on and not seen on yet -> tries, when to try again (a slow device is given time).
        self._asked: dict[str, tuple[int, float]] = {}

    async def async_start(self) -> None:
        if self.dry_run:
            # Nothing is tried in dry run, so nothing fails: drop what an earlier version counted.
            self.data.pop("failed", None)
            self.data.pop("attempts", None)
        # The rule may have changed since the repair was made (switched into or out of dry run).
        self._sync_issue()
        self.track(self.targets(), self._on_change)
        self.every(TICK, self._tick)

    @callback
    def _on_change(self, event: Event) -> None:
        _, new = changed(event)
        if new and new.state == "on":
            self._on_paper.discard(new.entity_id)
            self._asked.pop(new.entity_id, None)
        if new and new.state == "off":
            self.later(self.cfg["delay"].total_seconds(), partial(self._delayed, new.entity_id))

    async def _tick(self, _now: datetime) -> None:
        delay = self.cfg["delay"].total_seconds()
        now = dt_util.utcnow().timestamp()
        for entity in self.targets():
            st = self.state(entity)
            if not st:
                continue
            since = now - st.last_changed.timestamp()
            if st.state == "on" and since >= RECOVER_AFTER:
                self._recovered(entity)
            elif st.state == "off" and since >= delay:
                await self._turn_on(entity)

    def _recovered(self, entity: str) -> None:
        """An entity given up on stayed on: it leaves the failures (the repair goes with the last one).

        Only once it stays on (not at each flap), so a plug that keeps cutting out does not loop failed / recovered.
        """
        failed = self.data.get("failed", [])
        if entity not in failed:
            return
        failed.remove(entity)
        self.log("recovered", self.friendly(entity), "ok")
        self._sync_issue()

    def _sync_issue(self) -> None:
        """The repair names the entities still given up on, and goes with the last one."""
        failed = self._failed()
        if not failed:
            ir.async_delete_issue(self.hass, DOMAIN, f"keep_on_failed_{self.id}")
        elif self.manager.settings.get("repairs", True):
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"keep_on_failed_{self.id}",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="keep_on_failed",
                translation_placeholders={"rule": self.name, "entity": ", ".join(map(self.friendly, failed))},
            )

    async def _delayed(self, entity: str, _now: datetime) -> None:
        await self._check(entity)

    async def _check(self, entity: str) -> None:
        st = self.state(entity)
        if st and st.state == "off":
            await self._turn_on(entity)

    def _attempts(self, entity: str) -> list[float]:
        window = self.cfg["window"].total_seconds()
        attempts = [
            t for t in self.data.setdefault("attempts", {}).get(entity, []) if dt_util.utcnow().timestamp() - t < window
        ]
        self.data["attempts"][entity] = attempts
        return attempts

    def _failed(self) -> list[str]:
        return list(self.data.get("failed", []))

    async def _turn_on(self, entity: str) -> None:
        if not self.active() or self.manager.is_blocked(entity) or entity in self._failed():
            return
        if self.dry_run:
            await self._turn_on_dry(entity)
            return
        tries, again = self._asked.get(entity, (0, 0.0))
        now = dt_util.utcnow().timestamp()
        if now < again:
            return
        attempts = self._attempts(entity)
        if len(attempts) >= self.cfg["max_attempts"]:
            self.data.setdefault("failed", []).append(entity)
            self.log("gave_up", f"{self.friendly(entity)}: {len(attempts)} attempts", "failed")
            self._sync_issue()
            return
        attempts.append(now)
        self._asked[entity] = (tries + 1, now + RETRY[min(tries, len(RETRY) - 1)])
        ok = await self._call_on(entity)
        self.log(
            "turned_on",
            f"{self.friendly(entity)} · {len(attempts)}/{self.cfg['max_attempts']}",
            "ok" if ok else "failed",
        )

    async def _turn_on_dry(self, entity: str) -> None:
        """Said once each time the entity goes off: it stays off since nothing is done, which is no failed attempt."""
        if entity in self._on_paper:
            return
        self._on_paper.add(entity)
        await self._call_on(entity)
        self.log("turned_on", self.friendly(entity))

    async def _call_on(self, entity: str) -> bool:
        domain = entity.split(".", 1)[0]
        return await self.manager.call(
            domain if domain in ("switch", "light", "fan") else "homeassistant", "turn_on", {"entity_id": entity}
        )

    async def async_test(self) -> None:
        self._on_paper.clear()
        self._asked.clear()
        for entity in self.targets():
            await self._check(entity)
        self.log("test", f"{len(self.targets())} entities checked", "ok")

    async def async_removed(self) -> None:
        """Deleted or renamed: its repair would stay with no rule left to clear it."""
        await self.async_cancel()

    async def async_cancel(self) -> None:
        """Forget the failures: the rule tries again."""
        self.data.pop("failed", None)
        self.data.pop("attempts", None)
        self._asked.clear()
        ir.async_delete_issue(self.hass, DOMAIN, f"keep_on_failed_{self.id}")
        self.manager.save()
        self.manager.update()

    def controlled(self) -> list[str]:
        return self.targets()

    def takes_over(self, state: str) -> bool:
        """Turned on by hand is what the rule wants: only an entity turned off is taken over."""
        return state == "off"

    def current_state(self) -> str:
        return ST_FAILED if self._failed() else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        targets = self.targets()
        return {
            "entities": targets,
            "on": sum(1 for e in targets if self.value(e) == "on"),
            "attempts": {e: len(self._attempts(e)) for e in targets},
            "failed": self._failed(),
        }


DURATION_LABEL = re.compile(r"^duree?_(?:(\d+)h)?(?:(\d+)(?:min|m)?)?$", re.IGNORECASE)


def label_duration(name: str) -> int | None:
    """duree_5min, duree_1h, duree_1h30 (or duration_...) -> seconds."""
    name = name.lower().replace("duration_", "duree_")
    m = DURATION_LABEL.match(name)
    if not m or not (m.group(1) or m.group(2)):
        return None
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60


class AutoOff(Rule):
    """Turns the target entities off `duration` after they were turned on (timers survive restarts)."""

    type = AUTO_OFF

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        # Home Assistant just started: the timers kept from before are checked once each (restored or run out).
        self._boot: float | None = dt_util.utcnow().timestamp() if self.manager.starting else None
        self._checked: set[str] = set()
        # Entities whose timer ran out while the rule could not act: the journal says why, once.
        self._held: set[str] = set()
        # Entity asked to go off and still on -> tries, when to try again, whether the last call worked.
        self._tries: dict[str, tuple[int, float, bool]] = {}

    async def async_start(self) -> None:
        self.track(self.targets(), self._on_change)
        self.every(TICK, self._tick)

    def controlled(self) -> list[str]:
        return self.targets()

    def _restore(self, entity: str, since: float) -> None:
        """A timer started before the restart, seen for the first time: say it is restored (or that it ran out)."""
        if self._boot is None or entity in self._checked or since >= self._boot:
            return
        self._checked.add(entity)
        seconds = self.duration(entity)
        if seconds is None:
            return
        left = since + seconds - dt_util.utcnow().timestamp()
        if left > 0:
            self.log("restored", f"{self.friendly(entity)} · {int(left // 60)} min", "ok")
        elif self.cfg["expired_on_restart"] == "restart":
            # Ran out while Home Assistant was off: it counts again from now.
            self._timers()[entity] = dt_util.utcnow().timestamp()
            self.log("restored", f"{self.friendly(entity)} · restart", "ok")
        else:
            self.log("restored", f"{self.friendly(entity)} · expired", "ok")
        self.manager.note_restored()

    def _timers(self) -> dict[str, float]:
        return self.data.setdefault("timers", {})

    def duration(self, entity: str) -> int | None:
        if self.cfg.get("duration"):
            return int(self.cfg["duration"].total_seconds())
        entry = async_get_er(self.hass).async_get(entity)
        if entry is None:
            return None
        registry = lr.async_get(self.hass)
        for label_id in entry.labels:
            label = registry.async_get_label(label_id)
            for name in (label_id, label.name if label else ""):
                if seconds := label_duration(name):
                    return seconds
        return None

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if new is None:
            return
        timers = self._timers()
        if new.state not in UNAVAILABLE and (old is None or old.state != new.state):
            self._tries.pop(new.entity_id, None)
        if new.state == "on" and (old is None or old.state != "on"):
            timers[new.entity_id] = dt_util.utcnow().timestamp()
            self.saving_end(new.entity_id)
        elif new.state != "on" and new.state not in UNAVAILABLE:
            timers.pop(new.entity_id, None)
        self.manager.save()
        self.manager.update()

    async def _tick(self, _now: datetime) -> None:
        self.savings_tick()
        timers = self._timers()
        for entity in self.targets():
            st = self.state(entity)
            if not st or st.state != "on":
                if st and st.state not in UNAVAILABLE:
                    timers.pop(entity, None)
                continue
            self._restore(entity, timers.get(entity, st.last_changed.timestamp()))
            since = timers.setdefault(entity, st.last_changed.timestamp())
            seconds = self.duration(entity)
            if seconds is None or dt_util.utcnow().timestamp() - since < seconds:
                self._held.discard(entity)
                continue
            if not self.active():
                if entity not in self._held:
                    self._held.add(entity)
                    self.skip(self.friendly(entity))
                continue
            self._held.discard(entity)
            _, again, worked = self._tries.get(entity, (0, 0.0, False))
            if dt_util.utcnow().timestamp() < again:
                if worked:
                    # Asked and still on: going off now is our own action reported late, not someone's hand.
                    self.manager.acted[entity] = dt_util.utcnow().timestamp()
                continue
            power = self.cfg.get("power_entity")
            if power and self.cfg.get("power_above") is not None:
                watts = self.number(power)
                if watts is not None and watts > self.cfg["power_above"]:
                    continue
            await self.async_turn_off(entity, "timer")

    async def async_turn_off(self, entity: str, why: str = "manual") -> None:
        domain = entity.split(".", 1)[0]
        # What it drew when cut counts as saved until it is back on (an estimate, needs power_entity).
        tries, _, worked = self._tries.get(entity, (0, 0.0, None))
        watts = self.number(self.cfg.get("power_entity")) if why == "timer" and not worked else None
        ok = await self.manager.call(
            domain if domain in ("switch", "light", "fan") else "homeassistant", "turn_off", {"entity_id": entity}
        )
        self._tries[entity] = (tries + 1, dt_util.utcnow().timestamp() + RETRY[min(tries, len(RETRY) - 1)], ok)
        if ok:
            self._timers().pop(entity, None)
        if ok and watts is not None:
            self._share_power(watts)
            self.saving_start(entity, watts)
        # Tried again by itself: in the journal when the outcome changes, not at each try.
        if why != "timer" or ok != worked:
            self.log("turned_off", f"{self.friendly(entity)} · {why}", "ok" if ok else "failed")
        else:
            self.manager.update()

    def _share_power(self, watts: float) -> None:
        """One power_entity for every target: it reads `watts`, the draw of the targets still on, as one more is cut.
        The target cut before keeps only the drop its own cut made (its reading minus this one), so each watt counts
        once and each target saves its own share until it is back on."""
        savings = self.shared.get("savings", {})
        if savings and not self.dry_run:
            last = savings[next(reversed(savings))]
            last["watts"] = max(last["watts"] - watts, 0.0)

    def extend(self, entity: str, minutes: float) -> None:
        timers = self._timers()
        if entity in timers:
            timers[entity] += minutes * 60
            self._tries.pop(entity, None)
            self.manager.save()
            self.manager.update()

    def timers(self) -> list[dict[str, Any]]:
        out = []
        targets = set(self.targets())
        for entity, since in list(self._timers().items()):
            if entity not in targets:
                # Left the rule (label removed, entity_id changed): its timer goes.
                self._timers().pop(entity, None)
                continue
            seconds = self.duration(entity)
            if seconds is None or self.value(entity) != "on":
                continue
            out.append(
                {
                    "rule": self.id,
                    "entity_id": entity,
                    "name": self.friendly(entity),
                    "started": since,
                    "ends": since + seconds,
                    "total": seconds,
                }
            )
        return out

    async def async_test(self) -> None:
        self.log("test", f"{len(self.timers())} timers running", "ok")

    async def async_cancel(self) -> None:
        for timer in self.timers():
            await self.async_turn_off(timer["entity_id"])

    def current_state(self) -> str:
        return ST_ACTIVE if self.timers() else ST_IDLE

    def attributes(self) -> dict[str, Any]:
        missing = [e for e in self.targets() if self.duration(e) is None]
        return {"entities": self.targets(), "timers": self.timers(), "no_duration": missing}
