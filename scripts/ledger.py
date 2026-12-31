"""What filled on a tick, worked out from the cash and holdings after it. Shared by recorder.py and run_kit.py.

The kit tells a bot its cash and holdings, not its fill prices. So each fill starts at the price it should
get: its own limit for a patient order, the quote for one that pays the spread. The cash that really moved
then sets the rest. With one fill on a tick the price is exact. With two or three, the difference is shared
by units, and no price is ever put on the wrong side of its limit.
"""
ASSETS = ("MANGOES", "NOVA", "OIL")
FEE = 0.01


def settle(row, cash, hold):
    """Fill in what happened on `row`, now that the cash and holdings after it are known."""
    fills, open_, spent = [], [], 0.0
    for o in row["orders"]:
        a, buy = o["asset"], o["side"] == "buy"
        n = abs(hold[a] - row["hold"][a])
        if not n:
            continue
        bid, ask = row["quote"][a]
        first = min(o["price"], ask) if buy else max(o["price"], bid)
        f = {"asset": a, "side": o["side"], "qty": n, "price": first}
        fills.append(f)
        open_.append((f, 1 if buy else -1, o["price"]))
        spent += n * (f["price"] + FEE) if buy else -n * (f["price"] - FEE)
    extra = (row["cash"] - cash) - spent                 # dollars paid beyond those first prices
    while open_ and abs(extra) > 1e-9:
        units = sum(f["qty"] for f, _, _ in open_)
        stuck, share = [], extra / units
        for item in open_:
            f, sign, limit = item
            want = f["price"] + sign * share
            got = min(want, limit) if sign > 0 else max(want, limit)
            extra -= sign * (got - f["price"]) * f["qty"]
            f["price"] = got
            if got != want:
                stuck.append(item)                       # at its limit: the rest belongs to the others
        if not stuck:
            break
        open_ = [x for x in open_ if x not in stuck]
    for f in fills:
        f["price"] = round(f["price"], 4)
    row["fills"] = fills
    row["equity"] = round(cash + sum(hold[a] * row["mid"][a] for a in ASSETS), 2)
