# Review of the shop01 stage 2 pre-registration draft (fresh Fable advisor, 1 Nov 2026)

**Verdict: FREEZE AFTER 5 CHANGES** (one code change in the lane script and its test; four wording changes in the
draft or its readout script). Nothing found argues against the experiment itself.

Reviewed: `notes/decisions/shop01_preregistration.md` at commit 79f1936, against the approved plan
(`shop01_plan.md` stage 2), the design (`advisor/shop01_plan.md` B, C, E), the C3 close-out (`advisor/c3_result_and_stage2.md`
section 3), the campaign log's last rows, and the code and evidence named in the brief. Diagnostics run: a dry run of
the lane (`DRY=1 RUNS_DIR=<tmp>`), `tests/test_shop01_lanes.py` (3 passed, 1 s), reading the smoke `bc_log.json` files,
`shop01_halfdata_check.json` and `per_seed.csv`. No file other than this one was edited; nothing was launched.

## Answers to the five questions, in short

1. **Verdict rule, pairing, gates.** They follow the plan with the logged corrections. `logs/shop01_primary.py` implements
   the written rule exactly: greedy rows only, `shop01_sK` minus `ft01_sK@1M+shopC` paired per panel seed, per-seed CI
   1.96 sd (ddof 1) / sqrt(300), copies-mean CI from the per-panel-seed mean of the three differences, REACHES C only
   with three seeds present and every seed's mean above -1.0, FAILS from the seeds present, a missing seed counted as not
   above -1.0 (lines 36-72). Wins are listed per copy against the same copy's + C row with new and lost seeds, never
   pooled (lines 49-53). Gates G0, G2, G1 are computed by `scripts/shop01_gates.py` with the frozen numbers 0.40 and
   8.0 and the three identity fields, in the order the draft states (lane lines 87, 93-94, 98).
2. **The --val-frac rule.** Sound and leak-free. `train_shop` draws the held-out games first, then the validation games
   from the rest (`train_bc.py:236-238`), picks the epoch by validation NLL (252-255) and logs `final_heldout` as the
   held-out numbers at that epoch (274); `tests/test_train_bc_shop.py::test_val_frac_...` asserts the saved model's
   held-out numbers equal `final_heldout` and that the two seed sets are disjoint. The held-out games choose nothing.
   The choice is reasonable: on the smoke the validation minimum (epoch 14 of 60, 27 validation games) gave held-out
   0.775 / hard 0.715, inside the grid's range, and the half-data check (best epoch 14 at 3,594 decisions, 20 at
   7,150) shows a fixed count would have been a guess. The real runs have about 10x the validation decisions, so the
   choice will be far less noisy than on the smoke. Two things the draft must still say are in changes 3 and 4.
3. **The lane script.** It runs the pipeline the draft describes: seeds 0-2999 / 3000-4499 / 4500-5999, betas 1 / 0.5 /
   0, students ft01_s1@1M then `shop01_r0_s1` then `shop01_r1_s1`, data R0, R0+R1, R0+R1+R2, seed K for the init and
   the BC seed, G0 then G2 then G1 then G2 per later seed, `set -euo pipefail` so a failing step stops the unit, a fired
   gate writes the `.fired` file and the unit refuses to start while it exists. One resume hazard lets the unit continue
   past an unverified panel (change 1). No other path skips a gate: the only bypass is the deliberate `.waived` file.
4. **Readout predictions.** Honest. Readout 1's bars sit near the smoke without being met by construction (overall
   0.80 vs smoke 0.775; NextRound 0.80 vs 0.74; SellJoker 0.1-0.4 vs 0.12 at n 25). G0 at 0.40 is a sanity bar that
   the smoke clears by about 0.3; that is what the plan intended (the features-cannot-carry-C's-valuation reading).
   Dropping the c_value readout is acceptable: it feeds no decision, `c_value` is recorded per decision
   (`record_shop_labels.py:53-67`), and the fallback decision (shop01v after G0 or G1) can compute it then.
5. **Unreadable or wrong.** No data leakage onto panel seeds: label seeds 0-5999 and smoke seeds 6000-6299 are integer
   seeds that deal `str(k)`; the recorder refuses 100000-100299 and 200000-200029 (`record_shop_labels.py:37-44`,
   test). Identity is tested three ways (head outside the shop bit for bit incl. ft01_s1@1M; recorder at beta 1 equals
   `play_seed` + C on 8 games; a ShopHeadPolicy built from ft01_s1@1M + C equals ft01_s1@1M + C on 2 panel seeds) and
   G2 checks it on 300 games per seed. Cap: shop tables max 23, pack 9, 0 over 32; labels past the cap are refused at
   load (`train_bc.py:173-174`). Label semantics are right: the label is an index, and row i of `shop_actions` describes
   action i of the same table, so the head learns "this row" not "index i". Memory and time are plausible: about 10 KB of
   compact rows per decision, about 160k decisions, 1.5 GB plus the `stack` copy on a 14 GB box; 5-7 h total.

## Required changes

1. **Lane: the panel step's marker is written before the panel is verified (code change).**
   What: in `panels()` use a `.done` marker touched after `run` returns, as `plain_sK` and `labels` do, instead of
   `runs/shop01_sK_panel/results.json`. Update `tests/test_shop01_lanes.py::_panel` to write the `.done` too, and name the
   new commit in the freeze row (the freeze commit will no longer be 79f1936).
   Why: `scripted_shop.py` writes `results.json` (line 1160) before the arm A check against the recorded plain row
   (1172-1178, `SystemExit` on a difference) and before `record()` (1183). If the arm A check fails or `record()` dies,
   the unit stops (set -e), and on restart `run "panel_s$k" ... results.json` (`shop01_lanes.sh:80`) skips the panel and
   the lane proceeds to G2 and G1 on a results.json whose arm A never matched the plain row and whose
   `shop01_sK+shopC` row was never written to `data/`. The arm A check is the only check that the ShopActionsWrapper
   plus head change nothing in a full own-shop game against the reevaluate row; it must not be skippable by a restart.
   Evidence: `scripts/shop01_lanes.sh:76-82`; `scripts/scripted_shop.py:1158-1184`.

2. **Define the hard set in the draft (wording).**
   What: state once, in the recipe or the gates section, that the hard set is labels of type BuyCard, SellJoker,
   OpenBooster, PickPackCard or UseConsumable (five types).
   Why: G0 fires on "held-out hard-set agreement below 0.40", readout 1 predicts "hard set >= 0.70", and the evidence
   quotes hard-set numbers, but the draft never says what the set is. The approved plan's prose says "buys, sells,
   packs, picks" (four types, `shop01_plan.md:92`); the design and the code say five (`advisor/shop01_plan.md:148`,
   `train_bc.py:155` HARD_TYPES). A frozen threshold on an undefined set is not frozen.

3. **Say that the held-out set is a per-run draw (wording).**
   What: one sentence in the BC bullet: "each BC run draws its own 10% held-out games with rng(seed K) over the games it
   trains on, so G0's held-out games (round 0 only) and readout 1's (rounds 0-2) are different sets, and the three
   final clones' held-out sets differ."
   Why: the draft's "10% of games held out by seed (readouts, G0)" reads as one fixed set. It is not: `train_shop`
   seeds `np.random.default_rng(args.seed)` and draws from the seeds present (`train_bc.py:234-236`). This is not
   leakage (a clone never trains on its own held-out games), but readout 1 compares three clones on three different
   held-out sets and readout 2 scores the round-0 clone on games it never saw for a different reason (round 2 did not
   exist when it trained). The reader must know that.

4. **State the edge case of the epoch rule (wording).**
   What: add "if the validation minimum falls on the last epoch (60), the saved model is epoch 60; this is reported,
   not a stop rule."
   Why: the cap is a frozen number and the rule says nothing about it binding. On the smoke the best epoch was 14-20
   and the half-data check suggests sublinear growth in epochs with data (14 to 20 for 2x), so 60 is unlikely to bind,
   but `train_shop` would silently save epoch 60 (`train_bc.py:252-255`, `best` is simply the running minimum).
   Evidence: `runs/shop01_smoke_bc_val/bc_log.json` best_epoch 14; `logs/shop01_halfdata_check.json`.

5. **Make the readout script print what the draft predicts (wording in one of the two).**
   What: (a) align the numbering: the draft numbers readouts 1-8, `logs/shop01_readouts.py` labels its lines 1, 2, 3,
   4, 6, 8, 9 (the plan's numbering; its "8" is the draft's 7, its "9" the draft's 8, its "6" the draft's 6 without the
   collection part, which is printed in the "labels rN" lines). (b) Readout 3 predicts "Reroll per visit <= 1.2" but
   `mix()` divides every action count by the number of games (`shop01_readouts.py:29-31`); rows carry `shop_visits`
   (`scripted_shop.py:772`), so divide Reroll by total visits, or restate the prediction per game with C's per-game
   number from `events.csv`.
   Why: the written prediction must be the number the frozen script prints, or the verdict on readout 3 is a judgement
   call after the fact.

## Optional suggestions (not freeze conditions)

- Readout 2 mixes two effects: the final clone saw student states (DAgger) and about twice the data (about 4,860
  training games vs about 2,430). A sentence saying "+0.05 is DAgger plus data" keeps the readout honest.
- Pending-plan labels in rounds 1 and 2: the design's E.3 says report the share if above 10% in round 1. The `rule`
  field is recorded (swap_buy, swap_pick, planet_use) but no script prints the share per round. One line in
  `shop01_readouts.py`'s "labels rN" block. When the student does not sell, C's pending buy is still issued one
  decision later if legal (`scripted_shop.py:517-527`), so these labels are the stale-plan ones the known-limits
  paragraph describes.
- Pass `--holdout 0.1` explicitly in `bc()` (`shop01_lanes.sh:72-73`); today the frozen 10% is `train_bc.py`'s default.
- `run primary data/shop01/primary.txt` and `run readouts data/shop01/readouts.txt` skip when the file exists. Tell the
  thread not to run either script with `--out` by hand before the lane reaches them (without `--out` they only print).
- G2 for seeds 2 and 3 pairs against `ft01_s2@1M+shopC` and `ft01_s3@1M+shopC`, rows that were never replayed (only
  seed 1 was, 300 of 300, `runs/shop01_c_replay_s1`). G2 is therefore also the first replay check on those rows; fine,
  but a difference there needs the replay diagnosis before it is called a head bug.
- The full suite last ran before the `--val-frac` change (only `test_train_bc_shop` and `test_shop01_lanes` since).
  14 minutes before launch is cheap insurance.
- After a gate fires the lane never reaches the primary; the "stopped seed counts as not above -1.0" branch is then run
  by hand (`logs/shop01_primary.py` handles missing rows). Say so in the schedule section.
- Label seeds 0-2999 overlap the integer deals 0-869 used for teacher01's hand-play labels (campaign log 05:37). No
  effect on any panel number; worth one clause in the data hygiene sentence so nobody re-derives it.
- `logs/shop01_primary.py:19` says "15 of 15" for the always-won seeds; `per_seed.csv` now has 16 `+shop` greedy arms
  (C3 added) and 100079 and 100279 are won by all 16. Update the comment when the file is next touched.

## Claims to check

1. `scripts/shop01_lanes.sh:80` uses `runs/shop01_sK_panel/results.json` as the panel marker; `scripts/scripted_shop.py`
   writes results.json at line 1160, runs the arm A check at 1172-1178 and `record()` at 1183.
2. `scripts/shop01_lanes.sh` has no `--holdout` flag (grep count 0); `train_bc.py:290` default 0.1.
3. `scripts/train_bc.py:155` HARD_TYPES = (8, 9, 13, 14, 11): BuyCard, SellJoker, OpenBooster, PickPackCard,
   UseConsumable; `shop01_plan.md:92` says "buys, sells, packs, picks"; the draft never lists the types.
4. `scripts/train_bc.py:234-238`: `rng = default_rng(args.seed)`, held drawn from the seeds present, val from the rest;
   lines 252-255 pick the epoch by minimum validation NLL with no cap handling; line 274 `final_heldout` is the
   held-out row at the chosen epoch.
5. `runs/shop01_smoke_bc_val/bc_log.json`: lr 3e-3, 60 epochs, val 0.1, best epoch 14, 27 validation games, 30
   held-out games, held-out 0.775, hard 0.715 (n 235), by type Reroll 0.89 (249), NextRound 0.74 (334), BuyCard 0.79
   (145), SellJoker 0.12 (25), OpenBooster 0.73 (30), PickPackCard 0.71 (24); held-out NLL rises from about 0.6 at
   epochs 12-17 to about 0.9 by epoch 60.
6. `logs/shop01_halfdata_check.json`: best epoch 20 (560 steps) at 7,150 decisions, 14 (210 steps) at 3,594.
7. `logs/shop01_readouts.py:29-31` divides action counts by the number of games; lines 81-87 label readouts 3, 4, 6, 8, 9;
   `scripted_shop.py:772` rows carry `shop_visits`.
8. `logs/shop01_primary.py:36-72` implements the three-way rule with the fewer-than-three-seeds branch; line 33 keeps
   greedy rows only; lines 49-53 list wins per copy.
9. `scripts/shop01_gates.py:21-23`: G0_HARD 0.40, G1_BLINDS 8.0, FIELDS blinds, steps, jokers_at_end; g2 reads
   `data/jackdaw_42404f6/shop_baseline/<base>+shopC/runs.csv`.
10. `data/jackdaw_42404f6/per_seed.csv` has 300 greedy rows for each of `ft01_sK@1M+shopC`, K = 1, 2, 3, with means
    11.063, 11.237, 11.293 and wins on 100079/100230/100276/100279, 100079/100279, 100079/100230/100276/100279; 16
    `+shop` greedy agents, all 16 win 100079 and 100279.
11. `scripts/record_shop_labels.py:37-44` refuses 100000-100299 and 200000-200029; `logs/shop01_smoke_checks.log`: shop
    tables max 23 (p99 20), pack max 9, 0 over the cap, identity 6 of 6.
12. `scripts/scripted_shop.py:517-527`: a pending plan is consumed at the next decision and issued if its (type, index)
    is legal, whether or not the previous step (the sale) was taken.
13. Dry run `DRY=1 RUNS_DIR=<tmp> bash scripts/shop01_lanes.sh` prints the round-0 command with `--beta 1 --round 0
    --games 3000 --first-seed 0 --workers 6`, then the BC command with `--seed 1 --epochs 60 --lr 3e-3 --batch 256
    --val-frac 0.1 --torch-threads 2`; `tests/test_shop01_lanes.py` 3 passed.
14. `jackdaw.env.observation._PHASE_IDX`: shop 3, pack_opening 4, matching `shop_head.py:34`.
