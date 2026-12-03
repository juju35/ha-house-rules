"""The README and the user manual (docs/index.html) stay true to the code.

Every rule example must pass the rule schema, read like the integration reads YAML (ruamel). The manual's
recipes are pasted into the panel's rule editor, which takes one rule: they must be mappings, not list items.
Every rule type has a recipe and a README section, and every capture the manual shows exists or is rendered.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from custom_components.house_rules.schema import TYPE_SCHEMAS, validate_config, validate_rule

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
MANUAL = (ROOT / "docs" / "index.html").read_text()
YAML_SAFE = YAML(typ="safe")

RECIPES = [html.unescape(m) for m in re.findall(r"<pre><code>(.*?)</code></pre>", MANUAL, re.DOTALL)]
README_BLOCKS = re.findall(r"```yaml\n(.*?)```", README, re.DOTALL)
README_RULES = [rule for block in README_BLOCKS if block.lstrip().startswith("- id:") for rule in YAML_SAFE.load(block)]


def test_manual_has_recipes() -> None:
    assert RECIPES


@pytest.mark.parametrize("text", RECIPES)
def test_manual_recipe_is_one_valid_rule(text: str) -> None:
    rule = YAML_SAFE.load(text)
    assert isinstance(rule, dict), (
        "a recipe is one rule (a mapping, no leading '- '): the panel's editor takes one rule"
    )
    validate_rule(rule)


def test_every_rule_type_has_a_recipe_and_a_readme_section() -> None:
    recipe_types = {YAML_SAFE.load(text)["type"] for text in RECIPES}
    for kind in TYPE_SCHEMAS:
        assert kind in recipe_types, f"no recipe for {kind} in docs/index.html"
        assert f"#### `{kind}`" in README, f"no section for {kind} in README.md"


@pytest.mark.parametrize("rule", README_RULES, ids=lambda r: r["id"])
def test_readme_rule_example_is_valid(rule: dict) -> None:
    validate_rule(rule)


def test_readme_quick_start_is_valid() -> None:
    quick = re.search(r"# /config/house_rules.yaml\n(.*?)```", README, re.DOTALL)
    assert quick, "the README quick start example is missing"
    assert validate_config(YAML_SAFE.load(quick.group(1)))["rules"]


def test_manual_links_resolve() -> None:
    ids = set(re.findall(r'id="([^"]+)"', MANUAL))
    assert set(re.findall(r'href="#([^"]+)"', MANUAL)) <= ids


def test_manual_captures_exist() -> None:
    shown = set(re.findall(r"screenshots/([\w.-]+\.(?:png|gif))", MANUAL))
    files = {p.name for p in (ROOT / "screenshots").iterdir()}
    script = (ROOT / "scripts" / "screenshots.py").read_text()
    for name in shown - files:
        assert re.sub(r"-dark$", "", name.rsplit(".", 1)[0]) in script, (
            f"docs/index.html shows screenshots/{name}: no such capture"
        )
