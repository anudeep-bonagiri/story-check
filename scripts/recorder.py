"""The file handed to the kit runner in place of the bot. It calls the real bot and logs each tick.

It adds nothing to the bot's decisions. scripts/run_kit.py sets:
  SC_REC_BOT    path of the bot to play
  SC_REC_OUT    where to write the tick log
  SC_REC_READER path of the repo's bot.py, used only for its read_state()
  SC_CHECKS     "on" or "off"

Fills are read from the change in holdings between one tick and the next, at the limit price
of the order sent. A fill on the very last tick cannot be seen this way.
"""
import atexit
import importlib.util
import json
import os

ASSETS = ("MANGOES", "NOVA", "OIL")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_bot = _load(os.environ["SC_REC_BOT"], "sc_played_bot")
_reader = _load(os.environ["SC_REC_READER"], "sc_reader_bot")
# The bot under test may be a wrapper that keeps the real bot in `real`.
_core = _bot if hasattr(_bot, "TRUST") else getattr(_bot, "real", _bot)
if hasattr(_core, "CHECKS_ON"):
    _core.CHECKS_ON = os.environ.get("SC_CHECKS", "on") != "off"

ROWS = []


def _field(o, names, pos):
    for n in names:
        if isinstance(o, dict) and n in o:
            return o[n]
        if not isinstance(o, (dict, list, tuple)) and hasattr(o, n):
            return getattr(o, n)
    if isinstance(o, (list, tuple)) and len(o) > pos:
        return o[pos]
    return None


def _plain_orders(orders):
    out = []
    for o in orders if isinstance(orders, (list, tuple)) else []:
        try:
            side = str(_field(o, ("side", "action", "type"), 1)).lower()
            out.append({"asset": str(_field(o, ("asset", "symbol", "ticker"), 0)),
                        "side": "buy" if side.startswith("b") else "sell",
                        "qty": float(_field(o, ("qty", "quantity", "size", "units"), 2)),
                        "price": float(_field(o, ("price", "limit", "limit_price"), 3))})
        except Exception:
            pass
    return out


def _dump():
    with open(os.environ["SC_REC_OUT"], "w") as f:
        json.dump(ROWS, f)


atexit.register(_dump)


def trade(state):
    view = _reader.read_state(state)
    mid = dict((a, (q[0] + q[1]) / 2.0) for a, q in view["quotes"].items())
    hold = dict((a, view["hold"].get(a)) for a in ASSETS)
    if ROWS:                       # what filled from the last tick's orders
        prev = ROWS[-1]
        for a in ASSETS:
            was, now = prev["hold"].get(a), hold.get(a)
            if was is None or now is None or now == was:
                continue
            side = "buy" if now > was else "sell"
            price = next((o["price"] for o in prev["orders"] if o["asset"] == a and o["side"] == side),
                         prev["mid"].get(a))
            prev["fills"].append({"asset": a, "side": side, "qty": abs(now - was), "price": price})
    equity = view["equity"]
    if equity is None and view["cash"] is not None and all(hold.get(a) is not None and a in mid for a in ASSETS):
        equity = view["cash"] + sum(hold[a] * mid[a] for a in ASSETS)
    orders = _bot.trade(state)
    trust = getattr(_core, "TRUST", {})
    tick = view["tick"]
    if tick is None:
        tick = len(ROWS) + 1
    elif tick == int(tick):
        tick = int(tick)
    ROWS.append({"t": tick,
                 "mid": dict((a, mid.get(a)) for a in ASSETS), "headline": view["headline"],
                 "hold": hold, "equity": equity,
                 "trust": dict((a, trust.get(a)) for a in ASSETS),
                 "orders": _plain_orders(orders), "fills": []})
    return orders
