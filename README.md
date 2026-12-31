# Story Check

For student teams facing unseen markets: a bot that trades each market's story and stops when the story stops being true.

The bot is `bot.py`. Its entry point is `trade(state)`. It uses Python 3.9 and the standard library only.

## Status

Not proven yet. The bot has not played a match in the QuantHacks starter kit, because the kit is not in this repo yet. There are no results to report.

Two places in `bot.py` are guesses until the kit README is read: the field names in `read_state()` and the order shape in `make_order()`.

## Commands

Run the tests. They use a labelled sample runner with made-up prices in `tests/sample_kit`. They test the plumbing only.

```
python3.9 -m unittest discover -s tests -q
```

Play one full match in the starter kit's own runner. This needs the kit unzipped into `kit/` and its run command on one line in `scripts/kit_run.txt`. Without them it prints one line and stops.

```
python3.9 scripts/run_kit.py --out run.json
```

It prints filled buys and sells per asset, the headlines the bot read, the trust reading per asset, and the portfolio value. Every tick is saved in `run.json`.
