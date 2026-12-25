import * as work from "./work.js";

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];

/** An element. Texts go in as text: names come from the visitor's file. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  // no line may start with the ":" or the "%" of a French sentence
  const glue = c => typeof c === "string" && /^(P|LI)$/.test(node.tagName) ? c.replace(/ ([:%»])/g, "\u00a0$1") : c;
  node.append(...children.filter(c => c != null).map(glue));
  return node;
}

let toast;
function say(text) {
  $("#say").textContent = text;
  $("#say").hidden = false;
  clearTimeout(toast);
  toast = setTimeout(() => { $("#say").hidden = true; }, 5000);
}

function dialog(...content) {
  $("#info-body").replaceChildren(...content);
  if (!$("#info").open) $("#info").showModal();
  $("#info").scrollTop = 0;
}
$("#info-close").onclick = () => $("#info").close();
$$("[data-info]").forEach(b => { b.onclick = () => dialog($("#" + b.dataset.info).content.cloneNode(true)); });

const plural = (n, word) => `${n} ${word}${n > 1 ? "s" : ""}`;

// ── Python, in worker.js ─────────────────────────────────────────────────────

const python = new Worker("worker.js", { type: "module" });
const waiting = new Map();
let options, lastId = 0, onProgress = () => {};
let stage = { text: "", share: 0 }, broken = false;

function ask(action, args = {}) {
  return new Promise((resolve, reject) => {
    waiting.set(++lastId, { resolve, reject });
    python.postMessage({ id: lastId, action, ...args });
  });
}

function startFailed() {
  broken = true;
  $("#busy").hidden = true;
  $("#idle").hidden = false;
  openError("L’outil n’a pas pu se charger. Vérifie la connexion, puis recharge la page.");
  $$("#choose, [data-example]").forEach(b => { b.disabled = true; });
}
python.onerror = startFailed;

python.onmessage = ({ data }) => {
  if (data.step) { stage = { text: data.step, share: data.share }; showStage(); }
  else if (data.ready) { options = data.ready; stage = null; showStage(); }
  else if (data.failed) startFailed();
  else if (data.total) onProgress(data.done, data.total);
  else {
    const { resolve, reject } = waiting.get(data.id);
    waiting.delete(data.id);
    if (data.error === undefined) resolve(data.result); else reject(Error(data.error));
  }
};

function showStage() {
  $("#busy-step").textContent = stage ? stage.text + "…" : "Lecture du tableau…";
  $("#busy-bar").value = stage ? stage.share : 0.95;
}

// ── Opening a table ──────────────────────────────────────────────────────────

let info, settings, current;
let table;                                        // {id, label, request}: what is open, to open it again

function openError(text, button) {
  $("#open-error").replaceChildren(...[text, button].filter(Boolean));
  $("#open-error").hidden = !text;
}

const EXAMPLES = {
  grand_canyon: "Roches du Grand Canyon (Cruz, 2025)",
  arizona: "Arizona, porphyres à cuivre (Lamont, 2024)",
  oman: "Ophiolite d’Oman (VanTongeren et al., 2021)",
  arizona_micas: "Isochrones Rb-Sr d’Arizona (Lamont, 2024)",
  taurus: "Apatites du porphyre de Taurus, Alaska (Kelley et al., 2022)",
  zircons: "Zircons d’Alaska (Kreiner & Vazquez, 2022)",
  stockholm: "Carottes de sédiments (Paul et al., 2024)",
  yucatan: "Eaux souterraines du Yucatán (Narvaez-Montoya et al., 2025)",
};
let opening = false;

/** kept: the state of an earlier work on this table, to take it up again */
async function open(request, label, kept) {
  if (opening || broken) return;
  opening = true;
  openError();
  $("#busy-title").textContent = label;
  $("#idle").hidden = true;
  $("#busy").hidden = false;
  $("#resume").hidden = true;
  $$("[data-example]").forEach(b => { b.disabled = true; });
  showStage();
  try {
    info = await ask("open", request);
    table = { id: kept?.id ?? crypto.randomUUID(), label, request };
    if (kept) await restore(kept);
    settings = info.settings;
    if (info.first) showTool(kept?.diagram);
    else openError(info.columns.some(c => c.name) ? "Ce tableau est lu, mais aucun diagramme n’est possible : "
      + "il faut au moins deux éléments ou oxydes, avec des valeurs. "
      : "Aucune colonne reconnue. ", el("button", { className: "link", onclick: showReading }, "Indiquer ce que sont les colonnes"));
  } catch (e) {
    openError(e.message);
  } finally {
    opening = false;
    $("#busy").hidden = true;
    $("#idle").hidden = false;
    $$("[data-example]").forEach(b => { b.disabled = broken; });
    $("#file").value = "";
    if ($("#tool").hidden) {
      if (location.hash) history.replaceState(null, "", location.pathname);
      offerResume();
    }
  }
}

async function restore({ sheet, changes, settings }) {
  try {
    if (sheet && sheet !== info.sheet) info = await ask("sheet", { sheet });
    // the chosen points are already numbered for the corrected table
    if (Object.keys(changes).length) info = await ask("read_as", { changes: JSON.stringify(changes), settings: "{}" });
    info = await ask("update", { settings: JSON.stringify(settings) });
  } catch {
    say("Le tableau est rouvert, mais tous tes changements n’ont pas pu être repris.");
  }
}

function keepWork() {
  work.keep(table, { sheet: info.sheet, changes: corrections(), settings, diagram: current });
}

/** Offers the last table on the first page. */
async function offerResume() {
  const last = await work.last();
  $("#resume").hidden = !last || opening;
  if (!last) return;
  $("#resume div").replaceChildren(
    el("button", { className: "plain", onclick: async () => {
      const kept = await work.read(last.id);
      if (kept) open(kept.table.request, kept.table.label, kept.state); else offerResume();
    } }, `Reprendre ${last.label}`),
    el("button", { className: "link", onclick: async () => {
      await work.forget();
      $("#resume").hidden = true;
      say("Tableau et réglages effacés de ce navigateur.");
    } }, "Oublier"));
}

async function openFile(file) {
  if (!file) return;
  if (!/\.(csv|xlsx?|txt|tsv)$/i.test(file.name)) {
    openError(`« ${file.name} » n’est pas un tableau : il faut un fichier CSV ou Excel.`);
    return;
  }
  open({ name: file.name, data: await file.arrayBuffer() }, file.name);
}

$$("[data-example]").forEach(b => {
  b.onclick = () => open({ example: b.dataset.example }, EXAMPLES[b.dataset.example]);
});
$("#choose").onclick = () => $("#file").click();
$("#file").onchange = e => openFile(e.target.files[0]);

// A file dropped anywhere is opened, also over another table
addEventListener("dragover", e => { e.preventDefault(); $("#drop").classList.add("over"); });
addEventListener("dragleave", e => { if (!e.relatedTarget) $("#drop").classList.remove("over"); });
addEventListener("drop", e => {
  e.preventDefault();
  $("#drop").classList.remove("over");
  const file = e.dataTransfer.files[0];
  if (!file) return;
  if (!$("#tool").hidden) showHome();
  openFile(file);
});

function showHome() {
  $("#tool").hidden = true;
  $("#home").hidden = false;
  if (location.hash) history.back();
  offerResume();
}
$("#back").onclick = showHome;
// The Back and Forward buttons of the browser
addEventListener("popstate", () => {
  const tool = location.hash === "#outil" && info?.first;
  $("#tool").hidden = !tool;
  $("#home").hidden = Boolean(tool);
  if (!tool) offerResume();
});

function showTool(diagram) {
  current = info.diagrams.some(d => d.name === diagram && !d.why) ? diagram : info.first;
  past = [];
  future = [];
  picked = [];
  places = null;
  shown.name = null;                              // whole figure again
  $("#home").hidden = true;
  $("#tool").hidden = false;
  if (location.hash !== "#outil") history.pushState(null, "", "#outil");
  scrollTo(0, 0);
  $("#file-name").textContent = table.label;
  document.title = `${table.label} · Geochem Autoplotter`;
  showSheets();
  showNotes();
  buildPanel();
  refresh();
}

// Another sheet of the workbook is another table, with its own diagrams and settings
function showSheets() {
  $("#sheet").hidden = info.sheets.length < 2;
  $("#sheet select").replaceChildren(...info.sheets.map(s => el("option", { value: s }, s)));
  $("#sheet select").value = info.sheet;
}
$("#sheet select").onchange = async e => {
  const select = e.target;
  select.disabled = true;
  try {
    info = await ask("sheet", { sheet: select.value });
    settings = info.settings;
    showTool();
  } catch (error) {
    say(error.message);
    select.value = info.sheet;
  } finally {
    select.disabled = false;
  }
};

function showNotes() {
  const known = info.columns.filter(c => c.name).length, all = info.columns.length;
  $("#file-summary").textContent = `${info.rows} analyses, `
    + `${known} colonne${known > 1 ? "s reconnues" : " reconnue"}${known === all ? "" : ` sur ${all}`}`;
  $("#file-summary").title = "Voir ou corriger la lecture des colonnes";
  $("#file-summary").onclick = showReading;
  $("#notes").hidden = !info.notes.length;
  $("#notes").replaceChildren(
    el("span", {}, info.notes.length > 1
      ? `À la lecture : ${info.notes[0]} (et ${plural(info.notes.length - 1, "autre")})` : `À la lecture : ${info.notes[0]}`),
    el("button", { className: "link", onclick: showReading }, "Voir"),
    el("button", { className: "link", onclick: () => { $("#notes").hidden = true; } }, "Masquer"));
}

/** The columns read otherwise than automatically: {header: {name, unit}} */
const corrections = () => Object.fromEntries(info.columns.filter(c => c.changed)
  .map(c => [c.raw, { name: c.name, unit: options.units.includes(c.unit) ? c.unit : null }]));

/** How each column was read, and the means to correct it. */
function showReading() {
  const changes = new Map(Object.entries(corrections()));
  const wrong = el("p", { className: "error", role: "alert", hidden: true });
  const apply = async (wanted, button) => {
    button.disabled = true;
    wrong.hidden = true;
    try {
      info = await ask("read_as", { changes: JSON.stringify(Object.fromEntries(wanted)), settings: JSON.stringify(settings) });
      const opened = !$("#tool").hidden;
      settings = info.settings;
      $("#info").close();
      if (opened) afterReading(); else { openError(); showTool(); }
      say(wanted.size ? "Colonnes corrigées." : "Lecture automatique reprise.");
    } catch (e) {
      wrong.textContent = `${e.message.replace(/\.$/, "")}.`;
      wrong.hidden = false;
      button.disabled = false;
    }
  };
  const main = el("button", { className: "main", disabled: true, onclick: () => apply(changes, main) }, "Appliquer");

  const row = c => {
    const unit = select([["Automatique", null], ...options.units.map(u => [u, u])], c.unit || null, v => edit({ unit: v }),
      { "aria-label": `Unité de ${c.raw}` });
    const edit = patch => {
      changes.set(c.raw, { name: name.value || null, unit: unit.hidden ? null : options.units[unit.selectedIndex - 1] ?? null, ...patch });
      main.disabled = false;
    };
    const measured = code => options.names.some(([family, names]) =>
      ["Majeurs", "Terres rares", "Traces"].includes(family) && names.some(([, n]) => n === code) && code !== "Total");
    const name = el("select", { "aria-label": `Lue comme, pour ${c.raw}`, onchange: () => {
      unit.selectedIndex = 0;                     // the unit of another name means nothing here
      unit.hidden = !measured(name.value);
      edit({});
    } }, el("option", { value: "" }, "Pas lue"),
      ...options.names.map(([family, names]) => el("optgroup", { label: family },
        ...names.map(([label, code]) => el("option", { value: code }, label)))));
    name.value = c.name || "";
    unit.hidden = !measured(c.name);
    return el("tr", { className: c.changed ? "changed" : "" },
      el("td", {}, el("b", {}, c.raw), el("small", {}, c.examples.join(" ; "))),
      el("td", {}, name, c.name && !c.used ? el("small", {}, "Pas utilisée : une autre colonne l’est à sa place.") : null),
      el("td", {}, unit));
  };
  const table = (title, columns) => columns.length ? [el("h3", {}, `${title} (${columns.length})`), el("table", { className: "reading" },
    el("thead", {}, el("tr", {}, ...["Colonne du fichier", "Lue comme", "Unité"].map(t => el("th", {}, t)))),
    el("tbody", {}, ...columns.map(row)))] : [];
  dialog(...[
    el("h2", {}, "Lecture du fichier"),
    info.notes.length ? el("ul", {}, ...info.notes.map(n => el("li", {}, n))) : null,
    el("p", {}, "Une colonne est mal lue ? Choisis ce qu’elle contient, et son unité. Ton fichier ne change pas. "
      + "Une colonne « Pas lue » peut quand même servir à colorer les points."),
    ...table("Pas reconnues", info.columns.filter(c => !c.name)),
    ...table("Reconnues", info.columns.filter(c => c.name)),
    el("div", { className: "apply" }, wrong, main,
      info.columns.some(c => c.changed) ? el("button", { className: "link", onclick: e => apply(new Map(), e.currentTarget) },
        "Reprendre la lecture automatique") : null),
  ].filter(Boolean));
}

/** Same table, other columns: the diagram, the settings and the chosen points stay when they can. */
function afterReading() {
  if (info.diagrams.find(d => d.name === current).why) current = info.first;
  past = [];                                      // their rows and columns may no longer exist
  future = [];
  picked = [];
  adding = false;
  showNotes();
  buildPanel();
  refresh();
}

// ── List of diagrams ─────────────────────────────────────────────────────────

function showList() {
  const possible = info.diagrams.filter(d => !d.why), others = info.diagrams.filter(d => d.why);
  const rows = [], groups = [];
  let family;
  for (const { name, family: f } of possible) {
    if (f !== family) {
      family = f;
      rows.push(el("h2", {}, f));
      groups.push(el("optgroup", { label: f }));
    }
    rows.push(el("button", { "data-name": name, onclick: () => choose(name) }, name));
    groups.at(-1).append(el("option", { value: name }, name));
  }
  const wasOpen = $("#list details")?.open, top = $("#list").scrollTop;
  if (others.length) rows.push(el("details", { open: Boolean(wasOpen) },
    el("summary", {}, plural(others.length, "indisponible")),
    el("ul", {}, ...others.map(d => el("li", {}, el("b", {}, d.name), d.why)))));
  // rebuilding would take the focus away while the arrow keys are used
  const key = JSON.stringify(info.diagrams);
  if ($("#list").dataset.key !== key) {
    $("#list").dataset.key = key;
    $("#list").replaceChildren(...rows);
    $("#list").scrollTop = top;
    $("#pick-select").replaceChildren(...groups);
  }
  $("#pick-select").value = current;
  $("#all").textContent = `Tout télécharger (${possible.length})`;
  markCurrent();
}

function markCurrent() {
  for (const b of $$("#list button")) {
    b.setAttribute("aria-current", b.dataset.name === current);
    if (b.dataset.name === current) b.scrollIntoView({ block: "nearest" });
  }
}

function choose(name) {
  if (name === current) return;
  current = name;
  $("#pick-select").value = name;
  markCurrent();
  buildPanel();
  refresh();
}
$("#pick-select").onchange = e => choose(e.target.value);
$("#list").onkeydown = e => {
  const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  const all = $$("#list button"), next = all[all.indexOf(e.target) + move];
  if (!move || !next) return;
  e.preventDefault();
  next.focus();
  next.click();
};

// ── Figure ───────────────────────────────────────────────────────────────────

const DPI = Math.min(110 * (devicePixelRatio || 1), 200);
let drawing = false, again = false;

/** Asks for the figure. While one is being drawn, only the last request counts. */
async function refresh() {
  keepWork();
  $("#title").textContent = current;
  if (drawing) { again = true; return; }
  drawing = true;
  const late = setTimeout(() => $("#figure").classList.add("late"), 350);
  do {
    again = false;
    const name = current, sent = JSON.stringify(settings);
    try {
      info = await ask("update", { settings: sent });
      if (!again) {
        showList();
        syncPanel();
        const why = info.diagrams.find(d => d.name === name).why;
        if (why) showMessage(why + ".");
        else {
          const dpi = sharpness(name === shown.name ? view.scale : 1);
          showPicture(await ask("show", { name, settings: sent, dpi }), name, dpi);
          if (picked.length || name === "Log stratigraphique") syncPanel();
        }
      }
    } catch (e) {
      showMessage(`Cette figure n’a pas pu être tracée : ${e.message}`);
    }
  } while (again);
  clearTimeout(late);
  $("#figure").classList.remove("late");
  drawing = false;
}

let pause;
function change(patch, wait = 0, what = Object.keys(patch).join()) {
  remember(what);
  Object.assign(settings, patch);
  keepWork();
  clearTimeout(pause);
  pause = setTimeout(refresh, wait);
}

// Undo and redo. A slider being moved is one step.
let past = [], future = [], lastStep = { what: null, at: 0 };

function remember(what) {
  if (what === null || what !== lastStep.what || Date.now() - lastStep.at > 1000) past.push(JSON.stringify(settings));
  lastStep = { what, at: Date.now() };
  future = [];
  showHistory();
}

function travel(from, to) {
  if (!from.length) return;
  to.push(JSON.stringify(settings));
  lastStep = { what: null, at: 0 };
  replaceSettings(JSON.parse(from.pop()));
}
const undo = () => travel(past, future), redo = () => travel(future, past);

function replaceSettings(next) {
  const focused = document.activeElement?.id;
  clearTimeout(pause);
  settings = next;
  picked = picked.filter(row => !settings.points[row]?.removed);
  buildPanel();
  refresh();
  if (["undo", "redo"].includes(focused)) ($(`#${focused}:enabled`) || $("#undo:enabled, #redo:enabled"))?.focus();
}

function showHistory() {
  $("#undo").disabled = !past.length;
  $("#redo").disabled = !future.length;
}

addEventListener("keydown", e => {
  const key = e.key.toLowerCase();
  if (!(e.ctrlKey || e.metaKey) || e.altKey || !["z", "y"].includes(key)) return;
  // a text field has its own undo
  if ($("#tool").hidden || $("#info").open || e.target.matches("input:not([type=range], [type=checkbox], [type=color])")) return;
  e.preventDefault();
  if (key === "y" || e.shiftKey) redo(); else undo();
});
addEventListener("keydown", e => {
  if (e.key === "Escape" && picked.length && !$("#tool").hidden && !$("#info").open) pick([]);
});

function showPicture({ png, places: found }, name, dpi) {
  if (name !== shown.name) lookAt(1);
  shown = { name, dpi };
  places = found;
  pointed = null;
  $("#tip").hidden = true;
  URL.revokeObjectURL($("#picture").src);
  $("#picture").src = URL.createObjectURL(new Blob([png], { type: "image/png" }));
  $("#picture").alt = `Diagramme ${name}`;
  $("#picture").hidden = false;
  $("#zoom").hidden = false;
  $("#message").hidden = true;
  showDownloads(true);
}

function showMessage(text) {
  $("#message").textContent = text;
  $("#message").hidden = false;
  $("#picture").hidden = true;
  $("#zoom").hidden = true;
  places = null;
  leavePoint();
  showDownloads(false);
}

// ── Zoom ─────────────────────────────────────────────────────────────────────
// The picture is enlarged at once, then drawn again with more points per inch.

const LEAST = 0.25, MOST = 8;
let view = { scale: 1, x: 0, y: 0 }, shown = { name: null, dpi: DPI }, sharper;

const sharpness = scale => Math.min(DPI * (scale > 2.5 ? 4 : scale > 1.2 ? 2 : 1), Math.max(DPI, 450));

/** scale: 1 when the figure fills its frame. x, y: where the corner of the picture goes, in px; a smaller one stays in the middle. */
function lookAt(scale, x = 0, y = 0) {
  const img = $("#picture"), inside = (v, size) => scale < 1 ? size * (1 - scale) / 2 : Math.min(0, Math.max(size * (1 - scale), v));
  view = { scale, x: inside(x, img.offsetWidth), y: inside(y, img.offsetHeight) };
  img.style.transform = scale !== 1 ? `translate(${view.x}px, ${view.y}px) scale(${scale})` : "";
  img.classList.toggle("zoomed", scale > 1);
  $("#zoom-all").textContent = `${Math.round(100 * scale)} %`;
  $("#zoom-all").disabled = scale === 1;
  $("#zoom-out").disabled = scale === LEAST;
  $("#zoom-in").disabled = scale === MOST;
  leavePoint();
  clearTimeout(sharper);
  sharper = setTimeout(sharpen, 300);
}

/** Zooms around a place of the window, which stays where it is: the middle of the figure by default. */
function zoom(times, at) {
  const img = $("#picture"), frame = $("#figure").getBoundingClientRect(), box = img.getBoundingClientRect();
  const [x, y] = at || [frame.left + frame.width / 2, frame.top + frame.height / 2];
  let scale = Math.min(MOST, Math.max(LEAST, view.scale * times));
  if (Math.abs(scale - 1) < 0.001 || (scale - 1) * (view.scale - 1) < 0) scale = 1;       // a stop on the way
  const real = scale / view.scale;
  const [left, top] = [box.left - view.x, box.top - view.y];       // of the picture not zoomed
  lookAt(scale, x - left - (x - box.left) * real, y - top - (y - box.top) * real);
}

async function sharpen() {
  const dpi = sharpness(view.scale), name = current, sent = JSON.stringify(settings);
  if (drawing || !places || name !== shown.name || dpi <= shown.dpi) return;
  try {
    const { png, places: found } = await ask("show", { name, settings: sent, dpi });
    if (drawing || !places || name !== current || sent !== JSON.stringify(settings)) return;
    shown.dpi = dpi;
    pointed = found.points[places.points.indexOf(pointed)] || null;
    places = found;
    URL.revokeObjectURL($("#picture").src);
    $("#picture").src = URL.createObjectURL(new Blob([png], { type: "image/png" }));
  } catch { /* the picture already there stays */ }
}

$("#zoom-in").onclick = () => zoom(1.5);
$("#zoom-out").onclick = () => zoom(1 / 1.5);
$("#zoom-all").onclick = () => lookAt(1);

$("#figure").addEventListener("wheel", e => {
  // where the page scrolls, the wheel scrolls it; a pinch on a touchpad comes with ctrlKey
  if ($("#picture").hidden || !e.ctrlKey && !e.metaKey && getComputedStyle($("#tool")).display === "block") return;
  e.preventDefault();
  const step = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
  zoom(Math.exp(-Math.max(-1000, Math.min(1000, step)) * (e.ctrlKey ? 0.01 : 0.0015)), [e.clientX, e.clientY]);
}, { passive: false });

// One finger, or the mouse, moves an enlarged picture. Two fingers enlarge it.
let grip = null, moved = false, pinch = null;
$("#picture").addEventListener("pointerdown", e => {
  if (!e.isPrimary) { grip = null; return; }
  moved = false;
  grip = view.scale > 1 && e.button === 0 ? { x: e.clientX, y: e.clientY, from: view } : null;
});
$("#picture").addEventListener("pointermove", e => {
  if (!grip || pinch || !e.isPrimary) return;
  const x = e.clientX - grip.x, y = e.clientY - grip.y;
  if (!moved && Math.hypot(x, y) < 5) return;
  if (!moved) $("#picture").setPointerCapture(e.pointerId);
  moved = true;
  lookAt(view.scale, grip.from.x + x, grip.from.y + y);
});
for (const end of ["pointerup", "pointercancel"]) $("#picture").addEventListener(end, () => { grip = null; });

const fingers = ([a, b]) => ({ apart: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY),
                               x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 });
$("#figure").addEventListener("touchstart", e => {
  if (e.touches.length !== 2 || $("#picture").hidden) return;
  e.preventDefault();
  grip = null;
  moved = true;
  pinch = fingers(e.touches);
}, { passive: false });
$("#figure").addEventListener("touchmove", e => {
  if (!pinch || e.touches.length !== 2) return;
  e.preventDefault();
  const now = fingers(e.touches);
  lookAt(view.scale, view.x + now.x - pinch.x, view.y + now.y - pinch.y);
  zoom(now.apart / pinch.apart, [now.x, now.y]);
  pinch = now;
}, { passive: false });
for (const end of ["touchend", "touchcancel"]) $("#figure").addEventListener(end, e => { if (e.touches.length < 2) pinch = null; });

// ── Points of the figure ─────────────────────────────────────────────────────
// A sample is known by its row in the opened table: info.names[row], info.lines[row]…

let places = null, pointed = null, picked = [], adding = false;
const number = v => v.toLocaleString("fr", { maximumSignificantDigits: 6 });

/** Column 28 of a sheet is AB. */
const letters = n => (n > 26 ? letters(Math.floor((n - 1) / 26)) : "") + String.fromCharCode(65 + (n - 1) % 26);

/** "ligne 14", or "colonne C" when the samples are in columns. */
const whereIs = row => info.lines[row] === null ? ""
  : info.across ? `colonne ${letters(info.lines[row])}` : `ligne ${info.lines[row]}`;
const capital = text => text.replace(/^./, c => c.toUpperCase());
const nameOf = row => (info.names_cols.length ? info.names[row] : capital(whereIs(row))) || "Sans nom";
const fullName = row => nameOf(row) + (info.names_cols.length && whereIs(row) ? ` (${whereIs(row)})` : "");

/** Where the picture really is in its frame, in px from #figure. */
function pictureBox() {
  const img = $("#picture"), box = img.getBoundingClientRect(), frame = $("#figure").getBoundingClientRect();
  const scale = Math.min(box.width / img.naturalWidth, box.height / img.naturalHeight);
  const width = img.naturalWidth * scale, height = img.naturalHeight * scale;
  return { left: box.left - frame.left + (box.width - width) / 2, top: box.top - frame.top + (box.height - height) / 2,
           width, height, frame };
}

function nearest(e, reach) {
  const box = pictureBox();
  const x = e.clientX - box.frame.left - box.left, y = e.clientY - box.frame.top - box.top;
  let best = null, least = reach ** 2;
  for (const p of places.points) {
    const d = (p[0] * box.width - x) ** 2 + (p[1] * box.height - y) ** 2;
    if (d < least) { least = d; best = p; }
  }
  return best;
}

/** Rings around the picked samples and the one under the mouse, in every panel. */
function markPoints() {
  const shown = places && !$("#picture").hidden && $("#picture").naturalWidth;
  $("#marks").hidden = !shown;
  if (!shown) return;
  const box = pictureBox(), wanted = new Set(picked);
  if (pointed) wanted.add(pointed[2]);
  $("#marks").replaceChildren(...places.points.filter(p => wanted.has(p[2])).map(([x, y, row, panel]) => {
    const curve = places.panels[panel]?.[2] ? " curve" : "";
    const ring = el("i", { className: (picked.includes(row) ? "picked" : "") + curve });
    ring.style.left = `${box.left + x * box.width}px`;
    ring.style.top = `${box.top + y * box.height}px`;
    return ring;
  }));
}

function leavePoint() {
  pointed = null;
  $("#tip").hidden = true;
  $("#picture").style.cursor = "";
  markPoints();
}

/** [[name of the axis, value]] of one place of the figure. */
function coordinates([, , , panel, x, y]) {
  const [across, up, elements] = places.panels[panel] || [];
  if (elements) return [[`${elements[x]} normalisé`, number(y)]];
  return [[across, number(x)], [up, number(y)]].filter(([label]) => label);
}

function showPoint(p) {
  if (p === pointed) return;
  if (!p) return leavePoint();
  pointed = p;
  const [x, y, row] = p, box = pictureBox(), tip = $("#tip");
  tip.replaceChildren(...[
    el("b", {}, nameOf(row)),
    info.names_cols.length && whereIs(row) ? el("span", {}, capital(whereIs(row))) : null,
    info.group_of[row] && info.group_of[row] !== nameOf(row) && el("span", {}, info.group_of[row]),
    ...coordinates(p).map(([label, value]) => el("span", {}, `${label} : ${value}`)),
    el("small", {}, picked.includes(row) ? "Clique pour le lâcher" : "Clique pour voir ses valeurs et le modifier"),
  ].filter(Boolean));
  tip.hidden = false;
  $("#picture").style.cursor = "pointer";
  markPoints();
  const left = box.left + x * box.width, top = box.top + y * box.height, gap = 16;
  tip.style.left = `${left + gap + tip.offsetWidth < box.frame.width ? left + gap : Math.max(0, left - gap - tip.offsetWidth)}px`;
  tip.style.top = `${Math.max(0, Math.min(top - tip.offsetHeight / 2, box.frame.height - tip.offsetHeight))}px`;
}

/** The panel becomes the card of the picked samples, or the settings again. */
function pick(rows) {
  const first = !picked.length;
  picked = rows;
  if (!rows.length) adding = false;
  buildPanel();
  $("#set").scrollTop = 0;
  leavePoint();
  if (!first) return;
  // on a small screen the panel is under the figure
  if (rows.length && getComputedStyle($("#tool")).display === "block") {
    const top = $("#set").getBoundingClientRect().top - $("#figure").getBoundingClientRect().height;
    if (top > innerHeight * 0.6 || top < 0) scrollBy({ top });
  }
}

const drawn = () => places && !$("#figure").classList.contains("late");
$("#picture").onpointermove = e => { if (e.pointerType !== "touch" && drawn() && !(grip && moved)) showPoint(nearest(e, 14)); };
$("#picture").onpointerleave = leavePoint;
$("#picture").onclick = e => {
  if (moved || !drawn()) return;                 // the end of a move is not a choice
  const p = nearest(e, e.pointerType === "touch" ? 24 : 14), row = p?.[2];
  if (!p) { if (picked.length && !adding) pick([]); return; }
  if (adding || e.shiftKey || e.ctrlKey || e.metaKey) return pick(toggled(picked, row, !picked.includes(row)));
  pick(picked.length === 1 && picked[0] === row ? [] : [row]);
};
$("#picture").onload = markPoints;
new ResizeObserver(() => { if (view.scale !== 1) lookAt(view.scale, view.x, view.y); else markPoints(); }).observe($("#figure"));

// ── Files ────────────────────────────────────────────────────────────────────

const TYPES = { pdf: "application/pdf", png: "image/png", svg: "image/svg+xml", eps: "application/postscript",
                zip: "application/zip", json: "application/json", csv: "text/csv" };
const plainName = name => name.replaceAll("₂", "2").normalize("NFKD").replace(/[^\x00-\x7f]/g, "")
  .replace(/\W+/g, "_").replace(/^_|_$/g, "");

function save(content, name) {
  const url = URL.createObjectURL(new Blob([content], { type: TYPES[name.split(".").pop()] }));
  el("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

async function whileBusy(button, text, work) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = text;
  try { await work(button); } catch (e) { say(`Le fichier n’a pas pu être préparé : ${e.message}`); }
  button.disabled = false;
  button.textContent = label;
}

const canCopy = Boolean(window.ClipboardItem && navigator.clipboard?.write);

function copyButton() {
  return el("button", { className: "plain", title: "Copier la figure, pour la coller dans un document", onclick: e =>
    whileBusy(e.currentTarget, "…", async () => {
      // Safari wants the promise, not its result
      const png = ask("draw", { name: current, settings: JSON.stringify(settings), fmt: "png", dpi: settings.dpi })
        .then(content => new Blob([content], { type: "image/png" }));
      await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
      say("Figure copiée : colle-la dans ton document.");
    }) }, "Copier");
}

function showDownloads(possible) {
  $("#downloads").replaceChildren(...(possible && canCopy ? [copyButton()] : []), ...(possible ? settings.formats : []).map(fmt =>
    el("button", { className: "plain", title: `Télécharger en ${fmt.toUpperCase()}`, onclick: e =>
      whileBusy(e.currentTarget, "…", async () => {
        const name = current;
        save(await ask("draw", { name, settings: JSON.stringify(settings), fmt, dpi: settings.dpi }),
             `${plainName(name)}.${fmt}`);
      }) }, fmt.toUpperCase())));
}

$("#all").onclick = e => {
  if (!settings.formats.length) return say("Choisis au moins un format, dans « Fichiers ».");
  whileBusy(e.currentTarget, "Préparation…", async button => {
    onProgress = (done, total) => { button.textContent = `${done} sur ${total}`; };
    save(await ask("archive", { settings: JSON.stringify(settings) }), "figures.zip");
  });
};

// ── Settings panel ───────────────────────────────────────────────────────────
// Each control writes in `settings`. `sync` holds what has to follow the answers of Python.

let sync = [];
const syncPanel = () => sync.forEach(f => f());
const labels = pairs => pairs.map(([label, value]) => [label, value]);

function field(label, control, { hint, id = "f" + (++lastId) } = {}) {
  control.id = id;
  return el("div", { className: "field" }, el("label", { htmlFor: id }, label), control,
    hint ? el("p", {}, hint) : null);
}

/** choices: [[label, value]], values may be null */
function select(choices, value, onpick, props = {}) {
  const node = el("select", { ...props, onchange: () => onpick(choices[node.selectedIndex][1]) },
    ...choices.map(([label]) => el("option", {}, label)));
  node.selectedIndex = choices.findIndex(([, v]) => v === value);
  return node;
}
const selectField = (label, key, choices, after = {}, more) =>
  field(label, select(choices, settings[key], v => change({ [key]: v, ...after })), more);

function range(label, value, [min, max, step], onmove, show = v => v) {
  const out = el("output", {}, show(value)), id = "f" + (++lastId);
  const input = el("input", { type: "range", id, min, max, step, oninput: () => {
    out.textContent = show(+input.value);
    onmove(+input.value);
  } });
  input.value = value;
  return el("div", { className: "field" }, el("label", { htmlFor: id }, el("span", {}, label), out), input);
}
const rangeField = (label, key, limits, show) =>
  range(label, settings[key], limits, v => change({ [key]: v }, 120), show);

function check(label, key, onflip = () => {}, hint) {
  const box = el("input", { type: "checkbox", checked: settings[key], onchange: () => {
    change({ [key]: box.checked });
    onflip();
  } });
  return el("div", { className: "field" }, el("label", { className: "check" }, box, label), hint ? el("p", {}, hint) : null);
}

function tags(values, chosen, onpick) {
  return el("div", { className: "tags" }, ...values.map(v => {
    const b = el("button", { type: "button", "aria-pressed": chosen.includes(v), onclick: () => {
      const on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", on);
      onpick(v, on);
    } }, v.toUpperCase && settings.formats === chosen ? v.toUpperCase() : v);
    return b;
  }));
}
const toggled = (list, v, on) => on ? [...list, v] : list.filter(x => x !== v);

const fold = (title, ...content) =>
  el("details", { className: "fold", open: opened.has(title), ontoggle: e => {
    if (e.target.open) opened.add(title); else opened.delete(title);
  } }, el("summary", {}, title), ...content);
const opened = new Set();

const percent = v => `${Math.round(v * 100)} %`;
const SIZE = [5, 200, 1], ALPHA = [0.1, 1, 0.05];

/** The groups without their own value for `key`: the choice for all takes over. */
const forAll = key => Object.fromEntries(Object.entries(settings.groups).map(([g, own]) => {
  const { [key]: _, ...rest } = own;
  return [g, rest];
}));

function pointsForAll() {
  const buttons = [["Pleins", "full"], ["Vides", "open"], ["Anneaux", "ring"]].map(([label, value]) =>
    el("button", { type: "button", "aria-pressed": settings.fill === value, onclick: () => {
      change({ fill: value, groups: forAll("fill") });
      buildPanel();
    } }, label));
  return el("div", { className: "field" }, el("div", { className: "label", id: "points" }, "Points"),
    el("div", { className: "seg", role: "group", "aria-labelledby": "points" }, ...buttons));
}

function groupRow(group) {
  const own = patch => change({ groups: { ...settings.groups,
    [group.name]: { ...settings.groups[group.name], ...patch } } }, 80);
  const more = el("div", { className: "own", hidden: true },
    field("Intérieur", select(labels(options.fills), group.fill, v => own({ fill: v }))),
    range("Taille", group.size, SIZE, v => own({ size: v })),
    range("Opacité", group.alpha, ALPHA, v => own({ alpha: v }), percent));
  const button = el("button", { type: "button", className: "more", title: "Intérieur, taille et opacité",
    "aria-label": `Autres réglages de ${group.name}`, "aria-expanded": false, onclick: () => {
      more.hidden = !more.hidden;
      button.setAttribute("aria-expanded", !more.hidden);
    } }, "⋯");
  return el("div", { className: "group" },
    el("div", {},
      el("input", { type: "color", value: group.color, "aria-label": `Couleur de ${group.name}`,
                    oninput: e => own({ color: e.target.value }) }),
      el("span", {}, group.name),
      select(labels(options.shapes), group.shape, v => own({ shape: v }), { "aria-label": `Forme de ${group.name}` }),
      button),
    more);
}

function groupsField() {
  const box = el("div", { className: "groups" });
  let shown;
  const show = () => {
    // rebuilt only when the defaults or the groups change, not after each own choice
    const s = info.settings;
    const key = JSON.stringify([s.group, s.palette, s.shape, s.fill, s.size, s.alpha, info.groups.map(g => g.name)]);
    if (key === shown) return;
    shown = key;
    box.replaceChildren(el("div", { className: "label" }, "Groupes"), ...info.groups.map(groupRow));
  };
  sync.push(show);
  return box;
}

// ── One sample ──

const ownStyle = row => settings.points[row] || {};
const removedRows = () => Object.keys(settings.points).map(Number).filter(row => settings.points[row].removed);

/** Give the picked samples these choices; an undefined one goes back to the group. */
function changePoints(rows, patch, wait) {
  const points = { ...settings.points };
  for (const row of rows) {
    const own = Object.fromEntries(Object.entries({ ...points[row], ...patch }).filter(([, v]) => v !== undefined));
    if (Object.keys(own).length) points[row] = own; else delete points[row];
  }
  change({ points }, wait, `points ${rows} ${Object.keys(patch)}`);
}

function removePoints(rows) {
  changePoints(rows, { removed: true });
  pick([]);
  say(rows.length > 1 ? `${rows.length} analyses retirées des figures et des calculs.`
    : `${nameOf(rows[0])} retiré des figures et des calculs.`);
}

/** What a sample looks like when nothing was chosen for it alone. */
function lookOf(row) {
  const group = info.groups.find(g => g.name === info.group_of[row]);
  return { ...(group || { color: settings.color, shape: settings.shape === "varied" ? "o" : settings.shape,
                          fill: settings.fill === "varied" ? "full" : settings.fill, size: settings.size,
                          alpha: settings.alpha }), ...ownStyle(row) };
}

function nameWritten(row) {
  const every = settings.names && (settings.named.length ? settings.named.includes(info.names[row])
    : info.rows - removedRows().length <= info.max_names);
  return Boolean(info.names[row]) && (ownStyle(row).label ?? every);
}

/** The card of the picked samples: who they are, their look, their values. */
function pointCard() {
  const rows = picked, one = rows.length === 1, look = lookOf(rows[0]);
  const own = (patch, wait = 80) => changePoints(rows, patch, wait);
  const label = el("input", { type: "checkbox", checked: rows.every(nameWritten), disabled: rows.every(r => !info.names[r]),
    onchange: () => own({ label: label.checked }, 0) });
  const noName = el("p", {}, "Ce diagramme n’écrit pas les noms.");
  const reset = el("button", { className: "link", onclick: () => {
    own({ color: undefined, shape: undefined, fill: undefined, size: undefined, alpha: undefined }, 0);
    buildPanel();
  } }, !settings.group ? "Comme les autres" : one ? "Comme son groupe" : "Comme leur groupe");
  const more = el("button", { className: "link", "aria-pressed": adding, title: "Ou Maj + clic", onclick: () => {
    adding = !adding;
    more.setAttribute("aria-pressed", adding);
    if (adding) say("Choisis les autres points sur la figure.");
    more.textContent = adding ? "Terminer la sélection" : "En choisir d’autres";
  } }, adding ? "Terminer la sélection" : "En choisir d’autres");
  const here = el("div", { className: "values" });
  sync.push(() => {
    noName.hidden = !places || places.named;
    if (one) here.replaceChildren(...coordinatesOf(rows[0]));
    reset.hidden = rows.every(row => !["color", "shape", "fill", "size", "alpha"].some(k => k in ownStyle(row)));
  });
  return [
    el("div", { className: "who" },
      el("div", {}, el("h3", {}, one ? nameOf(rows[0]) : `${rows.length} échantillons`),
        el("button", { className: "link", onclick: () => pick([]) }, "Fermer")),
      one ? (info.names_cols.length || info.sheet ? el("p", {}, whereInFile(rows[0])) : null) : el("ul", {}, ...rows.map(row => el("li", {}, fullName(row)))),
      one && info.group_of[rows[0]] && info.group_of[rows[0]] !== nameOf(rows[0]) ? el("p", {}, info.group_of[rows[0]]) : null,
      more, here),
    el("div", { className: "field" }, el("label", { className: "check" }, label, one ? "Écrire son nom" : "Écrire leurs noms"), noName),
    el("div", { className: "field look" },
      field("Couleur", el("input", { type: "color", value: look.color, oninput: e => own({ color: e.target.value }) })),
      field("Forme", select(labels(options.shapes), look.shape, v => own({ shape: v }))),
      field("Intérieur", select(labels(options.fills), look.fill, v => own({ fill: v })))),
    range("Taille", look.size, SIZE, v => own({ size: v })),
    range("Opacité", look.alpha, ALPHA, v => own({ alpha: v }), percent),
    el("div", { className: "field" },
      el("div", { className: "both" }, el("button", { className: "plain", onclick: () => removePoints(rows) },
        one ? "Retirer ce point" : "Retirer ces points"), reset),
      el("p", {}, "De toutes les figures et des calculs. Ton fichier ne change pas.")),
    one ? valuesOf(rows[0]) : el("p", { className: "note" }, "Leurs valeurs s’affichent quand un seul est choisi."),
  ];
}

function whereInFile(row) {
  const where = whereIs(row);
  if (!where) return info.sheet ? `Absent de la feuille « ${info.sheet} »` : "Ligne inconnue";
  return info.sheet ? `Feuille « ${info.sheet} », ${where}` : `${capital(where)} du fichier`;
}

const valueTable = rows => el("table", {}, el("tbody", {}, ...rows.map(([name, value, unit]) =>
  el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, value, unit ? el("small", {}, ` ${unit}`) : null)))));

/** Its values on this diagram, except on the curves, where they are too many. */
function coordinatesOf(row) {
  const mine = places ? places.points.filter(p => p[2] === row) : [];
  if (!mine.length) return [el("p", {}, places?.points.length ? "Il lui manque une valeur pour ce diagramme."
    : "Ce diagramme ne montre pas les échantillons un par un.")];
  return places.panels[mine[0][3]]?.[2] ? [] : [valueTable([...new Map(mine.flatMap(coordinates))])];
}

/** As written in the file. */
function valuesOf(row) {
  const all = el("div", {}, el("p", {}, "Lecture…"));
  ask("sample", { row }).then(found => all.replaceChildren(valueTable(found)), e => all.replaceChildren(el("p", {}, e.message)));
  return el("div", { className: "values" }, el("h3", {}, "Dans le fichier"), all);
}

/** Finds a sample by its name or its line, also when it is hidden under others. */
function findField() {
  const found = el("div", { className: "found" });
  const search = el("input", { type: "search", placeholder: info.across ? "Nom" : "Nom ou numéro de ligne", oninput: () => {
    const text = search.value.trim().toLowerCase();
    const rows = !text ? [] : info.names.map((_, row) => row).filter(row => !ownStyle(row).removed
      && (info.names[row].toLowerCase().includes(text) || (!info.across && String(info.lines[row]) === text)));
    const exact = row => info.names[row].toLowerCase() === text || String(info.lines[row]) === text;
    rows.sort((a, b) => exact(b) - exact(a));
    found.replaceChildren(...rows.slice(0, 6).map(row => el("button", { onclick: () => pick([row]) },
      el("span", {}, nameOf(row)), el("small", {}, whereIs(row)))),
      !text || rows.length <= 6 ? (text && !rows.length ? el("p", {}, "Aucun échantillon.") : "")
        : el("p", {}, `${rows.length - 6} de plus : précise la recherche.`));
  }, onkeydown: e => { if (e.key === "Enter") found.querySelector("button")?.click(); } });
  const box = field("Trouver un échantillon", search, { hint: "Ou clique un point de la figure." });
  search.after(found);
  return box;
}

function removedField() {
  const rows = removedRows();
  if (!rows.length) return null;
  const back = list => { changePoints(list, { removed: undefined }, 0); buildPanel(); $("#say").hidden = true; };
  return el("div", { className: "field removed" },
    el("div", { className: "label" }, plural(rows.length, "analyse") + ` retirée${rows.length > 1 ? "s" : ""}`),
    el("ul", {}, ...rows.map(row => el("li", {}, fullName(row), el("button", { className: "link", onclick: () => back([row]),
      "aria-label": `Remettre ${nameOf(row)}` }, "Remettre")))),
    rows.length > 1 ? el("button", { className: "link", onclick: () => back(rows) }, "Tout remettre") : null);
}

function namesField() {
  const box = el("div", { hidden: !settings.names });
  const list = el("div"), limit = 150;
  const fill = (text = "") => {
    const found = info.samples.filter(n => n.toLowerCase().includes(text.toLowerCase()));
    list.replaceChildren(
      tags(found.slice(0, limit), settings.named, (v, on) => change({ named: toggled(settings.named, v, on) })),
      found.length > limit ? el("p", {}, `${found.length - limit} de plus : précise la recherche.`) : "");
  };
  const search = el("input", { type: "search", placeholder: "Chercher", oninput: () => fill(search.value) });
  box.append(
    info.names_cols.length > 1 ? field("Colonne des noms", select(info.names_cols.map(c => [c, c]),
      settings.names_col ?? info.names_cols[0], v => change({ names_col: v, named: [] }))) : "",
    field("Lesquels", search, { hint: info.rows > info.max_names
      ? `Plus de ${info.max_names} analyses : choisis celles à nommer.` : "Aucun choisi : tous sont nommés." }),
    el("div", { className: "field" }, list),
    rangeField("Taille des noms", "names_size", [4, 14, 1]));
  let known;
  sync.push(() => {
    const key = JSON.stringify(info.samples);
    if (key !== known) { known = key; fill(search.value); }
  });
  return [check("Nommer les échantillons", "names", () => { box.hidden = !settings.names; }), box];
}

/** A log has its own colors and its own key, unless several cores are drawn together. */
function besidesLog(node) {
  const show = () => { node.hidden = current === "Log stratigraphique" && places?.own_colors !== false; };
  sync.push(show);
  show();
  return node;
}

/** What only concerns the open diagram. */
function ownField() {
  if (["Boîtes à moustaches", "Violons", "Histogrammes", "Matrice de nuages"].includes(current)) {
    const six = current === "Matrice de nuages" ? " Au moins 2, et 6 au plus." : "";
    return el("div", { className: "field" }, el("div", { className: "label" }, "Éléments"),
      tags(info.elements, settings.elements, (v, on) => change({ elements: toggled(settings.elements, v, on) }, 300)),
      el("p", {}, "Aucun choisi : choix automatique." + six));
  }
  if (current === "ACP (biplot)") return check("Log-ratios centrés (clr)", "clr", undefined,
    "Des concentrations somment à 100 % : quand l’une monte, les autres baissent. Les log-ratios évitent ces fausses corrélations.");
  if (current === "Spectre, autre normalisation") return normField("norm_ree");
  if (current === "Spider, autre normalisation") return normField("norm_spider");
  if (current === "Matériaux de référence") return accuracyField();
  if (current === "Profil en profondeur") return profileField();
  if (current === "Log stratigraphique") return logField();
  if (current === "Sr-Nd") return ageField();
  if (["Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)"].includes(current)) return pollutionField();
  if (current === "Seuils écologiques (TEC, PEC)") return thresholdField();
  if (current === "Eau potable (UE, OMS)") return drinkingField();
  if (current in APATITE_NOTES) return el("div", {}, el("p", { className: "note" }, APATITE_NOTES[current]));
  if (current === "Gibbs") return el("div", {}, el("p", { className: "note" },
    "Gibbs n’a pas donné d’équation pour les limites entre ses trois domaines : ils sont nommés à leur place, pas tracés."));
  if (current === "Balance ionique") return el("div", {}, el("p", { className: "note" },
    "Une eau est neutre : si cations et anions diffèrent de plus de 5 %, l’analyse est à revoir, ou un ion n’a pas été mesuré."));
  if (current.startsWith("Isochrone")) return isochronField();
  if (current === "Densité de points (2D)") {
    const axis = [["Automatique", null], ...info.numeric.map(c => [c, c])];
    return el("div", {}, selectField("Axe X", "density_x", axis), selectField("Axe Y", "density_y", axis));
  }
  return null;
}

const doi = where => el("a", { href: `https://doi.org/${where}`, target: "_blank", rel: "noopener" }, where);

/** The composition the samples are divided by, and where it was published. */
function normField(key) {
  const families = options.standards[key];
  const node = el("select", { onchange: () => { change({ [key]: node.value }); source(); } },
    ...families.map(([family, sets]) => el("optgroup", { label: family },
      ...sets.map(([id, label]) => el("option", { value: id }, label)))));
  node.value = settings[key];
  const from = el("p", { className: "note" });
  const source = () => {
    const where = families.flatMap(([, sets]) => sets).find(([id]) => id === node.value)[2];
    from.replaceChildren("Source : ", where.startsWith("10.") ? doi(where) : where);
  };
  source();
  return el("div", {}, field("Normaliser à", node), from);
}

/** What the metals are compared to: a published crust or shale, or the bottom of each core. */
function pollutionField() {
  const from = el("p", { className: "note" });
  const source = () => {
    const [, , where] = options.backgrounds.find(([id]) => id === settings.background) ?? [];
    from.replaceChildren(...(where ? ["Source : ", where.startsWith("10.") ? doi(where) : where]
      : [settings.group ? `Le niveau le plus profond de chaque groupe (${settings.group}).` : "Le niveau le plus profond du tableau.",
        " À choisir si la carotte descend plus bas que la pollution."]));
  };
  sync.push(source);
  source();
  const known = [...options.backgrounds.map(([id, label]) => [label, id]),
    ...(info.levels || settings.background === "deepest" ? [["Fond de chaque carotte", "deepest"]] : [])];
  return el("div", {},
    selectField("Fond géochimique", "background", known), from,
    current === "Facteur d'enrichissement" ? selectField("Élément de référence", "reference",
      [["Automatique", null], ...info.references.map(e => [e, e])]) : null,
    metalField(info.metals),
    el("p", { className: "note" }, "Un enrichissement n’est pas toujours une pollution : Mo, U, V et Cd s’accumulent aussi dans les fonds sans oxygène."));
}

const metalField = metals => el("div", { className: "field" }, el("div", { className: "label" }, "Métaux"),
  tags(metals, settings.metals, (v, on) => change({ metals: toggled(settings.metals, v, on) }, 300)),
  el("p", {}, "Aucun choisi : tous."));

/** Limits for the animals living in the sediment. */
const thresholdField = () => el("div", {}, metalField(info.limited),
  el("p", { className: "note" }, "Sous le TEC, un effet sur les animaux du fond est peu probable ; au-dessus du PEC, il est probable. ",
    "Seuils établis pour des sédiments d’eau douce, à prendre avec prudence en mer ou pour un sol. Source : ", doi("10.1007/s002440010075")));

/** Limits for drinking water. */
function drinkingField() {
  const from = el("p", { className: "note" });
  const source = () => {
    const [, , where] = options.guidelines.find(([id]) => id === settings.guideline);
    from.replaceChildren(settings.guideline === "EU_2020" ? "Plomb et chrome : limites en vigueur, abaissées à 5 et 25 µg/L au plus tard en 2036. * : indicateur de qualité, pas une limite de santé. "
      : "L’OMS ne fixe pas de valeur pour Na, Cl, SO₄ et Fe. ", el("a", { href: where, target: "_blank", rel: "noopener" }, "Lire le texte"));
  };
  sync.push(source);
  source();
  return el("div", {}, selectField("Limites", "guideline", options.guidelines.map(([id, label]) => [label, id])), from,
    el("p", { className: "note" }, "Sous toutes ces limites, une eau n’est pas forcément potable : bactéries, pesticides et solvants ne sont pas vus ici."));
}

const FIELD_NOTE = "Chaque ellipse contient environ 95 % des grains d’un groupe de l’article. Un grain hors des ellipses est courant : sur le porphyre de Taurus, 28 des 94 grains de forage tombent dans le champ des porphyres.";
const APATITE_NOTES = {
  "Apatite : roche ou gisement": "Les gabbros de dorsale et beaucoup de diorites sans minerai tombent aussi dans le champ des gisements. " + FIELD_NOTE,
  "Apatite : type de gisement": "Pour des grains qui viennent d’un gisement. Avec Mg et Pb, un deuxième diagramme s’ajoute. " + FIELD_NOTE,
  "Apatite : porphyres et skarns": "Pour des grains qui viennent d’un porphyre ou d’un skarn. " + FIELD_NOTE,
  "Apatite : F, Cl, OH": "OH n’est pas mesuré : c’est la place que F et Cl laissent dans le minéral.",
};

/** The columns of a log: which core, which elements or minerals, which events across. */
function profileField() {
  const columns = tags(info.columns_of_profile, settings.columns,
    (v, on) => change({ columns: toggled(settings.columns, v, on) }, 300));
  const marks = el("textarea", { rows: 3, value: settings.marks, placeholder: "2,5 - 3 : Zone 1\n5 : Niveau 2",
    oninput: () => change({ marks: marks.value }, 500) });
  return el("div", {}, coreField(),
    el("div", { className: "field" }, el("div", { className: "label" }, "Colonnes"), columns,
      el("p", {}, "Aucune choisie : choix automatique. 10 au plus.")),
    field("Événements", marks, { hint: "Un par ligne : une profondeur ou un intervalle, puis son nom." }),
    paletteSelect("Couleurs des colonnes", "column_colors"));
}

const coreField = () => info.groups.length > 1
  ? field("Carotte ou coupe", select([["Toutes ensemble", ""], ...info.groups.map(g => [g.name, g.name])],
    info.groups.some(g => g.name === settings.core) ? settings.core : "", v => change({ core: v }))) : null;

/** A picto as the figure draws it. */
function pictoIcon({ strokes, color }) {
  const SVG = "http://www.w3.org/2000/svg", svg = document.createElementNS(SVG, "svg");
  const ink = color || "#000";
  svg.setAttribute("viewBox", "-68 -68 136 136");
  svg.setAttribute("aria-hidden", "true");
  for (const [kind, xs, ys] of strokes) {
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", "M" + xs.map((x, i) => `${x} ${-ys[i]}`).join("L") + (kind === "line" ? "" : "Z"));
    path.setAttribute("fill", kind === "ink" ? ink : kind === "paper" ? "#fff" : "none");
    path.setAttribute("stroke", ink);
    path.setAttribute("stroke-width", kind === "ink" ? 3 : 9);
    svg.append(path);
  }
  return svg;
}

const pictoNamed = name => options.facies.pictos.flatMap(k => k.pictos).find(p => p.french === name);
const libraryAt = { facies: 0, pictos: 0, ages: 0 };        // what the lists show, kept from one figure to the next

/** One family of a library at a time: a list to choose it, then its buttons. */
function shelf(label, of, families, buttons) {
  const inside = el("div", { className: "tags shelf" });
  const fill = () => {
    inside.replaceChildren(...buttons(families[libraryAt[of]]));
    inside.scrollTop = 0;
  };
  fill();
  return [field(label, select(families.map((f, i) => [f.french, i]), libraryAt[of], i => { libraryAt[of] = i; fill(); })), inside];
}

/** The log: what is typed in each box is drawn at once, one thing per line. */
function logField() {
  const box = (label, key, rows, placeholder, hint) => {
    const area = el("textarea", { rows, value: settings[key], placeholder, spellcheck: false, className: "typed",
      oninput: () => change({ [key]: area.value }, 600),
      onkeydown: e => {                           // cells typed by hand as they would be pasted
        if (e.key !== "Tab" || e.shiftKey || !/^[\d.,\s-]+$/.test(lineOf(area).text)) return;
        e.preventDefault();
        put(area, "\t");
      } });
    return { area, node: field(label, area, { hint }) };
  };
  const put = (area, text) => {
    area.setRangeText(text, area.selectionStart, area.selectionEnd, "end");
    area.dispatchEvent(new Event("input"));
  };
  const lineOf = area => {
    const from = area.value.lastIndexOf("\n", area.selectionStart - 1) + 1, end = area.value.indexOf("\n", from);
    return { text: area.value.slice(from, end < 0 ? undefined : end), end: end < 0 ? area.value.length : end };
  };
  const START = /^\s*[\d.,]+\s*(?:-|–|à|\t)\s*([\d.,]+)(?=\s*(?::|\t|$))/;
  /** "De … à …", for the next line of a box: it begins where the last one ends. */
  const between = area => {
    const [least, most] = info.level_range || ["", ""], top = most - least > 5 ? Math.floor(least) : least;
    const next = () => area.value.split("\n").map(line => line.match(START)?.[1]).filter(Boolean).at(-1) ?? String(top).replace(".", ",");
    const input = (label, value) => el("input", { type: "text", inputMode: "decimal", ariaLabel: label, value });
    const from = input("De", next()), to = input("À", "");
    const say = el("p", { hidden: true }, "Écris d’abord « à » : la fin de la couche.");
    const usable = i => /^-?\d+(?:[.,]\d+)?$/.test(i.value.trim());
    area.addEventListener("input", () => { from.value = next(); });
    to.addEventListener("input", () => { say.hidden = true; });
    return {
      node: el("div", { className: "field" }, el("div", { className: "label" }, "Nouvelle couche : ses limites, puis son nom"), el("div", { className: "between" }, "De", from, "à", to, info.level_unit || ""), say),
      take() {
        if (!usable(from) || !usable(to)) return null;
        const line = `${from.value.trim()} - ${to.value.trim()}`;
        to.value = "";
        return line;
      },
      ask() { say.hidden = false; to.focus(); },
    };
  };
  /** A click on a name: a new line when "à" is filled, otherwise the line of the cursor, which it renames or completes. */
  const write = (area, levels, said, renames) => {
    const line = levels.take();
    if (line) {
      const before = area.value.trimEnd();
      area.setSelectionRange(before.length, area.value.length);
      put(area, `${before && "\n"}${line} : ${said}`);
    } else {
      const { text, end } = lineOf(area), start = text.match(START)?.[0];
      if (!start) return levels.ask();
      area.setSelectionRange(renames ? end - text.length : end, end);
      put(area, renames ? start + (start.includes("\t") ? "\t" : " : ") + said : word(text, said));
    }
    area.scrollTop = area.scrollHeight;
  };
  const chips = (words, onpick) => el("div", { className: "tags" }, ...words.map(word =>
    el("button", { type: "button", onclick: () => onpick(word) }, word)));

  const pictos = (area, levels) => shelf("Pictos", "pictos", options.facies.pictos, family => family.pictos.map(p =>
    el("button", { type: "button", onclick: () => write(area, levels, p.french) }, pictoIcon(p), p.french)));
  const curves = box("Courbes", "curves", 4, "d13C bulk + d13C n-C27\nHg : 50\nHg/TOC si TOC > 0.5",
    "Une colonne par ligne. Vide : choix automatique.");
  const missing = el("p", { className: "note", hidden: true });
  const told = () => {
    const names = current === "Log stratigraphique" && settings.curves.trim() ? places?.ignored || [] : [];
    missing.hidden = !names.length;
    missing.textContent = "Pas trouvé dans le tableau : " + names.join(", ");
  };
  const unread = el("p", { className: "note", hidden: true });
  const toldToo = () => {
    const words = current === "Log stratigraphique" && settings.facies.trim() ? places?.unread || [] : [];
    unread.hidden = !words.length;
    unread.textContent = "Pas reconnu : " + words.join(", ");
  };
  const notAges = el("p", { className: "note", hidden: true });
  const toldAges = () => {
    const words = current === "Log stratigraphique" && settings.ages.trim() ? places?.not_ages || [] : [];
    notAges.hidden = !words.length;
    notAges.textContent = "Hors de la charte, sans couleur : " + words.join(", ");
  };
  const tellers = [told, toldToo, toldAges];
  const outOfSight = el("p", { className: "note", hidden: true });
  tellers.push(() => {
    const words = current === "Log stratigraphique" && settings.ages.trim() ? places?.hidden_ages || [] : [];
    outOfSight.hidden = !words.length;
    outOfSight.textContent = `Pas dans les colonnes choisies : ${words.join(", ")}. ${words.length > 1 ? "Coche leurs colonnes pour les" : "Coche sa colonne pour le"} voir.`;
  });
  sync.push(...tellers);
  tellers.forEach(tell => tell());
  /** Columns of the log, shown or not; what is typed stays. */
  const usual = ["period", "epoch", "age", "layers", "environment", "facies", "beds", "pictos"];
  const picks = columns => el("div", { className: "field", role: "group", ariaLabel: "Montrer" }, el("div", { className: "label" }, "Montrer"),
    el("div", { className: "picks" }, ...columns.map(([id, name]) =>
      el("label", { className: "check" }, el("input", { type: "checkbox", checked: (settings.log_columns || usual).includes(id), onchange: e => {
        const kept = new Set(settings.log_columns || usual);
        if (e.target.checked) kept.add(id); else kept.delete(id);
        change({ log_columns: [...kept] });
      } }), name))));
  const ages = box("Âges", "ages", 4, "10 - 13 : Turonien\n13 - 18 : Cénomanien",
    "Un étage apporte sa série et son système.");
  const layers = box("Autres colonnes", "layers", 5, "Formation\n10 - 14 : Formation A\n14 - 18 : Formation B #F4C27A",
    "Un titre, puis ses intervalles. Une couleur peut finir la ligne, ici comme dans les autres cases.");
  const beds = box("Roches", "beds", 4, "10 - 12 : sable, glauconie\n12 - 15 : argile, racines, 80 %",
    "Des lignes collées depuis Excel marchent aussi : haut, bas, roche. Un nombre en % règle la largeur du banc.");
  const facies = box("Faciès", "facies", 4, "10 - 12 : barre de méandre, rides\n12 - 15 : plaine d’inondation, racines",
    "Le milieu suit le faciès. Un nom à toi marche aussi.");
  const milieus = [...options.facies.environments, ...options.facies.codes];
  const marks = box("Repères", "marks", 5, "11 - 12 : Zone 1\n16 : Niveau 2\nHg | 13 : Pic 1\nd13C bulk | 15 - 14 : Baisse");
  const key = box("Noms et couleurs", "log_key", 3, "coquilles : Coquilles d’Unio\nargile : Argile silteuse #E9E4DA\nlacune :",
    "Une roche, un picto, un âge ou un faciès, son nom dans la légende, sa couleur. Rien après « : » le retire de la légende.");
  const typed = (label, key, placeholder, hint, read = v => v) => {
    const input = el("input", { type: "text", value: settings[key] ?? "", placeholder, oninput: () => {
      const value = read(input.value);
      if (value !== undefined) change({ [key]: value }, 600);
    } });
    return field(label, input, { hint });
  };
  const number = text => {
    const value = Number(text.replace(",", "."));
    return !text.trim() ? null : value > 0 ? value : undefined;
  };
  const color = (label, key) => field(label, el("input", { type: "color", value: settings[key],
    oninput: e => change({ [key]: e.target.value }, 80) }));
  const cm = v => `${String(v).replace(".", ",")} cm`;
  const word = (text, w) => !text.trim() ? w : /[:,]\s*$|\t$/.test(text) ? (/\s$/.test(text) ? "" : " ") + w
    : /[:\t]\s*\S/.test(text) ? `, ${w}` : ` : ${w}`;
  const [ageLevels, bedLevels, faciesLevels] = [ages, beds, facies].map(({ area }) => between(area));
  const parts = [
    ["Courbes", () => [curves.node, missing,
      chips(info.columns_of_profile.map(c => c.replace(/\s*[([][^()[\]]+[)\]]\s*$/, "")), c => {
        const { text, end } = lineOf(curves.area);
        curves.area.setSelectionRange(end, end);
        put(curves.area, (text.trim() ? "\n" : "") + c);
      }),
      check("Montrer les points", "log_points"),
      fold("Rapports, seuils, échelles, couleurs", el("ul", {},
        ...[["A + B", "deux courbes sur le même axe"], ["A/B", "un rapport"], ["A : 50", "une ligne à 50"],
          ["A : 0 à 1 nom", "une bande grise"], ["A log", "une échelle logarithmique"],
          ["A si B > 0.5", "seulement les échantillons où B dépasse 0,5"], ["A #C4302B tirets", "la couleur et le trait, ou pointillés"],
          ["A [0 - 60]", "les bornes de l’axe, [60 - 0] l’inverse"], ["A \"Mercure (ppb)\"", "un autre nom"]].map(([typed, does]) =>
          el("li", {}, el("code", {}, typed), " : " + does))))]],
    ["Âges", () => [picks([["period", "Système"], ["epoch", "Série"], ["age", "Étage"], ["era", "Érathème"], ["eon", "Éonothème"]]),
      ages.node, notAges, outOfSight, ageLevels.node,
      ...shelf("Système", "ages", options.ages, family => family.units.map(unit =>
        el("button", { type: "button", className: "facies", style: `border-left-color: ${unit.color}`, onclick: () => write(ages.area, ageLevels, unit.french, true) },
          unit.french, el("small", {}, unit.rank)))),
      fold("Autres colonnes : formation, unité…", picks([["layers", "Autres colonnes"]]), layers.node),
      el("p", { className: "source" }, "Noms et couleurs : ",
        el("a", { href: "https://stratigraphy.org/chart", target: "_blank", rel: "noopener" }, "charte chronostratigraphique internationale"), ", ICS, CC BY 4.0.")]],
    ["Roches", () => [picks([["beds", "Lithologie"]]), beds.node, bedLevels.node,
      el("div", { className: "label" }, "Roche"), chips(options.facies.rocks.map(r => r.toLowerCase()), r => write(beds.area, bedLevels, r)),
      ...pictos(beds.area, bedLevels)]],
    ["Faciès", () => [picks([["environment", "Milieu"], ["facies", "Faciès"], ["pictos", "Pictos"]]), facies.node, unread, faciesLevels.node,
      ...shelf("Milieu de dépôt", "facies", milieus, milieu => milieu.facies.map(f =>
        el("button", { type: "button", className: "facies", style: `border-left-color: ${milieu.color || "#C8C8C8"}`,
          onclick: () => write(facies.area, faciesLevels, [f.code || f.french.replace(/\s*\(.*\)/, ""), ...f.pictos].join(", "), true) },
          el("span", {}, f.code ? el("b", {}, f.code + " ") : null, f.french),
          el("span", { className: "icons" }, ...f.pictos.map(name => pictoIcon(pictoNamed(name))))))),
      el("p", { className: "note" }, "Un faciès vient avec ses pictos habituels. Efface ceux que tu n’as pas vus."),
      ...pictos(facies.area, faciesLevels),
      selectField("Écrire dans la colonne", "log_facies_text", [["Le nom, ou le code si trop petit", "auto"], ["Toujours le nom", "name"], ["Toujours le code", "code"]])]],
    ["Repères", () => [marks.node, el("ul", {},
      ...[["11 - 12 : Zone 1", "une bande de couleur"], ["11 - 12", "une bande grise"], ["16 : Niveau 2", "une ligne"], ["Hg | 13 : Pic 1", "un nom sur la courbe Hg"],
        ["Hg | 15 - 14 : Baisse", "une flèche sur la courbe Hg"]].map(([typed, does]) => el("li", {}, el("code", {}, typed), " : " + does)))]],
    ["Aspect", () => [
      selectField("Langue du log", "log_language", [["Anglais", "en"], ["Français", "fr"]]),
      selectField("Légende du log", "log_key_place", [["En bas", "bottom"], ["À droite", "right"], ["Sans légende", "none"]]),
      rangeField("Hauteur de la coupe", "log_height", [5, 60, 0.5], cm),
      rangeField("Largeur des courbes", "log_curve_width", [1.5, 12, 0.1], cm),
      typed("Montrer seulement", "log_window", "12 - 14", "Un intervalle de l’échelle. Vide : toute la coupe."),
      fold("Noms et couleurs de la légende", key.node),
      fold("Échelle et autres largeurs",
        typed("Titre de l’échelle", "log_scale", "Titre de départ"),
        typed("Une graduation tous les", "log_step", "Automatique", null, number),
        rangeField("Largeur de la lithologie", "log_bed_width", [1, 8, 0.1], cm),
        rangeField("Largeur des âges et du milieu", "log_layer_width", [0.5, 5, 0.1], cm),
        rangeField("Largeur des faciès", "log_facies_width", [0.5, 6, 0.1], cm),
        rangeField("Taille des pictos", "log_picto_size", [0.5, 3, 0.1], v => `× ${String(v).replace(".", ",")}`)),
      fold("Couleurs et traits",
        selectField("Couleurs des courbes", "log_colors", [["Noir", null], ...options.palettes.map(([name, id]) => [name, id])], {},
          { hint: "Pour la première courbe de chaque colonne. Plusieurs carottes ensemble gardent la couleur de leur groupe." }),
        rangeField("Épaisseur des courbes", "log_line", [0.2, 5, 0.1], v => String(v).replace(".", ",")),
        color("Zones nommées", "log_band"), color("Lignes, flèches et noms des repères", "log_accent"))]],
  ];
  const inside = el("div");
  const tabs = el("div", { className: "parts", role: "group", ariaLabel: "Parties du log" }, ...parts.map(([name]) =>
    el("button", { type: "button", onclick: () => open(name) }, name)));
  const open = name => {
    partOfLog = name;
    [...tabs.children].forEach(b => b.setAttribute("aria-pressed", b.textContent === name));
    inside.replaceChildren(...parts.find(([n]) => n === name)[1]().filter(Boolean));
    syncPanel();
  };
  open(partOfLog);
  return el("div", { className: "log" }, coreField(), tabs, inside);
}
let partOfLog = "Courbes";

const paletteSelect = (label, key) => selectField(label, key, options.palettes.map(([name, id]) => [name, id]));

/** The look of every figure, in one choice. */
function lookField() {
  const color = field("Couleur des bandeaux", el("input", { type: "color", value: settings.band_color,
    oninput: e => change({ band_color: e.target.value }, 80) }));
  return el("div", {}, field("Style des figures", select([["Simple", "simple"], ["Poster : bandeaux et cadres épais", "band"]], settings.look, v => {
    change(v === "band" ? { look: v, font: "Carlito", palette: "Log" } : { look: v, font: "sans-serif", palette: "Okabe-Ito" });
    buildPanel();
  })), settings.look === "band" || current === "Profil en profondeur" ? color : null);
}

/** Where the recommended values come from, and the measured ones beside them. */
function accuracyField() {
  const list = el("ul", { className: "note" });
  sync.push(() => list.replaceChildren(...info.materials.map(m => el("li", {}, `${m.name} : `,
    ...m.sources.flatMap(([reference, where], i) => [i ? " ; " : "", `${reference}, `, doi(where)])))));
  return el("div", { className: "field" }, el("div", { className: "label" }, "Valeurs recommandées"), list,
    el("button", { className: "link", onclick: async () => {
      const [head, ...rows] = await ask("accuracy", { settings: JSON.stringify(settings) });
      const order = [1, 6, 3, 5, 4, 2];   // the difference first: a phone shows three or four columns
      dialog(el("h2", {}, "Mesuré et recommandé"),
        el("p", {}, "Oxydes en %, éléments en ppm. Un minéral naturel varie d’un cristal à l’autre : sa valeur est la moyenne des sources citées. ", el("button", { className: "link", onclick: () =>
          save("\ufeff" + [head, ...rows].map(r => r.join(";")).join("\n"), "materiaux_de_reference.csv") }, "Télécharger (.csv)")),
        ...[...new Set(rows.map(r => r[0]))].flatMap(name => [el("h3", {}, name),
          el("div", { className: "wide" }, el("table", {},
            el("thead", {}, el("tr", {}, ...order.map(i => el("th", {}, head[i])))),
            el("tbody", {}, ...rows.filter(r => r[0] === name).map(r =>
              el("tr", {}, ...order.map(i => el("td", {}, r[i])))))))]));
    } }, "Voir le tableau des écarts"));
}

/** The analyses of glasses and minerals of known composition, among the samples. */
function materialsField() {
  const box = check("Retirer les matériaux de référence", "hide_materials", undefined, " ");
  sync.push(() => {
    box.hidden = !info.materials.length;
    box.lastChild.textContent = info.materials.map(m => `${m.name} (${m.count})`).join(", ")
      + ". Ils restent dans le diagramme «\u00a0Matériaux de référence\u00a0».";
  });
  return box;
}

/** One line or several, and the errors the table does not give. */
function isochronField() {
  const [x, y] = current.endsWith("Rb-Sr") ? ["⁸⁷Rb/⁸⁶Sr", "⁸⁷Sr/⁸⁶Sr"] : ["¹⁴⁷Sm/¹⁴⁴Nd", "¹⁴³Nd/¹⁴⁴Nd"];
  const percent = (ratio, key, min, max) => {
    const input = el("input", { type: "number", min, max, step: "any", value: settings[key], oninput: () =>
      input.value !== "" && input.validity.valid && change({ [key]: +input.value }, 400) });
    return field(`Incertitude sur ${ratio} (%, 2σ)`, input);
  };
  const given = el("p", { className: "note" }, "Incertitudes lues dans ton tableau.");
  const assumed = el("div", {}, percent(x, "iso_x", 0.01, 20), percent(y, "iso_y", 0.0001, 1),
    el("p", { className: "note" }, "Supposées là où ton tableau n’en donne pas (colonne 2σ ou 2SE à droite du rapport). L’âge et le MSWD en dépendent."));
  sync.push(() => {
    given.hidden = !info.errors_given[current];
    assumed.hidden = !given.hidden;
  });
  return el("div", {},
    settings.group ? check("Une isochrone par groupe", "iso_by_group", undefined,
      "Une isochrone n’a de sens que pour des roches ou minéraux formés ensemble.") : null,
    given, assumed);
}

/** Ratios brought back to the age of the rocks. */
function ageField() {
  const { value, column, given } = info.initial;
  if (given.includes("87Sr/86Sr") && given.includes("eNd"))
    return el("p", { className: "note" }, "Rapports initiaux de ton tableau, tracés tels quels.");
  const age = el("input", { type: "number", min: 0, max: 4567, step: "any", placeholder: "Non corrigé",
    value: settings.age ?? "", disabled: value !== null || settings.age_column, oninput: () =>
      change({ age: age.value !== "" && age.validity.valid ? +age.value : null }, 400) });
  const report = el("p", { className: "note" });
  sync.push(() => {
    const r = info.initial.report;
    const lone = given.length === 1 || (given.length && !given.includes("87Sr/86Sr"));
    const wrong = !age.validity.valid;
    report.hidden = !r && !lone && !wrong;
    report.textContent = wrong ? "L’âge va de 0 à 4567 Ma. En attendant, les rapports ne sont pas corrigés." : !r ? "Attention : dans ton tableau, un des deux rapports est initial et l’autre mesuré."
      : `${plural(r.done, "analyse")} sur ${r.total} ramenée${r.done > 1 ? "s à leur" : " à son"} âge.`
        + (r.done < r.total ? " Les autres ne sont pas tracées : il leur manque l’âge ou une teneur." : "")
        + (r.low ? ` ${plural(r.low, "analyse")} sous 0,69897, le plus bas ⁸⁷Sr/⁸⁶Sr possible : `
          + "âge trop vieux, ou Rb et Sr déplacés depuis." : "");
  });
  return el("div", {},
    field("Rapports initiaux : âge en Ma", age, { hint: value ?? "Vide : rapports mesurés, tels que dans le tableau." }),
    column === null ? check("Prendre la colonne Age du tableau", "age_column",
                            () => { age.disabled = value !== null || settings.age_column; }) : null,
    report);
}

function cleaningFold() {
  const more = el("div"), report = el("p", { className: "note" });
  const flip = () => more.replaceChildren(...[
    settings.totals ? range("Total minimal (%)", settings.total_min, [80, 100, 1], v => change({ total_min: v }, 150)) : null,
    settings.totals ? range("Total maximal (%)", settings.total_max, [100, 120, 1], v => change({ total_max: v }, 150)) : null,
    settings.outliers ? range("Seuil (plus bas : plus strict)", settings.threshold, [1.5, 6, 0.5], v => change({ threshold: v }, 150)) : null,
    settings.outliers && settings.group ? check("Calcul groupe par groupe", "per_group") : null,
  ].filter(Boolean));
  flip();
  sync.push(() => {
    const c = info.cleaning;
    report.hidden = !c;
    if (!c) return;
    report.replaceChildren(c.flags.length
      ? `${plural(c.flags.length, "valeur")} hors norme : ${plural(c.cells, "cellule")} vidée${c.cells > 1 ? "s" : ""}, `
        + `${plural(c.rows, "analyse")} retirée${c.rows > 1 ? "s" : ""}. ` : "Rien à retirer.");
    if (c.flags.length) report.append(el("button", { className: "link", onclick: () => dialog(
      el("h2", {}, "Valeurs hors norme"),
      el("table", {}, el("thead", {}, el("tr", {}, ...["Échantillon", "Ligne", "Colonne", "Valeur", "Raison"].map(t => el("th", {}, t)))),
        el("tbody", {}, ...c.flags.slice(0, 500).map(row => el("tr", {}, ...row.map(v => el("td", {}, v)))))),
      c.flags.length > 500 ? el("p", {}, `Les 500 premières sur ${c.flags.length}.`) : null) }, "Voir la liste"));
  });
  return fold("Valeurs bizarres",
    check("Retirer les valeurs impossibles", "impossible", undefined, "Concentration négative, oxyde au-dessus de 100 %, rapport isotopique hors plage."),
    check("Retirer les totaux d’oxydes loin de 100 %", "totals", flip),
    field("Valeurs très écartées", select([["Garder", null], ["Retirer (MAD, robuste)", "mad"], ["Retirer (IQR, boîte à moustaches)", "iqr"]],
      settings.outliers, v => { change({ outliers: v }); flip(); })),
    more,
    check("Retirer toute l’analyse, pas seulement la valeur", "drop"),
    report);
}

function titleField() {
  const input = el("input", { type: "text", placeholder: "Titre de départ", value: settings.titles[current] || "",
    oninput: () => {
      const { [current]: _, ...others } = settings.titles;
      change({ titles: input.value ? { ...others, [current]: input.value } : others }, 300);
    } });
  return field("Titre de ce diagramme", input);
}

// Kept out of the settings file: they belong to one table, not to a style
const TABLE_ONLY = ["impossible", "totals", "total_min", "total_max", "outliers", "threshold", "per_group", "drop", "hide_materials",
                    "points", "named", "names_col", "density_x", "density_y", "age", "age_column",
                    "iso_by_group", "iso_x", "iso_y", "columns", "core", "marks", "curves", "layers", "beds", "facies", "ages", "log_window", "log_scale", "log_step", "background", "reference", "metals"];

function keepField() {
  const file = el("input", { type: "file", accept: ".json", hidden: true, onchange: async () => {
    let given;
    try { given = JSON.parse(await file.files[0].text()); } catch { given = null; }
    if (!given || !Object.keys(settings).some(k => k in given)) return say("Ce fichier ne contient pas de réglages de ce site.");
    const answer = await ask("update", { settings: JSON.stringify({ ...settings, ...given }) });
    remember(null);
    info = answer;
    replaceSettings(answer.settings);
    say("Réglages repris.");
  } });
  return el("div", { className: "keep" },
    el("button", { className: "plain", onclick: () => {
      const style = Object.fromEntries(Object.entries(settings).filter(([k]) => !TABLE_ONLY.includes(k)));
      save(JSON.stringify(style, null, 1), "style_geochem.json");
    } }, "Enregistrer ces réglages"),
    el("button", { className: "link", onclick: () => file.click() }, "Reprendre des réglages"),
    el("button", { className: "link", onclick: async () => {
      const start = (await ask("update", { settings: "{}" })).settings;
      remember(null);
      replaceSettings(start);
    } }, "Revenir au départ"),
    file);
}

function paletteField() {
  const strip = el("div", { className: "colors", "aria-hidden": true });
  const paint = name => strip.replaceChildren(...options.palettes.find(p => p[1] === name)[2].map(c => {
    const bar = el("i");
    bar.style.background = c;
    return bar;
  }));
  paint(settings.palette);
  const node = field("Palette", select(labels(options.palettes), settings.palette, v => {
    paint(v);
    change({ palette: v, groups: forAll("color") });
  }));
  node.append(strip);
  return node;
}

function buildPanel() {
  sync = [];
  const scroll = $("#set").scrollTop, grouped = settings.group !== null;
  const sizes = [["size", "Taille", SIZE], ["alpha", "Opacité", ALPHA, percent]].map(([key, label, limits, show]) =>
    range(label, settings[key], limits, v => change({ [key]: v, groups: forAll(key) }, 120), show));
  const history = el("div", { className: "history" }, el("h2", {}, picked.length ? "Sélection" : "Réglages"),
    el("button", { className: "link", id: "undo", title: "Ctrl+Z", onclick: undo }, "Annuler"),
    el("button", { className: "link", id: "redo", title: "Ctrl+Maj+Z", onclick: redo }, "Rétablir"));
  const points = [
    lookField(),
    field("Colorer par", select([["Une seule couleur", null], ...info.group_options.map(c => [c === "Rock_type" ? "Lithologie" : c, c])],
      settings.group, v => { change({ group: v }); buildPanel(); })),
    pointsForAll(),
    ...sizes,
    ...namesField(),
    besidesLog(grouped ? groupsField() : field("Couleur", el("input", { type: "color", value: settings.color,
      oninput: e => change({ color: e.target.value }, 80) }))),
    grouped ? besidesLog(paletteField()) : null,
    fold("Plus de formes et de contours",
      selectField(grouped ? "Forme de tous les points" : "Forme", "shape",
        [[grouped ? "Une forme par groupe" : "Rond", "varied"], ...labels(options.shapes)], { get groups() { return forAll("shape"); } }),
      field("Intérieur", select([...labels(options.fills), ...(grouped ? [["Un par groupe", "varied"]] : [])], settings.fill,
        v => { change({ fill: v, groups: forAll("fill") }); buildPanel(); })),
      selectField("Contour des points pleins", "outline", options.outlines.map(o => [o, o])),
      rangeField("Épaisseur du contour", "outline_width", [0, 4, 0.2]),
      el("div", { className: "field" }, el("button", { className: "link", onclick: async () => {
        const url = URL.createObjectURL(new Blob([await ask("symbols")], { type: "image/png" }));
        dialog(el("h2", {}, "Tous les symboles"), el("img", { src: url, alt: "Chaque forme avec chaque intérieur" }));
      } }, "Voir tous les symboles"))),
  ].filter(Boolean);
  $("#set").replaceChildren(...(picked.length ? [history, ...pointCard()] : [
    history,
    findField(),
    removedField(),
    ownField(),
    materialsField(),
    ...(current === "Log stratigraphique" ? [fold("Points et style", ...points)] : points),
    fold("Titre, axes et légende",
      titleField(),
      rangeField("Taille du titre", "title_size", [8, 24, 1]),
      check("Titre en gras", "title_bold"),
      selectField("Police", "font", [["Sans empattement", "sans-serif"], ["Avec empattement", "serif"], ["Carlito, proche de Calibri", "Carlito"]]),
      rangeField("Taille du texte", "font_size", [6, 18, 1]),
      rangeField("Taille des noms d’axes", "label_size", [6, 20, 1]),
      rangeField("Taille des graduations", "tick_size", [6, 18, 1]),
      check("Grille", "grid"),
      besidesLog(selectField("Légende", "legend_loc", [["Au mieux", "best"], ["En haut à droite", "upper right"], ["En haut à gauche", "upper left"],
        ["En bas à droite", "lower right"], ["En bas à gauche", "lower left"]])),
      rangeField("Taille de la légende", "legend_size", [6, 16, 1])),
    cleaningFold(),
    fold("Fichiers",
      el("div", { className: "field" }, el("div", { className: "label" }, "Formats"),
        tags(options.formats, settings.formats, (v, on) => {
          change({ formats: options.formats.filter(f => toggled(settings.formats, v, on).includes(f)) });
        }),
        el("p", {}, "Le format EPS ne connaît pas la transparence.")),
      rangeField("Résolution du PNG (points par pouce)", "dpi", [72, 600, 1])),
    keepField(),
  ]).filter(Boolean));
  syncPanel();
  showHistory();
  $("#set").scrollTop = scroll;
}

// ── Start ────────────────────────────────────────────────────────────────────

// The page was reloaded over a table: the same one comes back
{
  const kept = location.hash === "#outil" && work.mine() && await work.read(work.mine());
  if (kept) open(kept.table.request, kept.table.label, kept.state);
  else {
    if (location.hash) history.replaceState(null, "", location.pathname);
    offerResume();
  }
}
