"""How often does a patient OIL order fill when it is first in line, tied, and behind a rival?

  python3.9 scripts/measure_fills.py [--seeds 30] [--workers 6]

Practice markets only. The bot holds its step still, and its own holdings say which orders filled.
The three shares are FILLS in bot.py.
"""
import argparse
import multiprocessing

from rivals import BOT, FIXED, load
from arena.engine import Match
from arena.players import roster

CASES = [("first in line", 0.01, None), ("first in line", 0.03, 0.02), ("tied", 0.03, 0.03), ("behind", 0.01, 0.02)]


def play(job):
    """(orders that waited inside the quote, how many of them filled) in one match."""
    seed, step, rival = job
    bot, seen = load((BOT, dict(FIXED, OIL_STEP=step))), []

    def watched(state):
        orders, q = bot(state), state.market["OIL"]
        waits = any(o.symbol == "OIL" and q.bid < o.price < q.ask for o in orders)
        seen.append((state.positions["OIL"], waits))
        return orders
    players = roster((), 12)
    players["us"] = watched
    if rival:
        players["rival"] = load((BOT, dict(FIXED, OIL_STEP=rival)))
    game = Match(players, seed, 1000)
    for _ in range(game.length):
        game.step()
    pairs = [(now, later) for (now, waits), (later, _) in zip(seen, seen[1:]) if waits]
    return len(pairs), sum(a != b for a, b in pairs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()
    with multiprocessing.Pool(a.workers) as pool:
        for name, step, rival in CASES:
            rows = pool.map(play, [(s, step, rival) for s in range(1, a.seeds + 1)])
            n, filled = sum(r[0] for r in rows), sum(r[1] for r in rows)
            print("%-14s us %d cent(s) inside, rival %-10s  filled on %.1f%% of %d ticks" % (
                name, round(100 * step), "%d cents" % round(100 * rival) if rival else "nobody", 100.0 * filled / n, n))
