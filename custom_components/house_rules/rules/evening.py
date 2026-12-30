"""What presence_sim really did, evening by evening: one record per period the simulation had to light, kept a week.

Times are seconds since local midnight, like the plan's."""

from __future__ import annotations

from typing import Any

KEEP_DAYS = 7  # Evenings kept, besides today's.
RETRY = (60, 120, 300, 600)  # A light that does not answer: asked again after this long, then at the last pace.

UNREACHABLE = "unavailable"
NO_ANSWER = "no_answer"


class Evenings:
    """The records, in the rule's persisted state (`pages`: day -> records)."""

    def __init__(self, pages: dict[str, list[dict[str, Any]]]) -> None:
        self.pages = pages

    def turn(self, today: str) -> None:
        """A new day: the evening before is over, and the oldest ones go."""
        for day, records in self.pages.items():
            if day != today:
                for record in records:
                    _close(record, 86400)
        for day in sorted(self.pages)[: -KEEP_DAYS - 1]:
            del self.pages[day]

    def record(self, day: str, light: str, period: tuple[float, float]) -> dict[str, Any]:
        """The record of a period, opened (again, when the simulation had stopped within it)."""
        start, end = round(period[0]), round(period[1])
        page = self.pages.setdefault(day, [])
        for record in page:
            if record["light"] == light and record["start"] == start:
                if "closed" in record:
                    del record["closed"]
                    record.update(tries=0, next=0, hand=False)
                record["end"] = end
                return record
        record = {
            "light": light,
            "start": start,
            "end": end,
            "spans": [],  # When it was really on: [from, to], `to` None while it lasts.
            "tries": 0,
            "next": 0,  # Not asked again before.
            "reason": None,  # Why it did not light (kept once it does: it was late).
            "hand": False,  # Turned off or on again by someone within the period: left alone.
        }
        page.append(record)
        return record

    def open(self, day: str, light: str) -> dict[str, Any] | None:
        """The record of the period `light` is in."""
        return next((r for r in self.pages.get(day, []) if r["light"] == light and "closed" not in r), None)

    def close(self, day: str, seconds: float, light: str | None = None, but: dict[str, Any] | None = None) -> None:
        """The periods of `light` (all lights without it) are over, `but` this one."""
        for record in self.pages.get(day, []):
            if record is not but and light in (None, record["light"]):
                _close(record, seconds)

    def failing(self, day: str) -> list[str]:
        """The lights that should be on now and did not light."""
        return sorted({r["light"] for r in self.pages.get(day, []) if "closed" not in r and _failed(r)})

    def today(self, day: str) -> list[dict[str, Any]]:
        return [{k: v for k, v in r.items() if k not in ("next", "refused")} for r in self.pages.get(day, [])]

    def past(self, today: str) -> list[dict[str, Any]]:
        """The evenings before, the latest first: how many periods were lit, and those that were not."""
        out = []
        for day in sorted((d for d, page in self.pages.items() if d < today and page), reverse=True)[:KEEP_DAYS]:
            page = self.pages[day]
            spans = [span for r in page for span in r["spans"]]
            out.append(
                {
                    "day": day,
                    "total": len(page),
                    "done": sum(1 for r in page if r["spans"]),
                    "from": min((s[0] for s in spans), default=None),
                    "to": max((s[1] or 86400 for s in spans), default=None),
                    "failed": [
                        {
                            "light": r["light"],
                            "start": r["start"],
                            "end": r.get("closed", r["end"]),
                            "reason": r["reason"],
                        }
                        for r in page
                        if not r["spans"]
                    ],
                }
            )
        return out


def lit(record: dict[str, Any]) -> bool:
    """The light is on now, as far as the record knows."""
    return bool(record["spans"]) and record["spans"][-1][1] is None


def _failed(record: dict[str, Any]) -> bool:
    return bool(record["reason"]) and not record["spans"]


def _close(record: dict[str, Any], seconds: float) -> None:
    if "closed" in record:
        return
    record["closed"] = min(round(seconds), record["end"])
    if lit(record):
        record["spans"][-1][1] = max(record["spans"][-1][0], record["closed"])
