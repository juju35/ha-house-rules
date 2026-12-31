---
title: Recipes
order: 4
icon: mdiChefHat
subtitle: A ready-made rule for each common need, to copy into the panel.
---

> [!SUMMARY]
> Each recipe below is a ready-made rule for a common need. Read what it does, copy the example into the panel and replace the device names with yours.

## How to use a recipe

1. In the **House Rules** panel, click **+**, then **Write in YAML**.
2. Paste the recipe in place of the example.
3. Replace the entity ids (`switch.kettle`…) with yours, then **Save**.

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

## Know when the washing machine will be done, and what it cost

> Type in the panel: **`cycle_done`**

After three cycles the rule knows how long one lasts: 10 minutes before the end, a notification; at the end, the cycle's length, energy and cost; every 30 cycles, a reminder to clean the filter.

```yaml
id: washing_machine_smart
type: cycle_done
power_entity: sensor.washing_machine_power
door: binary_sensor.washing_machine_door
reminder: "00:30:00"
price: 0.25
notify_before: "00:10:00"
maintenance_every: 30
maintenance_message: Time to clean the washing machine filter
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

Needs your rooms ([step 3](getting-started.md#3-describe-your-rooms-optional)), named like the robot names them. The light of the room it enters turns on, the one it leaves turns off (unless it was already on), and everything goes off when it docks.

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

On a leak, the dishwasher plug is cut (and kept off), the night light flashes and a critical notification goes out. A plug that cannot be reached is tried again until it is off. Don't leave this rule paused: it then does nothing.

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

One press toggles the living room light, a double press starts the movie scene, a long press stops the alerts ringing or flashing. In the wizard, pick the button: the presses it sends are listed, choose what each one does. The names are your device's own (Shelly here).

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

## Turn off the TV left in standby

> Type in the panel: **`standby_cut`**

The TV draws a few watts all night once switched off with the remote. After 20 minutes under 10 W, its plug is turned off; it comes back on at 7:00, or when someone comes home.

```yaml
id: tv_standby
type: standby_cut
plugs:
  - entity_id: switch.tv_plug
    power: sensor.tv_plug_power
below: 10
for: "00:20:00"
turn_on_at: "07:00"
on_arrival: true
```

## Don't trip the main breaker

> Type in the panel: **`load_shedding`**

Oven, kettle and heaters all at once: above 6 kW, the water heater is cut first, then the office heater. Once the house is back under 4.5 kW for 5 minutes, they come back one by one. On a red Tempo day, both stay off all day.

```yaml
id: load_shedding
type: load_shedding
power_entity: sensor.linky_apparent_power
max_power: 6000
restore_below: 4500
loads: [switch.water_heater, climate.office]
during:
  entity_id: sensor.tempo_today
  states: [red]
```

## See what eats the margin

> Type in the panel: **`load_shedding`**

A 9 kVA subscription: the power card shows what is left before it, split between the oven, the heat pump and the dishwasher. When the margin is gone, the water heater is shed first, then the tumble dryer is paused (not cut: it carries on where it stopped); under 7 kVA they come back one by one.

```yaml
id: power_margin
type: load_shedding
power_entity: sensor.linky_apparent_power
max_power: 9000
restore_below: 7000
loads:
  - switch.water_heater
  - entity_id: sensor.tumble_dryer_state
    mode: pause
    pause: button.tumble_dryer_pause
    resume: button.tumble_dryer_start
consumers: [sensor.oven_power, sensor.heat_pump_power, sensor.dishwasher_power]
```

## Heat the water with the sun

> Type in the panel: **`load_shedding`**

When the solar panels send at least 1.4 kW to the grid for 5 minutes, the water heater turns on; then the pool pump. When the house draws from the grid again, the last one turned on goes off — the water heater not before half an hour.

```yaml
id: solar_surplus
type: load_shedding
surplus_entity: sensor.grid_power
surplus_negative: true
surplus_loads:
  - {entity_id: switch.water_heater, power: 1200, min_on: "00:30:00"}
  - {entity_id: switch.pool_pump, power: 750}
```

## Dim the heat pump when the grid operator asks

> Type in the panel: **`grid_dimming`**

In Germany (§ 14a), the grid operator may ask a heat pump or a wallbox to draw less for a while. As soon as its signal is on and the heat pump draws more than 4.8 kW, the rule turns the dimming switch on, and tells you if the heat pump does not obey within a minute. The signal over, the switch goes off. Each signal is kept two years, with the power of every minute, to export from the **Load shedding** tab.

```yaml
id: grid_dimming
type: grid_dimming
groups:
  - name: Heat pump
    signal: binary_sensor.heat_pump_signal
    power: sensor.heat_pump_power
    command: switch.heat_pump_dimming
    limit: 4800
notify: notify.phone
```

## Someone at the door

> Type in the panel: **`doorbell`**

The doorbell rings: the TV pauses, the lights of the rooms where someone is flash blue for 10 seconds, and your phone shows who is at the door.

```yaml
id: doorbell
type: doorbell
trigger:
  entity_id: event.doorbell
pause: [media_player.living_room]
resume_after: "00:02:00"
rooms: [Living room, Office]
camera: camera.front_door
message: Someone at the door
```

## Freezer too warm or left open

> Type in the panel: **`cold_guard`**

Above −12° for 15 minutes, or the door open for 2 minutes: the kitchen light flashes and your phone gets an alert. Still too warm half an hour later: a critical notification. Your phone's **Acknowledge** button stops it.

```yaml
id: freezer
type: cold_guard
temperature: sensor.freezer_temperature
above: -12
for: "00:15:00"
door: binary_sensor.freezer_door
door_for: "00:02:00"
lights: [light.kitchen]
escalation:
  - after: "00:30:00"
    notify: critical
```

## Lights on while you're away

> Type in the panel: **`presence_sim`**

While **Vacation mode** is on, between 18:00 and 23:30, the lights do what they did a week before, give or take 15 minutes. **Test** writes today's plan in the Journal, and the **Presence simulation** card shows from afar what really happened. It only turns off the lights it turned on: one already on, or that you turn on again yourself, stays on. As soon as the simulation has to stop (you are back), it lights nothing more, and turns its lights off within a minute.

```yaml
id: away_lights
type: presence_sim
lights: [light.living_room, light.kitchen, light.bedroom]
windows:
  - {start: "18:00", end: "23:30"}
```

## Lights on while you're away, as you really live

> Type in the panel: **`presence_sim`**

Instead of replaying one evening, the lights follow your habits of the same weekday over the last 4 weeks, each period moved and stretched a little, drawn anew every evening.

```yaml
id: away_lights_learned
type: presence_sim
lights: [light.living_room, light.kitchen, light.bedroom]
mode: learned
weeks: 4
jitter: "00:20:00"
duration_jitter: 25
```

## Let me switch the hallway light myself

> Type in the panel: **`presence_light`**

The hallway lights itself on presence. Switch the light by hand and the rule leaves it alone for half an hour.

```yaml
id: hallway_hands_off
type: presence_light
room: Hallway
manual_backoff: "00:30:00"
```

## Did I leave the iron on?

> Type in the panel: **`departure_check`**

Two minutes after the last person left, your phone lists what is still on, open or unlocked. **Fix it** turns off the iron, locks the door and closes the garage; a window can only be listed.

```yaml
id: leaving_home
type: departure_check
watch:
  - switch.iron
  - binary_sensor.kitchen_window
  - lock.front_door
  - cover.garage_door
delay: "00:02:00"
```

Every option of every type: [the full reference](https://github.com/juju35/ha-house-rules#rule-types).
