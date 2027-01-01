"""Play the bot for one full match in the starter kit's exchange and save every tick.

  python3.9 scripts/run_kit.py [--out run.json] [--bot bot.py] [--seed 42]
                               [--market hold|mangoes90|nova_flat|oil_mute] [--checks on|off]

mangoes97 to mangoes88 work too: the number is the price MANGOES slides to.

--market hold runs the kit's own command, untouched:
    python3.9 quanthacks.py backtest BOT --seeds SEED --output FILE
The other three are test markets I made. They run the same exchange through scripts/markets.py.

The kit is looked for in $KIT_DIR, or ./kit. `python3.9 scripts/get_kit.py` fetches it.
With no kit this prints one line and stops. It never falls back to made-up prices.
"""
import argparse
import ast
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from ledger import ASSETS, settle      # noqa: E402
START = 100000.0


def stop(text, code=2):
    print(" ".join(str(text).split()))
    sys.exit(code)


def main():
    p = argparse.ArgumentParser(description="Play the bot in the starter kit's exchange.")
    p.add_argument("--out", default="run.json")
    p.add_argument("--bot", default=os.path.join(ROOT, "bot.py"))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--market", default="hold", choices=["hold", "mangoes90", "nova_flat", "oil_mute"]
                   + ["mangoes%d" % d for d in range(88, 99) if d != 90], metavar="MARKET")
    p.add_argument("--checks", default="on", choices=["on", "off"])
    p.add_argument("--timeout", type=int, default=50)
    a = p.parse_args()

    kit = os.path.abspath(os.environ.get("KIT_DIR") or os.path.join(ROOT, "kit"))
    if not os.path.isfile(os.path.join(kit, "quanthacks.py")):
        stop("No starter kit found in %s. Run `python3.9 scripts/get_kit.py` first, or point KIT_DIR at your copy." % kit)
    if not os.path.isfile(a.bot):
        stop("No bot file at %s." % a.bot)

    with tempfile.TemporaryDirectory() as tmp:
        log, table = os.path.join(tmp, "ticks.json"), os.path.join(tmp, "standings.csv")
        env = dict(os.environ, KIT_DIR=kit, SC_REC_BOT=os.path.abspath(a.bot), SC_REC_OUT=log, SC_CHECKS=a.checks,
                   PYTHONDONTWRITEBYTECODE="1")
        recorder = os.path.join(HERE, "recorder.py")
        if a.market == "hold":
            cmd = [sys.executable, "quanthacks.py", "backtest", recorder, "--seeds", str(a.seed), "--output", table]
        else:
            cmd = [sys.executable, os.path.join(HERE, "markets.py"), a.market, recorder, str(a.seed), table]
        try:
            r = subprocess.run(cmd, cwd=kit, env=env, timeout=a.timeout,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        except subprocess.TimeoutExpired:
            stop("The kit's runner did not finish in %d seconds." % a.timeout, 124)
        if r.returncode != 0 or not os.path.isfile(log) or not os.path.isfile(table):
            stop("The kit's runner stopped with exit %d: %s" % (r.returncode, r.stdout[-300:]), 3)
        with open(log) as f:
            ticks = json.load(f)
        with open(table) as f:
            rows = list(csv.DictReader(f))
    me = next(row for row in rows if row["name"] == "recorder")
    if me["error"] or not ticks:
        stop("The kit disabled the bot: %s" % (me["error"] or "it was never called"), 3)

    settle(ticks[-1], float(me["cash"]), ast.literal_eval(me["positions"]))    # the last tick, from the kit's table
    from markets import source as made_by  # needs the kit, so not at the top
    source = "%s, seed %d, checks %s, 12 demo teams" % (made_by(a.market), a.seed, a.checks)
    place = 1 + [row["name"] for row in rows].index("recorder")
    kit_row = {"value": float(me["value"]), "profit": float(me["pnl"]), "worst_drop_pct": float(me["dd"]),
               "score": float(me["score"]), "place": place, "teams": len(rows), "fills": int(me["fills"]),
               "rejects": int(me["rejects"])}
    with open(a.out, "w") as f:
        json.dump({"source": source, "market": a.market, "seed": a.seed, "checks": a.checks, "kit": kit_row,
                   "ticks": ticks}, f)

    print("%d ticks: %s" % (len(ticks), source))
    for s in ASSETS:
        fills = [x for row in ticks for x in row["fills"] if x["asset"] == s]
        trust = [row["trust"][s] for row in ticks]
        flow = sum(x["qty"] * (x["price"] * (1 if x["side"] == "sell" else -1) - 0.01) for x in fills)
        left = ast.literal_eval(me["positions"])[s] * ticks[-1]["mid"][s]
        print("%-8s %+9.2f  bought %d times, sold %d times, trust lowest %.2f, last %.2f" % (
            s, flow + left, sum(x["side"] == "buy" for x in fills), sum(x["side"] == "sell" for x in fills),
            min(trust), trust[-1]))
    heads = [(row["t"], row["headline"]) for row in ticks if row["headline"]]
    print("headlines read: %d%s" % (len(heads), ", first at tick %d: %s" % heads[0] if heads else ""))
    print("final value $%.2f (started with $%.0f), worst drop %.2f%%, place %d of %d, kit score %.1f" % (
        kit_row["value"], START, kit_row["worst_drop_pct"], place, len(rows), kit_row["score"]))
    print("every tick saved in %s (fill prices are worked out from the cash that moved)" % a.out)


if __name__ == "__main__":
    main()
