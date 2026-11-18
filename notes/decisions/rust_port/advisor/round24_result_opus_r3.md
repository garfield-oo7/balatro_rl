VERDICT: AGREE

Opus 5.5 (claude-opus-5-5), result council round 3, fresh reviewer. Reviewed results.md at d13096d65 (line numbers from
that commit). Read-only, one core; the checks below were run on the raw files (wide0's 53 read from `pooled_summary.txt`). Section 7 reading 2 stands; every round-2 blocker is fixed; no claim is wrong.

## Round-2 findings
| Finding | Status | Where in results.md |
|---|---|---|
| Sol 1 / Opus 1 (blocking): subgroup "upper" figures were raw shares, not bootstrap endpoints | resolved | :53-56 (17/134, 25/134 incl. unresolved, boot 25.9%; 13/160, 21/160, boot 19.0%; "neither bounded below 15%") |
| Sol 2 (blocking): "already decided" overstated | resolved | :44-47 ("near-extreme estimated clear rates", 952402 counterexample, floor on pooled worst-case AUC) |
| Sol 3 / Opus 2: timings per machine | resolved | :11, :15-16 |
| Sol 4: tie note, Negative capacity reason, unreported strata, sources | resolved (its "no counted clear-rate pick was unknown" not added; non-blocking) | :5-6, :62, :66-67, :72-73 |
| Opus 3: why full-slot Negative sales are excluded | resolved | :66-67 |
| Opus 4: "no feasible move" at $25 vs none at all | resolved | :33-34 |
| Opus 5: reading-1 AUC condition | resolved | :35 |
| Opus 6: set of the 0.5/1.3/2.8% figures | resolved | :62 |

## Checks against raw files (this round)
- 952402 copy 1 Ante 5 Water exit: `analysis_952000/exits.jsonl:2623`, Bank A observed flags 250 of 256 (matches :46).
- M2: 2,875 exits / 551 different / 4,478 with 2+ feasible R-set moves reproduced with the `cmd_summary` M2 rule
  (`scripts/round24_analyze.py:286-298`); one-hand ties at the top within the 2,875: **40** (13 of them among the 551).
- wide25 empty 81, wide0 empty 53 (`pooled_summary.txt:25-26`); Small/Big 0.5%/1.3% are wide25 rows (`:37`, `:40`).
- Copy-3 sidecar mtimes span 80.5 min (1.3 h, :11); copies 1-2 timings match campaign log lines 789, 791 (56.4 s, 21.9 s).
- Reproduced by me with `round24_analyze.opportunity` (2,000 draws) on the joined cohort: all 367, 23/251/12/0/81,
  0.0627 [0.0346, 0.1296]; Bank A 0.05 < p < 0.95: 134, 17 yes + 8 unresolved, upper 0.2593; lost: 160, 13 + 8, upper
  0.1899 (matches :53-55; both > 0.15, so :56 is right). 952402 copy 1 Water Ante 5: outcome lost, p 0.977 (matches :45-46).
  Mean `seconds` per copy: 56.4 / 21.9 / 19.1 (matches :16).

## Findings (all NON-BLOCKING)
1. results.md:62: "40 exits" sits after the 4,478 clause; it belongs to the 2,875 denominator. Optional: "(40 of the
   2,875 have a one-hand tie, broken by list order)".
2. results.md:66-67: after the new full-board clause, "3 such affordable pairs" can read as full-board pairs; they are
   the free-slot pairs. Optional: "3 affordable Negative-sale pairs with a free slot".

Pass condition met: no claim in results.md is wrong or overstated, and the section 7 reading does not change.
