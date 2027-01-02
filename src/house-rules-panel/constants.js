// House Rules sidebar panel (administrators): Activity, Rules, Rooms, Journal, Settings.
// Plain web component (ES modules in src/house-rules-panel/, assembled by scripts/build-frontend.mjs). Data: house_rules/subscribe; writes: house_rules/* WebSocket commands.
// The panel draws its own content (it does not embed the Lovelace cards).
export const HOUSE_RULES_PANEL_VERSION = '2.11.3';

// Rooms tab: the sections of a room (as on Smart Comfort's Rooms tab), the entities each field takes, the list fields.
export const HRP_WEEKDAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
export const HRP_ROOM_LISTS = ['lights', 'opening', 'presence', 'covers'];
export const HRP_ROOM_FILTERS = {
  lights: [{ domain: 'light' }],
  opening: [{ domain: 'binary_sensor', device_class: ['door', 'window', 'opening', 'garage_door'] }],
  presence: [{ domain: 'binary_sensor', device_class: ['occupancy', 'motion', 'presence'] }],
  illuminance: [{ domain: 'sensor', device_class: ['illuminance'] }],
  door: [{ domain: 'binary_sensor', device_class: ['door'] }],
  climate: [{ domain: 'climate' }],
  covers: [{ domain: 'cover' }],
  naps: [{ domain: 'schedule' }, { domain: 'input_boolean' }, { domain: 'binary_sensor' }, { domain: 'switch' }],
};
export const HRP_ROOM_LABELS = {
  lights: 'rm_light',
  opening: 'rm_opening',
  presence: 'rm_presence_sensor',
  illuminance: 'rm_illuminance',
  door: 'rm_door',
  climate: 'rm_climate',
  covers: 'rm_cover',
  naps: 'rm_nap_schedule',
};
// Discovery: the covers of an area that a routine moves (not a garage door, a gate or an awning).
export const HRP_ROOM_COVER_CLASSES = ['shutter', 'blind', 'curtain', 'shade', 'window'];
export const HRP_ROOM_SECTIONS = [
  { key: 'lights', icon: 'mdi:lightbulb-outline', fields: [{ f: 'lights', list: true, label: 'rm_light' }] },
  {
    key: 'openings',
    icon: 'mdi:window-closed-variant',
    fields: [
      { f: 'opening', list: true, label: 'rm_opening' },
      { f: 'door', label: 'rm_door' },
    ],
  },
  {
    key: 'presence',
    icon: 'mdi:motion-sensor',
    fields: [
      { f: 'presence', list: true, label: 'rm_presence_sensor' },
      { f: 'illuminance', label: 'rm_illuminance' },
    ],
  },
  { key: 'covers', icon: 'mdi:window-shutter', fields: [{ f: 'covers', list: true, label: 'rm_cover' }] },
  { key: 'devices', icon: 'mdi:air-conditioner', fields: [{ f: 'climate', label: 'rm_climate' }] },
  { key: 'naps', icon: 'mdi:weather-night', naps: true },
];

// The durations a rule can be paused for from the Rules tab (minutes).
export const HRP_PAUSES = [30, 60, 120, 240, 480, 1440];
// The journal's "Pauses" filter: what pauses a rule, ends a pause, steps back, or switches every rule off / on.
export const HRP_PAUSE_ACTIONS = ['snoozed', 'pause_end', 'backoff', 'master_off', 'master_on', 'notify_snooze'];
// The rule editor's "step back on manual control" picker: the types it applies to, and its durations.
export const HRP_BACKOFF_TYPES = ['keep_on', 'auto_off', 'standby_cut', 'presence_light', 'presence_sim'];
export const HRP_BACKOFFS = ['00:15:00', '00:30:00', '01:00:00', '02:00:00'];
