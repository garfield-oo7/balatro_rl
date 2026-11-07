# Handoff (written 8 Nov 2026, about 02:30 SGT, by the shop02 thread at shop02's close)

Follow `notes/campaign_protocol.md`. Next experiment: **decided by round 3** (`notes/decisions/owner_questions.md`, round 3,
7 questions; the recommendation is shop03, hand play unfrozen from shop02's finals). If round 3 is not yet answered, ask it
first and start nothing that depends on it. Campaign log: keep using `notes/decisions/shop01_campaign.tsv` (read its last 30 rows).

## What finished
- **shop02 (PPO on the shop head of the shop01b clones, hand play frozen, 3 seeds x 1M), closed.** Frozen pre-registration
  `notes/decisions/shop02_preregistration.md` (sha256 58a59f01...5398, commit 450cb95). Verdict **HELPS**: shop02 minus shop01b
  copies-mean **+2.81 +/- 0.39** (CI +2.41 to +3.20); vs ft01_sK@1M + C **+2.05 +/- 0.44**. Own shop 13.07 / 13.06 / 13.60. The
  prediction (+0.0 to +0.6) missed five-fold; its premise ("the teacher bounds the gain") was wrong.
- Result review (`advisor/shop02_result.md`, fresh Fable): **REAL, high confidence**, no loophole. Mechanism: the interest
  economy ($2.4 per round vs $0.5), then joker buys at Antes 3-5; Ante 4 pass rate 0.81-0.85 vs C 0.66. Limit: late hoarding
  ($50-90 at Antes 5-7 shops, little bought); 5 wins in 900 games vs C's 10 (4 distinct seeds each); C's always-won seeds
  100079 / 100279 are lost by every shop02 copy.
- **New finding (post-mortem item):** ft01_s2's frozen hand player sells every joker during some boss blinds (The Manacle, The
  Window, Amber Acorn): 16 shop02_s2 panel games end with an empty board vs 6 for shop01b_s2. It is in every seed-2 row since ft01.
- No 2M extension (frozen rule: rises +0.44 / +0.10 / +0.16, one seed >= 0.2). A 2M head run would be a new pre-registration.
- Sell rule on shop02 (shop02c / shop02c3): +0.05 +/- 0.07, -0.01 +/- 0.12: PPO already sells.
- Write-up: notebook entry 42, README row, `data/shop02/`. Reviews: `advisor/shop02_preregistration_review.md`,
  `advisor/shop02_seed1.md` (seeds 1 and 2), `advisor/shop02_result.md`, `advisor/trail_review_shop02.md` (HOLDS WITH FIXES,
  flags 1-7 applied).
- New tooling: `train_ppo_baseline.py --freeze-trunk --resume-lr --resume-ent-coef` (`load_for_resume`, `freeze_trunk`; Adam is
  not rebuilt, so checkpoints resume); `--worker-threads N` in `reevaluate.py` and `scripted_shop.py` (`machine.cap_torch_threads`;
  20-seed replay identical, so panels use `--worker-threads 1`); `scripts/shop02_checks.py` (trunk gate, stop rules S1-S3 from
  TensorBoard with counter-reset handling, extension rule); `scripts/shop02_lanes.sh` (watcher at the first checkpoint at or past
  each target; refuses interrupted or stopped seeds); `logs/shop02/drift_readout.py` (held-out agreement with C's labels);
  `logs/shop01c_primary.py --suffix`. Tests `tests/test_shop02.py` (9). Throughput: 4 envs x 4 learner threads about 100-113
  steps/s with the trunk frozen (5 envs no faster).

## Heartbeat
Deleted (log row "heartbeat deleted (shop02-heartbeat-2026-11-07)") while nothing runs and round 3 waits. Arm your own, bound to
your thread, about 2 h, before the first long unit.

## What is running
Nothing of this campaign (only `balatro-site`). Another project (`balatrollm-mastery`, real Balatro under Proton) was seen
running on the box on 7 Nov; it used little CPU. The Spectral-cards thread has finished.

## Open decisions waiting on the owner (round 3, `owner_questions.md`)
1. Next experiment: A shop03 (unfreeze hand play from shop02's finals and critic, lr 1e-4, 3 x 1M; + C rows played, not reused) /
   B 2M head continuation as a new pre-registration / C both. Recommended A.
2. Worker budget for shop03: 6 (recommended) or 5.
3. Seed-2 board-selling: a cheap check of ft01_s1 / ft01_s3 under sampling on non-panel seeds, then a shop03 drift readout
   (recommended), or its own investigation first.
4. Interest-cap feature for the hoarding: wait for shop03 (recommended) or add it in shop03.
5. Confirm the critic trained in shop02 (round 2 Q3's recorded rule says "only the shop head"; fix the rule text when answered).
6. Results dashboard shop rows in a quiet hour: yes (recommended).
7. Close shop02 and start the next experiment in a new thread: yes (recommended).

## Next steps, in order
1. Record round 3's answers and the rules taken (fix round 2 Q3's rule text per Q5).
2. Facts first for the chosen experiment. For shop03: how to unfreeze with `--resume` from shop02 (drop `--freeze-trunk`; the
   optimizer state in shop02's zips covers every tensor), a hand-play drift readout (trunk `selecting_hand` argmax agreement with
   ft01 on held-out decisions), the + C panels now needed per seed, per-ante pass rates with the survivorship caveat, Ante 7 pass
   rate and wins as secondaries, the empty-board count for seed 2. Then the advisor plans; a FRESH Fable advisor freezes.
3. Reuse `scripts/shop02_lanes.sh` as the pattern; the trunk gate must not run once the trunk trains.

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct); a FRESH Fable advisor freezes
  pre-registrations and amendments; advisor round after every finished run and evaluation; tell the owner which advisor answered.
  Ask reviewers to keep scratch under `logs/<exp>/...`.
- Aim: win Red Deck, White Stake; report wins as seeds won and as wins in games, paired by seed. Next deck Blue at 50% twice;
  tell the owner first.
- Strategy ideas only as features, teachers or baselines, never reward terms.
- jackdaw 42404f6; compare only with `data/jackdaw_42404f6/` rows.
- Times to the owner in SGT; replies waiting on the owner open with "Decision needed" and repeat every open question in full.
  Questions go in one numbered round (`owner_questions.md`). Pause the heartbeat while nothing runs and the owner is being asked.
  Push to GitHub only when asked. Messages to other threads as steer, not queue. Results page: http://lostcase.taile462c1.ts.net:8080/

## Unusual on the box
- `scripted_shop.py --record` and `reevaluate.py` rewrite `data/jackdaw_42404f6/*.csv`: never run two at once.
- `logs/` is gitignored: `git add -f` for cited evidence. The log helper: `bash .claude/skills/show-me-your-work/scripts/log.sh`.
- Panel seeds replayed in shop02 (all already recorded, disclosed): 100000-100019 (shop01b_s1, thread-cap check); 100079,
  100132, 100159, 100221, 100071 (shop02_s2) and 100168 (shop01b_s2) by the result reviewer. Pilot seeds 200000-200029 played once
  (shop02_s1, shop01b_s1, blinds hidden).
- **Owed, fourth carry:** the results dashboard lists no shop recipe (`build_results_page.py` handles hand-play recipes only).
