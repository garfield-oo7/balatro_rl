# Ablation A2 (v3.0-short): one-page hypothesis (14 Dec 2026, written before launch)

Track: exploratory (`ADVICE.md` section 7: a one-page hypothesis before launch, the shared `scripts/v3_eval.py`
readout after). The owner asked for a council at every step (`brief.md`). Owner, 14 Dec: "go ahead with A2".

## Question

Ablation A (gamma 0.99, GAE lambda 0.95, legacy reward) won 11.6% of V3_DEV games (347 of 3,000), against v3.0's
8.3% (249 of 3,000). All 3 copies were higher (+2.8, +1.1 and +5.9 points). But A changed two things at once: the
horizon and the reward. The legacy reward differs from v3's in four ways: no pay for skipped blinds, pay again for
blinds replayed after Hieroglyph or Petroglyph, a step cost of -0.02, and +10 for a win instead of +25. Does the
gain come from the shorter horizon alone?

Gamma is the discount: how much a reward k steps ahead counts today (gamma to the power k). At 0.998 a reward 500
steps ahead still counts 37%; at 0.99 it counts 0.7%. GAE lambda sets how far the advantage estimate looks ahead
before it trusts the critic (primer, section on advantage estimation).

## The one change

The recipe is `ABLATION_A2` in `tests/test_v3_trainer.py` (branch `v3-a2`, merged before launch): v3.0's `RECIPE`
with only `--gamma 0.99 --gae-lambda 0.95`, run name `v3_0_short_sK`. The v3 reward stays: +1 per blind slot,
paid when the blind is beaten (a skipped slot is paid when the next blind is beaten), r_win 25, r_step 0, and a
softlock counts as a loss. Seeds 1, 2 and 3 are v3.0's, so each copy trains on the same deal stream as its v3.0
twin. 30M steps with v3.0's 30M learning-rate and entropy schedules, over two nights (`night_plan.md`).

## How it is read

Deals: V3_DEV, 1,000 deals per copy, greedy, arm V3AO1, as for v3.0 and A. Copies are paired by training seed with
v3.0's and with A's. Primary number: pooled wins out of 3,000. The first row from the top that matches is the reading.

| A2 pooled wins (of 3,000) | And | Reading | What v3.1 takes |
|---|---|---|---|
| 318 or more (10.6%) | at least 2 of 3 copies above their v3.0 twin, and no copy collapsed | The shorter horizon carries A's gain | gamma 0.99 / lambda 0.95 with the v3 reward |
| 279 or fewer (9.3%) | at most 1 of 3 copies above its v3.0 twin | The shorter horizon does not reproduce A's gain under the v3 reward: the legacy-reward package (skip pay, replay pay, step cost and win size together), or its interaction with the horizon, carried it | v3.0's horizon; the reward question goes to the owner |
| anything else | | Inconclusive | the owner decides, with the secondary readouts |

A copy **collapses** if it wins fewer than 33 of its 1,000 games (half of v3.0's weakest copy, 65), as in
`ADVICE.md`'s exploratory rule ("none collapses").

**How strong a reading this is.** The rule is directional, not a test. v3.0's copies won 6.5%, 6.6% and 11.8%, A's
9.4%, 12.9% and 12.4%, so the standard error of a 3-copy mean is about 1.5 points and of a difference of two such
means about 2.2-2.5 points; the bands are narrower than that. A's own gain over v3.0 (+3.3 points) is about 1.4
standard errors. A2 against A is reported but carries no rule: a gap under about 3 points between them is not a
reading. Before v3.1 changes its horizon on this result alone, a confirmation run (V3_CONF, 6 copies) is recommended.

The readout reports, per copy and pooled: wins against the v3.0 twin and against the A twin, (A2 - v3.0) / (A -
v3.0), the deal-clustered 95% interval of the pooled differences, and the spread across copies. The band edges come
from the brief's rule (2-3 points above v3.0's 8.3%, within about 1 point of A's 11.6%) and are fixed here, before
launch (first version committed cf6a449d; revised after the step-1 council, before launch).

Secondary readouts, from the evaluator on branch `v3-a2`: mean distinct blinds beaten (each ante 1-8 and slot once; the
old blind count adds Hieroglyph replays), Boss clears per ante, skips per game and the tag taken at each skip, win
rate by number of skips (descriptive: a game that lives longer has more blinds to skip), vouchers redeemed (Hieroglyph and Petroglyph rates: with no replay pay, buying them is a
strategy, not a loophole), training dead ends (softlock losses), and the learning curve at 5, 10, 15, 20, 25 and 30M
on the first 200 V3_DEV deals beside the v3.0 and A curves.

## What else differs from v3.0 (confounds)

- **Gamma also scales the reward normalisation.** `VecNormalize` divides rewards by the spread of returns discounted
  with the same gamma (`train_ppo_baseline.py`, `VecNormalize(..., gamma=args.gamma)`), so at 0.99 the v3 reward's
  +25 win and +1 blinds reach the network at a different scale than at 0.998 (clip 10). The treatment is the shorter
  gamma and lambda with their matching normalisation, as in Ablation A.
- **Code:** current `main` plus `v3-a2`, not e89087c3. It adds the visit-cap crash fix (b4b9e215) and
  softlock-as-loss under the v3 reward (bd5fff26). v3.0 had one training dead end in 30M steps, so the effect should
  be small; A2's dead-end count is reported.
- **Native module:** rebuilt into `.venvs/py-v3a2` from the same source as `main`; its sha256 goes in the launch log.
  The evaluator refuses v3.0's and A's models with it (their observation-code digest differs), so the two engines
  cannot be compared on the same models. The engine change since e89087c3 touches only the two states above.
- **Deal streams:** same seeds give each copy the same ordered stream of training deals as its twins, but episode
  lengths differ between recipes, so the same deal meets a different point of the learning-rate and entropy schedule.
- **Restarts:** A2 stops at 07:40 SGT at an update boundary and resumes at 23:00 (one planned restart per copy);
  v3.0 restarted twice, A three times early on. A resume restores the training state from the bundle but does not
  replay exactly (`day1_dead_end.md`: replays drift after about 0.25M steps).
- **Evaluator:** new fields only. The step-2 council re-summarised the 6,000 saved v3.0 and A games with the new
  evaluator (every earlier number identical) and played 20 real games through both versions (identical trajectories;
  every recorded tag and voucher matched the engine's own history).
