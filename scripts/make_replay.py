"""Write site/replay.json: one test market played twice, checks on and checks off. Under a minute.

  python3.9 scripts/make_replay.py [--seed N]

Without --seed it takes the 100 mangoes90 matches in docs/results.json, keeps those with no mango headline
after the slide begins (a storm or a harvest would move the price for another reason), and plays the one
where the checks gained least.

It also writes the two other matches the page can play, each picked by a rule from the 100 matches of
scripts/how_big.py, and never by eye:
  site/replay-97.json      MANGOES slides to $97. The match whose gain from the checks is closest to the average of the 100
  site/replay-none.json    the kit's own market. Of the matches the checks did not change, the one closest to the average profit
"""
import argparse
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KEEP = {"on": ("t", "mid", "quote", "headline", "hold", "equity", "trust", "read", "orders", "fills"),
        "off": ("t", "mid", "hold", "equity", "trust", "fills")}


def quiet(seed):
    """No mango headline from the start of the slide to the end of the match."""
    from markets import broke_at, match
    game = match("mangoes90", seed, demos=1)
    seen = []
    for _ in range(game.length):
        game.step()
        if game.news and game.news[0][0] == game.tick:
            seen.append(game.news[0])
    return not any(e[1] == "MANGOES" and e[0] >= broke_at("mangoes90", seed) for e in seen)


def climb(ticks, at):
    """The mango check as a picture: the real price over its last 40 ticks, and where the price would be if the
    climb the rule counted on had come. The gap at the end is the "behind" the bot read on that tick."""
    import bot
    by = dict((row["t"], row) for row in ticks)
    last, short, out = None, 0.0, []
    for t in range(at - bot.WATCH, at + 1):
        mid = by[t]["mid"]["MANGOES"]
        if last is not None and not bot.about("MANGOES", [by[t]["headline"]] if by[t]["headline"] else []):
            short += bot.MANGOES_PULL * (100.0 / last - 1.0) - (mid - last) / last
        last = mid
        out.append([t, mid, round(mid + short * mid, 2)])
    read = by[at]["read"]["MANGOES"]["short"]
    if abs(out[-1][2] - mid - read) > 0.02:
        raise ValueError("the drawing says %.2f behind, the bot read %.2f" % (out[-1][2] - mid, read))
    return out


def record(market, seed, keep):
    """Play one match twice through run_kit.py and keep the named columns of each tick."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for checks in ("on", "off"):
            path = os.path.join(tmp, checks + ".json")
            subprocess.run([sys.executable, os.path.join(HERE, "run_kit.py"), "--market", market, "--seed", str(seed),
                            "--checks", checks, "--out", path], check=True, cwd=ROOT)
            with open(path) as f:
                run = json.load(f)
            out[checks] = {"kit": run["kit"], "ticks": [dict((k, row[k]) for k in keep[checks]) for row in run["ticks"]]}
            out["source"] = run["source"].rsplit(", checks", 1)[0] + ", 12 demo teams"
    return out


def mangoes_only(row):
    small = {"t": row["t"], "equity": row["equity"], "fills": [f for f in row["fills"] if f["asset"] == "MANGOES"]}
    for k in ("mid", "hold", "trust"):
        small[k] = {"MANGOES": row[k]["MANGOES"]}
    return small


def others():
    """The two other matches on the page. Returns what the 100 matches behind each one said."""
    from how_big import SEEDS
    from markets import broke_at, play
    with multiprocessing.Pool(6) as pool:
        done = pool.map(play, [(m, s, on, {}) for m in ("mangoes97", "hold") for s in SEEDS for on in (True, False)], chunksize=8)
    pairs = list(zip(done[::2], done[1::2]))
    small, none = pairs[:len(SEEDS)], pairs[len(SEEDS):]
    gain = lambda p: p[0]["profit"] - p[1]["profit"]
    average = sum(map(gain, small)) / len(small)
    same = [p for p in none if gain(p) == 0]
    usual = sum(p[1]["profit"] for p in none) / len(none)
    picks = {"97": ("mangoes97", min(small, key=lambda p: abs(gain(p) - average))[0]["seed"],
                    "Recorded match, test market I made: MANGOES slides to $97 and stays",
                    "Of 100 matches with a $3 slide, this is the one closest to the average, where the checks cost $%d." % round(-average)),
             "none": ("hold", min(same, key=lambda p: abs(p[1]["profit"] - usual))[0]["seed"],
                      "Recorded match, the event's own market: nothing breaks",
                      "In %d of 100 matches on the event's own market the checks changed nothing. This is one of them, the closest "
                      "to the average profit." % len(same))}
    for name, (market, seed, label, picked) in picks.items():
        run = record(market, seed, {"on": KEEP["off"], "off": KEEP["off"]})
        for side in ("on", "off"):
            run[side]["ticks"] = [mangoes_only(r) for r in run[side]["ticks"]]
        run.update(label=label, market=market, seed=seed, picked=picked, broke_at=broke_at(market, seed))
        with open(os.path.join(ROOT, "site", "replay-%s.json" % name), "w") as f:
            json.dump(run, f, separators=(",", ":"))
        print("site/replay-%s.json: %s, seed %d, final %s on, %s off" % (name, market, seed, run["on"]["ticks"][-1]["equity"], run["off"]["ticks"][-1]["equity"]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int)
    seed = p.parse_args().seed
    with open(os.path.join(ROOT, "docs", "results.json")) as f:
        results = json.load(f)
    rows = sorted(results["batches"]["mangoes90"]["rows"], key=lambda r: r["on_profit"] - r["off_profit"])
    calm = [r["seed"] for r in rows if quiet(r["seed"])]
    seed = seed or calm[0]
    from markets import broke_at
    out = {"label": "Recorded match, test market I made: MANGOES slides to $90 and stays", "market": "mangoes90", "seed": seed,
           "broke_at": broke_at("mangoes90", seed), "source": None,
           "picked": "Mango headlines move the price too, so I kept the matches with none once the slide began: %d of %d. This is the one "
                     "where the checks helped less." % (len(calm), len(rows))}
    out.update(record("mangoes90", seed, KEEP))
    held, sold = False, None                             # the tick of the order that sold the last MANGOES
    for row in out["on"]["ticks"]:
        if row["hold"]["MANGOES"]:
            held, sold = True, None
        elif held and sold is None:
            sold = row["t"] - 1
    out["climb"] = climb(out["on"]["ticks"], sold)
    out["bench"] = dict((name, {"matches": len(b["rows"]), "on": b["on"], "off": b["off"],
                                "ticks_to_fire": b.get("ticks_to_fire"), "false_veto_rate": b.get("false_veto_rate")})
                        for name, b in results["batches"].items())
    out["starter_bot"] = results["starter_bot"]
    with open(os.path.join(ROOT, "docs", "false_alarms.json")) as f:
        out["false_alarms"] = json.load(f)
    with open(os.path.join(ROOT, "docs", "rivals.json")) as f:
        rivals = json.load(f)
    duels = rivals["duel"].values()
    out["rivals"] = {"matches": sum(d["now"]["matches"] for d in duels), "rivals": len(duels),
                     "before": [min(d["before"]["share_ahead"] for d in duels), max(d["before"]["share_ahead"] for d in duels)],
                     "now": [min(d["now"]["share_ahead"] for d in duels), max(d["now"]["share_ahead"] for d in duels)],
                     "alone_cost": -rivals["alone"]["gap"]}
    with open(os.path.join(ROOT, "docs", "new_rivals.json")) as f:
        fresh = [d for d in json.load(f)["duel"].values() if not d["tuned_against"]]
    for key, label in (("new_learns", "learns"), ("new_fixed", "fixed 5 cents")):
        shares = [d[label]["share_ahead"] for d in fresh]
        out["rivals"][key] = [min(shares), max(shares)]
    with open(os.path.join(ROOT, "docs", "how_big.json")) as f:
        big = json.load(f)["markets"]
    out["slides"] = [{"to": int(k[7:]), "gain": x["gain"], "plus_minus": x["gain_plus_minus"], "matches": x["matches"],
                      "on": x["profit_on"], "off": x["profit_off"], "stop": x["profit_plain_stop"]}
                     for k, x in big.items() if k.startswith("mangoes")]
    os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
    with open(os.path.join(ROOT, "site", "replay.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("site/replay.json: seed %d, MANGOES starts to slide at tick %d" % (seed, out["broke_at"]))
    others()


if __name__ == "__main__":
    main()
