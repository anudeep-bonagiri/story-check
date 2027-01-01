"""Rivals the OIL offer was never tuned against, and a simpler offer to beat. Writes docs/new_rivals.json.

  python3.9 scripts/new_rivals.py [--workers 6]        about two minutes

scripts/tune_line.py picked the settings of live_step() by playing the same four rivals that scripts/rivals.py
tests on, on other markets. So this plays rivals that had no part in it, next to those four. And it asks if
learning is needed at all: the same bot with one fixed offer, 5 cents inside the quote, on the same matches.
Written down before it was run: docs/TEST_PLAN.md, "Rivals it was not tuned on".
"""
import argparse
import json
import multiprocessing
import os

from markets import ROOT
from rivals import BOT, FIXED, NOW, OTHER, RIVALS, compare, play

NEW = {"ours at 5 cents": (BOT, dict(FIXED, OIL_STEP=0.05)), "ours at 6 cents": (BOT, dict(FIXED, OIL_STEP=0.06)),
       "ours at 8 cents": (BOT, dict(FIXED, OIL_STEP=0.08)),
       "another bot at 6 cents": (OTHER, {"STEP": {"MANGOES": 0.01, "NOVA": 0.01, "OIL": 0.06}})}
FIXED_5 = (BOT, dict(FIXED, OIL_STEP=0.05))
SEEDS, ALONE = range(64001, 64201), range(65001, 65201)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    out = {"command": "python3.9 scripts/new_rivals.py", "seeds": [SEEDS[0], SEEDS[-1]], "alone_seeds": [ALONE[0], ALONE[-1]], "duel": {}}
    with multiprocessing.Pool(p.parse_args().workers) as pool:
        for name, rival in list(RIVALS.items()) + list(NEW.items()):
            out["duel"][name] = {"tuned_against": name in RIVALS}
            for label, us in (("learns", NOW), ("fixed 5 cents", FIXED_5)):
                rows = pool.map(play, [(s, {"us": us, "rival": rival}, 12) for s in SEEDS], chunksize=5)
                x = out["duel"][name][label] = compare([r["us"] for r in rows], [r["rival"] for r in rows])
                print("%-23s %-13s ours $%5.0f  rival $%5.0f  gap %+5.0f +/- %3.0f  ahead in %5.1f%%" % (
                    name, label, x["ours"], x["rival"], x["gap"], x["gap_plus_minus"], 100 * x["share_ahead"]), flush=True)
        alone = [[r["us"] for r in pool.map(play, [(s, {"us": us}, 12) for s in ALONE], chunksize=5)] for us in (NOW, FIXED_5)]
    out["alone"] = compare(*alone)
    print("no rival: learns $%.0f, fixed 5 cents $%.0f, gap %+.0f +/- %.0f" % (
        out["alone"]["ours"], out["alone"]["rival"], out["alone"]["gap"], out["alone"]["gap_plus_minus"]))
    with open(os.path.join(ROOT, "docs", "new_rivals.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
