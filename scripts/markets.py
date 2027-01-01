"""The four markets the bot is tested on, all played by the starter kit's own exchange.

  hold       the kit's market, untouched
  mangoes90  TEST MARKET I MADE: the level MANGOES returns to slides from $100 to $90 and stays
  nova_flat  TEST MARKET I MADE: NOVA moves no longer carry on
  oil_mute   TEST MARKET I MADE: OIL headlines arrive and OIL does not react

scripts/how_big.py also plays milder breaks: mangoes97 to mangoes88 (the level MANGOES slides to, in dollars)
nova_keep25 to nova_keep75 (the percent of its trend NOVA keeps), and nova_stop (the trend ends mid-match).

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
    "mangoes90": "test market I made: the kit's exchange, but MANGOES slides to $90 and stays",
    "nova_flat": "test market I made: the kit's exchange, but NOVA moves do not carry on",
    "oil_mute": "test market I made: the kit's exchange, but OIL does not react to its headlines",
}
SLIDE = 200                             # ticks MANGOES takes to go from $100 to $90
PULL = 0.045                            # the kit's own pull, so $90 pulls as hard as $100 did


def source(market):
    """One line that says where a market comes from."""
    d = size_of(market, "mangoes")
    return SOURCE.get(market) or "test market I made: the kit's exchange, but MANGOES slides to $%d and stays" % d


def size_of(market, prefix):
    """The number at the end of a market's name: mangoes95 is 95, nova_keep50 is 50. None for other markets."""
    return int(market[len(prefix):]) if market.startswith(prefix) else None


def broke_at(market, seed):
    """The first tick on which the story is no longer true. 1 when it never was."""
    return random.Random(seed + 555).randint(150, 400) if market.startswith("mangoes") or market == "nova_stop" else 1


class BrokenMatch(Match):
    def __init__(self, players, seed, length, market):
        self.market, self.start = market, broke_at(market, seed)
        self.slides_to, self.keeps = size_of(market, "mangoes"), size_of(market, "nova_keep")
        super().__init__(players, seed, length)

    def advance(self):
        before = dict(self.prices)
        if self.market == "nova_flat" or (self.market == "nova_stop" and self.tick + 1 >= self.start):
            self.trend = 0
        elif self.keeps is not None:
            self.trend *= self.keeps / 100.0
        news = super().advance()
        s = None
        if self.slides_to is not None and self.tick >= self.start:
            s = "MANGOES"
            level = 100 * (100 - self.slides_to) * min(1.0, (self.tick - self.start) / float(SLIDE))      # cents under $100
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


def plain_stop(bot):
    """Swap the live checks for the stop most people would write first. The trading rules stay the same."""
    rule, under = bot["mangoes"], []

    def mangoes(mid, move, headline):
        under.append(mid < 98.0)
        return rule(mid, move, headline)[0], 0.0 if len(under) >= 40 and all(under[-40:]) else 1.0
    bot.update(mangoes=mangoes, size_from=lambda asset, trust: trust if asset == "MANGOES" else 1.0)


def play(job):
    """One full match in this process. job = (market, seed, checks on?, {bot numbers to change}).

    checks "stop" = no live checks, and one plain rule instead: sell MANGOES while it has been under $98
    for 40 ticks in a row."""
    market, seed, on, change = job
    game = match(market, seed, [os.path.join(ROOT, "bot.py")])
    bot = game.players["bot"].__globals__
    unknown = set(change) - set(bot)
    if unknown:
        raise KeyError(unknown)
    bot.update(change, CHECKS_ON=bool(on))
    if on == "stop":
        plain_stop(bot)
    me, start = game.accounts["bot"], broke_at(market, seed)
    watched = next((a for name, a in (("mangoes", "MANGOES"), ("nova", "NOVA"), ("oil", "OIL")) if market.startswith(name)), None)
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
