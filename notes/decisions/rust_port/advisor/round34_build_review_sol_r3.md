# Round 34 build review, Sol round 3

I reviewed commit `a460d0e8520f11c7778a068dfa5e5649274c737a` for launch and recovery under the single-coordinator workflow. Two recovery failures first affect the smoke. A third affects panel export after a successful panel run. The ordinary launch, certification, and recording paths passed the existing checks. [Frozen preregistration](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/round34/prereg.md) [Round 2 fix brief](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/round34/fix_brief_r2.md)

## Round 2 findings

| # | Status |
|---|---|
| 1 | Holds for admission. The first launch checks the fetched reservation at `origin/round34-run`, and a played OUT resumes against its own published row without a fetch. A rejected push grants neither path. Finding 12 covers an earlier interruption during reservation. |
| 2 | Holds. Certification and export read the published launch row and verify the locally committed bytes of bound receipts. The exporter also checks its own receipt. Shared reconciliation checks each receipt it charges, and unrelated later receipts do not change an earlier binding. |
| 3 | Holds. The finalizer accepts the pinned single file for pilot and panel and both pinned files for smoke and fresh. It compares the combined roster to the manifest, checkpoints, and results with multiplicity. Missing or wrong list files refuse. |
| 4 | Holds. One game per chunk lets the worker compare the recorded deal and validity to its dispatched game and set the stop flag before its next chunk. The driver and completion scan still check the records. |
| 5 | Holds conservatively. Every spawned watchdog segment needs a covered RSS reading for the override. Missing coverage falls back to the machine recommendation, including when a deferred driver never starts its pool. |
| 6 | Holds for the reported resume cases. Preflight matches the exact integer deal to its chunk prefix, checks the identity and streams, and refuses a nonfinite cached time before starting workers. |
| 7 | Holds. The pilot price requires one timing per expected copy and deal. Duplicate or missing timings leave the fresh price unresolved. The two smoke inputs still use the frozen live and archived seconds. |
| 8 | Partly holds. The process-interruption tests pass, including an interruption during a shared CSV write. A missing cell file can still strand the retry after power loss. See finding 14. |
| 9 | Holds. Standalone certification re-derives balance, factor, caps, and price from the exact committed receipts bound at launch. |
| 10 | Holds. An empty or ill-typed set admission admits no games. The original malformed stage and list cases refuse before lookup. |
| 11 | Holds for the reported fill and identity cases. An extra fill-only `lhf_exec` event gets its stream and step, and identity-only failures name the failing field. The rule-only fallback still reports a diagnostic string and no structured step. |

[Round 2 review](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/advisor/round34_build_review_sol_r2.md) [Round 2 regression tests](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/tests/test_round34_fix2.py)

## Blocking findings

### 12. Retrying an interrupted manifest can refuse before it writes the pin

**Tier 2. First affected stage is smoke, before play.** Stop the manifest command after the ledger replacement and before it publishes `OUT/manifest.json`. The ledger now contains a complete uncommitted reservation. Retrying the same manifest reaches `reserve`, which calls `launch_identity` and rejects the dirty ledger. This also fails with the identical manifest bytes, contrary to the documented retry. The scratch probe uses a real Git checkout and bare remote. It interrupts the pin write and reproduces the refusal on retry. The error suggests committing and pushing before retry, which can publish the reservation before the matching pin exists and reverses the documented sequence.

A fix must let the coordinator complete or safely restart an interrupted reservation before launch, while still requiring the published row for admission. The pin can be published before the reservation once manifest checks pass. A pin alone cannot authorize play. [round34_run.py:673](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_run.py:673) [round34_run.py:722](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_run.py:722) [round34_run.py:750](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_run.py:750) [Documented publication order](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/round34/build_design.md:246) [Probe](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/advisor/round34_r3_tests/test_round34_recovery.py:19)

### 13. A driver crash after writing done.json can strand a completed OUT

**Tier 2. First affected stage is smoke, after play.** The driver can crash after publishing `done.json` and before exiting successfully. If the watchdog survives, it writes a nonzero exit with no `signal` note. The probe uses a real watchdog and a synthetic child that writes a checkpoint and `done.json`, then dies. The watchdog records exit 137. Certification requires exit 0. The next driver rejects that same `done.json` as a finished stage because the old exit's note is blank. A clean exit is therefore required for certification, while an unsuccessful exit can still prevent the documented resume. This code predates the round 2 fixes.

A fix must allow a later watched segment to re-verify cached games after a nonzero producing exit with bounded accounting. Keep the refusals for successful, capped, invalid, and unbounded outputs. Do not accept the failed segment as certification evidence. [round34_run.py:1158](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_run.py:1158) [round33_watchdog.py:474](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round33_watchdog.py:474) [round33_run.py:1122](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round33_run.py:1122) [Probe](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/advisor/round34_r3_tests/test_round34_recovery.py:54)

### 14. Panel export can call an incomplete recording finished

**Tier 2. First affected stage is panel export at close-out.** The round 2 completion check looks for three agent names in each shared table. It checks none of the cell files. The recorder writes the cell gzip files and `identity.json` without syncing them. After a power loss, the shared tables can survive while a cell file is missing or incomplete. I injected that persisted state by suppressing the rename of one `runs.csv.gz` while letting the real recorder complete its other writes. Retrying the export refuses with "panel rows are recorded already", leaving the missing file unrepaired.

A fix must establish that both the shared tables and the required cell files for this certified OUT are complete before refusing a retry. The same certified OUT must be able to repair an incomplete export and preserve a complete one. The panel can play and receive its receipt before this issue is fixed. It affects recording and publication. [round34_check.py:957](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_check.py:957) [rust_shop_panel.py:739](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/rust_shop_panel.py:739) [rust_shop_panel.py:798](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/rust_shop_panel.py:798) [raw_files.py:94](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/raw_files.py:94) [Probe](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/advisor/round34_r3_tests/test_round34_recovery.py:89)

## Checks and scope

- All 282 tests from the Round 34 suite and the two earlier review probe suites passed. The three new probes failed at the expected recovery guards. I used pstack's Prove It Works principle to exercise the Git reservation, watchdog exit, and recorder with scratch files. The Make Operations Idempotent principle guided the choice of interruption points. No games or timing spikes ran. [New probes](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/advisor/round34_r3_tests/test_round34_recovery.py)
- I verified all six local model and training-manifest pairs, the official Linux wheel, the approved observation digest, and the four pinned list rosters. The archived Linux build-check files match their SHA-256 list. That check ran the twelve parent replays only. The full Mac smoke and Mac recovery are untested here. The smoke comparator checks each replay's archived and live identity separately, uses the frozen native-tree digest rule, compares the played and fill streams, and requires coverage and cross-host candidate agreement where applicable. [Pin checks](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_run.py:603) [Smoke comparator](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_check.py:274) [Archived Linux build check](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/notes/decisions/rust_port/round34/results/build_fix2_e2e_linux/SHA256SUMS)
- The K-O gate uses integer sums and compares the exact variance of per-deal copy means against the frozen spread threshold. V-B uses paired per-deal means for the intervals and the integer net win sum for the guard. I verified the stored pilot and panel parents at 31 and 28 wins over their respective 900 copy-deals. Section 10's worked cases match the implementation, including the Linux conversion and reserve, the fixed disk caps and projections, the worker override, and the 27 h margin. The standalone `price` display reads the working tree as documented. The manifest launch gate verifies committed inputs, and the coordinator prices after the receipt commit and push. [Gate and verdict](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_check.py:591) [Section 10 tests](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/tests/test_round34_run.py:19) [Stored panel data](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/data/jackdaw_0.2.3/per_seed.csv)
- The panel receipt and exporter enforce the exact 3 × 300 candidate keys, the valid fresh HELPS binding, and the panel evidence hashes. The two-list finalizer is usable with one `--list` per file. Finding 14 is the only additional blocker specific to panel and close-out. [Panel receipt](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_check.py:803) [Export evidence](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/round34_check.py:902) [Finalizer](/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts/finalize_panel.py:46)

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts:tests \
  taskset -c 0,1 .venvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider --import-mode=importlib \
  tests/test_round34*.py notes/decisions/rust_port/advisor/round34_r{1,2}_tests
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts:tests \
  taskset -c 0,1 .venvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider \
  notes/decisions/rust_port/advisor/round34_r3_tests
```

**FIX (12, 13, 14).**

