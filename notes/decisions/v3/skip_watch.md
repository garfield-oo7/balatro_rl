# Skip watch: the running table (v3.1 row, 16 Dec 2026)

The owner asked on 15 Dec for a watch on how many blinds the agent skips, and whether late skips for an edition tag
are a bad trade when the agent already holds good jokers. Each finished V3_DEV evaluation adds one row.

**This file was missing from the `v3.1-build` branch.** The full skip-watch note lives at this same path on branch
`origin/v3-skip-watch` (commit `2312ce1a`). It explains what an edition tag does in jackdaw, how a tag counts as
used, A2's skip rate per offered tag, the comparison with `notes/decisions/v3/REPORT.md` section 10, and the two
proposals for the owner. Read it with
`git show origin/v3-skip-watch:notes/decisions/v3/skip_watch.md`. This file carries that note's watch table, with
its columns unchanged and the v3.1 row added, so that the two can be merged by hand. Because the path is the same,
merging the branches will raise an add and add conflict here. Keep the branch's note and fold this table into it.

## The three flags

Compare each copy with A2's copy range, not its pooled figure, because the copies differ a lot. Flag a run to the
owner when a copy goes past A2's highest copy on any of these (the branch's note, and
`notes/decisions/v3/v31/after_eval.md`):

1. Late (Antes 5-8) Small-blind skip rate above 52% (A2 copies: 27%, 33%, 52%).
2. Late edition tags whose free joker was never taken, above 30% (A2 copies: 22%, 30%, 24%).
3. Ante 8 skips that cannot pay off, above 25 per 1,000 games (A2 copies: 0, 2, 25).

## The watch table

| Run | Games | Skips per game | Late Small / Big skip rate (Antes 5-8) | Late edition-tag skips per game reaching Ante 5 | Board full at those | Free joker never taken | Ante 8 skips that cannot pay off |
|---|---|---|---|---|---|---|---|
| v3.0 (census replays, 150 deals per copy) | 450 | 2.72 (evaluation) | 21% / 9% | not recorded | not recorded | not recorded | not recorded |
| A2 (V3_DEV, 1,000 deals per copy) | 3,000 | 4.84 (copies 4.00, 5.01, 5.50) | 37% / 11% | 0.42 (0.34, 0.40, 0.54) | 93% | 26% (22%, 30%, 24%) | 27 (0, 2, 25) |
| v3.1 (V3_DEV, 1,000 deals per copy) | 3,000 | 2.26 (copies 3.38, 0.00, 3.40) | 8% / 1% | 0.07 (0.09, 0.00, 0.13) | 92% | 64% (86%, none to take, 50%) | 0 (0, 0, 0) |

The v3.1 row comes from `notes/decisions/v3/v31/deep_dive/behaviour/skip_watch_copies.py`, which calls
`scripts/skip_watch.py` from `origin/v3-skip-watch` on one copy at a time. Its output is
`notes/decisions/v3/v31/deep_dive/behaviour/tables/q5_skip_watch_row.csv` for the per-copy figures and
`q5_skip_watch_v31_pooled.txt` for the pooled run with its per-tag breakdown. Both evaluations are 1,000 V3_DEV
deals per copy, greedy, arm V3AO1. Counts behind the v3.1 row: 173 late edition-tag skips in the 2,382 games that
reached Ante 5 (s1 66, s2 0, s3 107), the board full at 159 of them, and the free joker never taken after 111
(s1 57, s3 54). A2 s2's skips per game are exactly 5.015 (`summary.json`, 5,015 skips in 1,000 games). This table's
script rounds the stored float to 5.01; the v3.1 readout and entry 78 round it to 5.02.

## Reading of the v3.1 row

- **One flag fires: late edition tags left unused.** s1 left 57 of its 66 late edition-tag skips unused (86%) and s3
  54 of 107 (50%), against the 30% threshold and A2's 22% to 30%. The board was full at 92% of those skips.
- **For s1 this fits its habit of not selling in the shop** (inferred, not tested). An edition tag with a full board
  is only usable if the agent sells a joker to make room. s1 took no free joker after a sale in any of its 756 early
  edition-tag skips either, while s3 sold a joker first after 95 of its 810. s3's wasted late tags need another
  reason, which these records do not give. The habit is specific to the shop: in Antes 4-6 shops s1 sold 1 joker in
  5,300 visits, while selling jokers mid-blind freely (138 times in Antes 4-6 and 154 over
  all antes, counted from `jobs/v31/run/eval/v3_1_30M_dev/results.json`), so "s1 never sells" is wrong as a general
  statement
  (`notes/decisions/advisor/v3_31_deepdive_council_neon.md` section 2).
- **The other two flags are clear by a wide margin.** v3.1 skips far fewer late Small blinds than A2 (8% against
  37%), and it made one Ante 8 skip in 3,000 games, whose tag could still pay off. A2 made 27 that could not,
  almost all in its s3.
- **v3.1 skips far less than A2 late, and about as much at Antes 1-3**, so the flag is about what it does with the
  few late skips it makes, not about skipping too much. The pooled figure (2.26 against 4.84 per game) overstates
  that, because s2's zeros pull it down, and this note's own rule is to compare each copy with A2's copy range.
  Doing so (`v31/deep_dive/behaviour/tables/q5_skip_rate_by_ante.csv`), s1 and s3 sit inside A2's copy range at the
  Ante 2 and Ante 3 Small blinds: they skip 66% and 66% of the Ante 2 Small blinds they reach against A2's 57%, 67%
  and 56%, and 68% and 62% at Ante 3 Small against 61%, 71% and 66%. They fall below A2's lowest copy from Ante 4 (Small 50% and 42% against 51%,
  59% and 62%; Big 13% and 14% against 24%, 41% and 42%), and far below by Antes 5-8 (late Small 7.6% against
  37.1%).
- **s2 never skips at all** in greedy play, in its final and at every curve point, so it has no row to read on
  flags 1 to 3.
- **None of this is tested against wins.** Skips and game length are confounded, and the agent may skip when its
  board is already strong. Only a paired evaluation with late skips masked can answer whether late skipping costs
  wins. That is proposal 1 in the branch's note, and the owner has not approved it.
