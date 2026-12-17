# Re-pins for jackdaw 1.3.0 (G2 and G4 of `plan.md`)

17 Dec 2026. Each pin that moves with the upgrade, and why.

## Golden record (G2, then G4)

- 0.2.3, this branch at da28e623 with `py-v3co`: 2,361 records, sha256 `2246e65b`, identical to the base
  (`g1/golden_023.jsonl`).
- 1.3.0, at ab384f1d plus the `view` rename, with `py-j130` (module sha256 `c30b17b9`, `JACKDAW_SHA` 8a26e59a):
  2,361 records, sha256 `6a502b05` (`g2/golden_130.jsonl`). **This is the new flag-off base for the card-order
  versions.**
- Both runs used `BALATRO_SCORE_ROUTE=dict`.

`g2/compare_golden.py` compares them record by record and decodes each difference from the lossless dumps
(`archive/upstream_jackdaw/g1/lossless_{023,130}.jsonl.gz`, sha256 `236e874e` and `2975ca72`). Report:
`g2/compare_report.txt`.

| Records | Differ | Cause |
|---|---|---|
| native v2, v3; Python v2, v3 | 0 of 1,173 | none |
| native v1 | 133 of 448 | `hand_card` column 11 ("times played"), every row |
| Python v1 | 43 of 149 | the same column |
| unseeded native (v1) | 19 of 141 | the same column |
| vector env (v1 only) | 75 of 450 | the same column, also inside `infos[*].terminal_observation` (11 records); one Standard-pack Stone card whose `pack_card` rank, suit and value columns (0 to 2) and column 8 are now blank |

All of it is the v1 encoder, as `facts.md:64` measured (hand column 11; Stone-card columns). No reward, mask, state
hash, RNG state, action table or info key other than the v1 terminal observation changed. The v3 boss-round inputs
(Wheel, House, Mark, Fish) did not occur in these short games, so G2 neither shows nor rules them out; the boss probe
covers them (`evidence/`).

v1 covers every model before shop09. Those models are never scored on 1.3.0 (plan section 5).

## `base_fixtures` and `O_fixtures`

`cargo test --release` on 1.3.0 (`g2/cargo_all_130.log`): 16 of 18 test binaries pass. The two that fail are these,
with exactly the counts `facts.md:64` predicted:
- `base_fixtures`: 7,932 differences outside the excluded columns (0 on 0.2.3);
- `O_fixtures`: 1,624 differences (0 on 0.2.3).

Both replay v1-observation fixtures. Not yet re-pinned (unit 5): exclude the changed v1 columns with a written reason,
or record new fixtures into a new folder. The archived fixture files are never overwritten.

## Digest (6.5)

17 Dec 2026, after the checkpoint 2 fixes (bd351f0a). `tests/closed_round_digest.py` gains a third approved transition
beside the v3 S0 one; no earlier pin is changed.

| Pin | Value |
|---|---|
| obs v2 digest (`public_view.digest()`) | `ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd` |
| Exact tree it holds on (`J130_COMMIT`) | `native/` and the 12 `V2_SOURCES` equal a1b41970 (unit 6.1, the last commit that changed either) |
| `balatro_native` module sha256 (`_native.abi3.so`, `py-j130`) | `e27ded40c7ed4fdc87f1a59f3acb40b68029bd20c8c2e34f61dce4d3ba252278` |
| `balatro_native.JACKDAW_SHA` | `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975` (jackdaw v1.3.0) |
| jackdaw wheel (`py-j130`, `.venvs/wheels/jackdaw-1.3.0-cp312-abi3-macosx_11_0_arm64.whl`) | sha256 `8c0598e5...` (unit 1) |

The module sha256 is the unit 6.1 build. The G2 golden record above ran on the unit 2 build, `c30b17b9`, before
`replay_play_orders` and `_jo_board` were added. Those two functions only read: they take `&self` in Rust and are used
for evaluation only. 6.1 showed the golden record unchanged at `6a502b05`.

**What moved the digest** from v3 S0's `4b7b1e0c` (52c4ceba7):
- the crate on jackdaw v1.3.0 with its two one-line fixes (unit 2);
- `_view` -> `view` in the v2 sources (unit 3);
- the evaluation-only Rust additions (unit 6.1).

G2 found obs v2 and v3 identical: 0 of 1,173 records differ. Only the v1 encoder changed (section "Golden record").
Checkpoints 1 and 2 found no blockers (`notes/decisions/advisor/upgrade130_cp{1,2}_*.md`).

**What the pin admits.** The live digest must be one of these:
- `ba50e1b7`, with `native/` and the v2 sources equal to a1b41970 exactly;
- one of the three earlier pins, under its own condition.

An edit to any `.rs` file under `native/crates/balatro_native/src/` or to any of the 12 Python files fails the
closed-round tests (Round 29 and Round 30's D1). The same edit fails `v3_eval`'s digest refusal for every model trained
after this pin. `check_resume_v3` now refuses a `--resume` on such a checkout (checkpoint 2 fix).

**Checks.** `g2/pytest_cp2_fixes.log` is the 6.4 regression set plus the 15 closed-round files, run at the final code.
Result: 1,653 passed, 226 skipped, 10 failed. The 6.4 logs had 224 skips; the 2 new ones are the closed-round skips
of checkpoint 2. None of the new tests skipped. The 6.4 logs had 14 failures; 4 of them now pass or skip:
- Round 30's D1 and Round 29's identity-block test pass on this pin.
- Round 31's host pins and shop26's `CODE_FILES` coverage skip on 1.3.0.

Each of the 10 failures stops on a file missing from this worktree or the archive. None stops on the code:
- the `shop13c_s1` training manifest under `runs/jackdaw_0.2.3+scoreapi.597d581/` (4):
  - `test_shop22::test_run_job_refuses_builder_off`;
  - `test_round30::test_worker_checks_admission_before_reset_and_before_cached_rows`;
  - `test_round27::test_run_job_refuses_a_changed_rr78`;
  - `test_shop25::test_run_job_refuses_a_changed_rr`;
- Round 27 and shop25 results under `archive/round27/from_mac/` and the shop25 archive (6):
  - `test_round29::test_checker_reference_worlds_and_lists`;
  - `test_round28::test_lists_1_on_the_archive`, `test_smoke1_references_pinned_and_split`,
    `test_smoke1_is_the_linux_smoke` and `test_rr_firings_anchor_to_ao_and_cash_joker_holds`;
  - `test_round27::test_stage_a_lists_from_the_archive`.
