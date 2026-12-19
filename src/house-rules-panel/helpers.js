// Shared with the cards module (loaded first by the panel): scene, icons, tones, labels of types/states/results.
export const hrs = () => window.__houseRulesShared;
export const hrpEsc = (text) => hrs().esc(text);
export const HRP_TYPES = [
  'keep_on',
  'auto_off',
  'standby_cut',
  'load_shedding',
  'sensor_flash',
  'sensor_chime',
  'doorbell',
  'appliance_resume',
  'cycle_done',
  'cold_guard',
  'vacuum_follow',
  'vacuum_guard',
  'presence_light',
  'presence_sim',
  'lock_guard',
  'departure_check',
  'leak_guard',
  'cover_schedule',
  'button_press',
];
export const HRP_RESULT_TONE = { ok: 'green', skipped: 'grey', active: 'red', failed: 'red', dry: 'blue' };
// Templates of a new rule, one per type (YAML, edited before saving).
export const HRP_TEMPLATES = {
  keep_on: 'id: my_plug\ntype: keep_on\nentity_id: switch.my_plug\ndelay: "00:00:10"\nmax_attempts: 3\n',
  auto_off: 'id: kettle\ntype: auto_off\nentity_id: switch.kettle\nduration: "00:05:00"\n',
  sensor_flash:
    'id: door_alert\ntype: sensor_flash\ntrigger:\n  entity_id: binary_sensor.door\n  to: "on"\n  for: "00:02:00"\nlights: [light.hall]\ncolor: [255, 0, 0]\nrespect: [quiet_hours]\nescalation:\n  - after: "00:05:00"\n    notify: critical\n',
  sensor_chime:
    'id: door_chime\ntype: sensor_chime\ntrigger:\n  entity_id: binary_sensor.front_door\nmedia_player: media_player.living_room\nmedia: media-source://media_source/local/chime.mp3\nvolume: 0.4\nwindows:\n  - {start: "09:00", end: "21:00"}\n',
  appliance_resume:
    'id: dishwasher\ntype: appliance_resume\nswitch: switch.dishwasher\nprogress: sensor.dishwasher_progress\nmax_attempts: 2\n',
  cycle_done:
    'id: washing_machine\ntype: cycle_done\npower_entity: sensor.washing_machine_power\ndone_below: 3\ndone_for: "00:03:00"\ndoor: binary_sensor.washing_machine_door\nreminder: "00:30:00"\n',
  vacuum_follow: 'id: vacuum_lights\ntype: vacuum_follow\nvacuum: vacuum.robot\nroom_sensor: sensor.robot_current_room\ntransition: 10\n',
  vacuum_guard: 'id: vacuum_guard\ntype: vacuum_guard\nvacuum: vacuum.robot\nroom_sensor: sensor.robot_current_room\n',
  presence_light:
    'id: hall_presence\ntype: presence_light\nroom: Hall\ndark_below: 30\non_after: 2\noff_delay: "00:00:30"\nslots:\n  - {start: "22:00", end: "07:00", brightness: 20}\n',
  lock_guard: 'id: front_lock\ntype: lock_guard\nlock: lock.front_door\ndoor: binary_sensor.front_door\nlock_after: "00:00:30"\n',
  leak_guard:
    'id: kitchen_leak\ntype: leak_guard\nsensors: [binary_sensor.sink_leak]\ncut: [switch.dishwasher]\nlights: [light.hall]\n',
  cover_schedule:
    'id: living_covers\ntype: cover_schedule\nroom: Living room\nclose:\n  sunset: "00:15:00"\n  not_before: "19:00"\nopen:\n  sunrise: "00:10:00"\n  not_before: "07:00"\n  not_before_weekend: "09:00"\nhot_above: 24\noutdoor_temperature: sensor.outdoor_temperature\n',
  standby_cut:
    'id: tv_standby\ntype: standby_cut\nplugs:\n  - entity_id: switch.tv_plug\n    power: sensor.tv_plug_power\nbelow: 10\nfor: "00:20:00"\nturn_on_at: "07:00"\n',
  load_shedding:
    'id: load_shedding\ntype: load_shedding\npower_entity: sensor.house_power\nmax_power: 6000\nloads: [switch.water_heater, climate.office]\n',
  doorbell:
    'id: doorbell\ntype: doorbell\ntrigger:\n  entity_id: event.doorbell\npause: [media_player.living_room]\nlights: [light.hall]\ncamera: camera.front_door\nmessage: Someone at the door\n',
  cold_guard:
    'id: freezer\ntype: cold_guard\ntemperature: sensor.freezer_temperature\nabove: -12\nfor: "00:15:00"\ndoor: binary_sensor.freezer_door\ndoor_for: "00:02:00"\n',
  presence_sim:
    'id: away_lights\ntype: presence_sim\nlights: [light.living_room, light.kitchen]\nwindows:\n  - {start: "18:00", end: "23:30"}\n',
  departure_check:
    'id: leaving_home\ntype: departure_check\nwatch: [switch.iron, binary_sensor.kitchen_window, lock.front_door]\ndelay: "00:02:00"\n',
  button_press:
    'id: living_button\ntype: button_press\nbutton: event.living_button\npresses:\n  single_push:\n    toggle: light.living_room\n  long_push:\n    ack: true\n',
};

// ---------- button_press editor helpers: small edits of the rule's YAML text ----------
const hrpReEsc = (text) => String(text).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
export const hrpHasPress = (text, press) => new RegExp(`^ {2}["']?${hrpReEsc(press)}["']?:`, 'm').test(text);
export function hrpSetButton(text, entity) {
  // A button replaces a bus event: drop event:, event_data: (inline or with its indented lines) and press_field:.
  if (entity) text = text.replace(/^(event|event_data|press_field):.*\n?(?:^[ \t]+.*\n?)*/gm, '');
  if (/^button:.*$/m.test(text)) return entity ? text.replace(/^button:.*$/m, `button: ${entity}`) : text.replace(/^button:.*\n?/m, '');
  return entity ? text.replace(/^(type:.*\n)/m, `$1button: ${entity}\n`) : text;
}
export function hrpAddPress(text, press) {
  if (hrpHasPress(text, press)) return text;
  const entry = `  ${/^[\w-]+$/.test(press) ? press : JSON.stringify(press)}:\n    toggle: light.my_light\n`;
  if (/^presses:\s*$/m.test(text)) return text.replace(/^(presses:\s*\n)/m, `$1${entry}`);
  return `${text.replace(/\n*$/, '\n')}presses:\n${entry}`;
}

// Copies text to the clipboard. The Clipboard API exists only in a secure context (HTTPS, localhost): over plain HTTP
// (Home Assistant reached by its LAN address) it falls back to a hidden textarea and execCommand('copy'), then gives
// the focus back. Throws when neither works, so that the caller never shows a false "Copied".
export async function hrpCopyText(text, root) {
  try {
    if (!navigator.clipboard?.writeText) throw new Error('Clipboard API unavailable');
    await navigator.clipboard.writeText(text);
  } catch (error) {
    const previous = root?.activeElement || document.activeElement;
    const field = document.createElement('textarea');
    field.value = text;
    field.readOnly = true;
    field.style.cssText = 'position:fixed;top:0;left:0;opacity:0;pointer-events:none';
    document.body.appendChild(field);
    try {
      field.focus({ preventScroll: true });
      field.select();
      if (!document.execCommand?.('copy')) throw error;
    } finally {
      field.remove();
      previous?.focus?.({ preventScroll: true });
    }
  }
}

/** "01:30:00" (a rule's duration) → seconds. */
export function hrpSeconds(text) {
  const [h = 0, m = 0, s = 0] = String(text || '').split(':').map(Number);
  return h * 3600 + m * 60 + s;
}

/** Seconds since midnight → "HH:MM". */
export function hrpHm(seconds) {
  const s = ((Math.round(seconds) % 86400) + 86400) % 86400;
  return `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}`;
}

/** A top-level key of a rule's YAML (`key: value`, quotes dropped), or ''. */
export function hrpGetKey(text, key) {
  const m = String(text || '').match(new RegExp(`^${key}:\\s*(.*?)\\s*$`, 'm'));
  return m ? m[1].replace(/^["']|["']$/g, '') : '';
}

/** The rule's YAML with a top-level `key: value` set (added at the end when missing), or removed (empty value). */
export function hrpSetKey(text, key, value) {
  const line = new RegExp(`^${key}:.*(?:\\n|$)`, 'm');
  const body = String(text || '');
  if (!value) return body.replace(line, '');
  if (line.test(body)) return body.replace(new RegExp(`^${key}:.*$`, 'm'), `${key}: ${value}`);
  return `${body.replace(/\s*$/, '')}\n${key}: ${value}\n`;
}
