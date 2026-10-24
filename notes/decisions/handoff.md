# Handoff (written 24 Oct 2026, 19:40 SGT, by the run10 close-out thread)

Follow `notes/campaign_protocol.md`. Campaign log for run09 and run10: `notes/decisions/run09_campaign.tsv` (closed;
read its last 30 rows for context). teacher01 starts its own log: `notes/decisions/teacher01_campaign.tsv`
(show-me-your-work skill; first row phase `start`).

## Experiment: teacher01 (not yet pre-registered)
Draft: `notes/decisions/teacher01_preregistration_DRAFT.md` (not approved, not frozen). Tooling built and tested:
`scripts/record_teacher.py`, `scripts/train_bc.py`, `tests/test_teacher_route.py`. Nothing trains until the owner
approves the pre-registration and it is frozen (protocol step 2).

Why teacher01 next: every PPO hand-play change so far (run08, run09 arm B, run10) lands with shop C at 11.1 to
11.8 blinds per run, level with run07 + C; the lookahead player + C is at 13.09, 1.58 above run10's copies.
run10's scored discards were learned and changed which cards are discarded, but moved no pre-registered measure
of discard quality, timing or outcome (entry 32). A teacher that supplies whole decisions is the remaining lever
the advisors and the data point to.

## What is running
Nothing of this campaign. Units: `balatro-site` (serves `site/` to the tailnet, keep it). The finished units
`run10-readouts`, `run10-sampled`, `run10-eval-queue`, `run10-resume-s5`, `run10-resume-s6` have exited.
The box is idle: no training, panel or readout process.

## What finished (all recorded in data/jackdaw_ca0c061/ and the log)
- **run09** (entry 31, complete). Arm B (menu init 6, 5 seeds): no measured difference from run07 + C
  (+0.31 / -0.21 / +0.22 / +0.35 / -0.25); board-matched hand play unchanged (greedy 31.1% -> 30.7%,
  sampled 23.9% -> 23.8%); sampled rows no difference. Arm A: one seed under amendment 2, no verdict.
- **run10** (entry 32). Verdict NO MEASURED DIFFERENCE over seeds 1, 3, 4, 5, 6 (+0.17 / +0.38 / -0.07 /
  -0.03 / +0.19; `notes/decisions/run10_verdict.txt`); seed 2 stopped at 1M and reported (one stop in six).
  Copies-mean readout +0.07 +/- 0.23. Readouts: discard metrics unchanged (readout 1); board-matched greedy
  31.1% -> 31.2%, sampled 23.9% -> 22.9% (readout 2, replay check 3870/3870); 2M + C 10.87 to 11.24, about
  +0.5 gained from 2M to 5M (readout 6); sampled rows no difference; readout 4 (against run09's arms) no difference; failure bands as run07's, with 24% of
  deaths ending holding discards (run07 19%, not measured); table cut past 640 slots in 1 of 1500 games (readout 7).
  The secondary readouts lean slightly down, none measured. Copies-mean readout +0.07 +/- 0.23 covers these copies
  only; recipe-level uncertainty is about +/-0.4.
- Independent trail review: `notes/decisions/trail_review_run09_run10.md` (flags acted on, rows at the end of the log).
- Advisor notes: `notes/decisions/advisor/run10_s5.md`, `run10_s6.md`, `run10_verdict.md`,
  `run09_run10_readouts.md`.
- Tooling changed in this thread (tested, 120+ tests pass): `failure_analysis.py`, `board_matched.py`,
  `diagnose_hand_play.py` take a model's recipe flags (run10 models); `board_matched.py` replays a fatal game
  into another recipe's env by action with a per-row check column `x_<player>`; `failure_analysis.py` counts
  jackdaw's table cuts past MAX_ACTIONS; `reevaluate.py` has seeded sampled rows merged by (agent, mode) and
  `--modes`; the results page has a paired chart of every model + C against its run07 partner.

## Open decisions waiting on the owner (teacher01)
Put these to the owner under "Decision needed" (AGENTS.md Goals 1) before freezing the pre-registration:
1. Student seeds: three, K = 1, 2, 3, so each has its own run07 partner (advisor, after run10: five seeds
   re-create the shared-partner overlap that made run10's five intervals not independent), or five.
2. PPO fine-tune: in this pre-registration or a follow-up after the cloning verdict (advisor: follow-up).
3. Dataset: one shared set of about 30,000 decisions (advisor) or one per seed.
4. Where to record: this box is free now (about 4 h on 8 workers for 20,000 decisions, measured), or the MacBook.
5. Additions the advisor proposed after run10 (not yet in the draft): pre-register the copies-mean readout
   (students' mean minus run07's three copies per panel seed) as a secondary; measure readout 1's four discard
   metrics for the students and for the lookahead on the same 50 panel seeds; record sampled rows beside
   greedy; report students against run10_sJ + C too.
   Also from the last advisor round: pre-register 'share of deaths that end holding discards, and the lookahead's
   clear rate on those blinds' for the students, run07 and lookahead + C (lookahead + C has no failure analysis
   yet; `failure_analysis.py` would need a scripted-player path, as `lookahead_shop_panel.py` has for the panel).
   This is the decision run10 did not move: about a fifth to a quarter of the networks' deaths, boards the
   lookahead clears 70% of the time.
6. Optional, not recommended now: continue two run10 seeds from 5M to 10M (expected +0.1 to +0.3 with C,
   below what a panel interval resolves; after teacher01 if at all).

## Next steps, in order
1. Pick up per protocol step 1; write the teacher01 log's `start` row.
2. Bring the owner the open decisions above; fold the answers into the draft; owner approves; freeze
   (sha256 and commit in a log row).
3. Record, clone, DAgger, evaluate per the frozen rule; an advisor round after every finished run and evaluation;
   a notebook entry (33) when an arm or verdict finishes, or at least daily.

## For the owner's attention from the trail review (earlier thread's actions, not acted on)
- Amendment 1 (arm A at lr 1e-4, 20 Oct) took effect without a recorded owner answer.
- run09m_s3 was restarted from step 0 by an agent session from another project after the T3 kill (no effect:
  checkpoints match the killed run's exactly).
- The box sat idle 29 h after the 22 Oct reboot before anyone noticed.

## Standing owner instructions
- After every finished training run and every finished evaluation, an advisor round with a Claude Fable
  sub-agent (protocol step 6); check its claims against the data before relaying them.
- Times to the owner in SGT. Replies that need a decision open with "Decision needed" (AGENTS.md).
- Ask before any experiment decision; the crash contingency is pre-approved.
- Push to GitHub only when asked (last push d961630 on 20 Oct; everything since is local).
- The tailnet pages are the published copies (http://lostcase.taile462c1.ts.net:8080/); rebuild the results
  page with `scripts/build_results_page.py` and give the owner those URLs.

## Unusual on the box
- A reboot kills every job (22 Oct). `failure_analysis.py` has no checkpoint: a killed pass restarts from zero.
  Panels with `--out` and `board_matched.py` with `--ckpt` resume.
- Swap stays full (4 GB) while RAM has 6 to 8 GB free; keep total workers at 5 or 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_ca0c061/*.csv`: never run two of
  them at once (this thread gated the sampled rows on the 2M panel for that reason).
- Balatro.exe processes not started by the campaign have taken 1 to 2.4 cores before; check `top` before
  reading a throughput number.
