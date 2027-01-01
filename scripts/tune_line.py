"""Settings for "is our OIL order still first in line?", on practice markets 1 to 60 only.

  python3.9 scripts/tune_line.py [--workers 6]

Each version plays the four rivals of scripts/rivals.py in a shared match, and one match with no rival.
The rule for picking: the largest of (smallest lead over any of the four rivals) minus (what the version
gives up when there is no rival). It replaced a first rule, "ahead of every rival in 66% of matches",
which no version met on these 60 markets. Writes docs/tuning_line.json.
"""
import argparse
import json
import multiprocessing
import os

from markets import ROOT, mean
from rivals import BEFORE, BOT, RIVALS, compare, play

SEEDS = range(1, 61)
EARLIER = 24             # versions scored before this grid: 12 with running averages, 12 that left out the rival's income
GRID = [{"ALONE": a, "RETHINK": r, "RANK": k} for a, r, k in
        ((0.6, 0.005, 1.0), (0.8, 0.005, 1.0), (0.6, 0.002, 1.0), (0.8, 0.002, 1.0), (0.6, 0.002, 0.5), (0.9, 0.002, 1.0))]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    tried, n = [], len(SEEDS)
    with multiprocessing.Pool(p.parse_args().workers) as pool:
        def rows(us):
            jobs = [(s, {"us": us, "rival": r}, 12) for r in RIVALS.values() for s in SEEDS] + [(s, {"us": us}, 12) for s in SEEDS]
            got = pool.map(play, jobs, chunksize=4)
            duels = [got[i * n:(i + 1) * n] for i in range(len(RIVALS))]
            return [compare([r["us"] for r in d], [r["rival"] for r in d]) for d in duels], mean([r["us"] for r in got[-n:]], "profit")
        before = rows(BEFORE)[1]
        for change in GRID:
            duels, alone = rows((BOT, change))
            tried.append({"change": change, "gap": dict((name, d["gap"]) for name, d in zip(RIVALS, duels)),
                          "share_ahead": dict((name, round(d["share_ahead"], 4)) for name, d in zip(RIVALS, duels)),
                          "alone_cost": round(before - alone, 2)})
            print("%-50s %s  costs $%.0f with no rival" % (change, "  ".join("%+4.0f/%.0f%%" % (d["gap"], 100 * d["share_ahead"]) for d in duels),
                                                          before - alone), flush=True)
    pick = max(tried, key=lambda t: min(t["gap"].values()) - t["alone_cost"])["change"]
    with open(os.path.join(ROOT, "docs", "tuning_line.json"), "w") as f:
        json.dump({"command": "python3.9 scripts/tune_line.py", "seeds": [SEEDS[0], SEEDS[-1]],
                   "versions_tried": len(tried) + EARLIER, "picked": pick, "tried": tried}, f, indent=1)
    print("picked %s" % pick)


if __name__ == "__main__":
    main()
