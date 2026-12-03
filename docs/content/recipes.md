---
title: Recipes
order: 4
icon: mdiChefHat
subtitle: A ready-made rule for each common need, to copy into the panel.
---

> [!SUMMARY]
> Each recipe below is a ready-made rule for a common need. Read what it does, copy the example into the panel and replace the device names with yours.

## How to use a recipe

1. In the **House Rules** panel, click **+**.
2. Choose the **type** shown on the recipe: an example appears.
3. Paste the recipe in its place.
4. Replace the entity ids (`switch.kettle`…) with yours, then **Save**.

> [!TIP]
> Writing `house_rules.yaml` by hand? Each recipe is one item of the `rules:` list: put a `- ` in front of its first line and indent the others by two spaces.

## Keep the fridge plug on

> Type in the panel: **`keep_on`**

A plug turned off by mistake (or by a power glitch) is turned back on after 10 seconds. After 3 failures in an hour, the rule gives up and creates a repair.

```yaml
id: fridge
type: keep_on
entity_id: [switch.fridge_plug, switch.freezer_plug]
```

## Turn the kettle off after 5 minutes

> Type in the panel: **`auto_off`**

Each time the plug is turned on, a timer starts. **+15 min** on the Activity tab or on the timers card gives you more time.

```yaml
id: kettle
type: auto_off
entity_id: switch.kettle
duration: "00:05:00"
```

## Flash a light when a door stays open

> Type in the panel: **`sensor_flash`**

After 2 minutes open, the hall night light flashes red and you get a notification; after 10 minutes, a critical notification. When the door closes, the light goes back to how it was. At night (quiet hours), only the notification.

```yaml
id: garage_door
type: sensor_flash
trigger: {entity_id: binary_sensor.garage_door, to: "on", for: "00:02:00"}
lights: [light.hall_night_light]
respect: [quiet_hours]
message: The garage door is open
escalation:
  - {after: "00:10:00", notify: critical}
```

## Know when the washing machine is done

> Type in the panel: **`cycle_done`**

The end of the cycle is detected from the plug's power. You get a notification, then a reminder every 30 minutes until the door is opened.

```yaml
id: washing_machine
type: cycle_done
power_entity: sensor.washing_machine_power
door: binary_sensor.washing_machine_door
reminder: "00:30:00"
message: The washing machine is done
```

## Power the dishwasher back on after a power cut

> Type in the panel: **`appliance_resume`**

If the plug cuts out in the middle of a programme, it is turned back on and a notification tells you at which percentage it stopped.

```yaml
id: dishwasher
type: appliance_resume
switch: switch.dishwasher_plug
progress: sensor.dishwasher_programme_progress
```

## Light the rooms the robot vacuum cleans

> Type in the panel: **`vacuum_follow`**

Needs your rooms ([step 3](#start)), named like the robot names them. The light of the room it enters turns on, the one it leaves turns off (unless it was already on), and everything goes off when it docks.

```yaml
id: vacuum_lights
type: vacuum_follow
vacuum: vacuum.robot
room_sensor: sensor.robot_current_room
```

## Send the robot home when a window is open

> Type in the panel: **`vacuum_guard`**

As soon as the robot is in a room whose window or door is open, it goes back to its base and you are notified.

```yaml
id: vacuum_guard
type: vacuum_guard
vacuum: vacuum.robot
room_sensor: sensor.robot_current_room
```

## Lights on presence in the hallway

> Type in the panel: **`presence_light`**

Light on when someone is there and it is dark, off 30 seconds after the hallway is empty. At night, only the night light, dimmed.

```yaml
id: hallway
type: presence_light
room: Hallway
dark_below: 50
slots:
  - {start: "22:00", end: "07:00", lights: [light.hallway_night_light], brightness: 20}
  - {start: "22:00", end: "07:00", lights: [light.hallway], off: true}
```

## Close the shutters at sunset, open them in the morning

> Type in the panel: **`cover_schedule`**

Closed at sunset, opened 10 minutes after sunrise but never before 7:00 on weekdays and 9:00 at weekends. A shutter moved by hand is left alone until the next evening.

```yaml
id: shutters
type: cover_schedule
covers: [cover.living_room, cover.kitchen]
close: {sunset: 0}
open: {sunrise: 10, not_before: "07:00", not_before_weekend: "09:00"}
```

## Cut the dishwasher on a water leak

> Type in the panel: **`leak_guard`**

On a leak, the dishwasher plug is cut (and kept off), the night light flashes and a critical notification goes out.

```yaml
id: kitchen_leak
type: leak_guard
sensors: [binary_sensor.sink_leak]
cut: [switch.dishwasher_plug]
lights: [light.hall_night_light]
```

## Ring when the front door opens

> Type in the panel: **`sensor_chime`**

A sound on the living room speaker, only during the day.

```yaml
id: door_chime
type: sensor_chime
trigger: {entity_id: binary_sensor.front_door}
media_player: media_player.living_room_speaker
media: media-source://media_source/local/chime.mp3
windows: [{start: "08:00", end: "21:00"}]
```

## Lock the door once it is closed

> Type in the panel: **`lock_guard`**

The door locks itself 30 seconds after it closes.

```yaml
id: front_lock
type: lock_guard
lock: lock.front_door
door: binary_sensor.front_door
```

## A wall button: light, movie scene, silence the alerts

> Type in the panel: **`button_press`**

One press toggles the living room light, a double press starts the movie scene, a long press stops the alerts ringing or flashing. In the rule editor, pick the button: the presses it sends are listed, click one to add it. The names are your device's own (Shelly here).

```yaml
id: living_button
type: button_press
button: event.living_button
presses:
  single_push:
    toggle: light.living_room
  double_push:
    scene: scene.movie
  long_push:
    ack: true
```

## A bedside button for the nap

> Type in the panel: **`button_press`**

A press starts or ends the bedroom's nap (its nap is an `input_boolean` in the Rooms tab); a long press pauses the hall's presence light for the evening, and a second long press brings it back. Here a Zigbee2MQTT remote, whose presses are `single` and `hold`.

```yaml
id: bedside_button
type: button_press
button: event.bedside_remote_action
presses:
  single:
    nap: Bedroom
  hold:
    pause: hall_presence
    for: "04:00:00"
```

Every option of every type: [the full reference](https://github.com/juju35/ha-house-rules#rule-types).
