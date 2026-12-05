---
title: The panel
order: 5
icon: mdiViewDashboardOutline
subtitle: A tour of the House Rules page in the sidebar, tab by tab.
---

> [!SUMMARY]
> The **House Rules** page of the sidebar holds everything. **Activity** shows what is happening now, **Rules** lists your rules, **Journal** tells you what happened — the first place to look when something surprised you.

Six tabs, from left to right. The panel follows your Home Assistant theme; this guide too.

## Activity

What is happening now: alerts (acknowledge, snooze), running timers and plugs in standby counting down (+15 min, turn off), rooms lit by presence, and the state of every rule.

![Activity tab](shot:panel-activity|700)

## Rules

Your rules by type. Switch one on or off, **Test** it, click it to edit it. **+** at the top creates a new one. Under each rule, how many times it acted and the energy it saved; a rule in dry run carries a *Dry run* badge.

![Rules tab](shot:panel-rules|700)

### Editing a rule

A rule is a few lines of YAML, checked when you save. The type picker fills in an example for a new rule.

![Editing a rule](shot:panel-rule-edit|700)

## Rooms

One card per room: its lights, windows and doors, presence and light level, shutters, naps. **Discover** fills them from your areas.

![Rooms tab](shot:panel-rooms|700)

## Journal

Everything the rules did, day by day, searchable. The first place to look when something surprised you. At the top: today's runs, the alerts, the failures, the actions in all and the energy saved.

![Journal tab](shot:panel-journal|700)

## YAML

The whole configuration as a file, for those who prefer it. Saving checks everything first and keeps a backup.

![YAML tab](shot:panel-yaml|700)

## Settings

Quiet hours, default notification target, alarm, vacation mode, buttons on notifications, the calendars of the calendar condition, the import, and where the configuration is stored.

![Settings tab](shot:panel-settings|700)
