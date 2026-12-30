---
title: Words used
order: 9
icon: mdiAlphabeticalVariant
subtitle: The words of this guide and of the panel, in plain language.
---

> [!SUMMARY]
> The few words House Rules uses, in plain language, with an example each.

## Glossary

| Word | Meaning | Example |
|---|---|---|
| **Rule** | One reflex of your home, with its own on/off switch, state and test button. | “Turn the kettle off after 5 minutes” |
| **Type** | What a rule does: `keep_on`, `auto_off`, `cycle_done`… | `auto_off`: turns a plug off after a while |
| **Room** | A place described once (lights, windows, presence, shutters, naps) and used by every rule that works by room. | The Living room, as the robot vacuum names it |
| **Respect** | The shared conditions a rule holds back for: `quiet_hours`, `away`, `alarm`, `vacation`, `nap`, `calendar`. | A chime that respects `nap` stays silent during the little one's nap |
| **Quiet hours** | Hours when the rules that respect them only notify: no light, no sound. | 00:00 – 08:00 |
| **Away** | Every person of Home Assistant is away: the rules that respect it do nothing. | No presence light while the house is empty |
| **Vacation mode** | A switch that pauses the rules that respect `vacation`. | Turn it on before leaving: the rules that respect it pause until you're back |
| **Escalation** | What happens next if an alert goes on: a chime, then a critical notification. | Garage door open: the light flashes, after 10 minutes a critical notification |
| **Acknowledge** | Ends an alert: lights go back to how they were. | You saw the door is open and you're on your way |
| **Snooze** | Pauses a rule (or an alert) for a while. | No washing machine reminder for the next hour |
| **Pause** | Stops a rule for a while (30 min to a day); it comes back by itself, and the Journal says so. | Pause the doorbell chime for 2 h during a party |
| **Stepped back** | A rule waiting after you switched one of its devices by hand (`manual_backoff`). | You lit the hallway yourself: the rule leaves it on for 30 min |
| **All rules** | The master switch at the top of the panel: off, no rule acts. | Off while you rewire the plugs |
| **Suggestion** | A rule proposed from the habits of the house, created only if you choose. | “Turn Iron off after 1 h 00” |
| **Repair** | A message in **Settings → Repairs** of Home Assistant when a rule gives up or the file is invalid. | The fridge plug cut out 3 times in an hour |
| **Journal** | Everything the rules did, day by day. | “14:02 — kettle turned off after 5 min” |
| **Dry run** | A rule that only writes in the Journal what it would do. | `dry_run: true` while you check a new rule |
| **Energy saved** | An estimate of what plugs turned off by the rules would have used. | 8 W of standby, cut for 10 hours: 0.08 kWh |
| **Grid dimming** | Holding a device under a power while the grid operator asks for it, through a signal at the meter (§ 14a EnWG in Germany). | The wallbox charges at 4.2 kW from 18:05 to 19:53 |
| **Import** | Turns your existing automations into rules; the automations are turned off, never deleted. | Settings → Import → Analyze |
