---
title: The panel
order: 5
icon: mdiViewDashboardOutline
subtitle: A tour of the House Rules page in the sidebar, tab by tab.
---

> [!SUMMARY]
> The **House Rules** page of the sidebar holds everything. **Activity** shows what is happening now, **Rules** lists your rules, **Journal** tells you what happened — the first place to look when something surprised you.

Seven tabs, from left to right — eight with a load shedding rule watching a limit, or a grid dimming rule. At the top, the **All rules** switch pauses every rule at once (and back on, they all act again). The panel follows your Home Assistant theme; this guide too.

The picture at the top changes with the tab, and it is not only decoration: it shows how things are right now. On **Activity**, the lamp is lit when a rule lit one and the sink leaks when a leak is found; on **Rooms**, the rooms with a light on are lit; on **Rules**, a lever down is a family of rules switched off; on **YAML**, a green check means your configuration is valid.

## Activity

What is happening now: alerts (acknowledge, snooze), tonight's presence simulation, the appliances running a cycle (their estimated end, energy, cost and next maintenance), running timers and plugs in standby counting down (+15 min, turn off — after a restart, a badge says they were restored), rooms lit by presence, and the state of every rule (**Resume** one that is paused or stepped back).

![Activity tab](shot:panel-activity|700)

### While the presence simulation runs

The picture at the top becomes the house, its windows lit as your lights really are. Each room has its line: done, planned, or not done and why. A light that does not answer is asked again by itself; **Retry** asks at once. Until noon, *Last night* says what was missed, and **History** opens the last seven evenings.

![Activity tab, a presence simulation running](shot:panel-simulation|700)

> [!EXAMPLE]
> *1 to check* at the top: the office lamp gives no answer. Its plug was switched off at the wall; once it is back on, the rule lights it by itself.

## Load shedding

Shown once a load shedding rule has a limit (`max_power`). Today's power against the limit, with the margin now; the journal of the day — the loads still off (shed, or paused for an appliance that can wait), and those that came back, after how long; and three figures: the loads shed today, the **trips avoided** (a shedding that brought the house back under the limit before the breaker cut it) and the day's peak. The loads are shed in your priority order once the margin is gone, and come back one by one, never two at once.

![Load shedding tab](shot:panel-power|700)

> [!EXAMPLE]
> The oven and the dryer run while the water heater warms up: the margin drops to zero, the water heater is shed and the journal shows when, and how high the power went. An hour later it is back, with « 52 min off ».

### When the grid operator asks for less

With a `grid_dimming` rule, the tab starts with its groups: each one against its limit, whether it is dimmed, and since when. **Proof** counts the signals of the last two years, those complied with and those where a group stayed above its limit too long; **Export** saves those of the year as a CSV file, one line per minute, to hand to the grid operator; **All years** saves a zip with a file for each year. Below, the last signals: how much the group drew before, how long the signal lasted, and how long it took to go under the limit.

![Load shedding tab with a grid operator's signal](shot:panel-dimming|700)

> [!EXAMPLE]
> *Above the limit · asked again at 14:30* next to the battery: it was told to draw less and does not yet. The rule asks again by itself; if it lasts, you get a notification and the signal is marked **Late**.

## Rules

Your rules in a table, sorted by type: each with its type and its state. The buttons above keep one type only. Switch one on or off, **Test** it, **Pause** it for 30 min to 24 h (or **Resume** it), **Edit** it. **+** at the top creates a new one. Under each rule, how many times it acted and the energy it saved; a rule in dry run carries a *Dry run* badge.

![Rules tab](shot:panel-rules|700)

### Creating a rule

**+** opens the wizard. Four steps: the **need** (search it, or pick what was spotted in your house), the **devices**, the **settings**, the **check**. The rule reads as a sentence all along; click one of its words to go to that setting. Beside it, what your entities say right now, so that a wrong one shows before you save.

![The wizard, first step](shot:panel-wizard|700)

At the last step, name the rule and keep **Dry run** on to try it: the Journal says what it would do, and nothing is switched. Turn it off later with **Edit**. If something is missing, the bar at the bottom names it.

Two needs show you more:

- **Look as if someone were home** plays tonight's evening before you save. Move the slider: the house at the top lights up as it would. **Draw again** shows what another evening could be, and the lights without history are named. If vacation mode is off, turn it on from there.
- **Turn an appliance off after a delay** shows its last uses, and how many the delay would have cut short.

![The wizard, a presence simulation](shot:panel-wizard-simulation|700)

> [!EXAMPLE]
> The kettle: **+**, *Turn an appliance off after a delay*, pick the plug, 5 minutes. The chart says *1 use out of 8 would have been cut short*: take 15 minutes instead, then save.

### Editing a rule

**Edit** opens the sheet of the rule: its settings on one page, with its sentence and its YAML beside. What the page does not show is kept as written, and named under *More options*. **Write in YAML**, here or in the wizard, opens the text editor.

To leave without saving, click **Rules** or any other tab: the Rules tab always opens on the list.

![The sheet of a rule](shot:panel-rule-edit|700)

## Rooms

The rooms are listed on the left; pick one to see its sheet: its lights, windows and doors, presence and light level, shutters, naps. On a phone the sheet is under the list, and picking a room goes to it. **Discover** fills them from your areas. Pick a rule under *Used by* to edit it. If the rooms changed elsewhere while you edit them (in `house_rules.yaml`, say), the bar at the bottom tells you before you save.

![Rooms tab](shot:panel-rooms|700)

## Journal

Everything the rules did, day by day, searchable — and what they did not do, with the reason (**Not done**), and the pauses (**Pauses**: paused, resumed, stepped back, master switch). The first place to look when something surprised you. Beside the list (above it on a phone): the search, today's runs, the alerts, the failures, the actions in all and the energy saved.

![Journal tab](shot:panel-journal|700)

## Suggestions

Rules proposed from the habits of the house over the last 30 days, read again each night (or now, with **Analyze now**): a plug you always turn off about the same time after switching it on, a plug that draws standby power all night, the robot vacuum lighting its way once your rooms are described. Each comes with what was seen and its YAML. **Create the rule** opens it in the wizard, filled in; **Ignore** never proposes it again. Nothing is created without you.

![Suggestions tab](shot:panel-suggestions|700)

## YAML

The whole configuration as one YAML document, for those who prefer it — `house_rules.yaml` as written, or the configuration the integration stores when there is no file.

1. Edit the document. The band on top counts the lines changed; the **Plan** beside the editor lists what the document holds — each setting, each room, each rule (by its id, with its type): click one to go to it in the editor.
2. Press **Check**. Nothing is saved: **Before applying** lists what is wrong (where, and why — click an error to go to its line) or what changes, one line per option, old → new. A secret stays hidden.
3. Press **Apply**, then confirm. The file keeps a `.bak` copy and only the rules that changed restart. **Discard** goes back to the saved document.

**Copy**, **Export** (downloads `house_rules.yaml`) and **Import** (puts a file in the editor and checks it, nothing applied before **Apply**) sit above the editor.

> [!EXAMPLE]
> Change `delay: "00:00:10"` to `delay: "00:00:30"` in the `fridge_plugs` rule, press **Check**: *Before applying* shows `rules.fridge_plugs.delay  00:00:10 → 00:00:30`. **Apply**, confirm: only that rule restarts.

![YAML tab](shot:panel-yaml|700)

## Settings

Quiet hours, default notification target, alarm, vacation mode, buttons on notifications, a notification when a pause ends, the calendars of the calendar condition, the Assist sentences (one button writes them), the import, and where the configuration is stored.

![Settings tab](shot:panel-settings|700)
