# Handoff (written 29 Oct 2026, 04:50 SGT, by the gapw01 thread)

Follow `notes/campaign_protocol.md`. The previous experiment, gapw01, is closed: campaign log
`notes/decisions/gapw01_campaign.tsv` (read its last 30 rows), notebook entry 35, README row.

## Next experiment: ft01 (not yet pre-registered)
Chosen by a fresh advisor: `notes/decisions/advisor/gapw01_closeout.md` section 3 (read it first; its numbers were
checked in the gapw01 log rows "close-out advisor round" and "NEXT EXPERIMENT"; one count, 177 / 176 in-reach deaths,
was not reproduced). PPO fine-tune of the gapw01 clones with shop C in the loop. One change from the frozen gapw01_sK
weights (`runs/gapw01_sK/final.zip`): 2M PPO steps with `train_ppo_baseline.py --resume runs/gapw01_sK/final.zip`
and the clone's env (shop C, discard menu, 640 actions; check the exact flags). The PPO settings saved in the clone
are the run10 recipe's (`train_bc.build_model`: n_steps 512, batch 1024, ent_coef 0.01, gamma 0.99, 10 epochs,
lr 3e-4). Primary sketch: ft01_sK + C minus gapw01_sK + C per seed (IMPROVES / WORSE structure as gapw01's), with run07
+ C and run08 + C beside it. Seed-1 gates: KL and clip health in the first 500k (boundary: one rerun at lr 1e-4;
`--resume` keeps the saved lr, so that needs a small tested tooling change), a forgetting gate at 500k (<= -1.0 vs
the clone: stop), go at 1M (>= -0.3). Exit recommendation: short of beating both the clone and run07 + C, move to L2
(learn the shop).

Steps for the new thread, in order:
1. Pick up (protocol step 1); start a new log `notes/decisions/ft01_campaign.tsv`.
2. Gather the facts (owner's global instruction): the advisor note; entries 27 (run08), 32 (run10), 35; README rows
   run08 and run10; `notes/decisions/run09_campaign.tsv` (steps/s, KL, clip); `scripts/train_ppo_baseline.py`
   (`--resume`, shop C in the loop, how the saved lr and the clone's `num_timesteps` behave); `scripts/slot_head.py`
   (the head's cost per PPO update). Measure steps/s with a 20k-step smoke on a copy first: the advisor's 50 to 90
   steps/s is a guess, and below 40 steps/s the plan changes. Write the facts up with evidence.
3. Draft `notes/decisions/ft01_preregistration_DRAFT.md`; a FRESH Fable advisor reviews it (not the one that
   proposed ft01); revise; freeze (sha256 + commit in a log row). Size the three-copy CI from gapw01's (+/- 0.29 to
   0.34).
4. Tooling test-first (any lr override for `--resume`), then seed 1.

## What is running
Nothing. Units: only `balatro-site` (keep it). The box is idle.

## What finished (gapw01; all in the log and data/)
- Verdict NO MEASURED DIFFERENCE: gapw01_sK + C minus slot01_sK + C +0.44 / +0.37 / -0.32; copies-mean +0.16 +/- 0.29.
  Minus run07_sK + C -0.24 / -0.99 / -0.89, copies-mean -0.70 +/- 0.34; minus the lookahead + C -2.35 +/- 0.44.
- Mechanism moved: share of the value gap lost on play-or-discard, on batch 2 (never trained on), 0.31 -> 0.236 /
  0.268 / 0.255; seed-1 deaths holding unused discards 53% -> 35%. Missed: the 0.4+ bin on seeds 2-3, non-tie
  agreement > 0.40, five-card discards, the panel gain range.
- LAMBDA 45 (pilot 5 / 15 / 45 / 135 on seed 1). Kept-epoch vs per-epoch minimum differs by 0.06-0.11 (not a lead:
  advisor round on the pilot).
- Tooling: `train_bc.py --gap-weight`, `agreement_readout.py --eval-data` and the by-gap / head-on-off tables,
  `scripts/gap_noise_check.py`; tests `tests/test_gap_weight.py` (9). gapw01 registered in reevaluate / scripted_shop
  / the results page.

## Open decisions waiting on the owner
- Scope of the standing instruction (asked 28 Oct, still not answered): does "ask the advisor and finish
  autonomously" also cover freezing new pre-registrations and amendments? gapw01 was frozen under "yes, with a fresh
  advisor". The trail review flags that one advisor did both the draft review and every result round of gapw01.

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct). Decisions that would
  have gone to the owner go to a Fable advisor; check its claims against the data; log the decision before it
  takes effect; report to the owner afterwards with an "Attention" section. A fresh advisor for each freeze and for
  choosing the next experiment.
- An advisor round with a Claude Fable sub-agent after every finished training run and evaluation.
- Times to the owner in SGT. Replies that need a decision open with "Decision needed".
- Push to GitHub only when asked (last push 27 Oct; everything since is local).
- Rebuild the results page with `scripts/build_results_page.py`; give the owner the tailnet URLs
  (http://lostcase.taile462c1.ts.net:8080/).

## Unusual on the box
- A reboot kills every job. Keep total workers at 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_ca0c061/*.csv`: never run two at once.
- `tail -2` fails on this box (the coreutils build wants `tail -n 2`).
- Before writing up, check the pre-registration's readouts list item by item (gapw01 missed readout 4 and two
  predictions until the close-out advisor caught them).
- `runs/teacher01_data2` was the gate set for gapw01; gapw01 is closed, so it is free again, but say so in a log row
  before any training uses it.
