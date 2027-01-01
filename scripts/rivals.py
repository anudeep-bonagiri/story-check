"""Our bot in the same match as strong rivals, on markets nobody tuned on. Writes docs/rivals.json.

  python3.9 scripts/rivals.py [--workers 6]        about a minute with 8 workers
  python3.9 scripts/rivals.py --trace 61001        one match against the different bot, tick by tick:
                                                   what our bot believed about a rival in front. Writes docs/in_front.json.

The plan and the pass marks were written first: docs/TEST_PLAN.md, "Rivals in the same match".
Every match is played twice on the same seed: once with the bot as it was (OIL always one cent inside
the quote), once with the bot as it is now. Same prices, same rival, same 12 demo teams.
"""
import argparse
import json
import math
import multiprocessing
import os
from types import ModuleType

from markets import ROOT, mean
from arena.engine import Match          # the kit, found by markets.py
from arena.players import roster        # the kit

BOT = os.path.join(ROOT, "bot.py")
OTHER = os.path.join(ROOT, "scripts", "rival_bot.py")
FIXED = {"LEARN_STEP": False}            # our rules, with one OIL step for the whole match
RIVALS = {"ours at 2 cents": (BOT, dict(FIXED, OIL_STEP=0.02)), "ours at 3 cents": (BOT, dict(FIXED, OIL_STEP=0.03)),
          "ours at 4 cents": (BOT, dict(FIXED, OIL_STEP=0.04)), "another bot at 3 cents": (OTHER, {})}
BEFORE, NOW = (BOT, dict(FIXED, OIL_STEP=0.01)), (BOT, {})
SEEDS = {"duel": range(61001, 61401), "alone": range(62001, 62201), "field": range(63001, 63101)}


def load(entry):
    """A fresh copy of a bot file, as the kit loads it, with some of its numbers changed."""
    path, change = entry
    mod = ModuleType("team")
    mod.__file__ = path
    with open(path, "rb") as f:
        exec(compile(f.read(), path, "exec"), mod.__dict__)
    mod.__dict__.update(change)
    if "reset" in mod.__dict__:
        mod.reset()                      # the bot's memory starts from the changed numbers
    return mod.trade


def play(job):
    """One match. job = (seed, {name: entry}, demo teams). Returns each named bot's own numbers."""
    seed, entries, demos = job
    players = roster((), demos) if demos else {}
    players.update((name, load(e)) for name, e in entries.items())
    game = Match(players, seed, 1000)
    moves = dict((n, []) for n in entries)
    for _ in range(game.length):
        before = dict((n, game.accounts[n].equity) for n in entries)
        game.step()
        for n in entries:
            moves[n].append((game.accounts[n].equity - before[n]) / 100.0)
    out = {}
    for n in entries:
        a, m = game.accounts[n], sum(moves[n]) / len(moves[n])
        if a.error:
            raise RuntimeError("seed %s %s: %s" % (seed, n, a.error))
        sd = math.sqrt(sum((x - m) ** 2 for x in moves[n]) / len(moves[n]))
        out[n] = {"profit": sum(moves[n]), "ratio": m / sd if sd else 0.0, "drawdown": 100 * a.drawdown}
    return out


def trace(seed, path=os.path.join(ROOT, "docs", "in_front.json")):
    """One match with the different bot in it. Each tick: our belief that a rival is in front, and our offer."""
    players = roster((), 12)
    players.update(us=load(NOW), rival=load(RIVALS["another bot at 3 cents"]))
    game, read, rows = Match(players, seed, 1000), players["us"].__globals__["READ"], []
    for t in range(1, game.length + 1):
        game.step()
        rows.append({"t": t, "in_front": read["OIL"].get("in_front"), "cents_inside": read["OIL"].get("inside"),
                     "oil_held": game.accounts["us"].positions["OIL"]})
    out = {"command": "python3.9 scripts/rivals.py --trace %d" % seed, "seed": seed,
           "rival": "scripts/rival_bot.py, always 3 cents inside the OIL quote", "demo_teams": 12,
           "profit": {"ours": (game.accounts["us"].equity - 10000000) / 100.0,
                      "rival": (game.accounts["rival"].equity - 10000000) / 100.0}, "ticks": rows}
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    for t in (1, 50, 100, 200, 400, 700, 1000):
        r = rows[t - 1]
        print("tick %4d: a rival is in front with belief %s, our offer is %s cents inside" % (t, r["in_front"], r["cents_inside"]))
    print("profit: ours $%.0f, the rival $%.0f. Every tick saved in docs/in_front.json" % (out["profit"]["ours"], out["profit"]["rival"]))


def compare(us, them):
    """Our rows against the rival's on the same seeds."""
    gap = [a["profit"] - b["profit"] for a, b in zip(us, them)]
    m = sum(gap) / len(gap)
    return {"matches": len(gap), "ours": round(mean(us, "profit"), 2), "rival": round(mean(them, "profit"), 2),
            "gap": round(m, 2), "gap_plus_minus": round(1.96 * math.sqrt(sum((g - m) ** 2 for g in gap) / (len(gap) - 1) / len(gap)), 2),
            "share_ahead": sum(g > 0 for g in gap) / float(len(gap)),
            "ratio": [round(mean(us, "ratio"), 4), round(mean(them, "ratio"), 4)],
            "mean_drawdown_pct": [round(mean(us, "drawdown"), 3), round(mean(them, "drawdown"), 3)]}


def main(seeds=SEEDS, path=os.path.join(ROOT, "docs", "rivals.json"), now=NOW, workers=6):
    out = {"command": "python3.9 scripts/rivals.py", "seeds": dict((k, [v[0], v[-1]]) for k, v in seeds.items()),
           "duel": {}, "field": {}}
    with multiprocessing.Pool(workers) as pool:
        run = lambda which, entries, demos: pool.map(play, [(s, entries, demos) for s in seeds[which]], chunksize=5)
        for name, rival in RIVALS.items():
            out["duel"][name] = {}
            for label, us in (("before", BEFORE), ("now", now)):
                rows = run("duel", {"us": us, "rival": rival}, 12)
                out["duel"][name][label] = compare([r["us"] for r in rows], [r["rival"] for r in rows])
        alone = dict((label, [r["us"] for r in run("alone", {"us": us}, 12)]) for label, us in (("before", BEFORE), ("now", now)))
        out["alone"] = compare(alone["now"], alone["before"])
        for label, us in (("before", BEFORE), ("now", now)):      # six strong bots, no demo teams. No pass mark.
            entries = dict(RIVALS, us=us, **{"ours at 1 cent": BEFORE})
            rows = run("field", entries, 0)
            out["field"][label] = dict((n, round(sum(r[n]["profit"] for r in rows) / len(rows), 2)) for n in entries)
    a = out["alone"]
    out["marks"] = {
        "1. ahead of every rival, on average and in at least half the matches":
            all(d["now"]["gap"] > 0 and d["now"]["share_ahead"] >= 0.5 for d in out["duel"].values()),
        "2. alone: at most $200 less than before, mean drop at most 0.05 points larger":
            a["gap"] >= -200 and a["mean_drawdown_pct"][0] - a["mean_drawdown_pct"][1] <= 0.05}
    if path:
        with open(path, "w") as f:
            json.dump(out, f, indent=1)
    for name, d in out["duel"].items():
        for label in ("before", "now"):
            x = d[label]
            print("%-23s %-6s ours $%5.0f  rival $%5.0f  gap %+5.0f +/- %3.0f  ahead in %5.1f%%  drop %.2f%% / %.2f%%" % (
                name, label, x["ours"], x["rival"], x["gap"], x["gap_plus_minus"], 100 * x["share_ahead"], *x["mean_drawdown_pct"]))
    print("alone: now $%.0f, before $%.0f, gap %+.0f +/- %.0f, drop %.3f%% / %.3f%%" % (
        a["ours"], a["rival"], a["gap"], a["gap_plus_minus"], *a["mean_drawdown_pct"]))
    for label, f in out["field"].items():
        print("six strong bots, %-6s: %s" % (label, ", ".join("%s $%.0f" % (n, p) for n, p in sorted(f.items(), key=lambda x: -x[1]))))
    for mark, met in out["marks"].items():
        print("%s  %s" % ("MET   " if met else "MISSED", mark))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--trace", type=int, metavar="SEED")
    a = p.parse_args()
    trace(a.trace) if a.trace else main(workers=a.workers)
