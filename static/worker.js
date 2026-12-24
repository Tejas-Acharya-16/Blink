// Runs Blink's own Python files (the same ones app.py uses) in the visitor's browser with Pyodide.
const CDN = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const FILES = ['blink.py', 'policy.py', 'payments.py', 'reader.py', 'store.py', 'gate.py', 'api.py'];
let py;

async function boot() {
  postMessage({step: 'Loading Python (1 of 3)'});
  const {loadPyodide} = await import(CDN + 'pyodide.mjs');
  py = await loadPyodide({indexURL: CDN});
  postMessage({step: 'Loading the photo checker (2 of 3)'});
  const sources = Promise.all(FILES.map(async f => { const r = await fetch('py/' + f); if (!r.ok) throw new Error(f + ' is missing'); return [f, await r.text()]; }));
  await py.loadPackage(['numpy', 'opencv-python']);
  for (const [f, text] of await sources) py.FS.writeFile(f, text);
  postMessage({step: 'Starting (3 of 3)'});
  await py.runPythonAsync(`
import sys
sys.path.insert(0, '.')
import payments, reader
from api import Api, to_bytes
_api = Api('/blink-data', payments.DryRun(), reader.Off(), reviewer_key='demo')
def call(method, path, query, key, form, files):
    status, body, kind = _api.handle(method, path, query.to_py(), key, form.to_py(), {k: bytes(v) for k, v in files.to_py().items()})
    return status, to_bytes(body), kind
`);
  postMessage({ready: true});
}
const booted = boot().catch(e => postMessage({failed: String(e.message || e)}));

onmessage = async ({data: m}) => {
  await booted;
  const result = py.globals.get('call')(m.method, m.path, m.query, m.key, m.form, m.files);
  const [status, body, type] = result.toJs();
  result.destroy();
  postMessage({id: m.id, status, type, body}, [body.buffer]);
};
