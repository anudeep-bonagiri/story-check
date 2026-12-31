"""How often does a check cut a size when nothing is wrong? The kit's own market, 2,000 fresh matches.

  python3.9 scripts/false_alarms.py [--workers 6]        under a minute

Run after the planned test, because 200 matches is a small sample for a rate. Writes docs/false_alarms.json.
"""
import argparse
import json
import math
import multiprocessing
import os

from markets import ROOT, play

SEEDS = range(10001, 12001)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    with multiprocessing.Pool(p.parse_args().workers) as pool:
        rows = pool.map(play, [("hold", s, True, {}) for s in SEEDS], chunksize=10)
    n = float(len(rows))
    rate = sum(any(r["cut"].values()) for r in rows) / n
    out = {"command": "python3.9 scripts/false_alarms.py", "matches": len(rows), "first_seed": SEEDS[0], "rate": rate,
           "plus_minus": round(1.96 * math.sqrt(rate * (1 - rate) / n), 4),
           "by_asset": dict((a, sum(r["cut"][a] > 0 for r in rows) / n) for a in rows[0]["cut"]),
           "share_of_ticks_cut": dict((a, round(sum(r["cut"][a] for r in rows) / n / 1000, 5)) for a in rows[0]["cut"])}
    with open(os.path.join(ROOT, "docs", "false_alarms.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("a check cut a size by mistake in %.1f%% (+/- %.1f) of %d normal matches: %s" % (
        100 * rate, 100 * out["plus_minus"], n, ", ".join("%s %.1f%%" % (a, 100 * v) for a, v in out["by_asset"].items())))
    print("share of all ticks spent at a smaller size: " + ", ".join(
        "%s %.2f%%" % (a, 100 * v) for a, v in out["share_of_ticks_cut"].items()))


if __name__ == "__main__":
    main()
