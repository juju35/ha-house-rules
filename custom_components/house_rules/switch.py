"""Switches: one per rule (enabled), one per cover of a cover routine, plus the master switch and vacation mode."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.restore_state import RestoreEntity

from .const import COVER_SCHEDULE
from .entity import HouseRulesEntity, setup_rule_entities


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    manager = entry.runtime_data
    setup_rule_entities(
        hass,
        entry,
        async_add_entities,
        lambda m, rid: [RuleSwitch(m, rid), *(CoverSwitch(m, rid, c) for c in _covers(m, rid))],
        [MasterSwitch(manager), VacationSwitch(manager)],
    )


class RuleSwitch(HouseRulesEntity, SwitchEntity):
    """The rule on or off (written to house_rules.yaml / storage as `enabled: false`)."""

    _attr_translation_key = "rule_enabled"

    def __init__(self, manager, rule_id: str) -> None:
        super().__init__(manager, rule_id)
        self._attr_unique_id = f"rule_{rule_id}_enabled"

    @property
    def is_on(self) -> bool:
        return bool(self.rule and self.rule.enabled)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_rule_enabled(self.rule_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_rule_enabled(self.rule_id, False)


def _covers(manager, rule_id: str) -> list[str]:
    rule = manager.rules.get(rule_id)
    return rule.covers() if rule is not None and rule.type == COVER_SCHEDULE else []


class CoverSwitch(HouseRulesEntity, SwitchEntity):
    """The routine for one of its covers: off, the cover is left alone (kept in storage, not in the YAML)."""

    _attr_translation_key = "cover_routine"

    def __init__(self, manager, rule_id: str, cover: str) -> None:
        super().__init__(manager, rule_id)
        self.cover = cover
        self._attr_unique_id = f"rule_{rule_id}_cover_{cover}"
        state = manager.hass.states.get(cover)
        name = (state.attributes.get("friendly_name") if state else None) or cover.split(".", 1)[1].replace("_", " ")
        self._attr_translation_placeholders = {"cover": name}

    @property
    def available(self) -> bool:
        return super().available and self.cover in _covers(self.manager, self.rule_id)

    @property
    def is_on(self) -> bool:
        return bool(self.rule and not self.rule.paused(self.cover))

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self.rule:
            self.rule.set_paused(self.cover, False)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.rule:
            self.rule.set_paused(self.cover, True)


class VacationSwitch(HouseRulesEntity, SwitchEntity, RestoreEntity):
    """Vacation mode: the rules that respect it pause."""

    _attr_translation_key = "vacation"
    _attr_unique_id = "vacation"

    @property
    def is_on(self) -> bool:
        return self.manager.vacation

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_vacation(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_vacation(False)


class MasterSwitch(HouseRulesEntity, SwitchEntity):
    """All the rules: off, none of them acts until it is back on (kept over a restart)."""

    _attr_translation_key = "master"
    _attr_unique_id = "master"

    @property
    def is_on(self) -> bool:
        return self.manager.master

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_master(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_master(False)
