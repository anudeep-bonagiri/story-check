"""A rival, not our entry: a small bot written separately from ours, by someone who had only the event page
and the kit. On every tick and for every asset it compares buying now, buying patiently, selling now and
selling patiently by expected dollars, and sends the best one. It quotes OIL three cents inside.

scripts/rivals.py puts it in the same match as our bot.
"""
from sdk import Buy, Sell

HOLD_VALUE = {"MANGOES": 6.0, "NOVA": 4.0}   # ticks of expected move a unit is worth
KEEP = 0.62
CAP = {"MANGOES": 100, "NOVA": 100, "OIL": 40}
STEP = {"MANGOES": 0.01, "NOVA": 0.01, "OIL": 0.03}
memory = {"trend": 0.0, "last": {}}


def value(asset, mid):
    last = memory["last"].get(asset)
    memory["last"][asset] = mid
    if asset == "MANGOES":
        return HOLD_VALUE[asset] * 0.045 * (100.0 - mid)
    if asset == "NOVA":
        if last and abs(mid / last - 1) < 0.025:
            memory["trend"] = KEEP * memory["trend"] + (1 - KEEP) * (mid / last - 1)
        return HOLD_VALUE[asset] * memory["trend"] * mid
    return 0.0


def trade(state):
    orders, cash = [], state.cash
    for asset in ("MANGOES", "NOVA", "OIL"):
        q, held = state.market[asset], state.positions[asset]
        worth, half = value(asset, q.mid_price), (q.ask - q.bid) / 2.0
        room = min(max(0, CAP[asset] - held), int(cash / (q.ask * 1.01 + .01)))
        choices = []
        if asset != "OIL":
            choices += [(room * (worth - half * 1.35 - .01), Buy, room, q.ask + 2 * (q.ask - q.bid)),
                        (held * (-worth - half * 1.35 - .01), Sell, held, q.bid - 2 * (q.ask - q.bid))]
        choices += [(room * .5 * (worth + half - .02), Buy, room, q.bid + STEP[asset]),
                    (held * .5 * (-worth + half - .02), Sell, held, q.ask - STEP[asset])]
        best = None
        for c in choices:
            if c[2] > 0 and c[0] > (best[0] if best else 0.0):
                best = c
        if best:
            _, side, quantity, price = best
            price = round(max(.01, price), 2)
            orders.append(side(asset, quantity, price))
            if side is Buy:
                cash -= quantity * (price + .01)
    return orders
