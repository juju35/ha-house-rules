"""Who may call what: automations run without a user and are always allowed."""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized


async def require_admin(hass: HomeAssistant, context: Context) -> None:
    """Refuse a call made by a user who is not an administrator."""
    if context.user_id is None:
        return
    user = await hass.auth.async_get_user(context.user_id)
    if user is None or not user.is_admin:
        raise Unauthorized(context=context)


async def require_control(hass: HomeAssistant, context: Context, entity_ids: Iterable[str]) -> None:
    """Refuse a call made by a user who may not control one of the entities it acts on."""
    if context.user_id is None:
        return
    user = await hass.auth.async_get_user(context.user_id)
    for entity_id in entity_ids:
        if user is None or not user.permissions.check_entity(entity_id, POLICY_CONTROL):
            raise Unauthorized(context=context, entity_id=entity_id, permission=POLICY_CONTROL)
