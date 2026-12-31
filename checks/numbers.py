"""numbers: docs/results.json holds the checks-on versus checks-off table, and a recount matches it.

Run: python3.9 checks/numbers.py

docs/results.json, written by `python3.9 scripts/bench.py`:

{"command": "python3.9 scripts/bench.py",
 "versions_tried": 3,
 "tuned": {"MANGOES": {"band": 1.5, "patience": 40}, "NOVA": {...}, "OIL": {...}},   two numbers per asset at most
 "tuning_seeds": [1, 2, 3],
 "batches": {
   "hold":      {"source": "plain words", "on": SUMMARY, "off": SUMMARY, "false_veto_rate": 0.04, "rows": ROWS},
   "mangoes90": {"source": "...", "on": SUMMARY, "off": SUMMARY, "ticks_to_fire": 61.0, "rows": ROWS},
   "nova_flat": {... same ...},
   "oil_mute":  {... same ...}}}

SUMMARY = {"mean_profit": dollars, "return_over_std": per-tick mean / std, "worst_drawdown_pct": percent,
           "share_profitable": 0..1}
ROWS    = [{"seed": 1001, "on_profit": 12.3, "off_profit": -40.0}, ...]

"hold" needs 100 or more seeds, none of them in tuning_seeds. Each broken batch needs 20 or more.
"""
import json
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import ROOT, START_CASH, fail, ok, run_kit, load_ticks

PART = "numbers"
BROKEN = ("mangoes90", "nova_flat", "oil_mute")
METRICS = ("mean_profit", "return_over_std", "worst_drawdown_pct", "share_profitable")

path = os.path.join(ROOT, "docs", "results.json")
if not os.path.isfile(path):
    fail(PART, "docs/results.json from `python3.9 scripts/bench.py` with checks on and off on 100 or more unseen markets",
         "no docs/results.json, nothing has been measured")
with open(path) as f:
    res = json.load(f)

batches = res.get("batches", {})
for name in ("hold",) + BROKEN:
    b = batches.get(name)
    if not b:
        fail(PART, "batches hold, mangoes90, nova_flat, oil_mute", "no batch %r" % name)
    need = 100 if name == "hold" else 20
    seeds = [r["seed"] for r in b.get("rows", [])]
    if len(set(seeds)) < need:
        fail(PART, "%d or more different markets in batch %s" % (need, name), "%d" % len(set(seeds)))
    for side in ("on", "off"):
        for m in METRICS:
            if not isinstance(b.get(side, {}).get(m), (int, float)):
                fail(PART, "a number for %s.%s.%s" % (name, side, m), repr(b.get(side, {}).get(m)))
        profits = [r[side + "_profit"] for r in b["rows"]]
        mean = sum(profits) / len(profits)
        share = sum(1 for p in profits if p > 0) / float(len(profits))
        if abs(mean - b[side]["mean_profit"]) > 0.01 or abs(share - b[side]["share_profitable"]) > 0.001:
            fail(PART, "%s.%s summary to equal its own rows (mean %.2f, share %.3f)" % (name, side, mean, share),
                 "mean %r, share %r" % (b[side]["mean_profit"], b[side]["share_profitable"]))
    if name == "hold":
        if not isinstance(b.get("false_veto_rate"), (int, float)):
            fail(PART, "hold.false_veto_rate, how often a check fired on a market where the story held",
                 repr(b.get("false_veto_rate")))
        reused = sorted(set(seeds) & set(res.get("tuning_seeds", [])))
        if reused:
            fail(PART, "no held-out market used for tuning", "shared seeds %s" % reused[:10])
    elif not isinstance(b.get("ticks_to_fire"), (int, float)):
        fail(PART, "%s.ticks_to_fire" % name, repr(b.get("ticks_to_fire")))

if not isinstance(res.get("versions_tried"), int) or res["versions_tried"] < 1:
    fail(PART, "versions_tried, the count of bot versions scored on the tuning batch", repr(res.get("versions_tried")))
for asset, knobs in res.get("tuned", {}).items():
    if len(knobs) > 2:
        fail(PART, "two tuned numbers per asset at most", "%s has %d: %s" % (asset, len(knobs), sorted(knobs)))
if sorted(res.get("tuned", {})) != ["MANGOES", "NOVA", "OIL"]:
    fail(PART, "tuned numbers listed for MANGOES, NOVA and OIL", sorted(res.get("tuned", {})))

# Recount: play a few of the listed markets again and compare to the cent.
rng = random.Random()
picks = [("hold", r) for r in rng.sample(batches["hold"]["rows"], 2)]
picks.append((rng.choice(BROKEN), None))
picks[-1] = (picks[-1][0], rng.choice(batches[picks[-1][0]]["rows"]))
with tempfile.TemporaryDirectory() as tmp:
    for name, row in picks:
        for side in ("on", "off"):
            out = os.path.join(tmp, "%s-%s-%s.json" % (name, row["seed"], side))
            rc, text = run_kit(out, seed=row["seed"], market=name, checks=side, timeout=25)
            if rc != 0:
                fail(PART, "market %s seed %s checks %s to replay" % (name, row["seed"], side),
                     "exit %s: %s" % (rc, text[-200:]))
            profit = load_ticks(out)[1][-1]["equity"] - START_CASH
            if abs(profit - row[side + "_profit"]) > 0.01:
                fail(PART, "replayed profit to equal the table for %s seed %s checks %s (%.2f)" % (
                    name, row["seed"], side, row[side + "_profit"]), "%.2f" % profit)

h = batches["hold"]
worst_off = max(batches[n]["off"]["worst_drawdown_pct"] for n in BROKEN)
worst_on = max(batches[n]["on"]["worst_drawdown_pct"] for n in BROKEN)
ok(PART, "hold n=%d mean profit off $%.2f on $%.2f, false veto %.3f; broken stories worst drop off %.2f%% on %.2f%%; "
   "%d versions tried; %d markets replayed and matched" % (
       len(h["rows"]), h["off"]["mean_profit"], h["on"]["mean_profit"], h["false_veto_rate"],
       worst_off, worst_on, res["versions_tried"], len(picks)))
