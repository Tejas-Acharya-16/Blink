// One function for every request. On a shop's own computer it calls app.py. In the public demo it calls worker.js,
// which runs the same Python files inside the browser.
export const inBrowser = window.BLINK_IN_BROWSER;
const waiting = new Map();
let worker, count = 0, tell = () => {};

export const ready = new Promise((ok, fail) => {
  if (!inBrowser) return ok();
  const start = () => {
    worker = new Worker('worker.js', {type: 'module'});
    worker.onerror = () => fail(new Error('The checker could not start'));
    worker.onmessage = ({data}) => {
      if (data.step) tell(data.step);
      else if (data.ready) ok();
      else if (data.failed) fail(new Error(data.failed));
      else { waiting.get(data.id)(data); waiting.delete(data.id); }
    };
  };
  document.readyState === 'complete' ? start() : addEventListener('load', start);
});
export const onProgress = f => { tell = f; };

export async function api(method, path, {query = {}, form = {}, files = {}, key = ''} = {}) {
  let status, type, body;
  const text = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, String(v)]));
  query = text(query); form = text(form);
  if (inBrowser) {
    try { await ready; } catch { return {ok: false, status: 0, json: {error: 'The checker did not load in this browser. Try Chrome, or watch the recorded run on the first page.'}}; }
    const raw = {};
    for (const [k, blob] of Object.entries(files)) raw[k] = new Uint8Array(await blob.arrayBuffer());
    ({status, type, body} = await new Promise(done => {
      waiting.set(++count, done);
      worker.postMessage({id: count, method, path, query, form, files: raw, key});
    }));
  } else {
    const data = new FormData();
    for (const [k, v] of Object.entries(form)) data.append(k, v);
    for (const [k, v] of Object.entries(files)) data.append(k, v, k + '.jpg');
    const q = new URLSearchParams(query).toString();
    let r;
    try {
      r = await fetch('api/' + path + (q ? '?' + q : ''), {method, headers: {'X-Reviewer-Key': key}, body: method === 'GET' ? undefined : data});
    } catch { return {ok: false, status: 0, json: {error: 'Blink did not answer. Is the app still running?'}}; }
    status = r.status; type = r.headers.get('content-type') || ''; body = await r.arrayBuffer();
  }
  const out = {ok: status < 400, status};
  if (type.startsWith('application/json')) out.json = JSON.parse(new TextDecoder().decode(body));
  else out.blob = new Blob([body], {type});
  return out;
}
