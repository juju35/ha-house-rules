"""2.0.0: master switch, pause and its end, manual backoff, the journal's why, restored timers, cycle_done's estimate,
energy, cost and notifications, vacuum room events, learned presence simulation, solar surplus, suggestions, Assist."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import intent
from homeassistant.util import dt as dt_util

from custom_components.house_rules.schema import validate_rule

from .test_new_rules import entities, start, tick
from .test_rules import FROZEN


@pytest.fixture
def calls(hass: HomeAssistant) -> dict[str, list]:
    """Filled by start(): the mocked services."""
    hass.data["test_calls"] = out = {}
    return out


@pytest.fixture(autouse=True)
def _freeze(freezer):
    FROZEN["freezer"] = freezer
    yield
    FROZEN.clear()


AUTO_OFF = """
rules:
  - id: kettle
    type: auto_off
    entity_id: switch.kettle
    duration: 600
    manual_backoff: 1800
"""


# ---------- master switch ----------
async def test_master_switch_stops_every_rule(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "on")
    manager = await start(hass, AUTO_OFF, calls)
    await manager.async_set_master(False)
    assert hass.states.get("switch.house_rules_all_rules").state == "off"
    await tick(hass, 700, 15)
    assert not calls["switch.turn_off"]
    rule = manager.rules["kettle"]
    assert rule.status()["blocked"] == "master"
    # The journal says why, once.
    skipped = [e for e in manager.journal if e["action"] == "skipped"]
    assert len(skipped) == 1 and skipped[0]["detail"].endswith("master")
    await manager.async_set_master(True)
    await tick(hass, 16, 15)
    assert entities(calls["switch.turn_off"]) == ["switch.kettle"]
    assert [e["action"] for e in manager.journal if e["action"].startswith("master")] == ["master_off", "master_on"]


# ---------- pause ----------
async def test_pause_ends_by_itself_in_the_journal(hass: HomeAssistant, calls):
    manager = await start(hass, AUTO_OFF, calls)
    rule = manager.rules["kettle"]
    rule.snooze(60)
    assert manager.journal[-1]["action"] == "snoozed"
    await tick(hass, 70)
    assert rule.snoozed_until is None
    assert manager.journal[-1]["action"] == "pause_end"
    assert [e["action"] for e in manager.journal].count("pause_end") == 1


# ---------- manual backoff ----------
async def test_manual_backoff_by_hand_only(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "off")
    manager = await start(hass, AUTO_OFF, calls)
    rule = manager.rules["kettle"]
    # An automation (a parent context) is not "by hand".
    hass.states.async_set("switch.kettle", "on", context=Context(parent_id="automation"))
    await hass.async_block_till_done()
    assert rule.backoff_until is None
    hass.states.async_set("switch.kettle", "off")
    await hass.async_block_till_done()
    assert rule.backoff_until is not None
    assert rule.status()["state"] == "backoff"
    assert rule.status()["backoff_entity"] == "switch.kettle"
    hass.states.async_set("switch.kettle", "on")
    await tick(hass, 700, 15)
    assert not calls["switch.turn_off"]  # stepping back
    rule.snooze(None)  # Resume
    assert rule.backoff_until is None
    assert manager.journal[-1]["action"] == "pause_end"


async def test_manual_backoff_physical_ignores_the_app(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "off")
    manager = await start(hass, AUTO_OFF.replace("1800", "1800\n    manual_from: physical"), calls)
    rule = manager.rules["kettle"]
    hass.states.async_set("switch.kettle", "on", context=Context(user_id="someone"))
    await hass.async_block_till_done()
    assert rule.backoff_until is None
    hass.states.async_set("switch.kettle", "off")
    await hass.async_block_till_done()
    assert rule.backoff_until is not None


def test_manual_from_is_checked():
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "a", "type": "auto_off", "entity_id": "switch.a", "manual_from": "hand"})


# ---------- restored timers ----------
async def restart(hass: HomeAssistant, minutes: float):
    """Home Assistant stopped for `minutes`, then started again: a new manager reads what the old one kept."""
    from custom_components.house_rules.const import DOMAIN

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_unload(entry.entry_id)
    FROZEN["freezer"].tick(timedelta(minutes=minutes))
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data


async def test_timer_restored_after_restart(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "on")
    manager = await start(hass, AUTO_OFF, calls)
    await tick(hass, 16, 15)
    rule = manager.rules["kettle"]
    assert rule.timers()
    # Home Assistant restarts five minutes later: the timer kept goes on from where it was.
    manager = await restart(hass, minutes=5)
    await tick(hass, 16, 15)
    restored = [e for e in manager.journal if e["action"] == "restored"]
    assert restored and "min" in restored[-1]["detail"]
    assert manager.snapshot()["restored"]["count"] == 1
    assert not calls["switch.turn_off"]


async def test_expired_timer_restarts_on_request(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "on")
    manager = await start(hass, AUTO_OFF.replace("1800", "1800\n    expired_on_restart: restart"), calls)
    await tick(hass, 16, 15)
    manager = await restart(hass, minutes=20)
    await tick(hass, 16, 15)
    assert not calls["switch.turn_off"]  # counts again from the restart
    assert manager.journal[-1]["detail"].endswith("restart")
    await tick(hass, 600, 15)
    assert entities(calls["switch.turn_off"]) == ["switch.kettle"]


# ---------- cycle_done ----------
WASHER = """
settings: {notify: notify.phone}
rules:
  - id: washer
    type: cycle_done
    power_entity: sensor.washer_power
    done_for: 60
    door: binary_sensor.washer_door
    reminder: 600
    price: 0.25
    notify_before: 600
    maintenance_every: 4
"""


async def run_cycle(hass: HomeAssistant, minutes: int, watts: int = 1000) -> None:
    hass.states.async_set("sensor.washer_power", str(watts))
    await hass.async_block_till_done()
    await tick(hass, minutes * 60, 60)
    hass.states.async_set("sensor.washer_power", "0")
    await tick(hass, 70, 10)
    hass.states.async_set("binary_sensor.washer_door", "on")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.washer_door", "off")
    await hass.async_block_till_done()


async def test_cycle_learns_its_length_energy_and_cost(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.washer_power", "0")
    hass.states.async_set("binary_sensor.washer_door", "off")
    manager = await start(hass, WASHER, calls)
    rule = manager.rules["washer"]
    calls["notify.phone"].clear()
    await run_cycle(hass, 60)
    last = rule.attributes()["last_cycle"]
    assert last["minutes"] == 60
    assert last["kwh"] == pytest.approx(1.0, abs=0.05)
    assert last["cost"] == pytest.approx(0.25, abs=0.02)
    done = [c for c in calls["notify.phone"] if "kWh" in c.data["message"]]
    assert done and "60 min" in done[0].data["message"]
    # The door opened: the reminder leaves the phone.
    assert any(c.data["message"] == "clear_notification" for c in calls["notify.phone"])
    for _ in range(2):
        await run_cycle(hass, 60)
    assert rule.expected() == pytest.approx(3600, abs=60)
    calls["notify.phone"].clear()
    # The fourth cycle: an estimated end, a notification before it, then the maintenance reminder.
    hass.states.async_set("sensor.washer_power", "1000")
    await hass.async_block_till_done()
    await tick(hass, 600, 60)
    cycle = manager.cycles()[0]
    assert cycle["phase"] == "running" and cycle["ends"] is not None
    assert 10 <= cycle["progress"] <= 20
    await tick(hass, 2460, 60)
    before = [c for c in calls["notify.phone"] if c.data["message"].endswith("min")]
    assert len(before) == 1
    hass.states.async_set("sensor.washer_power", "0")
    await tick(hass, 70, 10)
    assert rule.shared["cycles"] == 4
    assert any(e["action"] == "maintenance" for e in manager.journal)
    assert rule.maintenance_in() == 4


async def test_cycle_progress_notification(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.washer_power", "0")
    manager = await start(
        hass,
        "settings: {notify: notify.phone}\nrules:\n  - {id: washer, type: cycle_done,"
        " power_entity: sensor.washer_power, progress_notify: true, progress_every: 600}\n",
        calls,
    )
    calls["notify.phone"].clear()
    hass.states.async_set("sensor.washer_power", "800")
    # One at the first minute's check, the next one 10 min later, whatever the checks' alignment (the third would be
    # 20 min in).
    await tick(hass, 1000, 60)
    progress = [c for c in calls["notify.phone"] if c.data["data"].get("sticky")]
    assert len(progress) == 2
    assert progress[0].data["data"]["tag"] == "house_rules_washer"
    assert manager.rules["washer"].current_state() == "active"


# ---------- vacuum ----------
VACUUM = """
rooms:
  Kitchen: {light: light.kitchen, naps: [input_boolean.nap_kitchen]}
  Hall: {light: light.hall}
rules:
  - {id: follow, type: vacuum_follow, vacuum: vacuum.robot, room_sensor: sensor.robot_room}
  - {id: guard, type: vacuum_guard, vacuum: vacuum.robot, room_sensor: sensor.robot_room, during_naps: true}
"""


async def test_vacuum_room_events_and_nap_guard(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.robot_room", "Hall")
    hass.states.async_set("input_boolean.nap_kitchen", "off")
    await start(hass, VACUUM, calls)
    events = []
    hass.bus.async_listen("house_rules_vacuum_room", lambda e: events.append(e.data))
    hass.states.async_set("sensor.robot_room", "Kitchen")
    await hass.async_block_till_done()
    await tick(hass, 120, 60)
    hass.states.async_set("sensor.robot_room", "Hall")
    await hass.async_block_till_done()
    kinds = [(e["event"], e["room"]) for e in events]
    assert ("entered", "Kitchen") in kinds and ("left", "Kitchen") in kinds
    left = next(e for e in events if e["event"] == "left" and e["room"] == "Kitchen")
    assert left["duration"] >= 120
    calls["vacuum.return_to_base"] = []
    from pytest_homeassistant_custom_component.common import async_mock_service

    calls["vacuum.return_to_base"] = async_mock_service(hass, "vacuum", "return_to_base")
    hass.states.async_set("input_boolean.nap_kitchen", "on")
    hass.states.async_set("sensor.robot_room", "Kitchen")
    await hass.async_block_till_done()
    assert len(calls["vacuum.return_to_base"]) == 1


# ---------- presence_sim learned ----------
async def test_presence_sim_learns_the_weekday_habits(hass: HomeAssistant, calls):
    manager = await start(
        hass,
        "rules:\n  - {id: sim, type: presence_sim, lights: [light.living], mode: learned, weeks: 3, jitter: 0,"
        " duration_jitter: 0}\n",
        calls,
    )
    rule = manager.rules["sim"]

    def day(weeks: int, on: tuple[float, float] | None):
        base = dt_util.start_of_local_day(dt_util.now() - timedelta(days=7 * weeks))
        states = [SimpleNamespace(state="off", last_changed=base)]
        if on:
            states += [
                SimpleNamespace(state="on", last_changed=base + timedelta(hours=on[0])),
                SimpleNamespace(state="off", last_changed=base + timedelta(hours=on[1])),
            ]
        return {"light.living": states}

    weeks = {1: day(1, (19, 21)), 2: day(2, (19, 21)), 3: day(3, None)}

    async def history(now, days_back):
        return {k: [(s, e) for s, e in rule_periods(v)] for k, v in weeks[days_back // 7].items()}

    def rule_periods(states):
        out, since = [], None
        base = states[0].last_changed
        for st in states:
            at = (st.last_changed - base).total_seconds()
            if st.state == "on":
                since = at
            elif since is not None:
                out.append((since, at))
                since = None
        return out

    with patch.object(rule, "_history", side_effect=history):
        await rule.async_test()
    assert rule.source == "habits"
    # Two weeks out of three: the usual evening (19:00-21:00).
    assert rule.plan["light.living"] == [(19 * 3600, 21 * 3600)]
    assert rule.attributes()["plan"]["light.living"] == ["19:00–21:00"]


# ---------- solar surplus ----------
SURPLUS = """
rules:
  - id: sun
    type: load_shedding
    surplus_entity: sensor.grid_export
    surplus_loads:
      - {entity_id: switch.water_heater, power: 1200, for: 120, min_on: 600}
      - {entity_id: switch.pool_pump, power: 750, for: 120, min_on: 0}
    surplus_margin: 100
    surplus_off_after: 120
"""


async def test_solar_surplus_turns_loads_on_then_off(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.grid_export", "0", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.water_heater", "off")
    hass.states.async_set("switch.pool_pump", "off")
    manager = await start(hass, SURPLUS, calls)
    rule = manager.rules["sun"]
    hass.states.async_set("sensor.grid_export", "1500", {"unit_of_measurement": "W"})
    await tick(hass, 60)
    assert not calls["switch.turn_on"]  # not stable long enough
    await tick(hass, 70)
    assert entities(calls["switch.turn_on"]) == ["switch.water_heater"]
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("sensor.grid_export", "-500", {"unit_of_measurement": "W"})
    await tick(hass, 300)
    assert not calls["switch.turn_off"]  # min_on not reached
    await tick(hass, 400)
    assert entities(calls["switch.turn_off"]) == ["switch.water_heater"]
    assert rule.attributes()["surplus_kwh"] > 0


def test_load_shedding_needs_one_mode():
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "a", "type": "load_shedding"})
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "a", "type": "load_shedding", "power_entity": "sensor.p", "loads": ["switch.a"]})
    validate_rule(
        {
            "id": "a",
            "type": "load_shedding",
            "surplus_entity": "sensor.p",
            "surplus_loads": [{"entity_id": "switch.a", "power": 500}],
        }
    )


# ---------- suggestions ----------
def test_auto_off_suggestion_from_regular_periods():
    from custom_components.house_rules.suggestions import auto_off_duration, standby_nights

    assert auto_off_duration([3000, 3300, 3600, 3400, 3500, 3200, 3700, 3100]) == 3600
    assert auto_off_duration([600, 3600, 7200, 300, 9000, 1200, 4000, 200]) is None
    assert auto_off_duration([3600] * 5) is None
    base = dt_util.as_utc(dt_util.start_of_local_day(dt_util.now()))
    rows = [
        {"start": (base + timedelta(days=d, hours=h)).timestamp(), "mean": 6.0} for d in range(12) for h in range(1, 5)
    ]
    assert standby_nights(rows) == (12, 6.0)


async def test_suggestions_tab(hass: HomeAssistant, calls):
    hass.states.async_set("switch.iron", "on")
    manager = await start(hass, AUTO_OFF, calls)
    base = dt_util.utcnow() - timedelta(days=20)
    changes = []
    for n in range(9):
        on = base + timedelta(days=n)
        changes += [
            SimpleNamespace(state="on", last_changed=on),
            SimpleNamespace(state="off", last_changed=on + timedelta(minutes=55 + n % 3)),
        ]

    class Recorder:
        async def async_add_executor_job(self, func, *args):
            return {"switch.iron": changes}

    hass.config.components.add("recorder")
    with (
        patch("homeassistant.components.recorder.get_instance", return_value=Recorder()),
        patch("homeassistant.components.recorder.history.get_significant_states"),
    ):
        found = await manager.async_suggest()
    assert [s["id"] for s in found] == ["auto_off_iron"]
    assert "duration: 01:00:00" in found[0]["yaml"]
    validate_rule(found[0]["rule"])
    manager.dismiss_suggestion("auto_off_iron")
    assert manager.snapshot()["suggestions"] == []
    assert manager.dismissed == ["auto_off_iron"]


# ---------- Assist ----------
async def test_assist_intents(hass: HomeAssistant, calls):
    from homeassistant.setup import async_setup_component

    hass.states.async_set("sensor.washer_power", "0")
    hass.states.async_set("binary_sensor.washer_door", "off")
    manager = await start(
        hass, WASHER.replace("    type: cycle_done", "    name: Washing machine\n    type: cycle_done"), calls
    )
    assert await async_setup_component(hass, "intent", {})
    await hass.async_block_till_done()

    async def ask(kind: str, **slots):
        response = await intent.async_handle(
            hass, "test", kind, {k: {"value": v} for k, v in slots.items()}, language="en"
        )
        return response.speech["plain"]["speech"]

    assert "not running" in await ask("HouseRulesCycleStatus", name="washing")
    hass.states.async_set("sensor.washer_power", "1000")
    await hass.async_block_till_done()
    assert "is running" in await ask("HouseRulesCycleStatus")
    assert "paused until" in await ask("HouseRulesPause", name="Washing machine", minutes=30)
    assert manager.rules["washer"].snoozed_until is not None
    assert "paused until" in await ask("HouseRulesWhy", name="washing")
    assert "back on" in await ask("HouseRulesResume", name="washing")
    assert "don't know" in await ask("HouseRulesWhy", name="toaster")


# ---------- review fixes and the gaps closed ----------
async def test_late_report_of_our_own_action_is_not_by_hand(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "on")
    manager = await start(hass, AUTO_OFF.replace("duration: 600", "duration: 60"), calls)
    await tick(hass, 80, 15)
    assert "switch.kettle" in entities(calls["switch.turn_off"])
    # The plug reports its new state a few seconds later, without our context.
    hass.states.async_set("switch.kettle", "off")
    await hass.async_block_till_done()
    assert manager.rules["kettle"].backoff_until is None


async def test_clean_rooms_leaves_out_closed_rooms_and_naps(hass: HomeAssistant, calls):
    from pytest_homeassistant_custom_component.common import async_mock_service

    clean = async_mock_service(hass, "vacuum", "clean_area")
    hass.states.async_set("binary_sensor.office_door", "off")
    hass.states.async_set("input_boolean.nap", "on")
    manager = await start(
        hass,
        """
rooms:
  Kitchen: {area: kitchen}
  Office: {area: office, door: binary_sensor.office_door}
  Bedroom: {area: bedroom, naps: [input_boolean.nap]}
  Hall: {}
""",
        calls,
    )
    events = []
    hass.bus.async_listen("house_rules_vacuum_room", lambda e: events.append(e.data))
    result = await hass.services.async_call(
        "house_rules", "clean_rooms", {"vacuum": "vacuum.robot"}, blocking=True, return_response=True
    )
    assert result == {"cleaned": ["Kitchen"], "skipped": {"Office": "door closed", "Bedroom": "nap"}}
    assert clean[0].data["cleaning_area_id"] == ["kitchen"]
    await hass.async_block_till_done()
    assert {e["room"] for e in events if e["event"] == "skipped"} == {"Office", "Bedroom"}
    assert any(e["action"] == "room_skipped" for e in manager.journal)


async def test_vacuum_follow_suggested(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "docked")
    hass.states.async_set("sensor.robot_current_room", "Kitchen")
    manager = await start(hass, "rooms:\n  Kitchen: {light: light.kitchen}\n", calls)
    found = await manager.async_suggest()
    assert [s["id"] for s in found] == ["vacuum_follow_robot"]
    validate_rule(found[0]["rule"])
    assert found[0]["rule"]["room_sensor"] == "sensor.robot_current_room"


async def test_dismiss_over_websocket(hass: HomeAssistant, hass_ws_client, calls):
    manager = await start(hass, AUTO_OFF, calls)
    manager.suggestions = [{"id": "auto_off_iron", "type": "auto_off"}]
    client = await hass_ws_client(hass)
    await client.send_json({"id": 7, "type": "house_rules/suggestions/dismiss", "suggestion": "auto_off_iron"})
    msg = await client.receive_json()
    assert msg["id"] == 7 and msg["success"]
    assert manager.dismissed == ["auto_off_iron"]


async def test_pause_end_notified_when_asked(hass: HomeAssistant, calls):
    manager = await start(
        hass,
        "settings: {notify: notify.phone, notify_pause_end: true}\n" + AUTO_OFF.split("\n", 1)[1],
        calls,
    )
    manager.rules["kettle"].snooze(60)
    await tick(hass, 70)
    assert calls["notify.phone"][-1].data["message"] == "Kettle is back on."


async def test_presence_plan_ready_before_it_runs(hass: HomeAssistant, calls):
    manager = await start(hass, "rules:\n  - {id: sim, type: presence_sim, lights: [light.living]}\n", calls)
    await tick(hass, 65, 65)
    rule = manager.rules["sim"]
    assert not rule.running()
    assert rule.attributes()["periods"]["light.living"]  # random evening, shown on the Activity tab once it runs


async def test_assist_sentences_written(hass: HomeAssistant, calls, tmp_path):
    import yaml

    from custom_components.house_rules import sentences

    hass.config.language = "fr"
    with patch.object(hass.config, "config_dir", str(tmp_path)):
        files = await sentences.async_install(hass)
    assert [f.split("custom_sentences/")[1] for f in files] == ["en/house_rules.yaml", "fr/house_rules.yaml"]
    data = yaml.safe_load((tmp_path / "custom_sentences" / "fr" / "house_rules.yaml").read_text())
    assert data["language"] == "fr"
    assert set(data["intents"]) == {"HouseRulesCycleStatus", "HouseRulesPause", "HouseRulesResume", "HouseRulesWhy"}
    assert data["lists"]["name"] == {"wildcard": True}


def test_pause_minutes_left_in_the_name():
    from custom_components.house_rules.intent import Pause

    slots: dict = {}
    assert Pause().clean("doorbell for 30 minutes", slots) == "doorbell"
    assert slots["minutes"]["value"] == 30
    assert Pause().clean("doorbell", {}) == "doorbell"


async def test_removed_surplus_rule_turns_its_loads_off(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.grid_export", "1500", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.water_heater", "off")
    hass.states.async_set("switch.pool_pump", "off")
    manager = await start(hass, SURPLUS, calls)
    await tick(hass, 130)
    assert entities(calls["switch.turn_on"]) == ["switch.water_heater"]
    hass.states.async_set("switch.water_heater", "on")
    await manager.async_delete_rule("sun")
    await hass.async_block_till_done()
    assert entities(calls["switch.turn_off"]) == ["switch.water_heater"]


# ---------- the two limits ----------
async def test_keep_on_plug_cutting_out_is_not_by_hand(hass: HomeAssistant, calls):
    hass.states.async_set("switch.fridge", "on")
    manager = await start(
        hass, "rules:\n  - {id: fridge, type: keep_on, entity_id: switch.fridge, manual_backoff: 1800}\n", calls
    )
    rule = manager.rules["fridge"]
    hass.states.async_set("switch.fridge", "off")  # the plug cut out: no user behind it
    await hass.async_block_till_done()
    assert rule.backoff_until is None
    await tick(hass, 30)
    assert "switch.fridge" in entities(calls["switch.turn_on"])  # turned back on (the mock never confirms it)
    hass.states.async_set("switch.fridge", "on")
    await tick(hass, 30)
    hass.states.async_set("switch.fridge", "off", context=Context(user_id="someone"))  # from the app
    await hass.async_block_till_done()
    assert rule.backoff_until is not None


async def test_master_off_ends_the_running_alerts_but_keeps_a_leak_cut(hass: HomeAssistant, calls):
    hass.states.async_set("switch.dishwasher", "on")
    manager = await start(
        hass,
        """
rules:
  - {id: door, type: sensor_flash, trigger: {entity_id: binary_sensor.door}, lights: light.hall}
  - {id: leak, type: leak_guard, sensors: binary_sensor.leak, cut: switch.dishwasher, lights: light.kitchen}
""",
        calls,
    )
    hass.states.async_set("binary_sensor.door", "on")
    hass.states.async_set("binary_sensor.leak", "on")
    await tick(hass, 2, 1)
    assert manager.rules["door"].flasher.running and manager.rules["leak"].flasher.running
    await manager.async_set_master(False)
    await hass.async_block_till_done()
    assert not manager.rules["door"].flasher.running
    assert not manager.rules["leak"].flasher.running
    assert manager.is_blocked("switch.dishwasher")  # still kept off
    assert not [c for c in calls["homeassistant.turn_on"] if c.data["entity_id"] == "switch.dishwasher"]


async def test_phone_header_setting(hass: HomeAssistant, calls):
    manager = await start(
        hass, "settings: {notify: notify.phone, phone_header: tall}\n" + AUTO_OFF.split("\n", 1)[1], calls
    )
    assert manager.settings["phone_header"] == "tall"
