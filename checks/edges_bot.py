"""edges, bot half: odd input never makes trade(state) raise, stall, or leave 0..100.

Run by checks/edges.mjs. Also runs alone: python3.9 checks/edges_bot.py

It wraps the real bot and plays a full match in the kit runner. On each of the
first 150 ticks the wrapper copies the real state five times, breaks each copy a
different way (blank text, junk text, all numbers zero, all numbers huge, a key
missing), and calls trade on it. Then it calls trade twice on the real state.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import ROOT, fail, missing_pieces, run_kit, load_ticks, holdings_problem

PART = "edges"
MAX_MS = 50.0

WRAPPER = r'''
import atexit, copy, importlib.util, json, os, time
_spec = importlib.util.spec_from_file_location("real_bot", os.environ["STORY_BOT"])
real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(real)
R = {"ticks": 0, "calls": 0, "changed": 0, "errors": [], "bad_returns": [], "max_ms": 0.0}

def walk(x, f, d=0):
    if d > 6 or isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return f("num", x)
    if isinstance(x, str):
        return f("str", x)
    if isinstance(x, dict):
        return f("dict", dict((k, walk(v, f, d + 1)) for k, v in x.items()))
    if isinstance(x, list):
        return [walk(v, f, d + 1) for v in x]
    if isinstance(x, tuple):
        vals = [walk(v, f, d + 1) for v in x]
        return type(x)(*vals) if hasattr(x, "_fields") else tuple(vals)
    if hasattr(x, "__dict__"):
        for k, v in list(vars(x).items()):
            try:
                object.__setattr__(x, k, walk(v, f, d + 1))
            except Exception:
                pass
    return x

def breaker(kind):
    def f(what, v):
        if kind == "blank text" and what == "str":
            R["changed"] += 1; return ""
        if kind == "junk text" and what == "str":
            R["changed"] += 1; return "zzz ?? up down 400% \u2603"
        if kind == "zero numbers" and what == "num":
            R["changed"] += 1; return 0
        if kind == "huge numbers" and what == "num":
            R["changed"] += 1; return v * 1000000
        if kind == "missing key" and what == "dict" and v:
            R["changed"] += 1; v = dict(v); v.pop(sorted(v, key=str)[0]); return v
        return v
    return f

KINDS = ("blank text", "junk text", "zero numbers", "huge numbers", "missing key")

def call(state, kind):
    t0 = time.time()
    try:
        out = real.trade(state)
    except Exception as e:
        if len(R["errors"]) < 5:
            R["errors"].append("%s at tick %d: %s: %s" % (kind, R["ticks"], type(e).__name__, e))
        out = []
    ms = (time.time() - t0) * 1000.0
    R["calls"] += 1
    R["max_ms"] = max(R["max_ms"], ms)
    if not isinstance(out, list) or len(out) > 3:
        if len(R["bad_returns"]) < 5:
            R["bad_returns"].append("%s at tick %d returned %r" % (kind, R["ticks"], out)[:160])
        out = []
    return out

def dump():
    with open(os.environ["EDGE_OUT"], "w") as fh:
        json.dump(R, fh)
atexit.register(dump)

def trade(state):
    R["ticks"] += 1
    if R["ticks"] <= 150:
        for kind in KINDS:
            try:
                broken = walk(copy.deepcopy(state), breaker(kind))
            except Exception:
                continue
            call(broken, kind)
        call(state, "same tick twice")
    out = call(state, "normal")
    if R["ticks"] % 50 == 0:
        dump()
    return out
'''

missing = missing_pieces()
if missing:
    fail(PART, "the kit, bot.py and scripts/run_kit.py so odd input can be thrown at trade(state)", ", ".join(missing))

with tempfile.TemporaryDirectory() as tmp:
    wrapper = os.path.join(tmp, "fuzz_bot.py")
    with open(wrapper, "w") as f:
        f.write(WRAPPER)
    edge_out = os.path.join(tmp, "edge.json")
    out = os.path.join(tmp, "run.json")
    rc, text = run_kit(out, bot=wrapper, timeout=60,
                       env={"STORY_BOT": os.path.join(ROOT, "bot.py"), "EDGE_OUT": edge_out})
    if rc != 0 or not os.path.exists(out) or not os.path.exists(edge_out):
        fail(PART, "a full match with the wrapped bot, exit 0", "exit %s: %s" % (rc, text[-300:]))
    with open(edge_out) as f:
        r = json.load(f)
    ticks = load_ticks(out)[1]
    if r["ticks"] < 1000 or len(ticks) < 1000:
        fail(PART, "1000 ticks with the wrapped bot", "%d calls, %d logged" % (r["ticks"], len(ticks)))
    if r["changed"] < 150:
        fail(PART, "the breaker to change something in the state on each tick (adapt walk() to the kit's state type)",
             "%d changes" % r["changed"])
    if r["errors"]:
        fail(PART, "trade(state) to never raise on odd input", "; ".join(r["errors"]))
    if r["bad_returns"]:
        fail(PART, "trade(state) to always return a list of at most 3 orders", "; ".join(r["bad_returns"]))
    if r["max_ms"] > MAX_MS:
        fail(PART, "every call under %.0f ms" % MAX_MS, "slowest call %.1f ms" % r["max_ms"])
    bad = holdings_problem(ticks)
    if bad:
        fail(PART, "holdings from 0 to 100 even after odd input and repeated ticks", bad)
    print("OK edges bot: %d calls with odd input, 0 raised, slowest %.2f ms, holdings stayed in 0..100, final $%.2f" % (
        r["calls"], r["max_ms"], ticks[-1]["equity"]))
