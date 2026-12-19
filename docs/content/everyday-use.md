---
title: Everyday use
order: 7
icon: mdiHandBackRightOutline
subtitle: The everyday gestures — stop an alert, pause a rule, go on holiday.
---

> [!SUMMARY]
> The everyday gestures, in one table: stop an alert, pause a rule, give a timer more time, go on holiday.

## I want to…

| I want to… | How |
|---|---|
| Stop an alert | **Acknowledge** on the Activity tab or the overview card (or the `button.house_rules_acknowledge_alerts` button) |
| Pause a rule for a while | **Pause** on its row of the Rules tab, then 30 min to 24 h (**Resume** ends it early); or the `house_rules.snooze` action, or Assist. An alert in progress has its own **Snooze 15 min** on the Activity tab |
| Pause every rule at once | The **All rules** switch at the top of the panel (`switch.house_rules_all_rules`) |
| Let me switch a light myself without the rule undoing it | `manual_backoff` on the rule: it steps back for that long; **Resume** ends it |
| Know when the washing machine will be done | The Activity tab shows its estimated end once it has learnt three cycles; ask Assist “is the washing machine done?” |
| Get rules made for my house | The **Suggestions** tab: **Create the rule** or **Ignore** |
| Be told when a pause is over | Tick *Notify when a pause ends* in Settings |
| Talk to House Rules | **Settings → Assist → Add the Assist sentences**, then ask “is the washing machine done?” |
| Vacuum every room but the closed ones | Give the rooms their `area` and `door`, then call `house_rules.clean_rooms` with your robot: closed rooms and rooms having their nap are left out |
| Switch a rule off | Its switch on the Rules tab, or `switch.<rule>_enabled` on a dashboard |
| Keep a timed plug on longer | **+15 min** on the Activity tab or the timers card (open to every user) |
| Keep the TV in standby a little longer | Its countdown is on the Activity tab and the timers card: **+15 min** |
| Go on holiday | **Vacation mode** in Settings (`switch.house_rules_vacation_mode`): the rules that respect `vacation` pause |
| Silence the house at night | **Quiet hours** in Settings, and tick `quiet_hours` on the rules concerned |
| Answer an alert from my phone | The notification's buttons (Companion app): **Acknowledge**, **Snooze 15 min**, **Fix it** |
| Try a rule before trusting it | `dry_run: true` on the rule: the Journal shows what it would do, nothing is done |
| Pause rules on bank holidays | Pick the calendar in **Settings → Calendars**, and tick `calendar` on the rules concerned |
| Use it in my own automations | The `house_rules_fired` event on every run, and the `house_rules.*` actions |

> [!EXAMPLE]
> Leaving for a week? Turn on **Vacation mode** in Settings. The washing machine reminders and the presence lights pause (if they respect `vacation`), but the leak guard and the fridge plug keep watching. Back home, turn it off.
