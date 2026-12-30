---
title: Getting started
order: 2
icon: mdiRocketLaunchOutline
subtitle: Install House Rules and create your first rule, in ten minutes.
---

> [!SUMMARY]
> Install, add the integration, then create a first rule — by importing an automation you already have, or from a ready-made example. Ten minutes, no YAML: everything is done in the **House Rules** panel.

## 1. Install

In Home Assistant, open the Marketplace with the button below, click **Install**, then restart Home Assistant.

<p><a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&amp;repository=ha-house-rules&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Add to the Marketplace" width="230" height="40"></a></p>

Without the button: **Settings → Marketplace → Add from link**, paste `https://github.com/juju35/ha-house-rules`, type **Integration**.

## 2. Add the integration

<p><a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=house_rules"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add integration" width="230" height="40"></a></p>

A **House Rules** entry appears in the sidebar: that is the panel, where everything happens.

## 3. Describe your rooms (optional)

Only needed for the rules that work by room (presence lights, robot vacuum, shutters). **Rooms** tab → **Discover**: the rooms are created from your Home Assistant areas, with their lights, windows and sensors. Check them, then **Save**.

## 4. Create your first rule

Two ways:

- **Import** — **Settings** tab → **Import** → **Analyze**. House Rules recognises your existing automations and proposes the matching rules. Tick, import: the automations are turned off, never deleted.
- **From scratch** — the **+** button at the top of the panel asks what the house should do, then with which devices and which settings. It ends with a check, and the rule starts in *dry run*: the Journal says what it would do, and nothing is switched until you turn the dry run off (**Edit** on the rule). The [recipes](recipes.md) give you an example for each need.

> [!EXAMPLE]
> You already have an automation that turns the kettle off after 5 minutes. **Import → Analyze** can recognise it and propose an `auto_off` rule with the same plug and the same 5 minutes. Tick it, import: your automation is turned off, the rule takes over — and you get a **+15 min** button for free.

## 5. Check that it works

**Rules** tab → **Test** on your rule runs its action once. Then the **Activity** tab shows what is happening right now, and the **Journal** what happened.
