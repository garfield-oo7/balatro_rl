# shop08 AM1: migration with the swap-logit scalar, calibration, and A2-A4 rerun

Spec: amendment AM1. Sources: Sol escalation r1 findings 2-9
(`notes/decisions/advisor/rust_port/shop08_a3_escalation_sol_r1.md`), the campaign log row "AM1", and plan 3.5 and
section 4 A2-A4 as amended. All runs were on the Mac, 12 Nov 2026, 11:28-11:32 SGT (03:28-03:32 UTC), on deals
797500-797519 only. There was no training and no panel game.

Files in this folder:
- this report;
- `am1_calibration_s1.json`, `am1_calibration_s2.json`, `am1_calibration_s3.json`: the calibration records (Mac
  originals `~/jru/shop08_work/am1_results/calibration_sK.json`, same bytes);
- `am1_a2_a4_20261112T0330Z.json`: the acceptance result (sha256
  `cf00d2312faba9af86aaa7d1b425014a81022ef2ed61a8dedb6789b5cec51d54`; Mac original
  `~/jru/shop08_work/am1_results/am1_a2_a4_20261112T0330Z.json`, per-copy parts in `parts_20261112T0330Z/`).

The acceptance JSON cites the calibration files by their Mac names (`calibration_sK.json`).

## Result in one paragraph

**Every check passes on all three copies, and nothing escalates.**
- **Calibration:** b is -22.2011 (s1), -15.6678 (s2) and -21.3264 (s3). The saved models give a mean swap mass of
  0.0199999965, 0.0199999995 and 0.0200000034, all within 1e-5 of the 2% target.
- **A2:** M0 is ok. M1 has 0 action mismatches, a maximum legal-logit difference of 0.0, and 0 hash mismatches over
  2,285, 2,192 and 2,261 decision states.
- **A3a:** greedy picks a swap on 1.57%, 1.84% and 1.55% of set 2. The ceiling is 25%, and the zero-bias start was
  85%, 66% and 70%. The mass floor (0.5%) and the tolerance are both met.
- **A3b:** no invariant failures, forbidden swaps, swaps at index 32 or above, over-cap rows, dead ends or truncations.
- **A4:** 0%.

**What to watch.** As Sol finding 8 warned, the 2% mean hides a skewed spread across states. At the calibrated b the
median state's swap mass is 4e-6 (s1), 5e-6 (s2) and 1e-8 (s3). Between 295 and 520 of the roughly 700 states sit
below 1e-6, while the top 1% of states keep 0.79-0.85. Some swap churn remains in a few A3b visits: s1 hit the cap in
6 of its 304 shop visits, with 38 immediate undos among 66 swaps.

## Commands

The clone is `~/jru/shop08_work/am1`, made from `~/jru/shop08_work/dev` with this worktree rsynced in. Runs used
`~/jru/venvs/py-rust023/bin/python` (official jackdaw 0.2.3 wheel, sb3 2.9.0, sb3-contrib 2.9.0, torch 2.14.1,
gymnasium 1.4.0, numpy 2.5.4), `OMP_NUM_THREADS=1`, torch 1 thread, and 3 processes.

```bash
P=~/jru/venvs/py-rust023/bin/python; R=~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581; A=~/jru/shop08_work/am1_results
for K in 1 2 3; do $P scripts/shop08_calibrate.py $K $R/shop04c_s$K/final.zip \
    ~/jru/shop08_work/migrated_am1/shop08r_init_s$K.zip $A/calibration_s$K.json & done; wait
for K in 1 2 3; do $P scripts/shop08_acceptance.py copy $K $R/shop04c_s$K/final.zip \
    ~/jru/shop08_work/migrated_am1/shop08r_init_s$K.zip $A/parts_20261112T0330Z/s$K.json --calibration $A/calibration_s$K.json & done; wait
$P scripts/shop08_acceptance.py merge $A/am1_a2_a4_20261112T0330Z.json $A/parts_20261112T0330Z/s{1,2,3}.json
$P -m pytest -q tests/test_shop08_migrate.py tests/test_shop08_calibrate.py
```

**Code provenance.**
- **Hashes recorded:** both JSONs record the sha256 of the same ten files (`code_sha256`): shop08_acceptance,
  shop08_migrate, shop08_calibrate, shop02_checks, shop_swap_rule, balatro_wrappers, rust_shop_view, shop_view,
  shop_head, evaluate. The calibration and acceptance hashes are equal, and all ten equal the Linux worktree files at
  the time of writing.
- **Base commit:** `d8318e3`, plus the uncommitted edits to `shop08_migrate.py`, `shop08_acceptance.py` and
  `test_shop08_migrate.py` and the new `shop08_calibrate.py` and `test_shop08_calibrate.py`.
- **`shop_head.py` and `shop02_checks.py`:** unchanged from `d8318e3`.

**One aborted first attempt (disclosed).** The first calibration launch, at 03:28:15 UTC, crashed with an
`IndexError` at the first lockstep step. A new variable in `shop08_acceptance.lockstep` shadowed the game record `g`.
The crash came at the end of the first decision step of the first deal, after one forward pass per model on that
state. The solver never ran, no mass or b was computed or printed, and no zip or JSON was written. The variable was
renamed, the three crash logs were deleted, and the calibration above was the first complete run.

## Migration (finding 5)

`scripts/shop08_migrate.py` (`migrate(src, out, swap_bias=b)`, CLI `--swap-bias`) changes the parent's members as
follows:
- **`data`:** only the observation space changes, as before.
- **`policy.pth`:** `shop_row.weight` gets the column map. `shop_swap_bias` is inserted at the position the new
  policy's state dict gives it (position 2, after `menu_weights`), as float32(b). The new policy must have exactly the
  parent's keys plus this scalar (shape `()`), with the inherited keys in the same order. Any other missing or extra
  key, any other shape change, or a reordering is refused.
- **`policy.optimizer.pth`:**
  - **Index remap:** the scalar is a root-level parameter, so it takes optimizer index 1. That moves 26 of the 27
    inherited indices; `shop_row.weight` goes from 18 to 19. Every inherited Adam state is moved by parameter name,
    using optimizer list identity in both models.
  - **`shop_row.weight`:** its moments get the column map, with the new column zero.
  - **Inherited state:** steps and hyperparameters are kept.
  - **The scalar:** it gets an **explicit fresh state** `{step: tensor(0.0, float32), exp_avg: 0, exp_avg_sq: 0}`.
    A test checks that one Adam update from this state is bitwise equal to the update from torch's lazy (absent)
    state. No inherited step is copied into it.
  - **Param group:** the one group grows from 27 to 28 parameters, with the scalar in it exactly once.
- **Other members:** byte for byte.

`verify` checks the following:
- **Loading:** the zip loads with a flag-on env and is refused with a flag-off env.
- **Inherited state:** every inherited tensor and Adam state matches by name.
- **The scalar:** its value equals the expected float32 bits, and it is trainable, in `head_parameters`, has a fresh
  state, and sits in one group.
- **Gates:** untrunk reports no moved trunk.
- **Whole-zip diff:** it receives the index-to-name maps of the two loaded policies. Its allowlist has nine entries,
  the same for every copy, and there are 0 unexpected differences:

| Member | Field | Change |
|---|---|---|
| `data` | `observation_space.shop_actions` | Box (32, 62) -> (32, 63) |
| `policy.pth` | `<keys>` | `shop_swap_bias` inserted at position 1 (0-based) |
| `policy.pth` | `shop_row.weight` | (64, 69) -> (64, 70), column map |
| `policy.pth` | `shop_swap_bias` | new float32 scalar = b |
| `policy.optimizer.pth` | `param_groups[0].params` | 27 -> 28, + `shop_swap_bias` (hyperparameters equal) |
| `policy.optimizer.pth` | `state indices` | 26 of 27 inherited indices moved (contents compared by name) |
| `policy.optimizer.pth` | `state[shop_row.weight].exp_avg`, `.exp_avg_sq` | column map |
| `policy.optimizer.pth` | `state[shop_swap_bias]` | fresh Adam state (step 0, zero moments) |

`pytorch_variables.pth`, `_stable_baselines3_version` and `system_info.txt` are byte-identical, and every other
`data` field equals the parent's. `num_timesteps` equals START.

**Determinism.** Re-migrating each parent with the recorded float32 b (`--no-verify`, to a temp dir) gave the same
three sha256s as below.

## Calibration (finding 3)

The procedure is frozen in the docstring of `scripts/shop08_calibrate.py`, which was written before any value was
computed:
1. **States:** the acceptance lockstep itself, with its new capture hook, records the states.
2. **Frozen logits:** the b = 0 migrated model (built in a temp dir, verified) gives the raw logits.
3. **Check on SWAP rows:** at every state, the legal rows with SWAP = 1 are exactly S.
4. **Solve:** the float64 sigmoid formula, upper endpoint 0 and lower endpoint -1, the lower endpoint doubled until
   the mean is below 0.02, then exactly 60 bisections.
5. **Cast:** b is cast to float32.
6. **Check the saved zip:** the zip is written to `.partial_<name>.zip`, reloaded, and the mean mass is recomputed from
   the saved model's forward pass. It must be within 1e-5. Only then is the file renamed into
   `~/jru/shop08_work/migrated_am1/`.

The superseded zero-bias zips in `~/jru/shop08_work/migrated/` were not touched.

**Known gap, not exercised.** `shop08_calibrate.py` only handles its own stop conditions (`CalibrationStop`). If
`migrate` or `verify` raised another error, the script would crash. It would then write no RESULT and could leave a
hidden `.partial_` zip behind, short of the docstring's "no zip left" promise. This did not happen in the runs above.
The code was left unchanged so that the recorded code hashes stay valid.

| Copy | States (expected) | Doublings, lower endpoint | b float64 | b float32 (bits) | Analytic mean at b32 | Saved-model mean | \|mean - 0.02\| | Max N-logit change on reload | Max \|S - (cached + b)\| |
|---|---|---|---|---|---|---|---|---|---|
| s1 | 701 (701) | 5, -32 | -22.201131154844667 | -22.20113182067871 (`c1b19beb`) | 0.0199999961 | 0.0199999965 | 3.5e-9 | 0.0 | 1.9e-6 |
| s2 | 706 (706) | 4, -16 | -15.667777313759466 | -15.667777061462402 (`c17aaf37`) | 0.0200000019 | 0.0199999995 | 4.5e-10 | 0.0 | 2.9e-6 |
| s3 | 709 (709) | 5, -32 | -21.326393667140408 | -21.326393127441406 (`c1aa9c74`) | 0.0200000035 | 0.0200000034 | 3.4e-9 | 0.0 | 1.9e-6 |

**State hashes.** Each hash is the sha256, in order, of `f"{K}|{deal}|{step}|{state_hash}|"` + the new mask as one
uint8 per action + `\n`. The acceptance computed the same hash on its own set 2 and found it equal on every copy
(`calibration_check`), together with the zip sha256, the parent sha256 and the scalar's bits.

| Copy | Ordered set-2 records sha256 |
|---|---|
| s1 | `3f79dbb4d9b8d603361ecd9c942473ef04a01c16d61d3cd8e9427b0b2ed003df` |
| s2 | `90f90fa64eae46b21d5655e4eaa0d6ecf4ecac16e4bc6b4f9a06a122efb080f6` |
| s3 | `9a162392736183e65a2525b7f0619be3edc7fe88d73d43ca97ce8c639e46fcaf` |

**Mass distribution on the calibration states (finding 8).** The table shows quantiles of per-state swap mass. The
margin is the largest swap logit minus the largest other legal logit.

| Copy | At | Mean | q0.10 | q0.25 | Median | q0.75 | q0.90 | q0.99 | Below 1e-6 | Below 1e-12 | Exact 0 | Margin q0.10 / median / q0.90 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | b = 0 | 0.862 | 0.216 | 0.972 | 0.99995 | 0.999998 | 1.0 (rounded) | 1.0 (rounded) | 1 | 0 | 0 | -1.40 / 9.62 / 16.33 |
| s1 | b | 0.0200 | 6.3e-11 | 8.0e-9 | 4.4e-6 | 1.2e-4 | 0.0033 | 0.852 | 295 | 22 | 0 | -23.60 / -12.58 / -5.87 |
| s2 | b = 0 | 0.655 | 1.4e-4 | 0.077 | 0.971 | 0.9992 | 0.99996 | 1.0 | 28 | 0 | 0 | -9.19 / 3.34 / 10.11 |
| s2 | b | 0.0200 | 2.1e-11 | 1.3e-8 | 5.2e-6 | 2.0e-4 | 0.0044 | 0.817 | 297 | 37 | 0 | -24.86 / -12.33 / -5.55 |
| s3 | b = 0 | 0.719 | 0.023 | 0.428 | 0.958 | 0.9996 | 0.999999 | 1.0 | 9 | 2 | 0 | -4.16 / 2.95 / 14.10 |
| s3 | b | 0.0200 | 1.3e-11 | 4.1e-10 | 1.2e-8 | 1.3e-6 | 6.8e-4 | 0.793 | 520 | 31 | 0 | -25.49 / -18.37 / -7.23 |

The "b" rows come from the saved model's forward pass; their margins are the cached margins plus b. Exact quantiles
are in the calibration JSONs (`initial_at_b0`, `at_calibrated_b`).

**What this means.** The scalar shifts every swap logit equally, so a 2% mean needs b of about -16 to -22. A shift
that large pushes most states' swap mass below 1e-6 and leaves a few states with high mass. The policy samples swaps
mainly in the states where the parent's own logits favoured a swap most strongly. Finding 8 predicted this, and it is
reported, not a gate. Exploration of swaps in the low-mass states depends on training moving the scalar, the SWAP
weight column or the shared layers.

## A2-A4 on the saved AM1 zips (finding 4)

| Copy | M0 | M1 states | Action mismatches | Max legal logit / log-prob diff | Hash mismatches | SWAP-column breaks | Set 1 / 2 / 3 | Mean mass (set 2) | Greedy changed | **Greedy swap share** | Exact / near ties | Mass below 1e-6 / 1e-12 / 0 | A4 rows past 32 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | ok | 2,285 | 0 | 0.0 / 0.0 | 0 | 0 | 701 / 701 / 0 (N/A) | 0.0199999965 | 11 | **11 / 701 = 1.57%** | 0 / 0 | 295 / 22 / 0 | 0 / 701 = 0% |
| s2 | ok | 2,192 | 0 | 0.0 / 0.0 | 0 | 0 | 706 / 706 / 0 (N/A) | 0.0199999995 | 13 | **13 / 706 = 1.84%** | 0 / 0 | 297 / 37 / 0 | 0 / 706 = 0% |
| s3 | ok | 2,261 | 0 | 0.0 / 0.0 | 0 | 0 | 709 / 709 / 0 (N/A) | 0.0200000034 | 11 | **11 / 709 = 1.55%** | 0 / 0 | 520 / 31 / 0 | 0 / 709 = 0% |

**Notes on M0, M1 and the sets.**
- **M0:** all three copies verify.
  - **Scalar:** it carries the calibration's float32 bits and has a fresh Adam state `{step 0, exp_avg 0, exp_avg_sq 0}`.
  - **Optimizer layout:** 28 parameters in one group; `shop_row.weight` at index 18 -> 19 and the scalar at index 1.
  - **Gates:** untrunk reports 11 trunk tensors and none moved, and the zip diff shows 0 unexpected differences.
- **M1:** measured, not assumed. Under the old mask no legal row has SWAP = 1, so the scalar changes no legal logit;
  the lockstep confirms a difference of exactly 0.0 on every state of all 60 games.
- **SWAP-column check (new in AM1):** at every head-scored decision state, the legal rows with SWAP = 1 are exactly
  the represented legal Left rows, and the column holds only 0 or 1.
- **Set 3:** empty on all copies, so its metrics are N/A, as in the plan.
- **Greedy changes:** every change from shop04c's greedy action is a swap.

**A3 thresholds, per copy.** The calibration tolerance holds (absolute error 3.5e-9, 4.5e-10 and 3.4e-9). Mean mass is
at or above 0.5%, since it is 2%. The greedy swap share is at most 25% (integer test `picks x 100 > 25 x n` is false).
**No escalation on any copy.**

**A3b: greedy rollouts of the AM1 zips (new mask and cap, AO off, 20 deals per copy).**

| Copy | Games complete | Invariant failures | Truncations | Dead ends | Mean / max steps | Shop visits | Agent swaps | Visits with swaps | Visits at cap | Immediate undos | Swaps per visit (all / with swaps) | Max in a visit | Games with a swap | Forbidden / index >= 32 / over-cap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | 20 / 20 | 0 | 0 | 0 | 117.2 / 164 | 304 | 66 | 11 | 6 | 38 | 0.22 / 6.0 | 10 | 8 | 0 / 0 / 0 |
| s2 | 20 / 20 | 0 | 0 | 0 | 109.1 / 140 | 295 | 20 | 9 | 0 | 0 | 0.07 / 2.2 | 4 | 9 | 0 / 0 / 0 |
| s3 | 20 / 20 | 0 | 0 | 0 | 114.8 / 159 | 299 | 35 | 9 | 2 | 11 | 0.12 / 3.9 | 10 | 7 | 0 / 0 / 0 |

These rollouts meet the A3b invariants: 0 failures, 0 forbidden swaps, and at most 10 swaps per visit. Compared with
the zero-bias start (`a2_a4_20261112T0257Z.json`), cap visits fall from 279/221/205 to 6/0/2 and agent swaps from
2,793/2,237/2,087 to 66/20/35. Mean steps fall from 252.5/220.9/210.0 to 117.2/109.1/114.8.

**What A3b does not show.**
- **Leftover churn:** s1 still churns in a few visits: 6 visits reach the cap, and 38 of its 66 swaps are immediate
  undos. s3 has 2 cap visits and 11 undos. The behaviour Sol's finding 4 asks to watch is therefore reduced, not gone.
- **Blinds:** mean blinds were 15.20, 14.75 and 14.95, with 0 wins. These are 20 non-panel deals with no matched
  shop04c run, so they say nothing about strength. No value was chosen or changed from these numbers, and b was set
  before A3b ran.

## Superseded, kept

The zero-bias zips and their reports are superseded as treatment initializers but stay in place, unedited:
- the zips `~/jru/shop08_work/migrated/shop08r_init_sK.zip` (`7a287f98...`, `dcd73a08...`, `db50d3c1...`);
- `migration_acceptance.md`;
- `a2_a4_20261112T0257Z.json`;
- `a3_escalation.md`.

The AM1 start models are `~/jru/shop08_work/migrated_am1/shop08r_init_sK.zip`.

## Start-model hashes

| Copy | `shop08r_init_sK.zip` (AM1) sha256 | Parent `shop04c_sK/final.zip` sha256 | num_timesteps |
|---|---|---|---|
| s1 | `f8cfc4936ac351af8bee7eedc41cb7075f7a660c30557badb44fe10bb8407f85` | `4ef81db9d98a15b6ad6b5d63a0e314de22be1ab450bafdd36059186e34ba0dea` | 3,003,392 |
| s2 | `41ae63664413e044827a02b54c250bf57e514da69353a0e907c86c064cfabcd8` | `a7967a0a8e1be269200cdcea9253be0a6057d86b1a70b0b0900da0cfa51d0bc4` | 3,002,992 |
| s3 | `3f49d7b27bcd74edea8d8cec8c0980786286d31c18b456d12c7220aeae75023d` | `1da68d9e67e31c8310180e896582313df9cb8bdd2daf90e1a0f1432b273aa6ed` | 3,003,392 |

Lines for `notes/decisions/rust_port/shop08/start_models.sha256` (the file was not created here):

```
f8cfc4936ac351af8bee7eedc41cb7075f7a660c30557badb44fe10bb8407f85  shop08r_init_s1.zip  parent 4ef81db9d98a15b6ad6b5d63a0e314de22be1ab450bafdd36059186e34ba0dea
41ae63664413e044827a02b54c250bf57e514da69353a0e907c86c064cfabcd8  shop08r_init_s2.zip  parent a7967a0a8e1be269200cdcea9253be0a6057d86b1a70b0b0900da0cfa51d0bc4
3f49d7b27bcd74edea8d8cec8c0980786286d31c18b456d12c7220aeae75023d  shop08r_init_s3.zip  parent 1da68d9e67e31c8310180e896582313df9cb8bdd2daf90e1a0f1432b273aa6ed
```

## Tests

**`tests/test_shop08_migrate.py`: 51 tests.** They pass in both `~/jru/venvs/py-rust023` and
`~/jru/shop08_work/devmod/venv`. With `SHOP04C_S1_ZIP=/nonexistent`, 44 pass and 7 are skipped.
- **Synthetic tests:**
  - **Refusals:** the strict state-dict refusals (11 cases, including another new key, a missing scalar, a wrong scalar
    shape, the scalar already in the source, reordered inherited keys and a nonfinite b) and the optimizer refusals
    (5 cases).
  - **Remap by name:** the scalar registered at a different position and every inherited index moved.
  - **Fresh state:** a fresh, single-membership state, and one update from it bitwise equal to torch's lazy state.
  - **Whole-zip diff:** the allowlist, the lazy-state variant, and 15 planted unexpected differences (among them a
    positional state copy without the remap, a wrong or float64 scalar, a non-fresh scalar state, the scalar missing
    from its group, and an extra key).
- **Real-model tests (shop04c_s1, b = -3.25):**
  - verify with the exact nine-entry diff set, and refusal of a wrong expected b;
  - flag-on-only loading, untrunk with no moved trunk, and determinism (a different b gives a different hash);
  - save and reload keeps b with a fresh state;
  - a finite, nonzero gradient on the scalar through `policy.evaluate_actions` on a real shop state with a legal
    SWAP = 1 row. After one Adam step the scalar moves, its own step is 1, and `shop_row.weight`'s step is the
    parent's + 1. Save and reload then keeps the moved value and its Adam state.

**`tests/test_shop08_calibrate.py`: 17 tests, pure numpy.**
- **Frozen constants:** checked.
- **Numerics:** `logsumexp` and `sigmoid` stability, and that sigmoid(b + d) equals the softmax mass after adding b to
  S.
- **Stops:** 4 `state_gap` stops and 4 solver stops.
- **Solver:** it hits the target (with float32 rounding far inside 1e-5), the doubling count follows the rule, and it
  is deterministic.
- **Records hash:** sensitive to copy, order and mask bytes.

**Other suites:** `tests/test_shop08_rule.py` and `tests/test_shop03_checks.py` pass in the devmod venv (22). In the
wheel venv one shop08_rule test needs `balatro_native`, which that venv lacks, as before.

## Wall time

| Step | Time |
|---|---|
| Calibration per copy (b = 0 migration, lockstep capture, solve, write, verify, reload check) | 72.9 s (s1), 67.3 s (s2), 76.2 s (s3); 77 s wall for three in parallel |
| Acceptance per copy | 114.5 s (s1), 103.6 s (s2), 118.2 s (s3): lockstep 70-81 s, A3b 33-38 s; 2 min wall |
| Migration test file | about 1.2 s |
