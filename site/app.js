// Plays site/replay.json: one recorded test market, the same bot twice. Every number on the page comes
// from that file. replay-97.json and replay-none.json are two more recorded matches, fetched when asked for.
// The handle does not invent a price: it moves forward and back through the recording.
(function () {
  const $ = (id) => document.getElementById(id);
  const money = (x) => (x < 0 ? '-$' : '$') + Math.abs(x).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const whole = (x) => (x < 0 ? '-$' : '$') + Math.round(Math.abs(x)).toLocaleString('en-US');
  const made = (x) => (Math.round(x) < 0 ? '\u2212$' : '+$') + Math.round(Math.abs(x)).toLocaleString('en-US');
  const HERE = document.currentScript.src;          // the data sits beside this file, whatever the page's address
  const NS = 'http://www.w3.org/2000/svg';
  const scene = $('scene');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let v = null, main = null;                         // the match on screen, and the one the page opens with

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
  function checkMatch(d) {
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
  }
  function checkData(d) {
    need(d && typeof d === 'object', 'not an object');
    checkMatch(d);
    need(Array.isArray(d.climb) && d.climb.length > 2 && d.climb.every((c) => Array.isArray(c) && c.length === 3 && c.every(isNum)), 'climb');
    need(d.starter_bot && isNum(d.starter_bot.mean_profit) && d.bench && d.bench.hold && d.bench.hold.on && isNum(d.bench.hold.on.share_profitable), 'starter_bot');
    need(d.bench && typeof d.bench === 'object', 'bench');
    for (const k in NAMES) {
      const b = d.bench[k];
      need(b && isNum(b.matches) && [b.on, b.off].every((x) => x && isNum(x.mean_profit) && isNum(x.worst_drawdown_pct)), 'bench.' + k);
    }
    const r = d.rivals;
    need(r && [r.now, r.before, r.new_learns, r.new_fixed].every((x) => Array.isArray(x) && x.length === 2 && x.every(isNum)) && isNum(r.matches) && isNum(r.rivals) && isNum(r.alone_cost), 'rivals');
    need(Array.isArray(d.slides) && d.slides.length > 1 && d.slides.every((x) => x && ['to', 'gain', 'plus_minus', 'matches', 'on', 'off', 'stop'].every((k) => isNum(x[k]))), 'slides');
    const f = d.false_alarms;
    need(f && isNum(f.rate) && isNum(f.matches) && ['MANGOES', 'NOVA'].every((a) => f.by_asset && f.share_of_ticks_cut && f.by_asset[a] > 0 && isNum(f.share_of_ticks_cut[a])), 'false_alarms');
  }

  function prepare(d) {
    checkData(d);
    const m = ready(d), on = d.on.ticks, exit = m.exit;
    need(exit !== null && m.start < exit && exit < m.n, 'a sell-out after the slide begins');
    const order = on.find((r) => r.t === exit - 1);
    const sell = order && Array.isArray(order.orders) && order.orders.find((o) => o.asset === 'MANGOES');
    const q = order && order.quote && order.quote.MANGOES, read = order && order.read && order.read.MANGOES;
    need(sell && isNum(sell.qty) && isNum(sell.price) && Array.isArray(q) && isNum(q[0]) && isNum(q[1]) &&
      read && isNum(read.short) && isNum(read.behind), 'the order that sold the last MANGOES');
    return Object.assign(m, { row: order, sell, legs: [[m.start, 1200], [exit, 4200], [m.n, 2400]] });
  }

  // Any recorded match, the two extra ones too. legs = how long the replay takes to reach each tick: the part
  // that matters, from the start of the slide to the sale, is the slow one.
  function ready(d) {
    checkMatch(d);
    const on = d.on.ticks, off = d.off.ticks, n = on.length, a = mangoMoney(on), b = mangoMoney(off), start = d.broke_at, slides = start > 1;
    need(start >= 1 && start < n, 'broke_at');
    const left = exitTick(on), exit = d.market === 'mangoes90' ? left : null;
    // How far the checks-off line has fallen by each tick after the slide begins. Pulling the handle down
    // looks the tick up in this, so down always moves forward and up moves back.
    const env = new Array(n);
    let low = Infinity, lowAt = start;
    for (let t = start; t <= n; t++) { if (b[t - 1] < low) { low = b[t - 1]; lowAt = t; } env[t] = low; }
    return { d, on, off, n, exit, a, b, start, slides, env, lowAt, lo: Math.min(...a, ...b, 0), hi: Math.max(...a, ...b, 0),
      legs: slides ? [[start, 1200], [n, 6000]] : [[n, 4500]] };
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
      const lab = el('text', { class: 'tick', x: pad, y: m === 0 ? y(m) + 15 : y(m) - 5 });
      lab.textContent = m === 0 ? '$0' : made(m);
      labels.push(lab);
    }
    const bx = x(v.start - 1);
    if (v.slides) svg.append(el('line', { class: 'breakline', x1: bx, x2: bx, y1: top - 6, y2: bot + 40 }));
    const ghost = el('g', { class: 'ghost' });
    ghost.append(el('path', { class: 'l on', d: path(v.a, 0, v.n - 1) }), el('path', { class: 'l off', d: path(v.b, 0, v.n - 1) }));
    svg.append(ghost);
    const group = el('g', { 'clip-path': 'url(#seen)' });
    // The money the checks kept: the gap between the two lines once they part.
    if (v.exit !== null) {
      let wedge = path(v.a, v.exit - 1, v.n - 1);
      for (let i = v.n - 1; i >= v.exit - 1; i--) wedge += 'L' + x(i).toFixed(1) + ' ' + y(v.b[i]).toFixed(1);
      group.append(el('path', { class: 'kept', d: wedge + 'Z' }));
    }
    // Until the check fires the two bots are the same bot, so the thin checks-off line runs inside the green one.
    group.append(el('path', { class: 'l on', 'data-testid': 'line-on', d: path(v.a, 0, v.n - 1) }));
    group.append(el('path', { class: 'l off', 'data-testid': 'line-off', d: path(v.b, 0, v.n - 1) }));
    svg.append(group);
    svg.append(...labels);
    if (v.exit !== null) svg.append(el('circle', { class: 'dot', cx: x(v.exit - 1), cy: y(v.a[v.exit - 1]), r: W < 760 ? 8 : 10 }));
    parts = { rect };
    const br = $('broke');
    br.textContent = v.slides ? 'The slide begins' : '';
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
    const t = Math.round(c), row = v.on[t - 1], other = v.off[t - 1], split = v.exit !== null && t >= v.exit;
    // The goat walks the head of the Story Check line and stops where the bot sold out.
    const gc = split ? v.exit : c, gx = G.x(gc - 1), gy = G.y(at(v.a, gc));
    place($('goat'), gx - G.g * 0.575, gy - G.g * 0.808 - 2);
    const tags = () => {
      const tagOn = $('tag-on');
      // Labels sit to the right of the line's head, where nothing is drawn yet, until the edge is in the way.
      const fit = (e, x0) => Math.max(8, Math.min(G.W - e.offsetWidth - 8, x0));
      const over = !split && offY < gy - 30;              // the bot without checks is ahead: its label goes above its line
      if (split) place(tagOn, fit(tagOn, gx + G.g * 1.06), gy - tagOn.offsetHeight - 12);
      else if (over) place(tagOn, fit(tagOn, gx + G.g * 0.44), gy + 12);
      // No room to the right of the goat: the label goes to its left, not over its head.
      else place(tagOn, gx + G.g * 0.44 + tagOn.offsetWidth + 8 <= G.W ? gx + G.g * 0.44 : Math.max(8, gx - G.g * 0.42 - tagOn.offsetWidth), gy - G.g * 0.66);
      const tagOff = $('tag-off'), room = hx + 26 + tagOff.offsetWidth + 8 <= G.W;
      if (over && !room) place(tagOff, G.W - tagOff.offsetWidth - 8, offY - tagOff.offsetHeight - 22); else
      place(tagOff, room ? hx + 26 : G.W - tagOff.offsetWidth - 8, room && !(split && offY - gy < 70) ? offY - (split ? 14 : 6) : offY + 22);
    };
    tags();
    if (t === shown) return;
    shown = t;
    const trust = row.trust.MANGOES, past = v.slides && t > v.start;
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
    scene.classList.toggle('playing', mode === 'auto' && !split && v.exit !== null);
    if (split && !wasSplit) {
      $('walk').hidden = false;
      drawClimb();
      $('see').hidden = v !== main;
      if (mode === 'drag' && navigator.vibrate) navigator.vibrate(12);
    }
    wasSplit = split;
    tags();                                            // the words changed, so the labels have new sizes
    const h = $('handle');
    h.setAttribute('aria-valuenow', t);
    h.setAttribute('aria-valuetext', `Mango price ${money(row.mid.MANGOES)} at tick ${t}. Checks on holds ${row.hold.MANGOES}, checks off holds ${other.hold.MANGOES}.`);
    if (t >= v.n) finish(); else $('after').hidden = true;
  }

  function fill() {
    const [bid, ask] = v.row.quote.MANGOES, read = v.row.read.MANGOES, d = v.d;
    $('climbsay').textContent = `The rule buys because mangoes should climb back to $100. The check adds up that climb over 40 ticks and compares it with the real price. It took ${v.exit - 1 - v.start} ticks from the start of the slide to be sure, and by then ${made(v.a[v.start - 1])} had shrunk to ${made(v.a[v.n - 1])}.`;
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
    const own = d.bench.hold, broke = d.bench.mangoes90;
    $('lead-on').textContent = whole(own.on.mean_profit);
    $('lead-starter').textContent = whole(d.starter_bot.mean_profit);
    $('lead-say').textContent = `${own.matches} matches that were never used for tuning, each starting from $100,000. ` +
      `Story Check ended in profit in ${own.on.share_profitable === 1 ? 'all ' + own.matches : Math.round(own.on.share_profitable * own.matches)}.`;
    $('insure').textContent = `The checks are insurance. They cost ${whole(own.off.mean_profit - own.on.mean_profit)} in a normal match and bring in ${whole(broke.on.mean_profit - broke.off.mean_profit)} after a $10 mango slide.`;
    const big = $('slidetable'), put = (tag, cells) => { const row = big.insertRow(); cells.forEach((c, i) => { const e = document.createElement(i ? tag : 'th'); e.textContent = c; row.append(e); }); return row; };
    big.replaceChildren();
    put('th', ['Slides to', ...d.slides.map((x) => '$' + x.to)]);
    put('td', ['Live checks', ...d.slides.map((x) => whole(x.on))]);
    put('td', ['Plain stop', ...d.slides.map((x) => whole(x.stop))]);
    put('td', ['No checks', ...d.slides.map((x) => whole(x.off))]);
    const gains = put('td', ['Checks add', ...d.slides.map((x) => made(x.gain))]);
    d.slides.forEach((x, i) => { if (x.gain - x.plus_minus > 0) gains.cells[i + 1].className = 'good'; });
    $('bigfine').textContent = `Average profit a match, ${d.slides[0].matches} matches for each slide. The plain stop sells mangoes after 40 ticks under $98. It does a little better than the live checks at $97 and worse at every bigger slide.`;
    const r = v.d.rivals, span = (x) => `${Math.round(100 * x[0])}% to ${Math.round(100 * x[1])}%`;
    $('ahead-now').textContent = span(r.now);
    $('ahead-before').textContent = span(r.before);
    $('duel').textContent = `${r.matches.toLocaleString('en-US')} fresh matches against ${r.rivals} strong bots, one at a time. A rival who offers one cent more for OIL is served first. ` +
      `Now the bot works out from its own fills when someone is likely in front, and offers more. With no rival there, that costs ${whole(r.alone_cost)} a match. ` +
      `Against four more rivals it was never tuned on, it finished ahead in ${span(r.new_learns)}. With a fixed 5 cent offer instead, ${span(r.new_fixed)}.`;
    $('source').textContent = typeof d.source === 'string' ? 'Source of the match above: ' + d.source + '.' : '';
    const h = $('handle');
    h.setAttribute('aria-valuemin', 1);
    h.setAttribute('aria-valuemax', v.n);
    $('pick').hidden = false;
    $('results').hidden = $('rivals').hidden = $('big').hidden = false;
    $('live').hidden = false;
    $('meter').hidden = false;
  }

  const UNIT = { 90: 'Money made on mangoes', 97: 'Money made on mangoes. After a small slide, holding does better.', none: 'Money made on mangoes. Nothing breaks, so the two lines are one.' };
  function name(key) {
    $('market-label').textContent = v.d.label.split(':')[0];
    $('unit').textContent = UNIT[key];
    for (const b of document.querySelectorAll('#pick button')) b.setAttribute('aria-pressed', String(b.dataset.match === key));
  }

  // ---- the two charts below the fold -----------------------------------------------------------
  const line = (pts) => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');
  function words(svg, x, y, text, cls, anchor) { const e = el('text', { x, y, class: cls || '', 'text-anchor': anchor || 'start' }); e.textContent = text; svg.append(e); return e; }

  // The mango check as a picture: the real price over its 40 ticks, and where the price would be had the climb come.
  function drawClimb() {
    const svg = $('climb'), W = svg.clientWidth, c = main && main.d.climb;
    if (!W || !c) return;
    const H = W < 520 ? 270 : 320, last = c[c.length - 1], lo = Math.min(...c.map((p) => p[1])) - 0.5, hi = Math.max(...c.map((p) => p[2])) + 0.5;
    const right = W - 112, x = (t) => 44 + (right - 44) * (t - c[0][0]) / (last[0] - c[0][0]), y = (m) => 30 + (H - 74) * (hi - m) / (hi - lo);
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.replaceChildren();
    for (const m of [95, 100]) { svg.append(el('line', { class: m === 100 ? 'grid zero' : 'grid', x1: 44, x2: right, y1: y(m), y2: y(m) })); words(svg, 0, y(m) + 5, '$' + m); }
    const real = c.map((p) => [x(p[0]), y(p[1])]), plan = c.map((p) => [x(p[0]), y(p[2])]);
    svg.append(el('path', { class: 'short', d: line(plan) + line([...real].reverse()).replace('M', 'L') + 'Z' }));
    svg.append(el('path', { class: 'plan', d: line(plan) }), el('path', { class: 'real', d: line(real) }));
    const bx = right + 12, a = y(last[2]), b = y(last[1]);
    svg.append(el('path', { class: 'gap', d: `M${bx - 6} ${a}H${bx}V${b}H${bx - 6}` }));
    words(svg, bx + 10, (a + b) / 2 - 2, money(last[2] - last[1]), 'ink');
    words(svg, bx + 10, (a + b) / 2 + 16, 'behind');
    const mid = c[Math.round(c.length * 0.55)];
    words(svg, x(mid[0]) - 12, y(mid[2]) - 14, 'The climb it counted on', 'ink', 'end');
    words(svg, x(c[Math.round(c.length * 0.45)][0]), y(lo + 0.2), 'The real price', 'ink', 'end');
    words(svg, 44, H - 8, 'Tick ' + c[0][0]);
    words(svg, right, H - 8, 'Tick ' + last[0] + ', it sells', '', 'end');
    svg.setAttribute('aria-label', `From tick ${c[0][0]} to ${last[0]} the price fell from ${money(c[0][1])} to ${money(last[1])}. Had the climb come it would be at ${money(last[2])}, ${money(last[2] - last[1])} higher.`);
  }

  // Profit against the size of the slide: no checks, a plain stop, and the live checks.
  function drawSlides() {
    const svg = $('slides'), W = svg.clientWidth, s = main && main.d.slides;
    if (!W || !s) return;
    const H = W < 520 ? 330 : 360, all = s.flatMap((p) => [p.on, p.off, p.stop]), lo = Math.floor(Math.min(...all) / 500) * 500, hi = Math.ceil(Math.max(...all) / 500) * 500;
    const right = W - (W < 520 ? 84 : 120), x = (p) => 58 + (right - 58) * (s[0].to - p.to) / (s[0].to - s[s.length - 1].to), y = (m) => 14 + (H - 76) * (hi - m) / (hi - lo);
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.replaceChildren();
    for (let m = lo; m <= hi; m += 500) { svg.append(el('line', { class: 'grid', x1: 58, x2: right, y1: y(m), y2: y(m) })); words(svg, 0, y(m) + 5, whole(m)); }
    for (const [key, cls] of [['stop', 'plan'], ['off', 'real'], ['on', 'ours']]) svg.append(el('path', { class: cls, d: line(s.map((p) => [x(p), y(p[key])])) }));
    for (const p of s) {
      const dot = el('circle', { class: 'pin', cx: x(p), cy: y(p.on), r: 6, fill: 'var(--on)' }), tip = el('title', {});
      tip.textContent = `Slides to $${p.to}: live checks ${whole(p.on)}, plain stop ${whole(p.stop)}, no checks ${whole(p.off)}`;
      dot.append(tip);
      svg.append(dot);
      if (W >= 520 || [97, 94, 92, 90, 88].includes(p.to)) words(svg, x(p), H - 32, '$' + p.to, '', 'middle');
    }
    const end = s[s.length - 1], ends = [['on', 'Live checks', 'ink'], ['stop', 'Plain stop', ''], ['off', 'No checks', 'ink']].map(([k, n, c]) => [y(end[k]) + 5, n, c]).sort((p, q) => p[0] - q[0]);
    ends.forEach((p, i) => { if (i && p[0] - ends[i - 1][0] < 18) p[0] = ends[i - 1][0] + 18; words(svg, right + 12, p[0], p[1], p[2]); });
    words(svg, 58, H - 8, 'Where mangoes settle, from $100');
    svg.setAttribute('aria-label', 'Average profit by size of slide. ' + s.map((p) => `To $${p.to}: live checks ${whole(p.on)}, plain stop ${whole(p.stop)}, no checks ${whole(p.off)}`).join('. ') + '.');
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

  // The match plays by itself once on load. It hurries to the start of the slide, slows down until the sale,
  // stops there for a second, and hurries on to the end.
  let raf = 0, lastNow = 0, rest = 0;
  const PAUSE = 1000;
  function kick() { if (!raf) { lastNow = performance.now(); raf = requestAnimationFrame(frame); } }
  function frame(now) {
    raf = 0;
    const dt = Math.min(64, now - lastNow);
    lastNow = now;
    let more = true;
    if (mode === 'auto') {
      if (rest > 0) rest -= dt;
      else {
        const i = v.legs.findIndex(([to]) => cur < to), [to, ms] = v.legs[i], from = i ? v.legs[i - 1][0] : 1;
        cur = Math.min(to, cur + (to - from) * dt / ms);
        if (cur === v.exit) rest = PAUSE;
      }
      if (cur >= v.n) { mode = 'rest'; target = cur; more = false; scene.classList.add('fresh'); scene.classList.remove('first', 'playing'); }
    } else {
      cur += (target - cur) * (1 - Math.exp(-dt / (mode === 'drag' ? 85 : 130)));
      if (Math.abs(target - cur) < 0.05) { cur = target; more = mode === 'drag'; }
    }
    render();
    if (more || raf) kick();
  }

  function touched() { scene.classList.remove('fresh', 'playing'); }
  function auto() {
    touched();
    if (still) { mode = 'rest'; target = cur = cur >= v.n ? 1 : v.n; render(); return; }
    if (cur >= v.n) cur = 1;
    rest = 0;
    mode = 'auto';
    kick();
  }
  function go(t) {
    touched();
    target = Math.min(v.n, Math.max(1, t));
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

  // Sideways is time, so the handle follows the finger left and right. Pulling it down works too: the first
  // few pixels decide which of the two it is.
  const handle = $('handle');
  let grabX = 0, grabY = 0, grabM = 0, grabT = 0, way = null;
  handle.addEventListener('pointerdown', (e) => {
    if (!v || mode === 'load') return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    grabX = e.clientX;
    grabY = e.clientY;
    grabT = target = cur;
    way = null;
    grabM = v.env[Math.min(v.lowAt, Math.max(v.start, Math.round(cur)))];
    mode = 'drag';
    scene.classList.add('dragging');
    touched();
    kick();
  });
  handle.addEventListener('pointermove', (e) => {
    if (mode !== 'drag') return;
    const dx = e.clientX - grabX, dy = e.clientY - grabY;
    if (!way && Math.hypot(dx, dy) < 6) return;
    way = way || (Math.abs(dx) >= Math.abs(dy) || v.exit === null ? 'side' : 'down');
    go(way === 'side' ? grabT + dx * (v.n - 1) / G.x(v.n - 1) : tickFor(grabM - dy * G.per));
  });
  const drop = () => {
    if (mode !== 'drag') return;
    scene.classList.remove('dragging');
    mode = 'settle';
    if (way === 'down' && target >= v.lowAt) auto(); else kick();
  };
  handle.addEventListener('pointerup', drop);
  handle.addEventListener('pointercancel', drop);
  handle.addEventListener('keydown', (e) => {
    if (!v || mode === 'load') return;
    const step = { ArrowDown: 8, ArrowRight: 8, ArrowUp: -8, ArrowLeft: -8, PageDown: 60, PageUp: -60 }[e.key];
    if (step) { e.preventDefault(); if (mode === 'auto') mode = 'settle'; go(Math.round(mode === 'settle' ? target : cur) + step); }
    else if (e.key === 'Home') { e.preventDefault(); mode = 'settle'; go(1); }
    else if (e.key === 'End' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); auto(); }
  });

  function all() { layout(); drawClimb(); drawSlides(); }

  $('see').addEventListener('click', () => { $('walk').hidden = false; });
  if ('ResizeObserver' in window) new ResizeObserver(all).observe(scene); else addEventListener('resize', all);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(all);

  function play() {
    wasSplit = false;
    cur = target = still ? v.n : 1;
    mode = 'rest';
    $('see').hidden = true;
    scene.classList.remove('split', 'touched', 'fresh');
    layout();
    if (!still) auto();
  }
  function begin() {
    fill();
    name('90');
    $('walk').hidden = false;                          // open before it is drawn, so the drawing has a width
    drawClimb();
    drawSlides();
    $('walk').hidden = !still;
    scene.classList.add('first');
    play();
  }

  // The other two recorded matches, fetched the first time they are asked for.
  const matches = {};
  let asked = '90';
  function choose(key) {
    scene.classList.remove('first');
    asked = key;
    const got = matches[key] || (matches[key] = fetch(new URL(`replay-${key}.json`, HERE)).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(ready));
    got.then((m) => { if (asked !== key) return; v = m; name(key); play(); })
      .catch((e) => { console.error(e); delete matches[key]; if (asked === key) { $('unit').textContent = 'That match did not load. Press it again to retry.'; asked = null; } });
  }
  for (const b of document.querySelectorAll('#pick button')) b.addEventListener('click', () => choose(b.dataset.match));

  function failed() {
    $('error').textContent = 'The match data did not load, so there is nothing to show. Reload the page to try again.';
    $('error').hidden = false;
    $('wait').hidden = true;
    for (const id of ['live', 'meter', 'walk', 'after', 'results', 'rivals', 'big', 'pick']) $(id).hidden = true;
    $('chart').replaceChildren();
  }

  // A download that hangs is stopped after 20 seconds, so the page always ends in a match or a sentence.
  const stop = new AbortController(), clock = setTimeout(() => stop.abort(), 20000);
  let settled = false;
  const first = fetch(new URL('replay.json', HERE), { signal: stop.signal })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((d) => { v = main = prepare(d); matches[90] = Promise.resolve(main); $('wait').hidden = true; begin(); })
    .finally(() => { settled = true; clearTimeout(clock); });
  first.catch((e) => { console.error(e); v = null; failed(); });
  $('main').addEventListener('click', () => {
    if (!settled) { $('wait').hidden = false; return; }
    if (v && mode !== 'auto') { scene.classList.remove('first'); auto(); }
  });
})();
