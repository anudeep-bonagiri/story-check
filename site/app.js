// Plays site/replay.json: one recorded test market, the same bot twice. Every number on the page comes
// from that file. The handle does not invent a price: pulling it down moves forward through the recording.
(function () {
  const $ = (id) => document.getElementById(id);
  const money = (x) => (x < 0 ? '-$' : '$') + Math.abs(x).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const whole = (x) => (x < 0 ? '-$' : '$') + Math.round(Math.abs(x)).toLocaleString('en-US');
  const made = (x) => (Math.round(x) < 0 ? '\u2212$' : '+$') + Math.round(Math.abs(x)).toLocaleString('en-US');
  const HERE = document.currentScript.src;          // the data sits beside this file, whatever the page's address
  const NS = 'http://www.w3.org/2000/svg';
  const scene = $('scene');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let v = null;

  // Money made on mangoes alone: cash out, cash in, and what is still held at today's price.
  function mangoMoney(ticks) {
    let cash = 0, held = 0;
    return ticks.map((row) => {
      for (const f of row.fills) {
        if (f.asset !== 'MANGOES') continue;
        const n = f.side === 'buy' ? f.qty : -f.qty;
        cash -= n * f.price + 0.01 * f.qty;
        held += n;
      }
      return cash + held * row.mid.MANGOES;
    });
  }

  // The first tick that opens with no mangoes, after which it never buys again.
  function exitTick(ticks) {
    let held = false, exit = null;
    for (const row of ticks) {
      if (row.hold.MANGOES > 0) { held = true; exit = null; } else if (held && exit === null) exit = row.t;
    }
    return exit;
  }

  function el(name, attrs) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  const NAMES = { hold: "The kit's own market", mangoes90: 'MANGOES slides to $90', nova_flat: 'NOVA has no trend', oil_mute: 'OIL ignores its news' };
  const isNum = (x) => typeof x === 'number' && isFinite(x);

  // Everything the page will read, checked before anything is drawn. A file with a piece missing
  // gets the same plain sentence as a file that never came.
  function need(ok, what) { if (!ok) throw new Error('replay.json: ' + what); }
  function checkData(d) {
    need(d && typeof d === 'object', 'not an object');
    need(typeof d.label === 'string' && typeof d.picked === 'string' && isNum(d.broke_at), 'label, picked or broke_at');
    for (const side of ['on', 'off']) {
      const ticks = d[side] && d[side].ticks;
      need(Array.isArray(ticks) && ticks.length > 1, side + '.ticks');
      for (const r of ticks) {
        need(r && isNum(r.t) && isNum(r.equity) && r.mid && isNum(r.mid.MANGOES) && r.hold && isNum(r.hold.MANGOES) &&
          r.trust && isNum(r.trust.MANGOES) && Array.isArray(r.fills), side + ' tick row');
      }
    }
    need(d.on.ticks.length === d.off.ticks.length, 'on and off are different lengths');
    need(d.bench && typeof d.bench === 'object', 'bench');
    for (const k in NAMES) {
      const b = d.bench[k];
      need(b && isNum(b.matches) && [b.on, b.off].every((x) => x && isNum(x.mean_profit) && isNum(x.worst_drawdown_pct)), 'bench.' + k);
    }
    const r = d.rivals;
    need(r && [r.now, r.before, r.new_learns, r.new_fixed].every((x) => Array.isArray(x) && x.length === 2 && x.every(isNum)) && isNum(r.matches) && isNum(r.rivals) && isNum(r.alone_cost), 'rivals');
    need(Array.isArray(d.slides) && d.slides.length > 1 && d.slides.every((x) => x && isNum(x.to) && isNum(x.gain) && isNum(x.plus_minus) && isNum(x.matches)), 'slides');
    const f = d.false_alarms;
    need(f && isNum(f.rate) && isNum(f.matches) && ['MANGOES', 'NOVA'].every((a) => f.by_asset && f.share_of_ticks_cut && f.by_asset[a] > 0 && isNum(f.share_of_ticks_cut[a])), 'false_alarms');
  }

  function prepare(d) {
    checkData(d);
    const on = d.on.ticks, off = d.off.ticks, n = on.length, exit = exitTick(on);
    const a = mangoMoney(on), b = mangoMoney(off);
    need(exit !== null && d.broke_at >= 1 && d.broke_at < exit && exit < n, 'a sell-out after the slide begins');
    const order = on.find((r) => r.t === exit - 1);
    const sell = order && Array.isArray(order.orders) && order.orders.find((o) => o.asset === 'MANGOES');
    const q = order && order.quote && order.quote.MANGOES, read = order && order.read && order.read.MANGOES;
    need(sell && isNum(sell.qty) && isNum(sell.price) && Array.isArray(q) && isNum(q[0]) && isNum(q[1]) &&
      read && isNum(read.short) && isNum(read.behind), 'the order that sold the last MANGOES');
    // How far the checks-off line has fallen by each tick after the slide begins. The handle's height
    // is looked up in this, so pulling down always moves forward and letting up moves back.
    const start = d.broke_at, env = new Array(n);
    let low = Infinity, lowAt = start, bottom = null;
    for (let t = start; t <= n; t++) {
      if (b[t - 1] < low) { low = b[t - 1]; lowAt = t; }
      env[t] = low;
      if (bottom === null && off[t - 1].mid.MANGOES <= 90.5) bottom = t;
    }
    return { d, on, off, n, exit, a, b, start, env, lowAt, bottom: bottom === null ? lowAt : Math.min(bottom, lowAt), row: order, sell,
      lo: Math.min(...a, ...b, 0), hi: Math.max(...a, ...b, 0) };
  }

  // ---- drawing -------------------------------------------------------------------------------

  let G = null, parts = null;
  function layout() {
    if (!v) return;
    const s = scene.getBoundingClientRect(), W = s.width, H = s.height;
    const g = $('goat').offsetWidth || 76;
    const top = $('words').getBoundingClientRect().bottom - s.top + g * 0.72;
    const bot = Math.max(top + 140, $('bar').getBoundingClientRect().top - s.top - 76);
    const right = W < 760 ? 30 : 72;
    const x = (i) => (W - right) * i / (v.n - 1), y = (m) => top + (bot - top) * (v.hi - m) / (v.hi - v.lo);
    G = { W, H, top, bot, x, y, g, per: (v.hi - v.lo) / (bot - top) };
    const svg = $('chart');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.replaceChildren();
    const path = (s2, from, to) => { let p = ''; for (let i = from; i <= to; i++) p += (i === from ? 'M' : 'L') + x(i).toFixed(1) + ' ' + y(s2[i]).toFixed(1); return p; };
    const clip = el('clipPath', { id: 'seen' }), rect = el('rect', { x: -10, y: 0, width: 0, height: H });
    clip.append(rect);
    svg.append(clip);
    // A money axis: $0 and two or three round amounts, so the lines read as money made, not as a price.
    const span = v.hi - v.lo, pow = Math.pow(10, Math.floor(Math.log10(span / 3)));
    const step = [1, 2, 2.5, 4, 5, 10].map((k) => k * pow).find((k) => Math.floor(v.hi / k) - Math.ceil(v.lo / k) + 1 <= 3);
    const pad = W < 760 ? 6 : 40, labels = [];
    for (let m = Math.ceil(v.lo / step) * step; m <= v.hi; m += step) {
      svg.append(el('line', { class: m === 0 ? 'grid zero' : 'grid', x1: 0, x2: W, y1: y(m), y2: y(m) }));
      const lab = el('text', { class: 'tick', x: pad, y: y(m) - 5 });
      lab.textContent = m === 0 ? '$0' : made(m);
      labels.push(lab);
    }
    const bx = x(v.start - 1);
    svg.append(el('line', { class: 'breakline', x1: bx, x2: bx, y1: top - 6, y2: bot + 40 }));
    const group = el('g', { 'clip-path': 'url(#seen)' });
    // The money the checks kept: the gap between the two lines once they part.
    let wedge = path(v.a, v.exit - 1, v.n - 1);
    for (let i = v.n - 1; i >= v.exit - 1; i--) wedge += 'L' + x(i).toFixed(1) + ' ' + y(v.b[i]).toFixed(1);
    group.append(el('path', { class: 'kept', d: wedge + 'Z' }));
    // Until the check fires the two bots are the same bot, so the thin checks-off line runs inside the green one.
    group.append(el('path', { class: 'l on', 'data-testid': 'line-on', d: path(v.a, 0, v.n - 1) }));
    group.append(el('path', { class: 'l off', 'data-testid': 'line-off', d: path(v.b, 0, v.n - 1) }));
    svg.append(group);
    svg.append(...labels);
    svg.append(el('circle', { class: 'dot', cx: x(v.exit - 1), cy: y(v.a[v.exit - 1]), r: W < 760 ? 8 : 10 }));
    parts = { rect };
    const br = $('broke');
    br.textContent = 'The slide begins';
    place(br, bx - br.offsetWidth - 8 >= 8 ? bx - br.offsetWidth - 8 : bx + 8, bot + 24);
    shown = -1;
    render();
  }
  const place = (e, x, y) => { e.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`; };
  const at = (s, c) => { const i = Math.min(v.n - 1, Math.max(0, Math.floor(c - 1))), j = Math.min(v.n - 1, i + 1), f = Math.min(1, Math.max(0, c - 1 - i)); return s[i] + (s[j] - s[i]) * f; };

  let cur = 1, target = 1, mode = 'load', shown = -1, wasSplit = false;

  function render() {
    if (!G) return;
    const c = Math.min(v.n, Math.max(1, cur));
    const hx = G.x(c - 1), offY = G.y(at(v.b, c));
    parts.rect.setAttribute('width', (hx + 10).toFixed(1));
    place($('handle'), hx, offY);
    const t = Math.round(c), row = v.on[t - 1], other = v.off[t - 1], split = t >= v.exit;
    // The goat walks the head of the Story Check line and stops where the bot sold out.
    const gc = split ? v.exit : c, gx = G.x(gc - 1), gy = G.y(at(v.a, gc));
    place($('goat'), gx - G.g * 0.575, gy - G.g * 0.808 - 2);
    const tagOn = $('tag-on');
    // Labels sit to the right of the line's head, where nothing is drawn yet, until the edge is in the way.
    const fit = (e, x0) => Math.max(8, Math.min(G.W - e.offsetWidth - 8, x0));
    if (split) place(tagOn, fit(tagOn, gx + G.g * 0.5), gy - tagOn.offsetHeight - 12);
    else place(tagOn, fit(tagOn, gx + G.g * 0.44), gy - G.g * 0.66);
    const tagOff = $('tag-off'), room = hx + 26 + tagOff.offsetWidth + 8 <= G.W;
    place(tagOff, room ? hx + 26 : G.W - tagOff.offsetWidth - 8, room && !(split && offY - gy < 70) ? offY - (split ? 14 : 6) : offY + 22);
    if (t === shown) return;
    shown = t;
    const trust = row.trust.MANGOES, past = t > v.start;
    $('trust').textContent = Math.round(trust * 100) + '%';
    $('trustbar').style.transform = `scaleX(${trust})`;
    $('price').textContent = money(row.mid.MANGOES);
    $('made-on').textContent = made(v.a[t - 1]);
    $('made-off').textContent = made(v.b[t - 1]);
    if (still) $('main').textContent = t >= v.n ? 'Back to the start' : 'Show the end';
    $('said').textContent = 'holds ' + row.hold.MANGOES;
    $('offheld').textContent = 'holds ' + other.hold.MANGOES;
    $('exit-tick').textContent = split ? 'Sold out by tick ' + v.exit : '';
    // Ledge's front hoof: it taps along while the story holds, lifts as trust falls, and is set down once out.
    const lift = split ? 12 : trust < 1 ? -34 * (1 - trust) : (t % 6 < 3 ? -5 : 4);
    $('limb').style.transform = `rotate(${lift}deg)`;
    scene.classList.toggle('touched', past);
    scene.classList.toggle('split', split);
    if (split && !wasSplit) {
      $('walk').hidden = false;
      $('see').hidden = false;
      if (mode === 'drag' && navigator.vibrate) navigator.vibrate(12);
    }
    wasSplit = split;
    // The label has just grown by two lines, so put it back above the green line. With motion off no later frame does it.
    if (split) place(tagOn, fit(tagOn, gx + G.g * 0.5), gy - tagOn.offsetHeight - 12);
    const h = $('handle');
    h.setAttribute('aria-valuenow', t);
    h.setAttribute('aria-valuetext', `Mango price ${money(row.mid.MANGOES)} at tick ${t}. Checks on holds ${row.hold.MANGOES}, checks off holds ${other.hold.MANGOES}.`);
    if (t >= v.n) finish(); else $('after').hidden = true;
  }

  function fill() {
    const [bid, ask] = v.row.quote.MANGOES, read = v.row.read.MANGOES, d = v.d;
    $('market-label').textContent = d.label.split(':')[0];
    $('walk-tick').textContent = v.row.t;
    $('walk-quote').textContent = `${money(bid)} to sell, ${money(ask)} to buy`;
    $('walk-check').textContent = `${money(read.short)} behind the climb it was promised, ${read.behind} times its normal 40-tick move. Trust ${Math.round(v.row.trust.MANGOES * 100)}%, so hold none.`;
    $('walk-size').textContent = `${v.sell.qty} units, the last it held`;
    $('walk-limit').textContent = `${money(v.sell.price)}, the buyers' price, to be out now`;
    const pct = (x) => x.toFixed(2) + '%';
    const t = $('bench');
    t.replaceChildren();
    const add = (cells, tag) => { const r = t.insertRow(); for (const c of cells) { const e = document.createElement(tag); e.textContent = c; r.append(e); } };
    add(['Market', 'Matches', 'Profit, off', 'Profit, on', 'Worst drop, off', 'Worst drop, on'], 'th');
    for (const k in NAMES) {
      const b = d.bench[k];
      add([NAMES[k], b.matches, whole(b.off.mean_profit), whole(b.on.mean_profit), pct(b.off.worst_drawdown_pct), pct(b.on.worst_drawdown_pct)], 'td');
    }
    const lost = d.bench.oil_mute.off.mean_profit - d.bench.oil_mute.on.mean_profit;
    const cutFor = (a) => Math.round(1000 * d.false_alarms.share_of_ticks_cut[a] / d.false_alarms.by_asset[a]);
    $('fine').textContent = `The last three are test markets I made. The OIL check costs ${whole(lost)} a match when headlines go silent. ` +
      `Over ${d.false_alarms.matches.toLocaleString('en-US')} more normal matches, a check cut a size by mistake in ${(d.false_alarms.rate * 100).toFixed(1)}% of them, for about ${cutFor('MANGOES')} ticks on MANGOES and ${cutFor('NOVA')} on NOVA.`;
    const big = $('slides'), put = (tag, cells) => { const row = big.insertRow(); cells.forEach((c, i) => { const e = document.createElement(i ? tag : 'th'); e.textContent = c; row.append(e); return e; }); return row; };
    big.replaceChildren();
    put('th', ['Slides to', ...d.slides.map((x) => '$' + x.to)]);
    const gains = put('td', ['Checks add', ...d.slides.map((x) => made(x.gain))]);
    d.slides.forEach((x, i) => { if (x.gain - x.plus_minus > 0) gains.cells[i + 1].className = 'good'; });
    $('bigfine').textContent = `Dollars a match, ${d.slides[0].matches} matches for each slide. Green is a gain bigger than its margin of error. After a small slide the check keeps selling on a dip and buying back higher.`;
    const r = v.d.rivals, span = (x) => `${Math.round(100 * x[0])}% to ${Math.round(100 * x[1])}%`;
    $('ahead-now').textContent = span(r.now);
    $('ahead-before').textContent = span(r.before);
    $('duel').textContent = `${r.matches.toLocaleString('en-US')} fresh matches against ${r.rivals} strong bots, one at a time. A rival who offers one cent more for OIL is served first. ` +
      `Now the bot works out from its own fills when someone is likely in front, and offers more. With no rival there, that costs ${whole(r.alone_cost)} a match. ` +
      `Against four more rivals it was never tuned on, it finished ahead in ${span(r.new_learns)}. With a fixed 5 cent offer instead, ${span(r.new_fixed)}.`;
    $('source').textContent = typeof d.source === 'string' ? 'Source of the match above: ' + d.source + '.' : '';
    const h = $('handle');
    h.setAttribute('aria-valuemin', v.start);
    h.setAttribute('aria-valuemax', v.n);
    $('results').hidden = $('rivals').hidden = $('big').hidden = false;
    $('live').hidden = false;
    $('meter').hidden = false;
  }

  function finish() {
    const last = (t) => t[t.length - 1];
    $('final-on').textContent = money(last(v.on).equity);
    $('final-off').textContent = money(last(v.off).equity);
    $('picked').textContent = v.d.picked + ' Both accounts also trade NOVA and OIL, which is why both end above $100,000.';
    $('after').hidden = false;
  }

  // ---- motion --------------------------------------------------------------------------------
  // cur is the tick on screen, target the tick asked for. A drag sets target and cur follows with some
  // weight. The button, or letting go at the bottom, plays the rest of the match at a steady pace.

  // The match plays by itself once on load, so the first thing seen is one line falling and one going flat.
  let raf = 0, lastNow = 0, introFrom = 0, wantAuto = true;
  const INTRO = 350, PLAY = 5200;
  function kick() { if (!raf) { lastNow = performance.now(); raf = requestAnimationFrame(frame); } }
  function frame(now) {
    raf = 0;
    const dt = Math.min(64, now - lastNow);
    lastNow = now;
    let more = true;
    if (mode === 'intro') {
      const p = Math.min(1, (now - introFrom) / INTRO), e = 1 - Math.pow(1 - p, 3);
      cur = 1 + (v.start - 1) * e;
      if (p >= 1) { mode = 'rest'; target = cur = v.start; more = false; if (wantAuto) auto(); }
    } else if (mode === 'auto') {
      cur = Math.min(v.n, cur + (v.n - v.start) * dt / PLAY);
      if (cur >= v.n) { mode = 'rest'; target = cur; more = false; scene.classList.add('fresh'); }
    } else {
      cur += (target - cur) * (1 - Math.exp(-dt / (mode === 'drag' ? 85 : 130)));
      if (Math.abs(target - cur) < 0.05) { cur = target; more = mode === 'drag'; }
    }
    render();
    if (more || raf) kick();
  }

  function touched() { scene.classList.remove('fresh'); }
  function auto() {
    wantAuto = false;
    touched();
    if (still) { mode = 'rest'; target = cur = cur >= v.n ? v.start : v.n; render(); return; }
    if (cur >= v.n) cur = v.start;
    mode = 'auto';
    kick();
  }
  function go(t) {
    touched();
    target = Math.min(v.n, Math.max(v.start, t));
    if (still) { cur = target; render(); return; }
    if (mode !== 'drag') mode = 'settle';
    kick();
  }
  // The tick at which the checks-off line had first fallen to this much money.
  function tickFor(m) {
    if (m >= v.env[v.start]) return v.start;
    let lo = v.start, hi = v.lowAt;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (v.env[mid] <= m) hi = mid; else lo = mid + 1; }
    return lo;
  }

  const handle = $('handle');
  let grabY = 0, grabM = 0;
  handle.addEventListener('pointerdown', (e) => {
    if (!v || mode === 'intro' || mode === 'load') return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    grabY = e.clientY;
    grabM = Math.min(v.env[v.start], Math.max(v.env[v.lowAt], cur >= v.lowAt ? v.env[v.lowAt] : v.env[Math.max(v.start, Math.round(cur))]));
    mode = 'drag';
    scene.classList.add('dragging');
    touched();
    kick();
  });
  handle.addEventListener('pointermove', (e) => {
    if (mode !== 'drag') return;
    go(tickFor(grabM - (e.clientY - grabY) * G.per));
  });
  const drop = () => {
    if (mode !== 'drag') return;
    scene.classList.remove('dragging');
    mode = 'settle';
    if (target >= v.bottom) auto(); else kick();
  };
  handle.addEventListener('pointerup', drop);
  handle.addEventListener('pointercancel', drop);
  handle.addEventListener('keydown', (e) => {
    if (!v || mode === 'intro' || mode === 'load') return;
    const step = { ArrowDown: 8, ArrowRight: 8, ArrowUp: -8, ArrowLeft: -8, PageDown: 60, PageUp: -60 }[e.key];
    if (step) { e.preventDefault(); if (mode === 'auto') mode = 'settle'; go(Math.round(mode === 'settle' ? target : cur) + step); }
    else if (e.key === 'Home') { e.preventDefault(); mode = 'settle'; go(v.start); }
    else if (e.key === 'End' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); auto(); }
  });

  $('see').addEventListener('click', () => { $('walk').hidden = false; });
  if ('ResizeObserver' in window) new ResizeObserver(layout).observe(scene); else addEventListener('resize', layout);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);

  function begin() {
    fill();
    layout();
    if (still) { mode = 'rest'; target = cur = v.n; wantAuto = false; render(); return; }
    mode = 'intro';
    introFrom = performance.now();
    kick();
  }

  function failed() {
    $('error').textContent = 'The match data did not load, so there is nothing to show. Reload the page to try again.';
    $('error').hidden = false;
    $('wait').hidden = true;
    for (const id of ['live', 'meter', 'walk', 'after', 'results', 'rivals', 'big']) $(id).hidden = true;
    $('chart').replaceChildren();
  }

  // A download that hangs is stopped after 20 seconds, so the page always ends in a match or a sentence.
  const stop = new AbortController(), clock = setTimeout(() => stop.abort(), 20000);
  let settled = false;
  const ready = fetch(new URL('replay.json', HERE), { signal: stop.signal })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((d) => { v = prepare(d); $('wait').hidden = true; begin(); })
    .finally(() => { settled = true; clearTimeout(clock); });
  ready.catch((e) => { console.error(e); v = null; failed(); });
  $('main').addEventListener('click', () => {
    if (!settled) { $('wait').hidden = false; wantAuto = true; return; }
    if (!v) return;
    if (mode === 'intro') wantAuto = true; else if (mode !== 'auto') auto();
  });
})();
