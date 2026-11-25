# Round 32 retention and storage (close-out, 26 Nov 2026)

Protocol step 7. Nothing here has been removed or moved. The removal list at the end waits for the owner's approval.

## Kept (both machines hold a copy, sha256 checked)

Paths are under `~/personal_projects/balatro_rl/` on both machines.

| What | Path | Size | Where |
|---|---|---:|---|
| Phase 1 OUT (capture store, acceptance ledger) | `runs/round32_phase1/phase1_mac/` + `phase1_mac.SHA256SUMS` | 426 MB | Mac original, Linux copy |
| Phase 1 results v1 and v2, identity runs (Linux and Mac), host ledgers, launch scripts and logs, saved smokes | `runs/round32_phase1/` (everything else) | about 75 MB | both; 211 Mac-only and 37 Linux-only files cross-copied 26 Nov, sha256 match |
| Phase 2 Mac record, units, timing, D log, ledger prefix, scoring run | `runs/round32_phase2/mac_b/` + `mac_b.files`, `mac_b.SHA256SUMS` | 125 MB | Mac original, Linux copy (sha256 all OK) |
| Phase 2 Linux record and units, replay-gate output, estimate | `runs/round32_phase2/{linux,gate,phase2_estimate.json}` | 52 MB | Linux original, Mac copy (13 files, sha256 match) |
| Committed results | `notes/decisions/rust_port/round32/results/` (phase 1 v2 result, Phase 2 estimate gz, rule tables, sha256 lists), `data/round32_phase2_rule_table.tsv` | small | git |

**Not moved to `archive/round32/`.** The campaign records and the Phase 1 result pin absolute paths under `runs/`
(the loader re-checks them), so moving the kept folders would break a reproduction from the records. Recommendation:
keep them in place under `runs/`. Moving them is the owner's call.

## Proposed removals (owner approval needed; nothing removed yet)

All are scratch: test temp folders, review scratch, clean exports for reproduction checks, job copies whose git
status is clean (0 untracked or modified files), and superseded copies.

**Linux**
1. The worktree's `jobs/` folders (17.1 GB in total; test basetemps, review scratch, three 4.1 GB `git archive`
   exports): jobs/a9_opus_r1 jobs/a9_opus_r2 jobs/a9_opus_r3 jobs/a9_sol_r3 jobs/coord_check jobs/coord_clean jobs/coord_diag jobs/coord_driver jobs/coord_load jobs/coord_units jobs/p2_result_sol jobs/p2s2a_cr_sol3 jobs/p2s2b_cr_sol1 jobs/p2s2b_cr_sol2 jobs/p2s2b_cr_sol3 jobs/round32_p2_stage2a jobs/round32_p2_stage2a_r1_fix jobs/round32_p2_stage2a_r1_tests jobs/round32_p2_stage2a_r2_fix jobs/round32_p2_stage2a_r2_tests jobs/round32_p2_stage2a_r3_fix jobs/round32_p2_stage2a_r3_tests jobs/round32_p2_stage2b_a8_tests jobs/round32_p2_stage2b_a9_fix jobs/round32_p2_stage2b_a9_tests jobs/round32_p2_stage2b_build jobs/round32_p2_stage2b_r1_fix jobs/round32_p2_stage2b_r1_tests jobs/round32_p2_stage2b_r2_fix jobs/round32_p2_stage2b_r2_tests jobs/round32_p2_stage2b_r3_fix jobs/round32_p2_stage2b_r3_tests jobs/round32_p2_stage2b_tests jobs/round32_p2_stage2b_tests_a7 jobs/round32_p2_wiring 
2. Untracked test scratch committed nowhere, under `notes/decisions/rust_port/round32/facts/`: the
   `p2s1_cr_sol3/{copy-dest-*,copy-source-*,publish-interrupted-*,moved-cache-*,transient-out-*,pytest.qcucD0}`
   folders and `p2s2a_cr_sol2/pytest/` (about 40 MB; `git status` lists 102 untracked paths, all of this kind).
3. `~/personal_projects/balatro_rl/jobs/round32/gate` (4.1 GB; clean job copy of the replay-gate run, whose output is
   in `runs/round32_phase2/gate`).
4. `runs/round32_phase2/mac_record/` and `runs/round32_phase2/mac_b_record/` (53 MB; copies of Mac record files that
   are also in `mac_b/`, or of the unused first Mac record).

**Mac**
5. `jobs/round32/run`, `jobs/round32/analysis` (4.4 GB each; Phase 1 job copies, clean) and `jobs/round32_p2/run`,
   `jobs/round32_p2/tmp` (4.4 GB and 41 MB; Phase 2 job copy, clean).
6. `runs/round32_phase2/mac/` (52 MB; the first Mac record and units, written before the host-name change, never used
   for a launch; no ledger, no games).
7. `archive/round24/replay_c2/exits/` and `exits.SHA256SUMS` (14 MB; copied to the Mac on 25 Nov only so the launch
   tests could run there; the original stays on Linux).

Before removing any item, the remover checks it against `notes/decisions/disk/backup/` and the step manifests so no
last copy goes. None of the items above is a last copy of a model or a raw result.

## Disk report (Linux, 26 Nov, before removals)

`scripts/disk_report.py`: job copies (`jobs/`) 17.09 GB in 342,599 files; 148.5 GB free of 501.8 GB.
