"""appliance_resume (power an appliance back on when it was cut mid-programme) and cycle_done (end of a cycle)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import Event, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from ..const import APPLIANCE_RESUME, CYCLE_DONE, DOMAIN, ST_ACTIVE, ST_ARMED, ST_FAILED, ST_IDLE, ST_WAITING
from .base import UNAVAILABLE, Rule, changed


class ApplianceResume(Rule):
    """The programme's progress went unavailable (power cut) before 100 %: power the appliance back on."""

    type = APPLIANCE_RESUME

    async def async_start(self) -> None:
        self.track([self.cfg.get("progress")], self._on_change)
        if at := self.cfg.get("power_on_at"):
            self.at(at, self._scheduled)

    def progress(self) -> float | None:
        return self.number(self.cfg.get("progress"))

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if new is None:
            return
        # Only a power cut (the progress goes unavailable): a switch turned off by hand cancels the programme.
        value = self.number(new.entity_id)
        if value is not None:
            self.data["last_progress"] = value
            if value >= 100 or value <= 0:
                self.data["attempts"] = 0
        cut = new.state in UNAVAILABLE and old is not None and old.state not in UNAVAILABLE
        last = self.data.get("last_progress")
        if cut and last is not None and 0 < last < 100:
            self.later(self.cfg["delay"].total_seconds(), self._resume)
        self.manager.update()

    async def _resume(self, _now: datetime | None = None) -> None:
        switch = self.cfg["switch"]
        last = self.data.get("last_progress")
        if not self.active():
            self.skip(f"{self.friendly(switch)} · {last:.0f} %")
            return
        if self.manager.is_blocked(switch):
            self.log("blocked", f"{self.friendly(switch)} · leak", "skipped")
            return
        attempts = self.data.get("attempts", 0)
        if attempts >= self.cfg["max_attempts"]:
            self.data["failed"] = True
            self.log("gave_up", f"{self.friendly(switch)} · {attempts} attempts", "failed")
            if self.manager.settings.get("repairs", True):
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    f"resume_failed_{self.id}",
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="resume_failed",
                    translation_placeholders={"rule": self.name, "entity": self.friendly(switch)},
                )
            return
        if not self.dry_run:  # nothing is tried in dry run: no attempt to run out of
            self.data["attempts"] = attempts + 1
        ok = await self.manager.call("homeassistant", "turn_on", {"entity_id": switch})
        detail = f"{self.friendly(switch)} · {last:.0f} % · {attempts + 1}/{self.cfg['max_attempts']}"
        await self.notify(
            None,
            self.cfg.get("message") or detail,
            critical=True,
            entity=self.friendly(switch),
            progress=round(last),
            attempt=attempts + 1,
        )
        self.log("resumed", detail, "ok" if ok else "failed")

    async def _scheduled(self, _now: datetime) -> None:
        switch = self.cfg["switch"]
        if not self.active() or self.manager.is_blocked(switch):
            self.skip(f"{self.friendly(switch)} · scheduled")
            return
        ok = await self.manager.call("homeassistant", "turn_on", {"entity_id": switch})
        self.log("powered_on", f"{self.friendly(switch)} · scheduled", "ok" if ok else "failed")

    async def async_test(self) -> None:
        ok = await self.manager.call("homeassistant", "turn_on", {"entity_id": self.cfg["switch"]})
        self.log("test", self.friendly(self.cfg["switch"]), "ok" if ok else "failed")

    async def async_removed(self) -> None:
        """Deleted or renamed: its repair would stay with no rule left to clear it."""
        await self.async_cancel()

    async def async_cancel(self) -> None:
        self.data.pop("failed", None)
        self.data["attempts"] = 0
        ir.async_delete_issue(self.hass, DOMAIN, f"resume_failed_{self.id}")
        self.manager.update()

    def current_state(self) -> str:
        if self.data.get("failed"):
            return ST_FAILED
        value = self.progress()
        return ST_ACTIVE if value is not None and 0 < value < 100 else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        at = self.cfg.get("power_on_at")
        return {
            "switch": self.cfg["switch"],
            "progress": self.progress(),
            "attempts": self.data.get("attempts", 0),
            "power_on_at": at.strftime("%H:%M") if at else None,
        }


# Past cycles kept to estimate the next one's length; the estimate needs at least LEARN_MIN of them.
HISTORY = 20
LEARN_MIN = 3


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


class CycleDone(Rule):
    """End of a cycle (power below a threshold for a while, or a state): notify, then remind until the door opens.

    It learns how long a cycle lasts (the median of the last cycles) to give its estimated end, notify before it and
    keep a progress notification up to date; it counts the energy and the cost of each cycle, and the cycles for a
    maintenance reminder."""

    type = CYCLE_DONE
    notify_buttons = ("ack",)

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._below: Any = None

    async def async_start(self) -> None:
        self.track([self.cfg.get("power_entity"), self.cfg.get("state_entity"), self.cfg.get("door")], self._on_change)
        # Restarted during a cycle: the power may already be low and never change again.
        watts = self.number(self.cfg.get("power_entity"))
        if self.phase == "running" and watts is not None and watts < self.cfg["done_below"]:
            self._below = self.later(self.cfg["done_for"].total_seconds(), self._power_done)
        self.every(60, self._tick)

    @property
    def phase(self) -> str:
        return self.data.get("phase", "idle")

    def _set_phase(self, phase: str) -> None:
        self.data["phase"] = phase
        self.manager.save()
        self.manager.update()

    # ---------- the cycle running ----------
    def _start(self) -> None:
        now = dt_util.utcnow().timestamp()
        self.data.update({"run_start": now, "energy_wh": 0.0, "sample": None, "before_sent": False, "progress_at": 0})
        self._set_phase("running")

    def _sample(self, watts: float) -> None:
        """Energy of the cycle: the power integrated between two readings (trapezoids)."""
        now = dt_util.utcnow().timestamp()
        last = self.data.get("sample")
        if last is not None and self.phase == "running":
            hours = max(0.0, now - last[0]) / 3600
            self.data["energy_wh"] = self.data.get("energy_wh", 0.0) + (last[1] + watts) / 2 * hours
        self.data["sample"] = (now, watts)

    def history(self) -> list[dict[str, float]]:
        return self.shared.setdefault("history", [])

    def expected(self) -> float | None:
        """How long a cycle lasts (seconds), learnt from the last ones; None until LEARN_MIN are known."""
        durations = [h["d"] for h in self.history() if h.get("d")]
        return _median(durations) if len(durations) >= LEARN_MIN else None

    def accuracy(self) -> float | None:
        """How far the cycles stray from the usual length (median absolute deviation, seconds)."""
        expected = self.expected()
        if expected is None:
            return None
        return _median([abs(h["d"] - expected) for h in self.history() if h.get("d")])

    def ends(self) -> float | None:
        start, expected = self.data.get("run_start"), self.expected()
        if self.phase != "running" or start is None or expected is None:
            return None
        return start + expected

    def price(self) -> float | None:
        if entity := self.cfg.get("price_entity"):
            return self.number(entity)
        return self.cfg.get("price")

    def kwh(self) -> float:
        return round(self.data.get("energy_wh", 0.0) / 1000, 3)

    def cost(self, kwh: float | None = None) -> float | None:
        price = self.price()
        return None if price is None else round((self.kwh() if kwh is None else kwh) * price, 2)

    def cycle(self) -> dict[str, Any] | None:
        """The cycle running (with its estimated end once it is learnt), or the end waiting for the door."""
        if self.phase == "idle":
            return None
        started = self.data.get("run_start")
        ends = self.ends()
        expected = self.expected()
        out: dict[str, Any] = {
            "rule": self.id,
            "name": self.name,
            "entity_id": self.cfg.get("power_entity") or self.cfg.get("state_entity"),
            "phase": self.phase,
            "started": started,
            "ends": ends,
            "total": expected,
            "accuracy": self.accuracy(),
            "learnt": len(self.history()),
            "energy_kwh": self.kwh(),
            "cost": self.cost(),
            "cycles": self.shared.get("cycles", 0),
            "maintenance_in": self.maintenance_in(),
            "done_at": self.data.get("done_at"),
        }
        if self.phase == "running" and started and expected:
            elapsed = dt_util.utcnow().timestamp() - started
            out["progress"] = max(0, min(99, round(elapsed / expected * 100)))
        return out

    def maintenance_in(self) -> int | None:
        every = self.cfg.get("maintenance_every")
        if not every:
            return None
        return every - self.shared.get("cycles", 0) % every

    @callback
    def _on_change(self, event: Event) -> None:
        old, new = changed(event)
        if new is None:
            return
        entity = new.entity_id
        if entity == self.cfg.get("door") and new.state == "on" and self.phase == "done":
            self._set_phase("idle")
            self.log("emptied", self.friendly(entity), "ok")
            if self.cfg["clear_on_open"]:
                self.hass.async_create_task(self.clear_notification())
            return
        if entity == self.cfg.get("state_entity"):
            done_states = self.cfg["done_states"]
            # Not when the entity appears (restart) or comes back (unavailable → done state).
            if new.state in done_states and old is not None and old.state not in (*done_states, *UNAVAILABLE):
                self.hass.async_create_task(self._done())
            elif (
                not self.cfg.get("power_entity")
                and self.phase == "idle"
                and old is not None
                and old.state in (*done_states, "off", "idle", "standby")
                and new.state not in (*done_states, *UNAVAILABLE, "off", "idle", "standby")
            ):
                # Without a power sensor, the state leaving its done / off states starts a cycle.
                self._start()
            return
        if entity == self.cfg.get("power_entity"):
            watts = self.number(entity)
            if watts is None:
                return
            self._sample(watts)
            if self.phase != "running" and watts > self.cfg["start_above"]:
                if self.phase == "done":
                    self.data.pop("done_at", None)
                self._start()
                self.data["sample"] = (dt_util.utcnow().timestamp(), watts)
            elif self.phase == "running":
                if watts < self.cfg["done_below"]:
                    if self._below is None:
                        self._below = self.later(self.cfg["done_for"].total_seconds(), self._power_done)
                elif self._below is not None:
                    self.cancel_later(self._below)
                    self._below = None

    async def _tick(self, _now: datetime) -> None:
        """The energy so far, before the end, and the progress notification."""
        if self.phase != "running":
            return
        # A steady power changes no state: read it each minute, so the energy keeps counting.
        watts = self.number(self.cfg.get("power_entity"))
        if watts is not None:
            self._sample(watts)
        if not self.active():
            return
        now = dt_util.utcnow().timestamp()
        ends = self.ends()
        before = self.cfg.get("notify_before")
        if ends and before and not self.data.get("before_sent") and 0 < ends - now <= before.total_seconds():
            self.data["before_sent"] = True
            minutes = max(1, round((ends - now) / 60))
            await self.notify(
                None,
                self.cfg.get("before_message") or f"{self.name} · {minutes} min",
                minutes=minutes,
                buttons=False,
            )
            self.log("before_end", f"{minutes} min", "ok")
            return
        if (
            self.cfg["progress_notify"]
            and now - self.data.get("progress_at", 0) >= self.cfg["progress_every"].total_seconds()
        ):
            self.data["progress_at"] = now
            await self._progress(now, ends)

    async def _progress(self, now: float, ends: float | None) -> None:
        info = self.cycle() or {}
        pct = info.get("progress")
        parts = [f"{pct} %" if pct is not None else None]
        if ends:
            parts.append(dt_util.as_local(dt_util.utc_from_timestamp(ends)).strftime("%H:%M"))
        extra: dict[str, Any] = {"sticky": True, "alert_once": True, "persistent": True}
        if pct is not None:
            # Android's progress bar.
            extra.update({"progress": pct, "progress_max": 100})
        await self.notify(None, " · ".join(p for p in parts if p) or self.name, extra=extra, buttons=False)
        self.log("progress", f"{pct if pct is not None else '?'} %", "ok")

    async def _power_done(self, _now: datetime) -> None:
        self._below = None
        await self._done()

    def _learn(self) -> dict[str, Any]:
        """The cycle that ended goes to the history (a cycle shorter than done_for twice is noise)."""
        now = dt_util.utcnow().timestamp()
        start = self.data.get("run_start")
        kwh = self.kwh()
        out: dict[str, Any] = {"kwh": kwh, "cost": self.cost(kwh), "minutes": None}
        if start is not None:
            # The low tail (done_for) is not part of the programme.
            length = now - start - (self.cfg["done_for"].total_seconds() if self.cfg.get("power_entity") else 0)
            if length > 2 * self.cfg["done_for"].total_seconds():
                history = self.history()
                history.append({"d": length, "wh": round(self.data.get("energy_wh", 0.0), 1), "ts": now})
                del history[:-HISTORY]
            out["minutes"] = max(0, round(length / 60))
        self.shared["cycles"] = self.shared.get("cycles", 0) + 1
        self.data["last"] = out
        return out

    async def _done(self) -> None:
        self.data["reminders"] = 0
        self.data["done_at"] = dt_util.utcnow().timestamp()
        last = self._learn()
        self._set_phase("done" if self.cfg.get("door") else "idle")
        summary = " · ".join(
            x
            for x in (
                self.name,
                f"{last['minutes']} min" if last["minutes"] else None,
                f"{last['kwh']:.2f} kWh" if last["kwh"] else None,
                f"{last['cost']:.2f}" if last["cost"] is not None and last["kwh"] else None,
            )
            if x
        )
        variables = {"duration": last["minutes"], "energy": last["kwh"], "cost": last["cost"]}
        if self.active():
            await self.notify(None, self.cfg.get("message") or summary, self.cfg["critical"], **variables)
        self.log("done", summary, "ok")
        if (every := self.cfg.get("maintenance_every")) and self.shared["cycles"] % every == 0:
            if self.active():
                await self.notify(
                    None,
                    self.cfg.get("maintenance_message") or f"{self.name} · {self.shared['cycles']}",
                    buttons=False,
                    cycles=self.shared["cycles"],
                )
            self.log("maintenance", str(self.shared["cycles"]), "ok")
        if self.cfg.get("reminder") and self.cfg.get("door"):
            self.later(self.cfg["reminder"].total_seconds(), self._remind)

    async def _remind(self, _now: datetime) -> None:
        if self.phase != "done":
            return
        count = self.data.get("reminders", 0)
        if count >= self.cfg["max_reminders"]:
            return
        self.data["reminders"] = count + 1
        if self.active():
            # Kept on the phone until the door opens (then cleared, with clear_on_open).
            extra = {"sticky": True, "persistent": True} if self.cfg["clear_on_open"] else None
            await self.notify(None, self.cfg.get("message") or self.name, self.cfg["critical"], extra=extra)
        self.log("reminder", f"{count + 1}/{self.cfg['max_reminders']}", "ok")
        self.later(self.cfg["reminder"].total_seconds(), self._remind)

    async def async_test(self) -> None:
        await self.notify(None, self.cfg.get("message") or self.name, self.cfg["critical"])
        self.log("test", "notification", "ok")

    async def async_cancel(self) -> None:
        self._set_phase("idle")

    def alert_active(self) -> bool:
        return self.phase == "done"

    def current_state(self) -> str:
        return {"running": ST_ACTIVE, "done": ST_WAITING}.get(self.phase, ST_IDLE)

    def attributes(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "power": self.number(self.cfg.get("power_entity")),
            "done_at": self.data.get("done_at"),
            "reminders": self.data.get("reminders", 0),
            "ends": self.ends(),
            "expected_minutes": round(e / 60) if (e := self.expected()) else None,
            "energy_kwh": self.kwh(),
            "cost": self.cost(),
            "cycles": self.shared.get("cycles", 0),
            "maintenance_in": self.maintenance_in(),
            "last_cycle": self.data.get("last"),
        }
