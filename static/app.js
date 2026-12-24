import {api, inBrowser, onProgress, ready} from './engine.js';
import {words} from './words.js';

const $ = id => document.getElementById(id);
const el = (tag, text = '', cls = '') => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; };
const pause = ms => new Promise(ok => setTimeout(ok, ms));
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const samples = await (await fetch('samples/samples.json')).json();
let mode = {}, key = '';

/* pages */
const views = ['home', 'claim', 'seller'];
function show() {
  const name = views.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'home';
  for (const v of views) $(v).hidden = v !== name;
  for (const a of document.querySelectorAll('nav a')) a.toggleAttribute('aria-current', a.hash === '#' + name);
  scrollTo(0, 0);
  if (name === 'seller') openDesk();
}
const go = name => { if (location.hash.slice(1) === name) show(); else location.hash = name; };
addEventListener('hashchange', show);
for (const b of document.querySelectorAll('[data-go]')) b.onclick = () => go(b.dataset.go);

/* the engine */
onProgress(step => { $('engine').textContent = step + '. About 20 MB, once.'; });
ready.then(async () => {
  mode = (await api('GET', 'mode')).json || {};
  $('engine').textContent = inBrowser ? 'Ready. It runs inside your browser, so no photo is uploaded.' : mode.payments + '. ' + mode.reader + '.';
  $('modes').textContent = `${mode.payments}. ${mode.reader}.`;
  $('privacy').textContent = inBrowser
    ? 'In this demo nothing leaves your browser, and closing the tab deletes it all. In a shop, photos stay on the shop’s own computer, and phone numbers and emails are kept only as scrambled codes.'
    : 'Photos stay on this computer. Phone numbers and emails are kept only as scrambled codes, enough to spot a repeat claim.' + (mode.reader.startsWith('AI reader:') ? ' With the AI reader on, each claim’s photos and message are also sent to that AI service.' : '');
  $('samples').hidden = $('demoTools').hidden = !mode.dry;
  $('startTour').disabled = !mode.dry;
  $('outage').checked = mode.down;
  if (inBrowser) key = 'demo';
  $('pick1').hidden = !mode.dry;
}).catch(e => {
  $('engine').textContent = 'The live checker could not load here (' + e.message + '). This is a recorded run instead.';
  const v = document.createElement('video');
  Object.assign(v, {src: 'demo.mp4', controls: true, playsInline: true});
  v.style.cssText = 'width:100%;border:4px solid #000;margin-top:12px';
  $('engine').after(v);
});
$('startTour').disabled = true;

/* two photos flipping in place */
const flips = [];
function flip(holder, pictures, box) {
  const imgs = pictures.map((src, i) => Object.assign(el('img'), {src, alt: `Photo ${i + 1}, lined up`}));
  const label = el('span');
  holder.replaceChildren(...imgs, label);
  if (box) { const i = el('i'); i.style.cssText = `left:${box[0] * 100}%;top:${box[1] * 100}%;width:${box[2] * 100}%;height:${box[3] * 100}%`; holder.append(i); }
  flips.push(n => { imgs[0].classList.toggle('off', n); imgs[1].classList.toggle('off', !n); label.textContent = `Photo ${n + 1}`; });
  flips.at(-1)(0);
}
let turn = 0, flipping = !calm;
const flipAll = () => { turn = 1 - turn; for (const f of flips) f(turn); };
setInterval(() => flipping && flipAll(), 850);
$('hold').onclick = () => { flipping = !flipping; $('hold').textContent = flipping ? 'Pause the flipping' : 'Start the flipping'; };
if (calm) $('hold').textContent = 'Start the flipping';
for (const d of document.querySelectorAll('[data-sample]')) {
  const s = samples.find(x => x.name === d.dataset.sample);
  flip(d, [1, 2].map(n => `samples/${s.name}-lined-up-${n}.jpg`), s.shown);
}

/* the measured table */
fetch('results.json').then(r => r.json()).then(({rows, notes}) => {
  const table = el('table'), head = table.createTHead().insertRow(), body = table.createTBody();
  for (const h of ['Test', 'Edited photos that got past the check', 'Honest pairs passed at once']) { const th = el('th', h); th.scope = 'col'; head.append(th); }
  for (const r of rows) {
    const tr = body.insertRow(); tr.append(el('td', r.test));
    const a = el('td', '', 'n'); a.append(el('span', `${r.edits[0]} of ${r.edits[1]}`, r.edits[0] ? 'bad' : 'good')); tr.append(a);
    tr.append(el('td', `${r.honest[0]} of ${r.honest[1]}`, 'n'));
  }
  $('results').append(table, ...notes.map(n => { const p = el('p', n, 'small'); p.style.marginTop = '12px'; return p; }));
});

/* the buyer's page */
let lang = 'en', way = 0, box = null, shot1 = null, shot2 = null, clean = null, start = null, answered = null;
const t = k => words[lang][k];
function speak(l) {
  lang = l; $('claim').lang = l;
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = t(e.dataset.t);
  for (const b of document.querySelectorAll('[data-lang]')) b.setAttribute('aria-pressed', b.dataset.lang === l);
  $('hint1').textContent = shot1 ? t('box') : t('oneHint');
  $('hint2').textContent = $('cam').srcObject ? t('twoHint').replace('{way}', t('ways')[way]) : t('twoFile');
  if (answered) $('answer').textContent = t(answered);
}
for (const b of document.querySelectorAll('[data-lang]')) b.onclick = () => speak(b.dataset.lang);
const say = (k, cls = '') => { answered = k; $('answer').className = 'answer ' + cls; $('answer').textContent = k ? t(k) : ''; };

function draw(c, src, w, h) {
  const k = Math.min(1, 1280 / Math.max(w, h));
  c.width = Math.round(w * k); c.height = Math.round(h * k);
  c.getContext('2d').drawImage(src, 0, 0, c.width, c.height); c.hidden = false;
}
const jpeg = c => new Promise(ok => c.toBlob(ok, 'image/jpeg', .92));
async function first(src, w, h) {
  const c = $('c1');
  box = shot2 = null; draw(c, src, w, h);
  clean = c.getContext('2d').getImageData(0, 0, c.width, c.height);
  $('cam').hidden = $('take1').hidden = $('second').hidden = $('send').disabled = true;
  $('c2').hidden = true; say(null);
  shot1 = await jpeg(c); $('hint1').textContent = t('box');
}
function drawBox() {
  const c = $('c1'), g = c.getContext('2d'), [x, y, w, h] = [box.x * c.width, box.y * c.height, box.w * c.width, box.h * c.height];
  g.putImageData(clean, 0, 0); g.lineWidth = Math.max(4, c.width / 170); g.strokeStyle = '#ffd400'; g.strokeRect(x, y, w, h);
}
function askSecond() {
  way = Math.floor(Math.random() * 4); shot2 = null;
  $('second').hidden = false; $('c2').hidden = true; $('send').disabled = true; $('pick2').hidden = !mode.dry;
  if ($('cam').srcObject) {  // the faint first photo on top of the live picture helps the buyer take a comparable second one
    const g = $('ghost'), c = $('c1'); g.width = c.width; g.height = c.height; g.getContext('2d').putImageData(clean, 0, 0);
    $('frame2').prepend($('cam')); $('cam').hidden = g.hidden = false; $('cam').play(); $('take2').hidden = false;
  }
  speak(lang);
}
async function second(src, w, h) {
  draw($('c2'), src, w, h); $('cam').hidden = $('ghost').hidden = $('take2').hidden = true;
  shot2 = await jpeg($('c2')); $('send').disabled = false; say(null);
}
$('open').onclick = async () => {
  try {
    $('cam').srcObject = await navigator.mediaDevices.getUserMedia({video: {facingMode: 'environment', width: {ideal: 1920}, height: {ideal: 1080}}});
    $('frame1').prepend($('cam')); $('cam').hidden = false; $('open').hidden = true; $('take1').hidden = false;
  } catch { say('camera'); }
};
$('take1').onclick = () => first($('cam'), $('cam').videoWidth, $('cam').videoHeight);
$('take2').onclick = () => second($('cam'), $('cam').videoWidth, $('cam').videoHeight);
for (const [id, use] of [['file1', first], ['file2', second]]) $(id).onchange = async e => {
  if (!e.target.files[0]) return;
  try { const im = await createImageBitmap(e.target.files[0], {imageOrientation: 'from-image'}); await use(im, im.width, im.height); }
  catch { $('answer').textContent = 'That file is not a photo this browser can open.'; }
  e.target.value = '';
};
// the canvas is letterboxed, so turn the pointer into picture coordinates
const at = e => {
  const c = $('c1'), r = c.getBoundingClientRect(), k = Math.min(r.width / c.width, r.height / c.height), in01 = v => Math.min(1, Math.max(0, v));
  return [in01((e.clientX - r.left - (r.width - c.width * k) / 2) / (c.width * k)), in01((e.clientY - r.top - (r.height - c.height * k) / 2) / (c.height * k))];
};
$('c1').onpointerdown = e => { start = at(e); $('c1').setPointerCapture(e.pointerId); };
$('c1').onpointermove = e => { if (!start) return; const [x, y] = at(e);
  box = {x: Math.min(x, start[0]), y: Math.min(y, start[1]), w: Math.abs(x - start[0]), h: Math.abs(y - start[1])}; drawBox(); };
$('c1').onpointerup = () => { start = null; if (box && box.w > .02 && box.h > .02 && !shot2) askSecond(); };

async function send() {
  $('send').disabled = true; say('checking');
  const token = new URLSearchParams(location.search).get('t') || '';
  const r = await api('POST', 'claims', {files: {photoA: shot1, photoB: shot2}, form: {paymentId: $('pay').value.trim(), message: $('message').value, token, x: box.x, y: box.y, w: box.w, h: box.h}});
  if (!r.ok) { answered = null; $('answer').className = 'answer held'; $('answer').textContent = r.json.error; $('send').disabled = false; return; }
  if (r.json.retake) { askSecond(); say(r.json.retake, 'held'); if (r.json.retake === 'texture') $('open').hidden = !!$('cam').srcObject; return; }
  say(r.json.refunded ? 'refunded' : 'person', r.json.refunded ? 'paid' : '');
  $('again').hidden = false;
}
$('send').onclick = send;
function fresh() {
  box = shot1 = shot2 = null; say(null);
  for (const id of ['c1', 'c2', 'second', 'again', 'ghost', 'take2']) $(id).hidden = true;
  $('send').disabled = true;
  if ($('cam').srcObject) { $('frame1').prepend($('cam')); $('cam').hidden = false; $('take1').hidden = false; $('open').hidden = true; }
  speak(lang);
}
$('again').onclick = fresh;

async function useSample(s) {
  const get = async n => createImageBitmap(await (await fetch(`samples/${s.name}-${n}.jpg`)).blob());
  const [a, b] = await Promise.all([get('a'), get('b')]);
  fresh(); $('pay').value = s.pay; $('message').value = s.message;
  await first(a, a.width, a.height);
  const [x, y, w, h] = s.box; box = {x, y, w, h}; drawBox();
  $('second').hidden = false; $('hint2').textContent = t('twoFile');
  await second(b, b.width, b.height);
}
for (const s of samples) { const b = el('button', s.title); b.onclick = () => useSample(s); $('samples').append(b); }

/* the seller's page */
const RESULT = {NEEDS_PERSON: ['Needs a person', 'held'], AUTO_REFUNDED: ['Refunded at once', 'paid'], APPROVED: ['Refunded by a person', 'paid'],
  REJECTED: ['Rejected by a person', 'held'], REFUND_FAILED: ['Refund not confirmed', 'held'], REFUNDING: ['Refunding', ''], ALREADY_REFUNDED: ['Already refunded', '']};
const seller = (method, path, more = {}) => api(method, path, {key, ...more});
const NONE = 'No claims yet. Send one from the buyer’s page.';
async function openDesk() { try { await ready; } catch { $('desk').hidden = true; return; } const locked = !key; $('login').hidden = !locked; $('desk').hidden = locked; if (!locked) await list(); }
$('login').onsubmit = async e => {
  e.preventDefault(); key = $('key').value;
  const r = await seller('GET', 'claims');
  if (r.ok) return openDesk();
  key = ''; $('login').querySelector('p')?.remove(); $('login').append(el('p', r.json.error, 'held'));
};
async function list() {
  const r = await seller('GET', 'claims');
  if (!r.ok) { $('msg').textContent = r.json.error; return; }
  flips.length = document.querySelectorAll('[data-sample]').length;
  const cards = await Promise.all(r.json.map(async c => {
    const card = el('article', '', 'claim'), photos = el('div', '', 'flip'), side = el('div'), [result, cls] = RESULT[c.status];
    const pics = await Promise.all(['a', 'b'].map(async n => URL.createObjectURL((await seller('GET', `claims/${c.id}/photo/${n}`)).blob)));
    flip(photos, pics);
    side.append(el('p', result, 'result ' + cls), el('p', `Claim ${c.id}, ₹${(c.amount_paise / 100).toLocaleString('en-IN')}`, 'rupees'));
    if (c.message) side.append(el('p', `“${c.message}”`));
    if (c.reasons) { const why = el('div', 'A person must look because:'), ul = el('ul'); c.reasons.split('; ').forEach(x => ul.append(el('li', x))); why.append(ul); side.append(why); }
    const buttons = el('p', '', 'buttons');
    if (['NEEDS_PERSON', 'REFUND_FAILED'].includes(c.status)) for (const [text, yes, cl] of [['Refund', true, 'go'], ['Reject', false, 'no']]) {
      const b = el('button', text, cl); b.onclick = () => decide(c.id, yes); buttons.append(b);
    }
    const save = el('button', 'Save the record', 'link'); save.onclick = () => record(c.id); buttons.append(save);
    const log = el('details'); log.append(el('summary', 'History'));
    for (const e of c.events) log.append(el('div', new Date(e.at * 1000).toLocaleTimeString() + '  ' + e.what));
    log.append(el('div', c.payment_id)); side.append(buttons, log); card.append(photos, side); return card;
  }));
  $('list').replaceChildren(...cards);
  if (!cards.length) $('msg').textContent = NONE; else if ($('msg').textContent === NONE) $('msg').textContent = '';
}
async function decide(id, approve) {
  $('msg').textContent = '';
  for (const b of $('list').querySelectorAll('button')) b.disabled = true;
  const r = await seller('POST', `claims/${id}/decision`, {query: {approve}});
  await list();
  if (r.json.error) $('msg').textContent = r.json.error;
}
async function record(id) {
  const r = await seller('GET', `claims/${id}/record`);
  const a = Object.assign(el('a'), {href: URL.createObjectURL(r.blob), download: `blink-claim-${id}.html`}); a.click();
}
$('ask').onsubmit = async e => {
  e.preventDefault();
  const r = await seller('POST', 'links', {form: {paymentId: $('askPay').value.trim()}}), out = $('link');
  out.hidden = false;
  if (!r.ok) { out.replaceChildren(el('p', r.json.error, 'held')); return; }
  const url = `${location.origin}${location.pathname}?${r.json.query}#claim`, pick = el('div', '', 'langs'), text = el('p'), buttons = el('p', '', 'buttons');
  const send = Object.assign(el('a', 'Send on WhatsApp', 'file'), {target: '_blank', rel: 'noopener'}), copy = el('button', 'Copy the message');
  let message;
  const use = l => { message = `${words[l].share} ${url}`; text.textContent = message; send.href = 'https://wa.me/?text=' + encodeURIComponent(message); for (const b of pick.children) b.setAttribute('aria-pressed', b.lang === l); };
  for (const [l, n] of [['en', 'English'], ['hi', 'हिन्दी'], ['kn', 'ಕನ್ನಡ']]) { const b = Object.assign(el('button', n), {type: 'button', lang: l}); b.onclick = () => use(l); pick.append(b); }
  copy.type = 'button'; copy.onclick = async () => { await navigator.clipboard.writeText(message); copy.textContent = 'Copied'; };
  buttons.append(send, copy); use('en');
  out.replaceChildren(pick, text, buttons);
  if (!inBrowser && ['127.0.0.1', 'localhost'].includes(location.hostname)) out.append(el('p', 'This link opens only on this computer until Blink is put on a public address.', 'small'));
  if (inBrowser) out.append(el('p', 'In this demo the link opens a separate copy, because claims never leave the browser they are made in.', 'small'));
};
$('outage').onchange = async () => { await seller('POST', 'outage', {query: {on: $('outage').checked}}); $('msg').textContent = $('outage').checked ? 'Razorpay is now “down”. Press Refund on a claim to see what happens.' : ''; };
$('reset').onclick = async () => { await seller('POST', 'reset'); $('outage').checked = false; await list(); };

/* the tour: it presses the real buttons */
const claimWith = async name => { go('claim'); await pause(50); speak('en'); await useSample(samples.find(s => s.name === name)); await pause(1100); await send(); $('answer').scrollIntoView({block: 'center'}); };
const tour = [
  ['An honest buyer is paid at once', 'She marks the tear and takes a second photo. Both photos agree, ₹399 is under the limit and it is her first claim.', () => claimWith('honest')],
  ['Faked damage goes to a person', 'Here the cut was added separately in each photo, so its shape differs. The buyer is not told why. That would teach a cheat.', () => claimWith('faked')],
  ['The seller can see it', 'The photos are lined up on the cloth. The cut changes while the shirt stays still. No score to trust, just look.', async () => { go('seller'); await openDesk(); }],
  ['Now we fool our own check', 'This is one photo, tilted and sent twice. The photo check says both agree. It is still held, because ₹4,999 is above the limit.', () => claimWith('copied')],
  ['And Razorpay stops answering', 'The seller pressed Refund while Razorpay was down. Nothing is marked as paid, and trying again can never pay twice.', async () => {
    go('seller'); await openDesk(); $('outage').checked = true; await seller('POST', 'outage', {query: {on: true}}); await decide(3, true); $('msg').scrollIntoView({block: 'center'});
  }],
];
let step = -1;
async function next() {
  step += 1; $('tourNext').disabled = true;
  if (step >= tour.length) return leave();
  const [title, text, act] = tour[step];
  $('tourCount').textContent = `Step ${step + 1} of ${tour.length}`; $('tourTitle').textContent = title; $('tourText').textContent = 'Working…';
  await act();
  if (step < 0) return;
  $('tourText').textContent = text;
  $('tourNext').textContent = step === tour.length - 1 ? 'Finish' : 'Next'; $('tourNext').disabled = false;
}
async function leave() {
  step = -1; $('tour').hidden = true;
  await seller('POST', 'outage', {query: {on: false}}); $('outage').checked = false;
  go('home');
}
$('startTour').onclick = async () => {
  if (!key) key = 'demo';  // run.bat uses this key in the dry run
  const r = await seller('POST', 'reset');
  if (!r.ok) { key = ''; $('engine').textContent = 'Open the seller’s page and enter the seller key first, then start the tour.'; return; }
  $('tour').hidden = false; step = -1; next();
};
$('tourNext').onclick = next;
$('tourEnd').onclick = leave;

speak('en');
const given = new URLSearchParams(location.search).get('pay');
if (given) $('pay').value = given;
show();
