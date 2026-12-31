"""The file handed to the kit's runner in place of the bot. It calls the real bot and logs each tick.

It adds nothing to the bot's decisions. scripts/run_kit.py sets:
  SC_REC_BOT   path of the bot to play
  SC_REC_OUT   where to write the tick log
  SC_CHECKS    "on" or "off"

The kit gives a bot its holdings and cash at the start of each tick, so what filled on a tick is read
from the next one. The prices add up to the cash that really moved. When two assets paid the spread
on the same tick, the difference is shared between them by units.
"""
import atexit
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger import ASSETS, settle      # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_bot = _load(os.environ["SC_REC_BOT"], "sc_played_bot")
# The bot under test may be a wrapper that keeps the real bot in `real`.
_core = _bot if hasattr(_bot, "TRUST") else getattr(_bot, "real", _bot)
if hasattr(_core, "CHECKS_ON"):
    _core.CHECKS_ON = os.environ.get("SC_CHECKS", "on") != "off"

ROWS = []


def _dump():
    with open(os.environ["SC_REC_OUT"], "w") as f:
        json.dump(ROWS, f)


atexit.register(_dump)


def trade(state):
    hold = dict((a, state.positions[a]) for a in ASSETS)
    if ROWS:
        settle(ROWS[-1], state.cash, hold)
    row = {"t": state.tick,
           "mid": dict((a, state.market[a].mid_price) for a in ASSETS),
           "quote": dict((a, [state.market[a].bid, state.market[a].ask]) for a in ASSETS),
           "headline": " | ".join(state.news) or None, "hold": hold, "cash": state.cash}
    orders = _bot.trade(state)
    row["trust"] = dict((a, round(_core.TRUST[a], 4)) for a in ASSETS)
    row["read"] = dict((a, dict(_core.READ[a])) for a in ASSETS)
    row["orders"] = [{"asset": o.symbol, "side": o.side, "qty": o.quantity, "price": o.price} for o in orders]
    ROWS.append(row)
    return orders
