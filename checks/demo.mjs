// demo: a stranger opens the page, presses the one button, and sees MANGOES slide to $90 while the
// checks-on line goes flat at a named tick and the checks-off line keeps falling, then one trade explained.
//
// Run: BASE_URL=http://127.0.0.1:8000 PLAYWRIGHT=/path/to/playwright node checks/demo.mjs
import { spawnSync } from 'child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'fs';
import { tmpdir } from 'os';
import { join } from 'path';
import { BASE, PY, failer, fetchReplay, openBrowser, num, exitTick, oneLine } from './pagelib.mjs';

const fail = failer('demo');
const replay = await fetchReplay(fail);
const on = replay.on?.ticks, off = replay.off?.ticks;
if (!on?.length || !off?.length) fail('replay.json with on.ticks and off.ticks', Object.keys(replay));

// What the data must say for the demo moment to be true.
const last = (a) => a[a.length - 1];
const exit = exitTick(on);
if (!/test market/i.test(replay.label || '')) fail('replay.label to say this is a test market we made', replay.label);
if (last(on).mid.MANGOES >= 95) fail('MANGOES to end near $90', `$${last(on).mid.MANGOES}`);
if (!(last(off).hold.MANGOES > 0)) fail('the checks-off bot still holding MANGOES at the end', last(off).hold.MANGOES);
if (exit === null) fail('the checks-on bot to sell all MANGOES and stay out', `holding ${last(on).hold.MANGOES} at the end`);
if (!(last(on).equity > last(off).equity)) fail('checks on to end above checks off', `on ${last(on).equity}, off ${last(off).equity}`);
const trustStart = on[0].trust.MANGOES, trustEnd = last(on).trust.MANGOES;
if (!(trustEnd < trustStart)) fail('MANGOES trust to drop', `${trustStart} then ${trustEnd}`);

// On this Mac, play the same market again so the page cannot be showing hand-written numbers.
let rerun = 'replay not rerun (remote page)';
if (/\/\/(127\.0\.0\.1|localhost)/.test(BASE) && existsSync('scripts/run_kit.py')) {
  const dir = mkdtempSync(join(tmpdir(), 'demo-'));
  const out = join(dir, 'on.json');
  const p = spawnSync(PY, ['scripts/run_kit.py', '--market', String(replay.market), '--seed', String(replay.seed),
    '--checks', 'on', '--out', out], { encoding: 'utf8', timeout: 30000 });
  if (p.status !== 0) fail('the replay market to play again here', oneLine((p.stdout || '') + (p.stderr || '')).slice(-200));
  const again = JSON.parse(readFileSync(out, 'utf8')).ticks;
  rmSync(dir, { recursive: true, force: true });
  if (Math.abs(last(again).equity - last(on).equity) > 0.01)
    fail(`a fresh run to end at ${last(on).equity} like replay.json`, last(again).equity);
  rerun = 'fresh run matched replay.json';
}

const browser = await openBrowser(fail);
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(BASE + '/', { waitUntil: 'load', timeout: 15000 });
  const main = page.locator('[data-testid=main]');
  if (await main.count() !== 1) fail('one main button', `${await main.count()} elements with data-testid=main`);
  await main.click();
  const text = async (id) => {
    const el = page.locator(`[data-testid=${id}]`);
    try { await el.first().waitFor({ state: 'visible', timeout: 15000 }); }
    catch { fail(`${id} on screen after the click`, 'not visible after 15 s'); }
    return (await el.first().innerText()).trim();
  };
  // Wait for the replay to finish: the exit tick is the last thing to settle.
  try {
    await page.waitForFunction((want) => {
      const el = document.querySelector('[data-testid=exit-tick]');
      return el && (el.innerText.match(/\d+/g) || []).includes(String(want));
    }, exit, { timeout: 30000 });
  } catch {
    fail(`the page to name sell-out tick ${exit}`, await page.locator('[data-testid=exit-tick]').allInnerTexts());
  }
  for (const id of ['line-on', 'line-off']) {
    if (!(await page.locator(`[data-testid=${id}]`).first().isVisible())) fail(`${id} drawn`, 'not visible');
  }
  if (!/test market/i.test(await text('market-label'))) fail('the words "test market" on screen', await text('market-label'));
  const fOn = num(await text('final-on')), fOff = num(await text('final-off'));
  if (Math.abs(fOn - last(on).equity) > 1) fail(`final value with checks on ${last(on).equity}`, await text('final-on'));
  if (Math.abs(fOff - last(off).equity) > 1) fail(`final value with checks off ${last(off).equity}`, await text('final-off'));
  const tr = num(await text('trust-mangoes'));
  if (Math.abs(tr - trustEnd) > 0.011 && Math.abs(tr / 100 - trustEnd) > 0.011)
    fail(`MANGOES trust ${trustEnd} on screen`, await text('trust-mangoes'));

  // One trade walked through: it must be a real order from the run.
  const wTick = num(await text('walk-tick'));
  const row = on.find((r) => r.t === wTick);
  const limit = num(await text('walk-limit')), size = num(await text('walk-size'));
  const order = row?.orders.find((o) => Math.abs(o.price - limit) < 0.005 && o.qty === size);
  if (!order) fail(`a real order from tick ${wTick} of the run (${JSON.stringify(row?.orders ?? null)})`,
    `size ${await text('walk-size')}, limit ${await text('walk-limit')}`);
  for (const id of ['walk-quote', 'walk-check']) {
    if (!/\d/.test(await text(id))) fail(`${id} to show a number`, await text(id));
  }
  if (errors.length) fail('no script errors on the page', errors[0]);
  console.log(oneLine(`OK demo: sells out at tick ${exit}, final on $${fOn} off $${fOff}, MANGOES trust ${trustStart} to ${trustEnd}, ` +
    `walked ${order.side} ${order.qty} ${order.asset} at ${order.price} on tick ${wTick}, ${rerun}`));
} finally {
  await browser.close();
}
