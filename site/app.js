// Plays site/replay.json: one test market, the same bot twice. Every number on the page comes from that file.
(function () {
  const $ = (id) => document.getElementById(id);
  const money = (x) => (x < 0 ? '-$' : '$') + Math.abs(x).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const whole = (x) => (x < 0 ? '-$' : '$') + Math.round(Math.abs(x)).toLocaleString('en-US');
  const NS = 'http://www.w3.org/2000/svg';
  const W = 800, H = 380, L = 62, R = 14, T = 16, B = 34;
  let data = null, run = 0;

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

  function el(name, attrs, text) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  }

  const NAMES = { hold: "The kit's own market", mangoes90: 'MANGOES slides to $90', nova_flat: 'NOVA stops trending', oil_mute: 'OIL ignores its news' };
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
      need(b && isNum(b.matches) && [b.on, b.off].every((x) => x && isNum(x.mean_profit) && isNum(x.mean_drawdown_pct)), 'bench.' + k);
    }
    need(d.false_alarms && isNum(d.false_alarms.rate) && isNum(d.false_alarms.matches), 'false_alarms');
  }

  function prepare(d) {
    checkData(d);
    const on = d.on.ticks, off = d.off.ticks, exit = exitTick(on);
    const a = mangoMoney(on), b = mangoMoney(off);
    const all = a.concat(b, [0]);
    const lo = Math.floor(Math.min(...all) / 200) * 200, hi = Math.ceil(Math.max(...all) / 200) * 200;
    const x = (i) => L + (W - L - R) * i / (on.length - 1), y = (v) => T + (H - T - B) * (hi - v) / (hi - lo);
    const order = on.find((r) => r.t === exit - 1);
    const sell = order && Array.isArray(order.orders) && order.orders.find((o) => o.asset === 'MANGOES');
    const q = order && order.quote && order.quote.MANGOES, read = order && order.read && order.read.MANGOES;
    need(sell && isNum(sell.qty) && isNum(sell.price) && Array.isArray(q) && isNum(q[0]) && isNum(q[1]) &&
      read && isNum(read.short) && isNum(read.behind), 'the order that sold the last MANGOES');
    return { d, on, off, exit, a, b, lo, hi, x, y, row: order, sell };
  }

  function drawFrame(v) {
    const svg = $('chart');
    svg.replaceChildren();
    for (let m = v.lo; m <= v.hi; m += 200) {
      svg.append(el('line', { x1: L, x2: W - R, y1: v.y(m), y2: v.y(m), stroke: 'currentColor', 'stroke-opacity': m === 0 ? 0.5 : 0.12 }));
      svg.append(el('text', { x: L - 8, y: v.y(m) + 5, 'text-anchor': 'end', 'font-size': 14, fill: 'currentColor' }, whole(m)));
    }
    svg.append(el('text', { x: L, y: H - 8, 'font-size': 14, fill: 'currentColor' }, 'Money made on mangoes, tick 1 to 1,000'));
    const bx = v.x(v.d.broke_at - 1);
    svg.append(el('line', { x1: bx, x2: bx, y1: T, y2: H - B, stroke: 'currentColor', 'stroke-dasharray': '4 5', 'stroke-opacity': 0.6 }));
    svg.append(el('text', { x: bx - 8, y: T + 14, 'text-anchor': 'end', 'font-size': 14, fill: 'currentColor' }, 'the story breaks'));
    const line = (id, color) => {
      const p = el('path', { 'data-testid': id, fill: 'none', stroke: color, 'stroke-width': 3, 'stroke-linejoin': 'round' });
      svg.append(p);
      return p;
    };
    return { off: line('line-off', 'var(--off)'), on: line('line-on', 'var(--on)') };
  }

  const path = (v, s, n) => s.slice(0, n).map((m, i) => (i ? 'L' : 'M') + v.x(i).toFixed(1) + ' ' + v.y(m).toFixed(1)).join('');

  function show(v, lines, n) {
    const row = v.on[n - 1], other = v.off[n - 1], trust = row.trust.MANGOES;
    lines.on.setAttribute('d', path(v, v.a, n));
    lines.off.setAttribute('d', path(v, v.b, n));
    $('trust').textContent = Math.round(trust * 100) + '%';
    $('bar').style.width = trust * 100 + '%';
    $('price').textContent = money(row.mid.MANGOES);
    $('said').textContent = 'holds ' + row.hold.MANGOES;
    $('offheld').textContent = 'holds ' + other.hold.MANGOES;
    $('exit-tick').textContent = row.t >= v.exit ? 'Sold out by tick ' + v.exit : '';
  }

  function finish(v) {
    const last = (t) => t[t.length - 1];
    $('final-on').textContent = money(last(v.on).equity);
    $('final-off').textContent = money(last(v.off).equity);
    $('picked').textContent = v.d.picked + ' Both accounts also trade NOVA and OIL, which is why both end above $100,000.';
    const [bid, ask] = v.row.quote.MANGOES, read = v.row.read.MANGOES;
    $('walk-tick').textContent = v.row.t;
    $('walk-quote').textContent = `${money(bid)} to sell, ${money(ask)} to buy`;
    $('walk-check').textContent = `${money(read.short)} of the promised climb never came, ${read.behind} normal swings behind. Trust ${Math.round(v.row.trust.MANGOES * 100)}%, so hold none.`;
    $('walk-size').textContent = `${v.sell.qty} units, the last it held`;
    $('walk-limit').textContent = `${money(v.sell.price)}, the buyers' price, to be out now`;
    const names = NAMES;
    const pct = (x) => x.toFixed(2) + '%';
    const t = $('bench');
    t.replaceChildren();
    const add = (cells, tag) => { const r = t.insertRow(); for (const c of cells) { const e = document.createElement(tag); e.textContent = c; r.append(e); } };
    add(['Market', 'Matches', 'Mean profit, checks off', 'Checks on', 'Mean drop, off', 'On'], 'th');
    for (const k in names) {
      const b = v.d.bench[k];
      add([names[k], b.matches, whole(b.off.mean_profit), whole(b.on.mean_profit), pct(b.off.mean_drawdown_pct), pct(b.on.mean_drawdown_pct)], 'td');
    }
    const lost = v.d.bench.oil_mute.off.mean_profit - v.d.bench.oil_mute.on.mean_profit;
    $('fine').textContent = `The last three are test markets we made. The OIL check costs ${whole(lost)} a match when headlines go silent. ` +
      `Over ${v.d.false_alarms.matches.toLocaleString('en-US')} more normal matches, a check cut a size by mistake in ${(v.d.false_alarms.rate * 100).toFixed(1)}% of them, for a few ticks each.`;
    $('after').hidden = false;
  }

  function play() {
    $('wait').hidden = true;
    if (!data) return;
    const v = data, mine = ++run, total = v.on.length;
    $('stage').hidden = false;
    $('after').hidden = true;
    $('market-label').textContent = v.d.label;
    const lines = drawFrame(v), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const t0 = performance.now(), long = still ? 1 : 6500;
    $('stage').scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
    (function step(now) {
      if (mine !== run) return;
      const n = Math.max(1, Math.min(total, Math.ceil(total * (now - t0) / long)));
      show(v, lines, n);
      if (n < total) requestAnimationFrame(step); else finish(v);
    })(performance.now());
  }

  function failed() {
    $('error').textContent = 'The match data did not load, so there is nothing to show. Reload the page to try again.';
    $('error').hidden = false;
    $('wait').hidden = true;
    $('stage').hidden = true;
  }

  // A download that hangs is stopped after 20 seconds, so the page always ends in a match or a sentence.
  const stop = new AbortController(), clock = setTimeout(() => stop.abort(), 20000);
  let settled = false;
  const ready = fetch('replay.json', { signal: stop.signal })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((d) => { data = prepare(d); })
    .finally(() => { settled = true; clearTimeout(clock); });
  ready.catch((e) => { console.error(e); failed(); });
  $('main').addEventListener('click', () => {
    if (!settled) $('wait').hidden = false;
    ready.then(play, failed);
  });
})();
