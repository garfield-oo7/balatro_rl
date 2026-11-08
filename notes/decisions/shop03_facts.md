# shop03 facts (gathered 8 Nov 2026, before the plan)

shop03 unfreezes hand play. It starts from `runs/shop02_sK/final.zip` with shop02's critic, trains at lr 1e-4 for
3 training seeds x 1M steps with its own shop in the loop, and plays the + C rows instead of reusing them (owner,
round 3, 8 Nov 2026: "Yes to all recommendation"; `notes/decisions/owner_questions.md`). This note records what the
code, the logs and two cheap measurements say before anything is built. Scripts and logs: `logs/shop03/facts/`.

Wording, as in AGENTS.md's glossary: a **training seed** is one of the three agent copies (seeds 1-3). A **game seed**
is one dealt game: about 12,000 training deals per copy in 1M steps, 300 panel deals per copy at evaluation, so 900
evaluation games per recipe.

## 1. What a shop02 zip carries (`logs/shop03/facts/facts_zip.py`, `.log`)

| field | s1 / s2 / s3 |
|---|---|
| num_timesteps | **1,001,472** (489 rollouts of 2,048) |
| lr (schedule and optimizer) | 1e-4 |
| ent_coef | 0.01 |
| seed, n_envs | 1 / 2 / 3, 4 |
| requires_grad after load | True on all 27 tensors (requires_grad is not saved) |
| Adam state | **16 of 27 tensors** (shop head and value branch, step 9,780). The 11 hand-play tensors (`menu_weights`, `mlp_extractor.policy_net`, `action_net`, `slot_head`) have **no state** |

**Correction to the handoff.** The handoff says "the optimizer state in shop02's zips covers every tensor". It does
not: the optimizer holds every tensor, but Adam made state only for tensors that received a gradient, and the trunk
was frozen for all of shop02. On an unfrozen resume the 11 trunk tensors start Adam from step 0, with their own step
counter and bias correction, while the head and critic continue at step 9,780. A fresh Adam's first updates move each
weight by about the learning rate whatever the gradient's size. ft01 started the same way (a BC zip, empty optimizer)
at three times this lr and stayed healthy (section 4).

## 2. What an unfrozen `--resume` does with today's code (`scripts/train_ppo_baseline.py`)

- **Unfreezing needs no new code.** Without `--freeze-trunk`, `load_for_resume` leaves every tensor trainable.
  `--resume-lr 1e-4 --resume-ent-coef 0.01` keep shop02's values (the zips already hold them).
- **The step counter does not restart.** `remaining = args.timesteps - model.num_timesteps` and
  `reset_num_timesteps=not args.resume`. `--timesteps 1000000` would train **zero** steps. 1M more steps needs
  `--timesteps 2001472`, or a new flag that resets the counter.
- **Checkpoint names follow the counter.** `CheckpointCallback` saves every 12,500 calls (50k steps) from the start
  of `learn`, named by `num_timesteps`: `ppo_1051472_steps.zip`, ..., so 250k / 500k / 750k into shop03 are
  1,251,472 / 1,501,472 / 1,751,472, as in shop02's planned extension.
- **The TensorBoard log** goes to `runs/shop03_sK/tb`, a new folder, with steps from 1,001,472 on.
- **Deals repeat.** `--seed K --seed-in-prefix` deals `TRAIN<K>x<i>` and the env's episode counter restarts at each
  process start, so shop03_sK would replay shop02_sK's training deals in order (and the first deals of ft01_sK's
  envs 0-3). No panel seed is involved. A different prefix would give fresh deals; it needs a flag or a different
  `--seed` value (the torch seed comes from the zip, not from `--seed`).
- **Per-phase action counts do not exist in training.** `RunWrapper` counts agent steps by action type
  (`run/action_counts`), not by phase, so TensorBoard's `actions/SellJoker` mixes shop sells with hand-phase sells.
  A training-time board-selling monitor needs a per-phase count (a wrapper change).

## 3. What unfreezing changes in the network

- The trunk (`mlp_extractor.policy_net` + `action_net` + `slot_head` + `menu_weights`) decides everything outside
  the shop and pack phases: hand play, discards, blind choice (select or skip), cash-out, and selling jokers or using
  consumables during a blind.
- **The shop head reads the trunk too.** Its logits are computed from `latent_pi`, the output of
  `mlp_extractor.policy_net` (`shop_head.py` `_logits_from_latent`; shop02 facts section 3). Unfreezing
  `policy_net` therefore also moves the shop head's inputs, so shop decisions drift even where the head's own
  weights do not. The critic is a separate branch (`mlp_extractor.value_net`, `value_net`) and the features
  extractor has no parameters.
- shop02's trunk gate (`shop02_checks.py trunk`) must not run in shop03: every checkpoint would fire it.

## 4. Precedents for the update size

TensorBoard window means (`logs/shop03/facts/tb_windows.txt`, from `logs/shop02/advisor_s1/tb_windows.py`):

| run | what trained | lr | approx_kl | clip fraction | explained variance | training blinds 0-50k -> 950k-1M |
|---|---|---|---|---|---|---|
| ft01_s1/s2/s3 | everything, shop C in the loop, from a BC zip (fresh Adam) | 3e-4 | 0.007-0.010 | 0.055-0.075 | 0.63-0.65 -> 0.75-0.77 | 9.2-9.3 -> 10.1-10.7 |
| shop02_s1/s2/s3 | shop head + critic, own shop | 1e-4 | 0.001-0.002 | 0.006-0.014 | 0.75-0.78 -> 0.80-0.84 | 9.3-9.7 -> 11.3-12.1 |

- ft01's update-health rule (approx_kl above 0.02 or clip fraction above 0.15, mean of the last 12 rollouts, first
  500k; `ft01_preregistration.md` gate (a)) never came near firing, at three times shop03's lr.
- shop02's KL is averaged over all samples, about 70% of them hand play with a ratio of exactly 1, so its shop-step
  KL is about 3x the logged value. In shop03 every sample can move, so logged KL will rise towards ft01's range.
- **What hand-play PPO bought before:** ft01 (1M steps, lr 3e-4, shop C) improved on its clone + C by **+0.46 ± 0.36**
  copies-mean (+0.09 / +0.49 / +0.80), all of it by 500k, flat to 1M (README row; entry 36). ft01 lost ground to
  the teacher it was cloned from (exact agreement 0.50 -> 0.35).

## 5. Where shop02 stands (the start model)

- Own shop **13.07 / 13.06 / 13.60** blinds; vs shop01b +2.81 ± 0.39; vs ft01_sK@1M + C +2.05 ± 0.44
  (`data/shop02/primary.txt`, `vs_C.txt`). Per-seed sd of the paired difference vs shop01b: 4.62-4.94.
- Wins: 5 in 900 games, on 4 distinct game seeds (100060, 100236 x2, 100078, 100261), against C's 10 in 900
  (100079, 100230, 100276, 100279). C's always-won seeds 100079 / 100279 are lost by every shop02 copy.
- **Per-ante pass rates** (`logs/shop02/trail_review/pass_rates.txt`; pass rate = games that clear the ante among
  games that reached it):

  | | Ante 4 | Ante 5 | Ante 7 |
  |---|---|---|---|
  | shop02 s1 / s2 / s3 | 0.81 / 0.80 / 0.85 (n 252-262) | 0.49 / 0.51 / 0.52 (n 204-223) | 0.16 / 0.11 / 0.11 (n 32-35) |
  | ft01_sK + C | 0.66 / 0.66 / 0.67 (n 204-218) | 0.46 / 0.40 / 0.48 (n 135-144) | 0.38 / 0.25 / 0.31 (n 16-21) |

  **Survivorship caveat:** each rate is conditional on reaching the ante. shop02 reaches Ante 7 with weaker boards
  as well (35 games against 16-21), so a lower late pass rate does not by itself mean worse late play. The Ante 7 n
  is small: one game moves the rate by about 0.03.
- **Late hoarding** (`advisor/shop02_result.md`): $50-90 at Antes 5-7 shops with little bought. Interest is capped at
  $5 per round (except with To the Moon), so money above $25 earns nothing.
- **Seed 2's board-selling:** 16 shop02_s2 panel games end at Ante 4 or later with no jokers (14 at a boss) against
  6 for shop01b_s2, 1 for shop02_s1, 0 for shop02_s3 (`logs/shop02/trail_review/zero_jokers.txt`). Replays show
  ft01_s2's hand player selling every joker in `selecting_hand` at The Manacle, The Window and Amber Acorn
  (`logs/shop02/result_review/replay_zero_jokers_s2.txt`). Section 8 has the sampled check.

## 6. Evaluation tooling and cost

- **Registries.** `reevaluate.py` `ROWS` and `scripted_shop.py` `RECIPE_FLAGS` need `shop03` entries (flags as shop02:
  `honest_menu`, `discard_menu`, `actions=640`, `shop_actions`).
- **+ C rows.** `scripted_shop.py --run shop03 --models shop03_sK --arms A C --record --out runs/shop03_sK_panel`
  plays arm A (own shop, events; checked game for game against the plain row) and arm C (shop C in the shop, the
  model's hand play), recorded as agent `shop03_sK+shopC` (pattern: `shop01b_s1+shopC` in
  `data/jackdaw_42404f6/eval_summary.csv`). With the trunk trained, `shop03_sK + C` no longer equals `ft01_sK@1M + C`,
  so it must be played (owner's round 3 Q1).
- **Panel cost** (recorded panels): arm A about 1.3 s per game at 5 workers with 1 torch thread (shop02: about
  1.5 min per 300 games); arm C 7.5 s per game measured before the thread cap (shop01b_s1); plain greedy row about
  4 min at 1 worker. Per seed: plain row + arms A and C about 15-20 min at 5 workers.
- **Comparison tools that exist.** `logs/shop01c_primary.py --arm X --base Y` (paired own-shop difference, copies-mean,
  HELPS / HURTS / NO MEASURED READING); `logs/shop01_primary.py --run X` (own shop vs `ft01_sK@1M + C`,
  non-inferiority at -1.0, wins readout); `logs/shop02/readouts.py` (own-shop decisions per game, deaths by ante);
  `logs/shop02/drift_readout.py` (shop-head agreement with C's labels on the seed's 597 BC held-out games).
- **What does not exist:** a hand-play drift readout. The BC label files (`runs/shop01_labels_r*`) hold shop decisions
  only. A readout of hand-play agreement with ft01 needs a fixed set of recorded hand-phase observations (for
  example from shop02_sK games on non-panel game seeds) and a script that compares argmax actions, split by boss
  blind and by SellJoker / UseConsumable.
- **Detectability.** shop02 vs shop01b: per-seed sd 4.6-4.9, half-width about 0.53 per seed and 0.39 for the
  copies-mean. A shop03-vs-shop02 comparison changes most games too, so expect a copies-mean half-width of
  0.3-0.4: a copies-mean gain below about 0.35 will most likely read NO MEASURED READING.

## 7. Stop-rule and lane tooling (`scripts/shop02_checks.py`, `scripts/shop02_lanes.sh`)

- `stop` reads the reference window as absolute steps (`BASE = (20_000, 50_000)`). In shop03 the records start at
  1,001,472, so the reference must be relative to the run's first step (or a reset counter).
- `extend` reads absolute windows (500k-750k, 750k-1M) the same way.
- S1 (training blinds 1.5 below the reference), S2 (agent steps per game above 1.5x the reference), S3 (truncations
  above 1%) carry over. shop02's reference windows were 9.5-10.0 blinds and 79-80 steps per game; shop03 starts at
  shop02's end (training blinds 11.2-12.2, 90-99 steps per game in the last 250k).
- `shop02_lanes.sh` is the pattern: one systemd unit, seeds one after another, a watcher at the first checkpoint at
  or past each target, refuses interrupted or stopped seeds, `mkdir` lock. Its trunk gate must be removed; ft01's
  update-health rule (approx_kl, clip fraction) is the natural replacement now that the trunk moves.

## 8. Board-selling under sampling, non-panel game seeds (owner round 3 Q3)

`logs/shop03/facts/board_sell.py`, 300 game seeds 300000-300299 per config (not the panel, pilot or label ranges).
A **board dump** is a blind in which the model sells at least two jokers during `selecting_hand` and ends with none.
Logs: `board_sell.log`, `board_sell_shop02_greedy.log`.

| hand player, shop, mode | blinds per game | hand-phase sells per game | games with a dump (at a boss) | games ending at Ante 4+ with no jokers |
|---|---|---|---|---|
| ft01_s1 / s2 / s3 + C, sampled | 10.77 / 10.80 / 11.07 | 0.02 / 0.05 / 0.07 | 0 / 1 (1) / 2 (2) | 0 / 1 / 1 |
| ft01_s1 / s2 / s3 + C, greedy | 11.45 / 11.79 / 11.61 | 0.08 / 0.19 / 0.15 | 5 (5) / 5 (4) / 9 (5) | 5 / 3 / 1 |
| shop02_s1 / s2 / s3 own shop, sampled | 12.28 / 11.83 / 12.67 | 0.04 / 0.09 / 0.03 | 1 (1) / 0 / 0 | 0 / 0 / 0 |
| shop02_s1 / s2 / s3 own shop, greedy | 13.61 / 13.80 / 13.52 | 0.04 / 0.20 / 0.07 | 3 (3) / 7 (6) / 5 (4) | 2 / 7 / 2 |

- **All three hand players do it.** It is not a seed-2 defect: ft01_s1 and ft01_s3 dump the board too, s3 most often
  with shop C. Seed 2 is highest with its own shop (7 here; 16 on the panel against 1 and 0).
- **It is mostly a greedy-play behaviour.** Under sampling, as in training, dumps are 0-2 in 300 games. A dump is a
  run of five sells, and sampling rarely picks the sell action five times in a row.
- **Mostly in blinds that are lost anyway** (`dump_counterfactual.py`, `.txt`). Replaying the 19 greedy ft01 + C dumps
  with SellJoker masked during that blind only (everything before it identical): 16 blinds are still lost; 3 are
  beaten, and one of them (game seed 300211, Ante 8 Amber Acorn, 90,585 of 100,000 chips with 3 hands left) becomes a
  **win**. Total +15 blinds over 900 games, about 0.02 blinds per game.
- **Many dumps start at the opening of the blind** (`dump_state.txt`): 4 hands left and 0 chips in 9 of 19, for
  example The Manacle at Ante 4 and Violet Vessel at Ante 8. The network seems to judge some blinds lost before
  playing a hand, and is usually right.
- **What it means for shop03.** Training samples, so PPO sees few dumps and gets little signal from them. In a lost
  blind, selling changes no reward, so the cost PPO can see is the 3 in 19 cases. Training is unlikely to remove the
  behaviour quickly, and the expected panel effect is small (about 0.02 blinds per game), but a dump can cost a win.
  Readout: run `board_sell.py` (greedy and sampled) and the counterfactual on shop03's finals and compare with the
  shop02 rows above.

## 9. Spectral cards (`notes/research/spectral_cards.md`; steer from the shop02 thread, 8 Nov)

- shop02 opened 2 Spectral packs in 900 panel games (both shop02_s1, Jumbo; picked Familiar and Ouija), against
  1,480 Buffoon packs (`logs/shop03/facts/spectral_events.txt`; handoff).
- jackdaw mismatches M1 (Ectoplasm's hand-size cost stays -1 instead of growing) and M3 (Ankh's copy keeps Negative)
  would give an agent cheap joker slots, so they are loophole candidates; M2 (Ankh at full slots destroys every joker
  but one, a trap) would teach avoidance for the wrong reason. None is reported upstream yet.
- Where an agent can use a Spectral: inside an opened pack (the shop head decides) or from the consumable slots
  (created by The Seance, Sixth Sense and similar jokers), which the trunk decides during a blind. With the trunk
  frozen, the second path was ft01's fixed behaviour; in shop03 it can be learned.
- **What is recorded today:** panel events cover shop and pack phases only (`scripted_shop.SHOP_PHASES`), so a
  Spectral used during a blind is invisible to the readouts. A guard needs a count of Spectral uses by key and by
  phase (at least Ectoplasm and Ankh), in panels and in training.

## 10. Throughput and budget

Owner budget: 6 workers. shop02 trained at 4 envs x 4 learner threads, 90-109 steps/s with the trunk frozen. The only
unfrozen measurement is shop02's first smoke: every parameter trainable, lr 3e-4, **1** learner thread, 75 steps/s.
**Unfrozen smoke** (`logs/shop03/facts/smoke.sh`, `smoke_a.log`, `smoke_b.log`): an unfrozen resume of shop02_s1,
lr 1e-4, entropy 0.01, own shop, 4 learner threads, 30,720 steps each; the smoke models are never evaluated.

| | steps/s overall | per-rollout window | approx_kl (all samples) | clip fraction |
|---|---|---|---|---|
| a: 4 envs | 47 | 30-84 | 0.003-0.010 | 0.019-0.042 |
| b: 5 envs | 70 | 54-102, rising to 94-102 at the end | 0.003-0.006 | 0.014-0.044 |

- **Update health is fine.** KL and clip fraction sit below ft01's (0.007-0.010, 0.055-0.075) and far below
  ft01's rule (0.02, 0.15). The fresh Adam on the trunk did not produce a jump in the first rollouts.
- **The steps/s are contaminated.** Other work shared the box (load average 9-10 over the smoke: a Rust build, other
  agent sessions, the `balatrollm` process); `journalctl` shows 45 CPU-minutes in 18.5 wall minutes. b's last
  windows (94-102) are the best guide. Planning figure: **80-100 steps/s**, so 2.8-3.5 h per 1M-step seed,
  8.5-10.5 h for three seeds one after another. Re-measure on a quiet box before freezing.
- Budget 6 workers: 5 env workers plus the learner (its 4 threads run while the env workers wait) fits it.

## 11. What a shop03-vs-shop02 comparison can and cannot say

shop03_sK is shop02_sK trained for 1M more steps with the trunk unfrozen. Two things change at once: the trunk
trains, and the shop head and critic get 1M more steps. shop02_s1 was still rising at 1M (+0.44 training blinds over
its previous 250k; s2 +0.10, s3 +0.16; `data/shop02/extend.json`). A gain of shop03 over shop02 therefore cannot be
credited to hand play alone. Two readouts separate them partly: `shop03_sK + C` minus `ft01_sK@1M + C` (hand play
under the same scripted shop) and the hand-play drift readout. Only a control (shop02's head trained 1M more with the
trunk frozen, about 2.6 h per seed) separates them fully. The owner chose option A in round 3, not C ("both").

## 12. The box

8 cores, 14.5 GB (10.1 GB free at pick-up). Rebooted at 20:29 SGT 8 Nov with nothing of this campaign running.
Another project's process (`balatrollm-pass3`, 1 core) is running. `scripted_shop.py --record` and `reevaluate.py`
rewrite `data/jackdaw_42404f6/*.csv`: never two at once.
