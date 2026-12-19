"""Assist sentences for House Rules' intents, written to config/custom_sentences/<language>/house_rules.yaml on demand
(Settings → Assist in the panel): Home Assistant reads only the sentences of that folder for a custom integration."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

FILE = "house_rules.yaml"

# Per language: the sentences of each intent ({name}: any part of a rule's name; {minutes}: a number).
SENTENCES: dict[str, dict[str, list[str]]] = {
    "en": {
        "HouseRulesCycleStatus": [
            "is the {name} (done|finished)",
            "has the {name} finished",
            "when will the {name} be (done|finished)",
            "how long (is left|left) (for|on) the {name}",
        ],
        "HouseRulesPause": ["pause [the] {name} for {minutes} minutes", "pause [the] [rule] {name}"],
        "HouseRulesResume": ["resume [the] [rule] {name}"],
        "HouseRulesWhy": ["why (is|does) [the] {name} (not working|do nothing|doing nothing)"],
    },
    "fr": {
        "HouseRulesCycleStatus": [
            "(est-ce que|est ce que) [le|la|l'] {name} a fini",
            "[le|la|l'] {name} (a|est) (fini|terminé|terminée)",
            "quand [le|la|l'] {name} (aura|va avoir) fini",
            "combien de temps reste-t-il (pour|sur) [le|la|l'] {name}",
        ],
        "HouseRulesPause": [
            "mets [la règle] {name} en pause pendant {minutes} minutes",
            "mets [la règle] {name} en pause",
        ],
        "HouseRulesResume": ["(reprends|réactive) [la règle] {name}"],
        "HouseRulesWhy": ["pourquoi [la règle] {name} ne (marche|fonctionne|fait rien) [pas]"],
    },
    "de": {
        "HouseRulesCycleStatus": [
            "ist (der|die|das) {name} fertig",
            "wann ist (der|die|das) {name} fertig",
            "wie lange (braucht|läuft) (der|die|das) {name} noch",
        ],
        "HouseRulesPause": ["pausiere [die Regel] {name} für {minutes} Minuten", "pausiere [die Regel] {name}"],
        "HouseRulesResume": ["setze [die Regel] {name} fort"],
        "HouseRulesWhy": ["warum (macht|tut) [die Regel] {name} nichts"],
    },
    "es": {
        "HouseRulesCycleStatus": [
            "(ha terminado|terminó) [el|la] {name}",
            "cuándo (termina|terminará) [el|la] {name}",
            "cuánto (le queda|falta) (a|para) [el|la] {name}",
        ],
        "HouseRulesPause": ["pausa [la regla] {name} durante {minutes} minutos", "pausa [la regla] {name}"],
        "HouseRulesResume": ["reanuda [la regla] {name}"],
        "HouseRulesWhy": ["por qué [la regla] {name} no (funciona|hace nada)"],
    },
    "it": {
        "HouseRulesCycleStatus": [
            "[la|il|lo] {name} ha finito",
            "quando finisce [la|il|lo] {name}",
            "quanto manca (alla|al|allo) {name}",
        ],
        "HouseRulesPause": [
            "metti in pausa [la regola] {name} per {minutes} minuti",
            "metti in pausa [la regola] {name}",
        ],
        "HouseRulesResume": ["riprendi [la regola] {name}"],
        "HouseRulesWhy": ["perché [la regola] {name} non (funziona|fa niente)"],
    },
    "nl": {
        "HouseRulesCycleStatus": [
            "is de {name} klaar",
            "wanneer is de {name} klaar",
            "hoe lang duurt de {name} nog",
        ],
        "HouseRulesPause": ["pauzeer [de regel] {name} voor {minutes} minuten", "pauzeer [de regel] {name}"],
        "HouseRulesResume": ["hervat [de regel] {name}"],
        "HouseRulesWhy": ["waarom doet [de regel] {name} niets"],
    },
}


def render(language: str) -> str:
    """The custom_sentences file of a language (YAML)."""
    lines = [
        "# Written by House Rules (Settings → Assist). Edit it freely: the button only writes it again on demand.",
        f"language: {language}",
        "intents:",
    ]
    for intent, sentences in SENTENCES[language].items():
        lines += [f"  {intent}:", "    data:", "      - sentences:"]
        lines += [f'          - "{s}"' for s in sentences]
    lines += [
        "lists:",
        "  name:",
        "    wildcard: true",
        "  minutes:",
        "    range:",
        "      from: 1",
        "      to: 1440",
        "",
    ]
    return "\n".join(lines)


def languages(hass: HomeAssistant) -> list[str]:
    """English, and Home Assistant's language when there are sentences for it."""
    own = (hass.config.language or "en").split("-")[0]
    return list(dict.fromkeys(["en", own] if own in SENTENCES else ["en"]))


def write(config_dir: str, language: str) -> str:
    path = Path(config_dir) / "custom_sentences" / language / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(language), encoding="utf-8")
    return str(path)


async def async_install(hass: HomeAssistant) -> list[str]:
    """Write the sentences (English and Home Assistant's language), then have Assist read them again."""
    files = [await hass.async_add_executor_job(write, hass.config.config_dir, language) for language in languages(hass)]
    if hass.services.has_service("conversation", "reload"):
        try:
            await hass.services.async_call("conversation", "reload", {}, blocking=True)
        except Exception as err:  # noqa: BLE001 - the files are there; a restart reads them too
            _LOGGER.debug("conversation.reload failed: %s", err)
    return files
