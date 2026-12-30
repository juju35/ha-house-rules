"""The rule wizard: its two read-only commands, and its fields against the schema of each type."""

from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
from ruamel.yaml import YAML

from custom_components.house_rules.const import RULE_TYPES
from custom_components.house_rules.rules.simplan import SimPlan
from custom_components.house_rules.schema import validate_rule
from custom_components.house_rules.suggestions import async_usage

from .test_new_rules import calls, start  # noqa: F401 - the fixtures

H = 3600
SIM = {
    "id": "away",
    "type": "presence_sim",
    "lights": ["light.living", "light.office"],
    "windows": [{"start": "18:00", "end": "23:00"}],
    "mode": "learned",
}
MODULE = Path(__file__).parents[1] / "src/house-rules-panel/wizard-rule.js"
SOURCE = (Path(__file__).parents[1] / "src/house-rules-panel/wizard-types.js").read_text()
WIZARD = json.loads(re.search(r"export const HRP_WIZARD = (\{.*?\n\});", SOURCE, re.DOTALL).group(1))


async def ask(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_preview_of_a_rule_not_saved(hass: HomeAssistant, hass_ws_client, calls):  # noqa: F811
    manager = await start(hass, "rooms:\n  Study: {light: light.office}\n", calls)
    client = await hass_ws_client(hass)

    async def habits(self, now):
        return {"light.living": [(19 * H, 21 * H)]}

    with patch.object(SimPlan, "_habits", habits):
        first = await ask(client, type="house_rules/simulation/preview", rule=SIM)
        same = await ask(client, type="house_rules/simulation/preview", rule=SIM)
        other = await ask(client, type="house_rules/simulation/preview", rule=SIM, draw=1)
    plan = first["result"]["plan"]
    assert first["result"] == same["result"]  # The evening the rule will play, not another at each look.
    assert plan != other["result"]["plan"]
    assert first["result"]["random"] == ["light.office"]
    assert first["result"]["rooms"] == {"light.living": None, "light.office": "Study"}
    assert all(18 * H <= a < b <= 23 * H for periods in plan.values() for a, b in periods)
    # Nothing is left of it.
    assert "away" not in manager.rules
    assert "away" not in manager.state


async def test_the_preview_reads_the_history_once(hass: HomeAssistant, hass_ws_client, calls):  # noqa: F811
    """Another draw, other hours or another shift read nothing again; other lights or another mode do."""
    await start(hass, "rules: []\n", calls)
    client = await hass_ws_client(hass)
    reads = []

    async def history(self, now, days_back):
        reads.append(days_back)
        return {"light.living": [(19 * H, 21 * H)]}

    with patch.object(SimPlan, "_history", history):
        for draw in range(5):
            await ask(client, type="house_rules/simulation/preview", rule=SIM, draw=draw)
        await ask(client, type="house_rules/simulation/preview", rule={**SIM, "jitter": "00:30:00"})
        assert reads == [7, 14, 21, 28]
        await ask(client, type="house_rules/simulation/preview", rule={**SIM, "mode": "replay"})
        await ask(client, type="house_rules/simulation/preview", rule={**SIM, "lights": ["light.living"]})
    assert reads == [7, 14, 21, 28, 7, 7, 14, 21, 28]


async def test_preview_refuses_what_is_not_a_simulation(hass: HomeAssistant, hass_ws_client, calls):  # noqa: F811
    await start(hass, "rules: []\n", calls)
    client = await hass_ws_client(hass)
    for rule in ({**SIM, "lights": "nope"}, {"id": "a", "type": "auto_off", "entity_id": "switch.a", "duration": 60}):
        answer = await ask(client, type="house_rules/simulation/preview", rule=rule)
        assert answer["error"]["code"] == "invalid"


async def test_the_commands_are_for_administrators(
    hass: HomeAssistant,
    hass_ws_client,
    hass_read_only_access_token,
    calls,  # noqa: F811
):
    await start(hass, "rules: []\n", calls)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    for msg in (
        {"type": "house_rules/simulation/preview", "rule": SIM},
        {"type": "house_rules/usage", "entity_id": "switch.a"},
    ):
        assert (await ask(client, **msg))["error"]["code"] == "unauthorized"


async def test_usage(hass: HomeAssistant, hass_ws_client, calls):  # noqa: F811
    await start(hass, "rules: []\n", calls)
    client = await hass_ws_client(hass)
    empty = {"count": 0, "seconds": []}
    assert (await ask(client, type="house_rules/usage", entity_id="switch.kettle"))["result"] == empty

    now = dt_util.utcnow()
    states = []
    for i in range(12):
        at = now - timedelta(days=12 - i)
        states.append(State("switch.kettle", "on", last_changed=at))
        # The first was on 2 seconds: a switch pressed by mistake.
        states.append(State("switch.kettle", "off", last_changed=at + timedelta(seconds=2 if not i else 240 + i)))

    class Recorder:
        async def async_add_executor_job(self, *args):
            return {"switch.kettle": states}

    hass.config.components.add("recorder")
    with patch("homeassistant.components.recorder.get_instance", return_value=Recorder()):
        assert await async_usage(hass, "switch.kettle") == {"count": 11, "seconds": [244 + i for i in range(8)]}
        assert await async_usage(hass, "switch.other") == empty
    with patch("homeassistant.components.recorder.get_instance", side_effect=KeyError):
        assert await async_usage(hass, "switch.kettle") == empty


def put(rule, path, value):
    *parents, key = path.split(".")
    for parent in parents:
        rule = rule.setdefault(parent, {})
    rule[key] = value


def get(rule, path):
    for key in path.split("."):
        rule = (rule or {}).get(key) if isinstance(rule, dict) else None
    return rule


SAMPLE = {
    "dur": "00:07:00",
    "time": "19:30",
    "offset": 15,
    "num": 7,
    "pct": 0.4,
    "bool": True,
    "text": "Hello",
    "color": [1, 2, 3],
    "windows": [{"start": "09:00", "end": "21:00"}],
    "respect": ["quiet_hours", "nap"],
    "plugs": [{"entity_id": "switch.tv", "power": "sensor.tv_power"}],
    "groups": [
        {
            "name": "Heat pump",
            "signal": "binary_sensor.signal",
            "power": "sensor.pump",
            "command": "switch.pump",
            "limit": 4200,
        }
    ],
    "presses": {"single": {"toggle": ["light.a"]}, "double": {"ack": True}},
    "room": "Kitchen",
}


def sample(field):
    if field["k"] == "choice":
        return field["options"][-1]
    if field["k"] in ("entity", "entities"):
        entity = f"{field['domain'][0]}.thing"
        return entity if field["k"] == "entity" else [entity]
    return SAMPLE[field["k"]]


def fields(kind):
    spec = WIZARD[kind]
    return [f for part in ("devices", "settings", "more") for f in spec[part]]


def test_every_type_has_its_wizard():
    assert set(WIZARD) == set(RULE_TYPES)


@pytest.mark.parametrize("kind", RULE_TYPES)
def test_the_fields_are_those_of_the_schema(kind):
    """Every field of the wizard, filled in, gives a rule the schema takes; what it needs alone is enough."""
    full = {"id": "a", "type": kind}
    for field in fields(kind):
        put(full, field["f"], sample(field))
    validate_rule(full)

    needed = {"id": "a", "type": kind, **WIZARD[kind].get("start", {})}
    for group in WIZARD[kind]["need"]:
        field = next(f for f in fields(kind) if f["f"] == group[0])
        if get(needed, group[0]) is None:
            put(needed, group[0], sample(field))
    checked = validate_rule(needed)
    for field in fields(kind):
        # What a new rule starts from is chosen for it, not the default.
        if "def" not in field or get(WIZARD[kind].get("start", {}), field["f"]) is not None:
            continue
        value = get(checked, field["f"])
        if isinstance(value, timedelta):
            value = int(value.total_seconds())
        assert value == field["def"], f"{kind}.{field['f']}: the wizard says {field['def']}, the schema {value}"


@pytest.mark.skipif(shutil.which("node") is None, reason="no Node.js")
@pytest.mark.parametrize("kind", RULE_TYPES)
def test_the_yaml_shown_is_the_rule(kind):
    """The YAML the panel writes, read as the integration does, is the rule it was made from."""
    rule = {"id": "a", "name": "On: l'été, « 2 »", "type": kind}
    for field in fields(kind):
        put(rule, field["f"], sample(field))
    rule["conditions"] = [{"condition": "or", "conditions": [{"condition": "state", "state": "off"}]}]
    script = f"import {{ hrwYaml }} from '{MODULE.as_uri()}'; process.stdout.write(hrwYaml({json.dumps(rule)}));"
    text = subprocess.run(  # noqa: S603 - our own script
        [shutil.which("node"), "--input-type=module", "-e", script], capture_output=True, check=True, encoding="utf-8"
    ).stdout
    assert YAML(typ="safe").load(io.StringIO(text)) == rule
