# Round 32 Phase 2 stage 2b code review, Sol round 3

Keep stage 2b unfrozen until the loader rejects an embedded charge row that differs from the archived ledger. The estimator implements A9 v3, and the Markdown publishes both cell AUC bootstrap intervals. The archived-prefix integration loads the artifacts from the frozen dispatcher and launch driver offline.

I reviewed `8ec094beb` at worktree head `89d59d958`. The intervening commit adds the review brief. The stage 2a scripts match freeze commit `cbbffa198`. All 272 tests in the focused stage 2b, loader and launch-driver suites passed on cores 4 and 5. Those suites include the separately permitted frozen Phase 1 conversion check. The launch-driver suite also uses fixtures relabelled from Round 24 development captures. I reran the producer-to-loader path with wholly synthetic input to remove that dependency. Neither Round 32 run directory was opened, and no Phase 2 outcome was read. [Test log](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/pytest.txt)

## Round 2 findings

I called the original round 2 probe functions unchanged, pointing their scratch directory at this review's jobs folder. The receipt-backed fixtures in that pass stopped at the new required ledger-prefix check. I then supplied the genuine prefix from each launch in the wrapper and ran the same bodies. Each wrapper captures the bytes before the mutation. The old round 1 `optional_keys` fixture still carries a stale timing manifest. Its updated regression rebinds that manifest and passes. The `invalid_inventory` probe still shows that the disk-accounting inventory is outside score admission, as ruled in round 2. The exit marker and published file inventory are checked. [Unchanged probes](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/r2_exact.txt) · [Archived-prefix rerun](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/r2_prefix.txt) · [Regression variants](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage2b_r2.py) · [New loader members](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/loader_variants.txt) · [New timing and interval members](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/strengths_and_limits.txt)

| Finding | Ruling |
|---|---|
| E7 | CLOSED for boolean timings. `pilot_bad_timing` passes. A new mixed fixture also ignores false, zero, negative, string, infinity and NaN values while using a valid integer measurement. |
| T2 | CLOSED. `auc_interval_table` publishes two distinct intervals. A new loss-only cell prints `unavailable` in both columns. The Markdown-only scope follows r2 ruling 3. |
| L7 | CLOSED. `nonmaximal_shrink` refuses cap 9 because the frozen replay fits cap 10. The regressions also reject forged search entries and wrong full counts, and accept the genuine full, shrink and no-fit dispositions. A full-cap log with a spurious search entry is refused. |
| L8 | CLOSED for the original mutations. `charge_binding`, `ledger_path` and `runtime_mismatch` each reject at the intended comparison. A nonempty binding runtime with a different executable is also refused. The archived path remains metadata. See the typed charge-row discrepancy under L9. |
| L9 | FIX. `ledger_snapshot` refuses the fabricated snapshot. The regressions reject changed bytes, totals, row counts, indexes and duplicate launch IDs. The new `embedded_charge_type` probe shows the row comparison can still equate different JSON values. |
| L10 | CLOSED. `no_receipt_metadata` and `invalid_refusal_reason` pass. Separate mutants in the regression vary the field shape and refusal reason. A no-prepared log with a nonempty search is refused independently. Both genuine shortfall forms load without a scoring OUT. |
| L11 | CLOSED. `malformed_finished_records` rejects the boolean draw and the unsupported pair with a scored cell. The regressions also refuse a float draw index and accept the producer's unsupported records. A new probe refuses bank B draw 0 as false and accepts an ok pair with one outside-horizon cell. |
| L12 | CLOSED. `implementation_digest` refuses a matching but invalid identity. The regressions check short and non-hex digests and an accepted valid identity. A new probe refuses an uppercase hex digest consistently supplied in all three locations. Loading runs with the current-host identity function blocked. |

One pre-existing edge case remains. A JSON timing integer of `10**400` raises `OverflowError` in the estimator's float finiteness test. The same test was already present in the round 2 base. Dispatcher-generated timings are floats. [Failing edge-case probe](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/unrepresentable_timing_integer_early.txt)

### L9. Require the embedded timing charge to match the archived JSON row

`embedded_charge_type` starts with a genuine one-worker timing launch and a scoring output that load with its saved prefix. It changes only the embedded charge row's `settings.workers` from integer `1` to JSON `true`, and updates the run binding's copy of the D log. The archived bytes, their digest, and the receipt are untouched. The loader accepts the mismatch because Python dictionary equality treats `True` and `1` as equal. The two rows have different canonical JSON. [Reproducer](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/probes.py) · [Failure](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/embedded_charge_type.txt) · [Row comparison](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_load.py:299)

Compare the indexed archived row and embedded row as canonical JSON, or use equivalently type-sensitive structural equality. Keep the existing length, digest, row-index and charge-replay checks. The genuine archive in the probe is the positive control. This follows the existing requirement to verify the recorded charge row against the archived bytes. It needs no amendment.

## A9 and the two guard edits

All council refusal routes stayed ineligible when rerun through `estimate`. I ran each world with complete, refused and unfinished evidence, including both reconstructions of the fourth world and the alternate Sol straddle ceilings. Both positive controls stayed eligible in all three forms. In the fourth world, the Small cell fails A7's coverage-case test after the refusal or unfinished unit. A9 still names it and restores its negative contribution. The resulting lower endpoint stays at 0.335. The straddle cases fail the upper check, and the direction cases fail the reported conversion checks. The status remained `unresolved` in every council world. The A9 regression suite checks the published E, W, ceiling, plausibility and status against its frozen references. [Council rerun](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/a9_worlds_replay.txt) · [A9 regressions](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage2b_a9.py)

ACCEPT the two setup edits at `8ec094beb`. A9 removes Small's 0.100 E_max from pilot credit. Raising each guard's all-later E_max by 0.100 restores the endpoint it was designed to test. The large-ceiling world stays eligible at 0.425. The winner-risk world restores 0.375 before W and about 0.342 after W of 1/30. It therefore isolates the W check again. Both edited tests passed. [A8 guard](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage2b_a8.py:370) · [Winner-risk guard](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage2b_r1_extra.py:65)

## Calls 40 through 55

| Call | Ruling |
|---|---|
| 40 | ACCEPT. Rebinding the timed manifest updates the fixture's charge row as well as its receipt. The key-attachment assertions retain their original purpose. |
| 41 | ACCEPT. The fixture stamps a prefix when it rewrites the D log. Tests of a malformed snapshot must mutate the saved JSON or prefix after fixture creation. The L9 probe does this. |
| 42 | ACCEPT. The rule and pooled bootstrap intervals have separate, explicit Markdown labels and an unavailable value. |
| 43 | ACCEPT. The three required keys are present in every form the frozen writer emits. A no-prepared shortfall carries null charge and an empty search. |
| 44 | ACCEPT. The scoring binding's runtime equals the receipt's recorded runtime. A receipt-backed shortfall still needs a runtime map. The reader consults neither the current runtime nor hostname. |
| 45 | ACCEPT the file-order charge sum and exact comparison with the snapshot total. CHANGE the indexed row comparison as described under L9. |
| 46 | ACCEPT. The specific error for a fitting allocation is retained. The no-fit route checks the entire reproduced search. |
| 47 | ACCEPT. Compare prepared refusal reasons against the four normalized strings. Pair and cell reasons belong to their separate records. |
| 48 | ACCEPT. A9 takes the union with A7 coverage cases and gates the additional member on allocated own support. The original fourth world exercises the difference between allocated and possible support. |
| 49 | ACCEPT. Subtract every pilot coverage cell's main-conversion E_max after the published clamp. Negative credit is retained. When plausibility is yes, credit at or below zero cannot raise the augmented lower endpoint to the floor. |
| 50 | ACCEPT. A7's sign sets include zero. Two exact zero ranges match. A zero range and a positive range do not. An endpoint at zero alongside a nonzero sign leaves the range open. |
| 51 | ACCEPT. With pilot cells, A9 implies the old A8 lower test. It includes every A8 coverage case, adds only nonpositive lower terms, and subtracts nonnegative E_max from credit. The same W is subtracted. With an empty pilot set, the code reduces to A7 item 12. |
| 52 | ACCEPT. For each cell, including its negative lower contribution minimizes the lower sum, and including its positive upper contribution maximizes the upper sum. These choices are independent. With the credit and W fixed, checking the extrema is equivalent to checking each subset. I compared the implementation against explicit subset enumeration over 200 deterministic combinations, including negative credit and ranges that touch zero. |
| 53 | ACCEPT. Recompute both banks at main, undiscounted and heavier, using that conversion for validated and added cells alike. The suite exercises cases where the additional conversions change the direction outcome. |
| 54 | ACCEPT. A9 puts each failed check and the named cells in the outside-reach note. The rule table renders that note. The published plausibility and status fields stay independent of the note. |
| 55 | ACCEPT. Replaying the frozen `charge_failure` over the entire prefix is needed to reject duplicate launch IDs. The replay also checks the timing mode, completion, host, elapsed time and digests. Compare the archive and embedded row with type-sensitive equality first. |

[Build report](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/p2_stage2b_build_report.md) · [Frozen A9](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A9.md) · [Subset check](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/subset_extrema_early.txt)

## Offline artifact handoff

The launch-driver probe uses the real `record`, `timing`, `dlog` and `run` entry points with synthetic prepared rows and worker process doubles. It copies the manifests, D log, saved `ledger_prefix.bin` and scoring OUT to a reader directory. The reader loads the full-cap run, the shrunk run and both timing shortfalls. It has no access to the launch folder, and the current hostname, runtime, implementation and online validator are blocked. The separate stage 2a probe covers the capped exit with one published unit and nine missing, and refuses a missing or changed full-cap manifest. The offline probes exercise the portable input contract on one machine. [Synthetic driver output](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/campaign_synthetic.txt) · [Capped and shortfall output](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/r2_prefix.txt)

Prove It Works led to the producer-to-reader probe with the launch host blocked. Test Behavior, Not Implementation led to checking the actual reported eligibility, interval columns and loader admission. To rerun the failing probe at the worktree root, use:

```bash
env TMPDIR="$PWD/jobs/p2s2b_cr_sol3" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  taskset -c 4,5 ~/.cache/jdvenvs/py-rust023/bin/python \
  notes/decisions/rust_port/round32/facts/p2s2b_cr_sol3/probes.py embedded_charge_type
```

Estimator and statuses: PASS  
Table: PASS  
Loader: FIX
