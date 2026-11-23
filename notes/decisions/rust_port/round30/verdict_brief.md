# Round 30 verdict council brief: Stage A stop (r1)

**Goal.** Round 30 (DC: buy Director's Cut, reroll Violet Vessel / Amber Acorn / Crimson Heart at the Ante 8 Boss;
arm LHF2RR78DCAOa4 vs LHF2RR78AOa4) ran its Stage A on spent deals 980000-980999. The run-once check passed every
evidence gate, and stop rule S2 (harm) fired. Confirm the route the frozen plan gives and what the close-out must say.

## Files
- Plan: `notes/decisions/rust_port/round30_plan.md` v4 (frozen), sections 7.2-7.6 and 13; `round30/amendment_A1.md`;
  `round30/amendment_A2.md` (timing after the battery pause; council `advisor/round30_timing_{sol,opus}_r1.md`; code
  reviews `advisor/round30_a2_code_review_sol_r{1,2}.md`).
- Readout: `round30/stageA/stageA.json` (sha256 ff7da44a…), `round30/stageA/sizing.json` (72166bda…),
  `round30/stageA/stageA_check.txt` (checker log). Smoke: `round30/smoke/`. Campaign log rows tagged Round 30 in
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (the last ~20).
- Checker: `scripts/round30_check.py` at 9c0f6be65 (run with `--build-head d75ca286bc3dd9e51b9c45524028dd91b26a05ed`).
- Outs (read-only, on Linux): `~/personal_projects/balatro_rl/jobs/round30/from_mac/out/stageA_{treatment,skip,rerun}`.

## Result (from the readout)
- Gates: complete, streams, pins, prefix, end_to_end, accounting, honesty, dc all PASS.
- **S2:** H_A = -0.0357 blinds before the Ante 8 Boss per deal, 95% interval [-0.0664, -0.0049]; per copy -0.003 /
  -0.040 / -0.064. S1 clear (R_c 14 / 16 / 22 vs floors 6.5 / 6.5 / 12.5). S3 clear (1.84 active h; the sizing
  region would have been council: N 950, T 16.43 h).
- Purchase cost: Ante 8 entry cash mean 77.3 vs 88.8; interest lost 1.24 per buyer; 40% of buyer games differ.

## Questions
1. Is the evidence valid and did S2 fire under the frozen rule (7.5), with nothing in A1 or A2 changing that? Any
   defect you find in the readout that would change the S2 decision?
2. Route: plan 7.5 says S1, S2 or S3 stops Round 30 before Stage B with a descriptive spent-deal result and the
   baseline unchanged; 7.6's stop region adds the mechanism readout (Ante 8 Boss win rate by arm on listed-boss
   arrivals, rerolled games apart). Confirm: Round 30 closes, no Stage B, LHF2RR78AOa4 stays the baseline, 983000-985999
   and 953000-955999 are released (unplayed). Say what the close-out must report and how (the honesty conditions in
   the plan, section 0, condition 4: wins by final boss with rerolled games shown separately).
3. Failure analysis (protocol step 6.4): from the descriptive measures (not W_A for any decision), what does H_A's
   harm say about where DC costs blinds (purchase ante, cash, interest, RR rerolls), and is a narrower DC variant
   (for example buying only at Ante 7-8, or only with enough cash) a candidate for a later lever council, or should the
   project move to another lever? One paragraph; this is input for the next lever council, not a decision.

## Limits
Read-only: no code edits, no commits, no games, no new runs of `stage-a` (it ran once). At most 2 cores of small
diagnostics on the outs. W_A and the per-boss win table are in the readout as the descriptive in-sample result: they
must not decide questions 1-2 (plan 7.4), and say so if you cite them in question 3. Write to the output path you are
given. First line: `AGREE STOP` or `DISAGREE`, then reasons and the close-out items.
