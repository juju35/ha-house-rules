"""The rule types, end to end on a test Home Assistant."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.house_rules.const import DOMAIN
from custom_components.house_rules.schema import SLOT

SERVICES = [
    ("switch", "turn_on"),
    ("switch", "turn_off"),
    ("homeassistant", "turn_on"),
    ("homeassistant", "turn_off"),
    ("homeassistant", "toggle"),
    ("scene", "turn_on"),
    ("light", "turn_on"),
    ("light", "turn_off"),
    ("lock", "lock"),
    ("vacuum", "return_to_base"),
    ("notify", "phone"),
    ("alarm_control_panel", "alarm_disarm"),
    ("cover", "open_cover"),
    ("cover", "close_cover"),
    ("cover", "set_cover_position"),
]


@pytest.fixture
def calls(hass: HomeAssistant) -> dict[str, list]:
    """Filled by setup(): the services are mocked once the integration's platforms (switch...) are loaded."""
    hass.data["test_calls"] = out = {}
    return out


async def setup(hass: HomeAssistant, yaml_text: str | None) -> Any:
    if yaml_text is not None:
        Path(hass.config.path("house_rules.yaml")).write_text(yaml_text, encoding="utf-8")
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    if (calls := hass.data.get("test_calls")) is not None:
        for domain, service in SERVICES:
            calls[f"{domain}.{service}"] = async_mock_service(hass, domain, service)
    return entry.runtime_data


def later(hass: HomeAssistant, seconds: float) -> None:
    """Move the clock on (frozen in every test) and run what was due."""
    FROZEN["freezer"].tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())


FROZEN: dict[str, Any] = {}


@pytest.fixture(autouse=True)
def _freeze(freezer):
    FROZEN["freezer"] = freezer
    yield
    FROZEN.clear()


async def test_storage_mode_without_file(hass: HomeAssistant):
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data
    assert manager.source.mode == "storage"
    await manager.async_save_rule({"id": "box", "type": "keep_on", "entity_id": "switch.box"})
    assert "box" in manager.rules
    assert hass.states.get("sensor.box_state") is not None
    await manager.async_delete_rule("box")
    assert "box" not in manager.rules


async def test_keep_on(hass: HomeAssistant, calls):
    hass.states.async_set("switch.box", "on")
    await setup(hass, "rules:\n  - id: box\n    type: keep_on\n    entity_id: switch.box\n    delay: 5\n")
    hass.states.async_set("switch.box", "off")
    await hass.async_block_till_done()
    later(hass, 6)
    await hass.async_block_till_done()
    assert calls["switch.turn_on"][-1].data["entity_id"] == "switch.box"


async def test_keep_on_gives_up(hass: HomeAssistant, calls):
    hass.states.async_set("switch.box", "on")
    manager = await setup(
        hass, "rules:\n  - id: box\n    type: keep_on\n    entity_id: switch.box\n    delay: 1\n    max_attempts: 2\n"
    )
    for _ in range(3):
        hass.states.async_set("switch.box", "on")
        await hass.async_block_till_done()
        hass.states.async_set("switch.box", "off")
        await hass.async_block_till_done()
        later(hass, 2)
        await hass.async_block_till_done()
    assert len(calls["switch.turn_on"]) == 2
    assert manager.rules["box"].status()["state"] == "failed"


async def give_up(hass: HomeAssistant) -> Any:
    """A keep_on rule with max_attempts 1, given up on switch.box (the mocked turn_on leaves it off)."""
    hass.states.async_set("switch.box", "on")
    manager = await setup(
        hass, "rules:\n  - id: box\n    type: keep_on\n    entity_id: switch.box\n    delay: 1\n    max_attempts: 1\n"
    )
    rule = manager.rules["box"]
    hass.states.async_set("switch.box", "off")
    await hass.async_block_till_done()
    later(hass, 2)  # first attempt
    await hass.async_block_till_done()
    hass.states.async_set("switch.box", "on")
    hass.states.async_set("switch.box", "off")
    await hass.async_block_till_done()
    later(hass, 2)  # attempt limit reached
    await hass.async_block_till_done()
    assert rule.status()["state"] == "failed"
    return rule


async def test_keep_on_failed_clears_once_back_on(hass: HomeAssistant, calls):
    rule = await give_up(hass)
    hass.states.async_set("switch.box", "on")
    await hass.async_block_till_done()
    later(hass, 30)
    await hass.async_block_till_done()
    assert rule.status()["state"] == "failed"  # not on long enough yet
    later(hass, 45)
    await hass.async_block_till_done()
    assert rule.status()["state"] == "armed"
    assert rule.data.get("failed") == []


async def test_keep_on_failed_stays_while_flapping(hass: HomeAssistant, calls):
    rule = await give_up(hass)
    for _ in range(4):
        hass.states.async_set("switch.box", "on")
        await hass.async_block_till_done()
        later(hass, 20)
        await hass.async_block_till_done()
        hass.states.async_set("switch.box", "off")
        await hass.async_block_till_done()
        later(hass, 20)
        await hass.async_block_till_done()
    assert rule.status()["state"] == "failed"
    assert not any(e["action"] == "recovered" for e in rule.manager.journal)


async def test_keep_on_failed_clears_on_tick(hass: HomeAssistant, calls):
    """Restored on after a restart (no state change seen): a later tick clears the failure."""
    hass.states.async_set("switch.box", "on")
    manager = await setup(hass, "rules:\n  - id: box\n    type: keep_on\n    entity_id: switch.box\n")
    rule = manager.rules["box"]
    rule.data["failed"] = ["switch.box"]
    later(hass, 120)
    await hass.async_block_till_done()
    assert rule.status()["state"] == "armed"


async def test_keep_on_failed_long_delay_recovers_after_a_minute(hass: HomeAssistant, calls):
    """The minute on does not wait for a long `delay`."""
    hass.states.async_set("switch.box", "on")
    manager = await setup(hass, "rules:\n  - id: box\n    type: keep_on\n    entity_id: switch.box\n    delay: 3600\n")
    rule = manager.rules["box"]
    rule.data["failed"] = ["switch.box"]
    later(hass, 75)
    await hass.async_block_till_done()
    assert rule.status()["state"] == "armed"


async def test_keep_on_repair_names_the_failed_entities(hass: HomeAssistant, calls):
    hass.states.async_set("switch.a", "on", {"friendly_name": "Plug A"})
    hass.states.async_set("switch.b", "on", {"friendly_name": "Plug B"})
    manager = await setup(
        hass,
        "rules:\n  - id: box\n    type: keep_on\n    entity_id: [switch.a, switch.b]\n"
        "    delay: 1\n    max_attempts: 1\n",
    )
    rule = manager.rules["box"]
    issues = ir.async_get(hass)
    for entity in ("switch.a", "switch.b"):
        for _ in range(2):
            hass.states.async_set(entity, "on", hass.states.get(entity).attributes)
            hass.states.async_set(entity, "off", hass.states.get(entity).attributes)
            await hass.async_block_till_done()
            later(hass, 2)
            await hass.async_block_till_done()
    issue = issues.async_get_issue(DOMAIN, "keep_on_failed_box")
    assert issue.translation_placeholders["entity"] == "Plug A, Plug B"
    hass.states.async_set("switch.a", "on", {"friendly_name": "Plug A"})
    await hass.async_block_till_done()
    later(hass, 75)
    await hass.async_block_till_done()
    assert rule.data["failed"] == ["switch.b"]
    issue = issues.async_get_issue(DOMAIN, "keep_on_failed_box")
    assert issue.translation_placeholders["entity"] == "Plug B"
    hass.states.async_set("switch.b", "on", {"friendly_name": "Plug B"})
    await hass.async_block_till_done()
    later(hass, 75)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, "keep_on_failed_box") is None


async def test_auto_off_timer(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "off")
    manager = await setup(
        hass, "rules:\n  - id: kettle\n    type: auto_off\n    entity_id: switch.kettle\n    duration: 60\n"
    )
    hass.states.async_set("switch.kettle", "on")
    await hass.async_block_till_done()
    assert manager.timers()[0]["entity_id"] == "switch.kettle"
    manager.rules["kettle"].extend("switch.kettle", 1)
    later(hass, 75)
    await hass.async_block_till_done()
    assert not calls["switch.turn_off"]
    later(hass, 60)
    await hass.async_block_till_done()
    assert calls["switch.turn_off"][-1].data["entity_id"] == "switch.kettle"


async def test_vacuum_follow_keeps_lights_that_were_on(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.room", "Hall")
    hass.states.async_set("light.kitchen", "off")
    hass.states.async_set("light.living", "on")
    manager = await setup(
        hass,
        """
rooms:
  Kitchen: {light: light.kitchen}
  Dining: {light: light.kitchen}
  Living: {light: light.living}
rules:
  - id: follow
    type: vacuum_follow
    vacuum: vacuum.robot
    room_sensor: sensor.room
""",
    )
    hass.states.async_set("sensor.room", "Kitchen")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data["entity_id"] == "light.kitchen"
    hass.states.async_set("light.kitchen", "on")
    hass.states.async_set("sensor.room", "Dining")  # same light: nothing changes
    await hass.async_block_till_done()
    assert not calls["light.turn_off"]
    hass.states.async_set("sensor.room", "Living")  # already on: not ours
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.kitchen"
    hass.states.async_set("vacuum.robot", "docked")
    await hass.async_block_till_done()
    assert all(c.data["entity_id"] != "light.living" for c in calls["light.turn_off"])
    assert manager.rules["follow"].lit == []


async def test_presence_and_vacuum_share_a_light(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.hall_presence", "off")
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.room", "Kitchen")
    hass.states.async_set("light.hall", "off")
    await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.hall_presence}
rules:
  - id: hall
    type: presence_light
    room: Hall
    off_delay: 10
  - id: follow
    type: vacuum_follow
    vacuum: vacuum.robot
    room_sensor: sensor.room
""",
    )
    hass.states.async_set("binary_sensor.hall_presence", "on")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data["entity_id"] == "light.hall"
    hass.states.async_set("light.hall", "on")
    hass.states.async_set("sensor.room", "Hall")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.hall_presence", "off")
    await hass.async_block_till_done()
    later(hass, 11)
    await hass.async_block_till_done()
    # The robot still wants the light: presence alone can't turn it off.
    assert not calls["light.turn_off"]
    hass.states.async_set("vacuum.robot", "docked")
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.hall"


async def test_lock_guard(hass: HomeAssistant, calls):
    hass.states.async_set("lock.door", "unlocked")
    hass.states.async_set("binary_sensor.door", "on")
    await setup(
        hass,
        "rules:\n  - id: lock\n    type: lock_guard\n    lock: lock.door\n    door: binary_sensor.door\n"
        "    lock_after: 30\n",
    )
    hass.states.async_set("binary_sensor.door", "off")
    await hass.async_block_till_done()
    later(hass, 31)
    await hass.async_block_till_done()
    assert calls["lock.lock"][-1].data["entity_id"] == "lock.door"


async def test_leak_blocks_resume(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.leak", "off")
    hass.states.async_set("sensor.progress", "50")
    hass.states.async_set("switch.dishwasher", "on")
    manager = await setup(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - id: leak
    type: leak_guard
    sensors: binary_sensor.leak
    cut: switch.dishwasher
  - id: dishwasher
    type: appliance_resume
    switch: switch.dishwasher
    progress: sensor.progress
    delay: 1
""",
    )
    hass.states.async_set("binary_sensor.leak", "on")
    await hass.async_block_till_done()
    assert calls["homeassistant.turn_off"][-1].data["entity_id"] == "switch.dishwasher"
    assert manager.rules["leak"].status()["state"] == "alert"
    await hass.async_block_till_done()  # The entities are told once the changes are made.
    assert hass.states.get("sensor.house_rules_active_alerts").state == "1"
    hass.states.async_set("sensor.progress", "unavailable")
    await hass.async_block_till_done()
    later(hass, 2)
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_on"]
    await manager.rules["leak"].async_stop()


async def test_resume_after_power_cut(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.progress", "40")
    hass.states.async_set("switch.dishwasher", "on")
    await setup(
        hass,
        "rules:\n  - id: dw\n    type: appliance_resume\n    switch: switch.dishwasher\n    progress: sensor.progress\n"
        "    delay: 1\n",
    )
    hass.states.async_set("sensor.progress", "62")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.progress", "unavailable")
    await hass.async_block_till_done()
    later(hass, 2)
    await hass.async_block_till_done()
    assert calls["homeassistant.turn_on"][-1].data["entity_id"] == "switch.dishwasher"


async def test_yaml_change_reloads_only_changed_rules(hass: HomeAssistant, calls):
    manager = await setup(
        hass,
        "rules:\n  - id: a\n    type: keep_on\n    entity_id: switch.a\n"
        "  - id: b\n    type: keep_on\n    entity_id: switch.b\n",
    )
    rule_a = manager.rules["a"]
    path = Path(hass.config.path("house_rules.yaml"))
    path.write_text(path.read_text(encoding="utf-8").replace("switch.b", "switch.c"), encoding="utf-8")
    changed = await manager.async_reload()
    assert changed == ["b"]
    assert manager.rules["a"] is rule_a


async def test_invalid_yaml_keeps_last_config(hass: HomeAssistant):
    manager = await setup(hass, "rules:\n  - id: a\n    type: keep_on\n    entity_id: switch.a\n")
    Path(hass.config.path("house_rules.yaml")).write_text("rules:\n  - id: a\n   bad\n", encoding="utf-8")
    await manager.async_reload()
    assert "a" in manager.rules
    assert manager.source.error is not None
    assert not manager.source.editable()


async def test_quiet_hours_mute_the_flash(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.panel", "off")
    manager = await setup(
        hass,
        """
settings:
  quiet_hours: {start: "00:00", end: "23:59:59"}
rules:
  - id: panel
    type: sensor_flash
    trigger: {entity_id: binary_sensor.panel, to: "on"}
    lights: light.hall
    respect: [quiet_hours]
""",
    )
    hass.states.async_set("binary_sensor.panel", "on")
    await hass.async_block_till_done()
    later(hass, 1)
    await hass.async_block_till_done()
    rule = manager.rules["panel"]
    assert rule.status()["state"] == "alert"
    # Running (it starts flashing once the quiet hours end) but not a single light call meanwhile.
    assert rule.flasher.running
    assert not calls["light.turn_on"]
    hass.states.async_set("binary_sensor.panel", "off")
    await hass.async_block_till_done()
    assert rule.status()["state"] == "armed"
    assert not rule.flasher.running


async def test_resume_ignores_manual_switch_off(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.progress", "40")
    hass.states.async_set("switch.dishwasher", "on")
    await setup(
        hass,
        "rules:\n  - id: dw\n    type: appliance_resume\n    switch: switch.dishwasher\n    progress: sensor.progress\n"
        "    delay: 1\n",
    )
    hass.states.async_set("switch.dishwasher", "off")  # cancelled by hand, the progress stays readable
    await hass.async_block_till_done()
    later(hass, 2)
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_on"]


async def test_notifications_tagged_per_rule(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.power_a", "0")
    hass.states.async_set("sensor.power_b", "0")
    manager = await setup(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - {id: washer, type: cycle_done, power_entity: sensor.power_a, done_for: 5}
  - {id: dryer, type: cycle_done, power_entity: sensor.power_b, done_for: 5}
""",
    )
    await manager.rules["washer"].async_test()
    await manager.rules["dryer"].async_test()
    await hass.async_block_till_done()
    tags = [c.data["data"]["tag"] for c in calls["notify.phone"]]
    assert tags == ["house_rules_washer", "house_rules_dryer"]


async def test_cycle_done_by_power_and_after_restart(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.power", "0")
    manager = await setup(
        hass,
        "settings: {notify: notify.phone}\nrules:\n  - {id: washer, type: cycle_done, power_entity: sensor.power, "
        "done_for: 60, message: Done}\n",
    )
    hass.states.async_set("sensor.power", "500")
    await hass.async_block_till_done()
    assert manager.rules["washer"].phase == "running"
    hass.states.async_set("sensor.power", "1")
    await hass.async_block_till_done()
    # Restart while the power is already low: the wait starts again.
    await manager.async_reload()
    await manager.rules["washer"].async_stop()
    await manager.rules["washer"].async_start()
    later(hass, 61)
    await hass.async_block_till_done()
    assert manager.rules["washer"].phase == "idle"
    assert calls["notify.phone"][-1].data["message"] == "Done"


async def test_auto_off_forgets_entities_that_left_the_rule(hass: HomeAssistant, calls):
    hass.states.async_set("switch.kettle", "on")
    manager = await setup(
        hass, "rules:\n  - id: kettle\n    type: auto_off\n    entity_id: switch.kettle\n    duration: 600\n"
    )
    rule = manager.rules["kettle"]
    later(hass, 16)  # the tick picks up the kettle, already on
    await hass.async_block_till_done()
    rule.data["timers"]["switch.gone"] = 0
    hass.states.async_set("switch.gone", "on")
    assert [t["entity_id"] for t in rule.timers()] == ["switch.kettle"]
    assert "switch.gone" not in rule.data["timers"]


async def test_vacuum_guard(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.room", "Hall")
    hass.states.async_set("binary_sensor.kitchen_window", "on")
    hass.states.async_set("climate.ac", "off")
    await setup(
        hass,
        """
rooms:
  Kitchen: {opening: binary_sensor.kitchen_window, climate: climate.ac}
rules:
  - {id: guard, type: vacuum_guard, vacuum: vacuum.robot, room_sensor: sensor.room}
""",
    )
    hass.states.async_set("climate.ac", "cool")
    hass.states.async_set("sensor.room", "Kitchen")
    await hass.async_block_till_done()
    assert not calls["vacuum.return_to_base"]  # the air conditioner runs
    hass.states.async_set("climate.ac", "off")
    hass.states.async_set("binary_sensor.kitchen_window", "off")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.kitchen_window", "on")
    await hass.async_block_till_done()
    assert calls["vacuum.return_to_base"][-1].data["entity_id"] == "vacuum.robot"


async def test_chime_window_and_volume(hass: HomeAssistant, calls):
    play = async_mock_service(hass, "media_player", "play_media")
    volume = async_mock_service(hass, "media_player", "volume_set")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.speaker", "idle", {"volume_level": 0.2})
    await setup(
        hass,
        """
rules:
  - id: chime
    type: sensor_chime
    trigger: {entity_id: binary_sensor.door}
    media_player: media_player.speaker
    media: media-source://chime.mp3
    volume: 0.4
    duration: 5
""",
    )
    hass.states.async_set("binary_sensor.door", "unavailable")
    hass.states.async_set("binary_sensor.door", "on")  # back online: not from off, no ring
    await hass.async_block_till_done()
    assert not play
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    assert play[-1].data["media_content_id"] == "media-source://chime.mp3"
    later(hass, 6)
    await hass.async_block_till_done()
    assert [c.data["volume_level"] for c in volume] == [0.4, 0.2]


async def test_flash_colour_only_on_colour_lights(hass: HomeAssistant, calls):
    from custom_components.house_rules.rules.alerts import Flasher

    hass.states.async_set("light.rgb", "off", {"supported_color_modes": ["hs"]})
    hass.states.async_set("light.white", "off", {"supported_color_modes": ["brightness"]})
    manager = await setup(hass, "rules: []\n")
    rule = type("R", (), {"state": lambda self, e: hass.states.get(e), "manager": manager})()
    assert Flasher(rule, ["light.rgb", "light.white"], [255, 0, 0], "1hz", True).split() == (
        ["light.rgb"],
        ["light.white"],
    )


async def test_presence_light_when_it_gets_dark(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "on")
    hass.states.async_set("sensor.lux", "200")
    hass.states.async_set("light.hall", "off")
    await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.presence, illuminance: sensor.lux}
rules:
  - {id: hall, type: presence_light, room: Hall, dark_below: 30}
""",
    )
    hass.states.async_set("sensor.lux", "10")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data["entity_id"] == "light.hall"


async def test_vacuum_moves_one_at_a_time(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.room", "Hall")
    for light in ("light.a", "light.b", "light.c"):
        hass.states.async_set(light, "off")
    manager = await setup(
        hass,
        """
rooms:
  A: {light: light.a}
  B: {light: light.b}
  C: {light: light.c}
rules:
  - {id: follow, type: vacuum_follow, vacuum: vacuum.robot, room_sensor: sensor.room}
""",
    )
    for room in ("A", "B", "C"):
        hass.states.async_set("sensor.room", room)
    await hass.async_block_till_done()
    assert manager.rules["follow"].lit == ["light.c"]
    assert manager.arbiter.holders("light.a") == set()


def _window(minutes_before: int, minutes_after: int) -> tuple[str, str]:
    now = dt_util.now()
    return (
        (now - timedelta(minutes=minutes_before)).strftime("%H:%M"),
        (now + timedelta(minutes=minutes_after)).strftime("%H:%M"),
    )


async def test_presence_light_sensors_and_on_after(hass: HomeAssistant, calls):
    for sensor in ("binary_sensor.motion", "binary_sensor.occupancy"):
        hass.states.async_set(sensor, "off")
    hass.states.async_set("light.hall", "off")
    await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall}
rules:
  - id: hall
    type: presence_light
    room: Hall
    sensors: [binary_sensor.motion, binary_sensor.occupancy]
    on_after: 5
    transition: 2
""",
    )
    # Someone passing by: gone before 5 s, nothing turns on.
    hass.states.async_set("binary_sensor.motion", "on")
    await hass.async_block_till_done()
    later(hass, 2)
    hass.states.async_set("binary_sensor.motion", "off")
    await hass.async_block_till_done()
    later(hass, 10)
    await hass.async_block_till_done()
    assert not calls["light.turn_on"]
    # The second sensor sees someone who stays.
    hass.states.async_set("binary_sensor.occupancy", "on")
    await hass.async_block_till_done()
    later(hass, 6)
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data == {"entity_id": "light.hall", "transition": 2.0}


@pytest.mark.parametrize(
    ("fades", "fade_on", "fade_off"),
    [
        ("transition: 1, transition_off: 10", {"transition": 1.0}, {"transition": 10.0}),
        ("transition: 2", {"transition": 2.0}, {"transition": 2.0}),
        ("transition: 2, transition_off: 0", {"transition": 2.0}, {"transition": 0.0}),
        ("transition_off: 10", {}, {"transition": 10.0}),
    ],
)
async def test_presence_light_transition_off(hass: HomeAssistant, calls, fades, fade_on, fade_off):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.hall", "off")
    await setup(
        hass,
        f"""
rooms:
  Hall: {{light: light.hall, presence: binary_sensor.presence}}
rules:
  - {{id: hall, type: presence_light, room: Hall, off_delay: 30, {fades}}}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data == {"entity_id": "light.hall", **fade_on}
    hass.states.async_set("light.hall", "on")
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    later(hass, 31)
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data == {"entity_id": "light.hall", **fade_off}


async def test_presence_light_slots(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    for light in ("light.lamp", "light.ceiling"):
        hass.states.async_set(light, "off")
    start, end = _window(60, 60)
    manager = await setup(
        hass,
        f"""
rooms:
  Hall: {{lights: [light.lamp, light.ceiling], presence: binary_sensor.presence}}
rules:
  - id: hall
    type: presence_light
    room: Hall
    off_delay: 30
    slots:
      - {{start: "{start}", end: "{end}", lights: [light.ceiling], off: true}}
      - {{start: "{start}", end: "{end}", lights: [light.lamp], brightness: 20, color: [0, 0, 255], off_delay: 300}}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert [c.data for c in calls["light.turn_on"]] == [
        {"entity_id": "light.lamp", "brightness_pct": 20, "rgb_color": [0, 0, 255]}
    ]
    hass.states.async_set("light.lamp", "on")
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    later(hass, 60)
    await hass.async_block_till_done()
    assert not calls["light.turn_off"], "the slot's delay (5 min), not the rule's (30 s)"
    later(hass, 300)
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.lamp"
    assert not manager.rules["hall"].lit


async def test_presence_light_slot_days(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.hall", "off")
    start, end = _window(60, 60)
    other_days = [
        d for i, d in enumerate(("mon", "tue", "wed", "thu", "fri", "sat", "sun")) if i != dt_util.now().weekday()
    ]
    await setup(
        hass,
        f"""
rooms:
  Hall: {{light: light.hall, presence: binary_sensor.presence}}
rules:
  - id: hall
    type: presence_light
    room: Hall
    slots:
      - {{start: "{start}", end: "{end}", days: {other_days}, off: true}}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data["entity_id"] == "light.hall", "the slot is for the other days"


async def test_presence_light_off_by_hand_stays_off(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("sensor.lux", "5")
    hass.states.async_set("light.hall", "off")
    manager = await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.presence, illuminance: sensor.lux}
rules:
  - {id: hall, type: presence_light, room: Hall, dark_below: 30, off_delay: 10}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert len(calls["light.turn_on"]) == 1
    hass.states.async_set("light.hall", "on")
    await hass.async_block_till_done()
    # Turned off by hand (a context that isn't ours): not turned back on while someone is there.
    hass.states.async_set("light.hall", "off")
    await hass.async_block_till_done()
    rule = manager.rules["hall"]
    assert rule.by_hand == {"light.hall"} and not rule.lit
    hass.states.async_set("sensor.lux", "4")
    await hass.async_block_till_done()
    assert len(calls["light.turn_on"]) == 1
    # Once the room is empty, the next presence turns it on again.
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert len(calls["light.turn_on"]) == 2


async def test_presence_light_lit_room_countdown(hass: HomeAssistant, calls):
    """The Activity tab's presence tile: someone there, then the countdown, +15 min and Turn off."""
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.hall", "off")
    manager = await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.presence}
rules:
  - {id: hall, type: presence_light, room: Hall, off_delay: 60}
""",
    )
    rule = manager.rules["hall"]
    assert manager.presence() == []
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    hass.states.async_set("light.hall", "on", context=calls["light.turn_on"][-1].context)
    await hass.async_block_till_done()
    [room] = manager.snapshot()["presence"]
    assert room["room"] == "Hall" and room["present"] and room["ends"] is None
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    [room] = manager.presence()
    assert not room["present"] and room["total"] == 60
    assert room["ends"] == pytest.approx(dt_util.utcnow().timestamp() + 60)
    rule.extend(15)
    assert manager.presence()[0]["total"] == 60 + 15 * 60
    later(hass, 61)
    await hass.async_block_till_done()
    assert rule.lit, "extended: still on after the off delay"
    await rule.async_turn_off()
    await hass.async_block_till_done()
    assert not rule.lit and manager.presence() == []
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.hall"


async def test_presence_light_takes_over_a_light_on_by_hand(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.lamp", "on")
    hass.states.async_set("light.ceiling", "off")
    manager = await setup(
        hass,
        """
rooms:
  Hall: {lights: [light.lamp, light.ceiling], presence: [binary_sensor.presence]}
rules:
  - {id: hall, type: presence_light, room: Hall}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert not calls["light.turn_on"], "the lamp is on by hand: the ceiling light stays off"
    rule = manager.rules["hall"]
    assert rule.claimed == {"light.lamp"}, "the lamp is taken over as it is"
    # The room empty, the lamp goes off after the delay like a light the rule turned on.
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    later(hass, 121)
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.lamp"
    assert not rule.lit


async def test_presence_light_takes_over_a_light_turned_on_while_there(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("sensor.lux", "500")
    hass.states.async_set("light.hall", "off")
    manager = await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.presence, illuminance: sensor.lux}
rules:
  - {id: hall, type: presence_light, room: Hall, dark_below: 30}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert not calls["light.turn_on"], "bright: the rule turns nothing on"
    hass.states.async_set("light.hall", "on")  # by hand, someone there
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    assert manager.rules["hall"].claimed == {"light.hall"}, "taken over when the room empties"
    later(hass, 31)
    await hass.async_block_till_done()
    assert calls["light.turn_off"][-1].data["entity_id"] == "light.hall"


async def test_presence_light_leaves_a_shared_light_to_its_room(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.hall", "off")
    hass.states.async_set("light.corridor", "on")
    manager = await setup(
        hass,
        """
rooms:
  Hall: {light: light.hall, presence: binary_sensor.presence}
  Corridor: {light: light.corridor}
rules:
  - {id: hall, type: presence_light, room: Hall, lights: [light.hall, light.corridor]}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert not manager.rules["hall"].claimed, "the corridor light belongs to the corridor"
    hass.states.async_set("binary_sensor.presence", "off")
    await hass.async_block_till_done()
    later(hass, 31)
    await hass.async_block_till_done()
    assert not calls["light.turn_off"]


async def test_presence_light_not_during_naps(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    for light in ("light.hallway", "light.night"):
        hass.states.async_set(light, "off")
    start, end = _window(30, 30)
    manager = await setup(
        hass,
        f"""
rooms:
  Bedroom:
    naps: [{{start: "{start}", end: "{end}"}}]
  Hallway: {{lights: [light.hallway, light.night], presence: binary_sensor.presence}}
rules:
  - {{id: hallway, type: presence_light, room: Hallway, not_during_naps: [light.hallway]}}
""",
    )
    assert manager.napping() == ["Bedroom"]
    assert manager.conditions()["napping"] == ["Bedroom"]
    # A rule respecting the naps is paused during them.
    assert manager.blocked_by(["nap"]) == "nap"
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in calls["light.turn_on"]] == ["light.night"]


async def test_naps_days(hass: HomeAssistant, calls):
    start, end = _window(30, 30)
    days = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    other = days[(dt_util.now().weekday() + 1) % 7]
    manager = await setup(
        hass,
        f"""
rooms:
  Bedroom:
    naps: [{{start: "{start}", end: "{end}", days: [{other}]}}]
""",
    )
    assert manager.napping() == []


async def test_naps_entity(hass: HomeAssistant, calls):
    # A `schedule` helper (shared with other integrations) or an input_boolean: a nap while it is on.
    hass.states.async_set("schedule.nap_bedroom", "off")
    hass.states.async_set("input_boolean.nap", "off")
    manager = await setup(
        hass,
        """
rooms:
  Bedroom: {naps: [schedule.nap_bedroom, input_boolean.nap]}
""",
    )
    assert manager.napping() == []
    hass.states.async_set("schedule.nap_bedroom", "on")
    assert manager.napping() == ["Bedroom"]
    hass.states.async_set("schedule.nap_bedroom", "off")
    hass.states.async_set("input_boolean.nap", "on")
    assert manager.blocked_by(["nap"]) == "nap"


async def test_presence_light_slot_during_naps(hass: HomeAssistant, calls):
    # A slot that follows the naps of the house (here a `schedule` helper): the entrance at 40 % while it is on.
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.entrance", "off")
    hass.states.async_set("schedule.nap_bedroom", "on")
    await setup(
        hass,
        """
rooms:
  Bedroom: {naps: [schedule.nap_bedroom]}
  Entrance: {lights: [light.entrance], presence: binary_sensor.presence}
rules:
  - id: entrance
    type: presence_light
    room: Entrance
    slots:
      - {during_naps: true, brightness: 40}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data == {"entity_id": "light.entrance", "brightness_pct": 40}


def test_slot_needs_hours_or_naps():
    assert SLOT({"during_naps": True, "brightness": 40})["during_naps"] is True
    with pytest.raises(vol.Invalid):
        SLOT({"brightness": 40})


async def test_presence_light_nap_starts(hass: HomeAssistant, calls):
    # Lit before the nap: a nap that starts turns the lights kept off during the naps off, not the others.
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("schedule.nap_bedroom", "off")
    for light in ("light.hallway", "light.night"):
        hass.states.async_set(light, "off")
    await setup(
        hass,
        """
rooms:
  Bedroom: {naps: [schedule.nap_bedroom]}
  Hallway: {lights: [light.hallway, light.night], presence: binary_sensor.presence}
rules:
  - {id: hallway, type: presence_light, room: Hallway, not_during_naps: [light.hallway]}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    assert sorted(c.data["entity_id"] for c in calls["light.turn_on"]) == ["light.hallway", "light.night"]
    for light in ("light.hallway", "light.night"):
        hass.states.async_set(light, "on")
    hass.states.async_set("schedule.nap_bedroom", "on")
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in calls["light.turn_off"]] == ["light.hallway"]


async def test_room_area_key(hass: HomeAssistant, calls):
    # The Rooms tab writes the room's Home Assistant area: accepted, and nothing else changes.
    manager = await setup(hass, "rooms:\n  Hall: {lights: [light.hall], area: hall}\n")
    assert manager.rooms["Hall"]["area"] == "hall"
    assert not manager.errors


async def test_vacuum_follow_on_dock_runs_after_a_run_only(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "unavailable")
    hass.states.async_set("sensor.room", "Hall")
    await setup(
        hass,
        """
rooms:
  Kitchen: {light: light.kitchen}
rules:
  - id: follow
    type: vacuum_follow
    vacuum: vacuum.robot
    room_sensor: sensor.room
    on_dock:
      - action: switch.turn_on
        target: {entity_id: switch.mop_mode}
""",
    )
    hass.states.async_set("vacuum.robot", "docked")  # back after a restart: not a run
    await hass.async_block_till_done()
    assert not calls["switch.turn_on"]
    hass.states.async_set("vacuum.robot", "cleaning")
    await hass.async_block_till_done()
    hass.states.async_set("vacuum.robot", "docked")
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in calls["switch.turn_on"]] == [["switch.mop_mode"]]
    hass.states.async_set("vacuum.robot", "docked", {"battery_level": 90})  # attributes only
    await hass.async_block_till_done()
    assert len(calls["switch.turn_on"]) == 1


async def test_rooms_found_by_alias(hass: HomeAssistant, calls):
    hass.states.async_set("vacuum.robot", "cleaning")
    hass.states.async_set("sensor.room", "Hall")
    hass.states.async_set("light.kids", "off")
    await setup(
        hass,
        """
rooms:
  Kids room: {light: light.kids, aliases: [Room 3]}
rules:
  - id: follow
    type: vacuum_follow
    vacuum: vacuum.robot
    room_sensor: sensor.room
""",
    )
    hass.states.async_set("sensor.room", "room 3")
    await hass.async_block_till_done()
    assert calls["light.turn_on"][-1].data["entity_id"] == "light.kids"


async def test_notify_waits_for_its_service_during_startup(hass: HomeAssistant, calls):
    manager = await setup(hass, "settings: {notify: notify.late}\nrules: []\n")
    hass.set_state(CoreState.starting)
    with patch("custom_components.house_rules.manager.asyncio.sleep") as sleep:
        sent = []

        async def tick(_seconds: float) -> None:
            # The notify service of another integration appears while Home Assistant starts.
            if len(sleep.mock_calls) == 3:
                sent.extend([async_mock_service(hass, "notify", "late")])

        sleep.side_effect = tick
        assert await manager.notify(None, "Title", "Message")
    assert sent[0][0].data["message"] == "Message"
    hass.set_state(CoreState.running)


async def test_notification_options_quiet_target_and_template(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.door", "off", {"friendly_name": "Door"})
    manager = await setup(
        hass,
        """
settings: {notify: notify.phone, quiet_hours: {start: "00:00", end: "00:00:01"}}
rules:
  - id: door
    type: sensor_flash
    trigger: {entity_id: binary_sensor.door}
    lights: []
    message: "{{ entity }} is open ({{ rule }})"
    quiet_notify: notify.night
    image: /local/door.png
    icon: mdi:door
    url: /lovelace/doors
    data: {group: doors, push: {sound: {volume: 0}}}
""",
    )
    night = async_mock_service(hass, "notify", "night")
    rule = manager.rules["door"]
    with patch.object(type(manager), "quiet", return_value=False):
        assert await rule.notify(None, rule.cfg["message"], True, entity="Door")
    sent = calls["notify.phone"][-1].data
    assert sent["message"] == "Door is open (Door)"
    assert sent["data"]["url"] == "/lovelace/doors"
    assert sent["data"]["image"] == sent["data"]["attachment"]["url"] == "/local/door.png"
    assert sent["data"]["notification_icon"] == "mdi:door"
    assert sent["data"]["group"] == "doors"
    # data merged into the critical push, key by key.
    assert sent["data"]["push"]["interruption-level"] == "critical"
    assert sent["data"]["push"]["sound"] == {"name": "default", "critical": 1, "volume": 0}
    with patch.object(type(manager), "quiet", return_value=True):
        assert await rule.notify(None, "{{ broken", entity="Door")
    assert night[-1].data["message"] == "{{ broken"  # a template that fails: the raw text


async def test_settings_quiet_notify_and_rule_conditions(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.state", "cleaning")
    hass.states.async_set("sensor.battery", "100")
    manager = await setup(
        hass,
        """
settings: {notify: notify.phone, quiet_notify: notify.night}
rules:
  - id: done
    type: cycle_done
    state_entity: sensor.state
    done_states: [charging]
    message: Clean it
    critical: true
    conditions:
      - condition: numeric_state
        entity_id: sensor.battery
        below: 100
""",
    )
    night = async_mock_service(hass, "notify", "night")
    hass.states.async_set("sensor.state", "charging")  # battery full: the condition stops it
    await hass.async_block_till_done()
    assert not calls["notify.phone"]
    hass.states.async_set("sensor.state", "cleaning")
    hass.states.async_set("sensor.battery", "40")
    # Out of the quiet hours whatever the time the tests run at (in them, it goes to notify.night).
    with patch.object(type(manager), "quiet", return_value=False):
        hass.states.async_set("sensor.state", "charging")
        await hass.async_block_till_done()
    sent = calls["notify.phone"][-1].data
    assert sent["message"] == "Clean it"
    assert sent["data"]["push"]["interruption-level"] == "critical"
    with patch.object(type(manager), "quiet", return_value=True):
        await manager.rules["done"].notify(None, "Night")
    assert night[-1].data["message"] == "Night"


async def test_invalid_conditions_keep_the_rule_from_acting(hass: HomeAssistant, calls):
    manager = await setup(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - id: done
    type: cycle_done
    state_entity: sensor.state
    done_states: [charging]
    conditions:
      - condition: device
        device_id: missing
        domain: nothing
        type: is_on
""",
    )
    assert manager.rules["done"].active() is False


async def test_cycle_done_state_ignores_restart_and_unavailable(hass: HomeAssistant, calls):
    await setup(
        hass,
        """
settings: {notify: notify.phone}
rules:
  - id: done
    type: cycle_done
    state_entity: sensor.state
    done_states: [charging]
""",
    )
    hass.states.async_set("sensor.state", "charging")  # the entity appears (restart)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.state", "unavailable")
    hass.states.async_set("sensor.state", "charging")  # it comes back
    await hass.async_block_till_done()
    assert not calls["notify.phone"]
    hass.states.async_set("sensor.state", "cleaning")
    hass.states.async_set("sensor.state", "charging")  # a real end of cycle
    await hass.async_block_till_done()
    assert len(calls["notify.phone"]) == 1


async def test_presence_light_leaves_a_nap_light_on_by_hand(hass: HomeAssistant, calls):
    hass.states.async_set("binary_sensor.presence", "off")
    hass.states.async_set("light.hallway", "on")
    hass.states.async_set("schedule.nap", "on")
    manager = await setup(
        hass,
        """
rooms:
  Kids: {light: light.kids, naps: [schedule.nap]}
  Hallway: {light: light.hallway, presence: binary_sensor.presence}
rules:
  - {id: hallway, type: presence_light, room: Hallway, not_during_naps: [light.hallway]}
""",
    )
    hass.states.async_set("binary_sensor.presence", "on")
    await hass.async_block_till_done()
    later(hass, 70)
    await hass.async_block_till_done()
    assert not manager.rules["hallway"].claimed and not calls["light.turn_off"], "on by hand during the nap: left on"


CHIME_APPLE_TV = """
rules:
  - id: chime
    type: sensor_chime
    trigger: {entity_id: binary_sensor.door}
    media_player: media_player.apple_tv
    media: media-source://chime.mp3
    volume: 0.4
"""


async def test_chime_wakes_player_first(hass: HomeAssistant, calls):
    play = async_mock_service(hass, "media_player", "play_media")
    volume = async_mock_service(hass, "media_player", "volume_set")

    async def _turn_on(call):
        hass.states.async_set("media_player.apple_tv", "idle", {"volume_level": 0.2})

    hass.services.async_register("media_player", "turn_on", _turn_on)
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.apple_tv", "off")
    await setup(hass, CHIME_APPLE_TV)
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    assert volume[0].data["volume_level"] == 0.4
    assert play


async def test_chime_plays_on_player_that_stays_off(hass: HomeAssistant, calls):
    """A HomePod reads off while connected: turn_on changes nothing, play_media works."""
    play = async_mock_service(hass, "media_player", "play_media")
    volume = async_mock_service(hass, "media_player", "volume_set")
    turn_on = async_mock_service(hass, "media_player", "turn_on")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.apple_tv", "off")
    manager = await setup(hass, CHIME_APPLE_TV)
    hass.states.async_set("binary_sensor.door", "on")
    for _ in range(200):  # until play() has armed its wake timer and called turn_on
        if turn_on:
            break
        await asyncio.sleep(0)
    assert turn_on
    later(hass, 10)
    await hass.async_block_till_done()
    assert play[-1].data["media_content_id"] == "media-source://chime.mp3"
    assert not volume, "no volume known to restore on a player that is off"
    assert manager.journal[-1]["result"] == "ok"
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    assert len(play) == 2, "known to stay off: played at once"
    assert len(turn_on) == 2


async def test_chime_dry_run_learns_nothing_about_the_player(hass: HomeAssistant, calls):
    """turn_on is not sent in dry run: a player still off then says nothing about it."""
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.apple_tv", "off")
    manager = await setup(hass, CHIME_APPLE_TV + "    dry_run: true\n")
    hass.states.async_set("binary_sensor.door", "on")
    for _ in range(50):
        await asyncio.sleep(0)
    later(hass, 10)
    await hass.async_block_till_done()
    assert manager.journal[-1]["action"] == "chime"
    assert not manager.stays_off


@pytest.mark.parametrize("exists", [True, False])
async def test_chime_script_missing_is_failed(hass: HomeAssistant, calls, exists):
    run = async_mock_service(hass, "script", "turn_on")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.apple_tv", "idle", {"volume_level": 0.2})
    if exists:
        hass.states.async_set("script.chime", "off")
    manager = await setup(hass, CHIME_APPLE_TV.replace("media: media-source://chime.mp3", "script: script.chime"))
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    assert len(run) == exists
    assert manager.journal[-1]["result"] == ("ok" if exists else "failed")


async def test_chime_skips_player_that_stays_unavailable(hass: HomeAssistant, calls):
    play = async_mock_service(hass, "media_player", "play_media")
    volume = async_mock_service(hass, "media_player", "volume_set")
    turn_on = async_mock_service(hass, "media_player", "turn_on")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("media_player.apple_tv", "unavailable")
    await setup(hass, CHIME_APPLE_TV)
    hass.states.async_set("binary_sensor.door", "on")
    for _ in range(200):  # until play() has armed its wake timer and called turn_on
        if turn_on:
            break
        await asyncio.sleep(0)
    assert turn_on
    assert not play
    later(hass, 10)
    await hass.async_block_till_done()
    assert not volume
    assert not play


BUTTON = """
rooms:
  Bedroom: {naps: [input_boolean.bedroom_nap]}
rules:
  - id: hall
    type: presence_light
    room: Bedroom
  - id: remote
    type: button_press
    button: event.remote
    presses:
      single_push: {toggle: light.living}
      double_push: {scene: scene.movie, turn_off: switch.tv}
      long_push: {pause: hall, for: "00:30:00"}
      triple_push: {nap: Bedroom}
"""


def press(hass: HomeAssistant, entity: str, kind: str, ts: str) -> None:
    hass.states.async_set(entity, ts, {"event_type": kind, "event_types": ["single_push", "double_push"]})


async def test_button_press_event_entity(hass: HomeAssistant, calls):
    hass.states.async_set("event.remote", "unknown")
    hass.states.async_set("input_boolean.bedroom_nap", "off")
    manager = await setup(hass, BUTTON)
    # The first state after unknown (a restart restoring it) is not a press.
    press(hass, "event.remote", "single_push", "2026-12-03T10:00:00")
    await hass.async_block_till_done()
    assert not calls["homeassistant.toggle"]
    press(hass, "event.remote", "single_push", "2026-12-03T10:00:05")
    await hass.async_block_till_done()
    assert calls["homeassistant.toggle"][-1].data["entity_id"] == ["light.living"]
    # The press is the user's: not a context of ours.
    assert not manager.ours(calls["homeassistant.toggle"][-1].context)
    press(hass, "event.remote", "double_push", "2026-12-03T10:00:09")
    await hass.async_block_till_done()
    assert calls["scene.turn_on"][-1].data["entity_id"] == "scene.movie"
    assert calls["homeassistant.turn_off"][-1].data["entity_id"] == ["switch.tv"]
    assert manager.rules["remote"].status()["attributes"]["last_press"] == "double_push"
    # A press it does not know does nothing.
    press(hass, "event.remote", "quadruple_push", "2026-12-03T10:00:12")
    await hass.async_block_till_done()
    assert manager.rules["remote"].status()["attributes"]["last_press"] == "double_push"


async def test_button_press_pause_and_nap(hass: HomeAssistant, calls):
    hass.states.async_set("event.remote", "2026-12-03T09:00:00", {"event_type": "single_push"})
    hass.states.async_set("input_boolean.bedroom_nap", "off")
    manager = await setup(hass, BUTTON)
    press(hass, "event.remote", "long_push", "2026-12-03T10:00:00")
    await hass.async_block_till_done()
    until = manager.rules["hall"].snoozed_until
    assert until and 1790 < until - dt_util.utcnow().timestamp() <= 1800
    # Pressed again while paused: resumed.
    press(hass, "event.remote", "long_push", "2026-12-03T10:00:05")
    await hass.async_block_till_done()
    assert manager.rules["hall"].snoozed_until is None
    press(hass, "event.remote", "triple_push", "2026-12-03T10:00:09")
    await hass.async_block_till_done()
    assert calls["homeassistant.turn_on"][-1].data["entity_id"] == "input_boolean.bedroom_nap"


async def test_button_press_bus_event_and_gates(hass: HomeAssistant, calls):
    manager = await setup(
        hass,
        """
settings: {quiet_hours: null}
rules:
  - id: zha_remote
    type: button_press
    event: zha_event
    event_data: {device_ieee: "00:11"}
    respect: [vacation]
    presses:
      remote_button_double_press: {turn_on: light.kitchen}
""",
    )
    hass.bus.async_fire("zha_event", {"device_ieee": "99:99", "command": "remote_button_double_press"})
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_on"]
    hass.bus.async_fire("zha_event", {"device_ieee": "00:11", "command": "remote_button_double_press"})
    await hass.async_block_till_done()
    assert calls["homeassistant.turn_on"][-1].data["entity_id"] == ["light.kitchen"]
    await manager.async_set_vacation(True)
    hass.bus.async_fire("zha_event", {"device_ieee": "00:11", "command": "remote_button_double_press"})
    await hass.async_block_till_done()
    assert len(calls["homeassistant.turn_on"]) == 1
    assert manager.journal[-1]["result"] == "skipped"


async def test_button_press_ack_and_actions(hass: HomeAssistant, calls):
    hass.states.async_set("sensor.remote_action", "")
    hass.states.async_set("binary_sensor.door", "off")
    manager = await setup(
        hass,
        """
rules:
  - id: door
    type: sensor_flash
    trigger: {entity_id: binary_sensor.door}
    lights: light.hall
  - id: remote
    type: button_press
    button: sensor.remote_action
    presses:
      hold: {ack: true}
      single:
        actions:
          - action: light.turn_on
            target: {entity_id: light.desk}
            data: {brightness_pct: 40}
""",
    )
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    later(hass, 1)
    await hass.async_block_till_done()
    assert [a["id"] for a in manager.alerts()] == ["door"]
    hass.states.async_set("sensor.remote_action", "hold")
    await hass.async_block_till_done()
    assert manager.alerts() == []
    hass.states.async_set("sensor.remote_action", "")
    hass.states.async_set("sensor.remote_action", "single")
    await hass.async_block_till_done()
    await ticks(lambda: calls["light.turn_on"])
    assert calls["light.turn_on"][-1].data == {"entity_id": ["light.desk"], "brightness_pct": 40}


@pytest.mark.parametrize(
    "rule",
    [
        {"id": "b", "type": "button_press", "presses": {"single": {"toggle": "light.a"}}},
        {"id": "b", "type": "button_press", "button": "event.r", "event": "zha_event", "presses": {"x": {"ack": True}}},
        {"id": "b", "type": "button_press", "button": "event.r", "presses": {"single": {}}},
        {"id": "b", "type": "button_press", "button": "event.r", "presses": {}},
        {"id": "b", "type": "button_press", "button": "event.r", "presses": {"x": {"ack": True, "for": 60}}},
    ],
)
def test_button_press_schema_rejects(rule):
    from custom_components.house_rules.schema import validate_rule

    with pytest.raises(vol.Invalid):
        validate_rule(rule)


def test_button_press_schema_press_names_are_text():
    from custom_components.house_rules.schema import validate_rule

    cfg = validate_rule({"id": "b", "type": "button_press", "event": "deconz_event", "presses": {1002: {"ack": True}}})
    assert list(cfg["presses"]) == ["1002"]
    assert cfg["press_field"] == "command"


async def ticks(done, limit: int = 500) -> None:
    """Let the loop run (background tasks) until done() or a bounded number of turns."""
    for _ in range(limit):
        if done():
            return
        await asyncio.sleep(0)


ACTION_SENSOR = """
rules:
  - id: remote
    type: button_press
    button: sensor.remote_action
    presses:
      single: {toggle: light.a}
"""


async def test_button_press_ignores_restored_and_unavailable(hass: HomeAssistant, calls):
    await setup(hass, ACTION_SENSOR)
    # Added / restored at start-up with an old press: not a press.
    hass.states.async_set("sensor.remote_action", "single")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.remote_action", "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.remote_action", "single")
    await hass.async_block_till_done()
    assert not calls["homeassistant.toggle"]
    hass.states.async_set("sensor.remote_action", "")
    hass.states.async_set("sensor.remote_action", "single")
    await hass.async_block_till_done()
    assert len(calls["homeassistant.toggle"]) == 1


async def test_button_press_nap_needs_a_switchable_entity(hass: HomeAssistant, calls):
    hass.states.async_set("event.remote", "2026-12-03T09:00:00", {"event_type": "x"})
    hass.states.async_set("schedule.bedroom_nap", "off")
    manager = await setup(
        hass,
        """
rooms:
  Bedroom: {naps: [schedule.bedroom_nap]}
rules:
  - id: remote
    type: button_press
    button: event.remote
    presses:
      single: {nap: Bedroom}
      double: {nap: Attic}
""",
    )
    press(hass, "event.remote", "single", "2026-12-03T10:00:00")
    await hass.async_block_till_done()
    assert not calls["homeassistant.turn_on"]
    assert manager.journal[-1]["result"] == "failed"
    assert "no input_boolean or switch" in manager.journal[-1]["detail"]
    press(hass, "event.remote", "double", "2026-12-03T10:00:05")
    await hass.async_block_till_done()
    assert "no room Attic" in manager.journal[-1]["detail"]


async def test_button_press_actions_restart_get_event_data_and_stop(hass: HomeAssistant, calls):
    hass.states.async_set("event.remote", "2026-12-03T09:00:00", {"event_type": "x"})
    manager = await setup(
        hass,
        """
rules:
  - id: remote
    type: button_press
    button: event.remote
    presses:
      single:
        actions:
          - action: light.turn_on
            target: {entity_id: light.desk}
            data: {flash: "{{ event_data.event_type }}"}
          - delay: 60
          - action: light.turn_off
            target: {entity_id: light.desk}
""",
    )
    press(hass, "event.remote", "single", "2026-12-03T10:00:00")
    await hass.async_block_till_done()
    await ticks(lambda: calls["light.turn_on"])  # the actions run as a background task
    assert calls["light.turn_on"][-1].data["flash"] == "single"
    rule = manager.rules["remote"]
    script = rule._scripts["single"]
    assert script.is_running
    # Pressed again while it waits: started over, not dropped.
    press(hass, "event.remote", "single", "2026-12-03T10:00:05")
    await hass.async_block_till_done()
    await ticks(lambda: len(calls["light.turn_on"]) == 2)  # restart stops the first run, then starts again
    assert len(calls["light.turn_on"]) == 2
    # The rule stops (edited, reloaded, unloaded): its running actions stop too.
    await rule.async_stop()
    assert not script.is_running
    later(hass, 61)
    await hass.async_block_till_done()
    assert not calls["light.turn_off"]
