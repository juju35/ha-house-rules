---
title: Cards
order: 6
icon: mdiCardsOutline
subtitle: The House Rules cards and how to add them to a dashboard.
---

> [!SUMMARY]
> Five cards come with House Rules, nothing to install: add them like any card (edit a dashboard → **Add card** → search for *House Rules*).

## Which card?

| Card | Best for |
|---|---|
| **Overview** | A dedicated view: the alerts, then a tile per type of rule |
| **Mini** | The home dashboard: just the header and its status |
| **Timers** | The kitchen tablet: the running timers, with +15 and turn off |
| **Activity** | Understanding what the rules do |
| **Power margin** | Seeing how much is left before the breaker trips, and what was shed |

On every card, the round button at the top right opens the panel on the matching tab. Only administrators see it, like the panel.

## Overview

Alerts with their **Acknowledge** button, then a tile per type of rule.

![Overview card](shot:card|368)

```yaml
type: custom:house-rules-card
```

## Mini

Just the header and its status; the corner button unfolds it.

![Mini card](shot:card-mini|368)

```yaml
type: custom:house-rules-mini-card
```

## Timers

A ring per running timer, with **+15** and turn off — plugs in standby counting down to their cut too (**+15** gives the TV more time, turn off cuts it now).

![Timers card](shot:card-timers|368)

```yaml
type: custom:house-rules-timers-card
```

> [!EXAMPLE]
> Put the timers card on the kitchen tablet: when the kettle's timer runs, anyone can give it 15 more minutes with one tap.

## Activity

The latest runs, with filters.

![Activity card](shot:card-activity|368)

```yaml
type: custom:house-rules-activity-card
```

## Power margin

How much is left before the subscribed power of a load shedding rule (in kVA with an apparent power meter), the biggest consumers on a stacked bar, then the loads shed now in your priority order — when, what they drew, and the power under which they come back. An appliance put in pause (`mode: pause`) shows « Paused at … · resumes by itself »: House Rules starts it again once there is room. **Resume everything** turns them all back on (administrators); **Priorities** opens the Rules tab, where the order of the loads is set.

![Power margin card](shot:card-power|368)

```yaml
type: custom:house-rules-power-card
```

> [!EXAMPLE]
> On the hallway tablet: the oven is on, the margin turns amber at 1.6 kVA left; the water heater was shed at 18:42 and comes back once the house is under 7 kVA.

With several load shedding rules, pick one with `rule: <its id>`.
