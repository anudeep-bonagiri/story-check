"""The same bot with its checks on and off, on markets nobody tuned on. Writes docs/results.json.

  python3.9 scripts/bench.py [--workers 6]        about 30 seconds

The plan and the pass marks were written first: docs/TEST_PLAN.md.
"""
import argparse
import json
import math
import multiprocessing
import os

from markets import KIT, ROOT, SOURCE, match, mean, play

SEEDS = {"hold": range(5001, 5201), "mangoes90": range(6001, 6101),
         "nova_flat": range(7001, 7101), "oil_mute": range(8001, 8101)}
# 1001 to 4100 were used for the bot before it learned its OIL step. Those results are in git, commit 58d44e0.
WATCHED = {"mangoes90": "MANGOES", "nova_flat": "NOVA", "oil_mute": "OIL"}
SELLS_OUT = ("mangoes90", "nova_flat")      # a failed OIL check halves the size, it never sells out


def starter(seed):
    """The kit's own example bot on the same market, as the simpler thing to beat."""
    game = match("hold", seed, [os.path.join(KIT, "bots", "starter.py")])
    for _ in range(game.length):
        game.step()
    row = next(r for r in game.standings() if r["name"] == "starter")
    return {"profit": row["pnl"], "drawdown": row["dd"], "score": row["score"]}


def summary(rows):
    return {"mean_profit": mean(rows, "profit"), "return_over_std": round(mean(rows, "ratio"), 4),
            "kit_ratio": round(mean(rows, "kit_ratio"), 3),
            "worst_drawdown_pct": round(max(r["drawdown"] for r in rows), 3),
            "mean_drawdown_pct": round(mean(rows, "drawdown"), 3),
            "share_profitable": sum(r["profit"] > 0 for r in rows) / float(len(rows)),
            "worst_profit": min(r["profit"] for r in rows), "kit_score": round(mean(rows, "score"), 2)}


def gain(on, off):
    """What the checks add per match on the same seeds: the mean, its 95% range, and how often it is more."""
    gap = [x["profit"] - y["profit"] for x, y in zip(on, off)]
    m = sum(gap) / len(gap)
    sd = math.sqrt(sum((g - m) ** 2 for g in gap) / (len(gap) - 1))
    return {"mean": round(m, 2), "plus_minus": round(1.96 * sd / math.sqrt(len(gap)), 2),
            "better_in": sum(g > 0 for g in gap), "worse_in": sum(g < 0 for g in gap)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    workers = p.parse_args().workers
    with open(os.path.join(ROOT, "docs", "tuning.json")) as f:
        tuning = json.load(f)
    with open(os.path.join(ROOT, "docs", "tuning_line.json")) as f:
        line = json.load(f)
    import bot
    batches = {}
    with multiprocessing.Pool(workers) as pool:
        for name, seeds in SEEDS.items():
            both = pool.map(play, [(name, s, on, {}) for on in (True, False) for s in seeds], chunksize=4)
            on, off = both[:len(seeds)], both[len(seeds):]
            b = {"source": SOURCE[name], "on": summary(on), "off": summary(off), "gain": gain(on, off),
                 "rejects": sum(r["rejects"] for r in on + off),
                 "rows": [{"seed": x["seed"], "on_profit": x["profit"], "off_profit": y["profit"],
                           "on_drawdown": round(x["drawdown"], 3), "off_drawdown": round(y["drawdown"], 3)}
                          for x, y in zip(on, off)]}
            if name == "hold":
                b["false_veto_rate"] = sum(any(r["cut"].values()) for r in on) / float(len(on))
                b["false_veto_by_asset"] = dict((a, sum(r["cut"][a] > 0 for r in on) / float(len(on)))
                                                for a in on[0]["cut"])
            else:
                fired = [r["fired"] for r in on if r["fired"] is not None]
                b["fired_in"] = len(fired) / float(len(on))
                b["ticks_to_fire"] = sum(fired) / float(len(fired)) if fired else None
                if name in SELLS_OUT:                    # the first tick the check says none and none is held
                    gone = [r["out"] for r in on if r["out"] is not None]
                    b["out_in"] = len(gone) / float(len(on))
                    b["ticks_to_out"] = sum(gone) / float(len(gone)) if gone else None
            batches[name] = b
        base = pool.map(starter, SEEDS["hold"], chunksize=4)
    out = {"command": "python3.9 scripts/bench.py", "versions_tried": tuning["versions_tried"] + line["versions_tried"],
           "tuned": {"MANGOES": {"pull": bot.MANGOES_PULL, "cross": bot.MANGOES_CROSS},
                     "NOVA": {"keep": bot.NOVA_KEEP, "cross": bot.NOVA_CROSS},
                     "OIL": {"cap": bot.OIL_CAP, "step": bot.OIL_STEP}},
           "check_settings": {"watch": bot.WATCH, "doubt": bot.DOUBT, "broken": bot.BROKEN,
                              "nova_memory": bot.NOVA_MEMORY, "nova_full": bot.NOVA_FULL, "jump": bot.JUMP,
                              "brake_drop": bot.BRAKE_DROP},
           "line_settings": {"fills": bot.FILLS, "alone": bot.ALONE, "rethink": bot.RETHINK, "rank": bot.RANK},
           "tuning_seeds": tuning["seeds"],
           "starter_bot": {"mean_profit": mean(base, "profit"), "mean_drawdown_pct": round(mean(base, "drawdown"), 3),
                           "share_profitable": sum(r["profit"] > 0 for r in base) / float(len(base)),
                           "kit_score": round(mean(base, "score"), 2)},
           "matches": 2 * sum(len(b["rows"]) for b in batches.values()),
           "rejects": sum(b["rejects"] for b in batches.values()),
           "batches": batches}
    with open(os.path.join(ROOT, "docs", "results.json"), "w") as f:
        json.dump(out, f, indent=1)

    print("%-10s %7s  %21s  %15s  %13s  %17s  %17s  %s" % ("market", "matches", "mean profit off / on", "return/std",
                                                           "kit's ratio", "mean drop", "worst drop", "in profit"))
    for name, b in batches.items():
        x, y = b["off"], b["on"]
        print("%-10s %7d  %9.0f / %9.0f  %.4f / %.4f  %.2f / %.2f  %.2f%% / %.2f%%  %.2f%% / %.2f%%  %.0f%% / %.0f%%" % (
            name, len(b["rows"]), x["mean_profit"], y["mean_profit"], x["return_over_std"], y["return_over_std"],
            x["kit_ratio"], y["kit_ratio"],
            x["mean_drawdown_pct"], y["mean_drawdown_pct"], x["worst_drawdown_pct"], y["worst_drawdown_pct"],
            100 * x["share_profitable"], 100 * y["share_profitable"]))
    print("the kit's ratio is its own score for risk: profit divided by the square root of the sum of squared tick profits")
    for name, b in batches.items():
        g = b["gain"]
        print("%s: the checks add $%+.0f a match, +/- %.0f. More profit in %d of %d matches, less in %d" % (
            name, g["mean"], g["plus_minus"], g["better_in"], len(b["rows"]), g["worse_in"]))
    print("false alarms: a check cut a size in %.1f%% of the untouched markets %s" % (
        100 * batches["hold"]["false_veto_rate"], batches["hold"]["false_veto_by_asset"]))
    for name in WATCHED:
        print("%s: the %s check fired in %.0f%% of matches, %s ticks after the story broke on average" % (
            name, WATCHED[name], 100 * batches[name]["fired_in"],
            "%.0f" % batches[name]["ticks_to_fire"] if batches[name]["ticks_to_fire"] is not None else "no"))
    for name in SELLS_OUT:
        print("%s: the check said none and none was held in %.0f%% of matches, %s ticks after the story broke on average" % (
            name, 100 * batches[name]["out_in"],
            "%.0f" % batches[name]["ticks_to_out"] if batches[name]["ticks_to_out"] is not None else "no"))
    print("orders the kit rejected in all %d matches, checks on and off: %d" % (out["matches"], out["rejects"]))
    print("the kit's starter bot on the same untouched markets: mean profit $%.0f, kit score %.1f (ours %.1f)" % (
        out["starter_bot"]["mean_profit"], out["starter_bot"]["kit_score"], batches["hold"]["on"]["kit_score"]))


if __name__ == "__main__":
    main()
