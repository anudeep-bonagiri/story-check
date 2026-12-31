"""Story Check: one bot for MANGOES, NOVA and OIL. The entry point is trade(state).

Each asset has one rule taken from the challenge page and one live check of that rule.
  MANGOES  buy dips below a fair value estimated from live quotes, sell back at fair value.
           Check: is this dip lasting much longer than past dips did?
  NOVA     hold while the fast average is above the slow one.
           Check: did the last move still predict the next one lately?
  OIL      buy on a headline whose words say supply is hit, sized by its size words.
           Check: did past headlines move the price the way the rule said?
Each check gives a trust reading from 0 to 1. Target size is the rule's size times trust.
A brake halves all sizes when the portfolio is BRAKE_DROP below its peak.

Python 3.9, standard library only. Memory between ticks lives in module globals.

NOT YET CHECKED AGAINST THE STARTER KIT: the field names in read_state() and the order
shape in make_order() are guesses. They are the only two places that depend on the kit.
"""
import math

ASSETS = ("MANGOES", "NOVA", "OIL")
LIMIT = 100          # event rule: hold 0 to 100 units per asset
CHECKS_ON = True     # False = same rules, trust readings still computed but not applied

# Two tuned numbers per asset. None of these has been tuned on kit data yet.
MANGO_ENTRY_SD = 1.0     # buy when price is this many swings below fair value
MANGO_PATIENCE = 2.0     # trust starts to fall when a dip lasts this many usual dips
NOVA_FAST, NOVA_SLOW = 8, 30   # the two averages
OIL_HOLD = 40            # ticks to hold after a headline
OIL_REACT = 10           # ticks given to a headline to move the price
BRAKE_DROP = 0.03        # portfolio fall from peak that halves all sizes

UP_WORDS = ("delay", "disrupt", "outage", "shortage", "cut", "strike", "sanction", "attack",
            "blockade", "storm", "halt", "closure", "shut", "embargo", "tighten")
DOWN_WORDS = ("surplus", "glut", "resume", "restor", "ease", "reopen", "oversupply",
              "boost", "increase", "recover", "clears", "lifted")
BIG_WORDS = ("major", "severe", "massive", "huge", "sharp", "critical", "extended", "widespread")
SMALL_WORDS = ("minor", "slight", "brief", "small", "modest", "limited", "partial")

TRUST = {"MANGOES": 1.0, "NOVA": 1.0, "OIL": 1.0}   # the latest reading, read by the recorder


def _fresh():
    return {
        "n": 0, "last_tick": None, "last_orders": [], "peak": None, "mids": {},
        "mango": {"fair": 100.0, "var": 1.0, "seen": 0, "dip": 0, "dips": []},
        "nova": {"fast": None, "slow": None, "moves": [], "hits": []},
        "oil": {"until": -1, "size": 0.0, "open": [], "scores": [], "last_text": None},
    }


S = _fresh()


def reset():
    """Forget everything. For tests that play more than one match in a process."""
    global S
    S = _fresh()
    for a in ASSETS:
        TRUST[a] = 1.0


# ---------- reading the state (kit-specific, guessed) ----------

def _get(obj, names):
    for name in names:
        if isinstance(obj, dict):
            if name in obj:
                return obj[name]
        elif hasattr(obj, name):
            return getattr(obj, name)
    return None


def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x) if math.isfinite(x) else None


def _text(x):
    if isinstance(x, str):
        return x.strip() or None
    if isinstance(x, (list, tuple)):
        parts = [p for p in (_text(v) for v in x) if p]
        return " | ".join(parts) or None
    if isinstance(x, dict) or hasattr(x, "__dict__"):
        inner = _get(x, ("text", "headline", "title", "message", "OIL"))
        return _text(inner) if inner is not None else None
    return None


def read_state(state):
    """Turn whatever the runner passes into one plain dict. Missing parts come back as None."""
    out = {"tick": _num(_get(state, ("tick", "t", "step", "time", "timestamp"))),
           "quotes": {}, "hold": {}, "cash": _num(_get(state, ("cash", "balance"))),
           "equity": _num(_get(state, ("equity", "portfolio_value", "value", "net_worth"))),
           "headline": _text(_get(state, ("headline", "headlines", "news")))}
    books = _get(state, ("quotes", "markets", "market", "prices", "books", "assets"))
    holds = _get(state, ("holdings", "positions", "position", "inventory"))
    for a in ASSETS:
        q = _get(books, (a,)) if books is not None else None
        if q is None:
            q = _get(state, (a,))
        bid = ask = None
        direct = _num(q)
        if direct is not None:
            bid = ask = direct
        elif q is not None:
            bid = _num(_get(q, ("bid", "best_bid", "bid_price")))
            ask = _num(_get(q, ("ask", "best_ask", "ask_price")))
            mid = _num(_get(q, ("mid", "price", "last")))
            bid = mid if bid is None else bid
            ask = mid if ask is None else ask
        if bid is not None and ask is not None and 0 < bid <= ask:
            out["quotes"][a] = (bid, ask)
        h = _num(_get(holds, (a,))) if holds is not None else None
        if h is not None:
            out["hold"][a] = h
    return out


def make_order(asset, side, qty, price):
    return {"asset": asset, "side": side, "qty": int(qty), "price": round(price, 2)}


# ---------- the three rules, each with its check ----------

def _clamp(x):
    return max(0.0, min(1.0, x))


def _mangoes(mid):
    m = S["mango"]
    m["seen"] += 1
    gap = mid - m["fair"]
    sd = math.sqrt(m["var"])
    want = None                       # None = keep the current holding
    if gap < 0:
        m["dip"] += 1
    else:
        if m["dip"] > 0:
            m["dips"] = (m["dips"] + [m["dip"]])[-20:]
        m["dip"] = 0
        want = 0.0                    # back at fair value: sell
    if gap < -MANGO_ENTRY_SD * sd:
        want = _clamp(-gap / (3.0 * sd))
    usual = sorted(m["dips"])[len(m["dips"]) // 2] if len(m["dips"]) >= 3 else 50
    usual = max(usual, 5)
    trust = _clamp(2.0 - m["dip"] / (MANGO_PATIENCE * usual))   # 1 until 2x usual, 0 at 4x
    # Fair value follows live quotes slowly, so a shifted anchor is found, not assumed.
    m["fair"] += 0.01 * gap
    m["var"] = max(1e-6, m["var"] + 0.02 * (gap * gap - m["var"]))
    return want, trust


def _nova(mid, prev):
    v = S["nova"]
    if v["fast"] is None:
        v["fast"] = v["slow"] = mid
    v["fast"] += (mid - v["fast"]) * 2.0 / (NOVA_FAST + 1)
    v["slow"] += (mid - v["slow"]) * 2.0 / (NOVA_SLOW + 1)
    if prev is not None:
        move = mid - prev
        if v["moves"] and v["moves"][-1] != 0 and move != 0:
            v["hits"] = (v["hits"] + [1 if (move > 0) == (v["moves"][-1] > 0) else 0])[-80:]
        v["moves"] = (v["moves"] + [move])[-2:]
    want = 1.0 if v["fast"] > v["slow"] else 0.0
    trust = 1.0
    if len(v["hits"]) >= 40:
        share = sum(v["hits"]) / float(len(v["hits"]))
        trust = _clamp((share - 0.45) / 0.10)     # a coin flip (0.5) gives half trust
    return want, trust


def _words(text, words):
    return sum(1 for w in words if w in text)


def _oil(mid, headline):
    o = S["oil"]
    n = S["n"]
    # Score headlines whose reaction time is up: did the price go the way the rule said?
    still = []
    for when, start, direction in o["open"]:
        if n - when >= OIL_REACT:
            o["scores"] = (o["scores"] + [1 if (mid - start) * direction > 0 else 0])[-6:]
        else:
            still.append((when, start, direction))
    o["open"] = still
    if headline and headline != o["last_text"]:
        text = headline.lower()
        direction = _words(text, UP_WORDS) - _words(text, DOWN_WORDS)
        if direction != 0:
            direction = 1 if direction > 0 else -1
            size = 1.0 if _words(text, BIG_WORDS) else (0.4 if _words(text, SMALL_WORDS) else 0.7)
            o["open"].append((n, mid, direction))
            if direction > 0:
                o["until"], o["size"] = n + OIL_HOLD, size
            else:
                o["until"], o["size"] = -1, 0.0    # holdings are 0 to 100, so bad news means flat
    o["last_text"] = headline
    want = o["size"] if n <= o["until"] else 0.0
    trust = 1.0
    if len(o["scores"]) >= 2:
        trust = _clamp(sum(o["scores"]) / float(len(o["scores"])) * 2.0 - 0.5)
    return want, trust


# ---------- entry point ----------

def _decide(state):
    view = read_state(state)
    if view["tick"] is not None and view["tick"] == S["last_tick"]:
        return list(S["last_orders"])         # the same tick sent twice changes nothing
    S["last_tick"] = view["tick"]
    S["n"] += 1

    mids = {}
    for a, (bid, ask) in view["quotes"].items():
        mid = (bid + ask) / 2.0
        prev = S["mids"].get(a)
        if prev is not None and not (prev / 2.0 <= mid <= prev * 2.0):
            continue                           # a price that doubled or halved in one tick is not used
        mids[a] = mid

    equity = view["equity"]
    if equity is None and view["cash"] is not None:
        equity = view["cash"] + sum(view["hold"].get(a, 0.0) * mids.get(a, S["mids"].get(a, 0.0))
                                    for a in ASSETS)
    brake = 1.0
    if equity is not None and equity > 0:
        S["peak"] = equity if S["peak"] is None else max(S["peak"], equity)
        if equity < S["peak"] * (1.0 - BRAKE_DROP):
            brake = 0.5

    orders = []
    for a in ASSETS:
        if a not in mids:
            continue
        mid, prev = mids[a], S["mids"].get(a)
        if a == "MANGOES":
            want, trust = _mangoes(mid)
        elif a == "NOVA":
            want, trust = _nova(mid, prev)
        else:
            want, trust = _oil(mid, view["headline"])
        S["mids"][a] = mid
        TRUST[a] = trust
        held = view["hold"].get(a)
        if held is None:
            continue                           # never trade an asset whose holding is unknown
        held = int(max(0, min(LIMIT, held)))
        used = trust if CHECKS_ON else 1.0
        if want is None:
            target = min(held, int(LIMIT * used * brake))   # keep, but never above what trust allows
        else:
            target = int(round(LIMIT * want * used * brake))
        bid, ask = view["quotes"][a]
        if target > held:
            orders.append(make_order(a, "buy", target - held, ask))
        elif target < held:
            orders.append(make_order(a, "sell", held - target, bid))
    S["last_orders"] = list(orders)
    return orders


def trade(state):
    try:
        return _decide(state)
    except Exception:
        return []          # one bad tick must never end the match
