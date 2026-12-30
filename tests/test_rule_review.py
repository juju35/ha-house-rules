"""Regressions of the rule review: load shedding retries, dry run, presence_sim restart, notification buttons."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.house_rules.const import STORAGE_KEY, STORAGE_VERSION
from custom_components.house_rules.rules.house import PresenceSim
from custom_components.house_rules.rules.rooms import PresenceLight

from .test_new_rules import SHEDDING, entities, start, tick
from .test_rules import FROZEN

W = {"unit_of_measurement": "W"}


@pytest.fixture
def calls(hass: HomeAssistant) -> dict[str, list]:
    """Filled by start(): the mocked services."""
    hass.data["test_calls"] = out = {}
    return out


@pytest.fixture(autouse=True)
def _clock(freezer):
    FROZEN["freezer"] = freezer
    yield
    FROZEN.clear()


def _fail(hass: HomeAssistant, domain: str, service: str, seen: list[str]) -> None:
    """`domain.service` fails (an offline device), the entities tried listed in `seen`."""

    async def boom(call):
        seen.extend(call.data["entity_id"] if isinstance(call.data["entity_id"], list) else [call.data["entity_id"]])
        raise RuntimeError("device offline")

    hass.services.async_register(domain, service, boom)


# ---------- load_shedding: a failing load ----------
async def test_load_shedding_moves_on_when_a_load_fails_to_turn_off(hass: HomeAssistant, calls):
    """The first load failing to turn off is left alone a while: the next one is cut instead."""
    hass.states.async_set("sensor.house_power", "3000", W)
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    yaml_text = SHEDDING.replace("[switch.water_heater, climate.office]", "[climate.office, switch.water_heater]")
    manager = await start(hass, yaml_text, calls)
    rule = manager.rules["shed"]
    seen: list[str] = []
    _fail(hass, "homeassistant", "turn_off", seen)
    hass.states.async_set("sensor.house_power", "9000", W)
    await tick(hass, 15)
    # climate.office failed, the water heater was tried right after.
    assert seen == ["climate.office", "switch.water_heater"]
    await tick(hass, 30)
    assert seen == ["climate.office", "switch.water_heater"]  # both wait out their back-off
    await tick(hass, 60)
    assert seen.count("climate.office") == 2  # tried again after the back-off, not every tick
    assert rule._shed() == []


async def test_load_shedding_keeps_a_load_whose_restore_failed(hass: HomeAssistant, calls):
    """A restore that fails leaves the load cut and blocked; it is tried again after its back-off, then given back."""
    hass.states.async_set("sensor.house_power", "3000", W)
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "blue")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    hass.states.async_set("sensor.house_power", "9000", W)
    await tick(hass, 16)
    assert rule._shed() == ["switch.water_heater"]
    hass.states.async_set("switch.water_heater", "off")
    seen: list[str] = []
    _fail(hass, "homeassistant", "turn_on", seen)
    hass.states.async_set("sensor.house_power", "1000", W)
    await tick(hass, 200)
    assert rule._shed() == ["switch.water_heater"]
    assert manager.is_blocked("switch.water_heater")
    assert 2 <= len(seen) <= 4  # after restore_after, then once per back-off (not every tick)
    # Cancel: the same, a failed turn_on keeps the load to give back, tried again at the next ticks.
    await rule.async_cancel()
    assert rule._shed() == ["switch.water_heater"]
    ok_calls = calls["homeassistant.turn_on"]

    async def back_online(call):
        ok_calls.append(call)

    hass.services.async_register("homeassistant", "turn_on", back_online)
    await tick(hass, 90)
    assert rule._shed() == []
    assert not manager.is_blocked("switch.water_heater")
    assert entities(ok_calls) == ["switch.water_heater"]


async def test_load_shedding_fix_on_a_red_day_keeps_the_loads_on(hass: HomeAssistant, calls):
    """Fix it (or Cancel) while `during` matches: the loads stay on until it ends, no new shedding nor notification."""
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    manager = await start(hass, SHEDDING, calls)
    rule = manager.rules["shed"]
    await tick(hass, 6)
    assert len(calls["homeassistant.turn_off"]) == 2
    assert len(calls["notify.phone"]) == 1
    hass.states.async_set("switch.water_heater", "off")
    hass.states.async_set("climate.office", "off")
    await hass.async_block_till_done()
    await rule.async_fix()
    assert entities(calls["homeassistant.turn_on"]) == ["climate.office", "switch.water_heater"]
    # The loads come back on with our own context (not "taken back" by someone else).
    for call in calls["homeassistant.turn_on"]:
        hass.states.async_set(call.data["entity_id"], "on", context=call.context)
    await hass.async_block_till_done()
    await tick(hass, 30)
    assert len(calls["homeassistant.turn_off"]) == 2
    assert len(calls["notify.phone"]) == 1
    assert sorted(rule.attributes()["kept"]) == ["climate.office", "switch.water_heater"]
    # `during` ends: the loads are managed again as usual.
    hass.states.async_set("sensor.tempo", "blue")
    await tick(hass, 6)
    assert rule._kept() == []


# ---------- dry run ----------
async def test_dry_run_activity_turn_off_does_not_act(hass: HomeAssistant, calls):
    """The Activity tab's Turn off (standby_cut, auto_off) only writes what it would do for a rule in dry run."""
    hass.states.async_set("switch.tv", "on")
    hass.states.async_set("sensor.tv_power", "3")
    hass.states.async_set("switch.kettle", "off")
    manager = await start(
        hass,
        """
rules:
  - id: tv
    type: standby_cut
    dry_run: true
    plugs: [{entity_id: switch.tv, power: sensor.tv_power}]
  - {id: kettle, type: auto_off, entity_id: switch.kettle, duration: 600, dry_run: true}
""",
        calls,
    )
    hass.states.async_set("switch.kettle", "on")
    await tick(hass, 16)
    assert {t["entity_id"] for t in manager.timers()} == {"switch.tv", "switch.kettle"}
    manager.rules["kettle"].extend("switch.kettle", 15)
    await manager.rules["tv"].async_turn_off("switch.tv")
    await manager.rules["kettle"].async_turn_off("switch.kettle")
    assert not calls["switch.turn_off"]
    would = [e["detail"] for e in manager.journal if e["action"] == "would_call"]
    assert any("switch.tv" in d for d in would)
    assert any("switch.kettle" in d for d in would)


async def _set_dry_run(manager, rid: str, dry: bool) -> None:
    raw = dict(next(r for r in manager.raw["rules"] if r["id"] == rid))
    if dry:
        raw["dry_run"] = True
    else:
        raw.pop("dry_run", None)
    await manager.async_save_rule(raw)


async def test_leaving_dry_run_acts_for_real(hass: HomeAssistant, calls):
    """What a rule in dry run would have cut is on paper only: out of dry run on a red day, the loads are cut."""
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    dry = SHEDDING.replace("type: load_shedding", "type: load_shedding\n    dry_run: true")
    manager = await start(hass, dry, calls)
    await tick(hass, 6)
    assert not calls["homeassistant.turn_off"]
    assert manager.rules["shed"]._shed() == ["switch.water_heater", "climate.office"]  # on paper
    assert "shed" not in manager.state["shed"]  # never in the real state
    await _set_dry_run(manager, "shed", False)
    await tick(hass, 6)
    assert entities(calls["homeassistant.turn_off"]) == ["switch.water_heater", "climate.office"]
    assert "dry_run_state" not in manager.state["shed"]


async def test_entering_dry_run_gives_back_what_the_rule_holds(hass: HomeAssistant, calls):
    """Into dry run with loads shed: they are turned back on for real, not restored on paper and left off."""
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    manager = await start(hass, SHEDDING, calls)
    await tick(hass, 6)
    assert manager.rules["shed"]._shed() == ["switch.water_heater", "climate.office"]
    hass.states.async_set("switch.water_heater", "off")
    hass.states.async_set("climate.office", "off")
    await _set_dry_run(manager, "shed", True)
    assert entities(calls["homeassistant.turn_on"]) == ["climate.office", "switch.water_heater"]
    assert not manager.is_blocked("switch.water_heater")
    assert manager.state["shed"]["shed"] == []
    await tick(hass, 30)
    assert len(calls["homeassistant.turn_off"]) == 2  # the dry run cuts nothing


async def test_dry_run_keeps_its_page_when_the_rule_is_edited(hass: HomeAssistant, calls):
    """A rule edited while in dry run keeps what it would have done: no second "would shed" on the same red day."""
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    dry = SHEDDING.replace("type: load_shedding", "type: load_shedding\n    dry_run: true")
    manager = await start(hass, dry, calls)
    await tick(hass, 6)
    assert manager.rules["shed"]._shed() == ["switch.water_heater", "climate.office"]
    shed_entries = [e for e in manager.journal if e["rule"] == "shed" and e["action"] == "shed"]
    raw = dict(next(r for r in manager.raw["rules"] if r["id"] == "shed"))
    raw["name"] = "Shedding (renamed)"
    await manager.async_save_rule(raw)
    await tick(hass, 6)
    assert manager.rules["shed"].name == "Shedding (renamed)"
    assert manager.rules["shed"]._shed() == ["switch.water_heater", "climate.office"]
    assert [e for e in manager.journal if e["rule"] == "shed" and e["action"] == "shed"] == shed_entries
    # Out of dry run then back in: a blank page again.
    await _set_dry_run(manager, "shed", False)
    await _set_dry_run(manager, "shed", True)
    assert manager.rules["shed"]._shed() == []


async def test_a_load_failing_to_come_back_is_retried_after_the_dry_run(hass: HomeAssistant, calls):
    """Into dry run, a load whose turn_on fails is not left blocked, and is given back once the dry run ends."""
    hass.states.async_set("sensor.house_power", "1000")
    hass.states.async_set("switch.water_heater", "on")
    hass.states.async_set("climate.office", "heat")
    hass.states.async_set("sensor.tempo", "red")
    manager = await start(hass, SHEDDING, calls)
    await tick(hass, 6)
    hass.states.async_set("switch.water_heater", "off")
    hass.states.async_set("climate.office", "off")
    seen: list[str] = []
    _fail(hass, "homeassistant", "turn_on", seen)
    await _set_dry_run(manager, "shed", True)
    assert sorted(seen) == ["climate.office", "switch.water_heater"]
    assert not manager.is_blocked("switch.water_heater")  # keep_on and the user may turn it on meanwhile
    await tick(hass, 120)
    assert len(seen) == 2  # a rule in dry run does not act
    back: list = []

    async def back_online(call):
        back.append(call)

    hass.services.async_register("homeassistant", "turn_on", back_online)
    await _set_dry_run(manager, "shed", False)
    await tick(hass, 6)
    assert sorted(entities(back)) == ["climate.office", "switch.water_heater"]
    assert manager.rules["shed"]._shed() == []


# ---------- presence_sim: restart ----------
async def test_presence_sim_turns_off_a_light_it_lit_before_a_restart(hass: HomeAssistant, calls, hass_storage):
    """The lights the simulation lit are persisted: after a restart, the one still on goes off when its period ends."""
    hass_storage[STORAGE_KEY] = {
        "version": STORAGE_VERSION,
        "key": STORAGE_KEY,
        "data": {"vacation": True, "state": {"sim": {"lit": ["light.living", "light.hall"]}}},
    }
    hass.states.async_set("light.living", "on")  # still on from before the restart
    hass.states.async_set("light.hall", "off")  # turned off meanwhile

    async def no_period(self, now):
        self.plan = {}
        self.plan_day = now.date().isoformat()

    with patch.object(PresenceSim, "_make_plan", no_period):
        manager = await start(
            hass,
            """
rules:
  - id: sim
    type: presence_sim
    lights: [light.living, light.hall]
    windows: [{start: "00:00", end: "23:59"}]
    jitter: 0
""",
            calls,
        )
        rule = manager.rules["sim"]
        assert rule.lit == ["light.living"]
        assert manager.arbiter.holders("light.living") == {"sim"}
        await tick(hass, 61)
    assert entities(calls["light.turn_off"]) == ["light.living"]
    assert rule.lit == []
    assert manager.state["sim"]["lit"] == []


# ---------- notification buttons ----------
NOTIFY_ACTION = "mobile_app_notification_action"


async def test_notification_buttons_are_checked(hass: HomeAssistant, calls, hass_admin_user, hass_read_only_user):
    """Only a button the rule's notifications carry, while its alert is on; snooze and fix take an administrator."""
    hass.states.async_set("lock.front", "locked")
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.heater", "on")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: lock, type: lock_guard, lock: lock.front}
  - {id: dep, type: departure_check, watch: [switch.heater], delay: 0}
""",
        calls,
    )
    admin = Context(user_id=hass_admin_user.id)
    user = Context(user_id=hass_read_only_user.id)
    # lock_guard's notifications carry no snooze button: a forged action does nothing.
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:snooze:lock"}, context=admin)
    await hass.async_block_till_done()
    assert not manager.rules["lock"].snoozed_until
    dep = manager.rules["dep"]
    # No alert yet: Fix it does nothing.
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:fix:dep"}, context=admin)
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_off"]
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    assert dep.alert_active()
    # Not an administrator (nor no user at all): refused, and journaled as such.
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:fix:dep"}, context=user)
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:fix:dep"})
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_off"]
    refused = [(e["detail"], e["result"]) for e in manager.journal if e["action"] == "notify_fix"]
    assert refused == [("no alert", "skipped")] + [("not an administrator", "skipped")] * 2
    # Acknowledge is anyone's.
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:ack:dep"}, context=user)
    await hass.async_block_till_done()
    assert not dep.alert_active()


async def test_departure_fix_tapped_after_coming_home_does_nothing(hass: HomeAssistant, calls, hass_admin_user):
    hass.states.async_set("person.a", "home")
    hass.states.async_set("switch.heater", "on")
    manager = await start(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: dep, type: departure_check, watch: [switch.heater], delay: 0, people: [person.a]}
""",
        calls,
    )
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    assert calls["notify.phone"]
    rule = manager.rules["dep"]
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    rule.left = ["switch.heater"]  # even with the alert still listed, someone is home: no fix
    hass.bus.async_fire(NOTIFY_ACTION, {"action": "house_rules:fix:dep"}, context=Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_off"]


async def test_dry_run_flash_is_one_journal_entry(hass: HomeAssistant, calls):
    """A rule in dry run flashing for a minute writes one entry, not one per on/off."""
    hass.states.async_set("binary_sensor.door", "off")
    fired = []
    hass.bus.async_listen("house_rules_fired", fired.append)
    manager = await start(
        hass,
        """
rules:
  - {id: door, type: sensor_flash, trigger: {entity_id: binary_sensor.door}, lights: [light.hall], dry_run: true}
""",
        calls,
    )
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    await tick(hass, 60, step=0.5)
    would = [e["detail"] for e in manager.journal if e["action"] == "would_call"]
    assert would == ["light.flash · light.hall"]
    assert len(fired) < 5
    assert not calls["light.turn_on"]
    hass.states.async_set("binary_sensor.door", "off")
    await hass.async_block_till_done()
    assert not calls["light.turn_off"]
    assert not manager.rules["door"].flasher.running


# ---------- standby_cut / auto_off: power ----------
async def test_standby_cut_reads_a_kw_sensor_in_w(hass: HomeAssistant, calls):
    """2.0 kW is 2000 W, far above `below`: the running oven is not cut."""
    hass.states.async_set("switch.oven", "on")
    hass.states.async_set("sensor.oven_power", "2.0", {"unit_of_measurement": "kW"})
    manager = await start(
        hass,
        """
rules:
  - id: oven
    type: standby_cut
    plugs: [{entity_id: switch.oven, power: sensor.oven_power}]
""",
        calls,
    )
    await tick(hass, 16 * 60, step=15)
    assert not calls["switch.turn_off"]
    hass.states.async_set("sensor.oven_power", "0.002", {"unit_of_measurement": "kW"})  # 2 W: standby
    await tick(hass, 16 * 60, step=15)
    assert entities(calls["switch.turn_off"]) == ["switch.oven"]
    assert manager.rules["oven"].stats()["count"] == 1


async def test_auto_off_counts_its_power_entity_once(hass: HomeAssistant, calls):
    """Two targets cut by the timer, one power sensor: each keeps the drop its own cut made, so no watt counts twice
    and the second target still saves once the first is back on."""
    for entity in ("switch.a", "switch.b"):
        hass.states.async_set(entity, "off")
    hass.states.async_set("sensor.power", "150")
    manager = await start(
        hass,
        """
rules:
  - {id: off, type: auto_off, entity_id: [switch.a, switch.b], duration: 60, power_entity: sensor.power}
""",
        calls,
    )
    cut: list[str] = []

    async def turn_off(call):
        for entity in entities([call]):
            cut.append(entity)
            hass.states.async_set(entity, "off")
            if entity == "switch.a":
                hass.states.async_set("sensor.power", "50")  # what b draws alone

    hass.services.async_register("switch", "turn_off", turn_off)
    hass.states.async_set("switch.a", "on")
    await tick(hass, 30)
    hass.states.async_set("switch.b", "on")
    await tick(hass, 120)
    assert cut == ["switch.a", "switch.b"]
    savings = manager.state["off"]["savings"]
    assert {e: c["watts"] for e, c in savings.items()} == {"switch.a": 100.0, "switch.b": 50.0}
    # a back on after an hour: its 100 W are saved; b, still off, goes on saving its 50 W.
    await tick(hass, 3600, step=60)
    hass.states.async_set("switch.a", "on")
    await hass.async_block_till_done()
    assert manager.rules["off"].stats()["kwh"] == pytest.approx(0.1, abs=0.005)
    assert list(manager.state["off"]["savings"]) == ["switch.b"]


async def test_keep_on_dry_run_never_gives_up(hass: HomeAssistant, calls):
    """Nothing is turned on in dry run: the entity staying off is no failed attempt, and no repair."""
    hass.states.async_set("fan.purifier", "off")
    manager = await start(
        hass,
        """
rules:
  - {id: purifier, type: keep_on, entity_id: fan.purifier, delay: 5, max_attempts: 3, dry_run: true}
""",
        calls,
    )
    rule = manager.rules["purifier"]

    def said() -> int:
        return sum(1 for e in manager.journal if e["action"] == "turned_on")

    for seconds in (16, 32, 48, 64, 80, 96):
        await tick(hass, seconds)
    assert said() == 1
    assert rule.current_state() == "armed"
    assert not any(e["action"] == "gave_up" for e in manager.journal)
    assert not ir.async_get(hass).async_get_issue("house_rules", "keep_on_failed_purifier")
    # Off again after it was on: said again.
    hass.states.async_set("fan.purifier", "on")
    await hass.async_block_till_done()
    hass.states.async_set("fan.purifier", "off")
    await hass.async_block_till_done()
    await tick(hass, 120)
    assert said() == 2


async def test_keep_on_repair_goes_with_the_rule(hass: HomeAssistant, calls):
    """A rule deleted after it gave up takes its repair with it."""
    hass.states.async_set("fan.purifier", "off")
    manager = await start(
        hass,
        """
rules:
  - {id: purifier, type: keep_on, entity_id: fan.purifier, delay: 5, max_attempts: 1}
""",
        calls,
    )
    for seconds in (16, 32, 48):
        await tick(hass, seconds)
    issues = ir.async_get(hass)
    assert manager.rules["purifier"].current_state() == "failed"
    assert issues.async_get_issue("house_rules", "keep_on_failed_purifier")
    await manager.async_delete_rule("purifier")
    await hass.async_block_till_done()
    assert not issues.async_get_issue("house_rules", "keep_on_failed_purifier")


async def test_keep_on_gives_a_slow_device_time(hass: HomeAssistant, calls):
    """A device still off is asked again after 1, 2, 5 minutes, and given up on only once the last try had its time."""
    hass.states.async_set("fan.purifier", "on")
    manager = await start(
        hass, "rules:\n  - {id: purifier, type: keep_on, entity_id: fan.purifier, max_attempts: 2}\n", calls
    )
    tries = async_mock_service(hass, "fan", "turn_on")
    rule = manager.rules["purifier"]
    hass.states.async_set("fan.purifier", "off")
    await hass.async_block_till_done()
    await tick(hass, 60)
    assert len(tries) == 1
    await tick(hass, 30)
    assert len(tries) == 2
    await tick(hass, 90)
    assert rule.current_state() == "armed"
    await tick(hass, 45)
    assert len(tries) == 2
    assert rule.current_state() == "failed"


async def test_keep_on_flapping_is_turned_on_after_its_delay(hass: HomeAssistant, calls):
    """Seen on, then off again: a new cut, turned back on without the wait of a device that does not answer."""
    hass.states.async_set("fan.purifier", "on")
    await start(hass, "rules:\n  - {id: purifier, type: keep_on, entity_id: fan.purifier}\n", calls)
    tries = async_mock_service(hass, "fan", "turn_on")
    for count in (1, 2):
        hass.states.async_set("fan.purifier", "off")
        await hass.async_block_till_done()
        await tick(hass, 12)
        assert len(tries) == count
        hass.states.async_set("fan.purifier", "on")
        await hass.async_block_till_done()


async def test_keep_on_steps_back_only_when_turned_off_by_hand(hass: HomeAssistant, calls):
    hass.states.async_set("fan.purifier", "off")
    manager = await start(
        hass,
        "rules:\n  - {id: purifier, type: keep_on, entity_id: fan.purifier, delay: 60, manual_backoff: 7200}\n",
        calls,
    )
    rule = manager.rules["purifier"]
    hass.states.async_set("fan.purifier", "on", context=Context(user_id="someone"))
    await hass.async_block_till_done()
    assert rule.status()["state"] == "armed"
    hass.states.async_set("fan.purifier", "off", context=Context(user_id="someone"))
    await hass.async_block_till_done()
    assert rule.status()["state"] == "backoff"


HALL = """
rooms:
  Hall: {lights: [light.a, light.b], presence: binary_sensor.hall}
rules:
  - {id: hall, type: presence_light, room: Hall, off_delay: 10}
"""


def _lights(hass: HomeAssistant, slow: str) -> asyncio.Event:
    """light.turn_on / turn_off that follow; the ones of `slow` (a light or a service) wait for the event returned."""
    gate = asyncio.Event()

    def service(state: str):
        async def run(call):
            entity = call.data["entity_id"]
            if slow in (entity, state):
                await gate.wait()
            hass.states.async_set(entity, state, context=call.context)

        return run

    hass.services.async_register("light", "turn_on", service("on"))
    hass.services.async_register("light", "turn_off", service("off"))
    return gate


async def _turns(count: int = 20) -> None:
    for _ in range(count):
        await asyncio.sleep(0)


async def test_presence_light_room_emptied_while_lights_come_on(hass: HomeAssistant, calls):
    for entity in ("binary_sensor.hall", "light.a", "light.b"):
        hass.states.async_set(entity, "off")
    await start(hass, HALL, calls)
    gate = _lights(hass, "light.a")
    hass.states.async_set("binary_sensor.hall", "on")
    await _turns()
    hass.states.async_set("binary_sensor.hall", "off")
    await _turns()
    gate.set()
    await hass.async_block_till_done()
    assert hass.states.get("light.b").state == "on"
    await tick(hass, 30)
    assert [hass.states.get(light).state for light in ("light.a", "light.b")] == ["off", "off"]


async def test_two_changes_at_once_leave_one_rule(hass: HomeAssistant, calls):
    """A rule changed again while its lights are going off: only its last version runs."""
    for entity in ("binary_sensor.hall", "light.a", "light.b"):
        hass.states.async_set(entity, "off")
    manager = await start(hass, HALL, calls)
    gate = _lights(hass, "off")
    hass.states.async_set("binary_sensor.hall", "on")
    await hass.async_block_till_done()
    running: set[PresenceLight] = set()
    begin = PresenceLight.async_start

    async def started(self) -> None:
        running.add(self)
        await begin(self)

    with patch.object(PresenceLight, "async_start", started):
        rule = {"id": "hall", "type": "presence_light", "room": "Hall"}
        saves = [hass.async_create_task(manager.async_save_rule({**rule, "off_delay": n})) for n in (20, 30)]
        await _turns()
        gate.set()
        await asyncio.gather(*saves)
        await hass.async_block_till_done()
    assert [r for r in running if r._unsubs] == [manager.rules["hall"]]
    assert manager.rules["hall"].cfg["off_delay"].total_seconds() == 30


async def test_rules_switched_off_together_are_all_written(hass: HomeAssistant, calls):
    names = [f"r{i}" for i in range(5)]
    rules = "".join(f"  - {{id: {n}, type: keep_on, entity_id: switch.{n}}}\n" for n in names)
    manager = await start(hass, f"rules:\n{rules}", calls)
    await asyncio.gather(*(manager.async_set_rule_enabled(n, False) for n in names))
    assert [r.enabled for r in manager.rules.values()] == [False] * 5
    await manager.async_reload()
    assert [r.enabled for r in manager.rules.values()] == [False] * 5
