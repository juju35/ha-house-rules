"""Leaks, timers that fail, the margin, the updates sent to the browsers, who may pause a rule by voice."""

from __future__ import annotations

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import intent
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component

from custom_components.house_rules.const import SIGNAL_UPDATE

from .test_new_rules import _freeze, calls, entities, start, tick  # noqa: F401 - the fixtures

SENSOR, PLUG = "binary_sensor.leak", "switch.washer"
LEAK = f"""
rules:
  - {{id: leak, type: leak_guard, sensors: [{SENSOR}, binary_sensor.other], cut: [{PLUG}]%s}}
"""


def actions(manager) -> list[str]:
    return [e["action"] for e in manager.journal]


async def leak(hass: HomeAssistant, calls, more: str = ""):  # noqa: F811
    hass.states.async_set(SENSOR, "off")
    hass.states.async_set(PLUG, "on")
    return await start(hass, LEAK % more, calls)


async def wet(hass: HomeAssistant, state: str = "on") -> None:
    hass.states.async_set(SENSOR, state)
    await hass.async_block_till_done()


async def test_a_sensor_lost_while_wet_is_still_wet(hass: HomeAssistant, calls):  # noqa: F811
    manager = await leak(hass, calls)
    await wet(hass)
    await wet(hass, "unavailable")
    await tick(hass, 60, 15)
    assert manager.rules["leak"].current_state() == "alert" and manager.is_blocked(PLUG)
    await wet(hass, "off")
    assert manager.rules["leak"].current_state() == "armed" and not manager.is_blocked(PLUG)
    assert actions(manager) == ["leak", "dry"]
    # Lost while dry: no leak.
    await wet(hass, "unavailable")
    assert manager.rules["leak"].current_state() == "armed"


async def test_a_second_sensor_joins_the_leak(hass: HomeAssistant, calls):  # noqa: F811
    manager = await leak(hass, calls)
    await wet(hass)
    hass.states.async_set("binary_sensor.other", "on")
    await wet(hass, "off")
    assert manager.rules["leak"].current_state() == "alert"
    assert manager.rules["leak"].detail == "binary_sensor.other"
    assert actions(manager) == ["leak"]


async def test_leak_guard_off_or_paused_does_nothing(hass: HomeAssistant, calls):  # noqa: F811
    manager = await leak(hass, calls, ", enabled: false")
    await wet(hass)
    await tick(hass, 60, 15)
    assert not calls["homeassistant.turn_off"] and not manager.is_blocked(PLUG)
    assert actions(manager) == ["skipped"]


async def test_leak_guard_acts_once_its_pause_is_over(hass: HomeAssistant, calls):  # noqa: F811
    manager = await leak(hass, calls)
    manager.rules["leak"].snooze(300)
    await wet(hass)
    await tick(hass, 60, 15)
    assert not calls["homeassistant.turn_off"]
    assert actions(manager).count("skipped") == 1
    await tick(hass, 300, 15)
    assert entities(calls["homeassistant.turn_off"]) == [PLUG]
    assert manager.rules["leak"].current_state() == "alert"


async def test_an_appliance_not_cut_is_tried_again(hass: HomeAssistant, calls):  # noqa: F811
    manager = await leak(hass, calls)
    tries, broken = [], True

    async def turn_off(call):
        tries.append(call.data["entity_id"])
        if broken:
            raise HomeAssistantError("offline")

    hass.services.async_register("homeassistant", "turn_off", turn_off)
    await wet(hass)
    assert actions(manager) == ["leak", "cut_failed"]
    assert manager.journal[0]["detail"].endswith("0 cut")
    await tick(hass, 45, 15)
    assert len(tries) >= 3 and actions(manager) == ["leak", "cut_failed"]
    assert manager.rules["leak"].attributes()["not_cut"] == [PLUG]
    broken = False
    # Back, but out of reach: the call goes through and does nothing.
    hass.states.async_set(PLUG, "unavailable")
    await tick(hass, 15, 15)
    assert actions(manager)[-1] == "cut_failed"
    hass.states.async_set(PLUG, "on")
    await tick(hass, 30, 15)
    assert actions(manager) == ["leak", "cut_failed", "cut"]
    assert manager.rules["leak"].attributes()["not_cut"] == []


IRON = """
rooms: {Hall: {light: light.hall, presence: binary_sensor.hall}}
rules:
  - {id: hall, type: presence_light, room: Hall}
  - {id: iron, type: auto_off, entity_id: [switch.iron], duration: 60}
"""


async def test_a_plug_that_does_not_go_off_does_not_fill_the_journal(hass: HomeAssistant, calls):  # noqa: F811
    hass.states.async_set("switch.iron", "off")
    manager = await start(hass, IRON, calls)
    tries = []

    async def turn_off(call):
        tries.append(call)
        raise HomeAssistantError("offline")

    hass.services.async_register("switch", "turn_off", turn_off)
    hass.states.async_set("switch.iron", "on")
    await tick(hass, 1800, 15)
    assert 4 <= len(tries) <= 7
    assert [(e["action"], e["result"]) for e in manager.journal] == [("turned_off", "failed")]
    # Off then on: a new timer, and a new journal entry if it fails again.
    hass.states.async_set("switch.iron", "off")
    await hass.async_block_till_done()
    hass.states.async_set("switch.iron", "on")
    await tick(hass, 90, 15)
    assert len(manager.journal) == 2


async def test_extend_timer_with_a_presence_light(hass: HomeAssistant, calls):  # noqa: F811
    hass.states.async_set("switch.iron", "off")
    manager = await start(hass, IRON, calls)
    hass.states.async_set("switch.iron", "on")
    await hass.async_block_till_done()
    ends = manager.timers()[0]["ends"]
    data = {"entity_id": ["switch.iron", "light.hall"], "minutes": 15}
    await hass.services.async_call("house_rules", "extend_timer", data, blocking=True)
    assert manager.timers()[0]["ends"] == ends + 900


SHED = """
rules:
  - {id: shed, type: load_shedding, power_entity: sensor.house, max_power: 9000, loads: [switch.heater]}
"""


async def test_the_margin_follows_the_meter(hass: HomeAssistant, calls):  # noqa: F811
    hass.states.async_set("sensor.house", "4000")
    hass.states.async_set("switch.heater", "on")
    await start(hass, SHED, calls)
    margin = next(s.entity_id for s in hass.states.async_all("sensor") if "margin" in s.entity_id)
    hass.states.async_set("sensor.house", "8500")
    await tick(hass, 20)
    assert float(hass.states.get(margin).state) == 500


async def test_changes_made_together_are_told_once(hass: HomeAssistant, calls):  # noqa: F811
    manager = await start(hass, SHED, calls)
    await hass.async_block_till_done()
    told = []
    async_dispatcher_connect(hass, SIGNAL_UPDATE, lambda: told.append(1))
    for _ in range(5):
        manager.update()
    await hass.async_block_till_done()
    assert len(told) == 1


async def test_only_what_changed_is_sent_to_the_browsers(hass: HomeAssistant, calls, hass_ws_client):  # noqa: F811
    assert await async_setup_component(hass, "websocket_api", {})
    manager = await start(hass, SHED, calls)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "house_rules/subscribe"})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["event"]["rules"][0]["id"] == "shed"
    for _ in range(3):
        manager.update()
        await hass.async_block_till_done()
    manager.rules["shed"].snooze(600)
    await hass.async_block_till_done()
    # The next message is the pause: nothing was sent for the updates that changed nothing.
    assert (await client.receive_json())["event"]["rules"][0]["state"] == "snoozed"


async def test_who_may_pause_a_rule_by_voice(hass: HomeAssistant, calls, hass_admin_user, hass_read_only_user):  # noqa: F811
    manager = await start(hass, SHED, calls)
    assert await async_setup_component(hass, "intent", {})
    await hass.async_block_till_done()

    async def ask(kind: str, user_id: str | None) -> str:
        slots = {"name": {"value": "shed"}}
        response = await intent.async_handle(hass, "test", kind, slots, context=Context(user_id=user_id), language="en")
        return response.speech["plain"]["speech"]

    rule = manager.rules["shed"]
    assert "administrator" in await ask("HouseRulesPause", hass_read_only_user.id)
    assert rule.snoozed_until is None
    assert "administrator" not in await ask("HouseRulesWhy", hass_read_only_user.id)
    assert "paused until" in await ask("HouseRulesPause", hass_admin_user.id)
    assert "administrator" in await ask("HouseRulesResume", hass_read_only_user.id)
    assert rule.snoozed_until is not None
    # A voice satellite has no user.
    assert "back on" in await ask("HouseRulesResume", None)
