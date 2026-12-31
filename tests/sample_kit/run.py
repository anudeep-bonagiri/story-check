"""SAMPLE stand-in runner. Made-up prices. Tests only. Not the QuantHacks kit."""
import argparse
import importlib.util
import random

ASSETS = ("MANGOES", "NOVA", "OIL")
FEE = 0.01

p = argparse.ArgumentParser()
p.add_argument("--bot", required=True)
p.add_argument("--seed", type=int, default=1)
p.add_argument("--ticks", type=int, default=1000)
a = p.parse_args()

spec = importlib.util.spec_from_file_location("sample_bot", a.bot)
bot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bot)

rng = random.Random(a.seed)
px = {"MANGOES": 100.0, "NOVA": 50.0, "OIL": 75.0}
cash, hold, trend, push = 100000.0, dict((s, 0) for s in ASSETS), 0.05, 0.0
for t in range(1, a.ticks + 1):
    headline = None
    if t % 90 == 30:
        big = rng.random() < 0.5
        headline = "SAMPLE: %s shipping delays hit oil supply" % ("Major" if big else "Minor")
        push = 0.25 if big else 0.1
    if t % 120 == 0:
        trend = -trend
    px["MANGOES"] += 0.05 * (100.0 - px["MANGOES"]) + rng.gauss(0, 0.6)
    px["NOVA"] = max(1.0, px["NOVA"] + trend + rng.gauss(0, 0.15))
    px["OIL"] = max(1.0, px["OIL"] + push + rng.gauss(0, 0.2))
    push *= 0.9
    quotes = dict((s, {"bid": round(px[s] - 0.05, 2), "ask": round(px[s] + 0.05, 2)}) for s in ASSETS)
    state = {"tick": t, "quotes": quotes, "headline": headline, "cash": cash, "holdings": dict(hold)}
    done = set()
    for o in bot.trade(state) or []:
        s, qty = o["asset"], int(o["qty"])
        if s in done or s not in quotes or qty <= 0:
            continue
        done.add(s)
        if o["side"] == "buy" and o["price"] >= quotes[s]["ask"] and hold[s] + qty <= 100:
            hold[s] += qty
            cash -= qty * (quotes[s]["ask"] + FEE)
        elif o["side"] == "sell" and o["price"] <= quotes[s]["bid"] and hold[s] - qty >= 0:
            hold[s] -= qty
            cash += qty * (quotes[s]["bid"] - FEE)
print("SAMPLE run finished, final value %.2f (made-up prices, not a result)" % (
    cash + sum(hold[s] * px[s] for s in ASSETS)))
