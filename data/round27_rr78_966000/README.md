# data/round27_rr78_966000

Round 27 (RR78) Stage B, recorded by `scripts/round27_record.py` from the 12 counted chunks of
`notes/decisions/rust_port/round27/stageB/chunks.tsv`. Lab-notebook entry 66 (`round27-rr78-late-rerolls`).

**Cells.** The three fixed shop13c finals (`shop13c_s1+ov2`, `s2`, `s3`) under two scripted shop arms, greedy, obs v2,
on the 600 fresh deals 966000-966599, all played on the Mac wheel at build 2342c2b9f:

- `LH2RRAOa4`, the control: shop25's rule RR at Antes 4-6. Every game was played.
- `LH2RR78AOa4`, the treatment: the same rule with its scope widened to Antes 4-8 (RR78).

**Zero fill.** The treatment arm played only the pairs on the committed lists
(`notes/decisions/rust_port/round27/stageB/lists/`): the pairs whose control game reached an agent shop exit at Ante 7
or 8, plus a hash-chosen sample of other pairs as a check. That is 625 games (205 / 187 / 233 by copy). On every
other pair the game ends before RR78 can act, so the frozen plan (section 3) sets the difference to 0 and the checker
counts the control game as the treatment game. The 48 sampled checks were identical to their controls end to end.

The `LH2RR78AOa4` folders, `per_seed.csv`, `eval_summary.csv` and `eval_histogram.csv` hold this filled world: the
625 played games plus 1,175 control games copied in. `fill.csv` in each treatment folder gives the source of
each game (`played` or `control_fill`) and its chunk. A mean over a treatment folder is the treatment-world mean the
readout uses, not a mean over played games only.

**Result reproduced from `per_seed.csv`.** P = LH2RR78AOa4 - LH2RRAOa4, per deal the mean over the three copies, then
the mean over 600 deals: +0.0494 blinds, 95% CI [+0.0256, +0.0733] (sd 0.2983, ddof 1), 72 deals
with a non-zero difference. This equals `readoutB.json`.

**Files.** `shop_baseline/<agent>+shop<arm>/`: `runs.csv` (one row per game), `visits.csv`, `events.csv`,
`blinds.csv.gz`, `hands.csv`, `game_end.csv`, `ao_firings.csv`, `lh_decisions.csv`, `rr_log.csv`, `rr_track.csv`,
`identity.json` (gameplay identity, the thresholds and the engine of each chunk), and `fill.csv` for the treatment.

Not recorded here: Stage A (spent deals 964000-965249, sizing only) and the unused Linux identity games.
