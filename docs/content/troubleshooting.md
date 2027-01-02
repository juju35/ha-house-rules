---
title: Troubleshooting
order: 10
icon: mdiLifebuoy
subtitle: The usual cases, and what to do.
---

> [!SUMMARY]
> Something didn't happen, or happened when it shouldn't? Look at the rule's state on the **Rules** tab, then at the **Journal**: they say why. Below, the usual cases.

## A rule does nothing

Look at its state on the Rules tab (or `sensor.<rule>_state`): *snoozed*, *stepped back*, *disabled*, or paused by a condition — the `blocked_by` attribute says which (the master switch, quiet hours, nobody home, alarm, vacation, nap, your own `conditions`). The Journal's **Not done** filter lists what it did not do, with the reason. Then **Test** runs its action regardless.

## The rule says *Stepped back*

It has `manual_backoff`: one of its devices was switched by hand (the Journal says which, and until when). It acts again by itself after that time; **Resume** ends it now. With `manual_from: physical`, only the device's own button counts, not the app.

## Assist doesn't understand me

House Rules gives Assist its intents; the sentences live in `config/custom_sentences/<language>/house_rules.yaml`. **Settings → Assist → Add the Assist sentences** writes them for English and your language (en, fr, de, es, it, nl); for another language, write the file on the README's model. Say a part of the rule's name, as written in the panel.

## clean_rooms says *door closed* for a room I want cleaned

The room's `door` sensor reads closed (`off`). Open the door, or call the action with `skip_closed: false`. A room with no `area` is always left out: the robot is sent by area, once its segments are mapped to areas in Home Assistant.

## *Stepped back* although nobody touched the plug

A device reporting its state long after House Rules switched it (more than 15 seconds) looks like a change by hand. Set `manual_from: user` on the rule: only a change from the app or a dashboard then counts. A `keep_on` rule already works that way, so a plug that cuts out by itself is turned back on as usual.

## I switched every rule off, and the leak appliance stayed off

That's on purpose: the **All rules** switch ends the alerts running (lights, sounds), but what a leak cut stays cut until the leak is gone, for safety. Turn it back on yourself once the floor is dry.

## No estimated end for my washing machine

The rule needs three finished cycles to learn their length, and a power sensor (`power_entity`) to see a cycle start. A cycle shorter than twice `done_for` doesn't count. Until then, the Activity tab says how many it has learnt.

## The Suggestions tab is empty

It reads the recorder's last 30 days: a plug needs at least 8 similar on-times, or 10 nights of standby on its power sensor (on the same device). Plugs a rule already drives are left out, and so are the suggestions you ignored. **Analyze now** reads it again.

## It worked during the day but not at night

The rule respects `quiet_hours`: during those hours it only notifies. Change the hours in Settings, or untick the condition on the rule.

## A rule is in the *failed* state

It gave up after too many attempts (a plug that keeps cutting out, an appliance that won't restart) and created a repair. Fix the cause, then **Cancel** on the rule makes it try again. For a plug rule, a plug that stays on again for a minute (turned on by hand, or back after a restart) leaves the *failed* state by itself.

## The vacuum's lights don't follow it

The room names must be exactly the ones the robot's current-room sensor reports. Look at that sensor's state, then rename the room, or add the robot's name in the room's `aliases`.

## A light was turned off when it shouldn't have been

The **Journal** shows which rule did it and why. A light already on before a rule claimed it is never turned off by that rule.

## The lights are slow to come on with presence

Two options of the rule make them wait. `transition` is a fade, in seconds: at `10`, the light takes ten seconds to reach its brightness. `on_after` is how long someone must be there before anything turns on. For a light that comes on fast and still goes off slowly, use a short `transition` and a long `transition_off`, and remove `on_after`.

## The panel says house_rules.yaml is invalid

The last valid configuration keeps running and a repair points to the faulty line. Fix the file (or the YAML tab); editing in the panel resumes on its own.

## The chime makes no sound

Look at the **Journal**: *failed* means the speaker stayed unavailable, or the rule's `script` no longer exists (renamed or deleted). Use `media` to play a sound file without a script. A speaker that Home Assistant shows as off, such as a HomePod, is given 10 seconds to turn on, then the sound is played anyway, at its current volume. That wait happens once: the next sounds are played at once, until Home Assistant restarts.

## My button does nothing

The press names must be exactly the ones the device sends: look at the button's `event` entity (attribute `event_type` after a press, the list in `event_types`) — or pick the button in the wizard, which lists them. For a ZHA remote, listen to `zha_event` and watch its `command` in **Developer tools → Events**. The **Journal** shows each press, and *skipped* when a condition paused the rule. With a Zigbee2MQTT `action` sensor, the same press twice in a row is seen only if the sensor goes back to empty in between (Z2M's default); otherwise prefer the button's `event` entity. A `nap` press only works on a room whose nap is an `input_boolean` or a `switch`.

## The Journal says *Dry run* and nothing happens

The rule has `dry_run: true`: it only logs what it would do. A rule made with the wizard starts that way. **Edit** the rule and turn **Dry run** off (or remove the line from its YAML).

## A device kept on is marked *failed*

The rule asked for it several times over a few minutes, and it stayed off or went back off each time. Turn it on from its own app or its button: if it doesn't stay on there either, the device is at fault (a filter or cover to check, a tripped safety, a plug to unplug for a minute). Once it stays on for a minute it leaves the failures by itself; **Cancel** makes the rule try again at once.

## My notifications have no buttons

The buttons are a Companion app feature: other notification services ignore them. Check *Buttons on notifications* in Settings, and that the rule has no `notify_actions: false`. Only alert rules have buttons (light alert, leak, end of cycle, cold guard, departure check, load shedding).

## The presence simulation lights at random times

It replays the recorder's history of `days_back` days before; when Home Assistant has no history for that day (the recorder keeps 10 days by default, or the lights were excluded from it), it picks a random period in each window instead. **Test** writes today's plan and where it comes from (`history` or `random`) in the Journal.

## A light of the presence simulation did not come on

The Activity tab and the card say why. **Unreachable**: Home Assistant has lost the device (a plug switched off, a flat battery, a bulb cut at the wall); the rule lights it as soon as it is back. **No answer**: the device was asked and stayed off; it is asked again after 1, 2, 5, then every 10 minutes until its period ends, or at once with **Retry**. A light someone turned off by hand is left alone until its next period.

## The presence simulation turned off a light I had just turned on

It leaves on the lights you turn on yourself, with one exception: a light turned on at its **wall switch** less than 15 seconds after the simulation asked for it. Home Assistant can't tell your press from the lamp answering late, even when the lamp first reported an error, so the simulation takes the light as its own and turns it off at the end of its period. From the app or a dashboard, it is always yours.

## Load shedding cut a load that was already off

It doesn't: a load already off is skipped, and never turned on when the power comes back. One turned back on by hand while shed is no longer the rule's (the Journal says *taken back*). On a red day, **Fix it** or **Cancel** turns everything back on until the day ends: the rule doesn't cut it again. A device that doesn't answer is tried again a minute later, and the next load is cut meanwhile. Switching the rule off, or deleting it, turns its cut loads back on.

## The grid operator's signal is on and a group is not dimmed

If it says **Under the limit**, there is nothing to do: the group is told only when it goes above. **Power not measured** means its power sensor gives no value: the group was told all the same. **Above the limit** means it was told and does not obey: check that the command (the switch or the number) really acts on the device. A number set in amperes needs its `value`. **Given back** means the rule was cancelled, or reached its `max_duration`: the group is dimmed again at the next signal.

## A signal is not marked Complied

**Late**: the group stayed above its limit for a minute or more, once at least. **Given back**: the rule was cancelled, switched off or edited out before the end of the signal. **Above the limit**: the signal was too short for the group to obey. **Power not measured**: the power sensor gave no value for more than a tenth of the signal, so nothing proves it. The export shows each minute.

## I imported my automations, now what?

They were turned off, not deleted: once the rules do the job, delete the automations yourself. If something is missing, turn the automation back on.

## A notification button does nothing

A button only answers an alert that is still on: once it has ended (the fridge closed, someone back home), a tap does nothing. **Snooze** and **Fix it** also need the Companion app to be signed in with an administrator; anyone can **Acknowledge**. The Journal lists a refused tap as *skipped*, with the reason.

## The YAML tab refuses `!secret` or `!include`

Without `/config/house_rules.yaml`, the YAML tab saves the configuration in the integration's storage, which keeps values only: a `!secret` would be stored resolved, the secret in clear. **Check** shows the line that holds it. Write the value itself, or use **Settings → Switch to YAML** first: in the file, `!secret` and `!include` work anywhere.

## Still stuck?

[Open an issue](https://github.com/juju35/ha-house-rules/issues), with the diagnostics (**Settings → Devices & services → House Rules → Download diagnostics**).
