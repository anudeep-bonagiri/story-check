// edges: what a judge tries next. Odd input to the bot, then the page on a phone, pressed twice,
// and with its data missing.
//
// Run: BASE_URL=http://127.0.0.1:8000 PLAYWRIGHT=/path/to/playwright node checks/edges.mjs
import { spawnSync } from 'child_process';
import { BASE, PY, failer, fetchReplay, openBrowser, exitTick, oneLine } from './pagelib.mjs';

const fail = failer('edges');

// 1. The bot.
const bot = spawnSync(PY, ['checks/edges_bot.py'], { encoding: 'utf8', timeout: 70000 });
const botLine = oneLine((bot.stdout || '') + (bot.stderr || ''));
if (bot.status !== 0) { console.log(botLine || 'FAIL edges: edges_bot.py printed nothing'); process.exit(1); }

// 2. The page.
const replay = await fetchReplay(fail);
const exit = exitTick(replay.on.ticks);
const browser = await openBrowser(fail);
try {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(BASE + '/', { waitUntil: 'load', timeout: 15000 });

  // First phone screen: at most 60 words, one main button, nothing wider than the screen.
  const first = await page.evaluate(() => {
    const words = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const el = n.parentElement;
      if (!el || !n.textContent.trim() || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
      const r = el.getBoundingClientRect(), s = getComputedStyle(el);
      if (r.width === 0 || r.height === 0 || s.visibility === 'hidden' || s.display === 'none') continue;
      if (r.top < innerHeight && r.bottom > 0) words.push(...n.textContent.trim().split(/\s+/));
    }
    const mains = [...document.querySelectorAll('[data-testid=main]')].map((b) => b.getBoundingClientRect());
    return { words: words.length, mains: mains.length, top: mains[0]?.top, bottom: mains[0]?.bottom,
      height: mains[0]?.height, wide: document.documentElement.scrollWidth, screen: innerHeight };
  });
  if (first.words > 60) fail('at most 60 words on the first phone screen', `${first.words} words`);
  if (first.mains !== 1 || !(first.top >= 0 && first.bottom <= first.screen) || first.height < 44)
    fail('one main button, 44 px or taller, on the first phone screen', JSON.stringify(first));
  if (first.wide > 390) fail('no sideways scroll at 390 px', `page is ${first.wide} px wide`);

  // Pressed twice in a row: same answer, no errors.
  const main = page.locator('[data-testid=main]');
  const waitExit = async (when) => {
    try {
      await page.waitForFunction((want) => {
        const el = document.querySelector('[data-testid=exit-tick]');
        return el && (el.innerText.match(/\d+/g) || []).includes(String(want));
      }, exit, { timeout: 30000 });
    } catch {
      fail(`sell-out tick ${exit} on screen ${when}`, await page.locator('[data-testid=exit-tick]').allInnerTexts());
    }
  };
  await main.click();
  await main.click();
  await waitExit('after two quick presses');
  await main.click();
  await waitExit('after a third press once it finished');
  const wideAfter = await page.evaluate(() => document.documentElement.scrollWidth);
  if (wideAfter > 390) fail('no sideways scroll at 390 px after the replay', `page is ${wideAfter} px wide`);
  if (errors.length) fail('no script errors', errors[0]);

  // Data missing: a plain sentence, and no numbers left on screen.
  const page2 = await ctx.newPage();
  await page2.route('**/replay.json*', (r) => r.abort());
  await page2.goto(BASE + '/', { waitUntil: 'load', timeout: 15000 });
  if (await page2.locator('[data-testid=main]').isVisible()) await page2.locator('[data-testid=main]').click().catch(() => {});
  const err = page2.locator('[data-testid=error]');
  try { await err.waitFor({ state: 'visible', timeout: 10000 }); }
  catch { fail('a plain sentence in [data-testid=error] when replay.json cannot load', 'no error shown after 10 s'); }
  const errText = (await err.innerText()).trim();
  if (errText.split(/\s+/).length < 3) fail('a sentence a person can read', errText);
  for (const id of ['exit-tick', 'final-on', 'final-off']) {
    const el = page2.locator(`[data-testid=${id}]`);
    if (await el.count() && await el.first().isVisible() && /\d/.test(await el.first().innerText()))
      fail(`no ${id} number when the data did not load`, await el.first().innerText());
  }
  console.log(oneLine(`OK edges: ${botLine.replace(/^OK edges bot: /, '')}; phone first screen ${first.words} words, ` +
    `one button, 390 px wide; three presses all show tick ${exit}; data missing shows "${errText}"`));
} finally {
  await browser.close();
}
