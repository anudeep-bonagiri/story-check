"""Try values for the bot's numbers on practice markets 1 to 60, one number at a time.
MANGOES_PULL is not here: it is measured by scripts/measure_stories.py. The OIL step is held still here.
How it moves when a rival is in the match is set by scripts/tune_line.py.

  python3.9 scripts/tune.py [--workers 6]

Writes docs/tuning.json: every version tried and what it earned. These seeds are for tuning only.
scripts/bench.py scores the final bot on other seeds. The rule for picking, fixed before the run:
take the value with the highest mean profit, unless a neighbour is within two standard errors of it
on the same markets and has a smaller worst drop. Then take the neighbour.
"""
import argparse
import json
import math
import multiprocessing
import os

from markets import ROOT, mean, play

SEEDS = list(range(1, 61))
EARLIER = 55             # versions scored on practice markets before this grid: by hand, two first grids, four check settings
GRID = [("MANGOES_CROSS", (0.0, 0.02, 0.044, 0.08, 0.15)),
        ("NOVA_KEEP", (0.5, 0.62, 0.72, 0.8)), ("NOVA_CROSS", (0.0, 0.03, 0.06, 0.1, 0.15)),
        ("OIL_CAP", (20, 40, 60, 80, 100)), ("OIL_STEP", (0.01, 0.04, 0.08, 0.12))]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    workers = p.parse_args().workers
    now, tried = {}, []
    with multiprocessing.Pool(workers) as pool:
        def score(change):
            rows = pool.map(play, [("hold", s, True, dict(change, LEARN_STEP=False)) for s in SEEDS], chunksize=2)
            out = {"change": dict(change), "mean_profit": round(mean(rows, "profit"), 2),
                   "return_over_std": round(mean(rows, "ratio"), 4),
                   "worst_drawdown_pct": round(max(r["drawdown"] for r in rows), 3),
                   "kit_score": round(mean(rows, "score"), 2)}
            tried.append(out)
            return out, [r["profit"] for r in rows]

        for name, values in GRID:
            print(name)
            results = [(v,) + score(dict(now, **{name: v})) for v in values]
            best = max(results, key=lambda r: r[1]["mean_profit"])
            for r in results:
                gap = [b - x for b, x in zip(best[2], r[2])]
                m = sum(gap) / len(gap)
                se = math.sqrt(sum((g - m) ** 2 for g in gap) / (len(gap) - 1) / len(gap))
                print("  %-6s $%8.2f  return/std %.4f  worst drop %.2f%%  kit score %.1f  behind best $%.0f +/- %.0f" % (
                    r[0], r[1]["mean_profit"], r[1]["return_over_std"], r[1]["worst_drawdown_pct"],
                    r[1]["kit_score"], m, 2 * se))
                if m <= 2 * se and r[1]["worst_drawdown_pct"] < best[1]["worst_drawdown_pct"]:
                    r[1]["close"] = True
            near = [r for r in results if r[1].pop("close", False)]
            pick = min(near, key=lambda r: r[1]["worst_drawdown_pct"]) if near else best
            now[name] = pick[0]
            print("  -> %s" % pick[0])
    with open(os.path.join(ROOT, "docs", "tuning.json"), "w") as f:
        json.dump({"command": "python3.9 scripts/tune.py", "seeds": SEEDS, "versions_tried": len(tried) + EARLIER,
                   "picked": now, "tried": tried}, f, indent=1)
    print("%d versions tried on %d practice markets. Picked %s" % (len(tried) + EARLIER, len(SEEDS), now))


if __name__ == "__main__":
    main()
