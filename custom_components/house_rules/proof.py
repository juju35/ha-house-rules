"""The proof of grid_dimming: every signal of the grid operator, with the power of the group each minute.

Kept for two years after the signal, as § 14a EnWG asks for in Germany (BK6-22-300, annex 1, 7.3), in a store of its
own: it outlives a rule deleted or renamed, and the integration removed. Of each minute, the highest power seen is
kept (rounded up), so that the proof never looks better than what happened; a minute without a measure is told as such.
"""

from __future__ import annotations

import base64
import csv
import io
import math
import zipfile
from collections.abc import Iterable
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
# A signal is not proven once this share of its minutes has no measure (a restart takes one or two of them).
UNMEASURED = 0.1
UNMEASURED_MIN = 2

RUNNING = "running"
COMPLIED = "complied"
LATE = "late"
RELEASED = "released"  # Given back before the end of the signal.
ABOVE = "above"  # Over before the group had the time to go under its limit.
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
        # The signals that have not ended: (rule, group) -> signal.
        self._open: dict[tuple[str, str], dict[str, Any]] = {}
        self._saved = 0.0
        # What the panel shows, kept as long as it does not change: by rule, and by signal (its place in memory).
        self._summaries: dict[str, dict[str, Any]] = {}
        self._rows: dict[int, tuple[int, dict[str, Any]]] = {}

    async def async_load(self) -> None:
        self.events = list((await self.store.async_load() or {}).get("events", []))
        self._open = {(e["rule"], e["name"]): e for e in self.events if e["end"] is None}

    def _data(self) -> dict[str, Any]:
        return {"events": self.events}

    def changed(self, event: dict[str, Any], now: float, soon: bool = False) -> None:
        """Written at once (`soon`), else every few minutes: a signal lasts, and changes each minute."""
        self._rows.pop(id(event), None)
        self._summaries.pop(event["rule"], None)
        if soon or now - self._saved >= SAVE_EVERY:
            self._saved = now
            self.store.async_delay_save(self._data, 1)

    async def async_flush(self) -> None:
        if self.events:
            await self.store.async_save(self._data())

    def open(self, rule: str, name: str, start: float, limit: float, before: float | None) -> dict[str, Any]:
        """A signal begins. What is older than two years goes."""
        self.events = [e for e in self.events if e["end"] is None or start - e["end"] < KEEP]
        self._rows.clear()
        self._summaries.clear()
        event = {
            "rule": rule,
            "name": name,
            "start": start,
            "end": None,
            "limits": [[start, limit]],  # Since when, and which: the rule may be edited while the signal lasts.
            "before": before,
            "asked": None,  # When the group was first told to draw less.
            "under": None,  # When it was first seen under the limit.
            "measured": False,
            "late": False,
            "ended_by": None,
            "first": None,  # The first minute kept,
            "watts": [],  # and the highest power of each one since (None: not measured).
        }
        self.events.append(event)
        self._open[(rule, name)] = event
        self.changed(event, start, soon=True)
        return event

    def running(self, rule: str, name: str) -> dict[str, Any] | None:
        """The signal of a group that has not ended (found again after a restart)."""
        return self._open.get((rule, name))

    def sample(self, event: dict[str, Any], minute: int, watts: float | None, now: float) -> None:
        """The highest power of a minute; those missed since the last one have none."""
        if event["first"] is None:
            event["first"] = minute
        at = (minute - event["first"]) // 60
        kept = event["watts"]
        if at < 0:
            return
        kept.extend([None] * (at + 1 - len(kept)))
        if watts is not None:
            kept[at] = max(kept[at] or 0, math.ceil(watts))
        self.changed(event, now)

    def close(self, event: dict[str, Any], end: float, why: str) -> None:
        event["end"] = end
        event["ended_by"] = event["ended_by"] or why
        self._open.pop((event["rule"], event["name"]), None)
        self.changed(event, end, soon=True)

    def close_lost(self, rules: Iterable[str]) -> None:
        """The signals of rules that are gone (deleted while Home Assistant was stopped): nothing would end them."""
        known = set(rules)
        for event in [e for e in self._open.values() if e["rule"] not in known]:
            self.close(event, last_seen(event), "interrupted")

    def _row(self, event: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """A signal as the panel lists it, with its year."""
        if id(event) not in self._rows:
            row = {
                "name": event["name"],
                "start": event["start"],
                "end": event["end"],
                "before": event["before"],
                "limit": event["limits"][-1][1],
                "under_after": _after(event),
                "status": status(event),
            }
            self._rows[id(event)] = (_local(event["start"]).year, row)
        return self._rows[id(event)]

    def summary(self, rule: str) -> dict[str, Any]:
        """What the panel shows of a rule: its figures, and its last signals, the latest first."""
        if rule not in self._summaries:
            mine = [self._row(e) for e in self.events if e["rule"] == rule]
            states = [row["status"] for _, row in mine]
            self._summaries[rule] = {
                "proof": {
                    "signals": len(mine),
                    **{key: states.count(key) for key in (COMPLIED, LATE, RELEASED, ABOVE, UNKNOWN)},
                    "years": sorted({year for year, _ in mine}, reverse=True),
                },
                "signals": [row for _, row in mine[: -LISTED - 1 : -1]],
            }
        return self._summaries[rule]

    def export(self, year: int) -> str:
        """The signals begun in `year` (local time) as CSV, a line for each of their minutes."""
        out = io.StringIO()
        write = csv.writer(out)
        write.writerow(COLUMNS)
        for event in list(self.events):
            if _local(event["start"]).year == year:
                write.writerows(_lines(event))
        return out.getvalue()

    def archive(self) -> str:
        """Every year, a CSV file each, in a zip (base64): a plain text of two years may weigh tens of megabytes."""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            for year in sorted({_local(e["start"]).year for e in list(self.events)}):
                # The mark at the start tells a spreadsheet that the names are in UTF-8.
                archive.writestr(f"grid_dimming_{year}.csv", f"\ufeff{self.export(year)}")
        return base64.b64encode(out.getvalue()).decode()


def status(event: dict[str, Any]) -> str:
    """Whether the group kept to its limit. `late`: above it for longer than the rule allows, once at least."""
    if event["late"]:
        return LATE
    if event["end"] is None:
        return RUNNING
    if event["ended_by"] not in ("signal", "interrupted"):
        return RELEASED
    if event["ended_by"] == "interrupted" or not event["measured"]:
        return UNKNOWN
    if _missing(event) > max(UNMEASURED_MIN, UNMEASURED * (event["end"] - event["start"]) / 60):
        return UNKNOWN
    return ABOVE if event["under"] is None else COMPLIED


def _missing(event: dict[str, Any]) -> int:
    """The whole minutes of the signal without a measure."""
    first = event["first"] if event["first"] is not None else 0
    whole = range(math.ceil(event["start"] / 60) * 60, int(event["end"] // 60) * 60, 60)
    kept = event["watts"]
    return sum(not 0 <= (at := (minute - first) // 60) < len(kept) or kept[at] is None for minute in whole)


def last_seen(event: dict[str, Any]) -> float:
    """The end of the last minute recorded: when a signal nobody saw the end of stops being known."""
    return max(event["start"], (event["first"] or 0) + 60 * len(event["watts"]))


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
    who = [_text(event["rule"]), _text(event["name"]), _iso(event["start"]), _iso(event["end"])]
    signal = [
        "" if event["before"] is None else event["before"],
        _iso(event["asked"]),
        "" if event["under"] is None else _after(event),
        status(event),
        event["ended_by"] or "",
    ]
    limits = event["limits"]
    if event["first"] is None:
        return [[*who, limits[0][1], *signal, "", "", "", ""]]
    out = []
    for i, watts in enumerate(list(event["watts"])):
        minute = event["first"] + i * 60
        # The limit of the minute: the lowest one, when it changed within it.
        began = [w for at, w in limits if at <= minute][-1:] or [limits[0][1]]
        limit = min(began + [w for at, w in limits if minute < at < minute + 60])
        before = minute + 60 <= event["start"]
        after = event["end"] is not None and minute >= event["end"]
        out.append(
            [
                *who,
                limit,
                *signal,
                _iso(minute),
                "before" if before else "after" if after else "during",
                "" if watts is None else watts,
                "" if watts is None else "yes" if watts <= limit else "no",
            ]
        )
    return out
