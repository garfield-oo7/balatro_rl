# shop02 seed 1: advisor round after training (fresh Fable sub-agent, 7 Nov 2026, protocol step 6)

**Short answer.** Seed 1's training record shows no stall, no loop, no truncation, no deal memorisation, no entropy
collapse and no money or sell exploit. The rise in training blinds (9.59 to 12.04, sampled policy, training deals) is
real play: the head rerolls less, keeps money and earns interest, buys about three times as many Planets as shop C and
uses them, sells weak jokers about three times as often as C, and prefers jokers that grow (Blue Joker, Banner,
Swashbuckler) over jokers that fade (Popcorn, Ice Cream). Steps per game rose with blinds and steps per blind stayed
at 8.2. The shop C reference under the same sampling is ft01's own training curve, about 10.2 to 10.5 blinds, so the
sampled head is now about 1.7 blinds above its teacher: four times the pre-registered prediction (+0.0 to +0.6), which
rested on the premise that the teacher bounds the gain. That premise looks wrong, and the reason is visible in the
decisions (C spends on rerolls and barely values Planets or the economy). **No amendment is needed** before seeds 2 and
3 continue. One optional, non-blocking amendment is worth writing for the readout stage: the arm A events already
carry buys by card set, consumables used, dollars at shop entry and interest, so the readouts can report the mechanism
for free. Nothing here is a panel result; the first panel number is the 1M primary after seed 3.

Reviewed read-only. Scratch under `logs/shop02/advisor_s1/` (`tb_windows.py`, `tb_series.py`, `pilot_tab.py`,
`econ_check.py`, the pilot output). No code, data or run file was changed. The advisor tool (Fable) was consulted
twice: before the diagnostic, and on the finished note.

**Disclosure.** I ran the harness's own peek-free pilot (`scripted_shop.py --pilot`: 30 non-panel seeds 200000-200029,
rates only, blinds hidden) for `shop02_s1` arms A and C and `shop01b_s1` arms A and C, 2 workers at 1 torch thread
each, 5 minutes. Output `logs/shop02/advisor_s1/pilot/results.json`. I did not read or report any blinds, steps or
ante-of-death from it. Shop visits per game are printed by the pilot summary itself and are reported below; the owner
should know that visits per game track blinds beaten closely, so that line is as close to a 30-seed peek as this note
gets. No panel seed (100000-100299) was played.

## 1. Seed 1's training record (TensorBoard, `runs/shop02_s1/tb`; `logs/shop02/checks.jsonl`)

Window means (`shop02_checks.scalars` and `window_mean`; the lane's checks use the same reader).

| window | blinds | steps/game | steps/blind | ante reached | expl. var. | value loss | entropy loss | approx_kl (all) | clip |
|---|---|---|---|---|---|---|---|---|---|
| 20-50k (reference) | 9.59 | 80.4 | 8.38 | 3.72 | 0.76 | 1.91 | -0.98 | 0.0012 | 0.006 |
| 0-250k | 10.26 | 84.5 | 8.24 | 3.95 | 0.78 | 1.95 | -1.05 | 0.002 | 0.011 |
| 250-500k | 10.98 | 90.6 | 8.25 | 4.19 | 0.80 | 1.82 | -1.05 | 0.002 | 0.013 |
| 500-750k | 11.60 | 95.4 | 8.22 | 4.38 | 0.82 | 1.70 | -1.01 | 0.002 | 0.012 |
| 750k-1M | 12.04 | 99.0 | 8.22 | 4.53 | 0.84 | 1.60 | -0.99 | 0.002 | 0.013 |

- The rise is gradual, 0.2 to 0.5 per 50k window, with ordinary dips (650-700k 11.41 after 11.74). No jump of the
  kind an exploit discovery gives (`tb_series.py` output, 21 windows).
- Steps per blind is flat at 8.2 from the first 250k on, slightly below the start (8.38). Longer games are longer
  because more blinds are beaten, not because the head loops in the shop. S2 (1.5x the start, about 120 steps) was
  never near firing (max 99.4 at the 1M check).
- Truncations 0, dead ends 0 through 1M (`balatro/truncations`, `balatro/dead_ends`). Training wins 0.2-0.3% of games,
  the same as ft01's training rate with shop C.
- Entropy did not collapse: `train/entropy_loss` -0.98 to -0.99 (all samples; hand play is frozen, so its per-state
  entropy is fixed and only the state mix moves). The gain is not from the head sharpening toward its argmax.
- Critic: explained variance 0.76 to 0.84, value loss 1.9 to 1.6, both improving steadily. The critic learned the
  shop states it had never seen as agent steps (facts section 3), as the pre-registration hoped.
- approx_kl about 0.002 over all samples, so about 0.006 on the 30% of samples that are head decisions
  (pre-registration readout 7). Clip fraction 0.011-0.013. These are small, steady updates at lr 1e-4.
- Action shares, start (20-50k) to last 250k: Reroll 0.073 to 0.064, BuyCard 0.061 to 0.073, SellJoker 0.011 to
  0.025, UseConsumable 0.007 to 0.011, OpenBooster 0.017 to 0.018, SkipPack 0.002 to 0.002; Discard 0.164 to 0.136,
  PlayHand 0.293 to 0.286 (hand play frozen, so these two are a state-mix shift: fewer discards per blind with a
  stronger build). Times steps per game: BuyCard 4.9 to 7.2 per game, SellJoker 0.9 to 2.5, Reroll 5.9 to 6.3,
  UseConsumable 0.6 to 1.1. The early-warning thresholds (SellJoker > 4%, OpenBooster > 8%, Reroll > 30% or < 1%) were
  never approached.
- Drift (`data/shop02/drift_s1_*.json` vs `runs/shop01b_s1/bc_log.json`): agreement with C 0.926 to 0.685 / 0.691 /
  0.711 / 0.675, NLL 0.20 to 1.01, hard set 0.816 to 0.767, full-slot sell AUC 0.959 to 0.913. By type at 1M: Reroll
  0.958 to 0.318 (n 4736), NextRound 0.982 to 0.880, BuyCard 0.860 to 0.745, SellJoker 0.263 to 0.543, SkipPack 0.904
  to 0.277 (n 94), OpenBooster 0.942 to 0.897, PickPackCard 0.904 to 0.863, UseConsumable 0.963 to 0.972. The
  "agreement below 0.80" early warning fired at 250k and stayed; it is monitoring only by design, and the
  pre-registration says a fall while blinds rise is the expected result. The prediction (0.85-0.92) was missed on the
  low side because the head left C's reroll habit almost entirely (where C rerolls, the head rerolls only one time in
  three; its NextRound and BuyCard agreement say it leaves or buys instead).
- Trunk gate: 11 frozen tensors `torch.equal` at 250k, 500k, 750k and final (`checks.jsonl`), and section 4's arm C
  identity check confirms it behaviourally.
- Deals cannot be memorised: each worker's deal seed is `TRAIN1x<worker>_<episode_count>` (jackdaw `balatro_env.py`
  lines 100-101, prefix from `train_ppo_baseline.py` line 39), so the 10,800 training games were 10,800 distinct deals.

## 2. The shop C reference under sampling

The owner's question: what would shop C-like play score as training blinds? The nearest measurement is ft01's own
training curve: shop C in the loop, hand play sampled, 8 envs (`runs/ft01_sK/tb`).

| run | 20-50k | last 250k | last 50k | greedy panel + C (recorded) |
|---|---|---|---|---|
| ft01_s1 | 9.39 | 10.18 | 10.36 | 11.06 |
| ft01_s2 | 9.42 | 10.14 | 10.13 | 11.24 |
| ft01_s3 | 9.38 | 10.47 | 10.69 | 11.29 |
| shop02_s1 start (shop01b_s1 sampled) | 9.59 | | | 10.27 (own shop) |
| shop02_s2 start | 9.62 | | | 10.44 (own shop) |

Caveats: ft01's last window is hand play at about 0.9M steps still training at lr 3e-4, not ft01@1M frozen, so 10.2 to
10.5 is an approximation of "ft01@1M + C under sampling", not the number. No sampled-mode panel row exists for shop01b
or ft01 + C (`eval_summary.csv` has sampled rows only for run07-run10 and the teacher rows), so the sampling penalty
cannot be measured directly. The start numbers do line up: shop01b under sampling starts 0.6 to 0.9 below ft01 + C
under sampling, the same size as the recorded greedy gap (0.68 to 0.80).

Reading: shop02_s1 under sampling ends about 1.7 blinds above its teacher under sampling, and 2.45 above its own
start. The pre-registration predicted a copies-mean gain of +0.0 to +0.6 on the panel and wrote "the gap to C bounds
what it can reach without exceeding its teacher". If the sampled-to-greedy translation holds as it did at the start,
the panel gain would be far above the prediction. That is not a reason to distrust the run; it is a reason to check
the mechanism, which section 4 does. The number itself must not be translated into a panel figure in any write-up.

## 3. Loophole, reward-hacking and bug checks

| check | result | evidence |
|---|---|---|
| Stall or idle loop | no | steps per blind 8.2 flat; S2 far from firing; idle actions masked since run01 |
| Step-cap truncation | none | `balatro/truncations` 0 at every check; pilot dead ends 0, masked actions taken 0 |
| Deal memorisation | impossible | distinct deal per episode (section 1) |
| Sharpening (sampled gain without greedy gain) | not the explanation | entropy flat; and the greedy pilot shows the same decision shifts as training |
| Reward hacking (reward without blinds) | not possible | reward is +1 per blind, +1 per ante, +10 win, -1 loss (`balatro_wrappers.py`); blinds are read from the game state |
| Money from nowhere | no | pilot: income per round median $9, p90 $12, max $26; the $26 round is a boss round holding Matador ($8 on a boss trigger) plus blind reward, hands left and the $5 interest cap; the richest game ($199 at its 23rd shop) earned $11-13 per round with interest capped at $5 and held Bootstraps (`econ_check.py`) |
| Sell exploit | no | pilot: 84 sells, dollars gained / cost mean 0.50, the simulator's floor(cost/2) (`shop.py:797`, `card.py:481`); the two sells above cost are in one game holding Gift Card (sell value grows each round); sold a joker bought in the same visit 5 of 84 times |
| Hand play changed | no | trunk gate 4 of 4; pilot arm C for shop02_s1 equals shop01b_s1 arm C 30 of 30 games, events identical |
| Trainer or watcher bug | none seen | no warning or traceback in `shop02_s1.log`; `checks.err` empty; episodes counted per window 2918 / 2746 / 2619 / 2525 sum to 10,808 against the log's final 10,851; the 43 extra are the games after the 1M checkpoint (the run ends at 1,001,472) and rollout-boundary rounding |

One observation, not a fault: with `--shop none`, `train_ppo_baseline.py` line 43 builds `RunWrapper` with no agent-step
cap (the base env's 600-step cap is the only limit), so S3 could only fire through the base cap. S2 covers loops, and
at 99 steps per game neither is near. Worth a line in the write-up; no amendment.

## 4. Mechanism (the 30-seed non-panel pilot, greedy, `pilot_tab.py`)

Per game unless marked. shop01b_s1 arm A is the start model; arm C is the teacher on the same hand play and seeds.

| | shop01b_s1 own | shop01b_s1 + C | shop02_s1 own |
|---|---|---|---|
| shop visits per game (tracks blinds; see the disclosure) | 10.47 | 11.53 | 13.83 |
| Reroll per visit / $ per visit | 0.77 / 3.87 | 0.76 / 3.80 | 0.52 / 2.47 |
| BuyCard: Joker / Planet | 3.87 / 0.20 | 4.83 / 0.43 | 6.50 / 1.43 |
| $ spent: Jokers / Planets | 18.1 / 0.6 | 23.2 / 1.3 | 32.9 / 4.3 |
| UseConsumable (all Planets) | 0.30 | 0.43 | 1.53 |
| SellJoker | 0.47 | 0.93 | 2.80 |
| **per visit** (longer games inflate the per-game rows): Joker buys / Planet buys / SellJoker / UseConsumable / $ on jokers | 0.37 / 0.02 / 0.04 / 0.03 / 1.7 | 0.42 / 0.04 / 0.08 / 0.04 / 2.0 | 0.47 / 0.10 / 0.20 / 0.11 / 2.4 |
| OpenBooster / PickPackCard | 1.17 / 1.17 | 1.03 / 1.03 | 1.57 / 1.50 |
| dollars at shop entry: mean, Ante 1-2, 3-4, 5+ | 12.9; 8.5, 13.3, 26.1 | 11.4; 8.5, 11.1, 18.8 | 36.2; 11.5, 31.5, 72.5 |
| interest per round | 0.76 | 0.51 | 2.73 |
| jokers at end (mean) | 4.20 | 4.50 | 4.57 |

What the head learned, in order of size:

1. **The economy.** It rerolls a third less per visit and keeps money, so interest runs at $2.7 per round against
   $0.5 to $0.8 (the cap is $5). At Ante 3-4 it enters the shop with $31 against C's $11. Per visit it spends about
   the same on jokers as C ($2.4 against $2.0, 0.47 against 0.42 joker buys); the larger per-game totals ($33 against
   $23) come from more visits and more money in hand. It also hoards past the $25 interest cap late in long games ($72
   at Ante 5+, one game at $199 with Bootstraps, which pays mult per $5 held). The owner's design note (`notes/design_ideas.md` lines 20-25,
   73-76) said exactly this: money pays off two or three antes later and C's one-hand valuation cannot see it.
2. **Planets.** 0.10 Planet buys per visit against C's 0.04 and shop01b's 0.02 (1.43 buys and 1.53 uses per game
   against C's 0.43): Uranus (Two Pair), Mercury (Pair), Saturn (Straight), Pluto (High Card), Earth (Full House). It
   levels the hands the frozen hand player actually plays. C values a Planet by one sampled hand (`scripted_shop.py`
   `planet()`), so it values them little and seldom clears the buy bar.
3. **Sells.** 0.20 per visit against C's 0.08 and shop01b's 0.04 (2.8 per game against 0.93 and 0.47). shop01c measured about +0.75 blinds per extra sell
   (`advisor/shop01c_result.md`); PPO found the same lever from outcomes alone, with no label for it, which is why
   SellJoker agreement with C rose from 0.26 to 0.54 while every other type fell. The jokers sold are flat ones
   (Scholar, Shoot the Moon, Even Steven, Smiley, Sly).
4. **Which jokers.** Bought most: Gros Michel, Banner, Swashbuckler, Blue Joker, Sly; at game end: Blue Joker 11,
   Banner 10, Swashbuckler 10, Abstract 9, Misprint 8 (of 30 games). Popcorn and Ice Cream, C's two most-bought jokers
   (fading, `design_ideas.md` line 47), fall to 0.20 and 0.23 buys per game and do not appear among the end-game
   jokers. Swashbuckler (mult equal to the sell value of the other jokers) fits a head that holds several jokers.

Everything the head does is a known Balatro strategy that the teacher does not have. The pre-registration's bound
("without exceeding its teacher") assumed the head could only re-weight C's choices; the shop head also reads the
offers and the money, and PPO used them.

## 5. Amendments: none required; one optional readout

- **Stop rules, readouts, order: no change.** No rule fired or came close; the lane order is as frozen (seeds 2 and 3,
  extension decision from the curves, then the 1M panels and the primary, then the extension if the rule says so).
  Seed 1's last-250k rise is +0.44 (threshold 0.2), so seed 1 votes to extend; the rule needs two seeds.
- **Optional (owner's call, write it as an amendment row before the readouts run; it does not block training):** add
  to secondary readout 2 the mechanism fields that arm A already records: buys by card set (Joker / Planet / other),
  consumables used by key, dollars at shop entry by ante band, interest per round, reroll spend per visit, jokers at
  end by key, for shop02_sK, shop01b_sK and shop01b_sK + C. `logs/shop02/readouts.py` reads the same `results.json`
  that `pilot_tab.py` read, so this is a reporting change, not a measurement change. Without it the write-up can state
  the mechanism only from this 30-seed pilot.
- **Not recommended:** adding the sampled training number to any result table, playing checkpoint or early panel rows,
  or changing the extension rule because the curve is still rising. The rule already handles that case.

## 6. What to tell the owner, plainly

- Seed 1 trained cleanly. Every safety check passed at every checkpoint, hand play is bit for bit ft01's, and a
  behavioural check on 30 non-panel games with shop C in the loop reproduced shop01b's games exactly.
- During training, with the policy sampling its moves, the agent went from 9.6 blinds per game to 12.0. For scale,
  ft01's own training with shop C scored about 10.2 to 10.5 under the same kind of sampling. These are training-time
  numbers on training deals; the panel number comes after seed 3, and the honest comparison is the pre-registered one
  (shop02_sK minus shop01b_sK on the 300 panel seeds, greedy).
- I looked for the usual ways a number like this is fake: looping in the shop, running out the step cap, memorising
  deals, money appearing from nowhere, sells paying more than they should, hand play drifting. None is present. The
  gain is a different shop strategy: fewer rerolls, money kept for interest and spent on jokers at Ante 3-4, about three
  times as many Planets bought and used, about three times as many weak jokers sold, and growing jokers kept over
  fading ones. These are the ideas in `notes/design_ideas.md`; PPO found them from game outcomes with no reward term.
- Agreement with shop C's labels fell from 93% to 68%. That was expected to fall; it fell further than predicted
  because the head stopped copying C's rerolls. The one place agreement rose is selling jokers, where shop01c already
  showed C's rule was too timid.
- The pre-registration predicted a panel gain of 0.0 to 0.6 blinds and said the teacher bounds the gain. If the panel
  confirms the training curve, the prediction and its premise were wrong, and the write-up should say so and say why
  (section 4). A missed prediction in this direction is still a missed prediction.
- Seed 2 is rising more slowly (10.15 at 250k against seed 1's 10.65; 10.96 at 350-400k against 11.16), with the same
  shifts in a sharper form (Reroll share 0.072 to 0.026 by 250k, BuyCard 0.065 to 0.086, SellJoker 0.013 to 0.032).
  Copies differ; the verdict is the copies-mean.

## 7. Watch list for seeds 2 and 3

1. Steps per blind near 8.2 and flat; a rise above about 9 with blinds flat would be the loop signature S2 is meant
   to catch earlier than its 1.5x threshold.
2. Truncations 0 and dead ends 0 at every check.
3. Trunk gate at every checkpoint and on final.zip.
4. The same direction of share changes (Reroll down, BuyCard, SellJoker and UseConsumable up); a seed that moves the
   other way or sits still is a copy to report, not a failure.
5. Explained variance rising from about 0.75 toward 0.84 and value loss falling; a critic that does not improve would
   leave the head's advantages noisy and the curve flat.
6. Seed 2's final-250k rise against its 500-750k window (the extension vote). Seed 1 voted +0.44.
7. Throughput: seed 2 ran at 88 steps/s while my pilot shared the box (seed 1 averaged 102); expect seed 2 to finish
   near 13:20Z and seed 3 near 16:20Z, the 1M panels and primary about 75 minutes later, and if the rule says extend,
   about 8.5 more hours before the 2M rows.

## Recommendations

1. **No amendment** to the frozen pre-registration before seeds 2 and 3 finish. Continue as launched.
2. **Write the optional readout amendment** (section 5) as a campaign-log row if the owner wants the mechanism in the
   result; it changes reporting only and must be in place before `readouts.py` runs after seed 3.
3. **Report the training-curve numbers with their reference and caveats** (section 2) in the heartbeat and the
   notebook: sampled policy, training deals, ft01's curve as the C reference, no translation to panel blinds.
4. **Record this pilot** in the campaign log as a disclosed non-panel diagnostic (30 seeds from 200000, 4 jobs;
   blinds not read; shop visits per game reported because the pilot summary prints it, and it tracks blinds beaten),
   with the identity check result (30 of 30, events identical) as a second trunk confirmation.
5. **Pre-write the two readings of the verdict** before the panels run: (a) HELPS with a gain above the prediction,
   where the write-up names the mechanism and the wrong premise; (b) NO MEASURED READING or a smaller gain, where the
   write-up explains the sampled-to-greedy gap and does not reach for the training numbers.
6. **For the next experiment, after the verdict:** the natural follow-ups are unfreezing the trunk so hand play can
   adapt to the Planets and jokers the head now buys, and a features check that the head can see money and interest
   explicitly (it found them through the observation it has). A KL or BC anchor is not indicated by seed 1: drift
   from C was the point and did not hurt. These are for the owner's round, not for this campaign.
7. **Watch seeds 2 and 3 by the list in section 7**; the stop rules stand as frozen.

---

# Seed 2 (same advisor, 7 Nov 2026 13:30Z, after `shop02_s2` reached 1M)

**Short answer.** Nothing in seed 2 changes the seed-1 reading: no loophole, bug or exploit sign, every check passed,
and the head moved in the same direction. Seed 2 rose fast to 11.26 by 500k, dipped to 10.9-11.0 over 600-750k and
recovered to 11.2-11.4 by 1M; its last-250k window is 11.18 (start 9.62), so +1.56 over its start against seed 1's
+2.45. The plateau has a visible cause in the action record: seed 2 learned two of seed 1's three levers (fewer rerolls,
more sells, in fact more sells than seed 1) **but not the Planet lever**. Its consumable use ended at the start rate
while seed 1 trebled it. That is copy variance in which strategy PPO found, within the project's known copy spread,
not a malfunction. **No amendment** before seed 3 finishes and the panels run.

Read-only; scratch under `logs/shop02/advisor_s2/` (the two TensorBoard readers copied from `advisor_s1/`). No pilot
was run for seed 2: the TensorBoard record answers the questions, and `UseConsumable` is a clean proxy for Planet use
(every consumable seed 1 used in the pilot was a Planet).

## S2.1 Record and checks (`runs/shop02_s2/tb`, `logs/shop02/checks.jsonl`, `logs/shop02_lanes.log`)

| window | s2 blinds | s2 steps/game | s2 steps/blind | s2 expl. var. | s2 value loss | s2 entropy loss | s1 blinds | s1 expl. var. |
|---|---|---|---|---|---|---|---|---|
| 20-50k (ref) | 9.62 | 79.0 | 8.21 | 0.77 | 1.89 | -0.89 | 9.59 | 0.76 |
| 0-250k | 10.09 | 82.0 | 8.13 | 0.76 | 2.07 | -0.97 | 10.26 | 0.78 |
| 250-500k | 10.90 | 88.0 | 8.07 | 0.78 | 1.97 | -0.96 | 10.98 | 0.80 |
| 500-750k | 11.08 | 87.3 | 7.88 | 0.80 | 1.96 | -0.96 | 11.60 | 0.82 |
| 750k-1M | 11.18 | 90.1 | 8.06 | 0.80 | 1.93 | -0.93 | 12.04 | 0.84 |

- Trunk gate 4 of 4 (`trunk_s2_250000` to `trunk_s2_final`); stop rules pass at every checkpoint; truncations 0,
  dead ends 0; no warning or traceback in `shop02_s2.log`; the run took 186 min at 90 steps/s against seed 1's 102; it was
  already at 88-92 before my seed-1 pilot overlapped it for five minutes, so the pilot does not explain the difference.
- Steps per blind 7.8 to 8.2, flat or slightly down: no loop. S2 (threshold about 119) never above 92.
- approx_kl 0.002 all-sample (about 0.006 on head decisions), clip 0.011-0.012, as seed 1.
- Entropy: `entropy_loss` -0.89 at the start, -0.99 at 100-200k, -0.92 at 1M: the all-sample entropy fell a little
  over the plateau, and part of that is the state mix (hand play is frozen, so its share of the samples moves the mean);
  seed 1 moved the same way from its 200k point (-1.09 to -1.00). No collapse (the ent_coef 0.01 term holds it).
- Drift (`data/shop02/drift_s2_*.json`; start `runs/shop01b_s2/bc_log.json`): agreement 0.926 to 0.678 / 0.692 /
  0.694 / 0.681; NLL 0.217 to 1.008; hard set 0.836 to 0.771; sell AUC 0.960 to 0.896. By type at 1M: Reroll 0.94 to
  0.32, NextRound 0.98 to 0.89, BuyCard 0.88 to 0.73, SellJoker 0.32 to 0.55, SkipPack 0.95 to 0.18 (n 83), OpenBooster
  0.93 to 0.98, PickPackCard 0.92 to 0.89, UseConsumable 0.99 to 0.92. The same pattern as seed 1 to two decimals on the
  big types (seed 1 at 1M: Reroll 0.32, BuyCard 0.75, SellJoker 0.54, NextRound 0.88).

## S2.2 Why seed 2 plateaued: the levers it found and the one it did not

Action shares, start (20-50k) to the last 250k, both seeds; per game = share x steps per game.

| lever | s2 start | s2 1M | s2 per game | s1 start | s1 1M | s1 per game |
|---|---|---|---|---|---|---|
| Reroll | 0.072 | 0.051 | 5.7 to 4.6 | 0.073 | 0.064 | 5.9 to 6.3 |
| SellJoker | 0.013 | 0.034 | 1.0 to 3.1 | 0.011 | 0.025 | 0.9 to 2.5 |
| BuyCard | 0.065 | 0.076 | 5.1 to 6.8 | 0.061 | 0.073 | 4.9 to 7.2 |
| **UseConsumable** (Planets) | 0.006 | **0.004** | 0.5 to **0.36** | 0.007 | **0.011** | 0.6 to **1.1** |
| OpenBooster / PickPackCard | 0.018 / 0.014 | 0.020 / 0.019 | | 0.017 / 0.015 | 0.018 / 0.017 | |

- **The Planet lever is the difference between the copies.** Seed 1's consumable use rose steadily from 250k (0.005,
  0.010, 0.008, 0.012 at the four checkpoints' windows); seed 2's fell from 0.009 at 50-100k to 0.002 over 500-750k and
  ended at 0.004, the start rate. Section 4 showed that for seed 1 this lever was 1.4 Planet buys and 1.5 uses per
  game, the hands the frozen player plays levelled up. Seed 2 cut rerolls harder and sold more, and opened slightly
  more packs instead, which is a smaller gain.
- **Two dips, both when rerolls were cut hardest.** First: blinds 10.70 (100-150k) to 10.36 to 10.15 (200-250k)
  while the Reroll share fell to its run minimum, 0.029 / 0.033 / 0.026; recovery to 10.67 at 250-300k as rerolls
  came back to 0.038. Second: 10.99 / 10.88 / 10.99 over 600-750k after 11.35 at 550-600k, with Reroll 0.036-0.044
  and BuyCard (0.070) and UseConsumable (0.002) at their lowest; recovery at 750-800k with Reroll 0.048, and BuyCard
  and SellJoker back to 0.076 / 0.035 by 950k-1M. Neither dip has an event behind it (no resume, nothing in the log):
  the head under-shopped by rerolling too little, and blinds returned when the share returned toward 0.05. The
  recovery to 11.27 in the last 50k and 11.43 in the final rollout says the curve is not falling.
- **Critic.** Explained variance sits at 0.79-0.80 from 450k and value loss at 1.9-2.0, while seed 1 went on to 0.84
  and 1.6 over the same span. In seed 1 the critic improved together with the blinds; in seed 2 both are flat. A
  flat policy gives the critic a fixed return distribution and nothing new to explain, so this reads as an effect of
  the plateau at least as much as a cause. It is not a malfunction: 0.80 is above ft01's 0.75-0.77 at 1M, and above
  the pre-registration's smoke range (0.7-0.8).
- **Is it variance?** Yes, by the project's own yardstick. ft01's three copies ended 10.14 / 10.18 / 10.47 under the
  same sampling with shop C fixed; copies of one recipe have ranged from 0.43 to 2.06 blinds at 1M (AGENTS.md
  glossary). Two
  PPO copies finding different subsets of the same levers and ending 0.86 apart is inside that. Seed 2 is still
  about +0.7 to +1.0 above the C-under-sampling reference (10.14 for ft01_s2) and +1.56 above its own start.
- **Would 2M move it?** Unknown; the small KL and the recovery after the dip say the head is still moving slowly,
  and the Planet lever is one seed 1 found only after 250k. That is exactly the question the frozen extension rule
  decides from seed 3's vote, and the verdict stays the 1M one either way.

## S2.3 Amendments before seed 3 and the panels: none

- Stop rules, readouts and order stand. The extension vote is s1 +0.44, s2 +0.10; the rule needs seed 3 at +0.2 or
  more over its 500-750k window. Seed 3 started 13:17Z and is running at about 102 steps/s, so 1M falls near 16:05Z
  and the 1M primary near 17:20Z (01:20 SGT).
- **A decision the owner may face after the panels, not now:** if seed 3 votes no, there is no extension even though
  seed 1 was still rising at 1M. A 2M continuation written after the primary is read would be panel-informed. If the
  owner wants that option, it should be a new pre-registered follow-up after the verdict (a continuation of the
  recipe, reported as such), not an amendment to shop02. My recommendation is to let the rule decide and keep the
  1M verdict clean.
- The optional readout amendment (section 5) is now worth more, not less: Planet buys and consumable uses per visit on
  the panel's arm A events would test the copy difference above directly for all three seeds.

## S2.4 Watch list for seed 3 (adds to section 7)

1. `actions/UseConsumable` after 250k: above about 0.008 says seed 3 found the Planet lever like seed 1; near 0.004
   says it did not, like seed 2. Report it either way; it is the one share that separated the copies.
2. A dip-and-recovery like seed 2's two (200-250k and 600-750k) is ordinary; the signature is a Reroll share below
   about 0.035 while blinds drop. A dip that does not recover within two 50k windows is the under-shopping excursion
   to describe in the write-up.
3. Explained variance: flat at 0.80 goes with a flat curve; a rise toward 0.84 has so far gone with a rising one.
4. Seed 3's extension vote (last 250k minus 500-750k), which now decides the extension on its own.
5. As before: steps per blind near 8, truncations 0, the trunk gate at every checkpoint.

## Recommendations (seed 2)

8. **No amendment.** Continue seed 3 and the frozen panel order.
9. **Report the copy difference plainly** to the owner: both seeds cut rerolls and sold more; only seed 1 learned to buy
   and use Planets; seed 2 plateaued at about +1.6 over its start, seed 1 at about +2.45. The verdict is the
   copies-mean on the panel, and the panel has not been played.
10. **Keep the optional readout amendment on the owner's decision list** (write it before `readouts.py` runs, about
    17:20Z); add "Planet buys and consumable uses per visit, per seed" to its field list, since that is what separates
    the copies.
11. **If the extension rule says no,** do not write a post-hoc extension; if the owner wants 2M anyway, pre-register it
    as a follow-up after the verdict.
