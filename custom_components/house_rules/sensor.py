"""Sensors: the state of each rule, and the active alerts (read by the sidebar badge and the cards)."""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfApparentPower, UnitOfEnergy, UnitOfPower

from .const import LOAD_SHEDDING, RULE_TYPES, STATES
from .entity import HouseRulesEntity, setup_rule_entities


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    manager = entry.runtime_data
    setup_rule_entities(
        hass,
        entry,
        async_add_entities,
        lambda m, rid: [RuleSensor(m, rid), *_shedding_sensors(m, rid)],
        [AlertsSensor(manager), TimersSensor(manager), EnergySavedSensor(manager)],
    )


class RuleSensor(HouseRulesEntity, SensorEntity):
    _attr_translation_key = "rule"
    # Long, or moving with the meter: on the state for the cards and the templates, not in the recorder's database.
    _unrecorded_attributes = frozenset(
        {
            "today",
            "consumers",
            "shed_info",
            "power",
            "margin",
            "surplus",
            "surplus_kwh",
            "illuminance",
            "energy_kwh",
            "groups",
            "signals",
            "proof",
        }
    )
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options: ClassVar[list[str]] = list(STATES)

    def __init__(self, manager, rule_id: str) -> None:
        super().__init__(manager, rule_id)
        self._attr_unique_id = f"rule_{rule_id}_state"

    @property
    def native_value(self) -> str | None:
        return self.rule.status()["state"] if self.rule else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.rule:
            return {}
        status = self.rule.status()
        return {
            "rule_id": self.rule_id,
            "rule_type": status["type"],
            "detail": status["detail"],
            "blocked_by": status["blocked"],
            "snoozed_until": status["snoozed_until"],
            "backoff_until": status["backoff_until"],
            "backoff_entity": status["backoff_entity"],
            "last_run": status["last_run"],
            "dry_run": status["dry_run"],
            "actions": status["stats"]["count"],
            "energy_saved": status["stats"]["kwh"],
            **status["attributes"],
        }


class AlertsSensor(HouseRulesEntity, SensorEntity):
    """Number of rules in alert. `house_rules_alerts` attribute: the sidebar badge finds this sensor by it."""

    _attr_translation_key = "alerts"
    _attr_unique_id = "alerts"

    @property
    def native_value(self) -> int:
        return len(self.manager.alerts())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "house_rules_alerts": [
                {"id": a["id"], "name": a["name"], "detail": a["detail"]} for a in self.manager.alerts()
            ],
            "rule_types": list(RULE_TYPES),
        }


class TimersSensor(HouseRulesEntity, SensorEntity):
    """Number of running auto-off timers; the next one in the attributes."""

    _attr_translation_key = "timers"
    _attr_unique_id = "timers"

    @property
    def native_value(self) -> int:
        return len(self.manager.timers())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"timers": self.manager.timers()}


class EnergySavedSensor(HouseRulesEntity, SensorEntity):
    """The energy the rules kept from being used (an estimate: standby_cut, auto_off with power_entity)."""

    _attr_translation_key = "energy_saved"
    _attr_unique_id = "energy_saved"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    @property
    def native_value(self) -> float:
        return round(self.manager.totals.get("kwh", 0.0), 4)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"actions": self.manager.stats()["count"]}


def _shedding_sensors(manager, rule_id: str) -> list[SensorEntity]:
    """A load_shedding rule that watches a limit: its margin, and the loads it holds cut."""
    rule = manager.rules[rule_id]
    if rule.type != LOAD_SHEDDING or not rule.cfg.get("max_power"):
        return []
    return [MarginSensor(manager, rule_id), ShedLoadsSensor(manager, rule_id)]


class MarginSensor(HouseRulesEntity, SensorEntity):
    """What is left before the subscribed power (W, or VA for an apparent power sensor), < 0 above it."""

    _attr_translation_key = "margin"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager, rule_id: str) -> None:
        super().__init__(manager, rule_id)
        self._attr_unique_id = f"rule_{rule_id}_margin"

    @property
    def _va(self) -> bool:
        return bool(self.rule) and self.rule.unit() == "VA"

    @property
    def device_class(self) -> SensorDeviceClass:
        return SensorDeviceClass.APPARENT_POWER if self._va else SensorDeviceClass.POWER

    @property
    def native_unit_of_measurement(self) -> str:
        return UnitOfApparentPower.VOLT_AMPERE if self._va else UnitOfPower.WATT

    @property
    def native_value(self) -> float | None:
        return self.rule.margin() if self.rule else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.rule:
            return {}
        return {"max_power": self.rule.cfg.get("max_power"), "power": self.rule.power()}


class ShedLoadsSensor(HouseRulesEntity, SensorEntity):
    """How many loads the rule holds cut now; which ones, and today's figures, in the attributes."""

    _attr_translation_key = "shed_loads"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager, rule_id: str) -> None:
        super().__init__(manager, rule_id)
        self._attr_unique_id = f"rule_{rule_id}_shed"

    @property
    def native_value(self) -> int | None:
        return len(self.rule.attributes()["shed"]) if self.rule else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.rule:
            return {}
        attributes = self.rule.attributes()
        today = attributes["today"]
        return {
            "loads": attributes["shed"],
            "shed_today": today["shed"],
            "trips_avoided_today": today["avoided"],
            "peak_today": today["peak"],
        }
