"""grid_dimming: groups held under a power while the grid operator asks for it, and the proof of it."""

from __future__ import annotations

import asyncio
import base64
import copy
import csv
import io
import zipfile
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.house_rules.proof import KEEP, STORE_KEY, Proof, status
from custom_components.house_rules.rules.dimming import ANSWER
from custom_components.house_rules.schema import validate_rule

from .test_new_rules import _freeze, calls, entities, start, tick  # noqa: F401 - the fixtures

RULE = """
settings: {notify: notify.phone}
rules:
  - id: grid
    type: grid_dimming
    groups:
      - name: Heat pump
        signal: binary_sensor.signal
        power: sensor.pump
        command: switch.pump_dimming
        limit: 4800
"""
NUMBER = """
settings: {notify: notify.phone}
rules:
  - id: grid
    type: grid_dimming
    signal: binary_sensor.signal
    groups:
      - {name: Wallbox, power: sensor.wallbox, command: number.wallbox_limit}
      - {name: Battery, power: sensor.battery, command: switch.battery_charge, invert: true}
"""


def group(manager, i=0):
    return manager.rules["grid"].attributes()["groups"][i]


async def state(hass, entity, value, **attributes):
    hass.states.async_set(entity, value, attributes)
    await hass.async_block_till_done()


async def running(hass, calls, text=RULE, power="6000"):  # noqa: F811
    for switch, value in (("switch.pump_dimming", "off"), ("switch.battery_charge", "on")):
        if hass.states.get(switch) is None:
            await state(hass, switch, value)
    await state(hass, "binary_sensor.signal", "off")
    await state(hass, "sensor.pump", power, unit_of_measurement="W")
    return await start(hass, text, calls)


async def test_a_group_is_told_at_once_and_given_back_with_the_signal(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    rule = manager.rules["grid"]
    await tick(hass, 60)
    assert not calls["switch.turn_on"]
    assert rule.current_state() == "armed"
    assert group(manager)["state"] == "idle"

    await state(hass, "binary_sensor.signal", "on")
    assert entities(calls["switch.turn_on"]) == ["switch.pump_dimming"]
    assert rule.current_state() == "active"
    assert group(manager)["state"] == "above"
    await state(hass, "sensor.pump", "3600", unit_of_measurement="W")
    await tick(hass, 3 * 3600, step=30)
    # The signal still lasts: no limit in time.
    assert not calls["switch.turn_off"]
    assert len(calls["switch.turn_on"]) == 1
    assert group(manager)["state"] == "dimmed"

    await state(hass, "binary_sensor.signal", "off")
    assert entities(calls["switch.turn_off"]) == ["switch.pump_dimming"]
    assert rule.current_state() == "armed"
    assert not calls["notify.phone"]
    shown = rule.attributes()
    assert shown["proof"] == {
        "signals": 1,
        **{"complied": 1, "late": 0, "released": 0, "above": 0, "unknown": 0},
        "years": [dt_util.now().year],
    }
    assert shown["signals"][0]["before"] == 6000
    assert shown["signals"][0]["status"] == "complied"
    assert shown["signals"][0]["end"] - shown["signals"][0]["start"] >= 3 * 3600


async def test_a_group_under_its_limit_is_only_told_when_it_goes_over(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, power="3000")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 600)
    assert not calls["switch.turn_on"]
    assert group(manager)["state"] == "under"
    await state(hass, "sensor.pump", "5.1", unit_of_measurement="kW")
    assert len(calls["switch.turn_on"]) == 1
    await state(hass, "binary_sensor.signal", "off")
    assert len(calls["switch.turn_off"]) == 1


async def test_a_group_never_told_is_left_alone_at_the_end(hass: HomeAssistant, calls):  # noqa: F811
    await running(hass, calls, power="3000")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 60)
    await state(hass, "binary_sensor.signal", "off")
    assert not calls["switch.turn_on"]
    assert not calls["switch.turn_off"]


async def test_a_group_that_does_not_obey(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    rule = manager.rules["grid"]
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 50)
    assert len(calls["switch.turn_on"]) == 3  # at once, 20 s and 40 s later
    assert not calls["notify.phone"]
    await tick(hass, 20)
    assert rule.current_state() == "alert"
    assert group(manager)["state"] == "late"
    assert calls["notify.phone"][0].data["message"] == "Heat pump: 6000 W, above its limit of 4800 W"
    await tick(hass, 3600, step=30)
    assert len(calls["switch.turn_on"]) <= 16  # then every 5 minutes, not at each check
    assert len(calls["notify.phone"]) == 1

    await rule.async_acknowledge()
    assert rule.current_state() == "active"
    await state(hass, "sensor.pump", "4000", unit_of_measurement="W")
    await tick(hass, 10)
    assert group(manager)["state"] == "dimmed"
    await state(hass, "binary_sensor.signal", "off")
    # Obeying at last does not make it on time.
    assert rule.attributes()["signals"][0]["status"] == "late"
    assert rule.attributes()["proof"]["late"] == 1


async def test_around_its_limit_a_group_is_not_told_at_every_reading(hass: HomeAssistant, calls):  # noqa: F811
    await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    for _ in range(12):
        await state(hass, "sensor.pump", "4790", unit_of_measurement="W")
        await state(hass, "sensor.pump", "4810", unit_of_measurement="W")
        await tick(hass, 5)
    assert len(calls["switch.turn_on"]) <= 4


async def test_a_number_is_set_to_the_limit_then_back(hass: HomeAssistant, calls):  # noqa: F811
    sets = async_mock_service(hass, "number", "set_value")
    await state(hass, "sensor.wallbox", "11", unit_of_measurement="kW")
    await state(hass, "sensor.battery", "5000", unit_of_measurement="W")
    await state(hass, "number.wallbox_limit", "11", unit_of_measurement="kW")
    manager = await running(hass, calls, NUMBER)
    await state(hass, "binary_sensor.signal", "on")
    assert sets[0].data == {"entity_id": "number.wallbox_limit", "value": 4.2}
    # `invert`: the battery stops charging, and no other rule turns it back on.
    assert entities(calls["switch.turn_off"]) == ["switch.battery_charge"]
    assert manager.is_blocked("switch.battery_charge")
    await state(hass, "number.wallbox_limit", "4.2", unit_of_measurement="kW")
    await state(hass, "sensor.wallbox", "4.1", unit_of_measurement="kW")
    await state(hass, "sensor.battery", "0", unit_of_measurement="W")
    await state(hass, "binary_sensor.signal", "off")
    assert sets[1].data == {"entity_id": "number.wallbox_limit", "value": 11}
    assert entities(calls["switch.turn_on"]) == ["switch.battery_charge"]
    assert not manager.is_blocked("switch.battery_charge")


async def test_a_number_changed_by_hand_meanwhile_is_left(hass: HomeAssistant, calls):  # noqa: F811
    sets = async_mock_service(hass, "number", "set_value")
    await state(hass, "sensor.wallbox", "11", unit_of_measurement="kW")
    await state(hass, "number.wallbox_limit", "11000", unit_of_measurement="W")
    await running(hass, calls, NUMBER)
    await state(hass, "binary_sensor.signal", "on")
    assert sets[0].data["value"] == 4200
    await state(hass, "number.wallbox_limit", "3000", unit_of_measurement="W")
    await state(hass, "binary_sensor.signal", "off")
    assert len(sets) == 1


async def test_a_number_in_amperes_needs_its_value(hass: HomeAssistant, calls):  # noqa: F811
    sets = async_mock_service(hass, "number", "set_value")
    await state(hass, "sensor.wallbox", "11", unit_of_measurement="kW")
    await state(hass, "number.wallbox_limit", "16", unit_of_measurement="A")
    manager = await running(hass, calls, NUMBER)
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 60)
    assert not sets
    assert [e for e in manager.journal if e["action"] == "dimmed" and e["result"] == "failed"]
    await state(hass, "binary_sensor.signal", "off")
    # With `value`, set to it: 6 A.
    text = NUMBER.replace("number.wallbox_limit}", "number.wallbox_limit, value: 6}")
    manager = await running(hass, calls, text)
    await state(hass, "binary_sensor.signal", "on")
    assert sets[0].data["value"] == 6


async def test_a_signal_or_a_power_that_does_not_answer(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, power="unavailable")
    await state(hass, "binary_sensor.signal", "unavailable")
    await tick(hass, 30)
    assert group(manager)["state"] == "unknown"
    assert group(manager)["signal"] is None
    # Not measured: told all the same, once.
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 300)
    assert len(calls["switch.turn_on"]) == 1
    assert group(manager)["state"] == "unmeasured"
    # The signal is lost: never given back on a doubt.
    await state(hass, "binary_sensor.signal", "unavailable")
    await tick(hass, 300)
    assert not calls["switch.turn_off"]
    await state(hass, "binary_sensor.signal", "off")
    assert len(calls["switch.turn_off"]) == 1
    assert manager.rules["grid"].attributes()["signals"][0]["status"] == "unknown"


async def test_max_duration_and_cancel(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, RULE.replace("    groups:", '    max_duration: "02:00:00"\n    groups:'))
    await state(hass, "binary_sensor.signal", "on")
    assert group(manager)["ends"] == pytest.approx(group(manager)["since"] + 7200)
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await tick(hass, 7100, step=30)
    assert not calls["switch.turn_off"]
    await tick(hass, 120)
    assert len(calls["switch.turn_off"]) == 1
    assert group(manager)["state"] == "released"
    await state(hass, "sensor.pump", "6000", unit_of_measurement="W")
    await tick(hass, 60)
    assert len(calls["switch.turn_on"]) == 1  # not dimmed again before the next signal
    await state(hass, "binary_sensor.signal", "off")
    assert len(calls["switch.turn_off"]) == 1
    assert manager.proof.events[0]["ended_by"] == "max_duration"

    await state(hass, "binary_sensor.signal", "on")
    assert len(calls["switch.turn_on"]) == 2
    await manager.rules["grid"].async_cancel()
    assert len(calls["switch.turn_off"]) == 2
    assert manager.proof.events[1]["ended_by"] == "cancel"


async def test_a_command_that_fails_is_tried_again(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    real = manager.call
    failing = True

    async def call(domain, service, data, blocking=True):
        return False if failing and domain == "switch" else await real(domain, service, data, blocking)

    with patch.object(manager, "call", call):
        await state(hass, "binary_sensor.signal", "on")
        await tick(hass, 10)
        failing = False
        await tick(hass, 20)
        assert len(calls["switch.turn_on"]) == 1
        await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
        failing = True
        await state(hass, "binary_sensor.signal", "off")
        assert not calls["switch.turn_off"]
        ended = manager.proof.events[0]["end"]
        failing = False
        await tick(hass, 25)
    assert len(calls["switch.turn_off"]) == 1
    assert manager.proof.events[0]["end"] == ended  # the proof ends with the signal, not with the retry
    assert manager.rules["grid"].held == {}


async def test_a_restart_goes_on_with_the_same_signal(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await tick(hass, 120)
    entry = hass.config_entries.async_entries("house_rules")[0]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data
    await tick(hass, 60)
    assert len(calls["switch.turn_on"]) == 1
    assert group(manager)["state"] == "dimmed"
    await state(hass, "binary_sensor.signal", "off")
    assert len(calls["switch.turn_off"]) == 1
    assert len(manager.proof.events) == 1
    assert manager.proof.events[0]["end"] is not None


async def test_deleted_it_gives_back_and_the_proof_stays(hass: HomeAssistant, calls, hass_storage):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await manager.rules["grid"].async_removed()
    assert len(calls["switch.turn_off"]) == 1
    assert manager.proof.events[0]["ended_by"] == "removed"
    entry = hass.config_entries.async_entries("house_rules")[0]
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[STORE_KEY]["data"]["events"][0]["rule"] == "grid"


async def test_dry_run_tells_nothing_and_proves_nothing(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, RULE.replace("    groups:", "    dry_run: true\n    groups:"))
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 300)
    await state(hass, "binary_sensor.signal", "off")
    assert not calls["switch.turn_on"]
    assert not calls["notify.phone"]
    assert manager.proof.events == []
    assert [e["action"] for e in manager.journal].count("would_call") == 2


async def test_idle_the_panel_is_not_drawn_at_every_reading(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await tick(hass, 10)
    with patch.object(manager, "update") as update:
        for i in range(120):
            await state(hass, "sensor.pump", str(3000 + 500 * (i % 2)), unit_of_measurement="W")
            await tick(hass, 5)
    assert update.call_count <= 11  # 10 minutes: once a minute at most


async def test_the_proof_keeps_the_highest_power_of_each_minute(hass: HomeAssistant, calls, freezer):  # noqa: F811
    freezer.move_to("2026-03-10 13:50:00+00:00")
    manager = await running(hass, calls)
    await tick(hass, 6 * 60)
    await state(hass, "binary_sensor.signal", "on")  # 13:56:00
    await tick(hass, 10)
    await state(hass, "sensor.pump", "3600", unit_of_measurement="W")
    await tick(hass, 110)
    # Two readings within a minute: the highest is kept, even if it lasted a second.
    await state(hass, "sensor.pump", "4700", unit_of_measurement="W")
    await state(hass, "sensor.pump", "3500", unit_of_measurement="W")
    await tick(hass, 60)
    await state(hass, "sensor.pump", "unavailable")
    await tick(hass, 120)
    await state(hass, "sensor.pump", "3400", unit_of_measurement="W")
    await tick(hass, 60)
    await state(hass, "binary_sensor.signal", "off")
    await tick(hass, 8 * 60)
    event = manager.proof.events[0]
    samples = [(event["first"] + i * 60, w) for i, w in enumerate(event["watts"])]
    during = [w for m, w in samples if event["start"] <= m < event["end"]]
    assert during[:3] == [6000, 3600, 4700]
    assert None in during
    assert len([m for m, _ in samples if m + 60 <= event["start"]]) == 5
    assert 5 <= len([m for m, _ in samples if m >= event["end"]]) <= 6

    lines = list(csv.DictReader(io.StringIO(manager.proof.export(2026))))
    line = lines[0]
    assert [line[k] for k in ("group", "limit_w", "power_before_w", "status")] == [
        "Heat pump",
        "4800.0",
        "6000.0",
        "complied",
    ]
    assert line["under_limit_after_s"] == "10"
    assert [m["phase"] for m in lines][:6] == ["before"] * 5 + ["during"]
    assert {m["within_limit"] for m in lines} == {"yes", "no", ""}
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(manager.proof.archive()))) as archive:
        assert archive.namelist() == ["grid_dimming_2026.csv"]
        assert archive.read("grid_dimming_2026.csv").decode("utf-8-sig") == manager.proof.export(2026)
    assert manager.proof.export(2025).count("\n") == 1


async def test_the_proof_is_kept_two_years(hass: HomeAssistant):
    proof = Proof(hass)
    now = dt_util.utcnow().timestamp()
    for age in (KEEP + 10, KEEP - 1000):
        event = proof.open("grid", "Heat pump", now - age - 60, 4200, 1.0)
        event["end"] = now - age
    proof.open("grid", "Heat pump", now, 4200, 1.0)
    assert len(proof.events) == 2


async def test_a_name_is_never_a_formula(hass: HomeAssistant):
    proof = Proof(hass)
    proof.open("grid", "=HYPERLINK(1)", 1_770_000_000, 4200, None)
    assert next(csv.DictReader(io.StringIO(proof.export(2026))))["group"] == "'=HYPERLINK(1)"


async def test_the_export_is_for_administrators(hass, hass_ws_client, hass_read_only_access_token, calls):  # noqa: F811
    await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "house_rules/proof/export", "year": dt_util.now().year})
    assert "Heat pump" in (await client.receive_json())["result"]["csv"]
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "house_rules/proof/export"})
    assert (await client.receive_json())["error"]["code"] == "unauthorized"


# ---------- giving back, whatever the appliance does ----------
WALLBOX = """
settings: {notify: notify.phone}
rules:
  - id: grid
    type: grid_dimming
    signal: binary_sensor.signal
    groups:
      - {name: Wallbox, power: sensor.wallbox, command: number.wallbox_limit}
"""


async def wallbox(hass, calls, value="11", **attributes):  # noqa: F811
    sets = async_mock_service(hass, "number", "set_value")
    await state(hass, "sensor.wallbox", "11", unit_of_measurement="kW")
    await state(hass, "number.wallbox_limit", value, unit_of_measurement="kW", step=0.5, **attributes)
    return sets, await running(hass, calls, WALLBOX)


async def obey(hass, value):
    await state(hass, "number.wallbox_limit", value, unit_of_measurement="kW", step=0.5)
    await state(hass, "sensor.wallbox", value, unit_of_measurement="kW")


async def test_a_number_the_appliance_rounds_is_not_changed_by_hand(hass: HomeAssistant, calls):  # noqa: F811
    sets, _ = await wallbox(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await obey(hass, "4.0")
    await state(hass, "binary_sensor.signal", "off")
    assert [c.data["value"] for c in sets] == [4.2, 11]


async def test_a_number_unavailable_at_first_is_read_before_it_is_set(hass: HomeAssistant, calls):  # noqa: F811
    sets, manager = await wallbox(hass, calls, "unavailable")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 60)
    assert not sets
    assert [e["result"] for e in manager.journal if e["action"] == "dimmed"] == ["failed"]
    # Told as soon as it answers.
    await state(hass, "number.wallbox_limit", "11", unit_of_measurement="kW", step=0.5)
    assert [c.data["value"] for c in sets] == [4.2]
    await obey(hass, "4.2")
    await state(hass, "binary_sensor.signal", "off")
    assert sets[-1].data["value"] == 11


async def test_a_number_that_does_not_tell_its_value_goes_back_to_its_highest(hass: HomeAssistant, calls):  # noqa: F811
    sets, _ = await wallbox(hass, calls, "unknown", max=16)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "binary_sensor.signal", "off")
    assert [c.data["value"] for c in sets] == [4.2, 16]


async def test_unavailable_at_the_end_a_group_is_given_back_once_it_answers(
    hass: HomeAssistant,
    calls,  # noqa: F811
    freezer,
):
    # Keep the ten-minute window clear of the 04:10 local suggestions job, which also calls save().
    freezer.move_to(dt_util.now().replace(hour=12, minute=0, second=0, microsecond=0))
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "switch.pump_dimming", "unavailable")
    await state(hass, "binary_sensor.signal", "off")
    with patch.object(manager, "save") as save, patch.object(manager, "async_save_now") as save_now:
        await tick(hass, 600)
    assert not save.called
    assert not save_now.called
    assert not calls["switch.turn_off"]
    assert [e["result"] for e in manager.journal if e["action"] == "given_back"] == ["failed"]
    await state(hass, "switch.pump_dimming", "on")
    assert entities(calls["switch.turn_off"]) == ["switch.pump_dimming"]
    assert manager.rules["grid"].held == {}


async def test_cancelled_while_unavailable_it_is_given_back_later(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "switch.pump_dimming", "unavailable")
    await manager.rules["grid"].async_cancel()
    await tick(hass, 30)
    await state(hass, "switch.pump_dimming", "on")
    assert len(calls["switch.turn_off"]) == 1
    assert group(manager)["state"] == "released"


@pytest.mark.parametrize("answers", [True, False])
async def test_an_appliance_that_does_not_answer_holds_no_other(hass: HomeAssistant, calls, freezer, answers):  # noqa: F811
    await state(hass, "sensor.wallbox", "11", unit_of_measurement="kW")
    await state(hass, "sensor.battery", "5000", unit_of_measurement="W")
    await state(hass, "number.wallbox_limit", "11", unit_of_measurement="kW")
    answer = asyncio.Event()

    async def slow(_call):
        await answer.wait()

    hass.services.async_register("number", "set_value", slow)
    manager = await running(hass, calls, NUMBER)
    hass.states.async_set("binary_sensor.signal", "on")
    for _ in range(60):
        await asyncio.sleep(0)
    assert entities(calls["switch.turn_off"]) == ["switch.battery_charge"]
    if answers:
        answer.set()
    else:
        freezer.tick(ANSWER + 1)
    await hass.async_block_till_done()
    results = [e["result"] for e in manager.journal if e["action"] == "dimmed" and "Wallbox" in e["detail"]]
    assert results == ["ok" if answers else "failed"]


# ---------- a proof that says what happened ----------
async def ended(hass, manager):
    await state(hass, "binary_sensor.signal", "off")
    return manager.rules["grid"].attributes()["signals"][0]["status"]


async def test_given_back_before_the_end_is_not_complied(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await manager.rules["grid"].async_cancel()
    await tick(hass, 600)
    assert await ended(hass, manager) == "released"
    assert manager.rules["grid"].attributes()["proof"]["complied"] == 0


async def test_without_a_measure_it_is_not_complied(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, power="3000")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 60)
    await state(hass, "sensor.pump", "unavailable")
    await tick(hass, 600)
    assert await ended(hass, manager) == "unknown"
    # A minute or two missed (a restart) change nothing.
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 600)
    await state(hass, "sensor.pump", "unavailable")
    await tick(hass, 60)
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await tick(hass, 60)
    assert await ended(hass, manager) == "complied"


async def test_a_signal_too_short_to_obey(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 40)
    assert await ended(hass, manager) == "above"


async def test_a_limit_edited_during_a_signal(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls, power="4500")
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 120)
    raw = copy.deepcopy(manager.raw)
    raw["rules"][0]["groups"][0]["limit"] = 4200
    await manager._apply(raw)
    await tick(hass, 180)
    assert len(calls["switch.turn_on"]) >= 1
    await state(hass, "binary_sensor.signal", "off")
    lines = csv.DictReader(io.StringIO(manager.proof.export(dt_util.now().year)))
    seen = [(m["limit_w"], m["within_limit"]) for m in lines if m["phase"] == "during" and m["within_limit"]]
    assert seen[0] == ("4800.0", "yes")
    assert seen[-1] == ("4200.0", "no")


async def test_a_signal_left_open_by_a_sudden_stop(hass: HomeAssistant, calls, hass_storage):  # noqa: F811
    now = dt_util.utcnow().timestamp()
    past = Proof(hass)
    lost = [past.open(rule, "Heat pump", now - 600, 4800, 6000.0) for rule in ("grid", "deleted")]
    for event in lost:
        event["asked"] = now - 600
        past.sample(event, int((now - 600) // 60) * 60, 6000, now)
    hass_storage[STORE_KEY] = {"version": 1, "key": STORE_KEY, "data": {"events": copy.deepcopy(past.events)}}
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "switch.pump_dimming", "on")
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    manager = await start(hass, RULE, calls)
    await tick(hass, 10)
    ours, deleted = manager.proof.events
    # The rule that is gone: closed at its last minute. The other goes on, with the same signal.
    assert deleted["end"] < now
    assert status(deleted) == "unknown"
    assert ours["end"] is None
    assert group(manager)["since"] == pytest.approx(now - 600)
    await state(hass, "binary_sensor.signal", "off")
    assert len(manager.proof.events) == 2
    # What the group had been told is taken back.
    assert entities(calls["switch.turn_off"]) == ["switch.pump_dimming"]


async def test_a_signal_nobody_saw_end(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    manager.proof.open("grid", "Heat pump", dt_util.utcnow().timestamp() - 60, 4800, 1.0)
    await tick(hass, 600)
    event = manager.proof.events[0]
    assert event["ended_by"] == "interrupted"
    assert len(event["watts"]) <= 2


# ---------- notifications ----------
async def test_the_end_of_a_signal_stays_notified(hass: HomeAssistant, calls):  # noqa: F811
    await running(hass, calls, RULE.replace("    groups:", "    notify_signals: true\n    groups:"))
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    await state(hass, "binary_sensor.signal", "off")
    assert [c.data["message"] for c in calls["notify.phone"]] == [
        "Heat pump: the grid operator asks for less (6000 W now)",
        "Heat pump: back to normal",
    ]


async def test_each_late_group_has_its_notification(hass: HomeAssistant, calls):  # noqa: F811
    text = RULE + "      - {name: Wallbox, signal: binary_sensor.signal, power: sensor.wb, command: switch.wb}\n"
    await state(hass, "sensor.wb", "9000", unit_of_measurement="W")
    await state(hass, "switch.wb", "off")
    manager = await running(hass, calls, text)
    await state(hass, "binary_sensor.signal", "on")
    await tick(hass, 70)
    tags = [c.data["data"]["tag"] for c in calls["notify.phone"]]
    assert sorted(tags) == ["house_rules_grid_heat_pump", "house_rules_grid_wallbox"]
    calls["notify.phone"].clear()
    # One obeys: only its own goes.
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    assert [(c.data["message"], c.data["data"]["tag"]) for c in calls["notify.phone"]] == [
        ("clear_notification", "house_rules_grid_heat_pump")
    ]
    assert manager.rules["grid"].current_state() == "alert"


async def test_during_a_signal_the_panel_is_drawn_twice_a_minute_at_most(hass: HomeAssistant, calls):  # noqa: F811
    manager = await running(hass, calls)
    await state(hass, "binary_sensor.signal", "on")
    await state(hass, "sensor.pump", "3000", unit_of_measurement="W")
    with patch.object(manager, "update") as update:
        for i in range(120):
            await state(hass, "sensor.pump", str(3000 + 100 * (i % 2)), unit_of_measurement="W")
            await tick(hass, 5)
        moving = update.call_count
        update.reset_mock()
        await tick(hass, 600)
    assert 9 <= moving <= 21
    # Nothing moves: once a minute, for how long the signal lasts.
    assert 9 <= update.call_count <= 11


def test_what_the_schema_refuses():
    one = {"name": "A", "power": "sensor.a", "command": "switch.a"}
    base = {"id": "a", "type": "grid_dimming"}
    for groups in ([], [one], [{**one, "signal": "binary_sensor.s", "command": "light.a"}]):
        with pytest.raises(vol.Invalid):
            validate_rule({**base, "groups": groups})
    with pytest.raises(vol.Invalid):
        validate_rule({**base, "signal": "binary_sensor.s", "groups": [one, one]})
    assert validate_rule({**base, "signal": "binary_sensor.s", "groups": [one]})["groups"][0]["limit"] == 4200
