---
title: Cards
order: 6
icon: mdiCardsOutline
subtitle: The House Rules cards and how to add them to a dashboard.
---

> [!SUMMARY]
> Four cards come with House Rules, nothing to install: add them like any card (edit a dashboard → **Add card** → search for *House Rules*).

## Which card?

| Card | Best for |
|---|---|
| **Overview** | A dedicated view: the alerts, then a tile per type of rule |
| **Mini** | The home dashboard: just the header and its status |
| **Timers** | The kitchen tablet: the running timers, with +15 and turn off |
| **Activity** | Understanding what the rules do |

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
