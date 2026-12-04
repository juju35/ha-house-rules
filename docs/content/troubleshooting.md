---
title: Troubleshooting
order: 10
icon: mdiLifebuoy
subtitle: The usual cases, and what to do.
---

> [!SUMMARY]
> Something didn't happen, or happened when it shouldn't? Look at the rule's state on the **Rules** tab, then at the **Journal**: they say why. Below, the usual cases.

## A rule does nothing

Look at its state on the Rules tab (or `sensor.<rule>_state`): *snoozed*, *disabled*, or paused by a condition — the `blocked_by` attribute says which (quiet hours, nobody home, alarm, vacation, nap, your own `conditions`). Then **Test** runs its action regardless.

## It worked during the day but not at night

The rule respects `quiet_hours`: during those hours it only notifies. Change the hours in Settings, or untick the condition on the rule.

## A rule is in the *failed* state

It gave up after too many attempts (a plug that keeps cutting out, an appliance that won't restart) and created a repair. Fix the cause, then **Cancel** on the rule makes it try again. For a plug rule, a plug that stays on again for a minute (turned on by hand, or back after a restart) leaves the *failed* state by itself.

## The vacuum's lights don't follow it

The room names must be exactly the ones the robot's current-room sensor reports. Look at that sensor's state, then rename the room, or add the robot's name in the room's `aliases`.

## A light was turned off when it shouldn't have been

The **Journal** shows which rule did it and why. A light already on before a rule claimed it is never turned off by that rule.

## The panel says house_rules.yaml is invalid

The last valid configuration keeps running and a repair points to the faulty line. Fix the file (or the YAML tab); editing in the panel resumes on its own.

## My button does nothing

The press names must be exactly the ones the device sends: look at the button's `event` entity (attribute `event_type` after a press, the list in `event_types`) — or pick the button in the rule editor, which lists them. For a ZHA remote, listen to `zha_event` and watch its `command` in **Developer tools → Events**. The **Journal** shows each press, and *skipped* when a condition paused the rule. With a Zigbee2MQTT `action` sensor, the same press twice in a row is seen only if the sensor goes back to empty in between (Z2M's default); otherwise prefer the button's `event` entity. A `nap` press only works on a room whose nap is an `input_boolean` or a `switch`.

## I imported my automations, now what?

They were turned off, not deleted: once the rules do the job, delete the automations yourself. If something is missing, turn the automation back on.

## Still stuck?

[Open an issue](https://github.com/juju35/ha-house-rules/issues), with the diagnostics (**Settings → Devices & services → House Rules → Download diagnostics**).
