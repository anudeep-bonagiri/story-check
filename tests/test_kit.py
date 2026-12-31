"""The bot inside the event's starter kit. Skipped, and says so, when the kit is not here."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.abspath(os.environ.get("KIT_DIR") or os.path.join(ROOT, "kit"))
ASSETS = ("MANGOES", "NOVA", "OIL")


def run_kit(*args, **env):
    p = subprocess.run([sys.executable, os.path.join("scripts", "run_kit.py")] + list(args), cwd=ROOT,
                       env=dict(os.environ, **env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, timeout=60)
    return p.returncode, p.stdout


class NoKit(unittest.TestCase):
    def test_no_kit_is_one_plain_line_and_no_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "o.json")
            code, text = run_kit("--out", out, KIT_DIR=tmp)
            self.assertNotEqual(code, 0)
            self.assertFalse(os.path.exists(out))
            self.assertEqual(len(text.strip().splitlines()), 1)


@unittest.skipUnless(os.path.isfile(os.path.join(KIT, "quanthacks.py")), "no starter kit: run scripts/get_kit.py")
class InTheKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.runs = {}
        for market in ("hold", "mangoes90"):
            for checks in ("on", "off"):
                out = os.path.join(cls.tmp.name, "%s-%s.json" % (market, checks))
                code, text = run_kit("--market", market, "--checks", checks, "--seed", "7", "--out", out)
                assert code == 0, text
                with open(out) as f:
                    cls.runs[market, checks] = json.load(f)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_match_with_no_rejected_orders(self):
        for run in self.runs.values():
            self.assertEqual([r["t"] for r in run["ticks"]], list(range(1, 1001)))
            self.assertEqual(run["kit"]["rejects"], 0)

    def test_our_last_equity_is_the_kits_own_final_value(self):
        for run in self.runs.values():
            self.assertAlmostEqual(run["ticks"][-1]["equity"], run["kit"]["value"], places=2)

    def test_fills_explain_every_dollar(self):
        for run in self.runs.values():
            cash = 100000.0
            hold = dict.fromkeys(ASSETS, 0)
            for row in run["ticks"]:
                self.assertEqual(row["hold"], hold)
                for f in row["fills"]:
                    n = f["qty"] if f["side"] == "buy" else -f["qty"]
                    hold[f["asset"]] += n
                    cash -= n * f["price"] + 0.01 * f["qty"]
            value = cash + sum(hold[a] * run["ticks"][-1]["mid"][a] for a in ASSETS)
            self.assertAlmostEqual(value, run["kit"]["value"], delta=1.0)     # fill prices are kept to 4 places

    def test_checks_change_the_bot_and_never_the_market(self):
        on, off = self.runs["mangoes90", "on"], self.runs["mangoes90", "off"]
        self.assertEqual([r["mid"] for r in on["ticks"]], [r["mid"] for r in off["ticks"]])
        self.assertEqual(on["ticks"][-1]["hold"]["MANGOES"], 0)
        self.assertGreater(off["ticks"][-1]["hold"]["MANGOES"], 0)

    def test_the_bench_and_the_runner_agree_to_the_cent(self):
        code = ("import sys; sys.path.insert(0, 'scripts'); from markets import play; "
                "print(play(('mangoes90', 7, True, {}))['profit'], play(('hold', 7, False, {}))['profit'])")
        p = subprocess.run([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE, universal_newlines=True)
        a, b = map(float, p.stdout.split())
        self.assertAlmostEqual(a, self.runs["mangoes90", "on"]["kit"]["profit"], places=2)
        self.assertAlmostEqual(b, self.runs["hold", "off"]["kit"]["profit"], places=2)


if __name__ == "__main__":
    unittest.main()
