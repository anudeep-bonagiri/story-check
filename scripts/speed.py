"""How long one trade(state) call takes. One full match, each call timed on its own.

  python3.9 scripts/speed.py [SEED]
"""
import os
import sys
import time

from markets import ROOT, match

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
game = match("hold", seed, [os.path.join(ROOT, "bot.py")])
trade, took = game.players["bot"], []


def timed(state):
    t = time.perf_counter()
    orders = trade(state)
    took.append(time.perf_counter() - t)
    return orders


game.players["bot"] = timed
for _ in range(game.length):
    game.step()
took.sort()
print("%d calls: middle %.3f ms, slowest %.3f ms, all together %.0f ms" % (
    len(took), 1000 * took[len(took) // 2], 1000 * took[-1], 1000 * sum(took)))
