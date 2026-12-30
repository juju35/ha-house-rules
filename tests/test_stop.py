"""House Rules stopped (or reloaded) while its configuration changes: no rule is left running."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant

from .test_dimming import RULE, running
from .test_new_rules import _freeze, calls  # noqa: F401 - the fixtures


@pytest.mark.parametrize("step", ["async_changed", "async_load"])
async def test_the_file_changes_while_it_stops(hass: HomeAssistant, calls, step):  # noqa: F811
    manager = await running(hass, calls)
    entry = hass.config_entries.async_entries("house_rules")[0]
    read, go_on = asyncio.Event(), asyncio.Event()
    real = getattr(manager.source, step)

    async def held():
        read.set()
        await go_on.wait()
        return await real()

    text = RULE.replace("limit: 4800", "limit: 4200") + "  - {id: plug, type: keep_on, entity_id: switch.plug}\n"
    Path(hass.config.path("house_rules.yaml")).write_text(text, encoding="utf-8")
    with patch.object(manager.source, step, held):
        watching = hass.async_create_task(manager._async_watch(None))
        await read.wait()
        stopping = hass.async_create_task(hass.config_entries.async_unload(entry.entry_id))
        for _ in range(20):
            await asyncio.sleep(0)
        go_on.set()
        await asyncio.gather(watching, stopping)
    # Whether the change was applied first or not at all, every rule is stopped.
    assert ("plug" in manager.rules) is (step == "async_load")
    assert [rule.id for rule in manager.rules.values() if rule._unsubs] == []
