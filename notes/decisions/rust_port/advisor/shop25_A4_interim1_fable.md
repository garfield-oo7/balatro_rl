# shop25 Stage B, interim look 1: review by Fable 5.2 (20 Nov 2026)

**Interim, not a test (amendment A4).** This note is descriptive. It gives no verdict and recommends no action. Stage B
runs to N = 1,250 whatever is written here, and the verdict comes only from the pre-registered final analysis.

Reviewed: look 1, `round25/interim/interim_20261119T1750Z.txt`, taken at 01:50 SGT on 20 Nov (17:50 UTC, 19 Nov), 950
of 1,250 deals in 20 chunks. Reviewer: Fable 5.2 (`claude-fable-5-2`), read-only, 2 cores, no games played.

## Short version

1. The interim script computes the plan's primary P and the exposure counts the same way the final checker does. I
   recomputed both from the 20 raw files with the checker's own function and got the same numbers. The differences
   are in what the script does not check (gates, the deal set), not in the arithmetic.
2. Look 1 shows the reroll arm ahead by +0.358 blinds per game on the 950 deals played so far (15.629 against 15.271).
   The naive interval is +0.255 to +0.462. All three copies point the same way. Each copy already has more than 125
   games with an RR-only swap.
3. Look 1 is not the result. The interval is not corrected for repeated looks, 300 deals are not played, and the
   look applies no evidence gate (the logged spot checks are not the final gates).

## 1. Does the script compute the plan's P and exposure counts?

Yes. What I compared:

| Item | Plan section 5 / `shop25_check.py` | `shop25_interim.py` | Same? |
|---|---|---|---|
| Per-deal value | mean over the three copies of (LH2RRAOa4 blinds - LH2RAOa4 blinds) (`shop20_check.primary`) | the same sum over copies, divided by 3 | yes |
| P | mean of the per-deal values | the same | yes |
| sd | sample sd of the per-deal values (n - 1) | the same | yes |
| Half-width | 1.96 x sd / sqrt(n) | the same | yes |
| Per-copy difference | mean over deals of that copy's arm difference | the same | yes |
| Games rerolled | RR-arm game rows with `rr_rerolls` > 0 (`rr_measures`) | the same field and test | yes |
| Games with an RR-only swap | RR-arm game rows with `rr_swaps_rr` > 0 | the same field and test | yes |
| Gate threshold | ceil(0.10 x 1,250) = 125 per copy | 125, hard-coded | yes |

Two numerical checks:
- I re-ran the script on the same 20 files. The output is identical to the committed look.
- I built the per-copy blinds vectors from the game rows and passed them to `shop20_check.primary`, the function
  `cmd_stage_b` uses. Result: P +0.358246, sd 1.630184, half-width 0.103665, interval +0.254581 to +0.461910; per copy
  +0.4821, +0.3274, +0.2653. The six exposure counts (739 / 725 / 630 rerolled, 457 / 359 / 289 with an RR-only swap)
  match exactly.

Differences from the final analysis. None changes the formula.

1. **No evidence gates.** The final reads P only after `validity` passes (validity, pins, exits, firing match, prefix
   identity, loophole). The interim script runs none of them. A chunk that later fails a gate would change the final
   evidence.
2. **The deal set is whatever files are passed.** The script does not check the deals against the block
   964000-965249 or against the chunk manifest. "1250" and "125" are fixed text. It does stop on a duplicate game, on
   a copy or arm missing for any deal, and on any arm other than the two.
   I checked the deal set by hand: 950 distinct deals, all inside the block, in two runs (964000-964749 and
   965050-965249); each file holds exactly its manifest row's deals; the excluded attempt `out/B25_linux_965150`
   (it holds only a `FAILED` marker) is not used; all 20 folders have `DONE` and `finalized.json`. The campaign log
   names a clean spot check for 17 of the 20 chunks. I found no log row that names one for B04, B05 or B06 (A4 item 1
   asks for spot-checked chunks only); the check may have run without a row.
3. **Less output.** The script prints no per-copy half-widths, no better / worse / same counts, no pooled exposure
   and no R failure fraction. The final readout prints all of them.
4. **A type detail with no effect here.** The script compares `rr_rerolls` without converting to an integer first; the
   checker converts. Every value in these files is an integer.
5. **Bookkeeping observation, not from the numbers.** In this checkout (commit 711528b13) `round25/chunks.tsv` still
   says `planned` for B01-B16 and B26, which the look used and the campaign log records as done. The interim script
   does not read the manifest. The final checker with `--manifest` refuses any status other than counted or not
   counted, so it fails closed until the manifest is reconciled.

## 2. What look 1 says and does not say

### What it says

On the 950 deals played, the three copies beat 15.629 blinds per game with rule RR (R plus score-checked rerolls) and
15.271 with rule R alone. The deal-paired difference is +0.358 blinds, with a per-deal sd of 1.630 and a naive 95%
interval of +0.255 to +0.462.

**Per copy.** All three copies are positive. The half-widths below are naive, like the main interval.

| Copy | Difference | Naive half-width | Deals better / worse / same |
|---|---|---|---|
| s1 | +0.482 | 0.164 | 256 / 151 / 543 |
| s2 | +0.327 | 0.171 | 223 / 167 / 560 |
| s3 | +0.265 | 0.144 | 191 / 132 / 627 |

The gaps between copies: s1 minus s2 is +0.155 (naive half-width 0.225), s1 minus s3 +0.217 (0.206), s2 minus s3
+0.062 (0.202). Two of the three gaps are inside their half-widths; s1 minus s3 is about the size of its half-width.
These are three unplanned comparisons with naive intervals, so no reading is taken from them. In look 1 the copy order by difference (s1, s2, s3) is the same as the
order by how often each copy gets an RR-only swap. Stage A had a different order (s2, s3, s1). Three points in two
orders do not show a pattern.

**Compared with Stage A.** Stage A is a different condition, so the two are not the same measurement taken twice. It
used the AO hand player (RRAO against RAO), other deals (963100-963249) and 150 deals. Stage B uses the LH2 reference
hand player.

| | Stage A (AO, 150 deals) | Stage B look 1 (LH2, 950 deals) |
|---|---|---|
| Difference | +0.591, interval +0.339 to +0.843 | +0.358, naive interval +0.255 to +0.462 |
| Per-deal sd | 1.575 | 1.630 (the plan sized N on 1.873) |
| Per copy s1 / s2 / s3 | +0.440 / +0.720 / +0.613 (half-widths about 0.4) | +0.482 / +0.327 / +0.265 |
| Mean blinds, control then RR | 14.97, 15.56 | 15.27, 15.63 |
| Games rerolled, s1 / s2 / s3 | 78% / 78% / 69% | 78% / 76% / 66% |
| Games with an RR-only swap | 42% / 43% / 24% | 48% / 38% / 30% |
| RR rerolls per game | 7.88 / 7.12 / 5.43 | 8.52 / 7.34 / 5.43 |
| RR spend per game ($) | 44.6 / 41.4 / 31.4 | 48.8 / 42.7 / 31.6 |

The rule is used about as much in Stage B as in Stage A: similar shares of games rerolled, similar rerolls and spend
per game. The look-1 difference is smaller than Stage A's point estimate and lies inside Stage A's interval. Stage A's
per-copy intervals were wide (about +/- 0.4), so its per-copy numbers carried little information about order.

**Exposure against the final gate.** The gate for HELPS asks that every copy has at least 125 of its 1,250 RR games
with an RR-only swap (a swap made after at least one reroll). At 950 games per copy the counts are 457, 359 and 289.
A count cannot fall when chunks are added. The gate itself is read only in the final analysis, on evidence that has
passed the gates.

### What it does not say

- **It is not a test result.** The interval is the plain 95% formula applied at one look. Each extra look is another
  chance for noise to look like an effect, so an interval quoted at a look is too narrow as evidence. A4 handles this
  by fixing N at 1,250 and letting nothing act on a look; the final interval is then an ordinary fixed-N interval.
- **It says nothing about the 300 deals not played.** They are one block in the middle, 964750-965049 (chunks
  B17-B22). The 950 are the chunks that happened to finish first, not a random sample of the 1,250. Which chunks
  finished depended on machine availability, and only whole chunks are counted, so game outcomes did not choose them.
- **The look applies no evidence gate** (difference 1 above). The run thread's spot checks are lighter than the
  final gates.
- **It is not a win-rate result.** The primary is mean blinds beaten. Wins are descriptive in the plan.
- **It is narrow in scope.** A test-time rule on three fixed copies under the LH2 hand player; nothing was trained.

## 3. Extra descriptive checks

None of these tests the hypothesis. They describe where the look-1 difference sits.

**Games without a reroll equal the control.** 756 of the 2,850 RR games had no RR reroll; 287 of those ended before
Ante 4, where the rule starts. All 756 have exactly the control game's blinds. This is what the prefix-identity gate
expects, checked here only on blinds. So the whole difference comes from the 2,094 games (73%) that rerolled at least
once. The earliest reroll was at Ante 4 in 1,860 of them, Ante 5 in 189 and Ante 6 in 45.

**Split by what the RR game did** (game pairs; "contribution" is that group's share of the +0.358):

| RR game | Pairs | Mean difference | Better / worse / same | Contribution |
|---|---|---|---|---|
| No reroll | 756 | 0.000 | 0 / 0 / 756 | 0.000 |
| Rerolled, no RR-only swap | 989 | +0.041 | 225 / 223 / 541 | +0.014 |
| At least one RR-only swap | 1,105 | +0.887 | 445 / 227 / 433 | +0.344 |

In swap games the mean difference is similar across copies (+0.98, +0.81, +0.84); the copies differ more in how often
they get such a swap (48%, 38%, 30%). **Caveat:** the groups are defined by what happened in the RR game, after the
treatment. A game that lasts longer has more shop exits, so more chances to reach a swap; a game that rerolled and
then lost early never got that chance. That selection pushes the swap group up and the no-swap group down. The table
shows where the difference sits. It does not show that a swap is worth +0.89 blinds.

**Spread across deals.** Of the 950 deals, 392 are positive, 249 negative and 309 exactly zero. The median is 0, the
quartiles are -0.33 and +1.00, and 90% of deals lie between -2.00 and +3.33 (extremes -7.33 and +11.00). The mean is
not carried by a few deals: without the 10 highest and 10 lowest deals it is +0.342; without 25 each side +0.327;
without 50 each side +0.301. At game level, 670 pairs are better with RR, 450 worse and 1,730 the same.

**By chunk and machine.** Every 50-deal chunk mean is positive, from +0.007 (B16) to +0.680 (B23); a 50-deal mean has
a half-width near 0.45, so that range is noise-sized. The 80-deal chunk B11 is +0.508; the two 10-deal chunks are
-0.800 (B09) and +0.200 (B10). Mac chunks (750 deals) +0.346, naive half-width 0.115; Linux chunks (200 deals)
+0.403, half-width 0.239. The two machines played different deals.

**Where games end** (all 2,850 games per arm, descriptive):

| | Control (R) | RR |
|---|---|---|
| Lost in Antes 1-3 (before the rule) | 287 | 287 |
| Lost in Ante 4 | 306 | 241 |
| Lost in Ante 5 | 699 | 667 |
| Lost in Ante 6 | 774 | 767 |
| Lost in Ante 7 | 491 | 550 |
| Lost in Ante 8 | 218 | 253 |
| Won | 75 (2.6%) | 85 (3.0%) |

Wins by copy: control 21 / 17 / 37, RR 24 / 22 / 39. By game pair: 51 won in both arms, 24 only with R, 34 only with
RR. These win counts are small and are not the primary measure.

**A cut I left out.** Splitting by how far the control game got looks informative but is not: sorting pairs on one
arm's result makes the other arm look better in the low groups and worse in the high groups by construction
(regression to the mean).

**Sanity.** Every game has 0 to 24 blinds and is marked won exactly when it has 24.

## How this was checked

- Files read: `amendment_A4.md`, the look-1 file, `scripts/shop25_interim.py`, `shop25_plan.md` sections 4-7,
  `stageA/readoutA.txt`, `scripts/shop25_check.py` (`cmd_stage_b`, `_readout`, `compute_b`, `_deal_diff`,
  `rr_measures`, `read_manifest`, `manifest_failures`), `scripts/shop20_check.py` (`primary`, `vec`),
  `scripts/shop21_check.py` (`ceil_pct`), `round25/chunks.tsv`, the shop25 rows of the campaign log.
- Data: the 20 `results.json.gz` files named in the look (16 under `jobs/shop25/from_mac/`, 4 under
  `jobs/shop25/out/`), read one at a time with `~/.cache/jdvenvs/py-rust023/bin/python` on 2 cores. Only the game
  rows and the reroll rows of `rr_log` were used.
- Not run: `validity` (it needs the full sized block and writes a file), and `stage-b`, `compute_b` or `verdict_b`
  (they attach a verdict label, which A4 item 3 rules out on partial data).
- Review of this note: the built-in advisor checked the tables against the script output and asked for four wording
  changes, all made.
- Nothing was edited except this file. No ssh, no commits, no sub-agents.
