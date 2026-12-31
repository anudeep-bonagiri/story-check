// Shared by checks/demo.mjs and checks/edges.mjs.
//
// The page contract (docs/index.html, served at BASE_URL, data in replay.json beside it):
//   replay.json = {"label": "... test market ...", "source": "...", "market": "mangoes90", "seed": 7,
//                  "on": {"ticks": [...]}, "off": {"ticks": [...]}}   tick rows as in checks/lib.py
//   Before the click: one button [data-testid=main].
//   After the click:  [data-testid=market-label] [data-testid=line-on] [data-testid=line-off]
//                     [data-testid=exit-tick] [data-testid=final-on] [data-testid=final-off]
//                     [data-testid=trust-mangoes]
//                     [data-testid=walk-tick] [data-testid=walk-quote] [data-testid=walk-check]
//                     [data-testid=walk-size] [data-testid=walk-limit]
//   If replay.json cannot be loaded: [data-testid=error] with a plain sentence, and no numbers.
import { createRequire } from 'module';

export const BASE = (process.env.BASE_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
export const PY = process.env.PYTHON || 'python3.9';

export const oneLine = (s, n = 400) => String(s).replace(/\s+/g, ' ').trim().slice(0, n);

export function failer(part) {
  return (expected, saw) => {
    console.log(`FAIL ${part}: expected ${oneLine(expected)}; saw ${oneLine(saw)}`);
    process.exit(1);
  };
}

export async function fetchReplay(fail) {
  const url = BASE + '/replay.json';
  let r;
  try {
    r = await fetch(url);
  } catch (e) {
    fail(`the replay page and its data served at ${url}`, `no answer (${e.cause?.code || e.message})`);
  }
  if (!r.ok) fail(`the replay data at ${url}`, `HTTP ${r.status}`);
  try {
    return await r.json();
  } catch (e) {
    fail(`JSON at ${url}`, e.message);
  }
}

export async function openBrowser(fail) {
  const require = createRequire(import.meta.url);
  let chromium;
  try {
    ({ chromium } = require(process.env.PLAYWRIGHT || 'playwright'));
  } catch (e) {
    fail('Playwright, from the path in PLAYWRIGHT', e.message);
  }
  return chromium.launch({ channel: 'chrome' });
}

export const num = (s) => Number(String(s).replace(/,/g, '').match(/-?\d+(\.\d+)?/)?.[0] ?? NaN);

// The tick where the checks-on bot sold its last MANGOES and never bought again.
export function exitTick(ticks) {
  let held = false, exit = null;
  for (const row of ticks) {
    const h = row.hold.MANGOES;
    if (h > 0) { held = true; exit = null; }
    else if (held && exit === null) exit = row.t;
  }
  return exit;
}
