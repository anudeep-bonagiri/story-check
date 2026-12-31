"""What is each story worth? Measured on practice markets, from quotes and headlines only.

  python3.9 scripts/measure_stories.py [--seeds 40]

Uses the kit's own `history` command (the one that made practice.csv) for seeds 1 to N. Those are
tuning markets: none of them is used in the held-out test. Prints:
  MANGOES  what share of the gap to $100 closes per tick
  NOVA     how much of one tick's move shows up in the next one, and how fast that fades
  OIL      how far the price moves on the headline tick, and how far after it, when a bot can act
"""
import argparse
import csv
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.environ.get("KIT_DIR") or os.path.join(os.path.dirname(HERE), "kit"))
AFTER = (1, 5, 10, 40)
SIGN = {"storm": 1, "harvest": -1, "reserves": -1, "delays": 1, "partnership": 1, "unlock": -1}


def load(seed):
    sys.path.insert(0, KIT)
    from quanthacks import history
    out, news = {}, []
    for r in csv.DictReader(io.StringIO(history(seed, 1000).decode())):
        out.setdefault(r["symbol"], []).append(float(r["mid_price"]))
        if r["headline"]:
            news.append((int(r["tick"]) - 1, r["symbol"], r["headline"]))
    return out, news


def mean_se(v):
    m = sum(v) / len(v)
    return m, math.sqrt(sum((x - m) ** 2 for x in v) / max(1, len(v) - 1) / len(v))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=40)
    n = p.parse_args().seeds
    gap2 = gapmove = 0.0
    noise = []
    lag = dict((k, [0.0, 0.0]) for k in range(1, 9))
    jump, after = {}, {}
    for seed in range(1, n + 1):
        px, news = load(seed)
        hit = dict(((i, s), h) for i, s, h in news)
        ret = dict((s, [None] + [b / a - 1 for a, b in zip(v, v[1:])]) for s, v in px.items())
        for i in range(1, 1000):
            if (i, "MANGOES") not in hit:
                g = 100.0 / px["MANGOES"][i - 1] - 1
                gap2 += g * g
                gapmove += g * ret["MANGOES"][i]
                noise.append((g, ret["MANGOES"][i]))
        nova = [None if (i, "NOVA") in hit else r for i, r in enumerate(ret["NOVA"])]
        for k in lag:
            for i in range(1 + k, 1000):
                if nova[i] is not None and nova[i - k] is not None:
                    lag[k][0] += nova[i] * nova[i - k]
                    lag[k][1] += nova[i - k] ** 2
        for i, s, h in news:
            d = next(v for w, v in SIGN.items() if w in h)
            if i:
                jump.setdefault(s, []).append(d * ret[s][i] * 100)
            for a in AFTER:
                if i + a < 1000:
                    after.setdefault((s, a), []).append(d * (px[s][i + a] / px[s][i] - 1) * 100)
    pull = gapmove / gap2
    sd = math.sqrt(sum((r - pull * g) ** 2 for g, r in noise) / len(noise))
    print("%d practice markets (seeds 1 to %d), quotes and headlines only" % (n, n))
    print("MANGOES  closes %.1f%% of its gap to $100 per tick; normal swing %.2f%% a tick" % (100 * pull, 100 * sd))
    print("NOVA     share of a move seen again k ticks later: " +
          ", ".join("%d: %.3f" % (k, a / b) for k, (a, b) in lag.items()))
    for s in ("OIL", "NOVA", "MANGOES"):
        m, se = mean_se(jump[s])
        print("%-8s on the headline tick, the way the words say: %+.2f%% (n=%d, smallest %+.2f%%)" % (
            s, m, len(jump[s]), min(jump[s])))
        print("         after it, when a bot can act: " + ", ".join(
            "%d ticks %+.2f%% (+/-%.2f)" % ((a,) + tuple(x if i == 0 else 2 * x for i, x in enumerate(mean_se(after[(s, a)]))))
            for a in AFTER))


if __name__ == "__main__":
    main()
