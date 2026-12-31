"""core: bot.py plays one full match in the starter kit's own runner and trades all three assets.

Run: python3.9 checks/core.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import ASSETS, START_CASH, fail, ok, missing_pieces, run_kit, load_ticks, holdings_problem

PART = "core"

missing = missing_pieces()
if missing:
    fail(PART, "the starter kit in kit/, bot.py with trade(state), and scripts/run_kit.py", ", ".join(missing))

with tempfile.TemporaryDirectory() as tmp:
    # 1. With no kit the runner must refuse. This is what shows the prices come from the kit.
    empty = os.path.join(tmp, "nokit")
    os.mkdir(empty)
    rc, text = run_kit(os.path.join(tmp, "nokit.json"), env={"KIT_DIR": empty}, timeout=20)
    if rc == 0 or os.path.exists(os.path.join(tmp, "nokit.json")):
        fail(PART, "run_kit.py to exit non-zero and write nothing when KIT_DIR is an empty folder",
             "exit %s, output: %s" % (rc, text))
    if len([l for l in text.splitlines() if l.strip()]) != 1:
        fail(PART, "one plain line saying the kit is missing", text)

    # 2. The real match.
    out = os.path.join(tmp, "run.json")
    rc, text = run_kit(out, timeout=60)
    if rc != 0 or not os.path.exists(out):
        fail(PART, "a full match through the kit runner, exit 0", "exit %s, output: %s" % (rc, text[-300:]))
    data, ticks = load_ticks(out)

    if len(ticks) < 1000:
        fail(PART, "1000 ticks", "%d ticks" % len(ticks))
    for row in ticks:
        for a in ASSETS:
            m = row["mid"].get(a)
            if not isinstance(m, (int, float)) or m <= 0:
                fail(PART, "a price for all three assets on every tick from tick one",
                     "tick %s %s price %r" % (row.get("t"), a, m))
            tr = row["trust"].get(a)
            if not isinstance(tr, (int, float)) or tr < 0 or tr > 1:
                fail(PART, "a trust reading from 0 to 1 for each asset on every tick",
                     "tick %s %s trust %r" % (row.get("t"), a, tr))
        seen = [o["asset"] for o in row["orders"]]
        if len(seen) != len(set(seen)):
            fail(PART, "at most one order per asset per tick", "tick %s orders for %s" % (row.get("t"), seen))
    bad = holdings_problem(ticks)
    if bad:
        fail(PART, "holdings from 0 to 100 at all times", bad)
    if abs(ticks[0]["equity"] - START_CASH) > START_CASH * 0.01:
        fail(PART, "a start near $100,000", "first equity %r" % ticks[0]["equity"])

    headlines = [row["headline"] for row in ticks if row.get("headline")]
    if not headlines:
        fail(PART, "at least one headline text reaching the bot", "no headline in %d ticks" % len(ticks))

    counts = {}
    for a in ASSETS:
        buys = sum(1 for row in ticks for f in row["fills"] if f["asset"] == a and f["side"] == "buy")
        sells = sum(1 for row in ticks for f in row["fills"] if f["asset"] == a and f["side"] == "sell")
        counts[a] = (buys, sells)
        if buys < 1 or sells < 1:
            fail(PART, "at least one filled buy and one filled sell in each asset",
                 "%s buys %d sells %d" % (a, buys, sells))

    ok(PART, "%d ticks from %s, fills buy/sell %s, %d headlines (first: %r), final $%.2f" % (
        len(ticks), data.get("source"), " ".join("%s %d/%d" % (a, counts[a][0], counts[a][1]) for a in ASSETS),
        len(headlines), headlines[0][:60], ticks[-1]["equity"]))
