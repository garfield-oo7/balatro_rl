# Handoff (written 28 Oct 2026, 22:30 SGT, by the slot01 thread)

Follow `notes/campaign_protocol.md`. The previous experiment, slot01, is closed: campaign log
`notes/decisions/slot01_campaign.tsv` (read its last 30 rows), notebook entry 34, README row.

## Next experiment: gapw01 (not yet pre-registered)
Chosen by a fresh advisor: `notes/decisions/advisor/next_after_slot01.md` (read it first; its numbers were checked
in the slot01 log row "NEXT EXPERIMENT"). One change from slot01's frozen recipe (`train_bc.py --data
runs/teacher01_data --policy slot --lr 3e-3 --epochs 70 --keep-best --seed K --torch-threads 1`): add
`lambda * gap * (-log P(teacher's kind))` to the cloning loss on searched non-tie hand decisions, gap =
|v_discard - v_play|, kind = play or discard (the kind blocks come from `slot_head.slot_layout`); `--gap-weight 0`
must reproduce the slot01 loss exactly. The advisor's sketch: seed-1 lambda pilot (2 / 5 / 15) chosen on held-out
share of the gap lost; mechanism gate before any panel (share of gap lost <= 0.26, slot01_s1 is 0.330); panel gate
gapw01_s1 + C minus slot01_s1 + C (>= +0.2 go, <= -0.3 stop); primary gapw01_sK + C minus slot01_sK + C per seed,
reported beside run07_sK + C. Exit rule from the cloning route: mechanism gate fails at every lambda, or a panel
gain over slot01 whose three-copy CI includes zero -> PPO fine-tune of the best clone with shop C.

Steps for the new thread, in order:
1. Pick up (protocol step 1); start a new log `notes/decisions/gapw01_campaign.tsv`.
2. Gather the facts (owner's global instruction): read the advisor note, entries 33-34, `scripts/train_bc.py`,
   `scripts/slot_head.py`, `scripts/agreement_readout.py`, `scripts/baselines.py` (how v_play / v_discard are made
   and how noisy they are), and write them up with evidence.
3. Draft `notes/decisions/gapw01_preregistration_DRAFT.md`; send it to a FRESH Fable advisor for review (not the
   one that proposed gapw01); revise; freeze (sha256 + commit in a log row). Size the three-copy CI from the
   measured slot01 spread (+/- 0.32 to 0.42), not from one seed.
4. Tooling test-first (`train_bc.py --gap-weight`, a test that weight 0 equals the slot01 loss), then the pilot.

## What is running
Nothing. Units: only `balatro-site` (keep it). The box is idle.

## What finished (slot01; all in the log and data/)
- Verdict WORSE: slot01_sK + C minus run07_sK + C -0.68 / -1.36 / -0.56 (all CIs below zero); copies-mean -0.87 +/- 0.38.
- The head adds +0.56 +/- 0.32 over the same recipe without it (teacher01bca_s1-3, trained after the trail review;
  post-hoc). The pre-registered readout 1 used the frozen 20-epoch clones (+0.61 +/- 0.42): wrong baseline, logged.
- Failure analysis seed 1: 53% of deaths with discards in hand, lookahead clears 71% of those blinds.
- Tooling: `scripts/slot_head.py` (SlotHeadPolicy), `train_bc.py --policy slot`, `scripts/agreement_readout.py`
  (readouts 2 and 3: agreement four ways, `--matched`), `scripts/slot_map_check.py`; panel rows count hand
  decisions with the head off and the two residuals. Tests: `tests/test_slot_head.py` (12).
- teacher01's late readouts are in entry 33 (updated and corrected 28 Oct).

## Open decisions waiting on the owner
- Scope of the standing instruction (asked 28 Oct, not answered): does "ask the advisor and finish autonomously"
  also cover freezing new pre-registrations and amendments? Until the owner says otherwise: yes, with a fresh
  advisor for each freeze, so no advisor approves its own proposal.

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct). Decisions that would
  have gone to the owner go to a Fable advisor; check its claims against the data; log the decision before it
  takes effect; report to the owner afterwards with an "Attention" section.
- An advisor round with a Claude Fable sub-agent after every finished training run and evaluation.
- Times to the owner in SGT. Replies that need a decision open with "Decision needed".
- Push to GitHub only when asked (last push 27 Oct; everything since is local).
- Rebuild the results page with `scripts/build_results_page.py`; give the owner the tailnet URLs
  (http://lostcase.taile462c1.ts.net:8080/).

## Unusual on the box
- A reboot kills every job. Swap stays full while RAM has free space; keep total workers at 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_ca0c061/*.csv`: never run two at once.
- slot-head clones are slow (38-56 min each on 1 core, about 16x the old network per epoch): the advisor measured
  `slot_term` at 99 of 134 ms of the forward pass (the latent expanded to 436 slots). A same-function speed-up is
  possible but changes code the frozen slot01 recipe used: do it only as a tested infrastructure change.
- `record_teacher.py --prefix EVAL` records on panel deals (evaluation only); `train_bc.py` refuses such folders.
