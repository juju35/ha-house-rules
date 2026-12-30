import { hrLive } from "../shared/live.js";

// ---------- shared subscription ----------
export const hrHub = (window.__houseRulesHub ??= { listeners: new Set(), data: undefined, close: null, connection: null });
// How long the data is still followed once no card shows it: another view, a card moved in the editor.
const HR_LINGER = 10000;

export function hrSubscribe(hass, listener) {
  hrHub.listeners.add(listener);
  clearTimeout(hrHub.idle);
  if (hrHub.data !== undefined) listener(hrHub.data);
  if (!hrHub.close || hrHub.connection !== hass.connection) {
    hrHub.close?.();
    hrHub.connection = hass.connection;
    hrHub.close = hrLive(hass.connection, (data) => {
      hrHub.data = data;
      for (const l of [...hrHub.listeners]) l(data);
    });
  }
  return () => {
    hrHub.listeners.delete(listener);
    if (hrHub.listeners.size) return;
    clearTimeout(hrHub.idle);
    hrHub.idle = setTimeout(() => {
      hrHub.close?.();
      hrHub.close = null;
    }, HR_LINGER);
  };
}

export function hrEsc(text) {
  return String(text ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
}

// The timers card's rings: radius and circumference in the 64×64 viewBox.
export const HR_RING_R = 26;
export const HR_RING_C = 2 * Math.PI * HR_RING_R;
