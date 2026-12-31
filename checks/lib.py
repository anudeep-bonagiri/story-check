"""Shared helpers for the part checks. Python 3.9, standard library only.

The contract every check relies on (the build must provide it):

  python3.9 scripts/run_kit.py --out FILE [--bot PATH] [--seed N]
                               [--market hold|mangoes90|nova_flat|oil_mute]
                               [--checks on|off]

  Runs the bot through the starter kit's own local runner (found at $KIT_DIR,
  default ./kit) for one full match and writes FILE as JSON:

  {"source": "what made this market, in plain words",
   "ticks": [{"t": 1,
              "mid": {"MANGOES": 100.1, "NOVA": 50.2, "OIL": 75.0},
              "headline": "text or null",
              "hold": {"MANGOES": 0, "NOVA": 0, "OIL": 0},
              "equity": 100000.0,
              "trust": {"MANGOES": 1.0, "NOVA": 1.0, "OIL": 1.0},
              "orders": [{"asset": "MANGOES", "side": "buy", "qty": 10, "price": 99.4}],
              "fills":  [{"asset": "MANGOES", "side": "buy", "qty": 10, "price": 99.4}]}]}

  With no kit it prints one plain line and exits non-zero. It never falls back
  to made-up prices.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = ("MANGOES", "NOVA", "OIL")
START_CASH = 100000.0


def one_line(text, limit=400):
    return " ".join(str(text).split())[:limit]


def fail(part, expected, saw):
    print("FAIL %s: expected %s; saw %s" % (part, one_line(expected), one_line(saw)))
    sys.exit(1)


def ok(part, saw):
    print("OK %s: %s" % (part, one_line(saw)))
    sys.exit(0)


def kit_dir():
    return os.environ.get("KIT_DIR") or os.path.join(ROOT, "kit")


def kit_readme():
    """Path of the starter kit README, or None."""
    top = kit_dir()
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


def missing_pieces():
    out = []
    if not kit_readme():
        out.append("starter kit README under %s: missing" % os.path.relpath(kit_dir(), ROOT))
    for rel in ("bot.py", os.path.join("scripts", "run_kit.py")):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            out.append("%s: missing" % rel)
    return out


def run_kit(out, bot=None, seed=None, market=None, checks=None, env=None, timeout=60, cwd=None):
    cwd = cwd or ROOT
    cmd = [sys.executable, os.path.join("scripts", "run_kit.py"), "--out", out]
    for flag, value in (("--bot", bot), ("--seed", seed), ("--market", market), ("--checks", checks)):
        if value is not None:
            cmd += [flag, str(value)]
    full_env = dict(os.environ)
    full_env.update(env or {})
    try:
        p = subprocess.run(cmd, cwd=cwd, env=full_env, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return 124, "timed out after %ss" % timeout


def load_ticks(path):
    with open(path) as f:
        data = json.load(f)
    return data, data["ticks"]


def holdings_problem(ticks):
    """First tick where a holding leaves 0..100, or None."""
    for row in ticks:
        for a in ASSETS:
            h = row["hold"].get(a)
            if not isinstance(h, (int, float)) or h < 0 or h > 100:
                return "tick %s %s holding %r" % (row.get("t"), a, h)
    return None
