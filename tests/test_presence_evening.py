"""presence_sim: what really happened each evening, the lights that do not answer, and the evenings before."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.house_rules.const import STORAGE_KEY, STORAGE_VERSION
from custom_components.house_rules.rules.base import Rule
from custom_components.house_rules.rules.evening import Evenings
from custom_components.house_rules.rules.house import PresenceSim
from custom_components.house_rules.websocket import ws_simulation_retry

from .test_new_rules import _freeze, calls, entities, start, tick  # noqa: F401 - the fixtures

LIVING, OFFICE = "light.living", "light.office"
H = 3600
YAML = """
rooms:
  Living room: {light: light.living}
rules:
  - id: sim
    type: presence_sim
    lights: [light.living, light.office]
    windows: [{start: "18:00", end: "23:00"}]
    jitter: 0
"""


@pytest.fixture
def evening(hass: HomeAssistant, calls, freezer):  # noqa: F811
    """The simulation at 18:59, on vacation, both lights planned from 19:00 (the office until 20:00)."""

    async def run(yaml: str = YAML, plan=None):
        now = dt_util.now()
        freezer.move_to(datetime(now.year, now.month, now.day, 18, 59, tzinfo=now.tzinfo))
        periods = plan or {LIVING: [(19 * H, 22 * H)], OFFICE: [(19 * H, 20 * H)]}

        async def make(self, when):
            self.plan, self.plan_day, self.source = periods, when.date().isoformat(), "history"

        patcher = patch.object(PresenceSim, "_make_plan", make)
        patcher.start()
        patches.append(patcher)
        for light in (LIVING, OFFICE):
            if hass.states.get(light) is None:
                hass.states.async_set(light, "off")
        manager = await start(hass, yaml, calls)

        def lamp(name):
            async def service(call):
                calls[f"light.{name}"].append(call)
                light = call.data["entity_id"]
                if light not in dead and hass.states.get(light).state != "unavailable":
                    hass.states.async_set(light, "on" if name == "turn_on" else "off")

            return service

        for name in ("turn_on", "turn_off"):
            calls[f"light.{name}"].clear()
            hass.services.async_register("light", name, lamp(name))
        await manager.async_set_vacation(True)
        return manager, manager.rules["sim"]

    patches: list = []
    dead: set[str] = set()
    run.dead = dead
    yield run
    for patcher in patches:
        patcher.stop()


def asked(calls, light):  # noqa: F811
    return sum(call.data["entity_id"] == light for call in calls["light.turn_on"])


def logged(manager, action):
    return [e["detail"] for e in manager.journal if e["action"] == action]


async def test_what_happened_is_kept(hass: HomeAssistant, evening, calls):  # noqa: F811
    manager, rule = await evening()
    await tick(hass, 180, 60)
    sim = rule.status()["simulation"]
    assert sim["away"] is True and sim["rooms"] == {LIVING: "Living room", OFFICE: None}
    assert sim["plan"] == {LIVING: [[19 * H, 22 * H]], OFFICE: [[19 * H, 20 * H]]}
    assert [r["spans"][0][1] for r in sim["today"]] == [None, None]
    assert 19 * H <= sim["today"][0]["spans"][0][0] < 19 * H + 60
    await tick(hass, H + 60, 60)
    office = rule.status()["simulation"]["today"][1]
    assert office["closed"] == 20 * H and office["spans"][0][1] == 20 * H
    assert hass.states.get(OFFICE).state == "off" and hass.states.get(LIVING).state == "on"
    assert logged(manager, "sim_on") == [LIVING, OFFICE]
    assert "simulation" not in rule.attributes()  # not on the sensor, nor in the recorder


async def test_a_silent_light_is_asked_again_and_told_once(hass: HomeAssistant, evening, calls):  # noqa: F811
    evening.dead.add(OFFICE)
    manager, rule = await evening()
    await tick(hass, 120, 60)
    assert asked(calls, LIVING) == 1
    await tick(hass, 600, 60)
    # 1, 2, 5, 10 min: slower and slower.
    assert asked(calls, OFFICE) == 4
    assert logged(manager, "sim_failed") == [f"{OFFICE} · no answer"]
    assert OFFICE not in logged(manager, "sim_on")
    assert rule.attributes()["failing"] == [OFFICE]
    evening.dead.clear()
    await rule.async_retry(OFFICE)
    assert rule.attributes()["failing"] == []
    record = rule.status()["simulation"]["today"][1]
    assert record["reason"] == "no_answer" and len(record["spans"]) == 1  # late, not missed
    assert logged(manager, "sim_on") == [LIVING, OFFICE]


async def test_an_unavailable_light_is_lit_once_back(hass: HomeAssistant, evening, calls):  # noqa: F811
    hass.states.async_set(OFFICE, "unavailable")
    manager, rule = await evening()
    polled = async_mock_service(hass, "homeassistant", "update_entity")
    await tick(hass, 600, 60)
    assert asked(calls, OFFICE) == 0
    assert logged(manager, "sim_failed") == [f"{OFFICE} · unavailable"]
    await rule.async_retry(OFFICE)
    assert polled[0].data["entity_id"] == OFFICE
    await rule.async_retry(LIVING)  # lit: nothing to retry
    assert len(polled) == 1
    hass.states.async_set(OFFICE, "off")
    await tick(hass, 60, 60)
    assert asked(calls, OFFICE) == 1 and hass.states.get(OFFICE).state == "on"


async def test_turned_off_by_hand_is_left_alone(hass: HomeAssistant, evening, calls):  # noqa: F811
    _manager, rule = await evening()
    await tick(hass, 120, 60)
    hass.states.async_set(LIVING, "off")
    await tick(hass, 600, 60)
    assert asked(calls, LIVING) == 1
    record = rule.status()["simulation"]["today"][0]
    assert record["hand"] and record["spans"][0][1] and rule.attributes()["failing"] == []
    # Back on by hand: noted as a new span.
    hass.states.async_set(LIVING, "on")
    await tick(hass, 60, 60)
    assert len(rule.status()["simulation"]["today"][0]["spans"]) == 2
    # Theirs since: still on once the period is over.
    await tick(hass, 3 * H, 60)
    assert hass.states.get(LIVING).state == "on" and LIVING not in entities(calls["light.turn_off"])


async def test_a_light_already_on_stays_on_even_after_a_restart(hass: HomeAssistant, evening, calls):  # noqa: F811
    hass.states.async_set(LIVING, "on")
    manager, rule = await evening()
    await tick(hass, 120, 60)
    assert asked(calls, LIVING) == 0 and rule.lit == [OFFICE]
    assert rule.status()["simulation"]["today"][0]["spans"][0][1] is None  # it plays its part
    # What a restart does: the same state, a new rule.
    manager.arbiter.claims.clear()
    manager.arbiter.was_on.clear()
    again = PresenceSim(manager, rule.cfg, rule.raw)
    await Rule.async_stop(rule)
    manager.rules["sim"] = again
    await again.async_start()
    await tick(hass, 3 * H, 60)
    assert entities(calls["light.turn_off"]) == [OFFICE]
    await Rule.async_stop(again)


@pytest.mark.parametrize("backoff", ["", '\n    manual_backoff: "00:15:00"'])
@pytest.mark.parametrize("context", [None, Context(user_id="someone"), Context(parent_id="an_automation")])
async def test_turned_on_again_between_two_checks_is_theirs(hass: HomeAssistant, evening, calls, backoff, context):  # noqa: F811
    manager, rule = await evening(YAML.replace("jitter: 0", "jitter: 0" + backoff))
    await tick(hass, 60, 60)
    assert LIVING in rule.lit
    await tick(hass, 30)
    hass.states.async_set(LIVING, "off", context=context)
    hass.states.async_set(LIVING, "on", context=context)
    await tick(hass, 60, 60)
    await tick(hass, 3 * H, 60)
    assert hass.states.get(LIVING).state == "on" and LIVING not in entities(calls["light.turn_off"])
    assert hass.states.get(OFFICE).state == "off"  # the simulation's own
    assert not manager.arbiter.wanted(LIVING)


async def test_turned_on_by_someone_after_a_refusal(hass: HomeAssistant, evening, calls):  # noqa: F811
    _manager, rule = await evening()

    async def broken(call):
        raise HomeAssistantError("no")

    hass.services.async_register("light", "turn_on", broken)
    await tick(hass, 60, 60)
    assert "refused" not in rule.status()["simulation"]["today"][0]
    await tick(hass, 30)
    hass.states.async_set(LIVING, "on")
    await tick(hass, 3 * H + 60, 60)
    assert hass.states.get(LIVING).state == "on" and not calls["light.turn_off"]


async def test_a_late_report_is_still_the_rules(hass: HomeAssistant, evening, calls):  # noqa: F811
    """A light read every now and then says it is on long after it was asked: the rule did it, and turns it off."""
    evening.dead.add(LIVING)
    _manager, rule = await evening()
    await tick(hass, 120, 60)
    assert asked(calls, LIVING)
    await tick(hass, 40)
    hass.states.async_set(LIVING, "on")
    evening.dead.clear()
    await tick(hass, 60, 60)
    assert LIVING in rule.lit
    await tick(hass, 3 * H, 60)
    assert hass.states.get(LIVING).state == "off"


async def test_theirs_then_turned_off_is_noted(hass: HomeAssistant, evening, calls):  # noqa: F811
    _manager, rule = await evening()
    await tick(hass, 90, 30)
    hass.states.async_set(LIVING, "off")
    hass.states.async_set(LIVING, "on")
    await tick(hass, 60, 60)
    hass.states.async_set(LIVING, "off")
    await tick(hass, 60, 60)
    assert rule.status()["simulation"]["today"][0]["spans"][-1][1] is not None
    assert asked(calls, LIVING) == 1


async def test_stopped_and_resumed_within_a_period(hass: HomeAssistant, evening, calls):  # noqa: F811
    manager, rule = await evening()
    await tick(hass, 120, 60)
    await manager.async_set_vacation(False)
    await tick(hass, 60, 60)
    assert hass.states.get(LIVING).state == "off"
    assert "closed" in rule.status()["simulation"]["today"][0]
    await manager.async_set_vacation(True)
    await tick(hass, 60, 60)
    assert hass.states.get(LIVING).state == "on"
    today = rule.status()["simulation"]["today"]
    assert len(today) == 2 and len(today[0]["spans"]) == 2


async def test_the_plan_is_cut_to_the_windows_and_overlaps_follow(hass: HomeAssistant, evening, calls):  # noqa: F811
    plan = {LIVING: [(8 * H, 9 * H), (17 * H, 19 * H + 300), (19 * H + 120, 24 * H)], OFFICE: []}
    _manager, rule = await evening(plan=plan)
    await tick(hass, 60, 60)  # the first check makes the plan
    assert rule.expected(LIVING) == [(18 * H, 19 * H + 300), (19 * H + 120, 23 * H)]
    await tick(hass, 600, 60)
    first, second = rule.status()["simulation"]["today"]
    assert "closed" in first and "closed" not in second and asked(calls, LIVING) == 1


async def test_last_night_and_a_week_kept(hass: HomeAssistant, evening, calls, freezer):  # noqa: F811
    evening.dead.add(OFFICE)
    _manager, rule = await evening()
    await tick(hass, 5 * H + 120, 60)  # past midnight
    past = rule.status()["simulation"]["past"]
    assert len(past) == 1 and past[0]["done"] == 1 and past[0]["total"] == 2
    assert past[0]["failed"] == [{"light": OFFICE, "start": 19 * H, "end": 20 * H, "reason": "no_answer"}]
    assert past[0]["to"] == 22 * H

    pages = {f"2026-12-{day:02d}": [] for day in range(1, 15)}
    Evenings(pages).turn("2026-12-14")
    assert min(pages) == "2026-12-07" and len(pages) == 8


async def test_a_light_not_back_yet_after_a_restart_stays_the_rules(hass: HomeAssistant, calls, hass_storage):  # noqa: F811
    hass_storage[STORAGE_KEY] = {
        "version": STORAGE_VERSION,
        "key": STORAGE_KEY,
        "data": {"vacation": True, "state": {"sim": {"lit": [LIVING]}}},
    }
    hass.states.async_set(LIVING, "unavailable")

    async def no_period(self, now):
        self.plan, self.plan_day = {}, now.date().isoformat()

    with patch.object(PresenceSim, "_make_plan", no_period):
        await start(hass, YAML, calls)
        hass.states.async_set(LIVING, "on")
        await tick(hass, 61)
    assert [c.data["entity_id"] for c in calls["light.turn_off"]] == [LIVING]


async def test_dry_run_keeps_an_evening_of_its_own(hass: HomeAssistant, evening, calls):  # noqa: F811
    _manager, rule = await evening(YAML.replace("jitter: 0", "jitter: 0\n    dry_run: true"))
    await tick(hass, 180, 60)
    assert not calls["light.turn_on"] and rule.attributes()["failing"] == []
    assert len(rule.status()["simulation"]["today"]) == 2
    assert "evenings" not in rule.shared


async def test_room_from_the_area(hass: HomeAssistant, evening, calls):  # noqa: F811
    entry = er.async_get(hass).async_get_or_create("light", "test", "1", suggested_object_id="office")
    area = ar.async_get(hass).async_create("Study")
    er.async_get(hass).async_update_entity(entry.entity_id, area_id=area.id)
    _manager, rule = await evening()
    assert rule.status()["simulation"]["rooms"][OFFICE] == "Study"


async def test_retry_over_websocket(hass: HomeAssistant, evening, calls, hass_admin_user):  # noqa: F811
    evening.dead.add(OFFICE)
    _manager, rule = await evening()
    await tick(hass, 120, 60)

    async def retry(light, rid="sim"):
        # Not a real client: the clock jumps, which closes its connection.
        connection = MagicMock(user=hass_admin_user)
        msg = {"id": 1, "type": "house_rules/simulation/retry", "rule": rid, "entity_id": light}
        ws_simulation_retry(hass, connection, msg)
        await hass.async_block_till_done(wait_background_tasks=True)
        return connection

    before = asked(calls, OFFICE)
    (await retry(OFFICE)).send_result.assert_called_once_with(1)
    assert asked(calls, OFFICE) == before + 1
    # Only a light of this simulation.
    assert (await retry("light.other")).send_error.call_args.args[1] == "not_found"
    assert (await retry(OFFICE, "nope")).send_error.call_args.args[1] == "not_found"
    # A user who may not control the light is refused.
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {OFFICE: {"read": True}}}})
    refused = await retry(OFFICE)
    assert isinstance(refused.async_handle_exception.call_args.args[1], Unauthorized)
    refused.send_result.assert_not_called()
    assert asked(calls, OFFICE) == before + 1
    assert rule.attributes()["failing"] == [OFFICE]


async def test_someone_back_while_the_lights_come_on(hass: HomeAssistant, evening, calls):  # noqa: F811
    """Someone comes home while the first light is being turned on: the next one is not."""
    hass.states.async_set("person.a", "not_home")
    hass.states.async_set("person.b", "not_home")
    manager, rule = await evening(YAML.replace("jitter: 0", "jitter: 0\n    when: away"))

    async def back_meanwhile(call):
        calls["light.turn_on"].append(call)
        hass.states.async_set("person.a", "home")
        hass.states.async_set(call.data["entity_id"], "on")

    hass.services.async_register("light", "turn_on", back_meanwhile)
    await tick(hass, 60, 60)
    assert entities(calls["light.turn_on"]) == [LIVING]
    assert [r["light"] for r in rule.status()["simulation"]["today"]] == [LIVING]
    await tick(hass, 60, 60)
    assert entities(calls["light.turn_on"]) == [LIVING]
    assert entities(calls["light.turn_off"]) == [LIVING]
    assert rule.lit == [] and logged(manager, "sim_on") == [LIVING] and len(logged(manager, "stopped")) == 1


@pytest.mark.parametrize("how", ["delete", "disable", "edit", "cancel"])
async def test_given_up_while_a_light_is_answering(hass: HomeAssistant, evening, calls, how):  # noqa: F811
    """The rule goes (or is cancelled) while its first light is being turned on: that light goes off again, and a rule
    that is gone lights no other one."""
    manager, rule = await evening()
    done = []

    async def meanwhile(call):
        calls["light.turn_on"].append(call)
        if not done:
            done.append(how)
            if how == "delete":
                await manager.async_delete_rule("sim")
            elif how == "disable":
                await manager.async_set_rule_enabled("sim", False)
            elif how == "edit":
                await manager.async_save_rule({**rule.raw, "name": "Evenings"}, "sim")
            else:
                await rule.async_cancel()
        hass.states.async_set(call.data["entity_id"], "on")

    hass.services.async_register("light", "turn_on", meanwhile)
    await tick(hass, 60, 60)
    await hass.async_block_till_done(wait_background_tasks=True)  # the file is written meanwhile
    assert done and hass.states.get(LIVING).state == "off"
    assert entities(calls["light.turn_off"]) == [LIVING]
    assert not manager.arbiter.wanted(LIVING)
    if how != "cancel":
        assert entities(calls["light.turn_on"]) == [LIVING]
    await tick(hass, 120, 60)
    if how in ("delete", "disable"):
        assert entities(calls["light.turn_on"]) == [LIVING]
    if how == "delete":
        assert "sim" not in manager.rules
    if how == "edit":
        # The new version plays the evening, and its lights are its own to turn off.
        assert sorted(manager.rules["sim"].lit) == [LIVING, OFFICE]
    await tick(hass, 4 * H, 60)
    assert [hass.states.get(light).state for light in (LIVING, OFFICE)] == ["off", "off"]


async def test_given_up_but_wanted_by_another_rule(hass: HomeAssistant, evening, calls):  # noqa: F811
    """The rule goes while a light is answering, and another rule wants that light meanwhile: it stays on."""
    manager, rule = await evening()

    # Reported late: off when the rule stops.
    async def late(call):
        calls["light.turn_on"].append(call)
        await rule.async_stop()
        manager.arbiter.claims.setdefault(call.data["entity_id"], set()).add("other")
        hass.states.async_set(call.data["entity_id"], "on")

    hass.services.async_register("light", "turn_on", late)
    await tick(hass, 120, 60)
    assert entities(calls["light.turn_on"]) == [LIVING]
    assert hass.states.get(LIVING).state == "on" and not calls["light.turn_off"]


async def test_stopped_while_the_plan_is_made(hass: HomeAssistant, evening, calls):  # noqa: F811
    """The rule goes while it reads the history: it lights nothing."""
    _manager, rule = await evening()
    make = PresenceSim._make_plan

    async def slow(self, when):
        await make(self, when)
        await rule.async_stop()

    rule.plan_day = None
    with patch.object(PresenceSim, "_make_plan", slow):
        await tick(hass, 120, 60)
    assert not calls["light.turn_on"]


@pytest.mark.parametrize("gap", ["unavailable", "unknown"])
@pytest.mark.parametrize("backoff", ["", '\n    manual_backoff: "00:15:00"'])
async def test_turned_on_again_through_a_dropout_is_theirs(hass: HomeAssistant, evening, calls, backoff, gap):  # noqa: F811
    _manager, rule = await evening(YAML.replace("jitter: 0", "jitter: 0" + backoff))
    await tick(hass, 60, 60)
    assert LIVING in rule.lit
    await tick(hass, 28)
    hass.states.async_set(LIVING, "off", context=Context(user_id="someone"))
    hass.states.async_set(LIVING, gap)
    hass.states.async_set(LIVING, "on", context=Context(user_id="someone"))
    await tick(hass, 3 * H + 60, 60)
    assert hass.states.get(LIVING).state == "on" and LIVING not in entities(calls["light.turn_off"])


@pytest.mark.parametrize("gap", ["unavailable", "unknown"])
async def test_a_dropout_while_on_is_still_the_rules(hass: HomeAssistant, evening, calls, gap):  # noqa: F811
    _manager, rule = await evening()
    await tick(hass, 90, 30)
    hass.states.async_set(LIVING, gap)
    hass.states.async_set(LIVING, "on")
    await tick(hass, 60, 60)
    assert LIVING in rule.lit
    await tick(hass, 3 * H, 60)
    assert hass.states.get(LIVING).state == "off"
