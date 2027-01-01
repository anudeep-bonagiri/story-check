"""The four markets the bot is tested on, all played by the starter kit's own exchange.

  hold       the kit's market, untouched
  mangoes90  TEST MARKET WE MADE: the level MANGOES returns to slides from $100 to $90 and stays
  nova_flat  TEST MARKET WE MADE: NOVA moves no longer carry on
  oil_mute   TEST MARKET WE MADE: OIL headlines arrive and OIL does not react

The kit's matching, fees, background orders, 12 demo teams and score are used as they are. Only the
price of the one asset is changed. These classes exist to test the bot. The bot never sees them.

  python3.9 scripts/markets.py MARKET BOT SEED TABLE.csv     one match, the kit's standings as CSV
"""
import csv
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIT = os.path.abspath(os.environ.get("KIT_DIR") or os.path.join(ROOT, "kit"))
sys.path.insert(0, ROOT)
sys.path.insert(0, KIT)

from arena.engine import Match          # noqa: E402  the kit
from arena.players import roster        # noqa: E402  the kit

MARKETS = ("hold", "mangoes90", "nova_flat", "oil_mute")
SOURCE = {
    "hold": "the starter kit's own market, untouched",
    "mangoes90": "test market we made: the kit's exchange, but MANGOES slides to $90 and stays",
    "nova_flat": "test market we made: the kit's exchange, but NOVA moves do not carry on",
    "oil_mute": "test market we made: the kit's exchange, but OIL does not react to its headlines",
}
SLIDE = 200                             # ticks MANGOES takes to go from $100 to $90
PULL = 0.045                            # the kit's own pull, so $90 pulls as hard as $100 did


def broke_at(market, seed):
    """The first tick on which the story is no longer true. 1 when it never was."""
    return random.Random(seed + 555).randint(150, 400) if market == "mangoes90" else 1


class BrokenMatch(Match):
    def __init__(self, players, seed, length, market):
        self.market, self.start = market, broke_at(market, seed)
        super().__init__(players, seed, length)

    def advance(self):
        before = dict(self.prices)
        if self.market == "nova_flat":
            self.trend = 0
        news = super().advance()
        s = None
        if self.market == "mangoes90" and self.tick >= self.start:
            s = "MANGOES"
            level = 1000 * min(1.0, (self.tick - self.start) / float(SLIDE))      # cents under $100
            self.prices[s] = max(1000, round(self.prices[s] - PULL * level))
        elif self.market == "oil_mute" and news and self.news[0][1] == "OIL":
            s = "OIL"
            self.prices[s] = round(before[s] * (1 + self.rng.gauss(0, .0022)))    # an ordinary tick
        if s:
            self.history[s][-1] = self.prices[s] / 100
            self.open_books()
        return news


def match(market, seed, files=(), demos=12, ticks=1000):
    players = roster(files, demos)
    if market == "hold":
        return Match(players, seed, ticks)
    return BrokenMatch(players, seed, ticks, market)


def play(job):
    """One full match in this process. job = (market, seed, checks on?, {bot numbers to change})."""
    market, seed, on, change = job
    game = match(market, seed, [os.path.join(ROOT, "bot.py")])
    bot = game.players["bot"].__globals__
    unknown = set(change) - set(bot)
    if unknown:
        raise KeyError(unknown)
    bot.update(change, CHECKS_ON=on)
    me, start = game.accounts["bot"], broke_at(market, seed)
    watched = {"mangoes90": "MANGOES", "nova_flat": "NOVA", "oil_mute": "OIL"}.get(market)
    moves, fired, out, cut, last = [], None, None, dict.fromkeys(bot["ASSETS"], 0), me.equity
    for t in range(1, game.length + 1):
        game.step()
        moves.append((me.equity - last) / 100.0)
        last = me.equity
        for a in cut:
            if bot["TRUST"][a] <= 2 / 3.0:               # the reading that first cuts a size
                cut[a] += 1
                if a == watched and fired is None and t >= start:
                    fired = t - start
        if watched and out is None and t >= start and bot["TRUST"][watched] <= 1 / 3.0 and not me.positions[watched]:
            out = t - start                              # the check says none, and none is held
    row = next(r for r in game.standings() if r["name"] == "bot")
    if row["error"]:
        raise RuntimeError("seed %s %s: %s" % (seed, market, row["error"]))
    mean = sum(moves) / len(moves)
    std = math.sqrt(sum((m - mean) ** 2 for m in moves) / len(moves))
    return {"seed": seed, "profit": row["pnl"], "ratio": mean / std if std else 0.0, "drawdown": row["dd"],
            "kit_ratio": me.metrics()[1], "score": row["score"], "cut": cut, "fired": fired, "out": out,
            "rejects": row["rejects"]}


def mean(rows, key):
    return sum(r[key] for r in rows) / float(len(rows))


def main(market, bot, seed, table):
    game = match(market, int(seed), [bot])
    for _ in range(game.length):
        game.step()
    rows = game.standings()
    with open(table, "w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    main(*sys.argv[1:])
