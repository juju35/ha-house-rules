---
title: Key ideas
order: 3
icon: mdiLightbulbOnOutline
subtitle: Six ideas, and you know how House Rules thinks.
---

> [!SUMMARY]
> A **rule** is one small reflex of your home. You pick what it does (its type), on which device, and when it should hold back (at night, when nobody is home…). House Rules does the rest, and keeps working after a restart.

## A rule = one reflex

“Turn the kettle off after 5 minutes” is a rule. Each rule has a **type** (what it does) and a few options (on what, when). Each one gets its own on/off switch, a state sensor and a test button in Home Assistant.

> [!EXAMPLE]
> “Keep the fridge plug on” is a `keep_on` rule on `switch.fridge_plug`. Someone unplugs it by mistake: 10 seconds later it's back on.

## Rooms

Some rules work by room: “light the room the vacuum is in”. A room lists its lights, windows, presence sensor, shutters and naps — described once, used by every rule.

> [!EXAMPLE]
> Describe the Living room once (its ceiling light, its window, its presence sensor): the vacuum rule, the presence light and the shutters all use it.

## Shared conditions

Quiet hours, nobody home, alarm armed, vacation, nap: tick the ones a rule should respect (`respect`) instead of repeating them in every automation. During quiet hours, a rule only notifies — no light, no sound.

> [!EXAMPLE]
> Your “garage door open” rule respects `quiet_hours`: at 2:00 your phone gets the notification, but the hall light doesn't flash and wake everyone.

## Lights are shared fairly

A light is turned off only when no rule needs it any more, and never if it was already on before. The vacuum leaving a room where you switched the light on leaves it on.

> [!EXAMPLE]
> You're reading in the living room, lamp on. The robot vacuum goes through and leaves: your lamp stays on, because you turned it on, not the vacuum rule.

## Panel or YAML, your choice

Everything can be done in the panel. If you prefer a file, **Settings → Switch to YAML** writes `/config/house_rules.yaml`: edit it by hand or in the panel, the other side follows within seconds.

> [!EXAMPLE]
> Set up a rule in the panel, then open `house_rules.yaml`: it's there. Change its delay in the file: the panel shows the new value a few seconds later.

## Nothing is lost

Timers, alerts and attempts survive restarts. When a rule gives up (a plug that keeps cutting out), it tells you with a **repair** in Home Assistant.

> [!EXAMPLE]
> The kettle's 5-minute timer is at 3 minutes when Home Assistant restarts: once it's back, the timer goes on and the kettle still turns off on time.
