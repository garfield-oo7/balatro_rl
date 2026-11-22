# data/round29_lhf_980000

Round 29 (LHF) Stage B, one row per (copy, deal) pair, recorded by `scripts/round29_record.py build` from the 40 raw
outs of `notes/decisions/rust_port/round29/stageB/progress.tsv`. Lab-notebook entry 68 (`round29-lhf-face-down-bosses`).

**Cells.** The three fixed shop13c finals (`shop13c_s1+ov2`, `s2`, `s3`), greedy, obs v2, on the 1,000 fresh deals
980000-980999, all played on the Mac at build e1bb69cf9:

- `LH2RR78AOa4`, the control (Round 27's reference). Every game was played: 3,000.
- `LHF2RR78AOa4`, the treatment: the same, except that the hand player LH v2 also decides at The Wheel, The House,
  The Mark and The Fish at Antes 4-7 (the F fights) from public information, instead of stepping aside.

**Zero fill.** The treatment played only the pairs on the committed lists: every eligible pair (the control game met
an F fight) and a hash-chosen skip check of other pairs. That is 1,282 games (1,198 eligible, 84 skip
checks). Every other pair counts the control game as the treatment game (difference 0 by design, plan section 8).
The `world_*` columns hold this filled world; `source` says which game each row's world came from.

**Columns.** `chunk` (Stage B chunk 0-19); `source` (`played_eligible`, `played_skip`, `control_fill`); `eligible`
(the control met an F fight); `exposed` (the treatment changed at least one F decision, section 5); per side
(`control_*`, `world_*`): `blinds`, `won`, where the game ended (`end_ante`, `end_slot`, `end_key`: its last blind
row) and its first F fight (`f_ante`, `f_boss`, `f_lost`; empty when the game met none).

**Result reproduced.** `round29_record.py check` reads only pairs.csv and the readout and recomputes, with the checker's
own functions: P = LHF2RR78AOa4 - LH2RR78AOa4, per deal the mean over the three copies, then the mean over 1,000 deals:
+0.1527 blinds, 95% CI [+0.1083, +0.1970] (sd 0.7159, 236 non-zero deals; per copy +0.144 / +0.167 / +0.147).
Wins did not move: paired win difference +0.0003 [-0.0022, +0.0029] per game, 8 wins gained and 7
lost. Also Delta1, exposure per copy, the first F fight by boss and the pair counts. All equal `readoutB.json`
(sha256 d99bef1c) to 1e-12.

**Binding.** `build` refuses unless each results file's sha256 equals the one `readoutB.json` binds for its chunk and
`progress.tsv` is the table the readout read (sha256 a8f804d3). The raw outs are kept in `archive/round29/out` on
both machines (`notes/decisions/rust_port/round29/retention.md`).

pairs.csv sha256 3dd18b896bdea2e4253a5b5f4c574381485676934ff31686971e89f23af732a2.

Not recorded here: Stage A (spent deals 966000-966599, sizing only), the smoke, the per-game streams (the raw outs
hold them), and the descriptive panel row (data/jackdaw_0.2.3/, rows `shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4`).
