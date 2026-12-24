// The table being worked on, with its corrections and settings, kept in this browser
// (IndexedDB) so that reloading the page loses nothing. Nothing is sent anywhere.
const KEPT = 5, DAYS = 30;

const done = request => new Promise((resolve, reject) => {
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});

let base;
/** Runs `job` on the two stores: tables (heavy, written once) and states (light, at each change). */
async function stores(mode, job) {
  base ??= new Promise((resolve, reject) => {
    const request = indexedDB.open("geochem-autoplotter", 1);
    request.onupgradeneeded = () => ["tables", "states"].forEach(name => request.result.createObjectStore(name));
    done(request).then(resolve, reject);
  });
  const transaction = (await base).transaction(["tables", "states"], mode);
  return job(transaction.objectStore("tables"), transaction.objectStore("states"));
}

/** The work of this tab: two tabs may hold two tables. */
export function mine() {
  try { return sessionStorage.getItem("work"); } catch { return null; }
}

const written = new Set();
/** table: {id, label, request} ; state: {sheet, changes, settings, diagram} */
export async function keep(table, state) {
  const first = !written.has(table.id);
  written.add(table.id);
  try {
    sessionStorage.setItem("work", table.id);
    await stores("readwrite", (tables, states) => Promise.all([
      first && done(tables.put(table, table.id)),
      done(states.put({ ...state, id: table.id, label: table.label, at: Date.now() }, table.id)),
    ]));
  } catch { /* private window or full disk: the page works, without memory */ }
}

/** {table, state}, or null */
export async function read(id) {
  try {
    const [table, state] = await stores("readonly",
      (tables, states) => Promise.all([done(tables.get(id)), done(states.get(id))]));
    return table && state ? { table, state } : null;
  } catch { return null; }
}

/** The state of the last work, or undefined. Only the recent ones stay. */
export async function last() {
  try {
    return await stores("readwrite", async (tables, states) => {
      const [ids, all] = await Promise.all([done(tables.getAllKeys()), done(states.getAll())]);
      const recent = all.filter(s => ids.includes(s.id) && Date.now() - s.at < DAYS * 864e5)
        .sort((a, b) => b.at - a.at).slice(0, KEPT);
      for (const id of new Set([...ids, ...all.map(s => s.id)])) {
        if (!recent.some(s => s.id === id)) { tables.delete(id); states.delete(id); }
      }
      return recent[0];
    });
  } catch { return undefined; }
}

/** At the visitor's request: nothing stays in this browser. */
export async function forget() {
  written.clear();
  try {
    sessionStorage.removeItem("work");
    await stores("readwrite", (tables, states) => Promise.all([done(tables.clear()), done(states.clear())]));
  } catch { /* nothing was kept */ }
}
