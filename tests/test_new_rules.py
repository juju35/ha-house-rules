"""standby_cut, load_shedding, doorbell, cold_guard, presence_sim, departure_check, and around the rules: dry run,
notification buttons, the calendar condition, statistics and Notify Hub."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import Context, CoreState, HomeAssistant
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.house_rules.schema import validate_config, validate_rule

from .test_rules import FROZEN, later, setup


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


EXTRA = [
    ("media_player", "media_pause"),
    ("media_player", "media_play"),
    ("media_player", "play_media"),
    ("media_player", "volume_set"),
    ("climate", "turn_off"),
]


async def start(hass: HomeAssistant, yaml_text: str, calls: dict[str, list]) -> Any:
    manager = await setup(hass, yaml_text)
    for domain, service in EXTRA:
        calls[f"{domain}.{service}"] = async_mock_service(hass, domain, service)
    return manager


async def tick(hass: HomeAssistant, seconds: float, step: float = 5) -> None:
    """Move the clock on by small steps, so the rules' periodic checks run along the way."""
    while seconds > 0:
        later(hass, min(step, seconds))
        await hass.async_block_till_done()
        seconds -= step


def entities(service_calls: list) -> list[str]:
    out: list[str] = []
    for call in service_calls:
        value = call.data["entity_id"]
        out.extend(value if isinstance(value, list) else [value])
    return out


# ---------- standby_cut ----------
STANDBY = """
settings: {notify: notify.phone}
rules:
  - id: tv
    type: standby_cut
    plugs:
      - {entity_id: switch.tv, power: sensor.tv_power}
    below: 10
    for: 600
    turn_on_at: "07:00"
    on_arrival: true
"""


async def test_standby_cut_after_a_while_and_back_on_arrival(hass: HomeAssistant, calls):
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "80")
    hass.states.async_set("person.a", "home")
    manager = await start(hass, STANDBY, calls)
    rule = manager.rules["tv"]
    await tick(hass, 700)
    assert not calls["switch.turn_off"]  # watching TV: well above the threshold
    hass.states.async_set("sensor.tv_power", "6")
    await tick(hass, 300)
    assert rule.current_state() == "waiting"
    assert manager.timers()[0]["entity_id"] == "switch.tv"
    hass.states.async_set("sensor.tv_power", "60")  # back above: the clock starts over
    await tick(hass, 16)
    hass.states.async_set("sensor.tv_power", "6")
    await tick(hass, 400)
    assert not calls["switch.turn_off"]
    await tick(hass, 300)
    assert entities(calls["switch.turn_off"]) == ["switch.tv"]
    hass.states.async_set("switch.tv", "off")
    hass.states.async_set("sensor.tv_power", "0")
    assert rule.attributes()["cut"] == ["switch.tv"]
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    assert entities(calls["switch.turn_on"]) == ["switch.tv"]
    assert rule.attributes()["cut"] == []


async def test_standby_cut_saving_and_keep_on_wins(hass: HomeAssistant, calls):
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "8")
    hass.states.async_set("switch.box", "on")
    hass.states.async_set("sensor.box_power", "2")
    manager = await start(
        hass,
        """
rules:
  - id: tv
    type: standby_cut
    plugs:
      - {entity_id: switch.tv, power: sensor.tv_power}
      - {entity_id: switch.box, power: sensor.box_power}
    for: 60
    below: 10
  - {id: box_on, type: keep_on, entity_id: switch.box}
""",
        calls,
    )
    await tick(hass, 16)
    await tick(hass, 60)
    assert entities(calls["switch.turn_off"]) == ["switch.tv"]  # the box is kept on by another rule
    hass.states.async_set("switch.tv", "off")
    await tick(hass, 3600)
    hass.states.async_set("switch.tv", "on")
    await hass.async_block_till_done()
    stats = manager.rules["tv"].stats()
    assert stats["count"] == 1
    assert stats["kwh"] == pytest.approx(0.008, abs=0.0005)  # 8 W for about an hour
    assert manager.stats()["kwh"] == pytest.approx(0.008, abs=0.0005)


# ---------- load_shedding ----------
SHEDDING = """
settings: {notify: notify.phone}
rules:
  - id: shed
    type: load_shedding
    power_entity: sensor.house_power
    max_power: 6000
    restore_below: 4000
    loads: [switch.water_heater, climate.office]
    shed_after: 10
    restore_after: 60
    during: {entity_id: sensor.tempo, states: [red]}
"""


async def test_load_shedding_cuts_in_order_and_restores_last_first(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.house_power", "3000", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    hass.states.async_set("sensor.house_power", "7", {"unit_of_measurement": "kW"})
    await tick(hass, 16)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater"]
    assert calls["notify.phone"]  # the first load shed is notified
    assert manager.is_blocked("switch.water_heater")
    hass.states.async_set("switch.water_heater", "off", context=calls["homeassistant.turn_off"][-1].context)
    await tick(hass, 10)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater", "climate.office"]
    hass.states.async_set("climate.office", "off", context=calls["homeassistant.turn_off"][-1].context)
    hass.states.async_set("sensor.house_power", "3500", {"unit_of_measurement": "W"})
    await tick(hass, 65)
    assert entities(calls["homeassistant.turn_on"]) == ["climate.office"]
    await tick(hass, 60)
    assert entities(calls["homeassistant.turn_on"]) == ["climate.office", "switch.water_heater"]
    assert rule.attributes()["shed"] == []
    assert not manager.is_blocked("switch.water_heater")


async def test_load_shedding_margin_consumers_and_the_day(hass: HomeAssistant, calls):
    """The margin before the limit, the biggest consumers (the loads' own power sensors), today's figures and the
    two sensors: shed, a trip avoided once the power is back under the limit, the journal, the curve."""
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("test", "heater")})
    registry = er.async_get(hass)
    for entity, uid in (("switch.water_heater", "heater_switch"), ("sensor.water_heater_power", "heater_power")):
        domain, name = entity.split(".")
        registry.async_get_or_create(domain, "test", uid, suggested_object_id=name, device_id=device.id)
    hass.states.async_set("sensor.house_power", "5200", {"unit_of_measurement": "VA"})
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    hass.states.async_set("sensor.water_heater_power", "2200", {"unit_of_measurement": "W", "device_class": "power"})
    rule = manager.rules["shed"]
    attrs = rule.attributes()
    assert attrs["unit"] == "VA"
    assert attrs["margin"] == 800
    assert [c["entity_id"] for c in attrs["consumers"]] == ["sensor.water_heater_power"]
    assert hass.states.get("sensor.shed_power_margin").state == "800.0"
    assert hass.states.get("sensor.shed_power_margin").attributes["unit_of_measurement"] == "VA"
    hass.states.async_set("sensor.house_power", "6600", {"unit_of_measurement": "VA"})
    await tick(hass, 16)
    attrs = rule.attributes()
    assert attrs["shed"] == ["switch.water_heater"]
    assert attrs["shed_info"]["switch.water_heater"]["power"] == 2200
    assert attrs["margin"] == -600
    today = attrs["today"]
    assert today["shed"] == 1
    assert today["peak"] == 6600
    assert [e["action"] for e in today["events"]] == ["shed"]
    assert today["points"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.shed_loads_shed").state == "1"
    hass.states.async_set("switch.water_heater", "off", context=calls["homeassistant.turn_off"][-1].context)
    hass.states.async_set("sensor.house_power", "3500", {"unit_of_measurement": "VA"})
    await tick(hass, 70)
    today = rule.attributes()["today"]
    assert today["avoided"] == 1
    assert [e["action"] for e in today["events"]] == ["shed", "restored"]
    assert rule.attributes()["shed_info"] == {}


PAUSING = """
settings: {notify: notify.phone}
rules:
  - id: shed
    type: load_shedding
    power_entity: sensor.house_power
    max_power: 6000
    restore_below: 4000
    loads:
      - entity_id: sensor.dryer_state
        mode: pause
        pause: button.dryer_pause
        resume: {entity_id: select.dryer_programme, option: resume}
      - switch.water_heater
    shed_after: 10
    restore_after: 60
"""


async def test_load_shedding_pauses_an_appliance_and_resumes_it(hass: HomeAssistant, calls):
    """`mode: pause`: the appliance is paused (its button pressed), not turned off, and resumed by the rule (its
    select set); the card and the journal say paused."""
    hass.states.async_set("sensor.house_power", "3000", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.dryer_state", "running")
    hass.states.async_set("switch.water_heater", "on")
    manager = await start(hass, PAUSING, calls)
    pressed = async_mock_service(hass, "button", "press")
    picked = async_mock_service(hass, "select", "select_option")
    rule = manager.rules["shed"]
    assert rule.attributes()["loads"] == ["sensor.dryer_state", "switch.water_heater"]
    hass.states.async_set("sensor.house_power", "6500", {"unit_of_measurement": "W"})
    await tick(hass, 16)
    assert [c.data["entity_id"] for c in pressed] == ["button.dryer_pause"]
    assert not calls["homeassistant.turn_off"]
    attrs = rule.attributes()
    assert attrs["shed"] == ["sensor.dryer_state"]
    assert attrs["shed_info"]["sensor.dryer_state"]["mode"] == "pause"
    assert [e["action"] for e in attrs["today"]["events"]] == ["paused"]
    hass.states.async_set("sensor.dryer_state", "paused")
    hass.states.async_set("sensor.house_power", "3000", {"unit_of_measurement": "W"})
    await tick(hass, 70)
    assert [(c.data["entity_id"], c.data["option"]) for c in picked] == [("select.dryer_programme", "resume")]
    assert rule.attributes()["shed"] == []
    assert [e["action"] for e in rule.attributes()["today"]["events"]] == ["paused", "restored"]


def test_a_paused_load_needs_its_pause_and_resume():
    from custom_components.house_rules.schema import LOAD

    assert LOAD("switch.heater") == "switch.heater"
    assert LOAD({"entity_id": "sensor.dryer", "mode": "pause", "pause": "script.pause_dryer", "resume": "button.go"})
    for bad in (
        {"entity_id": "sensor.dryer", "mode": "pause", "pause": "button.p"},  # no resume
        {"entity_id": "sensor.dryer", "mode": "pause", "pause": "switch.p", "resume": "button.r"},  # not a button
        {"entity_id": "sensor.dryer", "mode": "stop"},
    ):
        with pytest.raises(vol.Invalid):
            LOAD(bad)


async def test_load_shedding_during_and_taken_back(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "off")  # already off: left alone, never turned on
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    hass.states.async_set("sensor.tempo", "red")
    await tick(hass, 6)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater"]
    hass.states.async_set("switch.water_heater", "off")
    await hass.async_block_till_done()
    hass.states.async_set("switch.water_heater", "on")  # someone turned it back on: no longer the rule's
    await hass.async_block_till_done()
    assert rule.attributes()["shed"] == []
    await rule.async_fix()  # the notification's button: restore all (nothing left to restore)
    assert not calls["homeassistant.turn_on"]


# ---------- doorbell ----------
DOORBELL = """
settings: {notify: notify.phone}
rooms:
  Living: {lights: [light.living], presence: binary_sensor.living_presence}
  Office: {lights: [light.office], presence: binary_sensor.office_presence}
rules:
  - id: bell
    type: doorbell
    trigger: {entity_id: event.doorbell}
    pause: [media_player.tv, media_player.radio]
    resume_after: 120
    rooms: [Living, Office]
    flash_for: 10
    camera: camera.front
    message: Someone at the door
"""


async def test_doorbell_pauses_flashes_occupied_rooms_and_notifies(hass: HomeAssistant, calls):
    hass.states.async_set("event.doorbell", "2026-01-01T00:00:00")
    hass.states.async_set("media_player.tv", "playing")
    hass.states.async_set("media_player.radio", "idle")
    hass.states.async_set("binary_sensor.living_presence", "on")
    hass.states.async_set("binary_sensor.office_presence", "off")
    manager = await start(hass, DOORBELL, calls)
    rule = manager.rules["bell"]
    hass.states.async_set("event.doorbell", "2026-01-01T10:00:00")
    await hass.async_block_till_done()
    assert entities(calls["media_player.media_pause"]) == ["media_player.tv"]
    assert rule.flasher is not None and rule.flasher.lights == ["light.living"]
    sent = calls["notify.phone"][-1].data
    assert sent["message"] == "Someone at the door"
    assert sent["data"]["image"] == "/api/camera_proxy/camera.front"
    hass.states.async_set("event.doorbell", "2026-01-01T10:00:05")  # within the cooldown
    await hass.async_block_till_done()
    assert len(calls["notify.phone"]) == 1
    await tick(hass, 11)
    assert not rule.flasher.running
    hass.states.async_set("media_player.tv", "paused")
    await tick(hass, 120)
    assert entities(calls["media_player.media_play"]) == ["media_player.tv"]


def test_doorbell_chime_needs_a_sound():
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "b", "type": "doorbell", "trigger": {"entity_id": "event.d"}, "chime": "media_player.x"})


# ---------- cold_guard ----------
COLD = """
settings: {notify: notify.phone}
rules:
  - id: freezer
    type: cold_guard
    temperature: sensor.freezer
    above: -12
    for: 600
    door: binary_sensor.freezer_door
    door_for: 120
    escalation:
      - {after: 900, notify: critical, message: still warm}
"""


async def test_cold_guard_temperature_with_hysteresis_and_escalation(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.freezer", "-18")
    hass.states.async_set("binary_sensor.freezer_door", "off")
    manager = await start(hass, COLD, calls)
    rule = manager.rules["freezer"]
    hass.states.async_set("sensor.freezer", "-10")
    await tick(hass, 300)
    assert rule.current_state() == "waiting"
    await tick(hass, 320)
    assert rule.current_state() == "alert"
    first = calls["notify.phone"][-1].data
    assert first["data"]["push"]["interruption-level"] == "critical"
    assert [a["action"] for a in first["data"]["actions"]] == ["house_rules:ack:freezer", "house_rules:snooze:freezer"]
    hass.states.async_set("sensor.freezer", "-12.5")  # under the limit, not under the hysteresis
    await tick(hass, 16)
    assert rule.current_state() == "alert"
    await tick(hass, 900)
    assert calls["notify.phone"][-1].data["message"] == "still warm"
    hass.states.async_set("sensor.freezer", "-14")
    await tick(hass, 16)
    assert rule.current_state() == "armed"


async def test_cold_guard_door_and_acknowledge(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.freezer", "-18")
    hass.states.async_set("binary_sensor.freezer_door", "off", {"friendly_name": "Freezer door"})
    manager = await start(hass, COLD, calls)
    rule = manager.rules["freezer"]
    hass.states.async_set("binary_sensor.freezer_door", "on", {"friendly_name": "Freezer door"})
    await tick(hass, 150)
    assert rule.current_state() == "alert"
    assert "critical" not in str(calls["notify.phone"][-1].data["data"].get("push"))  # a door: not critical
    await rule.async_acknowledge()
    assert rule.current_state() == "waiting"
    await tick(hass, 900)
    assert len(calls["notify.phone"]) == 1  # acknowledged: no escalation
    hass.states.async_set("binary_sensor.freezer_door", "off")
    await tick(hass, 16)
    assert rule.current_state() == "armed"


def test_cold_guard_schema():
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "c", "type": "cold_guard"})
    with pytest.raises(vol.Invalid):
        validate_rule({"id": "c", "type": "cold_guard", "temperature": "sensor.t"})


# ---------- departure_check ----------
DEPARTURE = """
settings: {notify: notify.phone}
rules:
  - id: leaving
    type: departure_check
    watch: [switch.iron, binary_sensor.window, lock.front, cover.garage]
    delay: 60
"""


async def test_departure_check_lists_and_fixes(hass: HomeAssistant, calls, hass_admin_user):
    for entity, state in (
        ("person.a", "home"),
        ("person.b", "not_home"),
        ("switch.iron", "on"),
        ("binary_sensor.window", "on"),
        ("lock.front", "unlocked"),
        ("cover.garage", "closed"),
    ):
        hass.states.async_set(entity, state, {"friendly_name": entity.split(".")[1].capitalize()})
    manager = await start(hass, DEPARTURE, calls)
    rule = manager.rules["leaving"]
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    assert rule.current_state() == "waiting"
    await tick(hass, 61)
    assert rule.current_state() == "alert"
    sent = calls["notify.phone"][-1].data
    assert sent["message"] == "Iron, Window, Front"
    assert sent["data"]["actions"][0]["action"] == "house_rules:fix:leaving"
    # The phone's "fix" button.
    admin = Context(user_id=hass_admin_user.id)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "house_rules:fix:leaving"}, context=admin)
    await hass.async_block_till_done()
    assert entities(calls["homeassistant.turn_off"]) == ["switch.iron"]
    assert entities(calls["lock.lock"]) == ["lock.front"]
    assert not calls["cover.close_cover"]  # closed already
    assert rule.left == ["binary_sensor.window"]  # a sensor cannot be put right
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    assert rule.current_state() == "armed"


async def test_departure_check_auto_fix_and_nothing_left(hass: HomeAssistant, calls):
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.iron", "off")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: leaving, type: departure_check, watch: [switch.iron], auto_fix: true, delay: 0}
""",
        calls,
    )
    hass.states.async_set("person.a", "not_home")
    await tick(hass, 1)
    assert not calls["notify.phone"]  # nothing left on
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.iron", "on")
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "not_home")
    await tick(hass, 1)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.iron"]
    assert calls["notify.phone"]
    assert manager.rules["leaving"].left == []  # put right: nothing left to list


# ---------- presence_sim ----------
async def test_presence_sim_runs_on_vacation_within_windows(hass: HomeAssistant, calls):
    hass.states.async_set("light.living", "off")
    manager = await start(
        hass,
        """
rules:
  - id: sim
    type: presence_sim
    lights: [light.living]
    windows: [{start: "00:00", end: "23:59"}]
    jitter: 0
""",
        calls,
    )
    rule = manager.rules["sim"]
    assert rule.current_state() == "idle"
    rule.plan_day = "x"
    with patch.object(type(rule), "_make_plan", autospec=True) as make:

        async def plan(self, _now):
            self.plan = {"light.living": [(0, 86400)]}
            self.plan_day = _now.date().isoformat()

        make.side_effect = plan
        await manager.async_set_vacation(True)
        await tick(hass, 61)
    assert entities(calls["light.turn_on"]) == ["light.living"]
    hass.states.async_set("light.living", "on")
    await manager.async_set_vacation(False)
    await tick(hass, 61)
    assert entities(calls["light.turn_off"]) == ["light.living"]


async def test_presence_sim_random_plan_is_stable_and_in_window(hass: HomeAssistant, calls):
    manager = await start(
        hass,
        """
rules:
  - {id: sim, type: presence_sim, lights: [light.a, light.b], windows: [{start: "18:00", end: "23:00"}], jitter: 0}
""",
        calls,
    )
    rule = manager.rules["sim"]
    await rule.async_test()
    first = dict(rule.plan)
    await rule.async_test()
    assert rule.plan == first
    assert rule.source == "random"
    for periods in first.values():
        for start_s, end_s in periods:
            assert 18 * 3600 <= start_s < end_s <= 23 * 3600


# ---------- dry run ----------
async def test_dry_run_logs_instead_of_acting(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "off")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: kettle, type: auto_off, entity_id: switch.kettle, duration: 60, dry_run: true}
""",
        calls,
    )
    hass.states.async_set("switch.kettle", "on")
    await hass.async_block_till_done()
    await tick(hass, 76)
    assert not calls["switch.turn_off"]
    actions = [(e["action"], e["result"]) for e in manager.journal]
    assert ("would_call", "dry") in actions
    assert ("turned_off", "dry") in actions
    assert manager.rules["kettle"].stats()["count"] == 0
    assert manager.rules["kettle"].status()["dry_run"] is True


async def test_dry_run_covers_the_test_button_and_tasks(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.door", "off")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: door, type: sensor_flash, trigger: {entity_id: binary_sensor.door}, lights: [light.hall], message: open,
     dry_run: true}
""",
        calls,
    )
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    await tick(hass, 1)
    assert not calls["light.turn_on"]
    assert not calls["notify.phone"]
    await manager.rules["door"].async_cancel()
    assert any(e["action"] == "would_call" and "notify.phone" in e["detail"] for e in manager.journal)


# ---------- notification buttons ----------
async def test_notification_buttons_ack_snooze_and_setting(hass: HomeAssistant, calls, hass_admin_user):
    hass.states.async_set("sensor.freezer", "-20")
    manager = await start(hass, COLD, calls)
    rule = manager.rules["freezer"]
    hass.states.async_set("sensor.freezer", "0")
    await tick(hass, 620)
    assert rule.current_state() == "alert"
    admin = Context(user_id=hass_admin_user.id)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "house_rules:snooze:freezer"}, context=admin)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "other:thing"})
    hass.bus.async_fire("mobile_app_notification_action", {"action": "house_rules:ack:gone"})
    await hass.async_block_till_done()
    assert rule.acknowledged and rule.snoozed_until
    manager.config["settings"]["notify_actions"] = False
    await rule.notify(None, "x")
    assert "actions" not in calls["notify.phone"][-1].data["data"]


# ---------- calendar condition ----------
async def test_calendar_condition(hass: HomeAssistant, calls):
    hass.states.async_set("calendar.holidays", "off")
    hass.states.async_set("calendar.family", "on", {"message": "Dentist"})
    manager = await start(
        hass,
        """
settings: {calendar: [calendar.holidays, calendar.family], calendar_match: "holiday|férié"}
rules:
  - {id: kettle, type: auto_off, entity_id: switch.kettle, duration: 60, respect: [calendar]}
""",
        calls,
    )
    assert manager.blocked_by(["calendar"]) is None  # "Dentist" does not match
    hass.states.async_set("calendar.holidays", "on", {"message": "Bank holiday"})
    assert manager.blocked_by(["calendar"]) == "calendar"
    assert manager.conditions()["calendar"] == "Bank holiday"
    assert not manager.rules["kettle"].active()


def test_calendar_settings_schema():
    with pytest.raises(vol.Invalid):
        validate_config({"settings": {"calendar": "sensor.x"}})
    with pytest.raises(vol.Invalid):
        validate_config({"settings": {"calendar_match": "("}})


# ---------- Notify Hub ----------
async def test_notify_hub_by_default_with_its_keys(hass: HomeAssistant, calls):
    hub = async_mock_service(hass, "notify", "notify_hub")
    hass.states.async_set("sensor.freezer", "-20")
    manager = await start(hass, COLD.replace("settings: {notify: notify.phone}\n", ""), calls)
    hass.states.async_set("sensor.freezer", "0")
    await tick(hass, 620)
    data = hub[-1].data["data"]
    assert data["source"] == "house_rules"
    assert data["topic"] == "Freezer"
    assert data["priority"] == "critical"
    assert manager.rules["freezer"].current_state() == "alert"


LOCK_ALERT = """
settings: {quiet_notify: notify.night}
rules:
  - id: lock_open
    type: sensor_flash
    trigger: {entity_id: lock.front, to: unlocked, for: 120}
    lights: light.hall
    message: The lock is open
    critical: true
"""


class _Hub:
    def __init__(self, version: str) -> None:
        self.version = version


def hub_version(version: str):
    """The Notify Hub installed, at that version."""

    async def found(_hass, _domain):
        return _Hub(version)

    return patch("custom_components.house_rules.manager.async_get_integration", found)


async def lock_alert(hass: HomeAssistant, calls) -> tuple[Any, list, list]:
    """The lock left unlocked past its delay, notified through Notify Hub."""
    hub = async_mock_service(hass, "notify", "notify_hub")
    resolve = async_mock_service(hass, "notify_hub", "resolve")
    async_mock_service(hass, "notify", "night")
    hass.states.async_set("lock.front", "locked")
    manager = await start(hass, LOCK_ALERT, calls)
    with patch.object(type(manager), "quiet", return_value=False):
        hass.states.async_set("lock.front", "unlocked")
        await tick(hass, 130)
    assert hub and hub[-1].data["data"]["tag"] == "house_rules_lock_open"
    return manager, hub, resolve


async def test_alert_over_resolves_its_notify_hub_notification(hass: HomeAssistant, calls):
    """The lock is locked again: the hub's notification is resolved, so its reminders stop."""
    with hub_version("1.4.0"):
        manager, hub, resolve = await lock_alert(hass, calls)
        assert not resolve
        # The quiet hours started meanwhile: still taken back where it went (the hub), not to the quiet target.
        with patch.object(type(manager), "quiet", return_value=True):
            hass.states.async_set("lock.front", "locked")
            await hass.async_block_till_done()
    assert [c.data for c in resolve] == [{"tag": "house_rules_lock_open"}]
    assert not any(c.data["message"] == "clear_notification" for c in hub)  # nothing new sent to the hub


async def test_older_notify_hub_is_not_asked_to_resolve_by_tag(hass: HomeAssistant, calls):
    with hub_version("1.3.0"):
        _manager, _hub, resolve = await lock_alert(hass, calls)
        hass.states.async_set("lock.front", "locked")
        await hass.async_block_till_done()
    assert not resolve


async def test_rule_stopped_during_its_alert_takes_its_notification_back(hass: HomeAssistant, calls):
    with hub_version("1.4.0"):
        manager, _hub, resolve = await lock_alert(hass, calls)
        rule = manager.rules["lock_open"]
        hass.set_state(CoreState.stopping)
        await rule.async_stop()  # Home Assistant stopping: kept, the rule alerts again at the next start
        hass.set_state(CoreState.running)
        assert not resolve
        await rule.async_stop()  # edited, disabled or removed: nothing else would end it
    assert [c.data for c in resolve] == [{"tag": "house_rules_lock_open"}]


async def test_leak_dry_takes_its_notification_back(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.leak", "off")
    await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: leak, type: leak_guard, sensors: [binary_sensor.leak], cut: []}
""",
        calls,
    )
    hass.states.async_set("binary_sensor.leak", "on")
    await hass.async_block_till_done()
    assert calls["notify.phone"]
    hass.states.async_set("binary_sensor.leak", "off")
    await hass.async_block_till_done()
    assert calls["notify.phone"][-1].data == {"message": "clear_notification", "data": {"tag": "house_rules_leak"}}


async def test_cold_guard_back_to_normal_takes_its_notification_back(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.freezer", "-20")
    hass.states.async_set("binary_sensor.freezer_door", "off")
    await start(hass, COLD, calls)
    hass.states.async_set("sensor.freezer", "0")
    await tick(hass, 620)
    assert calls["notify.phone"]
    hass.states.async_set("sensor.freezer", "-20")
    await tick(hass, 60)
    assert calls["notify.phone"][-1].data == {"message": "clear_notification", "data": {"tag": "house_rules_freezer"}}


# ---------- found in review ----------
async def test_dry_run_claims_and_blocks_nothing(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.leak", "off")
    hass.states.async_set("switch.washer", "on")
    manager = await start(
        hass,
        """
rules:
  - {id: leak, type: leak_guard, sensors: [binary_sensor.leak], cut: [switch.washer], dry_run: true}
  - {id: washer_on, type: keep_on, entity_id: switch.washer, delay: 1}
""",
        calls,
    )
    hass.states.async_set("binary_sensor.leak", "on")
    await hass.async_block_till_done()
    assert not manager.is_blocked("switch.washer")  # a dry-run leak guard keeps nothing off
    rule = manager.rules["leak"]
    from custom_components.house_rules.rules.base import DRY_RUN

    token = DRY_RUN.set(rule)
    try:
        assert await manager.arbiter.claim("leak", "light.hall")
    finally:
        DRY_RUN.reset(token)
    assert not manager.arbiter.wanted("light.hall")  # no claim left to hold a shared light on
    await rule.async_stop()  # stopping it puts nothing back for real either
    assert not calls["homeassistant.turn_off"]
    assert not calls["light.turn_off"]


async def test_standby_countdown_buttons(hass: HomeAssistant, calls):
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "6")
    manager = await start(hass, STANDBY, calls)
    rule = manager.rules["tv"]
    await tick(hass, 20)
    ends = manager.timers()[0]["ends"]
    await hass.services.async_call(
        "house_rules", "extend_timer", {"entity_id": "switch.tv", "minutes": 15}, blocking=True
    )
    assert manager.timers()[0]["ends"] == ends + 900
    await rule.async_turn_off("switch.tv")
    assert entities(calls["switch.turn_off"]) == ["switch.tv"]


async def test_standby_kept_on_is_not_counted_down(hass: HomeAssistant, calls):
    hass.states.async_set("switch.box", "on")
    hass.states.async_set("sensor.box_power", "2")
    manager = await start(
        hass,
        """
rules:
  - {id: sb, type: standby_cut, plugs: [{entity_id: switch.box, power: sensor.box_power}], for: 60}
  - {id: box_on, type: keep_on, entity_id: switch.box}
""",
        calls,
    )
    await tick(hass, 200)
    assert not manager.timers()
    assert not [e for e in manager.journal if e["rule"] == "sb"]
    assert manager.rules["sb"].attributes()["kept_on"] == ["switch.box"]


async def test_doorbell_restored_on_is_not_a_ring(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.doorbell", "on")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: bell, type: doorbell, trigger: {entity_id: binary_sensor.doorbell}}
""",
        calls,
    )
    await manager.async_reload()
    hass.states.async_remove("binary_sensor.doorbell")
    hass.states.async_set("binary_sensor.doorbell", "on")
    await hass.async_block_till_done()
    assert not calls["notify.phone"]
    hass.states.async_set("binary_sensor.doorbell", "off")
    hass.states.async_set("binary_sensor.doorbell", "on")
    await hass.async_block_till_done()
    assert len(calls["notify.phone"]) == 1


async def test_departure_check_ignores_zone_changes(hass: HomeAssistant, calls):
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.iron", "on")
    manager = await start(hass, DEPARTURE, calls)
    hass.states.async_set("person.a", "not_home")
    await tick(hass, 65)
    assert len(calls["notify.phone"]) == 1
    await manager.rules["leaving"].async_acknowledge()
    hass.states.async_set("person.a", "Work")  # still away, another zone: no new check
    await tick(hass, 65)
    assert len(calls["notify.phone"]) == 1


async def test_stats_count_actions_only(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.freezer", "-20")
    manager = await start(hass, COLD, calls)
    rule = manager.rules["freezer"]
    hass.states.async_set("sensor.freezer", "0")
    await tick(hass, 620)
    await rule.async_acknowledge()
    hass.bus.async_fire("mobile_app_notification_action", {"action": "house_rules:ack:freezer"})
    await hass.async_block_till_done()
    assert rule.stats()["count"] == 1  # the alert; not the acknowledgements


async def test_load_shedding_during_leaves_a_load_taken_back(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    manager = await start(hass, SHEDDING, calls)
    await tick(hass, 6)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater", "climate.office"]
    assert len(calls["notify.phone"]) == 1  # the start of the shedding, once
    hass.states.async_set("switch.water_heater", "off")
    await hass.async_block_till_done()
    hass.states.async_set("switch.water_heater", "on")  # by hand, on a red day
    await tick(hass, 30)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater", "climate.office"]
    hass.states.async_set("sensor.tempo", "blue")
    await tick(hass, 6)
    assert manager.rules["shed"]._kept() == []


# ---------- coverage of the main paths ----------
async def test_presence_sim_replays_history(hass: HomeAssistant, calls):
    """The recorder's states of days_back days ago become today's plan (on periods, seconds since midnight)."""
    from datetime import timedelta
    from types import SimpleNamespace

    from homeassistant.util import dt as dt_util

    manager = await start(
        hass,
        """
rules:
  - {id: sim, type: presence_sim, lights: [light.living], days_back: 7, jitter: 0}
""",
        calls,
    )
    rule = manager.rules["sim"]
    day = dt_util.start_of_local_day(dt_util.now() - timedelta(days=7))
    history = {
        "light.living": [
            SimpleNamespace(state="off", last_changed=day),
            SimpleNamespace(state="on", last_changed=day + timedelta(hours=19)),
            SimpleNamespace(state="off", last_changed=day + timedelta(hours=21, minutes=30)),
            SimpleNamespace(state="on", last_changed=day + timedelta(hours=23)),
        ]
    }

    class Recorder:
        async def async_add_executor_job(self, func, *args):
            assert args[1] == day and args[3] == ["light.living"]
            return history

    hass.config.components.add("recorder")
    with (
        patch("homeassistant.components.recorder.get_instance", return_value=Recorder()),
        patch("homeassistant.components.recorder.history.get_significant_states"),
    ):
        await rule.async_test()
    assert rule.source == "history"
    assert rule.plan["light.living"] == [(19 * 3600, 21.5 * 3600), (23 * 3600, 86400)]
    assert "19:00–21:30" in manager.journal[-1]["detail"]


async def test_standby_cut_turns_back_on_in_the_morning(hass: HomeAssistant, calls):
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "5")
    hass.states.async_set("person.a", "not_home")
    manager = await start(hass, STANDBY, calls)
    rule = manager.rules["tv"]
    await rule.async_test()  # in standby now: cut without waiting
    assert entities(calls["switch.turn_off"]) == ["switch.tv"]
    hass.states.async_set("switch.tv", "off")
    await hass.async_block_till_done()
    await rule._scheduled(None)  # 07:00
    assert entities(calls["switch.turn_on"]) == ["switch.tv"]
    assert rule.attributes()["cut"] == []
    await rule._scheduled(None)  # nothing of the rule's left to turn on
    assert len(calls["switch.turn_on"]) == 1


async def test_departure_check_clears_once_everything_is_off(hass: HomeAssistant, calls):
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.iron", "on")
    manager = await start(hass, DEPARTURE, calls)
    rule = manager.rules["leaving"]
    hass.states.async_set("person.a", "not_home")
    await tick(hass, 65)
    assert rule.current_state() == "alert"
    hass.states.async_set("switch.iron", "off")  # turned off from the app
    await hass.async_block_till_done()
    assert rule.current_state() == "armed"
    assert manager.journal[-1]["action"] == "all_off"


async def test_energy_saved_sensor(hass: HomeAssistant, calls):
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "10")
    manager = await start(
        hass,
        "rules:\n  - {id: tv, type: standby_cut, plugs: [{entity_id: switch.tv, power: sensor.tv_power}], below: 20}\n",
        calls,
    )
    await manager.rules["tv"].async_test()
    hass.states.async_set("switch.tv", "off")
    await tick(hass, 1800)
    hass.states.async_set("switch.tv", "on")
    await hass.async_block_till_done()
    await hass.async_block_till_done()  # The entities are told once the changes are made.
    state = hass.states.get("sensor.house_rules_energy_saved")
    assert float(state.state) == pytest.approx(0.005, abs=0.0005)  # 10 W for half an hour
    assert state.attributes["unit_of_measurement"] == "kWh"
    assert hass.states.get("sensor.tv_state").attributes["energy_saved"] == pytest.approx(0.005, abs=0.0005)


async def test_load_shedding_test_and_cancel(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    await rule.async_test()
    assert rule.attributes()["shed"] == ["switch.water_heater"]
    assert rule.current_state() == "active"
    await rule.async_cancel()
    assert entities(calls["homeassistant.turn_on"]) == ["switch.water_heater"]
    assert rule.current_state() == "armed"


async def test_load_shedding_gives_loads_back_when_disabled_or_deleted(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    manager = await start(hass, SHEDDING, calls)
    await tick(hass, 6)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater", "climate.office"]
    await manager.async_set_rule_enabled("shed", False)
    await tick(hass, 6)
    assert entities(calls["homeassistant.turn_on"]) == ["climate.office", "switch.water_heater"]
    assert not manager.is_blocked("switch.water_heater")
    # Enabled again, shedding again, then deleted: the loads come back at once.
    await manager.async_set_rule_enabled("shed", True)
    await tick(hass, 6)
    assert len(calls["homeassistant.turn_off"]) == 4
    await manager.async_delete_rule("shed")
    assert entities(calls["homeassistant.turn_on"])[-2:] == ["climate.office", "switch.water_heater"]


async def test_diagnostics_redact_people_and_calendar(hass: HomeAssistant, calls):
    from custom_components.house_rules.diagnostics import async_get_config_entry_diagnostics

    hass.states.async_set("calendar.family", "on", {"message": "Dentist"})
    manager = await start(
        hass,
        """
settings: {calendar: calendar.family}
rules:
  - {id: leaving, type: departure_check, people: [person.alice], watch: [switch.iron]}
""",
        calls,
    )
    entry = hass.config_entries.async_entries("house_rules")[0]
    text = str(await async_get_config_entry_diagnostics(hass, entry))
    assert "alice" not in text
    assert "Dentist" not in text
    assert manager.conditions()["calendar"] == "Dentist"


async def test_slow_device_never_cut_twice(hass: HomeAssistant, calls):
    """A tick still waiting for a slow device makes the next ones skip: the load is cut once, listed once."""
    import asyncio

    hass.states.async_set("sensor.house_power", "9000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    release = asyncio.Event()
    cuts: list[str] = []

    async def slow_call(domain, service, data, blocking=True):
        if domain == "homeassistant":
            cuts.append(data["entity_id"])
        await release.wait()  # the device takes its time
        return True

    with patch.object(manager, "call", side_effect=slow_call):
        await tick(hass, 30)  # several ticks while the first cut still waits
        assert cuts == ["switch.water_heater"]
        release.set()
        await hass.async_block_till_done()
    assert rule.attributes()["shed"].count("switch.water_heater") == 1


async def test_upgrade_from_stored_state_without_stats(hass: HomeAssistant, calls, hass_storage):
    """1.10.1's storage (no totals, rules without statistics) loads as is."""
    hass_storage["house_rules"] = {
        "version": 1,
        "key": "house_rules",
        "data": {"state": {"kettle": {"timers": {}}}, "vacation": False, "journal": []},
    }
    manager = await start(
        hass, "rules:\n  - {id: kettle, type: auto_off, entity_id: switch.kettle, duration: 60}\n", calls
    )
    assert manager.totals == {"kwh": 0.0}
    assert manager.rules["kettle"].status()["stats"]["count"] == 0
    assert float(hass.states.get("sensor.house_rules_energy_saved").state) == 0


async def test_settings_saved_from_the_panel(hass: HomeAssistant, calls):
    manager = await start(hass, None, calls)
    await manager.async_save_section(
        "settings", {"notify_actions": False, "calendar": ["calendar.holidays"], "calendar_match": "holiday"}
    )
    assert manager.settings["notify_actions"] is False
    assert manager.settings["calendar"] == ["calendar.holidays"]
    with pytest.raises(vol.Invalid):
        await manager.async_save_section("settings", {"calendar": ["sensor.not_a_calendar"]})


async def test_fired_timers_leave_the_rule(hass: HomeAssistant, calls):
    """Rings after rings, the doorbell's listeners don't pile up (each flash end and resume leaves once run)."""
    hass.states.async_set("event.doorbell", "t0")
    hass.states.async_set("media_player.tv", "playing")
    manager = await start(hass, DOORBELL, calls)
    rule = manager.rules["bell"]
    base = len(rule._unsubs)
    for ring in range(1, 6):
        hass.states.async_set("event.doorbell", f"t{ring}")
        await tick(hass, 150)  # past flash_for, resume_after and the cooldown
    assert len(rule._unsubs) == base
