// Python (Pyodide) in its own thread, so that the page never freezes. The table stays here.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";

const PYTHON = `
import json, sys
sys.path.insert(0, "web")
import studio

current = None

def open_table(example, name, data):
    global current
    current = studio.Studio.example(example) if example else studio.Studio.read(name, data.to_bytes())
    return json.dumps(current.describe())

def change_sheet(sheet):
    global current
    current = current.on_sheet(sheet)
    return json.dumps(current.describe())

def update(settings):
    return json.dumps(current.describe(json.loads(settings)))

def draw(name, settings, fmt, dpi):
    return current.draw(name, json.loads(settings), fmt, dpi)

def show(name, settings, dpi):
    png, places = current.show(name, json.loads(settings), dpi)
    return png, json.dumps(places)

def read_as(changes, settings):
    global current
    current, settings = current.read_as(json.loads(changes), json.loads(settings))
    return json.dumps(current.describe(settings))

def sample(row):
    return json.dumps(current.sample(row))

def accuracy(settings):
    return json.dumps(current.accuracy(json.loads(settings)))

def archive(settings, progress):
    return current.archive(json.loads(settings), progress)

symbols, rocks, options = studio.symbols, studio.rocks, json.dumps(studio.OPTIONS)
`;

let py;
const call = name => py.globals.get(name);
const step = (text, share) => postMessage({ step: text, share });
const bytes = proxy => { const array = proxy.toJs(); proxy.destroy(); return array; };

async function start() {
  step("Chargement de Python", 0.1);
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  py = await loadPyodide({ indexURL: PYODIDE });
  step("Chargement des bibliothèques", 0.35);
  const [, app] = await Promise.all([
    py.loadPackage(["pandas", "matplotlib"], { messageCallback() {} }),
    fetch("app.tar.gz").then(r => { if (!r.ok) throw Error(r.status); return r.arrayBuffer(); }),
  ]);
  py.unpackArchive(app, "gztar");
  step("Préparation des diagrammes", 0.8);
  py.runPython(PYTHON);
  postMessage({ ready: JSON.parse(call("options")) });
}
const started = start();
started.catch(() => postMessage({ failed: true }));

// Fetched the first time they are needed
const loaded = new Set();
async function need(name, load) {
  if (loaded.has(name)) return;
  await load();
  loaded.add(name);
}
const scipy = () => need("scipy", () => py.loadPackage("scipy", { messageCallback() {} }));

const actions = {
  async open({ example, name, data }) {
    if (/\.xls[xm]?$/i.test(name || "")) await need("excel", async () => {
      await py.loadPackage(["micropip", "python-calamine"], { messageCallback() {} });
      await py.pyimport("micropip").install("openpyxl");
    });
    return JSON.parse(call("open_table")(example, name, data));
  },
  sheet: ({ sheet }) => JSON.parse(call("change_sheet")(sheet)),
  update: ({ settings }) => JSON.parse(call("update")(settings)),
  async draw({ name, settings, fmt, dpi }) {
    if (name === "Dendrogramme" || name.startsWith("Isochrone")) await scipy();
    return bytes(call("draw")(name, settings, fmt, dpi));
  },
  async show({ name, settings, dpi }) {
    if (name === "Dendrogramme" || name.startsWith("Isochrone")) await scipy();
    const found = call("show")(name, settings, dpi);
    const answer = { png: bytes(found.get(0)), places: JSON.parse(found.get(1)) };
    found.destroy();
    return answer;
  },
  read_as: ({ changes, settings }) => JSON.parse(call("read_as")(changes, settings)),
  accuracy: ({ settings }) => JSON.parse(call("accuracy")(settings)),
  sample: ({ row }) => JSON.parse(call("sample")(row)),
  async archive({ settings }) {
    await scipy();
    return bytes(call("archive")(settings, (done, total) => postMessage({ done, total })));
  },
  symbols: () => bytes(call("symbols")()),
  rocks: () => bytes(call("rocks")()),
};

// One request at a time, in order
let queue = started.catch(() => {});
onmessage = ({ data: { id, action, ...args } }) => {
  queue = queue.then(async () => {
    try {
      postMessage({ id, result: await actions[action](args) });
    } catch (e) {
      const line = String(e.message).trim().split("\n").pop();
      postMessage({ id, error: line.replace(/^ValueError: /, "") });
    }
  });
};
