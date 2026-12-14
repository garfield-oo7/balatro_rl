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
v3.0's. Primary number: pooled win rate. The first row from the top that matches is the reading. A difference under about 3 points is not a reading on its own: v3.0's
copies ranged from 6.5% to 11.8%.

| A2 pooled win rate | Copies above their v3.0 twin | Reading | What v3.1 takes |
|---|---|---|---|
| 12.6% or more | at least 2 of 3 | The horizon alone beats A: the legacy package costs wins | gamma 0.99 / lambda 0.95 with the v3 reward |
| 10.6% or more | at least 2 of 3 | The shorter horizon carries A's gain | gamma 0.99 / lambda 0.95 with the v3 reward |
| 9.3% or less | any | The legacy-reward package carried A's gain (skip pay, replay pay, step cost and win size together; A2 does not separate them) | v3.0's horizon; the reward question goes to the owner |
| anything else (9.4% to 10.5%, or 10.6% or more with fewer than 2 of 3 copies above) | | Inconclusive: the horizon gives part of the gain, or none | the owner decides, with the secondary readouts |

The band edges come from the brief's rule (2-3 points above v3.0's 8.3%, within about 1 point of A's 11.6%) and
are fixed here, before launch.

Secondary readouts, from the evaluator on branch `v3-a2`: mean distinct blinds beaten (each ante and slot once; the
old blind count adds Hieroglyph replays), Boss clears per ante, skips per game and the tag taken at each skip, win
rate by number of skips, vouchers redeemed (Hieroglyph and Petroglyph rates: with no replay pay, buying them is a
strategy, not a loophole), training dead ends (softlock losses), and the learning curve at 5, 10, 15, 20, 25 and 30M
on the first 200 V3_DEV deals beside the v3.0 and A curves.

## What else differs from v3.0 (confounds)

- **Code:** current `main` plus `v3-a2`, not e89087c3. It adds the visit-cap crash fix (b4b9e215) and
  softlock-as-loss under the v3 reward (bd5fff26). v3.0 had one training dead end in 30M steps, so the effect should
  be small; A2's dead-end count is reported.
- **Native module:** rebuilt into `.venvs/py-v3a2` from the same source as `main`; its sha256 goes in the launch log.
- **Two nights:** each copy stops at 07:40 SGT at an update boundary and resumes from that bundle at 23:00. Resume
  restores the training state from the bundle, but does not replay exactly (`day1_dead_end.md`: replays
  drift after about 0.25M steps). v3.0 was also resumed after night 1.
- **Evaluator:** new fields only. Check: the A2 job copy's evaluator re-evaluates v3.0's three finals on the first
  200 V3_DEV deals and must reproduce the 13 Dec curve point exactly (night-2 job list).
