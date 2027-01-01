"""Write site/replay.json: one test market played twice, checks on and checks off.

  python3.9 scripts/make_replay.py [--seed N]

Without --seed it takes the 100 mangoes90 matches in docs/results.json, keeps those with no mango headline
after the slide begins (a storm or a harvest would move the price for another reason), and plays the one
where the checks gained least.
"""
import argparse
import json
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
           "picked": "%d of the %d test matches had no mango headline once the slide began. This is the one where the checks "
                     "helped less." % (len(calm), len(rows))}
    with tempfile.TemporaryDirectory() as tmp:
        for checks in ("on", "off"):
            path = os.path.join(tmp, checks + ".json")
            subprocess.run([sys.executable, os.path.join(HERE, "run_kit.py"), "--market", "mangoes90", "--seed", str(seed),
                            "--checks", checks, "--out", path], check=True, cwd=ROOT)
            with open(path) as f:
                run = json.load(f)
            out[checks] = {"kit": run["kit"], "ticks": [dict((k, row[k]) for k in KEEP[checks]) for row in run["ticks"]]}
            out["source"] = run["source"].rsplit(", checks", 1)[0] + ", 12 demo teams"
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
    out["slides"] = [{"to": int(k[7:]), "gain": x["gain"], "plus_minus": x["gain_plus_minus"], "matches": x["matches"]}
                     for k, x in big.items() if k.startswith("mangoes")]
    os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
    with open(os.path.join(ROOT, "site", "replay.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("site/replay.json: seed %d, MANGOES starts to slide at tick %d" % (seed, out["broke_at"]))


if __name__ == "__main__":
    main()
