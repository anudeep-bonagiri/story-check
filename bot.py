"""Story Check: one bot for MANGOES, NOVA and OIL. The entry point is trade(state).

The challenge page tells a story about each asset. The bot trades that story from tick one,
and beside each rule runs one live check: is the story still true in this market?

  MANGOES  story: it drifts back to $100.
           rule:  hold while it is under $100, sell above.
           check: add up the climb the story promised over the last ticks and the climb that came.
  NOVA     story: moves carry on for a while.
           rule:  hold while the recent moves, newest counted most, point up.
           check: do those forecasts still agree with the next move?
  OIL      story: supply news moves it at once, the way the words say.
           rule:  the jump is over before a bot can act, so do not chase it. Earn the spread with
                  patient orders inside the quote and a small holding.
           check: do big moves and headlines still come together?
           line:  is our order still first in line? When it fills too rarely, a rival is offering
                  more, so offer a cent more than that rival.

Each check gives a trust reading from 0 to 1. Trust sets the size: full, half, or none (OIL: half).
After a check has said none, the bot buys that asset back only when trust is above two thirds again.
A brake halves every size while the account is BRAKE_DROP below its peak.

Python 3.9, standard library only. Memory between ticks lives in module globals, which the kit
loads fresh for each match. Should an engine reuse the file instead, tick 1 clears it. Only current and past quotes, headlines, cash and holdings are used.
"""
import math

try:
    from sdk import Buy, Sell            # the kit's order types
except ImportError:                      # outside the kit: the same shape, so the file still loads
    from collections import namedtuple
    Order = namedtuple("Order", "symbol quantity price side")

    def Buy(symbol, quantity, price):
        return Order(symbol, quantity, price, "buy")

    def Sell(symbol, quantity, price):
        return Order(symbol, quantity, price, "sell")

ASSETS = ("MANGOES", "NOVA", "OIL")
LIMIT = 100              # event rule: hold 0 to 100 units per asset
LOW, HIGH = 0.01, 1000000.0   # the kit takes no order outside these prices, so no quote outside them is read
SETTLE = 3               # ticks in a row a new price level must hold before it replaces the remembered one
FEE = 0.01               # dollars per unit, each way
CHECKS_ON = True         # False = same rules, trust is still read but never changes a size
WAIT_BACK = True         # False = buy back as soon as trust allows any size (scripts/buy_back.py compares the two)

# Two numbers per asset, set on practice markets 1 to 60 (scripts/tune.py). The test markets are others.
MANGOES_PULL = 0.044     # share of the gap to $100 that closes per tick (measured)
MANGOES_CROSS = 0.02     # expected dollars per tick above which it pays the spread, not waits
NOVA_KEEP = 0.62         # how much of the trend reading carries over to the next tick
NOVA_CROSS = 0.1         # the same as MANGOES_CROSS, for NOVA
OIL_CAP = 40             # most units of OIL to hold
OIL_STEP = 0.01          # dollars inside the quote for a patient order, to begin with

# The checks. Round numbers, picked from four settings on practice markets for few false alarms.
WATCH = 40               # ticks of promised climb the MANGOES check adds up
DOUBT, BROKEN = 2.5, 4.5  # MANGOES trust is 1 below DOUBT and 0 above BROKEN, in normal swings
NOVA_MEMORY = 120.0      # ticks the NOVA check remembers
NOVA_FULL = 0.3          # NOVA trust is 1 when this share of the trend shows up in the next move
JUMP = 5.0               # a move this many normal swings wide is a jump, not noise
BRAKE_DROP = 0.02        # account fall from its peak that halves every size

# Is our OIL order first in line? It fills on this share of ticks (scripts/measure_fills.py, practice markets).
LEARN_STEP = True        # False = OIL_STEP all match long
FILLS = {"first": 0.57, "tied": 0.47, "behind": 0.37}
RIVAL_AT = range(0, 9)   # cents inside the quote the best rival may stand at. 0 = nobody is there
ALONE = 0.8              # belief at the start that nobody is there
RETHINK = 0.005          # share of the belief that goes back to the start each tick: rivals change too
RANK = 1.0               # prizes go by rank, so a dollar a rival earns counts against us

NAMES = {"MANGOES": ("mango",), "NOVA": ("nova", "token"), "OIL": ("oil", "crude", "barrel", "opec")}
UP_WORDS = ("delay", "squeeze", "disrupt", "outage", "shortage", "strike", "sanction", "attack",
            "blockade", "storm", "halt", "closure", "embargo", "cut")
DOWN_WORDS = ("reserve", "surplus", "glut", "resume", "restor", "ease", "reopen", "boost",
              "increase", "recover", "record", "lifted")

TRUST = {}               # the latest reading per asset
READ = {}                # the numbers behind it, for the tick log and the page
S = {}                   # everything the bot remembers


def _start(r):
    """Belief before any fill: nobody there, or a rival, each extra cent half as likely as the one before."""
    return ALONE if r == 0 else (1.0 - ALONE) * 0.5 ** r / (1.0 - 0.5 ** (len(RIVAL_AT) - 1))


def reset():
    """Forget everything, as the kit does by loading the file again for each match."""
    S.clear()
    S.update({
        "tick": None, "orders": [], "peak": None, "equity": None,
        "mid": {}, "odd": {},
        "swing": {"MANGOES": 0.003, "NOVA": 0.005, "OIL": 0.0022},   # normal move per tick, then live
        "short": [],                                    # MANGOES: promised climb minus real climb
        "trend": 0.0, "agree": 0.2, "weight": 0.4,      # NOVA: starts out believing the page
        "out": set(),                                   # MANGOES, NOVA: a check said none and trust is not back yet
        "news": 1.0,                                    # OIL
        "rival": [_start(r) for r in RIVAL_AT],         # OIL: belief about where the best rival stands
        "sent": None,                                   # OIL: (cents inside, holding) of the last patient order
    })
    for a in ASSETS:
        TRUST[a] = 1.0
        READ[a] = {}


# ---------- reading the state ----------

def _number(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return None
    return float(x)


def _pick(box, key):
    return box.get(key) if isinstance(box, dict) else None


def read_state(state):
    """The kit's State as plain values. Anything missing or impossible is left out."""
    quotes, hold = {}, {}
    for a in ASSETS:
        q = _pick(getattr(state, "market", None), a)
        bid, ask = _number(getattr(q, "bid", None)), _number(getattr(q, "ask", None))
        if bid is not None and ask is not None and LOW <= bid < ask <= HIGH:
            quotes[a] = (bid, ask)
        h = _number(_pick(getattr(state, "positions", None), a))
        if h is not None and 0 <= h <= LIMIT:
            hold[a] = int(h)
    news = getattr(state, "news", None)
    news = [news] if isinstance(news, str) else news if isinstance(news, (list, tuple)) else []
    news = [n[:300].strip() for n in news[:20] if isinstance(n, str) and n.strip()]   # bounded work per tick
    return {"tick": _number(getattr(state, "tick", None)), "quotes": quotes, "hold": hold,
            "cash": _number(getattr(state, "cash", None)), "news": news}


def about(asset, news):
    """The headline that may have moved this asset: one that names it, or one that names nothing."""
    for text in news:
        low = text.lower()
        named = [a for a in ASSETS if any(w in low for w in NAMES[a])]
        if asset in named or not named:
            return low
    return None


def direction(text):
    """+1 when the words say supply is hit, -1 when they say there is more of it, 0 when unclear."""
    score = sum(w in text for w in UP_WORDS) - sum(w in text for w in DOWN_WORDS)
    return (score > 0) - (score < 0)


def _follows(key, value, tick):
    """Does this number carry on from the one remembered under `key`?

    True when nothing is remembered yet or the change is less than a doubling or a halving. Anything
    else is bad data and is left out. But the remembered number may be the bad one (a broken first
    tick), so when SETTLE different ticks in a row agree with each other and not with it, the answer
    is "new": forget the old level and start again from this one."""
    last = S[key] if key == "equity" else S["mid"].get(key)
    if last is None or 0.5 < value / last < 2.0:
        S["odd"].pop(key, None)
        return True
    seen, count, when = S["odd"].get(key, (value, 0, None))
    if not 0.5 < value / seen < 2.0:
        count = 0                                        # a third level: start counting again
    elif tick is not None and tick == when:
        return False                                     # the same tick sent again proves nothing
    S["odd"][key] = (value, count + 1, tick)
    if count + 1 < SETTLE:
        return False
    del S["odd"][key]
    return "new"


# ---------- three rules, three checks ----------
# Each returns (lean, trust). lean = dollars one unit should make on the next tick if the story holds.
# `move` is the change since the last tick as a share of the price, or None on the first one.

def _clamp(x):
    return max(0.0, min(1.0, x))


def mangoes(mid, move, headline):
    if move is not None:
        promised = MANGOES_PULL * (100.0 / S["mid"]["MANGOES"] - 1.0)
        miss = 0.0 if headline else promised - move      # a news jump is news, not a broken promise
        S["short"] = (S["short"] + [miss])[-WATCH:]
    behind = sum(S["short"]) / (S["swing"]["MANGOES"] * math.sqrt(WATCH))
    READ["MANGOES"] = {"behind": round(behind, 2), "short": round(sum(S["short"]) * mid, 2)}
    return MANGOES_PULL * (100.0 - mid), _clamp((BROKEN - behind) / (BROKEN - DOUBT))


def nova(mid, move, headline):
    if move is not None and not headline:                # a news jump is not momentum
        forecast = S["trend"]
        swing = S["swing"]["NOVA"]
        keep = 1.0 - 1.0 / NOVA_MEMORY
        S["agree"] = keep * S["agree"] + (1 - keep) * (forecast * move) / (swing * swing)
        S["weight"] = keep * S["weight"] + (1 - keep) * (forecast / swing) ** 2
        S["trend"] = NOVA_KEEP * S["trend"] + (1.0 - NOVA_KEEP) * move
    follow = S["agree"] / max(S["weight"], 1e-9)         # 0 = the next move ignores the forecast
    READ["NOVA"] = {"follow": round(follow, 3), "trend": round(100 * S["trend"], 3)}
    return S["trend"] * mid, _clamp(follow / NOVA_FULL)


def oil(mid, move, headline):
    if move is not None:
        jump = abs(move) > JUMP * S["swing"]["OIL"]
        if headline:
            says = direction(headline)
            if says:                                     # unclear words neither help nor hurt
                S["news"] = _clamp(S["news"] + (0.5 if jump and move * says > 0 else -0.5))
        elif jump:
            S["news"] = _clamp(S["news"] - 0.5)          # a big move nobody announced
    READ["OIL"] = {"news": S["news"]}
    return 0.0, S["news"]


# ---------- from trust to one order ----------

def size_from(asset, trust):
    """Full, half or none: three sizes, so a small change in trust is not a small trade every tick.

    MANGOES and NOVA bet on their story, so a broken story means none. OIL only earns the spread and
    never bets on the headline. Its story says how risky holding is, so a broken one means half.

    A reading that sits near a line can still cross it more than once. For the line that matters most,
    none, wait_back() stops the bot buying straight back."""
    size = 1.0 if trust > 2 / 3.0 else 0.5 if trust > 1 / 3.0 else 0.0
    return max(size, 0.5) if asset == "OIL" else size


def wait_back(asset, trust, size):
    """After a check has said none, stay at none until trust is above two thirds again.

    Without this a reading that wobbles around one third sells out, buys half back and sells it again,
    paying the spread each time. OIL never goes to none, so it is never held out."""
    if size == 0.0:
        S["out"].add(asset)
    elif asset in S["out"]:
        if trust > 2 / 3.0:
            S["out"].discard(asset)
        elif WAIT_BACK:
            return 0.0
    return size


def lean_order(asset, lean, cross, held, cap, bid, ask):
    """MANGOES and NOVA: be in while the story points up, out while it points down."""
    if held > cap:
        return Sell(asset, held - cap, bid)              # over the size trust allows: get out now
    want = cap if lean > 0 else 0
    if want == held:
        return None
    urgent = abs(lean) > cross
    if want > held:
        return Buy(asset, want - held, round(ask + 2 * (ask - bid) if urgent else bid + 0.01, 2))
    return Sell(asset, held - want, round(max(0.01, bid - 2 * (ask - bid)) if urgent else ask - 0.01, 2))


def _fill_share(cents, rival):
    return FILLS["first" if cents > rival else "tied" if cents == rival else "behind"]


def live_step(held, half):
    """How many cents inside the quote to offer for OIL, read from our own fills.

    Whoever offers a cent more is served first, and the bot cannot see the other orders. It sees one
    thing: did the last order change our holding? An order that is first in line fills more often than
    one that is behind. That moves the belief about where the best rival stands (Bayes' rule). The
    offer is the one that should put us furthest ahead of that rival, and never one that earns nothing."""
    if S["sent"]:
        cents, before = S["sent"]
        odds = []
        for r, belief in zip(RIVAL_AT, S["rival"]):
            share = _fill_share(cents, r)
            odds.append(belief * (share if held != before else 1.0 - share))
        total = sum(odds)
        S["rival"] = [(1 - RETHINK) * o / total + RETHINK * _start(r) for r, o in zip(RIVAL_AT, odds)]
        S["sent"] = None                                 # one order, one reading

    def worth(cents):
        return half - cents / 100.0 - FEE                # dollars a unit earns at this offer

    def lead(cents):
        return sum(belief * (_fill_share(cents, r) * worth(cents)
                             - (RANK * _fill_share(r, cents) * max(0.0, worth(r)) if r else 0.0))
                   for r, belief in zip(RIVAL_AT, S["rival"]))
    offers = [c for c in range(1, len(RIVAL_AT) + 1) if c == 1 or worth(c) > 0]
    best = max(offers, key=lead)
    READ["OIL"].update(inside=best, in_front=round(sum(b for r, b in zip(RIVAL_AT, S["rival"]) if r >= best), 3))
    return best


def patient_order(asset, step, held, cap, bid, ask):
    """OIL: one resting order inside the quote, on the side with more room to fill."""
    if held > cap:
        return Sell(asset, held - cap, bid)
    if cap - held >= held and cap > 0:
        return Buy(asset, cap - held, round(bid + step, 2))
    return Sell(asset, held, round(ask - step, 2)) if held else None


def _brake(view, mids):
    """1.0, or 0.5 while the account is BRAKE_DROP under its peak."""
    hold = view["hold"]
    if view["cash"] is None or any(a not in hold or (hold[a] and a not in mids) for a in ASSETS):
        return 1.0 if S["peak"] is None or S["equity"] > S["peak"] * (1 - BRAKE_DROP) else 0.5
    equity = view["cash"] + sum(hold[a] * mids.get(a, 0.0) for a in ASSETS)
    follows = _follows("equity", equity, view["tick"]) if equity > 0 else False
    if follows:
        S["equity"] = equity
        S["peak"] = equity if follows == "new" else max(S["peak"] or equity, equity)
    return 1.0 if S["peak"] is None or S["equity"] > S["peak"] * (1 - BRAKE_DROP) else 0.5


def _fits(order, hold):
    """Would this order still leave the holding between 0 and 100?"""
    held = hold.get(order.symbol)
    if held is None:
        return False
    return order.quantity <= (LIMIT - held if order.side == "buy" else held)


def decide(state):
    view = read_state(state)
    if view["tick"] == 1 and S["tick"] not in (None, 1):
        reset()                                          # tick 1 again: a new match in a file nobody reloaded
    mids = {}
    for a, (bid, ask) in view["quotes"].items():
        mid = (bid + ask) / 2.0
        follows = _follows(a, mid, view["tick"])         # a price that doubled in one tick is bad data
        if follows == "new":
            del S["mid"][a]                              # the remembered price was the bad one
        if follows:
            mids[a] = mid
    if not mids:
        return []                                        # nothing usable: remember nothing, do nothing
    if view["tick"] is not None and view["tick"] == S["tick"]:
        return [o for o in S["orders"] if _fits(o, view["hold"])]     # the same tick twice: same answer
    S["tick"] = view["tick"]
    brake = _brake(view, mids)

    orders, cash = [], view["cash"] or 0.0
    for a in ASSETS:
        if a not in mids:
            continue
        mid, last = mids[a], S["mid"].get(a)
        move = None if last is None else mid / last - 1.0
        headline = about(a, view["news"])
        rule = {"MANGOES": mangoes, "NOVA": nova, "OIL": oil}[a]
        lean, TRUST[a] = rule(mid, move, headline)
        if move is not None and abs(move) < JUMP * S["swing"][a]:
            S["swing"][a] = math.sqrt(0.98 * S["swing"][a] ** 2 + 0.02 * move * move)
        S["mid"][a] = mid
        if a not in view["hold"]:
            continue                                     # never trade a holding we cannot see
        held, (bid, ask) = view["hold"][a], view["quotes"][a]
        size = brake * (wait_back(a, TRUST[a], size_from(a, TRUST[a])) if CHECKS_ON else 1.0)
        if a == "OIL":
            cents = live_step(held, (ask - bid) / 2.0) if LEARN_STEP else 100 * OIL_STEP
            order = patient_order(a, cents / 100.0, held, int(OIL_CAP * size), bid, ask)
        else:
            cross = MANGOES_CROSS if a == "MANGOES" else NOVA_CROSS
            order = lean_order(a, lean, cross, held, int(LIMIT * size), bid, ask)
        if order and order.side == "buy":
            room = int(cash / (order.price + FEE))       # every buy must fit the cash on hand
            order = Buy(a, min(order.quantity, room), order.price) if room > 0 else None
            cash -= order.quantity * (order.price + FEE) if order else 0.0
        if order:
            price = round(min(HIGH, max(LOW, order.price)), 2)   # never a price the kit would reject
            room = LIMIT - held if order.side == "buy" else held
            if 1 <= order.quantity <= room:
                orders.append(Buy(a, order.quantity, price) if order.side == "buy" else Sell(a, order.quantity, price))
                if a == "OIL" and bid < price < ask:
                    S["sent"] = (cents, held)            # a patient order: the next holding says if it filled
    S["orders"] = list(orders)
    return orders


def trade(state):
    try:
        return decide(state)
    except Exception:
        return []                                        # one bad tick must never end the match


reset()
