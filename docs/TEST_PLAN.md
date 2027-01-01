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

# Rivals in the same match

Written and committed before the change to the bot was written or run.

**Why.** The event page says a bot "competes against other teams", and the kit's README says "Teams compete for fills and can improve quotes." Every number above comes from matches against the kit's 12 demo teams. None of them does that to us. A reviewer that did not build this bot put a copy of it in the same match with one number changed: OIL quoted two cents inside instead of one. On 120 matches the copy made $6,234 and we made $5,621, and we finished ahead in 20% of them. Our OIL order is always one cent inside, so whoever offers one cent more is served first.

**The change to test.** The OIL step stops being a fixed number. The bot reads from its own fills whether its order is still first in line, and moves the step when it is not.

**Rivals.** Four, each alone with us and the 12 demo teams in one match: our own earlier bot (commit 3797f7e) with its OIL step set to 2, 3 and 4 cents, and `scripts/rival_bot.py`, a different bot, at 3 cents.

**Markets.** The kit's own, untouched, 1,000 ticks. Seeds 61001 to 61400 for the four rivals, 62001 to 62200 for the bot without a rival, 63001 to 63100 for six strong bots in one match. The change is worked out on practice seeds 1 to 60 only.

**Pass marks.** All three, or the earlier bot stays.
1. Against each of the four rivals: we make more on average, and we finish ahead in at least 50% of the 400 matches.
2. Without a rival: at most $200 a match less than the earlier bot, and a mean drop at most 0.05 points larger.
3. The live checks still do their job. Marks 1 and 3 of the first plan hold again on new seeds: 5001 to 5200 (hold), 6001 to 6100 (mangoes90), 7001 to 7100 (nova_flat), 8001 to 8100 (oil_mute).

Reported with no mark: six strong bots in one match with no demo teams, the earlier bot against the same rivals, and what the OIL check costs.

**One run** of `python3.9 scripts/rivals.py` and `python3.9 scripts/bench.py`. A miss is reported with its number, and the bot is not changed and rerun on these seeds.

## A mistake in the first run, written down before the second

The run was made with a newer Python than the 3.9 this plan names. From 3.12 on, Python's `sum()` rounds differently, and the kit's demo teams compare sums with prices. So some demo teams trade differently, and about 40% of the matches end a few dollars apart. Our own orders were the same in the match we followed tick by tick until the demo teams differed.

On the newer Python all three marks were met: ahead of the four rivals in 71%, 68%, 59% and 60% of matches, $82 less with no rival, and the live checks still better on both broken markets.

The plan says `python3.9`, so the run on 3.9 is the one that counts, whatever it gives. Same bot, same seeds, nothing changed in between.

## What came out (Python 3.9, 2026-12-31)

`python3.9 scripts/rivals.py` and `python3.9 scripts/bench.py`, bot as committed in 59196c7, saved in `docs/rivals.json` and `docs/results.json`. 30 versions were tried on practice markets 1 to 60 first (`docs/tuning_line.json` lists the last 6).

| Mark | Result |
|---|---|
| 1. ahead of each of four rivals, on average and in at least half of 400 matches | **Met.** 71%, 67%, 60% and 60% of matches, by $375, $312, $206 and $233 a match (+/- 68 to 81). The earlier bot on the same matches: 21%, 27%, 31% and 23% |
| 2. at most $200 less with no rival, drop at most 0.05 points larger | **Met.** $83 less ($6,693 against $6,776), drop 0.652% against 0.649% |
| 3. the live checks still do their job | **Met.** hold: $6,692 on, $6,710 off. MANGOES: $4,949 against $4,462, mean drop 0.67% against 1.01%. NOVA: $4,088 against $3,732, mean drop 0.70% against 0.79% |

No mark was set for these:
- Six strong bots in one match, no demo teams, 100 matches: ours went from fifth ($4,190) to third ($4,688). The bot that always offers 4 cents made $4,768.
- The OIL check costs $473 a match when headlines do nothing.
- A check cut a size in 24.0% of the 200 normal matches, over the 15% the first plan asked for. The rate on 2,000 matches is unchanged at 20.5%, because the checks read prices and not fills.

The tables in the first plan above are the earlier bot, on seeds 1001 to 4100.

**A correction, added after the runs.** The plan says none of the kit's demo teams offers a better OIL price than ours. Some do: four of the twelve put patient OIL orders at the middle price (`kit/arena/players.py`). Both versions of the bot met the same demo teams on the same seeds, so the before and after comparison stands.

# Buying back after a check sold out

Written and committed before the rule was written or run.

**Why.** In the recorded match on the page, the mango check sold out at tick 396, trust rose from 27% to 34% two ticks later, the bot bought 50 back, and one tick after that it sold them again. That round trip lost money. Nothing in `bot.py` stops a buy right after a check has sold out.

**The rule to test.** After a check takes MANGOES or NOVA to none, the bot buys that asset back only when its trust is above two thirds. Two thirds is the line `size_from` already uses for full size, so this adds no new number. OIL is left alone: its check never sells out.

**Bots.** The same `bot.py` twice, checks on in both: with the rule (`WAIT_BACK = True`) and without it.

**Markets.** New seeds, used for nothing before: 21001 to 21200 (hold), 22001 to 22100 (mangoes90), 23001 to 23100 (nova_flat). `python3.9 scripts/buy_back.py`, saved in `docs/buy_back.json`.

**Pass marks.** All three, or the rule is taken out again.
1. mangoes90 and nova_flat: with the rule the bot earns at least as much on average on both, and more on at least one.
2. mangoes90 and nova_flat: the mean drop is at most 0.01 points larger on either.
3. hold: the rule costs at most $20 a match on average.

**One run.** A miss is reported with its number and the rule goes. If the rule stays, `scripts/bench.py` and `scripts/rivals.py` are run again with the final bot on their own seeds, because the tables they print must describe the bot that is handed in. Those seeds play no part in the decision. The two rivals marks above must still be met.

## What came out (Python 3.9, 2026-12-31)

`python3.9 scripts/buy_back.py`, one run, saved in `docs/buy_back.json`. The mark is commit e596a2c, the rule is commit 1ba3de6.

| Mark | Result |
|---|---|
| 1. at least as much profit on both broken markets, more on one | **Met.** MANGOES: $5,001 with the rule, $4,950 without, +$51 a match (+/- 45). NOVA: $4,038 against $3,996, +$42 (+/- 75), which is inside its own range |
| 2. mean drop at most 0.01 points larger | **Met.** MANGOES 0.717% against 0.722%. NOVA 0.678% both ways |
| 3. at most $20 a match on the kit's own market | **Met.** $0 (+/- 1): $6,932 both ways |

The rule stays. Both tables were then run again with the final bot on their own seeds, as planned. The rivals marks are still met: ahead in 71%, 67%, 60% and 60% of 400 matches, $83 less with no rival. On the bench seeds the checks now add $505 a match when MANGOES slides (it was $487) and $328 when NOVA stops trending (it was $356), and cost $21 on the kit's own market (it was $18). So on those seeds the rule helped MANGOES and hurt NOVA a little. The small gain is real only for MANGOES.

# How big a break

Written and committed before `scripts/how_big.py` was run.

**Why.** A fresh reader pointed out that every MANGOES result here rests on one number I chose: the slide is $10. They changed it on the bench seeds and the checks lost money on small slides: about $400 a match when MANGOES slides to $95, and about $880 at $97. So the $10 was doing part of the work, and nothing published said so. They also found that the market called "NOVA stops trending" never trends at all, and that nothing here compares the checks with a plain stop rule.

**The questions.** How big does a break have to be before the checks pay? And do they beat the stop most people would write first?

**Markets.** New seeds, used for nothing before: 24001 to 24100 on every market. The kit's own market. MANGOES slides to $97, $95, $94, $93, $92, $90 and $88. NOVA keeps 75, 50, 25 and 0 percent of its trend from one tick to the next. And NOVA loses its trend at a tick between 150 and 400, where the bench takes it away from the start.

**Bots.** The same `bot.py` three times: checks on, checks off, and a plain stop in place of the checks (sell MANGOES while it has been under $98 for 40 ticks in a row, full size otherwise).

**No pass mark.** This measures a limit, it does not pick a bot. The bot's rules are not changed after it. Every row gets published, the bad ones too, next to the $10 result.

## What came out (Python 3.9, 2026-12-31)

`python3.9 scripts/how_big.py`, one run, saved in `docs/how_big.json`. The plan is commit 03f2b7a.

| Market | No checks | Plain stop | Live checks | Checks add |
|---|---|---|---|---|
| MANGOES slides to $97 | $5,427 | $4,565 | $4,518 | -$909 +/- 99 |
| $95 | $4,990 | $4,420 | $4,543 | -$447 +/- 111 |
| $94 | $4,752 | $4,358 | $4,748 | -$5 +/- 85 |
| $93 | $4,637 | $4,428 | $4,768 | +$131 +/- 78 |
| $92 | $4,478 | $4,565 | $4,822 | +$344 +/- 75 |
| $90 | $4,291 | $4,672 | $4,804 | +$513 +/- 67 |
| $88 | $4,071 | $4,691 | $4,791 | +$720 +/- 68 |
| NOVA keeps 75% of its trend | $4,613 | $4,604 | $4,572 | -$41 +/- 72 |
| NOVA keeps 50% | $4,015 | $4,008 | $4,077 | +$63 +/- 135 |
| NOVA keeps 25% | $3,736 | $3,715 | $3,937 | +$201 +/- 132 |
| NOVA keeps none | $3,625 | $3,624 | $3,932 | +$307 +/- 140 |
| NOVA loses its trend mid-match | $4,391 | $4,382 | $4,606 | +$214 +/- 117 |
| The kit's own market | $6,567 | $6,566 | $6,541 | -$25 +/- 24 |

The mango check breaks even at a slide of about $6. Above that it pays, and below it costs up to $909 a match. It beats the plain stop on every slide but the smallest, $97, where both lose to holding. On the normal market the plain stop is $25 a match better. For NOVA the gain is clear only when a quarter of the trend or less is left. When the trend ends mid-match the checks add $214, less than the $328 in the bench table, where it is missing from the start.

# Rivals it was not tuned on

Written and committed before `scripts/new_rivals.py` was run.

**Why.** The same reader pointed out that `scripts/tune_line.py` picked the settings of the OIL offer by playing the same four rivals the final test uses. The markets were different, the rivals were not. They also found that a fixed offer of 5 cents does about as well against those four, so the test does not show that learning is needed.

**Rivals.** The four from before, and four that had no part in the tuning: our own rules with the OIL offer fixed at 5, 6 and 8 cents, and the different bot at 6 cents.

**Bots.** `bot.py` as it is, and the same bot with its OIL offer fixed at 5 cents.

**Markets.** The kit's own, new seeds: 64001 to 64200 for each rival, 65001 to 65200 with no rival.

**Mark.** Learning is worth keeping if, against the four new rivals, it finishes ahead in at least half of the matches against each one, and more often than the fixed 5 cents on average over the four. If it misses, that is published and the write-up stops saying that learning is what does it.

## What came out (Python 3.9, 2026-12-31)

`python3.9 scripts/new_rivals.py`, one run, saved in `docs/new_rivals.json`. The plan is commit 03f2b7a.

| New rival | Ahead of it, fixed 5 cents | Ahead of it, learning |
|---|---|---|
| This bot's rules, 5 cents inside | 49% | 61% |
| This bot's rules, 6 cents inside | 31% | 58% |
| This bot's rules, 8 cents inside | 44% | 61% |
| A different bot, 6 cents inside | 28% | 53% |

**Met.** Learning is ahead in at least half of the matches against each new rival, and in 58% on average against 38% for the fixed offer. Against the four rivals it was tuned on, the fixed 5 cents is ahead in 70% and learning in 66%, so those four alone do not show that learning is needed. With no rival, the fixed offer makes $456 a match less than learning does.
