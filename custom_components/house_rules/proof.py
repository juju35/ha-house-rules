"""The proof of grid_dimming: every signal of the grid operator, with the power of the group each minute.

Kept for two years after the signal, as § 14a EnWG asks for in Germany (BK6-22-300, annex 1, 7.3), in a store of its
own: it outlives a rule deleted or renamed, and the integration removed. Of each minute, the highest power seen is
kept, so that the proof never looks better than what happened; a minute without a measure is told as such.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

STORE_KEY = f"{DOMAIN}_dimming"
STORE_VERSION = 1
# Two years, leap day included.
KEEP = 731 * 86400
# Minutes kept before and after a signal.
AROUND = 5
# Seconds between two writes while a signal lasts (its start and its end are written at once).
SAVE_EVERY = 300
LISTED = 40

RUNNING = "running"
COMPLIED = "complied"
LATE = "late"
UNKNOWN = "unknown"

COLUMNS = (
    "rule",
    "group",
    "signal_start",
    "signal_end",
    "limit_w",
    "power_before_w",
    "dimmed_at",
    "under_limit_after_s",
    "status",
    "ended_by",
    "minute",
    "phase",
    "highest_power_w",
    "within_limit",
)


class Proof:
    """The signals recorded, the oldest first."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.events: list[dict[str, Any]] = []
        self._saved = 0.0
        self._summaries: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        self.events = list((await self.store.async_load() or {}).get("events", []))

    def _data(self) -> dict[str, Any]:
        return {"events": self.events}

    def save(self, now: float, soon: bool = False) -> None:
        """Written at once (`soon`), else every few minutes: a signal lasts, and changes each minute."""
        self._summaries.clear()
        if soon or now - self._saved >= SAVE_EVERY:
            self._saved = now
            self.store.async_delay_save(self._data, 1)

    async def async_flush(self) -> None:
        if self.events:
            await self.store.async_save(self._data())

    def open(self, rule: str, name: str, start: float, limit: float, before: float | None) -> dict[str, Any]:
        """A signal begins. What is older than two years goes."""
        self.events = [e for e in self.events if e["end"] is None or start - e["end"] < KEEP]
        event = {
            "rule": rule,
            "name": name,
            "start": start,
            "end": None,
            "limit": limit,
            "before": before,
            "asked": None,  # When the group was first told to draw less.
            "under": None,  # When it was first seen under the limit.
            "late": False,
            "ended_by": None,
            "samples": [],  # [the minute, the highest power seen in it (None: not measured)]
        }
        self.events.append(event)
        self.save(start, soon=True)
        return event

    def running(self, rule: str, name: str) -> dict[str, Any] | None:
        """The signal of a group that has not ended (found again after a restart)."""
        return next(
            (e for e in reversed(self.events) if e["end"] is None and e["rule"] == rule and e["name"] == name), None
        )

    def summary(self, rule: str) -> dict[str, Any]:
        """What the panel shows of a rule: its figures, and its last signals, the latest first."""
        if rule not in self._summaries:
            mine = [e for e in self.events if e["rule"] == rule]
            states = [status(e) for e in mine]
            self._summaries[rule] = {
                "proof": {
                    "signals": len(mine),
                    **{key: states.count(key) for key in (COMPLIED, LATE, UNKNOWN)},
                    "years": sorted({_local(e["start"]).year for e in self.events}, reverse=True),
                },
                "signals": [
                    {
                        "name": e["name"],
                        "start": e["start"],
                        "end": e["end"],
                        "before": e["before"],
                        "limit": e["limit"],
                        "under_after": _after(e),
                        "status": state,
                    }
                    for e, state in list(zip(mine, states, strict=True))[: -LISTED - 1 : -1]
                ],
            }
        return self._summaries[rule]

    def export(self, year: int | None) -> str:
        """The signals begun in `year` (local time; none: all of them) as CSV, a line for each of their minutes."""
        out = io.StringIO()
        write = csv.writer(out)
        write.writerow(COLUMNS)
        for event in self.events:
            if year is None or _local(event["start"]).year == year:
                write.writerows(_lines(event))
        return out.getvalue()


def status(event: dict[str, Any]) -> str:
    """Whether the group kept to its limit. `late`: above it for longer than the rule allows, once at least."""
    if event["late"]:
        return LATE
    if event["end"] is None:
        return RUNNING
    return UNKNOWN if event["under"] is None else COMPLIED


def _after(event: dict[str, Any]) -> int | None:
    return None if event["under"] is None else round(event["under"] - event["start"])


def _local(ts: float) -> datetime:
    return dt_util.as_local(datetime.fromtimestamp(ts, UTC))


def _iso(ts: float | None) -> str:
    return "" if ts is None else _local(ts).isoformat(timespec="seconds")


def _text(value: str) -> str:
    """A name as a spreadsheet shows it, never as a formula it would run."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def _lines(event: dict[str, Any]) -> list[list[Any]]:
    """Each minute from the first one kept to the last: one without a measure has no power, and is not skipped."""
    signal = [
        _text(event["rule"]),
        _text(event["name"]),
        _iso(event["start"]),
        _iso(event["end"]),
        event["limit"],
        "" if event["before"] is None else event["before"],
        _iso(event["asked"]),
        "" if event["under"] is None else _after(event),
        status(event),
        event["ended_by"] or "",
    ]
    seen = dict(event["samples"])
    if not seen:
        return [[*signal, "", "", "", ""]]
    out = []
    for minute in range(min(seen), max(seen) + 60, 60):
        watts = seen.get(minute)
        before = minute + 60 <= event["start"]
        after = event["end"] is not None and minute >= event["end"]
        out.append(
            [
                *signal,
                _iso(minute),
                "before" if before else "after" if after else "during",
                "" if watts is None else watts,
                "" if watts is None else "yes" if watts <= event["limit"] else "no",
            ]
        )
    return out
