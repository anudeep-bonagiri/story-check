"""Wiring tests. They use tests/sample_kit, a labelled stand-in with made-up prices.
They show the plumbing works. They say nothing about the real kit or about profit."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import bot

ASSETS = ("MANGOES", "NOVA", "OIL")
SAMPLE = os.path.join(ROOT, "tests", "sample_kit")
RUN = "{python} run.py --bot {bot} --seed {seed}"


def run_kit(args, kit, command=RUN):
    env = dict(os.environ, KIT_DIR=kit)
    env.pop("KIT_RUN", None)
    if command:
        env["KIT_RUN"] = command
    p = subprocess.run([sys.executable, os.path.join("scripts", "run_kit.py")] + args, cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
    return p.returncode, p.stdout


class NoKit(unittest.TestCase):
    def test_empty_folder_is_refused_in_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o.json")
            rc, text = run_kit(["--out", out], tmp)
            self.assertNotEqual(rc, 0)
            self.assertFalse(os.path.exists(out))
            self.assertEqual(len(text.strip().splitlines()), 1)

    def test_kit_without_a_run_command_is_refused(self):
        if os.path.isfile(os.path.join(ROOT, "scripts", "kit_run.txt")):
            self.skipTest("scripts/kit_run.txt is set")
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o.json")
            rc, text = run_kit(["--out", out], SAMPLE, command=None)
            self.assertNotEqual(rc, 0)
            self.assertFalse(os.path.exists(out))
            self.assertEqual(len(text.strip().splitlines()), 1)

    def test_a_runner_that_fails_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o.json")
            rc, text = run_kit(["--out", out], SAMPLE, command="{python} no_such_file.py")
            self.assertNotEqual(rc, 0)
            self.assertFalse(os.path.exists(out))


class SampleMatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "o.json")
        cls.rc, cls.text = run_kit(["--out", cls.out, "--seed", "3"], SAMPLE)
        with open(cls.out) as f:
            cls.data = json.load(f)
        cls.ticks = cls.data["ticks"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_source_says_sample(self):
        self.assertEqual(self.rc, 0, self.text)
        self.assertIn("SAMPLE", self.data["source"])

    def test_every_tick_is_logged_in_the_agreed_shape(self):
        self.assertEqual(len(self.ticks), 1000)
        for row in self.ticks:
            for a in ASSETS:
                self.assertGreater(row["mid"][a], 0)
                self.assertTrue(0 <= row["trust"][a] <= 1)
                self.assertTrue(0 <= row["hold"][a] <= 100)
            assets = [o["asset"] for o in row["orders"]]
            self.assertEqual(len(assets), len(set(assets)))
        self.assertAlmostEqual(self.ticks[0]["equity"], 100000.0, delta=1000)

    def test_headlines_and_fills_are_seen(self):
        self.assertTrue(any(row["headline"] for row in self.ticks))
        for a in ASSETS:
            sides = set(f["side"] for row in self.ticks for f in row["fills"] if f["asset"] == a)
            self.assertEqual(sides, {"buy", "sell"}, a)

    def test_fills_add_up_to_holdings(self):
        hold = dict((a, 0) for a in ASSETS)
        for i, row in enumerate(self.ticks[:-1]):
            for f in row["fills"]:
                hold[f["asset"]] += f["qty"] if f["side"] == "buy" else -f["qty"]
            self.assertEqual(hold, self.ticks[i + 1]["hold"])

    def test_checks_off_reaches_the_bot(self):
        out = os.path.join(self.tmp.name, "off.json")
        rc, text = run_kit(["--out", out, "--seed", "3", "--checks", "off"], SAMPLE)
        self.assertEqual(rc, 0, text)
        with open(out) as f:
            self.assertIn("checks off", json.load(f)["source"])


class BotAlone(unittest.TestCase):
    def setUp(self):
        bot.reset()

    def state(self, t, mango=100.0, held=0, headline=None):
        return {"tick": t, "headline": headline, "cash": 100000.0,
                "quotes": {"MANGOES": {"bid": mango - 0.05, "ask": mango + 0.05},
                           "NOVA": {"bid": 49.95, "ask": 50.05}, "OIL": {"bid": 74.95, "ask": 75.05}},
                "holdings": {"MANGOES": held, "NOVA": 0, "OIL": 0}}

    def test_odd_input_returns_a_list(self):
        for junk in (None, {}, [], "x", 5, {"quotes": {"MANGOES": {"bid": "a", "ask": None}}},
                     {"quotes": {"MANGOES": {"bid": 0, "ask": 0}}, "holdings": {"MANGOES": 1e9}}):
            self.assertIsInstance(bot.trade(junk), list)

    def test_same_tick_twice_changes_nothing(self):
        first = bot.trade(self.state(1))
        n = bot.S["n"]
        self.assertEqual(bot.trade(self.state(1)), first)
        self.assertEqual(bot.S["n"], n)

    def test_orders_never_leave_zero_to_hundred(self):
        for t in range(1, 300):
            for held in (0, 37, 100):
                bot.S["last_tick"] = None
                for o in bot.trade(self.state(t, mango=100.0 - (t % 7), held=held)):
                    if o["asset"] == "MANGOES":
                        after = held + o["qty"] if o["side"] == "buy" else held - o["qty"]
                        self.assertTrue(0 <= after <= 100)

    def test_mangoes_trust_falls_when_the_dip_never_closes(self):
        for t in range(1, 60):
            bot.trade(self.state(t, mango=100.0 + (1 if t % 2 else -1)))
        self.assertEqual(bot.TRUST["MANGOES"], 1.0)
        fell_at = None
        for t in range(60, 700):
            bot.trade(self.state(t, mango=max(90.0, 100.0 - (t - 60) * 0.1), held=100))
            if fell_at is None and bot.TRUST["MANGOES"] < 0.5:
                fell_at = t
        self.assertIsNotNone(fell_at)

    def test_oil_buys_on_a_supply_hit_and_not_on_a_glut(self):
        bot.trade(self.state(1))
        up = bot.trade(self.state(2, headline="Major shipping delays hit oil supply"))
        self.assertTrue(any(o["asset"] == "OIL" and o["side"] == "buy" and o["qty"] == 100 for o in up))
        bot.reset()
        bot.trade(self.state(1))
        down = bot.trade(self.state(2, headline="Oil glut as output resumes"))
        self.assertFalse(any(o["asset"] == "OIL" for o in down))


if __name__ == "__main__":
    unittest.main()
