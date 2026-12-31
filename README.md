# Story Check

A trading bot for QuantHacks that trades each market's story and stops when the story stops being true.

**The file with `trade(state)` is [`bot.py`](bot.py).** Python 3.9 or newer, standard library only, nothing to install.

```sh
python3.9 scripts/get_kit.py
python3.9 -m unittest discover -s tests
python3.9 scripts/run_kit.py --seed 42 --out run.json
```

The first line fetches the event's starter kit into `kit/` (it is not ours to publish). To use your own copy, set `KIT_DIR` to its folder. The last line plays one full match through the kit's own `backtest` command against its 12 demo teams, prints the final value and saves every tick.

You can also run the bot with the kit alone: copy `bot.py` into the kit's `bots/` folder and run `python3 quanthacks.py backtest bots/bot.py`.

## What it does

The challenge page tells a story about each asset. Each rule trades that story from tick one. Beside each rule runs one live check.

| Asset | Story | Rule | Live check | When it fails |
|---|---|---|---|---|
| MANGOES | drifts back to $100 | hold while under $100 | did the promised climb arrive over the last 40 ticks? | sell out |
| NOVA | moves carry on | hold while the recent moves point up | does the next move still agree with the forecast? | sell out |
| OIL | news moves it at once | earn the spread with patient orders, 40 units at most | do big moves and headlines come together? | half size |

A brake halves every size while the account is 2% below its peak.

**What the practice data changed.** We planned to buy OIL on supply headlines. On 60 practice markets the price moved 5.5% on the headline tick and 0.00% over the next five. The news is over before a bot can act, so the bot does not chase it. `python3.9 scripts/measure_stories.py --seeds 60` prints the table.

## Results

The same bot with its checks off and on, on 500 matches never used for tuning. The plan and the pass marks were committed before the run: [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md).

| Market | Matches | Mean profit, off | Mean profit, on | Mean drop, off | Mean drop, on |
|---|---|---|---|---|---|
| The kit's own market | 200 | $6,750 | $6,753 | 0.67% | 0.67% |
| Test market: MANGOES slides to $90 and stays | 100 | $4,156 | $4,665 | 1.02% | 0.71% |
| Test market: NOVA stops trending | 100 | $3,562 | $3,893 | 0.73% | 0.64% |
| Test market: OIL ignores its headlines | 100 | $6,681 | $6,205 | 0.56% | 0.56% |

On the kit's own market the kit's example bot makes $499 on the same 200 matches.

- **Where it struggles.** If OIL stops reacting to news, the check halves the OIL size and that costs $476 a match. The OIL rule never needed the headline.
- **A mark we missed.** We wanted false alarms in at most 15% of normal matches. The planned 200 matches gave 16.0%, and 2,000 fresh ones gave 20.5%. They are short: a size was cut on 0.06% of MANGOES ticks and 0.25% of NOVA ticks, so they cost nothing we can measure.
- **It is not instant.** The MANGOES check needs 79 ticks on average after the slide begins, the NOVA check 149.
- The three test markets are ours. They change one asset inside the kit's exchange (`scripts/markets.py`). Profits come from the kit's 12 demo teams, not from real rivals.

```sh
python3.9 scripts/bench.py          # the table above, about 30 seconds
python3.9 scripts/false_alarms.py   # false alarms over 2,000 normal matches
python3.9 scripts/tune.py           # the 78 versions tried on practice markets 1 to 60
python3.9 scripts/make_replay.py    # the data behind the page in site/
python3.9 -m http.server 8000 --directory site
```

## Files

- `bot.py`: the rules, the checks, the brake
- `scripts/run_kit.py`, `recorder.py`, `ledger.py`: play a match in the kit and log every tick. The kit does not tell a bot its fill prices, so the log works them out from the cash that moved
- `scripts/markets.py`: the three broken test markets
- `scripts/bench.py`, `false_alarms.py`, `tune.py`, `measure_stories.py`: the measurements
- `site/`: the replay page, plain HTML and JavaScript

Fair play: the bot reads only the current and past quotes, headlines, cash and holdings it is given. It never sees a seed or a future price.
