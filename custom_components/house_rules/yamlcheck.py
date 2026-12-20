"""The YAML tab's check: what is wrong in a whole configuration, path by path, or what it changes."""

from __future__ import annotations

import json
from typing import Any

import voluptuous as vol

from .schema import ROOM, SETTINGS, validate_config, validate_rule
from .yamlsource import rule_key


def _invalid(base: str, err: vol.Invalid) -> list[dict[str, Any]]:
    """A voluptuous error (one or several) as {path, message}, under `base`."""
    out = []
    for item in err.errors if isinstance(err, vol.MultipleInvalid) else [err]:
        path = ".".join([base, *(str(p) for p in item.path or [])]).strip(".")
        out.append({"path": path, "message": item.error_message or str(item), "line": None})
    return out


def errors(data: dict[str, Any], lines: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Every error of a configuration, section by section, room by room, rule by rule (empty: valid).

    `lines`: the line of each path in the text (YamlSource.read_document); each error gets the line of its path, or of
    the closest path above it that the text has (an option missing: its rule's line).
    """
    out: list[dict[str, Any]] = []
    settings, rooms, rules = data.get("settings") or {}, data.get("rooms") or {}, data.get("rules") or []
    if not isinstance(settings, dict):
        out.append({"path": "settings", "message": "expected a mapping", "line": None})
    else:
        try:
            SETTINGS(dict(settings))
        except vol.Invalid as err:
            out += _invalid("settings", err)
    if not isinstance(rooms, dict):
        out.append({"path": "rooms", "message": "expected a mapping", "line": None})
    else:
        for name, room in rooms.items():
            if room is not None and not isinstance(room, dict):
                out.append({"path": f"rooms.{name}", "message": "expected a mapping", "line": None})
                continue
            try:
                ROOM(dict(room or {}))
            except vol.Invalid as err:
                out += _invalid(f"rooms.{name}", err)
    if not isinstance(rules, list):
        out.append({"path": "rules", "message": "expected a list", "line": None})
    else:
        seen: set[str] = set()
        for i, rule in enumerate(rules):
            key = rule_key(rule, i)
            try:
                validate_rule(rule)
            except vol.Invalid as err:
                out += _invalid(f"rules.{key}", err)
            if key in seen:
                out.append({"path": f"rules.{key}", "message": f"duplicate rule id: {key}", "line": None})
            seen.add(key)
    if not out:
        # Anything the whole configuration's check finds beyond its parts
        try:
            validate_config(data)
        except vol.Invalid as err:
            out += _invalid("", err)
    return locate(out, lines or {})


def locate(found: list[dict[str, Any]], lines: dict[str, int]) -> list[dict[str, Any]]:
    """Each error with the line of its path, or of its closest parent the text has (None: in an included file)."""
    for error in found:
        parts = error["path"].split(".") if error["path"] else []
        while parts and ".".join(parts) not in lines:
            parts.pop()
        error["line"] = lines.get(".".join(parts)) if parts else error.get("line")
    return found


def _keyed(data: dict[str, Any]) -> dict[str, Any]:
    """The configuration with its rules by id, so that a change reads rules.<id>.<option>."""
    rules = data.get("rules") if isinstance(data.get("rules"), list) else []
    return {
        "settings": data.get("settings") or {},
        "rooms": data.get("rooms") or {},
        "rules": {rule_key(r, i): r for i, r in enumerate(rules)},
    }


def _flat(value: Any, path: str = "") -> dict[str, Any]:
    if isinstance(value, dict) and value:
        out: dict[str, Any] = {}
        for key, item in value.items():
            out.update(_flat(item, f"{path}.{key}" if path else str(key)))
        return out
    return {path: value}


def changes(
    old: dict[str, Any], new: dict[str, Any], old_shown: dict[str, Any], new_shown: dict[str, Any]
) -> list[dict[str, Any]]:
    """What a document changes, path by path: found on the resolved values, shown with the secrets hidden."""
    a, b = _flat(_keyed(old)), _flat(_keyed(new))
    shown_a, shown_b = _flat(_keyed(old_shown)), _flat(_keyed(new_shown))
    paths = sorted(p for p in set(a) | set(b) if a.get(p) != b.get(p))
    return [{"path": p, "old": as_json(shown_a.get(p)), "new": as_json(shown_b.get(p))} for p in paths]


def as_json(value: Any) -> Any:
    """A value read by ruamel (its scalars are subclasses of str, int, float…, a date a date) as plain JSON values:
    what the WebSocket sends and what the integration's storage can write."""
    return json.loads(json.dumps(value, default=str))
