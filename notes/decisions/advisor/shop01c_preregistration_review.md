# shop01c pre-registration: independent review (fresh Fable advisor, 7 Nov 2026)

**Verdict: FREEZE AFTER 2 CHANGES.** The rule, the derived models, the primary verdict rule and gate G2c hold. Two
secondary readouts do not measure what the draft says they measure: the 2x2 "price of a false sell" solve is too
ill-conditioned to read at this panel size, and the learning-curve threshold sits inside epoch-to-epoch noise. Both
are fixable in the draft and in `logs/shop01c_readouts.py` before the unit launches. Nothing found touches the
primary. Both changes are mechanical (a readout definition, one lane flag, two script sections): apply them, then
freeze (sha256 and commit in the log row, as for shop01b); no second review unless the slope statistic's definition
departs from the one given below.

Reviewed at commit 8ee211c, read-only. Scratch under `/tmp/shop01c_review/` (none kept). Diagnostics run: the
conditioning of the 2x2 solve from `logs/shop01c/facts_rule_scope.log`; `DRY=1 scripts/shop01c_lanes.sh`; 10 of the
13 `tests/test_shop01c.py` tests on 2 threads (the panel-path and train-frac tests were not re-run; the suite log
shows them passing); a reload of the two early-derived zips. No panel seed was played.

## Required changes

### 1. Readout 4 (price of a false sell): replace the 2x2 solve with a per-arm slope, and stop promising a price

**What is wrong.** The solve inverts, per seed, a matrix of the rules' extra true and false sells per held-out game
(`shop01c_facts.md` section 2). Those two columns are nearly collinear: from `facts_rule_scope.log`,

| seed | matrix [[dt_mass, df_mass], [dt_ln3, df_ln3]] | det | condition number | inverse entries |
|---|---|---|---|---|
| s1 | [[0.109, 0.094], [0.220, 0.283]] | 0.0102 | 14.6 | 10 to 28 |
| s2 | [[0.099, 0.106], [0.203, 0.305]] | 0.0087 | 17.8 | 11 to 35 |
| s3 | [[0.096, 0.075], [0.205, 0.190]] | 0.0029 | 32.4 | 26 to 72 |

The right-hand side is each arm's mean blinds difference, whose 95% CI half-width the draft itself puts at 0.12-0.15
per seed. A 0.13 error on each arm propagates, for same-sign errors, to 2.4 / 3.0 / 5.2 blinds on t and 1.4 / 1.6 /
5.0 on f (s1 / s2 / s3); for opposite-sign errors, to 4.8 / 6.2 / 12.0 on t and 4.2 / 4.5 / 13.7 on f. The draft's own prediction (t about +1, f between -1 and 0) produces a
right-hand side of only 0.05-0.11 per arm, inside the CI. So the solve returns a number of either sign whatever the
truth; "low confidence" undersells it. The 2x2 cannot give the price of a false sell at 300 seeds.

**Change, in the draft.** Replace readout 4 with a one-dimensional slope per arm and per seed: the arm's mean blinds
difference over shop01b (the primary rows) divided by its extra own-shop sells per game (arm A events, arm minus
shop01b_sK's arm A), with the CI of the numerator carried through. This is "blinds per extra sell", a measured quantity.
Keep the 2x2 as an appendix line only if it prints the interval obtained by solving at rhs +/- CI, so the reader sees
the width. Reword "How it moves the win rate" (line 21-23) and the Schedule's "with the false-sell price ... in hand"
(line 121-122): this run bounds the value of extra sells per arm; it does not measure a false sell's price. The
reading for class weighting and the composite swap action then becomes "worth building if blinds per extra sell is
above about 0 with the CI", stated now.

**Change, in the code.** `logs/shop01c_readouts.py` section 4 (lines 91-110) computes the solve; make it print the
slope per arm with its CI, and the solve interval as the appendix.

### 2. Readout 6 (learning curve): match the number of updates and use an epoch-averaged statistic

**What is wrong.** Two problems. (a) The reading "lower by more than about 0.02 on BuyCard" is a one-epoch
comparison. shop01b_s1's own log (`runs/shop01b_s1/bc_log.json`, `epochs[*].heldout.by_type.BuyCard.accuracy`) shows
held-out BuyCard at 0.843-0.878 over the last ten epochs and 0.82-0.89 over the run, on the same held-out games,
while the binomial standard error at n = 2,684 is about 0.007. The swing is the model moving between epochs, not test
noise; the validation-NLL epoch choice lands anywhere in it. A 0.02 difference between two single epochs is therefore
not evidence either way. (b) `--train-frac 0.5` at `--epochs 60` halves the optimizer updates. The full run's chosen
epochs were 57 and 59 of 60 (s1, s2), so the full run was still improving at its end; a half-data run with half the
updates confounds "less data" with "less training".

**Change, in the draft and the lane.** Run the half-data BC with `--epochs 120` (same number of updates; `train_bc.py`
has no learning-rate schedule, so nothing else moves; cost about 22 min, update the Cost section). Define the statistic
as the mean held-out BuyCard agreement over the last 20 epochs, for both the half-data run and shop01b_s1 (whose
per-epoch held-out numbers are already in its `bc_log.json`), and set the threshold from that mean's spread (the
last-20-epoch mean of shop01b_s1 is the anchor; a drop of more than about 0.015 on the epoch-averaged number is a
signal, but state the figure you choose and why). Say that one half-data draw cannot separate data from training
noise and that the result is a question for the owner's round 2, not a decision.

**Change, in the code.** `logs/shop01c_readouts.py` section 5 (lines 112-128) reads `final_heldout` only; read `epochs`
and print the last-20 mean for both runs beside the chosen-epoch numbers. `scripts/shop01c_lanes.sh` line 63: `--epochs
120`.

## Optional suggestions (not blocking)

1. **Cap torch threads in the lane.** Torch defaults to 8 threads here and neither `reevaluate.py` nor
   `scripted_shop.py` sets it, so the `plain` and `panel` steps run 5 workers x 8 threads on 8 physical cores while the
   Spectral thread holds one. shop01b ran 6 workers the same way and finished, so this is not a blocker; `export
   OMP_NUM_THREADS=1` at the top of `shop01c_lanes.sh` would make the 5-worker budget mean five cores (train_bc and the
   smoke set threads explicitly and are unaffected). If added, the Cost section's timings were measured without it.
2. **Compute all six G2c gates before stopping.** `gate()` exits on the first fire, so a fire on shop01c3_s2 stops the
   unit before the mass arm's primary is computed and before the other five gates report. Run all six, then stop if
   any fired; the fired-gate file logic stays.
3. **State ln 3's detectability separately.** The 10-20 % changed-games figure fits the mass arm (offline about 0.2
   changed decisions per game); the tooling check shows ln 3 changing 8 of 20 games, so its per-seed sd and CI will be
   wider. One sentence.
4. **Close the peek with a determinism check.** The final arm A panel's rows for seeds 100000-100019 must equal
   `logs/shop01c/tooling_check/shop01c3_s1_20seeds.json` (and 100000-100007 the shop01c_s1 file). Free, and it turns
   the disclosed peek into a check. Nothing else needs to change for the peek: the rules were fixed before it, the
   prediction ranges are the design source's, and 20 of 300 seeds with net +2 blinds carries no usable information.
5. **A time cap.** Protocol step 2 asks for stop rules; the draft has gates and a 2 h heartbeat but no cap on a 40-min
   unit. "If the unit exceeds 90 min, stop it and diagnose" is enough.
6. **Primary CI.** With about 80 % of paired differences exactly 0, the normal CI rests on 30-60 non-zero values per
   seed. The better/worse/same counts the script prints are the right companion; consider adding a sign test or a
   bootstrap CI as a readout, not as the verdict.
7. **The `--chunks 5` jobs.** 6 agents x 5 chunks = 30 jobs on 5 workers; fine, but the `--out` checkpoint files are
   the only resume point for the panel step; a crash loses at most one chunk per worker.

## What was checked and holds

- **Rule implementation.** `ShopHeadPolicy._predict` (`scripts/shop_head.py:143-163`) computes `dist` and `actions`
  exactly as sb3-contrib's `MaskableActorCriticPolicy._predict` (`get_distribution(...).get_actions(deterministic)`),
  then returns them unchanged when `sell_rule is None`, `deterministic` is False, or `action_masks` is None. Neither
  `SlotHeadPolicy` nor `ShopHeadPolicy` overrides `_predict` elsewhere, and `forward`, `evaluate_actions` and
  `shop_logits` are untouched, so PPO rollouts and BC never see the rule. The scope (shop one-hot, `entity_counts[joker]
  >= 5`, a legal SellJoker row) and both rules match `diag3.py` and `facts_rule_scope.py`: mass compares the summed
  masked SellJoker probability with the best non-sell probability; ln 3 adds ln 3 to the masked SellJoker logits before
  argmax. The one definitional difference (the facts scripts use unmasked head logits and all SellJoker rows; `_predict`
  uses the masked distribution and legal rows) does not change any held-out count: the panel-path test reproduces
  255 / 129 and 321 / 242 exactly (suite log). `sell_rule_changed` is a Python counter, not a parameter, and is not
  saved.
- **A rule never removes a sell or changes the joker sold.** If argmax is already a SellJoker row, the summed SellJoker
  mass is at least that row's probability, which already beats every other row, so mass fires and picks the same row;
  ln 3 raises every SellJoker logit equally and cannot lift a non-sell row above a sell argmax. This is what makes G2c's
  "the first differing event is the agent's SellJoker" exact rather than approximate.
- **Derived models.** `runs/shop01c_s1` and `runs/shop01c3_s1` reload with `policy_kwargs {'offers': True,
  'sell_rule': ...}`, `num_timesteps 0`; `derived.json` source sha256 a42276da... equals `sha256sum
  runs/shop01b_s1/final.zip`. The derive script refuses an existing destination and deletes its output if the reload
  differs.
- **Primary.** `logs/shop01c_primary.py` pairs `{arm}_sK` with `shop01b_sK` greedy rows per panel seed, asserts the same
  300 seeds, and applies the stated HELPS / HURTS / NO MEASURED READING rule; shop01b_sK greedy rows exist (300 each) in
  `data/jackdaw_42404f6/per_seed.csv`. Predictions are stated before the run and are the design source's ranges.
- **G2c.** Can fire on a real leak: a game with `sell_rule_changed 0` whose row moved, a changed game whose first
  differing shop event is not the agent's SellJoker, a missing or unpaired seed, and (because `g.get("sell_rule_changed",
  0)`) any changed game if the counter were not written. A hand-play leak before the first rule sell is very unlikely
  to pass: the shop-event prefix (dollars included) would differ before the SellJoker, unless both games' first shop
  events are SellJokers and the rule also fires later in that game. A leak after a legitimate rule sell is unobservable
  in that game by construction. Unchanged games (most of them) carry the real check: any leak there moves the row and
  fires. Replacing G2 is justified: arm
  C never lets the model act in shop phases (`scripted_shop.py:487-503`), so G2 is blind to the rule and costs an arm C
  panel. The unit tests cover rule-off identity on recorded non-shop observations (fixture) and on shop states outside
  scope (`test_shop01c.py`).
- **Smoke.** `--discard-menu` sets `honest_menu` in the trainer (`train_ppo_baseline.py:291`), so the env matches
  shop01b's spaces (the campaign log's tiny check confirms the load); `--shop none` leaves the shop phases to the model,
  `ShopActionsWrapper` is added last as in `evaluate.make_env`; n_steps 512 x 4 envs = 2,048 per rollout, 20,480 steps =
  10 rollouts; `--torch-threads 1` plus 4 subproc envs is 5 processes; it runs after the panels, so the budget holds.
  The smoke model is registered nowhere, so it is never evaluated.
- **Lane.** Order derive -> lc_s1 -> plain -> panel -> G2c x 6 -> primary x 2 -> vs C -> smoke -> readouts; markers are
  outputs that exist only on success (`set -euo pipefail`; `.done` files are touched after the step returns); `DRY=1`
  prints `next derive_s2` (s1 zips present); the lock stops a second unit. Only `reevaluate.py` (step `plain`) writes
  `data/jackdaw_42404f6/*.csv`; `scripted_shop.py` without `--record` writes nothing under `data/`; the Spectral thread
  is barred from both. `shop01_primary.py --run shop01c` skips the absent `+shopC` identity line cleanly.
- **Tests.** 10 of 13 `test_shop01c.py` tests passed here in 29 s on 2 threads; `logs/shop01c/full_suite.log` shows the
  other three passing and the 55-test rerun after the `getattr` fix.

## Claims to check

| claim | how to verify |
|---|---|
| Condition numbers 14.6 / 17.8 / 32.4 and the error propagation | parse `logs/shop01c/facts_rule_scope.log` with `logs/shop01c_readouts.py`'s `offline()`; `np.linalg.cond` of `[[dt_mass, df_mass], [dt_ln3, df_ln3]]`; `inv @ [0.13, +/-0.13]` |
| The predicted t = +1, f = -0.5 gives rhs 0.05-0.11 per arm | `A @ [1, -0.5]` with the same matrices |
| shop01b_s1 held-out BuyCard 0.843-0.878 over the last ten epochs, 0.82-0.89 over the run | `runs/shop01b_s1/bc_log.json` -> `epochs[i].heldout.by_type.BuyCard.accuracy` |
| best epochs 57 / 59 / 42 (s1 / s2 / s3); BuyCard n 2,684 | `runs/shop01b_sK/bc_log.json` -> `best_epoch`, `final_heldout.by_type.BuyCard.n` |
| `train_bc.py` has no learning-rate schedule or manual decay | `grep -n "scheduler\|lr_scheduler\|StepLR\|cosine\|param_groups\|lr \*\|args.lr" scripts/train_bc.py` (hits only the two `torch.optim.Adam(..., lr=args.lr)` lines, 282 and 376) |
| `--discard-menu` implies honest menu in the trainer | `scripts/train_ppo_baseline.py:291` (`args.honest_menu = True`) |
| Torch defaults to 8 threads; panel scripts do not cap them | `.balatro/bin/python -c "import torch; print(torch.get_num_threads())"`; `grep -n set_num_threads scripts/reevaluate.py scripts/scripted_shop.py` (no hits) |
| Derived zips carry shop01b_s1's sha256 and the kwargs | `cat runs/shop01c_s1/derived.json`; `sha256sum runs/shop01b_s1/final.zip`; `MaskablePPO.load(...).policy_kwargs` |
| Tooling-check peek: 8 of 20 games changed, net +2 blinds | `logs/shop01c/tooling_check/shop01c3_s1_20seeds.json` rows vs `runs/shop01b_s1_panel/results.json` arm A (100005 +1, 100006 +3, 100016 +1, 100018 -3) |
| The parent `_predict` is `get_distribution(...).get_actions(deterministic)` | `.balatro/lib/python3.13/site-packages/sb3_contrib/common/maskable/policies.py:253-267` |
| Gate stops at the first fire | `scripts/shop01c_lanes.sh` `gate()`: writes `.fired`, `exit 0` |
| `DRY=1` prints `next derive_s2` | `DRY=1 bash scripts/shop01c_lanes.sh` |
| 10 tests pass on 2 threads | `OMP_NUM_THREADS=2 .balatro/bin/python -m pytest tests/test_shop01c.py -q -k "not panel_path and not train_frac"` |
