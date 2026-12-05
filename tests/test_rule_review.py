"""Regressions of the rule review: load shedding retries, dry run, presence_sim restart, notification buttons."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from .test_new_rules import SHEDDING, _freeze, calls, entities, start, tick  # noqa: F401 - fixtures

W = {"unit_of_measurement": "W"}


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
