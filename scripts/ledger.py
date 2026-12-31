"""What filled on a tick, worked out from the cash and holdings after it. Shared by recorder.py and run_kit.py."""
ASSETS = ("MANGOES", "NOVA", "OIL")
FEE = 0.01


def settle(row, cash, hold):
    """Fill in what happened on `row`, now that the cash and holdings after it are known."""
    fills, spent = [], 0.0
    for o in row["orders"]:
        a = o["asset"]
        n = abs(hold[a] - row["hold"][a])
        if not n:
            continue
        buy = o["side"] == "buy"
        bid, ask = row["quote"][a]
        paid_spread = o["price"] >= ask if buy else o["price"] <= bid
        price = (ask if buy else bid) if paid_spread else o["price"]
        fills.append({"asset": a, "side": o["side"], "qty": n, "price": price, "_cross": paid_spread})
        spent += n * (price + FEE) if buy else -n * (price - FEE)
    extra = (row["cash"] - cash) - spent                 # what crossing the spread cost beyond the first price
    crossed = [f for f in fills if f["_cross"]] or fills
    units = sum(f["qty"] for f in crossed)
    for f in fills:
        if f in crossed and units:
            f["price"] += extra / units * (1 if f["side"] == "buy" else -1)
        f["price"] = round(f["price"], 4)
        del f["_cross"]
    row["fills"] = fills
    row["equity"] = round(cash + sum(hold[a] * row["mid"][a] for a in ASSETS), 2)
