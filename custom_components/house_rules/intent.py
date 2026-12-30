"""Assist: ask House Rules about a cycle, pause or resume a rule, ask why a rule does nothing.

An intent platform of the integration (Home Assistant loads it with Assist). The intents take the rule's name in
`name` (any part of it, case ignored). Home Assistant matches the sentences of config/custom_sentences/<language>/
(written by sentences.py on demand); the answers are in the language of Home Assistant.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, ClassVar

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import intent, translation
from homeassistant.util import dt as dt_util

from .access import require_admin
from .const import BLOCK_BACKOFF, BLOCK_MASTER, BLOCK_SNOOZED, CYCLE_DONE, DOMAIN

if TYPE_CHECKING:
    from .manager import HouseRules
    from .rules.base import Rule

# "… for 30 minutes" (any language: a short word, the number, a word) at the end of a name.
TRAILING_MINUTES = re.compile(r"\s+\S{1,8}\s+(\d{1,4})\s*\S*$")

INTENT_CYCLE = "HouseRulesCycleStatus"
INTENT_PAUSE = "HouseRulesPause"
INTENT_RESUME = "HouseRulesResume"
INTENT_WHY = "HouseRulesWhy"

# English answers when the translations cannot be read.
FALLBACK = {
    "intent_admin": "Only an administrator can do that.",
    "intent_unknown": "I don't know a rule called {name}.",
    "intent_cycle_left": "{rule}: about {minutes} min left, done around {time}.",
    "intent_cycle_running": "{rule} is running.",
    "intent_cycle_door": "{rule} finished at {time}. The door has not been opened yet.",
    "intent_cycle_done": "{rule} finished at {time}.",
    "intent_cycle_idle": "{rule} is not running.",
    "intent_paused": "{rule} is paused until {time}.",
    "intent_resumed": "{rule} is back on.",
    "intent_why_master": "Every rule is paused: the master switch is off.",
    "intent_why_snoozed": "{rule} is paused until {time}.",
    "intent_why_backoff": "{rule} stepped back: {entity} was used by hand. It acts again at {time}.",
    "intent_why_blocked": "{rule} waits: {condition}.",
    "intent_why_state": "{rule}: {state}.",
}


def _manager(hass: HomeAssistant) -> HouseRules | None:
    from homeassistant.config_entries import ConfigEntryState

    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    return None


def find_rule(manager: HouseRules, name: str | None, kind: str | None = None) -> Rule | None:
    """A rule by name or id (exact, then a part of it); the only rule of `kind` when no name is given."""
    rules = [r for r in manager.rules.values() if kind is None or r.type == kind]
    if not name:
        return rules[0] if len(rules) == 1 else None
    wanted = name.casefold().strip()
    for rule in rules:
        if wanted in (rule.name.casefold(), rule.id):
            return rule
    return next((r for r in rules if wanted in r.name.casefold() or r.name.casefold() in wanted), None)


async def _text(hass: HomeAssistant, key: str, **values: Any) -> str:
    try:
        strings = await translation.async_get_translations(hass, hass.config.language, "exceptions", {DOMAIN})
    except Exception:  # noqa: BLE001 - English rather than no answer
        strings = {}
    template = strings.get(f"component.{DOMAIN}.exceptions.{key}.message") or FALLBACK[key]
    try:
        return template.format(**values)
    except (KeyError, IndexError):
        return FALLBACK[key].format(**values)


def _hhmm(ts: float | None) -> str:
    return dt_util.as_local(dt_util.utc_from_timestamp(ts)).strftime("%H:%M") if ts else "?"


async def _state_name(hass: HomeAssistant, state: str) -> str:
    try:
        strings = await translation.async_get_translations(hass, hass.config.language, "entity", {DOMAIN})
    except Exception:  # noqa: BLE001
        strings = {}
    return strings.get(f"component.{DOMAIN}.entity.sensor.rule.state.{state}", state)


class _Handler(intent.IntentHandler):
    slot_schema: ClassVar[dict[Any, Any]] = {vol.Optional("name"): cv.string}
    kind: str | None = None
    # Acts on the rules: for administrators, as on the panel (a voice satellite has no user, and may).
    admin = False

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        hass = intent_obj.hass
        slots = self.async_validate_slots(intent_obj.slots)
        name = self.clean(slots.get("name", {}).get("value"), slots)
        response = intent_obj.create_response()
        if self.admin:
            try:
                await require_admin(hass, intent_obj.context)
            except Unauthorized:
                response.async_set_speech(await _text(hass, "intent_admin"))
                return response
        manager = _manager(hass)
        rule = find_rule(manager, name, self.kind) if manager else None
        if manager is None or rule is None:
            response.async_set_speech(await _text(hass, "intent_unknown", name=name or "?"))
            return response
        response.async_set_speech(await self.answer(hass, rule, slots))
        return response

    def clean(self, name: str | None, slots: dict[str, Any]) -> str | None:
        """The rule's name as said (a sentence may leave more words in it)."""
        return name

    async def answer(self, hass: HomeAssistant, rule: Rule, slots: dict[str, Any]) -> str:
        raise NotImplementedError


class CycleStatus(_Handler):
    intent_type = INTENT_CYCLE
    description = "Whether an appliance (a House Rules end-of-cycle rule) has finished, and when it will"
    kind = CYCLE_DONE

    async def answer(self, hass: HomeAssistant, rule: Rule, slots: dict[str, Any]) -> str:
        info = rule.cycle()
        if info and info["phase"] == "running":
            if info.get("ends"):
                left = max(1, round((info["ends"] - dt_util.utcnow().timestamp()) / 60))
                return await _text(hass, "intent_cycle_left", rule=rule.name, minutes=left, time=_hhmm(info["ends"]))
            return await _text(hass, "intent_cycle_running", rule=rule.name)
        done_at = rule.data.get("done_at")
        if info and info["phase"] == "done":
            return await _text(hass, "intent_cycle_door", rule=rule.name, time=_hhmm(done_at))
        if done_at:
            return await _text(hass, "intent_cycle_done", rule=rule.name, time=_hhmm(done_at))
        return await _text(hass, "intent_cycle_idle", rule=rule.name)


class Pause(_Handler):
    intent_type = INTENT_PAUSE
    admin = True
    description = "Pause a House Rules rule for some minutes (60 by default)"
    slot_schema: ClassVar[dict[Any, Any]] = {vol.Optional("name"): cv.string, vol.Optional("minutes"): vol.Coerce(int)}

    def clean(self, name: str | None, slots: dict[str, Any]) -> str | None:
        """ "pause the doorbell for 30 minutes" may match the sentence without minutes: the number ends the name."""
        if name and "minutes" not in slots and (m := TRAILING_MINUTES.search(name)):
            slots["minutes"] = {"value": int(m.group(1))}
            return name[: m.start()].strip()
        return name

    async def answer(self, hass: HomeAssistant, rule: Rule, slots: dict[str, Any]) -> str:
        minutes = max(1, min(int(slots.get("minutes", {}).get("value") or 60), 7 * 24 * 60))
        rule.snooze(minutes * 60)
        return await _text(hass, "intent_paused", rule=rule.name, time=_hhmm(rule.snoozed_until))


class Resume(_Handler):
    intent_type = INTENT_RESUME
    admin = True
    description = "Resume a paused House Rules rule"

    async def answer(self, hass: HomeAssistant, rule: Rule, slots: dict[str, Any]) -> str:
        rule.snooze(None)
        return await _text(hass, "intent_resumed", rule=rule.name)


class Why(_Handler):
    intent_type = INTENT_WHY
    description = "Why a House Rules rule does nothing now"

    async def answer(self, hass: HomeAssistant, rule: Rule, slots: dict[str, Any]) -> str:
        reason = rule.why_not()
        if reason == BLOCK_MASTER:
            return await _text(hass, "intent_why_master")
        if reason == BLOCK_SNOOZED:
            return await _text(hass, "intent_why_snoozed", rule=rule.name, time=_hhmm(rule.snoozed_until))
        if reason == BLOCK_BACKOFF:
            entity = rule.friendly(rule.shared.get("backoff_entity"))
            return await _text(
                hass, "intent_why_backoff", rule=rule.name, entity=entity, time=_hhmm(rule.backoff_until)
            )
        if reason:
            return await _text(hass, "intent_why_blocked", rule=rule.name, condition=reason)
        state = await _state_name(hass, rule.status()["state"])
        detail = f" · {rule.detail}" if rule.detail else ""
        return await _text(hass, "intent_why_state", rule=rule.name, state=f"{state}{detail}")


async def async_setup_intents(hass: HomeAssistant) -> None:
    """Home Assistant's intent platform: called once the intent integration is set up."""
    for handler in (CycleStatus(), Pause(), Resume(), Why()):
        intent.async_register(hass, handler)
