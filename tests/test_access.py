"""Who may run the actions and act on a countdown."""

from __future__ import annotations

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized

from custom_components.house_rules.const import DOMAIN

from .test_init import _setup

RULES = """
rules:
  - id: a
    type: keep_on
    entity_id: switch.a
  - id: b
    type: auto_off
    entity_id: switch.b
    duration: "00:10:00"
"""


@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("trigger", {"rule": "a"}),
        ("cancel", {"rule": "a"}),
        ("snooze", {"rule": "a", "minutes": 5}),
        ("reload", {}),
        ("export_yaml", {}),
    ],
)
async def test_configuration_actions_are_for_administrators(
    hass: HomeAssistant, hass_read_only_user, hass_admin_user, action: str, data: dict
) -> None:
    entry = await _setup(hass, RULES)

    async def call(context: Context):
        return await hass.services.async_call(
            DOMAIN, action, data, blocking=True, context=context, return_response=action == "export_yaml"
        )

    with pytest.raises(Unauthorized):
        await call(Context(user_id=hass_read_only_user.id))
    assert entry.runtime_data.rules["a"].snoozed_until is None
    await call(Context(user_id=hass_admin_user.id))
    # An automation runs without a user.
    await call(Context())


async def test_countdown_needs_the_control_of_its_entity(
    hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user
) -> None:
    entry = await _setup(hass, RULES)
    hass_read_only_user.mock_policy({"entities": {"entity_ids": {"switch.a": True, "switch.b": {"read": True}}}})
    minutes = {"minutes": 5}
    context = Context(user_id=hass_read_only_user.id)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, "extend_timer", {"entity_id": "switch.b", **minutes}, blocking=True, context=context
        )
    await hass.services.async_call(
        DOMAIN, "extend_timer", {"entity_id": "switch.a", **minutes}, blocking=True, context=context
    )

    off: list[str] = []

    async def turn_off(entity: str) -> None:
        off.append(entity)

    rule = entry.runtime_data.rules["b"]
    rule.timers = lambda: [{"entity_id": "switch.b"}]
    rule.async_turn_off = turn_off
    client = await hass_ws_client(hass)
    message = {"type": "house_rules/timer", "entity_id": "switch.b", "action": "off"}
    await client.send_json_auto_id(message)
    assert (await client.receive_json())["success"]
    assert off == ["switch.b"]

    # The same user, without the rights of an administrator.
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {"switch.b": {"read": True}}}})
    await client.send_json_auto_id(message)
    answer = await client.receive_json()
    assert not answer["success"] and answer["error"]["code"] == "unauthorized"
    assert off == ["switch.b"]
