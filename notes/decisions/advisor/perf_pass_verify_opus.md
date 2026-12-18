# Performance pass: independent verification (Opus 5.5, 18 Dec 2026)

Read-only verification of Package A (committed on `perf-pass`, `f1009eb2..2c1b9b97`) and Package B (the scratch
prototype `bench_pkgB.py` and `notes/decisions/v3/perf_pass/design.md` section 4). I ran the checks in the tables
myself with `.venvs/py-j130`, on at most 2 cores, on AC power. The "Code review notes" come from reading the code.
The scripts and outputs are in
`/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-perf-pass-02478f9caa3e1154/9dc67d26-7662-4193-88f3-f89165803d21/scratchpad/`
(`diag/`, `d4/`, `ev_base/`, `ev_head/`, `ev_head4/`). They are not committed, and a reboot can clear that folder.

## Verdict

- **Package A: verified. Keep it.** HEAD trains to the same weights, deal log and logged statistics as the base
  commit `f1009eb2`, including at the recipe's 2 torch threads with the new thread cap. Evaluation outputs are
  byte-identical. No blocker. Two small caveats are listed below.
- **Package B: the maths is exact and the 1.26e-4 is harmless, but the prototype is not ready to ship.** It needs
  the six fixes listed below. **Recommendation: Option (b) for the next launch.** Under the step-0 rule below,
  choosing (b) now means the whole No-AO baseline (night 1 and the resumed night 2) runs without B.

## Package A

### What I ran

| Check | Result |
|---|---|
| 16,384-step seeded training (NO_AO shape, seed 1, torch 1 thread, native 1 thread): base tree (`git archive f1009eb2`) vs HEAD | weights sha `9db6b66a4f4cfd84` on both; deals sha `d36522d1a72ea5d1` on both; all 10 `train/*` logger values identical |
| Same run at HEAD with `VECLIB_MAXIMUM_THREADS=2` instead of 1 | identical weights and logs |
| HEAD at torch 2 threads with `VECLIB_MAXIMUM_THREADS=1` (what `main()` now sets), compared key by key with the parent's `base_det_16k.pt` (written 11:27, before any commit; torch 2 threads, no cap) | all tensors equal; both hash to `12480d81ed1822d9`, the value in `design.md`. The thread-cap commits do not change training numbers. |
| `main()` import order, clean process with the NO_AO arguments | torch is not imported after `import train_ppo_baseline`, nor after `build_parser` and `check_args`. The cap is set before torch loads, so it takes effect. |
| `MaskableDictRolloutBuffer` vs `V3RolloutBuffer`, same adds of real v3 observations, 3 rollouts across `reset()`, 3 `get()` calls each (PPO epochs) | 0 differences in every sample field after `preprocess_obs`, in masks and in `explained_variance`. This includes rollout 2, where I forced a nonzero menu value past slot 436 at step 10 and a non-integer `shop_refs` at step 20. The fallback kept the earlier rows. |
| `v3_eval.py` on 40 `V3_SMOKE` deals with the A2 driver copy used by the parent: base (1 worker) vs HEAD (1 worker), and vs HEAD (2 workers × 4 chunks) | `results.json`, `summary.json`, `v3_eval.json` identical (timing fields stripped). All 40 checkpoint lines are identical in both comparisons; for the chunked run, the 4 part files were pooled and sorted before comparing. |
| Old helpers (`event`, `count_action`, `item` on `ShopSnapshot.raw`) vs new dict helpers, for every legal action at every decision of 24 games (A2 greedy with 0, 10 and 30% random actions; up to ante 8) | 0 mismatches in 6,449 event and 6,628 count comparisons, covering every shop action type (BuyCard, BuyAndUse, OpenBooster, PickPackCard, SkipPack, Reroll, RedeemVoucher, SellJoker, SellConsumable, UseConsumable, CashOut, NextRound); 744 hand-length checks (`v3[V3_HAND]` vs `areas.hand`); 1,908 `last_score` checks (memoised snapshot vs `FaceGame.view`); 3,560 MechanicsWrapper area checks |
| Targeted pytest (11 files: trainer, policy refs, slot heads, v31, v3_play, crash capture, v3_eval, slot gate, machine, AO rule) | HEAD 313 passed, 2 failed. The base tree fails the same 2 (`test_v3_slot_gate` serpent tests). They pass when that file runs alone: another test changes jackdaw's global action size first. These failures are pre-existing. |
| `public_view.digest()` | `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` |
| `native_eval.code_pins()` | unchanged (`native_eval.py` `bfd5239a…`, `joker_order_check.py` `6ccb82b5…`). No file under `native/` and none of the 12 `V2_SOURCES` is in the diff. |

### Astra's eight design blockers

Seven are resolved in Package A's code. Blocker 7 concerns Package B only and is still open (see "Required fixes").

1. and 2. `scored_menu.py` is untouched, so the menu bias stays full width.
3. `_predict` is unchanged, so greedy play still goes through SB3's `MaskableCategorical`.
4. Row caching is on only inside `forward` and `evaluate_actions`, in a `try/finally`. `_bias_inputs` clears it, and a
   standalone `extract_features` leaves nothing behind.
5. `preprocess_obs` still runs exactly once.
6. `layout_tables()` still returns two values.
8. Small arrays are flattened in environment order, so `explained_variance` matches. The checks above confirm it.

### Code review notes

- **The `pooled_max` gather drops the implicit zero when 5 cards are selected.** It is identical only because card
  features are never negative. The observation space allows `-inf`, but no encoder produced a negative value in my
  checks: across random and A2 play the minimum was 0.0. The gradient never reaches `hand_card`, which is input
  data, so a different tie-break in `max` cannot change any weight.
- **`FastVecNormalize` returns the observation object without copying it.** This is safe:
  - `NativeVecEnv` allocates fresh arrays on every call (`native_vec_env.py` docstring).
  - The only in-place write downstream is `late_starts.py:217`. It fills the current step's observation before
    VecNormalize sees it.
  - The resume bundle stores VecNormalize's fields, not the object, so the class change does not affect old bundles.
- **`crash_capture` on the native route** now identifies candidates by `(episode_count, step_count)` instead of
  state hash. This is the same rule the training route already used. Both counters are plain ints on the Rust
  object, so the comparison is real.
- **No scripted play.** Nothing in Package A changes which action is chosen. It changes only memory layout, caching
  and evaluation bookkeeping.

### Caveats (not blockers)

1. **New model zips need `v3_buffer.py` to load.** SB3 saves `rollout_buffer_class` into the zip. I saved a model
   built with `V3RolloutBuffer` and loaded it on the base tree: the load failed with
   `ModuleNotFoundError: No module named 'v3_buffer'`. Any checkout older than this branch therefore cannot load
   models trained after it. That includes `main` before the merge and job copies of older commits. Optional fix,
   about two lines: set `model.rollout_buffer_class = None` after the model is built, so zips record the default.
   `--resume` already passes `V3RolloutBuffer` explicitly.
2. **`train_ppo_baseline.py` sets `VECLIB_MAXIMUM_THREADS=1` whenever `--torch-threads` is given**, whatever its
   value. Results are identical with the cap unset (the parent's base file), at 1 and at 2. `V3RolloutBuffer.add()`
   also leaves stale masks if it is ever called without masks. MaskablePPO always passes them here.

## Package B

### Is the algebra exact?

Yes.

| Check | Result |
|---|---|
| The prototype's `DensePreProjSlotHead` (its own code, with only its lookup tables cast up) in float64 vs autograd through the original dense slot head, all 36 layouts, face-down cards, nonzero menu, nonzero `w2`, real masked log-prob upstream gradient | forward 6.7e-16 relative; gradients of `latent`, `b1`, `w2`, `b2` ≤ 1.3e-15 relative; every slice of `w1` (`w_sum`, `w_max`, `w_sel`, `w_kept`, `w_lay`, `w_menu`, `w_lat`) ≤ 8e-15 relative |
| Same Function on 760 real rollout decisions, float64 | ≤ 6e-14 relative: float64 summation noise over about 330,000 terms |
| `torch.autograd.gradcheck` (float64, 4 decisions) | passes |
| Whole `train()` from one saved state, float64: SB3's `MaskablePPO.train` vs the prototype's `V3MaskablePPO.train` (microbatch 128 inside batch 512), with and without B1 | parameters after 4 Adam steps differ by ≤ 2.2e-16; logged losses by ≤ 6.5e-18. Advantage normalisation over the full minibatch, the 1/batch loss scale, the KL and logging reductions, and the clip and step cadence all match SB3. |
| Float32, same comparison | first-step gradients differ by ≤ 2.2e-8 absolute, parameters by ≤ 3e-8. The relative values above 1 are on `slot_head.2.bias` and `shop_out.bias`, whose gradients are about 1e-11 because each adds one constant to every candidate logit. Both are noise over noise. |
| B1+B2 run twice | bit-identical. B is deterministic for a given seed. |
| Zip compatibility | A B zip loads with plain `MaskablePPO.load` and `predict` runs; the extra `microbatch_size` key is ignored. A Package A zip loaded with `V3MaskablePPO.load` gets `microbatch_size = 512` by default, which silently switches the update arithmetic (fix 1 below). |

The backward pass is correct. It uses `w_kept` twice (`g_dec^T oh_sum - gw_sel`), applies `valid_mask` to the
upstream gradient, uses `tanh' = 1 - h^2` in place on a fresh tensor, and returns `None` for the inputs that carry
no gradient (`hc`, `lay_i`, `in_hand`, `menu`).

One side finding: the original dense path casts card features to float32 even in a float64 model. My first float64
reference therefore showed float32-size gaps until I made it dtype-following.

### The 1.26e-4

**Short answer:** this difference is larger than ordinary float32 rounding, so `design.md`'s 1e-7 to 1e-5 bound
(section 2, item 4) is wrong. It is still harmless: Package A on its own shows the same jump after a one-unit nudge
to its starting weights.

I reproduced it exactly: B1+B2 with microbatch 512 at 2 torch threads differs from Package A by 1.258e-4, in
`action_net.weight`. It is not caused by B:

- With microbatch 256, or at 1 torch thread, B1+B2 differs from A by only 1.2e-7.
- **Package A with no B at all, but with every weight nudged by a random ±1 float32 rounding unit after
  initialisation (seed 2), gives the same 1.2580e-4, in the same tensor, with the same runner-up tensors.** Seeds 1
  and 3 and a uniform +1 nudge give 3.6e-7 to 4.8e-7.

So this training run has a jump point: some step where a change the size of one rounding unit flips a discrete
outcome. I did not isolate the mechanism; a sample crossing PPO's clip boundary is one candidate. B's rounding sets
it off in one configuration, and so does a plain one-unit nudge of Package A. Apart from such jumps, B's rounding
differences are about the size of a one-unit weight perturbation. The deal log is still identical at 16k steps. In
the parent's earlier runs the deal logs had split by 49k steps. Over a long run, an A run and an A+B run with the
same seed are two different but equally valid training runs, not the same run with tiny rounding.

### Speed and memory

These are my own short checks, not the parent's numbers. I did not re-measure the 3-copy and 6-copy figures.

- 32,768 steps, torch 2 threads, native 1 thread, interleaved A, B, A, B:
  - A: 849 and 815 steps/s, peak RSS 4.45 and 4.40 GB.
  - A+B (microbatch 512): 938 and 932 steps/s, peak RSS 1.35 GB.
  - Result: about +12% speed and −70% peak memory per copy.
- **The recipe's real gain is probably larger than +12%.** It uses 3 native threads, so environment stepping takes
  a smaller share and `train()`, which B speeds up, a larger one. I could not measure that within 2 cores. The
  parent's recipe-configuration numbers are the ones to quote.
- Microbenchmark of the slot head at B=1,620 decisions, 2 threads: B1 forward and backward took 147 ms; the
  original dense path took 209 to 275 ms. I did not reproduce the design's 402 → 83 ms (4.8×).

### Required fixes before B ships

1. **Resume (Astra blocker 7, still open).**
   - `train_ppo_baseline.py` must build `V3MaskablePPO` on a fresh start and load it with `V3MaskablePPO.load` on
     resume. Today `load_for_resume` calls `MaskablePPO.load`, which would silently drop microbatching.
   - Record the update mode, so that a pre-B run is never resumed under B or the reverse. I confirmed above that
     `V3MaskablePPO.load` on a Package A zip quietly defaults to microbatch 512.
   - Add a resume round-trip test with a minibatch that is actually split. The current test's batch of 64 never
     splits.
2. **Gate B1 on more than `self.training`.** A freshly loaded policy has `training=True`. I checked this on the A2
   driver zip. `agreement_readout.py:88` calls `get_distribution` without switching to eval mode, so it would score
   through B1. Gate on `th.is_grad_enabled()` as well, or on a flag that only `V3MaskablePPO.train` sets. Then every
   evaluation path stays on the exact dense code.
3. **Fix the menu fallback.** `fast_train_slot_term` calls `self._bias_inputs(obs)` when `menu` is None. On
   `V3Policy` that re-stashes the observation and clears the shop-row cache. Call
   `ScoredMenuPolicy._bias_inputs(self, obs)`, as the original `slot_term` does.
4. **Assert the buffer type.** `V3MaskablePPO.train` reads the buffer's internals (`_get_samples`, swapping only the
   small arrays). With any buffer other than `V3RolloutBuffer` it would index unswapped arrays. Assert the type.
5. **Make it real code.** Turn the monkeypatch into code in `slot_head.py` and `v3_buffer.py`. Add a float64 unit
   test like the one above (dense vs B1, all 36 layouts), then a fresh blockers-only review.
6. **Update the design note.**
   - `design.md` describes a valid-only gather; the prototype is dense. State which one ships.
   - The microbatch size: the prototype defaults to 512, and the kickoff mentions 256. State which one ships.
   - Correct the 1e-7 to 1e-5 bound.

## Recommendation: Option (b) for the next launch; B as a follow-up

In plain language: Package B computes the same thing in a different order. The maths is exact, and the only
difference is how float32 rounds. That rounding changes the run about as much as nudging every starting weight by
one rounding unit, so a B run is as trustworthy as an A run. B is not unsafe.

I still recommend keeping **Package A only (Option b)** for the next launch:

- **B is a scratch monkeypatch.** It has no resume support, no tests and no review, and it has the known problems
  listed above. Landing it properly means code, tests and a review round before the launch.
- **B changes numbers, so by the owner's rule it needs the owner's explicit yes.** If the owner says yes, the safe
  path is: fix items 1 to 6, review, then use B only from step 0 of a fresh run. Never switch a running or resumed
  run to it.
- **The current plan does not need B's memory saving.** `night_plan.md` and `env.sh` run 3 copies at 2 torch + 3
  native threads each, which is all 15 cores. With Package A alone each copy peaks at about 4.4 to 5.4 GB, so 13 to
  16 GB in total, inside 24 GB. A plan with more than 3 copies at once would need B: 6 copies under A alone come to
  about 26 to 32 GB, more than the Mac has.

The cost of choosing (b) is time: the No-AO baseline runs about 12% slower, probably more at the recipe's
configuration, for both nights. The plan expects about 21.5M of the 30M steps per copy on night 1 and the rest on
night 2. B would shorten night 2. It would remove night 2 only if it were about 40% faster at the recipe
configuration (30M ÷ 21.5M ≈ 1.4), which my numbers do not show.

Choose Option (a) if the owner wants that speed, or more than 3 copies at once, and accepts waiting for fixes 1 to 6
and their review before the next launch.
