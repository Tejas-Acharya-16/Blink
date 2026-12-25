const $ = s => document.querySelector(s), main = $('#main'), drawer = $('#drawer');
const S = {view: 'letters', info: null, page: 0, read: {}, sorted: null, tricks: [], replies: {}, decided: {}, busy: false, verdict: '', brief: null};
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const rs = n => '₹' + Math.round(n).toLocaleString('en-IN');
const day = t => new Date(t * 1000).toLocaleDateString('en-IN', {day: 'numeric', month: 'short', timeZone: 'UTC'});
const plural = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(k => k != null && k !== false));
  return e;
}
const post = (url, body) => fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}).then(r => { if (!r.ok) throw Error('The app stopped answering. Close the black window and start run.bat again.'); return r.json(); });
const say = t => { $('#say').textContent = t; };

const GROUPS = {
  WITNESS: ['Witness', 'The sale is proven, and not by the shop\'s word alone.'],
  STOP: ['Stop the parcel', 'The goods have not left. The money can still go back to the victim.'],
  ASK: ['One question', 'Something is missing. The shop gets one question.'],
  CHECK: ['Check first', 'Two records contradict each other.'],
};
const number = id => id[0] === 'S' ? +id.slice(1) : id;
const label = id => id[0] === 'S' ? String(+id.slice(1)) : '+' + (+id.match(/\d+/)[0] + 1) + (id.match(/[ab]$/) || [''])[0];

function letters() {
  const I = S.info, name = I.letters[S.page], got = S.read[name], all = Object.keys(S.read).length === I.letters.length;
  const ours = Object.values(S.read).flatMap(r => r.found).filter(f => f.status === 'confirmed').length;
  return [
    h('div', {class: 'top'},
      h('div', {}, h('h1', {}, `${I.letters.length} police letters. ${I.shops} frozen shops. One case.`),
        h('p', {}, all ? `${ours} payments found in our records. Each one matched on number, amount and date.` : `Scam money was spent at ${I.shops} honest and dishonest shops. ${rs(I.rupees)} is now on hold.`)),
      all ? h('button', {class: 'go', onclick: () => go('shops')}, 'See the shops') : h('button', {class: 'go', onclick: readAll, disabled: S.busy}, S.busy ? 'Reading' : 'Read the letters')),
    h('div', {class: 'desk'},
      h('div', {},
        h('div', {class: 'thumbs'}, I.letters.map((n, i) => h('button', {class: S.read[n] ? 'read' : '', 'aria-pressed': String(i === S.page), 'aria-label': `Letter ${i + 1}`, onclick: () => { S.page = i; draw(); }}, String(i + 1)))),
        h('div', {class: 'page'}, h('img', {src: `/letters/${name}`, alt: `Sample police letter ${S.page + 1}`}))),
      h('div', {},
        h('h2', {}, `What letter ${S.page + 1} says`),
        got ? h('table', {class: 'read-list'},
          h('tr', {}, h('th', {}, 'Payment number'), h('th', {class: 'n'}, 'Amount'), h('th', {}, 'Shop')),
          got.found.map(f => h('tr', {}, h('td', {}, f.read), h('td', {class: 'n'}, f.amount ? rs(f.amount) : ''),
            h('td', {class: f.status === 'confirmed' ? '' : 'quiet'}, f.status === 'confirmed' ? f.shop : f.status === 'person confirms' ? `Is this ${f.shop}? A person confirms` : 'Not a payment through us')))) : h('p', {class: 'quiet'}, 'Not read yet.'),
        got && got.short ? h('p', {}, 'This page shows more amounts than we could read. A person needs to look at it.') : null,
        got ? h('p', {class: 'quiet', style: 'margin-top:.8rem'}, got.how === 'live' ? 'Read just now on this computer.' : got.how === 'saved' ? 'Saved reading of this page. ' : `Reading is ${got.how}. `,
          got.how === 'live' ? null : h('button', {class: 'ghost', disabled: S.busy, onclick: () => readOne(name, true)}, S.busy ? 'Reading' : 'Read it again now')) : null)),
  ];
}

async function readOne(name, live) {
  S.busy = true; draw();
  try { S.read[name] = await post(`/api/read/${name}${live ? '?live=1' : ''}`); } catch (e) { say(e.message); alertBar(e.message); }
  S.busy = false; draw();
}
async function readAll() {
  S.busy = true;
  for (let i = 0; i < S.info.letters.length; i++) {
    S.page = i; draw();
    try { S.read[S.info.letters[i]] = await post(`/api/read/${S.info.letters[i]}`); } catch (e) { alertBar(e.message); break; }
    draw();
    if (!calm) await new Promise(r => setTimeout(r, 420));
  }
  S.busy = false; draw(); say('All letters read');
}
function alertBar(t) { main.prepend(h('p', {style: 'background:var(--check);color:#fff;padding:.7rem 1rem;margin-bottom:1rem'}, t)); }

const marker = r => h('button', {class: 'm' + (r.fake ? ' new' : ''), 'data-id': r.id, onclick: () => open(r.id), 'aria-label': `${r.name}, ${r.group ? GROUPS[r.group][0] : 'frozen'}`}, h('b', {}, label(r.id)), h('span', {}, r.name));

function shops() {
  if (!S.sorted) return [
    h('div', {class: 'top'}, h('div', {}, h('h1', {}, `${S.info.shops} frozen shops, treated as suspects`), h('p', {}, 'Today each one writes its own letter to the officer and waits.')),
      h('button', {class: 'go', onclick: () => sort(true)}, 'Sort the case')),
    h('div', {class: 'pile'}, S.pile.map(marker))];
  const R = S.sorted.rows, of = g => R.filter(r => r.group === g), L = S.sorted.leads;
  return [
    h('div', {class: 'top'}, h('div', {}, h('h1', {}, `${of('WITNESS').length} frozen shops just became witnesses`),
      h('p', {}, `Their sales are proven, so they can say where the goods went. The officer gets one sheet for all ${R.length} shops and starts with ${of('CHECK').length}.`)), h('button', {class: 'go', onclick: () => go('sheet')}, 'Open the officer\'s sheet')),
    L.map(door),
    h('div', {class: 'groups'}, Object.entries(GROUPS).map(([g, [t, d]]) => h('section', {class: g}, h('h2', {}, `${t}: ${of(g).length}`), h('p', {}, d), h('div', {class: 'pile'}, of(g).map(marker))))),
    h('div', {class: 'fool'}, h('h2', {}, 'Try to fool it'), h('p', {class: 'quiet'}, 'Add a dishonest shop to this case and see where it lands.'),
      h('div', {}, S.info.tricks.map(t => h('button', {class: 'ghost', onclick: () => fool(t)}, t.label)), S.tricks.length ? h('button', {class: 'ghost', onclick: () => { S.tricks = []; S.verdict = ''; sort(); }}, 'Remove them') : null),
      h('p', {class: 'verdict'}, S.verdict))];
}
const door = l => h('section', {class: 'door'},
  h('div', {}, h('h2', {}, `${l.shops.length} shops sent goods to one door`), h('p', {class: 'who'}, `PIN ${l.pin}. ${rs(l.rupees)} of goods, ordered under ${plural(l.names.length, 'name')}: ${l.names.join(', ')}.`)),
  h('div', {}, h('p', {}, h('strong', {}, `The same address, written ${plural(l.addresses.length, 'way')}`)), h('ul', {}, l.addresses.map(a => h('li', {}, a)))));

async function sort(animate) {
  const from = {};
  main.querySelectorAll('.m').forEach(m => { from[m.dataset.id] = m.getBoundingClientRect(); });
  try { S.sorted = await post('/api/sort', {tricks: S.tricks, replies: S.replies}); } catch (e) { alertBar(e.message); return; }
  draw();
  if (calm) return;
  main.querySelectorAll('.m').forEach((m, i) => {
    const a = from[m.dataset.id], b = m.getBoundingClientRect();
    if (a) m.animate([{transform: `translate(${a.x - b.x}px,${a.y - b.y}px)`}, {transform: 'none'}], {duration: 620, delay: animate ? i * 14 : 0, easing: 'cubic-bezier(.2,.8,.2,1)', fill: 'backwards'});
    else m.animate([{transform: 'scale(.3)', opacity: 0}, {transform: 'none', opacity: 1}], {duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)'});
  });
}
async function fool(t) {
  S.tricks.push(t.id);
  await sort();
  const mine = S.sorted.rows.filter(r => r.fake === t.id), g = mine[0].group;
  S.verdict = g === 'WITNESS' ? `It got through. ${t.note} Its delivery address is on the officer's sheet, so someone can knock on that door.` : `Not cleared. It landed under "${GROUPS[g][0]}". ${mine[0].why}.`;
  $('.verdict').textContent = S.verdict; say(S.verdict);
}

function open(id) {
  const r = (S.sorted ? S.sorted.rows : S.pile).find(x => x.id === id);
  drawer.hidden = false;
  const input = h('textarea', {id: 'reply', rows: 3, placeholder: 'Type the shop\'s answer'});
  input.value = r.reply ? `Sorry bhaiya, galat number diya. Sahi parcel number ${r.reply} hai` : '';
  drawer.replaceChildren(h('button', {class: 'x', 'aria-label': 'Close', onclick: close}, '×'), h('h2', {}, r.name), h('p', {class: 'quiet'}, r.group ? `${GROUPS[r.group][0]}. ${rs(r.rupees)} on hold.` : 'Frozen. Sort the case to see its records.'),
    r.checks ? h('ul', {class: 'facts'}, r.checks.map(c => h('li', {class: c.state}, c.fact, h('small', {}, `Source: ${c.source.toLowerCase()} records`)))) : '',
    ...(r.payments || []).map(p => h('p', {class: 'quiet'}, `Payment ${p.rrn}, ${rs(p.amount)}, ${day(p.time)}${p.awb ? `, parcel ${p.awb}` : ''}`)),
    r.question ? h('div', {class: 'ask'}, h('strong', {}, 'The one question'), h('p', {}, r.question), h('label', {for: 'reply', class: 'sr'}, 'The shop\'s answer'), input,
      h('button', {class: 'go', onclick: async () => { S.replies[id] = input.value; await sort(); open(id); }}, 'Check the answer')) : '');
  drawer.querySelector('.x').focus();
}
function close() { drawer.hidden = true; }
addEventListener('keydown', e => { if (e.key === 'Escape') close(); });

function sheet() {
  if (!S.sorted) return [h('div', {class: 'top'}, h('h1', {}, 'The sheet is ready after the case is sorted')), h('button', {class: 'go', onclick: () => go('shops')}, 'Go to the shops')];
  const R = S.sorted.rows, of = g => R.filter(r => r.group === g), sum = a => a.reduce((n, r) => n + r.rupees, 0);
  const pick = r => h('td', {class: 'pick'}, [r.group === 'STOP' ? 'Return to victim' : 'Release', 'Keep'].map(v => h('label', {}, h('input', {type: 'radio', name: r.id, checked: S.decided[r.id] === v, onchange: () => { S.decided[r.id] = v; draw(); }}), ' ', v)));
  const table = (g, cols, f) => of(g).length ? h('table', {}, h('tr', {}, cols.map(c => h('th', {class: c === 'On hold' ? 'n' : ''}, c)), h('th', {class: 'pick'}, 'Officer decides')), of(g).map(r => h('tr', {}, f(r), pick(r)))) : h('p', {}, 'None.');
  const amount = r => h('td', {class: 'n'}, rs(r.rupees)), shop = r => h('td', {}, `${label(r.id)}. ${r.name}`), pays = r => h('td', {}, r.payments.map(p => p.rrn).join(', ')), n = Object.keys(S.decided).length;
  return [
    h('div', {class: 'bar'}, h('p', {}, n ? `${n} of ${R.length} decided by the officer` : 'The officer decides each line. Gawah never releases money.'), h('button', {class: 'go', onclick: () => print()}, 'Print the sheet')),
    h('section', {class: 'brief'},
      h('h2', {}, 'Officer briefing'),
      S.brief ? h('p', {}, S.brief.text) : h('p', {class: 'quiet'}, 'Gawah can read the whole case and write the officer a short briefing, grounded only in these records.'),
      S.brief && !S.brief.ai ? h('p', {class: 'quiet'}, 'Plain version. Add your API key in a .env file to get the AI-written briefing.') : null,
      h('button', {class: 'ghost', disabled: S.busy, onclick: writeBrief}, S.busy ? 'Writing…' : S.brief ? 'Write it again' : 'Write the briefing with AI')),
    h('article', {class: 'paper'}, h('h1', {}, `Case ${S.info.case_no}`), h('p', {}, `${R.length} shops, ${rs(sum(R))} on hold, one sheet instead of ${R.length} letters. Sample data.`),
      h('h2', {}, 'Where the goods went'), S.sorted.leads.length ? S.sorted.leads.map(l => h('div', {class: 'lead'}, h('strong', {}, `${l.addresses[0]}, PIN ${l.pin}`), h('p', {}, `${l.shops.length} shops (${l.shops.map(label).join(', ')}) sent ${rs(l.rupees)} of goods here, under the names ${l.names.join(', ')}. A lead, not proof: innocent people can share an address.`))) : h('p', {}, 'No door received goods from three or more shops.'),
      h('h2', {}, `Check first: ${of('CHECK').length}`), table('CHECK', ['Shop', 'What contradicts', 'On hold'], r => [shop(r), h('td', {}, r.why), amount(r)]),
      h('h2', {}, `Stop the parcel: ${of('STOP').length}`), h('p', {class: 'quiet'}, `${rs(sum(of('STOP')))} can still go back to the victim.`), table('STOP', ['Shop', 'Payment', 'On hold'], r => [shop(r), pays(r), amount(r)]),
      h('h2', {}, `Sale proven: ${of('WITNESS').length}`), table('WITNESS', ['Shop', 'Payment', 'Delivered to', 'On hold'], r => [shop(r), pays(r), h('td', {}, r.payments.map(p => p.order ? `${p.order.name}, PIN ${p.order.pin}` : '').join('; ')), amount(r)]),
      h('h2', {}, `Waiting for one answer: ${of('ASK').length}`), table('ASK', ['Shop', 'Question sent', 'On hold'], r => [shop(r), h('td', {}, r.question), amount(r)]))];
}

async function writeBrief() {
  S.busy = true; draw();
  try { const r = await post('/api/brief', {}); S.brief = {text: r.briefing, ai: r.ai}; }
  catch (e) { alertBar(e.message); }
  S.busy = false; draw();
}

function draw() {
  main.replaceChildren(...({letters, shops, sheet}[S.view]()).flat());
  document.querySelectorAll('[data-go]').forEach(b => b.dataset.go === S.view ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current'));
}
function go(v) { S.view = v; close(); draw(); scrollTo(0, 0); main.focus({preventScroll: true}); }
document.querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => go(b.dataset.go)));

(async () => {
  try {
    S.info = await (await fetch('/api/case')).json();
    S.pile = (await post('/api/sort')).rows.map(({id, name, rupees}) => ({id, name, rupees})).sort((a, b) => number(a.id) - number(b.id));
    draw();
  } catch (e) { main.append(h('p', {}, 'The app is not answering. Start run.bat again.')); }
})();
