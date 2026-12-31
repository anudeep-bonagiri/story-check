"""Play the bot for one full match in the starter kit's own runner and save every tick.

  python3.9 scripts/run_kit.py --out run.json [--bot bot.py] [--seed 1]
                               [--market hold] [--checks on|off]

The kit is looked for in $KIT_DIR, or ./kit. The command that starts its runner is one line
in scripts/kit_run.txt (or $KIT_RUN), run from inside the kit folder. It may use:
  {python}  this Python    {bot}  the file the runner should load    {seed}  the seed
Example: {python} run.py --bot {bot} --seed {seed}

With no kit, or no command, this prints one plain line and exits non-zero.
It never falls back to made-up prices.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = ("MANGOES", "NOVA", "OIL")


def stop(text, code=2):
    print(" ".join(str(text).split()))
    sys.exit(code)


def find_readme(top):
    if not os.path.isdir(top):
        return None
    for base, dirs, files in os.walk(top):
        if base[len(top):].count(os.sep) > 2:
            dirs[:] = []
            continue
        for name in sorted(files):
            if name.lower().startswith("readme"):
                return os.path.join(base, name)
    return None


def run_command():
    line = os.environ.get("KIT_RUN")
    path = os.path.join(HERE, "kit_run.txt")
    if not line and os.path.isfile(path):
        with open(path) as f:
            rows = [r.strip() for r in f if r.strip() and not r.startswith("#")]
        line = rows[0] if rows else None
    return line


def main():
    p = argparse.ArgumentParser(description="Play the bot in the starter kit's runner.")
    p.add_argument("--out", required=True)
    p.add_argument("--bot", default=os.path.join(ROOT, "bot.py"))
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--market", default="hold", choices=["hold", "mangoes90", "nova_flat", "oil_mute"])
    p.add_argument("--checks", default="on", choices=["on", "off"])
    p.add_argument("--timeout", type=int, default=50)
    a = p.parse_args()

    kit = os.path.abspath(os.environ.get("KIT_DIR") or os.path.join(ROOT, "kit"))
    readme = find_readme(kit)
    if not readme:
        stop("No starter kit found in %s. Unzip the QuantHacks starter kit there (its README must be inside)." % kit)
    line = run_command()
    if not line:
        stop("The kit is in %s but scripts/kit_run.txt does not say how to start its runner. "
             "Put the command from %s there." % (kit, readme))
    if a.market != "hold":
        stop("The %s test market is not built yet. Only --market hold (the kit's own market) runs." % a.market)
    if not os.path.isfile(a.bot):
        stop("No bot file at %s." % a.bot)

    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "ticks.json")
        env = dict(os.environ)
        env.update({"SC_REC_BOT": os.path.abspath(a.bot), "SC_REC_OUT": log,
                    "SC_REC_READER": os.path.join(ROOT, "bot.py"), "SC_CHECKS": a.checks})
        cmd = [part.format(python=sys.executable, bot=os.path.join(HERE, "recorder.py"), seed=a.seed)
               for part in shlex.split(line)]
        try:
            r = subprocess.run(cmd, cwd=os.path.dirname(readme), env=env, timeout=a.timeout,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        except subprocess.TimeoutExpired:
            stop("The kit runner did not finish in %d seconds." % a.timeout, 124)
        except OSError as e:
            stop("Could not start the kit runner (%s): %s" % (" ".join(cmd), e))
        if r.returncode != 0:
            stop("The kit runner exited with %d: %s" % (r.returncode, r.stdout[-300:]), 3)
        if not os.path.isfile(log):
            stop("The kit runner finished but never called the bot. Check the command in scripts/kit_run.txt.", 3)
        with open(log) as f:
            ticks = json.load(f)
    if not ticks:
        stop("The kit runner finished but never called the bot.", 3)

    with open(readme) as f:
        title = (f.readline().strip().lstrip("# ") or "no title")[:80]
    source = "kit runner in %s (README: %s), command `%s`, seed %d, market %s, checks %s" % (
        os.path.relpath(kit, ROOT), title, line, a.seed, a.market, a.checks)
    with open(a.out, "w") as f:
        json.dump({"source": source, "ticks": ticks}, f)

    print("%d ticks from %s" % (len(ticks), source))
    for s in ASSETS:
        fills = [x for row in ticks for x in row["fills"] if x["asset"] == s]
        trust = [row["trust"].get(s) for row in ticks if row["trust"].get(s) is not None]
        print("%-8s filled buys %d, filled sells %d, trust lowest %s, last %s (read on %d of %d ticks)" % (
            s, sum(1 for x in fills if x["side"] == "buy"), sum(1 for x in fills if x["side"] == "sell"),
            ("%.2f" % min(trust)) if trust else "none", ("%.2f" % trust[-1]) if trust else "none",
            len(trust), len(ticks)))
    heads = [(row["t"], row["headline"]) for row in ticks if row.get("headline")]
    print("headlines read: %d%s" % (len(heads), (", first at tick %s: %s" % heads[0]) if heads else ""))
    first, last = ticks[0].get("equity"), ticks[-1].get("equity")
    if first is not None and last is not None:
        print("portfolio: $%.2f at the first tick, $%.2f at the last tick seen" % (first, last))
    else:
        print("portfolio: the state did not give cash or a portfolio value")
    print("saved %s" % a.out)


if __name__ == "__main__":
    main()
