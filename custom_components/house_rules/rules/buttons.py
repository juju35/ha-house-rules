"""button_press: what each press of a physical button does (single, double, long... as the device names them)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.const import STATE_ON
from homeassistant.core import Context, Event, callback
from homeassistant.helpers.script import Script, async_validate_actions_config

from ..const import BUTTON_PRESS, DOMAIN
from .base import UNAVAILABLE, Rule, changed

_LOGGER = logging.getLogger(__name__)

PAUSE_FOR = timedelta(hours=1)
NAP_DOMAINS = ("input_boolean", "switch")


class ButtonPress(Rule):
    type = BUTTON_PRESS

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._scripts: dict[str, Script] = {}
        self.last_press: str | None = None

    async def async_start(self) -> None:
        for name, press in self.cfg["presses"].items():
            if not press.get("actions"):
                continue
            try:
                actions = await async_validate_actions_config(self.hass, press["actions"])
            except Exception as err:  # noqa: BLE001 - invalid actions keep that press from running them
                _LOGGER.warning("%s: invalid actions for %s: %s", self.id, name, err)
                continue
            # restart: a new press of the same kind while its actions still run starts them over.
            self._scripts[name] = Script(
                self.hass, actions, f"{self.name} · {name}", DOMAIN, logger=_LOGGER, script_mode="restart"
            )
        if self.cfg.get("button"):
            self.track([self.cfg["button"]], self._on_state)
        else:
            self.listen(self.cfg["event"], self._on_event)

    async def async_stop(self) -> None:
        for script in self._scripts.values():
            await script.async_stop()
        self._scripts.clear()
        await super().async_stop()

    # ---------- what pressed ----------
    @callback
    def _on_state(self, event: Event) -> None:
        old, new = changed(event)
        # Added, restored at start-up or back from unavailable: the state it shows is an old press, not a new one.
        if new is None or new.state in UNAVAILABLE or old is None or old.state in UNAVAILABLE:
            return
        if old.state == new.state:
            return
        # An event entity: a new timestamp is a new press (its event_type); an action sensor: its state is the press
        # (often "" between two).
        press = new.attributes.get("event_type") if new.domain == "event" else new.state
        if press not in (None, ""):
            self.hass.async_create_task(self.async_press(str(press), dict(new.attributes)))

    @callback
    def _on_event(self, event: Event) -> None:
        data = event.data
        if any(str(data.get(key)) != str(value) for key, value in self.cfg["event_data"].items()):
            return
        press = data.get(self.cfg["press_field"])
        if press not in (None, ""):
            self.hass.async_create_task(self.async_press(str(press), dict(data)))

    # ---------- what a press does ----------
    async def async_press(self, name: str, event_data: dict[str, Any] | None = None, test: bool = False) -> None:
        press = self.cfg["presses"].get(name)
        if press is None:
            return
        self.last_press = self.detail = name
        source = self.friendly(self.cfg.get("button")) if self.cfg.get("button") else self.cfg.get("event", "")
        if not test and not self.active():
            self.log("skipped", f"{name} · {source}", "skipped")
            self.manager.update()
            return
        done: list[str] = []
        ok = True
        for key, service in (("toggle", "toggle"), ("turn_on", "turn_on"), ("turn_off", "turn_off")):
            if press.get(key):
                ok &= await self._user_call("homeassistant", service, {"entity_id": press[key]})
                done.append(key)
        if press.get("scene"):
            ok &= await self._user_call("scene", "turn_on", {"entity_id": press["scene"]})
            done.append(self.friendly(press["scene"]))
        if press.get("script"):
            ok &= await self._user_call("script", "turn_on", {"entity_id": press["script"]})
            done.append(self.friendly(press["script"]))
        if name in self._scripts:
            self._run_script(name, event_data or {})
            done.append("actions")
        if press.get("ack"):
            await self._ack(press["ack"])
            done.append("ack")
        if press.get("pause"):
            ok &= self._pause(press["pause"], press.get("for", PAUSE_FOR).total_seconds())
            done.append("pause")
        if press.get("nap"):
            error = await self._nap(press["nap"])
            ok &= error is None
            done.append(f"nap ({error})" if error else "nap")
        self.log("pressed", f"{name} · {source} · {', '.join(done)}", "ok" if ok else "failed")
        self.manager.update()

    async def _user_call(self, domain: str, service: str, data: dict[str, Any]) -> bool:
        """A press is the user's own action: a context that is not ours, so the rules treat it like a hand switch."""
        if self.dry_run:
            entities = data.get("entity_id")
            self.would(f"{domain}.{service}", ", ".join(entities) if isinstance(entities, list) else str(entities))
            return True
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True, context=Context())
        except Exception as err:  # noqa: BLE001 - a failed action must not break the rule
            _LOGGER.warning("%s: %s.%s failed: %s", self.id, domain, service, err)
            return False
        return True

    def _run_script(self, name: str, event_data: dict[str, Any]) -> None:
        """Start the press's actions without waiting for them (a delay or a wait must not hold the press)."""
        variables = {"press": name, "button": self.cfg.get("button"), "rule": self.id, "event_data": event_data}
        if self.dry_run:
            self.would("actions", name)
            return
        self.hass.async_create_background_task(
            self._scripts[name].async_run(variables, context=Context()), f"{DOMAIN} {self.id} {name}"
        )

    async def _ack(self, which: bool | list[str]) -> None:
        alerts = {a["id"] for a in self.manager.alerts()}
        ids = alerts if which is True else [rid for rid in which if rid in alerts]
        for rid in ids:
            if rid in self.manager.rules:
                await self.manager.rules[rid].async_acknowledge()

    def _pause(self, ids: list[str], seconds: float) -> bool:
        rules = [self.manager.rules[rid] for rid in ids if rid in self.manager.rules and rid != self.id]
        if not rules:
            return False
        # One press pauses them, the next one (any of them still paused) resumes them all.
        resume = any(rule.snoozed_until for rule in rules)
        for rule in rules:
            rule.snooze(None if resume else seconds)
        return len(rules) == len(ids)

    async def _nap(self, room: str) -> str | None:
        """Switch the room's nap entity; why it could not, otherwise."""
        if room not in self.manager.rooms:
            return f"no room {room}"
        naps = self.manager.rooms[room].get("naps") or []
        # Only an entity that can be switched: a `schedule` helper (shared with Smart Comfort) or a time slot cannot.
        entity = next((n for n in naps if isinstance(n, str) and n.split(".")[0] in NAP_DOMAINS), None)
        if entity is None:
            return f"{room} has no input_boolean or switch nap"
        service = "turn_off" if self.value(entity) == STATE_ON else "turn_on"
        return None if await self._user_call("homeassistant", service, {"entity_id": entity}) else f"{entity} failed"

    # ---------- what the rule shows ----------
    async def async_test(self) -> None:
        """Test: the first press of the rule."""
        await self.async_press(next(iter(self.cfg["presses"])), test=True)

    def attributes(self) -> dict[str, Any]:
        return {
            "button": self.cfg.get("button"),
            "event": self.cfg.get("event"),
            "presses": list(self.cfg["presses"]),
            "last_press": self.last_press,
        }
