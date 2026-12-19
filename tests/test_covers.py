"""cover_schedule: the daily routine of the covers, end to end on a test Home Assistant."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.house_rules.schema import validate_rule

from .test_rules import FROZEN, later, setup


@pytest.fixture
def calls(hass: HomeAssistant) -> dict[str, list]:
    """Filled by setup() with the mocked services (as in test_rules)."""
    hass.data["test_calls"] = out = {}
    return out


@pytest.fixture(autouse=True)
def _freeze(freezer):
    FROZEN["freezer"] = freezer
    yield
    FROZEN.clear()


ROUTINE = """
rules:
  - id: covers
    type: cover_schedule
    covers: [cover.kitchen, cover.office]
    close: {at: "21:00"}
    open: {at: "07:00"}
"""


def at(hass: HomeAssistant, day: int, hour: int, minute: int = 0) -> datetime:
    """June 2026, local time: the 10th is a Wednesday, the 13th a Saturday."""
    return datetime(2026, 6, day, hour, minute, tzinfo=dt_util.get_time_zone(hass.config.time_zone))


def move_to(hass: HomeAssistant, when: datetime) -> None:
    now = dt_util.utcnow()
    later(hass, (when - now).total_seconds())


def covers(hass: HomeAssistant, state: str = "closed", *entities: str) -> None:
    for cover in entities or ("cover.kitchen", "cover.office"):
        hass.states.async_set(cover, state, {"current_position": 0 if state == "closed" else 100})


def moved(calls, service: str) -> list[str]:
    return [c.data["entity_id"] for c in calls[f"cover.{service}"]]


@pytest.fixture
async def morning(hass: HomeAssistant):
    FROZEN["freezer"].move_to(at(hass, 10, 6))
    covers(hass)


async def test_schema():
    rule = validate_rule(
        {
            "id": "c",
            "type": "cover_schedule",
            "covers": ["cover.a", {"entity_id": "cover.b", "auto": "input_boolean.b", "close_position": 20}],
            "close": {"sunset": "-00:15:00"},
            "open": {"sunrise": 10},
        }
    )
    assert [c["entity_id"] for c in rule["covers"]] == ["cover.a", "cover.b"]
    assert rule["close"]["position"] == 0 and rule["open"]["position"] == 100
    assert rule["open"]["sunrise"].total_seconds() == 600
    for bad in (
        {"covers": ["cover.a"]},  # neither close nor open
        {"close": {"at": "21:00"}},  # no cover, no room
        {"covers": ["light.a"], "close": {}},
        {"covers": ["cover.a"], "close": {}, "hot_above": 24},  # no outdoor temperature
        {"covers": ["cover.a"], "close": {"at": "00:30"}},  # after midnight: not an evening
    ):
        with pytest.raises(vol.Invalid):
            validate_rule({"id": "c", "type": "cover_schedule", **bad})


async def test_open_then_close(hass: HomeAssistant, calls, morning):
    manager = await setup(hass, ROUTINE)
    rule = manager.rules["covers"]
    assert rule.status()["detail"] == "open 07:00"
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.kitchen", "cover.office"]
    covers(hass, "open")
    await hass.async_block_till_done()
    assert rule.status()["detail"] == "close 21:00"
    move_to(hass, at(hass, 10, 21, 1))
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.kitchen", "cover.office"]
    assert rule.status()["detail"] == "open 07:00"
    # Once a day.
    later(hass, 600)
    await hass.async_block_till_done()
    assert len(calls["cover.close_cover"]) == 2


async def test_nothing_caught_up_when_added(hass: HomeAssistant, calls):
    FROZEN["freezer"].move_to(at(hass, 10, 22))
    covers(hass, "open")
    await setup(hass, ROUTINE)
    later(hass, 60)
    await hass.async_block_till_done()
    assert not calls["cover.close_cover"] and not calls["cover.open_cover"]


async def test_sun_and_not_before(hass: HomeAssistant, calls, morning):
    manager = await setup(
        hass,
        """
rules:
  - id: covers
    type: cover_schedule
    covers: [cover.kitchen]
    close: {sunset: "00:15:00", not_before: "19:00"}
    open: {sunrise: "00:10:00", not_before: "07:00", not_before_weekend: "09:00"}
""",
    )
    rule = manager.rules["covers"]
    day = at(hass, 10, 0).date()
    sunrise, sunset = rule._sun("sunrise", day), rule._sun("sunset", day)
    assert rule.open_time(day) == max(sunrise + timedelta(minutes=10), at(hass, 10, 7))
    assert rule.open_time(at(hass, 13, 0).date()) == at(hass, 13, 9)  # Saturday
    assert rule.close_time(day) == max(sunset + timedelta(minutes=15), at(hass, 10, 19))


async def test_close_when_dark(hass: HomeAssistant, calls, morning):
    hass.states.async_set("sensor.lux", "300")
    FROZEN["freezer"].move_to(at(hass, 10, 18))
    covers(hass, "open")
    await setup(
        hass,
        """
rooms:
  Living: {illuminance: sensor.lux, covers: [cover.kitchen]}
rules:
  - id: covers
    type: cover_schedule
    room: Living
    close: {at: "22:00", dark_below: 20, not_before: "19:00"}
""",
    )
    hass.states.async_set("sensor.lux", "10")
    await hass.async_block_till_done()
    assert not calls["cover.close_cover"]  # not before 19:00
    move_to(hass, at(hass, 10, 19, 1))
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.kitchen"]


async def test_hot_morning_stays_closed(hass: HomeAssistant, calls, morning):
    hass.states.async_set("sensor.outdoor", "26")
    manager = await setup(
        hass,
        ROUTINE + "    hot_above: 24\n    outdoor_temperature: sensor.outdoor\n",
    )
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]
    assert manager.journal[-1]["action"] == "kept_closed"
    later(hass, 3600)
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]


async def test_open_on_wake(hass: HomeAssistant, calls, morning):
    hass.states.async_set("binary_sensor.bedroom", "on")
    covers(hass, "closed", "cover.bedroom")
    manager = await setup(
        hass,
        """
rooms:
  Bedroom: {presence: binary_sensor.bedroom, covers: [cover.bedroom]}
rules:
  - id: bedroom
    type: cover_schedule
    room: Bedroom
    open: {at: "07:00", on_wake: true, latest: "10:00"}
""",
    )
    rule = manager.rules["bedroom"]
    # Up before the morning: not a wake-up.
    hass.states.async_set("binary_sensor.bedroom", "off")
    hass.states.async_set("binary_sensor.bedroom", "on")
    await hass.async_block_till_done()
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]
    assert rule.status()["state"] == "waiting"
    hass.states.async_set("binary_sensor.bedroom", "off")
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.bedroom"]


async def test_open_on_wake_latest(hass: HomeAssistant, calls, morning):
    hass.states.async_set("binary_sensor.bedroom", "on")
    hass.states.async_set("input_boolean.dnd", "off")
    covers(hass, "closed", "cover.bedroom")
    await setup(
        hass,
        """
rules:
  - id: bedroom
    type: cover_schedule
    covers: [cover.bedroom]
    open: {at: "07:00", on_wake: true, presence: [binary_sensor.bedroom], latest: "10:00"}
    hold_while: [input_boolean.dnd]
""",
    )
    hass.states.async_set("input_boolean.dnd", "on")
    move_to(hass, at(hass, 10, 10, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]  # do not disturb
    hass.states.async_set("input_boolean.dnd", "off")
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.bedroom"]


async def test_nap_holds_the_opening(hass: HomeAssistant, calls, morning):
    hass.states.async_set("schedule.nap", "on")
    covers(hass, "closed", "cover.bedroom")
    await setup(
        hass,
        """
rooms:
  Bedroom: {covers: [cover.bedroom], naps: [schedule.nap]}
rules:
  - {id: bedroom, type: cover_schedule, room: Bedroom, open: {at: "07:00"}}
""",
    )
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]
    hass.states.async_set("schedule.nap", "off")
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.bedroom"]


async def test_per_cover_switches(hass: HomeAssistant, calls, morning):
    hass.states.async_set("input_boolean.kitchen_auto", "off")
    manager = await setup(
        hass,
        """
rules:
  - id: covers
    type: cover_schedule
    covers: [{entity_id: cover.kitchen, auto: input_boolean.kitchen_auto}, cover.office, cover.hall]
    open: {at: "07:00", position: 60}
""",
    )
    covers(hass, "closed", "cover.hall")
    hass.states.async_set("cover.office", "closed", {"current_position": 0, "supported_features": 15})
    switches = [s for s in hass.states.async_entity_ids("switch") if "covers" in s and "routine" in s]
    assert len(switches) == 3
    hall = next(s for s in switches if "hall" in s)
    assert hass.states.get(hall).state == "on"
    manager.rules["covers"].set_paused("cover.hall", True)
    await hass.async_block_till_done()
    assert hass.states.get(hall).state == "off"
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    # The kitchen's own "auto" is off, the hall's routine switch too; the office goes to 60 %.
    assert not calls["cover.open_cover"]
    assert [(c.data["entity_id"], c.data["position"]) for c in calls["cover.set_cover_position"]] == [
        ("cover.office", 60)
    ]


async def test_covers_of_a_routine_follow_the_config(hass: HomeAssistant, calls, morning):
    manager = await setup(hass, ROUTINE)
    count = lambda: len([s for s in hass.states.async_entity_ids("switch") if "routine" in s])  # noqa: E731
    assert count() == 2
    raw = dict(manager.raw["rules"][0], covers=["cover.kitchen"])
    await manager.async_save_rule(raw)
    await hass.async_block_till_done()
    assert count() == 1


def smart_comfort(hass: HomeAssistant, targets: dict[str, str | None]) -> None:
    entry = er.async_get(hass).async_get_or_create("sensor", "smart_comfort", "room_living")
    hass.states.async_set(entry.entity_id, "ok", {"devices": {c: {"target": t} for c, t in targets.items()}})


async def test_smart_comfort_holding_a_cover(hass: HomeAssistant, calls, morning):
    smart_comfort(hass, {"cover.kitchen": "shade", "cover.office": None})
    manager = await setup(hass, ROUTINE)
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.office"]
    assert manager.rules["covers"].status()["state"] == "active"
    # The sun is gone: Smart Comfort lets it go (puts it back where it was, closed) and the morning opening follows.
    smart_comfort(hass, {"cover.kitchen": "restore", "cover.office": None})
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.office", "cover.kitchen"]


async def test_smart_comfort_cover_moved_by_hand(hass: HomeAssistant, calls, morning):
    smart_comfort(hass, {"cover.kitchen": "shade"})
    manager = await setup(hass, ROUTINE)
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    covers(hass, "open", "cover.office")
    await hass.async_block_till_done()
    later(hass, 300)
    # Opened by hand while Smart Comfort holds it: Smart Comfort's own business, not a move by hand.
    covers(hass, "open", "cover.kitchen")
    await hass.async_block_till_done()
    assert manager.journal[-1]["action"] == "opened"
    covers(hass, "closed", "cover.office")  # closed by hand
    await hass.async_block_till_done()
    assert manager.journal[-1]["action"] == "cover_by_hand"
    assert manager.rules["covers"].attributes()["covers"][1]["by_hand"]


async def test_evening_wins_over_smart_comfort(hass: HomeAssistant, calls, morning):
    FROZEN["freezer"].move_to(at(hass, 10, 20))
    covers(hass, "open", "cover.office")
    covers(hass, "closed", "cover.kitchen")
    smart_comfort(hass, {"cover.kitchen": "shade", "cover.office": "restore"})  # the office: restored this afternoon
    await setup(hass, ROUTINE)
    move_to(hass, at(hass, 10, 21, 1))
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.office"]  # the kitchen is closed already, for the sun
    covers(hass, "closed", "cover.office")
    await hass.async_block_till_done()
    later(hass, 300)
    # Smart Comfort puts the kitchen back where it was before the sun (open): the move comes before its sensor says so.
    covers(hass, "open", "cover.kitchen")
    await hass.async_block_till_done()
    assert len(calls["cover.close_cover"]) == 1
    smart_comfort(hass, {"cover.kitchen": "restore", "cover.office": "restore"})
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.office", "cover.kitchen"]
    # Once: opened by hand later in the evening, it stays — and so does the office, whose "restore" is old.
    covers(hass, "closed", "cover.kitchen")
    await hass.async_block_till_done()
    later(hass, 300)
    covers(hass, "open", "cover.kitchen", "cover.office")
    await hass.async_block_till_done()
    later(hass, 60)
    await hass.async_block_till_done()
    assert len(calls["cover.close_cover"]) == 2


async def test_on_wake_without_anything_to_watch(hass: HomeAssistant, calls, morning):
    covers(hass, "closed", "cover.bedroom")
    await setup(
        hass,
        """
rules:
  - {id: bedroom, type: cover_schedule, covers: [cover.bedroom], open: {at: "07:00", on_wake: true}}
""",
    )
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.bedroom"]


async def test_moved_by_hand_in_the_evening_stays(hass: HomeAssistant, calls, morning):
    FROZEN["freezer"].move_to(at(hass, 10, 20))
    covers(hass, "open")
    manager = await setup(hass, ROUTINE)
    move_to(hass, at(hass, 10, 21, 1))
    await hass.async_block_till_done()
    covers(hass, "closed")
    later(hass, 300)
    covers(hass, "open", "cover.office")  # opened by hand
    await hass.async_block_till_done()
    assert len(calls["cover.close_cover"]) == 2
    assert manager.rules["covers"].attributes()["covers"][1]["by_hand"]


async def test_paused_evening_closes_once_it_may_act(hass: HomeAssistant, calls, morning):
    FROZEN["freezer"].move_to(at(hass, 10, 20))
    covers(hass, "open")
    manager = await setup(hass, ROUTINE)
    rule = manager.rules["covers"]
    rule.snooze(7200)
    move_to(hass, at(hass, 10, 21, 1))
    await hass.async_block_till_done()
    assert not calls["cover.close_cover"]
    rule.snooze(None)
    later(hass, 60)
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.kitchen", "cover.office"]


async def test_opened_by_hand_while_smart_comfort_shades(hass: HomeAssistant, calls, morning):
    FROZEN["freezer"].move_to(at(hass, 10, 20))
    covers(hass, "closed", "cover.kitchen")
    covers(hass, "open", "cover.office")
    smart_comfort(hass, {"cover.kitchen": "shade"})
    manager = await setup(hass, ROUTINE)
    move_to(hass, at(hass, 10, 21, 1))
    await hass.async_block_till_done()
    later(hass, 300)
    covers(hass, "open", "cover.kitchen")  # by hand, Smart Comfort still shading it
    await hass.async_block_till_done()
    later(hass, 600)
    smart_comfort(hass, {"cover.kitchen": "restore"})  # 10 min later: not Smart Comfort's move
    await hass.async_block_till_done()
    assert moved(calls, "close_cover") == ["cover.office"]
    assert manager.journal[-1]["action"] == "cover_by_hand"


async def test_paused_morning_opens_until_noon_only(hass: HomeAssistant, calls, morning):
    manager = await setup(hass, ROUTINE)
    rule = manager.rules["covers"]
    rule.snooze(3 * 3600)  # until 09:00
    move_to(hass, at(hass, 10, 7, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]
    move_to(hass, at(hass, 10, 9, 1))
    await hass.async_block_till_done()
    assert moved(calls, "open_cover") == ["cover.kitchen", "cover.office"]


async def test_paused_morning_skipped_after_noon(hass: HomeAssistant, calls, morning):
    manager = await setup(hass, ROUTINE)
    rule = manager.rules["covers"]
    rule.snooze(7 * 3600)  # until 13:00
    move_to(hass, at(hass, 10, 12, 1))
    await hass.async_block_till_done()
    move_to(hass, at(hass, 10, 13, 1))
    await hass.async_block_till_done()
    assert not calls["cover.open_cover"]
    # The pause ran out too (its end in the journal).
    last = [e for e in manager.journal if e["action"] != "pause_end"][-1]
    assert last["action"] == "opened"
    assert last["result"] == "skipped"
