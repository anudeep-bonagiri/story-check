"""How big does a break have to be before the checks pay? Writes docs/how_big.json.

  python3.9 scripts/how_big.py [--workers 6]        about two minutes

scripts/bench.py breaks each story one way: MANGOES slides by $10, NOVA loses its whole trend. This plays
milder breaks. MANGOES slides to $97, $95, $94, $93, $92, $90 or $88. NOVA keeps 75, 50, 25 or 0 percent of
its trend from one tick to the next, or loses it in the middle of the match and not at the start. The same bot
on each market with checks on, with checks off, and with a plain stop in place of the checks: sell MANGOES
while it has been under $98 for 40 ticks in a row.
Written down before it was run: docs/TEST_PLAN.md, "How big a break".
"""
import argparse
import json
import math
import multiprocessing
import os

from markets import ROOT, mean, play

MARKETS = (["hold"] + ["mangoes%d" % d for d in (97, 95, 94, 93, 92, 90, 88)] + ["nova_keep%d" % k for k in (75, 50, 25, 0)]
           + ["nova_stop"])
SEEDS = range(24001, 24101)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    jobs = [(m, s, on, {}) for m in MARKETS for on in (True, False, "stop") for s in SEEDS]
    with multiprocessing.Pool(p.parse_args().workers) as pool:
        done = pool.map(play, jobs, chunksize=8)
    out, n = {"command": "python3.9 scripts/how_big.py", "seeds": [SEEDS[0], SEEDS[-1]], "markets": {}}, len(SEEDS)
    for i, name in enumerate(MARKETS):
        on, off, stop = (done[(3 * i + k) * n:(3 * i + k + 1) * n] for k in range(3))
        gap = [x["profit"] - y["profit"] for x, y in zip(on, off)]
        m = sum(gap) / n
        sd = math.sqrt(sum((g - m) ** 2 for g in gap) / (n - 1))
        out["markets"][name] = {
            "matches": n, "profit_on": round(mean(on, "profit"), 2), "profit_off": round(mean(off, "profit"), 2),
            "profit_plain_stop": round(mean(stop, "profit"), 2),
            "gain": round(m, 2), "gain_plus_minus": round(1.96 * sd / math.sqrt(n), 2),
            "better_in": sum(g > 0 for g in gap), "worse_in": sum(g < 0 for g in gap),
            "worst_drawdown_pct": [round(max(r["drawdown"] for r in on), 3), round(max(r["drawdown"] for r in off), 3)],
            "mean_drawdown_pct": [round(mean(on, "drawdown"), 3), round(mean(off, "drawdown"), 3)]}
        x = out["markets"][name]
        print("%-12s checks off $%5.0f  on $%5.0f  plain stop $%5.0f  the checks add %+5.0f +/- %3.0f  better in %2d, worse in %2d  mean drop %.2f%% / %.2f%%" % (
            name, x["profit_off"], x["profit_on"], x["profit_plain_stop"], x["gain"], x["gain_plus_minus"], x["better_in"], x["worse_in"],
            x["mean_drawdown_pct"][1], x["mean_drawdown_pct"][0]))
    with open(os.path.join(ROOT, "docs", "how_big.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
