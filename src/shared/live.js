// The integration's data, live: what the panel and the cards subscribe to. Kept over a lost connection: Home Assistant
// answers the browser before House Rules is loaded, and the connection's own resubscription, refused then, is never
// tried again (the page would stay as it was until it is reloaded).
const HR_RETRY = 2000;
const HR_RETRY_MAX = 60000;

/** Calls `listener` with the data at each change (null: House Rules is not there). Returns what ends it. */
export function hrLive(connection, listener) {
  let current = null;
  let turn = 0;
  let timer = null;
  let wait = HR_RETRY;
  let ended = false;
  let told = false;
  const open = () => {
    clearTimeout(timer);
    const mine = ++turn;
    current = connection.subscribeMessage(
      (data) => {
        if (ended || turn !== mine) return;
        told = true;
        listener(data);
      },
      { type: 'house_rules/subscribe' },
      { resubscribe: false },
    );
    current.then(
      () => {
        wait = HR_RETRY;
      },
      () => {
        if (ended || turn !== mine) return;
        // What was shown stays while Home Assistant starts
        if (!told) listener(null);
        timer = setTimeout(open, wait);
        wait = Math.min(wait * 2, HR_RETRY_MAX);
      },
    );
  };
  const back = () => {
    wait = HR_RETRY;
    open();
  };
  open();
  connection.addEventListener?.('ready', back);
  return () => {
    ended = true;
    clearTimeout(timer);
    connection.removeEventListener?.('ready', back);
    current.then((unsub) => unsub()).catch(() => {});
  };
}
