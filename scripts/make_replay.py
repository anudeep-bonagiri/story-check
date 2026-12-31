"""Write site/replay.json: one test market played twice, checks on and checks off.

  python3.9 scripts/make_replay.py [--seed N]

Without --seed it takes the mangoes90 match from docs/results.json whose gain from the checks is the
middle one of the 100, so the page shows a typical match and not the best one.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KEEP = ("t", "mid", "quote", "headline", "hold", "equity", "trust", "read", "orders", "fills")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int)
    seed = p.parse_args().seed
    with open(os.path.join(ROOT, "docs", "results.json")) as f:
        results = json.load(f)
    rows = sorted(results["batches"]["mangoes90"]["rows"], key=lambda r: r["on_profit"] - r["off_profit"])
    seed = seed or rows[(len(rows) - 1) // 2]["seed"]
    from markets import broke_at
    out = {"label": "Test market we made: MANGOES slides to $90 and stays there", "market": "mangoes90", "seed": seed,
           "broke_at": broke_at("mangoes90", seed), "source": None}
    with tempfile.TemporaryDirectory() as tmp:
        for checks in ("on", "off"):
            path = os.path.join(tmp, checks + ".json")
            subprocess.run([sys.executable, os.path.join(HERE, "run_kit.py"), "--market", "mangoes90", "--seed", str(seed),
                            "--checks", checks, "--out", path], check=True, cwd=ROOT)
            with open(path) as f:
                run = json.load(f)
            out[checks] = {"kit": run["kit"], "ticks": [dict((k, row[k]) for k in KEEP) for row in run["ticks"]]}
            out["source"] = run["source"].rsplit(", checks", 1)[0] + ", 12 demo teams"
    out["bench"] = dict((name, {"matches": len(b["rows"]), "on": b["on"], "off": b["off"],
                                "ticks_to_fire": b.get("ticks_to_fire"), "false_veto_rate": b.get("false_veto_rate")})
                        for name, b in results["batches"].items())
    out["starter_bot"] = results["starter_bot"]
    os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
    with open(os.path.join(ROOT, "site", "replay.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("site/replay.json: seed %d, MANGOES starts to slide at tick %d" % (seed, out["broke_at"]))


if __name__ == "__main__":
    main()
