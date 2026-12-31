# Test plan

Written and committed before the bench was run on these markets.

**Question.** What do the live checks cost when the stories hold, and what do they save when one breaks?

**Bots.** The same `bot.py` twice: checks on, and `CHECKS_ON = False`. With checks off, trust is still read but never changes a size.

**Markets.** All in the starter kit's exchange, 1,000 ticks, against its 12 demo teams.

| Batch | Seeds | What it is |
|---|---|---|
| hold | 1001 to 1200 | the kit's own market, untouched |
| mangoes90 | 2001 to 2100 | test market we made: MANGOES slides from $100 to $90 and stays |
| nova_flat | 3001 to 3100 | test market we made: NOVA moves do not carry on |
| oil_mute | 4001 to 4100 | test market we made: OIL ignores its own headlines |

Numbers in the bot were set on seeds 1 to 60 only. None of those is used here.

**Pass marks.**
1. hold: checks on earns at least 98% of what checks off earns.
2. hold: a check cuts a size in at most 15% of matches (false alarms).
3. mangoes90 and nova_flat: checks on earns more on average, and its mean drop is smaller.
4. oil_mute: we expect the check to cost money here. The OIL rule never bets on the headline, so a silent headline does not hurt it. The cost gets reported, whatever it is.

**One run.** If a mark is missed, the miss is reported with the number. The bot is not changed and rerun on the same seeds.

## What came out (one run, 2026-12-31)

`python3.9 scripts/bench.py`, saved in `docs/results.json`.

| Mark | Result |
|---|---|
| 1. checks cost at most 2% when the stories hold | **Met.** $6,753 with checks, $6,750 without, over 200 matches |
| 2. false alarms in at most 15% of matches | **Missed.** 16.0%: NOVA 10.0%, MANGOES 6.5%, OIL 0.5% |
| 2b. the same rate on 2,000 fresh matches, run afterwards because 200 is a small sample | **20.5%** (+/- 1.8), so the miss is bigger than the planned run showed. MANGOES 10.7%, NOVA 10.9%, OIL 0.1% (`python3.9 scripts/false_alarms.py`) |
| 3. more profit and a smaller drop when a story breaks | **Met.** MANGOES: $4,665 against $4,156, mean drop 0.71% against 1.02%. NOVA: $3,893 against $3,562, mean drop 0.64% against 0.73% |
| 4. the OIL check costs money when headlines do nothing | **As expected.** $6,205 with the check, $6,681 without: it costs $476 a match |
