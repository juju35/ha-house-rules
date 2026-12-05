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

Quiet hours, nobody home, alarm armed, vacation, nap, a calendar event: tick the ones a rule should respect (`respect`) instead of repeating them in every automation. During quiet hours, a rule only notifies — no light, no sound.

> [!EXAMPLE]
> Your “garage door open” rule respects `quiet_hours`: at 2:00 your phone gets the notification, but the hall light doesn't flash and wake everyone.

The **calendar** condition reads the calendars chosen in Settings: while one of their events is running (only those whose title matches, if you set a filter), the rules that respect `calendar` hold back.

> [!EXAMPLE]
> Pick your bank holidays calendar in Settings: on those days, the rules that respect `calendar` — the shutters' weekday wake-up, say — take the day off.

## Try a rule without risk

Add `dry_run: true` to a rule: it does nothing, but the **Journal** shows what it would have done, marked *Dry run*. Once you're happy, remove the line: the rule starts afresh and acts for real (what it would have done is forgotten). A rule put in dry run first gives back what it holds, such as the loads it shed.

> [!EXAMPLE]
> You just imported your automations. Set the new load-shedding rule in dry run for a few days: the Journal shows when it would have cut the water heater, and nothing is cut.

## Answer from the notification

On the Companion app, alert notifications carry buttons: **Acknowledge**, **Snooze 15 min**, and **Fix it** where the rule can put things right. Untick *Buttons on notifications* in Settings to remove them.

> [!EXAMPLE]
> You've left, and your phone says the iron is still on: tap **Fix it**, the plug is turned off.

## What the rules did for you

Each rule counts what it did, shown on its row in the Rules tab. Plugs turned off in standby also count the energy they would have used: the Journal tab shows the total, and `sensor.house_rules_energy_saved` can go on your Energy dashboard. It's an estimate.

> [!EXAMPLE]
> “Turn off the TV left in standby”: 41 actions · 6.20 kWh saved.

## Lights are shared fairly

A light is turned off only when no rule needs it any more, and never if it was already on before. The vacuum leaving a room where you switched the light on leaves it on.

> [!EXAMPLE]
> You're reading in the living room, lamp on. The robot vacuum goes through and leaves: your lamp stays on, because you turned it on, not the vacuum rule.

## Notify Hub

If you use [Notify Hub](https://github.com/juju35/ha-notify-hub) and set no notification target, House Rules sends its notifications there, filed under House Rules, one topic per rule: the hub decides who gets them.

## Panel or YAML, your choice

Everything can be done in the panel. If you prefer a file, **Settings → Switch to YAML** writes `/config/house_rules.yaml`: edit it by hand or in the panel, the other side follows within seconds.

> [!EXAMPLE]
> Set up a rule in the panel, then open `house_rules.yaml`: it's there. Change its delay in the file: the panel shows the new value a few seconds later.

## Nothing is lost

Timers, alerts and attempts survive restarts. When a rule gives up (a plug that keeps cutting out), it tells you with a **repair** in Home Assistant.

> [!EXAMPLE]
> The kettle's 5-minute timer is at 3 minutes when Home Assistant restarts: once it's back, the timer goes on and the kettle still turns off on time.
