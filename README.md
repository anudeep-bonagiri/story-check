# Story Check

A trading bot for QuantHacks that trades each market's story and stops when the story stops being true.

![The live page: with its checks on, the bot sells its mangoes by tick 397 and its line goes flat, while the same bot with checks off keeps falling](media/page.png)

Live page: https://anudeepb.tech/hackathon/quanthacks. It plays back one recorded match on a test market we made.

**The file with `trade(state)` is [`bot.py`](bot.py).** The research report is [`docs/report.pdf`](docs/report.pdf), 3 pages.

## Run it

Python 3.9 or newer, standard library only, nothing to install and no keys. Tested on Python 3.9.6 and 3.15.2 on macOS.

```sh
git clone https://github.com/anudeep-bonagiri/story-check.git && cd story-check
python3 scripts/get_kit.py
python3 -m unittest discover -s tests
python3 scripts/run_kit.py --seed 42 --out run.json
```

`get_kit.py` fetches the event's starter kit into `kit/` (it is not ours to publish). To use your own copy, set `KIT_DIR` to its folder. `run_kit.py` plays one full match through the kit's own `backtest` command against its 12 demo teams, prints the final value and saves every tick.

To open the page on your own machine, at http://localhost:8000 (it needs no kit):

```sh
python3 -m http.server 8000 --directory site
```

You can also run the bot with the kit alone: copy `bot.py` into the kit's `bots/` folder and give `bots/bot.py` to the kit's own `backtest` command, as its README shows.

## What it does

The challenge page tells a story about each asset. Each rule trades that story from tick one. Beside each rule runs one live check.

| Asset | Story | Rule | Live check | When it fails |
|---|---|---|---|---|
| MANGOES | drifts back to $100 | hold while under $100 | did the promised climb arrive over the last 40 ticks? | sell out, and buy back only when trust is above two thirds |
| NOVA | moves carry on | hold while the recent moves point up | does the next move still agree with the forecast? | sell out, same wait |
| OIL | news moves it at once | earn the spread with patient orders, 40 units at most | do big moves and headlines come together? | half size |

A brake halves every size while the account is 2% below its peak. The worst drop in the 500 test matches below was 1.73%, so it never had to fire there.

**Is our OIL order still first in line?** In a shared match, whoever offers one cent more is served first, and a bot cannot see the other orders. It can see whether its last order filled. On practice markets an OIL order that is first in line fills on 57% of ticks, tied 47%, behind a rival 37%. After every order the bot updates its belief about where the best rival stands (Bayes' rule), and makes the offer that should put it furthest ahead of that rival. `python3.9 scripts/measure_fills.py` prints the three shares.

**What the practice data changed.** We planned to buy OIL on supply headlines. On 60 practice markets the price moved 5.5% on the headline tick and 0.00% over the next five. The news is over before a bot can act, so the bot does not chase it. `python3.9 scripts/measure_stories.py --seeds 60` prints the table.

## Results

Each plan and its pass marks were committed before the run: [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md). No market below was used for tuning.

**A strong rival in the same match.** The kit's 12 demo teams follow simple rules (on the kit's own score ours averages 99.65 of 100 against them), so we put four stronger bots in with them, one at a time, 400 matches each. "Before" is this bot with its OIL offer fixed at one cent inside the quote.

| Rival | Ahead of it, before | Ahead of it, now | Mean profit now, ours and theirs |
|---|---|---|---|
| Our own bot, 2 cents inside | 21% | 71% | $6,060 and $5,681 |
| Our own bot, 3 cents inside | 26% | 67% | $5,924 and $5,612 |
| Our own bot, 4 cents inside | 30% | 60% | $5,801 and $5,592 |
| A different bot, 3 cents inside | 22% | 60% | $6,122 and $5,890 |

With no rival in the match it costs $83: $6,693 against $6,776. With six strong bots in one match and no demo teams, ours moved from fifth to third. Two still made more than our $4,686: the one that always offers 4 cents ($4,769) and the different bot ($4,714).

**The live checks.** The same bot with its checks off and on, on 500 matches. The drop is the worst fall from the peak in any one match, which is what the event scores. The last column is what the checks add per match on the same markets, with its 95% range.

| Market | Matches | Mean profit, off | Mean profit, on | Worst drop, off | Worst drop, on | Checks add |
|---|---|---|---|---|---|---|
| The kit's own market | 200 | $6,710 | $6,689 | 1.73% | 1.73% | -$21 +/- 18 |
| Test market: MANGOES slides to $90 and stays | 100 | $4,462 | $4,967 | 1.84% | 1.19% | +$505 +/- 68, more in 91 of 100 |
| Test market: NOVA stops trending | 100 | $3,732 | $4,060 | 1.50% | 1.16% | +$328 +/- 106, more in 77 of 100 |
| Test market: OIL ignores its headlines | 100 | $6,853 | $6,380 | 0.90% | 0.93% | -$473 +/- 63 |

On the kit's own market the kit's example bot makes $459 on the same 200 matches. The kit rejected none of our orders in these matches, checks on or off.

**Risk, scored the kit's way.** The kit's README scores risk as profit divided by the square root of the sum of squared tick profits. Checks off and on: 4.42 and 4.41 on the kit's own market, 2.63 and 3.86 when MANGOES slides, 2.54 and 2.98 when NOVA stops trending, 5.21 and 5.03 when OIL ignores its headlines. So the checks do nothing for this ratio while the stories hold, and lift it when one breaks.

- **Where it struggles.** If OIL stops reacting to news, the check halves the OIL size and that costs $473 a match. The OIL rule never needed the headline.
- **A mark we missed.** We wanted false alarms in at most 15% of normal matches. The 200 matches above gave 24.0%, and 2,000 more gave 20.5%. Each one cuts the size for about 5 ticks on MANGOES and 23 on NOVA. On the normal market the checks cost $21 a match.
- **It is not instant.** On average the MANGOES check first cuts the size 80 ticks after the slide begins, and the bot holds none 93 ticks after it. For NOVA that is 146 and 209. `scripts/bench.py` prints all four.
- **It can still trade back and forth.** In the match on the page, trust crossed the two-thirds line twice, so the bot sold 50 MANGOES at $96.45 and bought them back at $98.43. After a full sell-out it now waits for trust above two thirds before buying back. On 400 fresh matches that rule added $51 (+/- 45) a match when MANGOES slides and $42 (+/- 75) when NOVA stops trending, which is inside its own range, and cost nothing on the normal market (`scripts/buy_back.py`).
- **Use Python 3.9 to get these exact numbers.** From 3.12 on, `sum()` rounds differently and the kit's demo teams trade a little differently. We ran the rivals test on both, and it met its marks on both.
- The three test markets are ours. They change one asset inside the kit's exchange (`scripts/markets.py`). The rivals are bots we tested against, not other teams' entries.

```sh
python3.9 scripts/rivals.py         # the first table, about two minutes
python3.9 scripts/bench.py          # the second table, about 30 seconds
python3.9 scripts/buy_back.py       # the buy-back rule on and off, 400 fresh matches
python3.9 scripts/false_alarms.py   # false alarms over 2,000 normal matches
python3.9 scripts/speed.py          # time per trade(state) call, about 0.06 ms on a Mac
python3.9 scripts/tune.py           # the first 78 versions tried on practice markets 1 to 60
python3.9 scripts/tune_line.py      # the last 6 of 30 tried for the OIL offer, on the same 60 markets
python3.9 scripts/make_replay.py    # the data behind the page in site/
python3.9 -m http.server 8000 --directory site
```

## Files

- `bot.py`: the rules, the checks, the brake
- `scripts/run_kit.py`, `recorder.py`, `ledger.py`: play a match in the kit and log every tick. The kit does not tell a bot its fill prices, so the log works them out from the cash that moved
- `scripts/markets.py`: the three broken test markets
- `scripts/rivals.py`, `rival_bot.py`: strong rivals in the same match, one of them a different bot
- `scripts/bench.py`, `buy_back.py`, `false_alarms.py`, `tune.py`, `tune_line.py`, `measure_stories.py`, `measure_fills.py`, `speed.py`: the other measurements
- `site/`: the replay page, plain HTML and JavaScript
- `checks/`: the checks we built against, one per part of the build. `tests/` is the suite to run
- `docs/report.pdf`: the research report, printed from `docs/report.html`. `docs/media/`: the write-up's pictures

Fair play: the bot reads only the current and past quotes, headlines, cash and holdings it is given. It never sees a seed or a future price.

AI tools, as the event's rules ask: Claude Code, Anthropic's coding agent, helped write the code, tests and text in this repo (models Claude Opus 5.6 and Claude Fable 5.2). A second Claude Code session that had not seen the build reviewed the bot, found the OIL weakness described above and wrote `scripts/rival_bot.py`. The bot itself calls no AI model. The exchange and the demo teams are the event's starter kit. The page's typeface is Switzer by Indian Type Foundry.
