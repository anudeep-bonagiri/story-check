"""Does it pay to wait before buying back what a check sold? Writes docs/buy_back.json.

  python3.9 scripts/buy_back.py [--workers 6]        about 20 seconds

The same bot twice, checks on in both: with the rule (after a check says none, buy back only when trust
is above two thirds) and without it. The plan and the pass marks were written first: docs/TEST_PLAN.md,
"Buying back after a check sold out".
"""
import argparse
import json
import math
import multiprocessing
import os

from markets import ROOT, mean, play

SEEDS = {"hold": range(21001, 21201), "mangoes90": range(22001, 22101), "nova_flat": range(23001, 23101)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    out = {"command": "python3.9 scripts/buy_back.py", "batches": {}}
    with multiprocessing.Pool(p.parse_args().workers) as pool:
        for name, seeds in SEEDS.items():
            both = pool.map(play, [(name, s, True, {"WAIT_BACK": rule}) for rule in (True, False) for s in seeds], chunksize=4)
            rule, none = both[:len(seeds)], both[len(seeds):]
            gap = [x["profit"] - y["profit"] for x, y in zip(rule, none)]
            m = sum(gap) / len(gap)
            sd = math.sqrt(sum((g - m) ** 2 for g in gap) / (len(gap) - 1))
            out["batches"][name] = {
                "matches": len(seeds), "first_seed": seeds[0],
                "profit_with_rule": round(mean(rule, "profit"), 2), "profit_without": round(mean(none, "profit"), 2),
                "gain": round(m, 2), "gain_plus_minus": round(1.96 * sd / math.sqrt(len(gap)), 2),
                "better_in": sum(g > 0 for g in gap), "worse_in": sum(g < 0 for g in gap),
                "mean_drawdown_pct": [round(mean(rule, "drawdown"), 3), round(mean(none, "drawdown"), 3)]}
    b = out["batches"]
    broken = [b["mangoes90"], b["nova_flat"]]
    out["marks"] = {
        "1. both broken markets: at least as much profit with the rule, and more on at least one":
            all(x["gain"] >= 0 for x in broken) and any(x["gain"] > 0 for x in broken),
        "2. both broken markets: mean drop at most 0.01 points larger":
            all(x["mean_drawdown_pct"][0] - x["mean_drawdown_pct"][1] <= 0.01 for x in broken),
        "3. the kit's own market: the rule costs at most $20 a match": b["hold"]["gain"] >= -20}
    with open(os.path.join(ROOT, "docs", "buy_back.json"), "w") as f:
        json.dump(out, f, indent=1)
    for name, x in b.items():
        print("%-10s %3d matches  with the rule $%5.0f  without $%5.0f  gain %+4.0f +/- %3.0f  better in %d, worse in %d  "
              "drop %.3f%% / %.3f%%" % (name, x["matches"], x["profit_with_rule"], x["profit_without"], x["gain"],
                                       x["gain_plus_minus"], x["better_in"], x["worse_in"], *x["mean_drawdown_pct"]))
    for mark, met in out["marks"].items():
        print("%s  %s" % ("MET   " if met else "MISSED", mark))


if __name__ == "__main__":
    main()
