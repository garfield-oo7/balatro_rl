# Skip watch: the running table (created 16 Dec 2026, v3.1 row)

The owner asked on 15 Dec for a watch on how many blinds the agent skips, and whether late skips for an edition tag
are a bad trade when the agent already holds good jokers. Each finished V3_DEV evaluation adds one row per copy and
one pooled row.

**This file was missing from the `v3.1-build` branch.** The full skip-watch note, which explains what an edition tag
does in jackdaw, how a tag counts as used, A2's skip rates per offered tag and the comparison with
`notes/decisions/v3/REPORT.md` section 10, lives at this same path on branch `origin/v3-skip-watch` (commit
`2312ce1a`). Read it there with `git show origin/v3-skip-watch:notes/decisions/v3/skip_watch.md`. Because the path is
the same, merging the two branches will raise an add and add conflict on this file. Keep the branch's note and
append this table to it.

## The three flags

A copy is flagged when it goes past A2's worst copy (`notes/decisions/v3/v31/after_eval.md`):

1. Late (Antes 5-8) Small-blind skip rate above 52%.
2. Late edition tags whose free joker was never taken, above 30%.
3. Ante 8 skips that cannot pay off, above 25 per 1,000 games.

## The table

Source: `notes/decisions/v3/v31/deep_dive/behaviour/skip_watch_copies.py`, which calls `scripts/skip_watch.py` from
`origin/v3-skip-watch` on one copy at a time. Full output:
`notes/decisions/v3/v31/deep_dive/behaviour/tables/q5_skip_watch_row.csv` (per copy) and
`q5_skip_watch_v31_pooled.txt` (v3.1 pooled, with the per-tag breakdown). Both evaluations are 1,000 V3_DEV deals
per copy, greedy, arm V3AO1.

| Recipe | Copy | Games | Skips per game | Late Small skip rate | Late edition-tag skips | Board full at those skips | Free joker never taken | Ante 8 skips that cannot pay off, per 1,000 | Flag |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| v3.1 | s1 | 1,000 | 3.38 | 11.3% | 66 | 92.4% | 86.4% (57) | 0.0 | late edition tags unused |
| v3.1 | s2 | 1,000 | 0.00 | 0.0% | 0 | n/a | n/a | 0.0 | none |
| v3.1 | s3 | 1,000 | 3.40 | 12.0% | 107 | 91.6% | 50.5% (54) | 0.0 | late edition tags unused |
| v3.1 | pooled | 3,000 | 2.26 | 7.6% | 173 | 91.9% | 64.2% (111) | 0.0 | late edition tags unused |
| A2 | s1 | 1,000 | 4.00 | 27.4% | 299 | 92.6% | 22.4% (67) | 0.0 | none |
| A2 | s2 | 1,000 | 5.01 | 32.6% | 354 | 93.8% | 29.9% (106) | 2.0 | none |
| A2 | s3 | 1,000 | 5.50 | 51.7% | 476 | 91.6% | 24.4% (116) | 25.0 | none |
| A2 | pooled | 3,000 | 4.84 | 37.1% | 1,129 | 92.6% | 25.6% (289) | 9.0 | none |

An edition-tag skip is a skip for a Polychrome, Holographic or Foil tag, which makes the next editionless joker in a
shop free and gives it that edition. "Late" means Antes 5-8. The count in brackets is the number of those skips
whose free joker the agent never took.

## Reading of the v3.1 row (16 Dec)

- **One flag fires: late edition tags left unused.** s1 left 57 of its 66 late edition-tag skips unused (86%) and s3
  54 of 107 (50%), against the 30% threshold. The board was full at 92% of those skips.
- **For s1 this follows from its habit of never selling.** An edition tag with a full board is only usable if the
  agent sells a joker to make room. s1 took no free joker after a sale in any of its 756 early edition-tag skips
  either, while s3 sold a joker first after 95 of its 810. So s3's wasted late tags need another reason, which these
  records do not give.
- **The other two flags are clear, by a wide margin.** v3.1 skips far fewer late Small blinds than A2 (7.6% against
  37.1%), and it made one Ante 8 skip in 3,000 games, whose tag could still pay off. A2 made 27 Ante 8 skips that
  could not, almost all in s3.
- **v3.1 skips less than A2 everywhere**, not more, so the flag is about what it does with the few late skips it
  makes, not about skipping too much.
- **None of this is tested against wins.** Skips and game length are confounded, and the agent may skip when its
  board is already strong. Only a paired evaluation with late skips masked can answer whether late skipping costs
  wins (proposal 1 in the branch's note, not approved).
