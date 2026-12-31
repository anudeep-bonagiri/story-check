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
