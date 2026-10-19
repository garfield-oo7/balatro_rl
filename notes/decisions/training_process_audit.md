# Audit: the training process itself. What is wrong, what is weak, what is fine

19 Oct 2026, on the Linux box, against the code at `b9bb401` and the recorded runs 01–08. This is about
method, not speed (speed: `linux_dev_box_audit.md`). Each item says whether it is a defect, a design
limit, or a process gap, what the evidence is, and what would address it. Nothing here changes a
recorded number. Checks run for this note: `logs/audit_linux_2026-10-19/speed/method_checks.py`
(run07_s1 greedy, 60 panel seeds).

## Defects (things that are incorrect, even if small)

1. **The action index still drifts when the table overflows 500.** Wrapper note 5 fixed jackdaw's
   200-combo dropout, but jackdaw also caps the whole table at `MAX_ACTIONS = 500` and randomly
   subsamples past it. With the full 218-combo table, a hand-play state where the agent also holds a
   card-targeting consumable (a tarot needing 1–3 cards adds up to 92 more actions) exceeds 500, and
   so do some blind-select states. Measured: 11 of 4,675 steps (0.24%) in run07_s1's panel play,
   tables up to 558. On those steps the slot an index points at is random again. The honest menu
   stays aligned (it is computed from the table), so the scored-menu bias still picks a sane play,
   but discards and consumable use at those steps are noise to the policy. Addressing it means a
   larger `Discrete` action space (a recipe change, every model retrained) or masking consumable
   card targets out of hand-play states (a behaviour change). Candidate for the next recipe, not a
   patch to existing runs.
2. **Terminal handling is inconsistent across the three ways an episode ends.** A game-over gets −1
   (or +10 on a win); a step-cap truncation at 600 steps also gets −1 *and* SB3 bootstraps the value
   of the last observation because the VecEnv marks it `TimeLimit.truncated`, so the agent is told
   both "you lost" and "the episode continues worth V(s)"; a dead end gets no penalty and the same
   bootstrap. In practice the cap is never approached (run07 panel games: mean 78 steps, longest 141;
   run08 with shop C: mean 87) and dead ends were 0–4 per run, so there is no measured effect. If the
   cap ever matters, the truncation reward should be 0, not `r_loss`. Added this audit: the training
   callback now logs `balatro/truncations`, which was never counted.
3. **run08 charged the agent for steps it did not take.** The scripted shop's steps carried their
   −0.02 each into the agent's transition (about 31 per game, measured in the run08 plan). The agent
   cannot shorten the shop, so this is return noise plus a small bias against reaching shops. If a
   shop-in-loop recipe returns, scripted steps should cost 0.
4. **A resumed run is not the run it continues.** `--resume` restores the model and optimizer but not
   the env: jackdaw's episode counter restarts, so the first episode seeds are replayed, and the
   RNG stream differs from an uninterrupted run. run03, and the 5M continuations of run04 and run05,
   are such runs; each entry says so. Fix when it matters: save the per-worker episode counters in
   the manifest at each checkpoint and offset them on resume.
5. **The manifest existed only for `--shop` runs**, so for runs 01–07 the device, thread count,
   VecEnv kind and torch version are known only from logs and decision rows. Thread count and VecEnv
   kind change floating-point reduction order and so the trajectory, which is why "run08 has run07's
   initialisation and first episodes" holds for the weights and not step for step (run07: default
   threads, `DummyVecEnv`; run08: one thread, `SubprocVecEnv`). Fixed this audit: every run writes
   `manifest.json` with flags, both commits, device, threads, VecEnv, the enumeration cache flag, and
   the torch, Python and platform versions.

## Design limits (not wrong, but the likely reason results plateau)

6. **The network is small for the input and has no per-slot route to the action head.** The policy
   flattens the Dict observation to 2,175 numbers, passes them through a Tanh MLP of 64 and 64 units,
   and reads 500 logits off 64 units (319k parameters, SB3 defaults). The learned menu weights of
   run07_s1 are 6.3 (low bound), 6.2 (high bound) and 0.1 (hidden share): the policy's hand play is
   almost entirely the scored-menu bias, because the MLP has no path from "the features of slot k" to
   "logit k" (the scored-menu docstring says why). Discards, consumables and the shop have no such
   bias and must be learned through the 64-unit bottleneck. The structural fix is an action head that
   scores each slot from that slot's own features (a per-slot MLP or pointer head); the cheap test is
   width (256 or 512) and ReLU. Neither has been tried.
7. **Hyperparameters were never tuned.** lr 3e-4 constant, entropy 0.01 constant, clip 0.2, 10 epochs,
   gamma 0.99, all SB3 defaults, through eight recipes. The diagnostics are healthy (approx_kl
   0.006–0.009, clip fraction 0.05–0.09, explained variance 0.67–0.78, entropy about 1 nat at 5M), so
   nothing is broken, but the plateau after about 2M steps in every 5M run was never probed with a
   learning-rate or entropy schedule. At about an hour per 5M run now, a sweep is affordable.
8. **The discount horizon is shorter than the economy.** Gamma 0.99 weights a reward 100 steps
   later at 0.37 and 300 steps later at 0.05; a joker or interest decision pays off over the next
   antes, 50–300 steps later, while the +1 per blind arrives within a few steps. Under this reward
   the shop is nearly invisible to the gradient, which is the survey's "PPO hoards cash" result and
   consistent with run07's own shop being worth about 4 blinds less than the scripted one. Candidates:
   gamma 0.995–0.999 with reward scaling, or returns computed per ante. This is an experiment with its
   own pre-registration, not a fix.
9. **Every training run sees the same deals.** jackdaw seeds worker i's k-th episode `TRAIN{i}_{k}`
   regardless of `--seed` (only the first episode per worker differs). The across-seed spread the
   project reports is initialisation-and-sampling variance on a fixed deal stream, so it understates
   the variance a new deal stream would show, and any oddity in those 500k episodes is shared by every
   recipe. The panel is disjoint (`EVAL`, seeds 100000+), so nothing leaks. For the next recipe, put
   the training seed in the prefix (`TRAIN{seed}_{i}`) and say so, since it breaks step-for-step
   comparisons with earlier runs.
10. **The step cap counts scripted steps.** With a shop in the loop, 600 env steps is about 300 agent
    decisions. Not reached yet (longest recorded games about 300 steps), but a winning run with long
    shops would be cut and scored as a loss. Make the cap count agent steps if a shop recipe returns.

## Process gaps (the way runs are made and read)

11. **No model-selection leakage, good.** `final.zip` at 5M is always the evaluated model; checkpoints
    are read only for pre-registered comparisons. Keep it that way.
12. **Three training seeds per recipe is thin for null results.** The paired per-panel-seed CI is the
    right tool and is used; the "no measured difference" verdicts of entries 19, 26 and 27 are each
    read on three paired differences. A fourth and fifth seed cost about an hour each now.
13. **Greedy play is the primary metric for a policy trained to sample.** Both are reported, and the
    choice is consistent across every row, so comparisons hold; but greedy can hide a policy whose
    sampled play is better or worse, and sampled play on the panel is what the real game would see.
    Report both as primary from the next recipe on, with the verdict rule naming which one gates.
14. **Diagnostics missing from training logs** (present only at evaluation): per-phase action shares,
    skip and sell rates (added for run08 only), and until this audit, truncations. The stall and
    loophole stop rules therefore rely on the panel, which comes after 5M steps. Cheap to add to the
    callback for every recipe.
15. **The dead-end guard is lenient by construction** (no loss penalty, value bootstrap): 0–4 events
    per 5M-step run, documented in entry 12, acceptable; keep counting it.

## What is sound

- Reward and masks: idle actions masked, stall strictly worse than losing, blinds counted from the
  game state, wins ended at Ante 8 (notes 1–3, 7). The Cerulean Bell mask (note 6) and the full combo
  table (note 5) each came with a regression test.
- Evaluation: a fixed panel disjoint from training, paired differences with 95% CIs, pre-registration
  before each launch, score checks that catch an observation writing into the live game (entry 19).
- Time-limit handling in SB3: `TimeLimit.truncated` and `terminal_observation` are set by both VecEnv
  kinds and used by MaskablePPO (checked in the installed 2.9.0).
- Checkpointing and resume carry the optimizer state; the scored-menu head survives save and load
  (test).

## Order of attack, if the owner wants one

Items 6 and 8 are the two that plausibly move blinds per run; 9 and 1 should ride along in the same
next recipe because each changes comparability with the old runs and it is cheaper to break that once.
Items 2, 3, 10 and 14 are small code changes to make before that recipe's pre-registration. Items 7,
12 and 13 are habits for every run from now on.
