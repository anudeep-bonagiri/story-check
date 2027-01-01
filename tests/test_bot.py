"""The bot on its own: each rule, each check, and bad input. Needs no starter kit."""
import collections
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot

Quote = collections.namedtuple("Quote", "bid ask mid_price bid_size ask_size")
State = collections.namedtuple("State", "tick market positions cash news")
HALF = {"MANGOES": 0.06, "NOVA": 0.03, "OIL": 0.15}


def state(t, mango=100.0, nova=50.0, oil=250.0, held=(0, 0, 0), news=(), cash=100000.0):
    price = dict(zip(bot.ASSETS, (mango, nova, oil)))
    return State(t, dict((a, Quote(round(p - HALF[a], 2), round(p + HALF[a], 2), p, 50, 50)) for a, p in price.items()),
                 dict(zip(bot.ASSETS, held)), cash, tuple(news))


def order(orders, asset):
    return next((o for o in orders if o.symbol == asset), None)


class Rules(unittest.TestCase):
    def setUp(self):
        bot.reset()
        bot.CHECKS_ON = True

    def test_mangoes_far_under_100_pays_the_spread(self):
        o = order(bot.trade(state(1, mango=96)), "MANGOES")
        self.assertEqual((o.side, o.quantity), ("buy", 100))
        self.assertGreaterEqual(o.price, 96.06)

    def test_mangoes_just_under_100_waits_inside_the_quote(self):
        o = order(bot.trade(state(1, mango=99.8)), "MANGOES")
        self.assertEqual((o.side, o.price), ("buy", 99.75))

    def test_mangoes_above_100_is_sold(self):
        o = order(bot.trade(state(1, mango=103, held=(100, 0, 0))), "MANGOES")
        self.assertEqual((o.side, o.quantity), ("sell", 100))

    def test_nova_follows_moves_but_not_a_news_jump(self):
        for t in range(1, 8):
            orders = bot.trade(state(t, nova=50 * 1.004 ** t))
        self.assertEqual(order(orders, "NOVA").side, "buy")
        bot.reset()
        bot.trade(state(1))
        orders = bot.trade(state(2, nova=52.5, news=["NOVA wins a major payments partnership"]))
        self.assertIsNone(order(orders, "NOVA"))

    def test_oil_earns_the_spread_and_never_chases_news(self):
        o = order(bot.trade(state(1)), "OIL")
        self.assertEqual((o.side, o.quantity, o.price), ("buy", bot.OIL_CAP, 249.86))
        o = order(bot.trade(state(2, oil=264, news=["Shipping delays squeeze crude exports"])), "OIL")
        self.assertLess(o.price, 264)

    def test_buys_fit_the_cash_on_hand(self):
        orders = bot.trade(state(1, mango=95, cash=3000.0))
        spend = sum(o.quantity * (o.price + bot.FEE) for o in orders if o.side == "buy")
        self.assertLessEqual(spend, 3000.0)

    def test_words(self):
        self.assertEqual(bot.direction("shipping delays squeeze crude exports"), 1)
        self.assertEqual(bot.direction("new offshore reserves boost oil supply"), -1)
        self.assertEqual(bot.direction("oil ministers meet"), 0)
        self.assertIsNone(bot.about("OIL", ["Record harvest fills mango warehouses"]))


class FirstInLine(unittest.TestCase):
    """OIL: is our order still first in line? Read from fills alone."""
    def setUp(self):
        bot.reset()
        bot.CHECKS_ON = True

    def offers(self, filled, ticks=300, half=0.15):
        """Cents inside the quote on each tick, when `filled(tick)` says if the last order filled."""
        out, held = [], 0
        for t in range(1, ticks + 1):
            if t > 1 and filled(t):
                held = 20 if held != 20 else 21
            out.append(bot.live_step(held, half))
            bot.S["sent"] = (out[-1], held)
        return out

    def test_stays_one_cent_inside_when_it_fills_as_often_as_a_first_order(self):
        out = self.offers(lambda t: t % 7 < 4)           # 57% of ticks
        self.assertGreater(out.count(1) / len(out), 0.9)

    def test_offers_more_when_it_is_outbid(self):
        out = self.offers(lambda t: t % 8 < 3)           # 37% of ticks, whatever it offers
        self.assertEqual(out[0], 1)
        self.assertGreater(max(out[:100]), 1)

    def test_passes_a_rival_at_two_cents_and_stays_there(self):
        last = [1]

        def filled(t):
            return t % 7 < 4 if last[0] > 2 else t % 8 < 3
        held, out = 0, []
        for t in range(1, 301):
            if t > 1 and filled(t):
                held = 20 if held != 20 else 21
            last[0] = bot.live_step(held, 0.15)
            bot.S["sent"] = (last[0], held)
            out.append(last[0])
        self.assertGreater(sum(c > 2 for c in out[100:]), 150)

    def test_never_offers_a_price_that_earns_nothing(self):
        for half in (0.15, 0.06, 0.03, 0.01):
            bot.reset()
            for cents in self.offers(lambda t: False, half=half):
                self.assertTrue(cents == 1 or half - cents / 100.0 - bot.FEE > 0)

    def test_no_order_is_no_reading(self):
        bot.trade(state(1))
        self.assertEqual(bot.S["sent"][1], 0)
        before = list(bot.S["rival"])
        bot.S["sent"] = None
        bot.trade(state(2))
        self.assertEqual(bot.S["rival"], before)

    def test_switched_off_it_is_one_cent_all_match(self):
        bot.LEARN_STEP = False
        try:
            for t in range(1, 80):
                self.assertEqual(order(bot.trade(state(t)), "OIL").price, 249.86)
        finally:
            bot.LEARN_STEP = True


class Checks(unittest.TestCase):
    def setUp(self):
        bot.reset()
        bot.CHECKS_ON = True

    def test_mangoes_trust_falls_when_the_climb_never_comes(self):
        for t in range(1, 60):
            bot.trade(state(t, mango=100 + (0.3 if t % 2 else -0.3)))
        self.assertEqual(bot.TRUST["MANGOES"], 1.0)
        sold = None
        for t in range(60, 400):
            orders = bot.trade(state(t, mango=max(90.0, 100 - (t - 60) * 0.05), held=(100, 0, 0)))
            o = order(orders, "MANGOES")
            if sold is None and o and o.side == "sell" and o.quantity == 100:
                sold = t
        self.assertEqual(bot.TRUST["MANGOES"], 0.0)
        self.assertIsNotNone(sold)

    def test_checks_off_reads_trust_but_keeps_the_size(self):
        bot.CHECKS_ON = False
        for t in range(1, 300):
            orders = bot.trade(state(t, mango=max(90.0, 100 - t * 0.05), held=(0, 0, 0)))
        self.assertEqual(bot.TRUST["MANGOES"], 0.0)
        self.assertEqual(order(orders, "MANGOES").quantity, 100)

    def test_a_news_jump_is_not_a_broken_promise(self):
        for t in range(1, 60):
            bot.trade(state(t))
        bot.trade(state(60, mango=94, news=["Record harvest fills mango warehouses"]))
        self.assertEqual(bot.TRUST["MANGOES"], 1.0)

    def test_nova_trust_falls_when_moves_stop_carrying_on(self):
        price = 50.0
        for t in range(1, 600):
            price *= 1.005 if t % 2 else 1 / 1.005
            bot.trade(state(t, nova=price))
        self.assertLess(bot.TRUST["NOVA"], 1 / 3.0)

    def test_oil_trust_falls_when_headlines_do_nothing(self):
        bot.trade(state(1))
        bot.trade(state(2, news=["Shipping delays squeeze crude exports"]))
        self.assertEqual(bot.TRUST["OIL"], 0.5)
        o = order(bot.trade(state(3)), "OIL")
        self.assertEqual(o.quantity, bot.OIL_CAP // 2)

    def test_oil_trust_stays_when_the_jump_matches_the_words(self):
        bot.trade(state(1))
        bot.trade(state(2, oil=264, news=["Shipping delays squeeze crude exports"]))
        self.assertEqual(bot.TRUST["OIL"], 1.0)

    def test_after_none_it_waits_for_two_thirds_before_buying_back(self):
        self.assertEqual(bot.wait_back("MANGOES", 0.5, 0.5), 0.5)      # never sold out: half is half
        self.assertEqual(bot.wait_back("MANGOES", 0.27, 0.0), 0.0)     # the check says none
        self.assertEqual(bot.wait_back("MANGOES", 0.34, 0.5), 0.0)     # a little trust back: still none
        self.assertEqual(bot.wait_back("NOVA", 0.34, 0.5), 0.5)        # one asset does not hold out another
        self.assertEqual(bot.wait_back("MANGOES", 0.7, 1.0), 1.0)      # above two thirds: back in
        self.assertEqual(bot.wait_back("MANGOES", 0.5, 0.5), 0.5)      # and half is half again

    def test_with_the_wait_off_it_buys_back_at_once(self):
        bot.WAIT_BACK = False
        try:
            bot.wait_back("MANGOES", 0.27, 0.0)
            self.assertEqual(bot.wait_back("MANGOES", 0.34, 0.5), 0.5)
        finally:
            bot.WAIT_BACK = True

    def test_a_new_match_in_the_same_file_starts_with_an_empty_memory(self):
        fresh = bot.trade(state(1, cash=100000.0))
        bot.trade(state(2, cash=200000.0))                              # a peak from the match before
        bot.trade(state(3, cash=100000.0))
        bot.S["out"].add("MANGOES")
        self.assertEqual(bot.trade(state(1, cash=100000.0)), fresh)
        self.assertEqual((bot.S["out"], bot.S["peak"]), (set(), 100000.0))

    def test_brake_halves_sizes_after_a_fall(self):
        bot.trade(state(1, cash=100000.0))
        o = order(bot.trade(state(2, mango=96, cash=97000.0)), "MANGOES")
        self.assertEqual(o.quantity, 50)


class BadInput(unittest.TestCase):
    def setUp(self):
        bot.reset()

    def test_junk_returns_an_empty_list(self):
        for junk in (None, {}, [], "x", 5, State(1, None, None, None, None), State(1, {}, {}, 0, ()),
                     State(None, {"OIL": None}, {"OIL": "a"}, float("nan"), [None, 3])):
            self.assertEqual(bot.trade(junk), [])

    def test_one_bad_tick_does_not_poison_the_memory(self):
        bot.trade(state(1))
        good = dict(bot.S["mid"]), bot.S["peak"]
        bot.trade(state(2, mango=1e8, nova=1e8, oil=1e8, cash=1e12))
        self.assertEqual((dict(bot.S["mid"]), bot.S["peak"]), good)

    def test_a_bad_first_price_does_not_kill_the_asset(self):
        for bad in (1e8, 5000.0, 1.0, 0.02, 1e-6, 0.0):
            bot.reset()
            bot.trade(state(1, mango=bad, nova=bad, oil=bad, cash=1e11))
            traded = set()
            for t in range(2, 12):
                orders = bot.trade(state(t, mango=96, nova=50 * 1.004 ** t, held=(50, 0, 0)))
                traded.update(o.symbol for o in orders)
            self.assertEqual(sorted(traded), list(bot.ASSETS), bad)
            self.assertAlmostEqual(bot.S["mid"]["MANGOES"], 96.0)
            self.assertLess(bot.S["peak"], 1e6, bad)

    def test_bad_prices_between_good_ones_never_take_over(self):
        bot.trade(state(0))
        for t in range(1, 40):
            bot.trade(state(t + 0.5, mango=1e5, nova=1e5, oil=1e5))
            bot.trade(state(t + 0.5, mango=1e5, nova=1e5, oil=1e5))     # and the same bad tick again
            bot.trade(state(t))
            self.assertAlmostEqual(bot.S["mid"]["MANGOES"], 100.0)

    def test_every_order_is_one_the_kit_accepts(self):
        for price in (0.004, 0.011, 0.02, 0.05, 1.0, 999999.0, 1e6, 1e7):
            for held in (0, 50, 100):
                bot.reset()
                for t in range(1, 8):
                    q = dict((a, Quote(price, price + 0.001, price, 50, 50)) for a in bot.ASSETS)
                    for o in bot.trade(State(t, q, dict((a, held) for a in bot.ASSETS), 1e9, ())):
                        self.assertIs(type(o.quantity), int)
                        self.assertTrue(1 <= o.quantity <= (100 - held if o.side == "buy" else held), o)
                        self.assertTrue(0.01 <= o.price <= 1000000, o)

    def test_long_news_is_still_quick(self):
        import time
        s = state(1, news=["delay " * 2000000] * 50)
        t0 = time.time()
        bot.trade(s)
        self.assertLess(time.time() - t0, 0.05)

    def test_news_as_one_string_is_read(self):
        s = state(1)._replace(news="Shipping delays squeeze crude exports")
        self.assertEqual(bot.read_state(s)["news"], ["Shipping delays squeeze crude exports"])

    def test_same_tick_twice_gets_the_same_answer(self):
        first = bot.trade(state(1, mango=97))
        self.assertEqual(bot.trade(state(1, mango=97)), first)

    def test_same_tick_with_other_holdings_never_repeats_an_order_that_no_longer_fits(self):
        self.assertEqual(order(bot.trade(state(1, mango=96)), "MANGOES").quantity, 100)
        self.assertIsNone(order(bot.trade(state(1, mango=96, held=(100, 0, 0))), "MANGOES"))

    def test_missing_asset_still_trades_the_others(self):
        s = state(1, mango=96)
        del s.market["OIL"], s.positions["OIL"]
        self.assertEqual(sorted(o.symbol for o in bot.trade(s)), ["MANGOES"])

    def test_unknown_holding_is_never_traded(self):
        s = state(1, mango=96)
        s.positions["MANGOES"] = None
        self.assertIsNone(order(bot.trade(s), "MANGOES"))


if __name__ == "__main__":
    unittest.main()
