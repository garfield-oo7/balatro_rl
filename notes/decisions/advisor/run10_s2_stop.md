# Advisor note: run10 seed 2 stopped at 1M (read 21 Oct 2026)

Evidence: `data/training_curves.csv` (run10_s1, run10_s2_stopped_1M, run07_s1-3, run09m_s1-5, binned
per 100k steps), both run10 manifests, and three small checks run in this session (under 2 cores, about
3 minutes; scripts in `/tmp/advisor_s2/`, not committed). The verdict rule is untouched.

## 1. Verdict: a pathology, not a slow seed

**It never tracked seed 1.** Blinds were behind from about 60k steps (0.63 against 1.11 in the 100k to
200k bin) and the gap widened every bin: 1.7 against 3.2 at 400k, 2.4 against 4.7 at 1M. run07_s2 is
what "slow but normal" looks like: 2.3 at 400k, then 3.0, 3.5, 4.0, 4.5 by 1M, still climbing. Seed 2
went 2.02, 2.08, 2.23, 2.34, 2.43 over its last four bins. No run07-recipe seed (three of run07, five
of run09m) was below 3.0 at 1M: the rule's base rate on this architecture is 0 of 8.

**Where the blinds went: the shop.** Action shares at 0.9 to 1.05M:

| action | run10_s2 | run10_s1 | run09m s1-s5 |
|---|---|---|---|
| OpenBooster | 5.2% | 0.5% | 0.6 to 1.4% |
| PickPackCard | 4.4% | 0.4% | 0.5 to 1.2% |
| BuyCard | 4.4% | 9.3% | 9.3 to 9.8% |
| Reroll | 0.2% | 3.0% | 3.3 to 3.7% |
| SellJoker | 2.0% | 0.9% | 0.9 to 1.6% |

Seed 2 spends its money on booster packs, sells jokers, and almost never rerolls. Every healthy seed
buys from the shop row, rerolls, and keeps jokers. A joker board carries a run past Ante 2; pack
contents rarely do. Seed 2's training games top out at a mean ante of 1.4 (seed 1: 2.1).

**Hand play is secondary.** Seed 2 discards more (27% of actions against 22 to 24%). Its menu weights
are larger, not smaller: discard weights 1.01 / 1.16 against 0.41 / 0.46, play weights 2.69 against
1.91. The feature was used; a policy leaning harder on the menu with a weak board still cannot clear
harder blinds. Read the weights as "used", not as the cause.

**Not a stall, crash, or optimiser problem.** Truncations, dead ends and SkipBlind are zero; entropy
matches (-1.10 against -1.11); approx_kl and clip fraction are a little lower on seed 2 (0.005 / 0.038
against 0.007 / 0.056), a settled policy. Value loss is lower (0.64 against 1.57) only because its
returns are smaller; explained variance is 0.44 against 0.54.

## 2. The deals are not harder

Worker w of seed K plays games `TRAIN{K}x{w}_{episode}` (`train_ppo_baseline.py` line 290, jackdaw
`balatro_env.py` line 100). The never-discard greedy player (`baselines.py`) played the first 25 games
of each of the 8 workers for both prefixes, 200 games each: TRAIN1x 1.06 blinds, TRAIN2x 1.01,
difference 0.06 +/- 0.18. No measured difference; the histograms match.

## 3. The policy is the difference

Both 1M checkpoints played the same 20 panel seeds greedily (offset 100000, `evaluate.make_env` with
`honest_menu`, `discard_menu`, 640 slots). Seed 1: 5.95 blinds (max 13). Seed 2: 3.50 (max 6). Paired
difference 2.45 +/- 1.97; seed 1 ahead on 11 games, tied on 3. Seed 2 repeats the habit on fresh games:
OpenBooster 7.3%, PickPackCard 7.0%, Reroll 0.3%, BuyCard 4.1%. Same games, different player.

**Code is the same.** The manifests differ in `run_name`, `seed` and commit; the diff between b41f230
and c5065e7 is `scripts/run10_lanes.sh` alone. Sharing the box changes timing only (lockstep, one
torch thread).

## 4. What happened, in plain language

Early on the policy is close to random and nearly every game ends in Ante 1. Which shop habit gets
reinforced depends on which actions happened to pay off in that seed's first games. Seed 2 found that
opening packs sometimes clears Ante 1 (a planet card levels a hand) and the reward (+1 per blind) paid
it for that. Once packs are the habit, rerolls are sampled so rarely (0.2%) that the agent never learns
what a good one is worth, and PPO's small updates make a habit with a steady payoff hard to leave.
Entropy looks normal because hand-play choices dominate it; the shop sub-policy collapsed on its own
(primer: exploration and local optima).

Whether the discard feature made this more likely, one seed cannot say. The blinds gap opens by 60 to
100k, before the pack share splits (about 150k), so the earliest difference is not the shop. run07's
recipe went 0 for 8 on this failure; run10 is 1 for 2.

## 5. Recommendation

1. **Count seed 2 as stopped. Do not resume it.** Resuming after reading the curve is the peek the
   pre-registration forbids, and the checkpoint is the pack habit; more steps would train it.
2. **Start seed 4 (lane B) now.** Nothing points at the code or recipe: seed 1 is healthy, the deals
   are matched, the manifests agree. Waiting costs about 12 hours and buys nothing.
3. **Amendment 4, written before seeds 3 to 5 report:** the verdict is read over the seeds that
   complete; a stopped seed is reported beside it with its diagnosis and counts against the recipe on
   robustness. A second stop makes the recipe less robust than run07 whatever the paired CIs say. A
   fresh seed 6 may be added only if written in now, reported as seed 6, with seed 2's stop kept.
4. **The stop rule is not miscalibrated.** It was set from 0 of 8 run07-recipe seeds and caught a seed
   that is qualitatively different (flat, pack loop), not a slow one.

What would change my mind: a second stopped seed (then pause and look at the first 100k steps with and
without the feature). Cheap follow-up if wanted: shop choices per ante of seed 2's 500k and 1M
checkpoints, to see when the pack habit locks in.

## Addendum, 21 Oct 2026 (after the shop C diagnostic)

Evidence: `logs/shop_panel_run10diag1M.log`, `runs/run10diag1M_shopC_panel/ckpt/*.jsonl`, and two
per-decision passes over both 1M checkpoints on panel seeds (50 and 30 games, greedy, about 2 minutes,
scripts in `/tmp/advisor_s2/`). Amendment 4 is in effect and is not reopened here.

**1. The failure is the board, not the hand play, and shop C cannot fix it.** With C doing the
shopping seed 2 still reaches 4.49 blinds (seed 1: 10.29). The per-game rows say why: under C seed 2
ends 237 of 300 games with exactly one joker (mean 1.08; seed 1: 4.19), although C buys about 3.4
jokers per game for it (0.76 per visit, 4.5 visits). The agent sells them. In 30 greedy games with its
own shop seed 2 sold 40 jokers (seed 1: 5); 11 of those sales were at **blind select**, always holding
2 jokers with under 5 dollars, a phase C does not control. The pack habit from section 1 and this
sell habit are one loop: sell a joker, open a pack. Under C the pack half is gone and the sell half
remains, so the board never grows past one joker and the run caps at Ante 2 to 3.

Hand play per decision is not measurably worse. On 50 panel games at 1M (same games for both):
best-combo rate 59% (seed 1: 52%), chosen play's menu value over the best on offer 0.68 (0.60),
discards while a play already clears 1.7% of discards (0.4%; both near the pre-registered "near zero").
Seed 2 discards more (53% of hand decisions against 37%) and plays a non-clearing hand with discards
left less often (18% against 45%), which is the direction the discard feature was meant to push. The
weak-board hypothesis cannot be excluded by these numbers (strong-board play is never exercised when
the board is sold off), but nothing cheap shows a hand-play deficit. "Shop habit" becomes "board
habit": the agent manages its jokers badly in every phase where it may, and the hand play looks fine.

**2. Seeds 4 and 6, and run11.** No change: seed 4 continues, seed 6 after it, the verdict reads
1, 3, 4, 5, 6. For run11 (run10 plus shop C in training, as run08): C removes the shop half of the
loop but not SellJoker at blind select or during a blind, which stay with the agent. Pre-register
"jokers at episode end" and "SellJoker outside the shop per game" as secondary readouts, and keep
amendment 4's robustness count. If seed 2's loop is a run10-specific risk it will show in seeds 4
and 6 first; write run11 after run10's verdict, not before.

**3. Early warning for seeds 4 and 6 (monitoring only, not a stop rule).** Read at 300k from
`data/training_curves.csv`. Seed 2 at 250k to 350k: `share_OpenBooster` 2.4%, `share_Reroll` 0.8%,
`share_BuyCard` 2.9%, `share_SellJoker` 1.0%; the seven healthy run07-recipe seeds (run10_s1,
run09m_s1-5, run09_s1): OpenBooster 0.6 to 1.8%, Reroll 1.5 to 3.3%, BuyCard 5.1 to 9.1%, SellJoker 0.7
to 1.5%. Lines: OpenBooster above 2%, Reroll under 1%, or BuyCard under 4% at 300k, or blinds under
half of seed 1's at the same step (seed 2 was 1.21 against 2.44). Two of the four together at 300k
predicted seed 2 by 500k (OpenBooster 3.9%, Reroll 0.2%). Report it in the campaign log; the 1M rule
still decides.
