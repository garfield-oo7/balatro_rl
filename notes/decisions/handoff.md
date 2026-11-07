# Handoff (written 7 Nov 2026, about 15:00 SGT, by the shop01c thread at shop01c's close)

Follow `notes/campaign_protocol.md`. Next experiment: **shop02**, PPO on the shop head starting from the shop01b clones.
It has no pre-registration yet: writing one is your job. The owner has already decided its design (round 2, below).
Campaign log: keep using `notes/decisions/shop01_campaign.tsv` (read its last 30 rows).

## What finished
- **shop01c (a greedy sell rule on the three shop01b heads, no training), closed.** Frozen pre-registration
  `notes/decisions/shop01c_preregistration.md` (sha256 ec4a1646...ab13d, commit 83d0fb1). Verdict **HELPS**: shop01c (mass
  rule) minus shop01b own shop, copies-mean +0.132 +/- 0.063 (CI +0.069 to +0.196); shop01c3 (SellJoker logits + ln 3)
  +0.270 +/- 0.092. Vs ft01_sK@1M + C: -0.63 / -0.49, inside the campaign's -1.0 margin ("REACHES C" by that rule) but
  still 0.4-0.7 blinds below C per seed, CI excludes 0, wins 1 seed (100281) vs C's 4 / 2 / 4. Report it that way.
- Readouts: sells per game 0.56-0.75 (mass), 0.74-0.96 (ln 3), C 0.74-0.82; about 0.75 blinds per extra sell (pooled,
  readouts 4b, not pre-registered); learning curve FLAT (BuyCard last-20 mean 0.857 vs 0.863), but held-out NLL worse
  on half data (0.261 vs 0.218); the remaining gap is decision quality, not sell count (`advisor/shop01c_result.md`).
- **shop02 smoke:** `train_ppo_baseline.py --resume runs/shop01b_s1/final.zip --shop-actions ... --n-envs 4 --subproc
  --torch-threads 1`: **75 steps/s steady state** (cumulative 79), the one-thread PPO update about 57% of each cycle.
  1M x 3 seeds about 11 h one after another. Model `runs/shop02_smoke/final.zip`: throughput only, never evaluate it.
- Write-up: notebook entry 41, README row, `data/shop01c/`. Reviews: `advisor/shop01c_preregistration_review.md`,
  `advisor/shop01c_result.md` (section 6 ranks the shop02 design), `advisor/trail_review_shop01c.md` (close-out).
- New tooling: `ShopHeadPolicy(sell_rule=None|"mass"|"ln3")` (greedy with a mask only; None is shop01b exactly);
  `scripts/derive_sell_rule.py`; gate `g2c` in `scripts/shop01_gates.py` (G2 is blind to anything the model does in the
  shop phases, because arm C lets shop C take them); `train_bc.py --train-frac`; `train_ppo_baseline.py --shop-actions`.

## Heartbeat
Deleted (log row "heartbeat deleted (shop01c-heartbeat-2026-11-07)"). Arm your own, bound to your thread, about 2 h,
before the first long unit (protocol step 3). shop02's training runs for many hours: the heartbeat is essential.

## What is running
Nothing of this campaign (only `balatro-site`). The "Spectral cards: how they behave" thread (read-only, at most 1
core, `notes/research/spectral_cards.md`) may still run: check `t3_thread_list` or ask; while it runs, **budget 5
workers** (total 6).

## Owner decisions in force for shop02 (round 2, `notes/decisions/owner_questions.md`, "go with the recommendations")
1. Next experiment shop02; class-weighted BC only as a fallback; no ln 5 rule.
2. Start from `runs/shop01b_sK/final.zip` with sell_rule off (PPO rollouts sample and ignore the rule anyway); report a
   secondary evaluation row with the shop01c / shop01c3 rule applied (derive with `scripts/derive_sell_rule.py`).
3. Trunk (hand play) frozen: only the shop head trains. Not built yet: `--resume` rebuilds the optimizer over every
   parameter (`shop_head.py` optimizer line; `train_bc.py` froze through requires_grad only), so freezing needs code.
4. No KL/BC anchor in the first run; drift readouts every 250k steps (e.g. held-out agreement with C's labels and
   sells per game) and a pre-registered stop rule.
5. 3 seeds x 1M steps, pre-registered extension to 2M; first a 5-minute second smoke with more learner threads
   (`--n-envs 5 --torch-threads 4` was suggested; unmeasured, maybe 120-150 steps/s).
6. lr 1e-4 (shop01b zips carry 3e-4: `--resume` keeps the saved lr unless the trainer overrides it; check), entropy
   0.01, run10's reward unchanged.
7. Cap torch threads in panel workers, but only after a 20-seed replay of recorded rows under the cap shows them
   identical (shop01c's plain rows and panels ran 3-5x slower than alone: 34 and 36 min).
8. AGENTS.md line 44 already reworded.

## Next steps, in order
1. Facts first (owner's global instruction): the trainer's resume path (optimizer, lr, n_steps, num_timesteps 0),
   how to freeze the trunk under PPO, what the value head starts from (shop01b's value net is ft01's, trained with C in
   the loop), checkpoints and evaluation per 250k, the thread-cap replay. Write them up with evidence; advisor plans;
   a FRESH Fable advisor freezes the pre-registration (sha256 in a log row).
2. Primary to pre-register: shop02_sK own shop minus shop01b_sK own shop, paired per panel seed (as shop01c), plus
   vs C as a secondary readout; wins paired by seed.
3. Panels after each seed: plain greedy rows, then arm A (`scripted_shop.py --arms A`, events) and the G2c-style check
   only if hand play is meant to be identical (with a frozen trunk it is, until the shop changes the game).

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct); a FRESH Fable advisor
  freezes pre-registrations and amendments; advisor round after every finished run and evaluation; tell the owner which
  advisor answered. Ask result reviewers to keep their scratch scripts under `logs/<exp>/result_review/` (trail review flag 4).
- Aim: win Red Deck, White Stake; report wins as seeds won, paired by seed. Next deck Blue at 50% twice; tell the owner first.
- Strategy ideas only as features, teachers or baselines, never reward terms.
- jackdaw 42404f6; compare only with `data/jackdaw_42404f6/` rows.
- Times to the owner in SGT; replies waiting on the owner open with "Decision needed" and repeat every open question in
  full. Questions go in one numbered round (`owner_questions.md`); round 3 is next. Pause the heartbeat while nothing
  runs and the owner is being asked (round 1 Q3). Push to GitHub only when asked. Results page:
  http://lostcase.taile462c1.ts.net:8080/

## Unusual on the box
- `scripted_shop.py --record` and `reevaluate.py` rewrite `data/jackdaw_42404f6/*.csv`: never run two at once.
- `logs/` is gitignored: `git add -f` for cited evidence. The log helper: `bash .claude/skills/show-me-your-work/scripts/log.sh`.
- Panel seeds 100000-100019 were played for a disclosed tooling check in shop01c; avoid repeating that before a freeze.
- Label seeds 0-5999 used; smoke 6000-6299; the recorder refuses panel (100000-100299) and pilot (200000-200029).
- **Owed, third carry:** the results dashboard lists no shop recipe (shop01, shop01b, shop01c, C3); `build_results_page.py`
  handles hand-play recipes only. Add shop rows when a thread has a quiet hour.
