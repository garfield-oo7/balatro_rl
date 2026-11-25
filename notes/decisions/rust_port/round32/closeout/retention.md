# Round 32 retention and storage (close-out, 26 Nov 2026)

Protocol step 7. Nothing here has been removed or moved. The removal list at the end waits for the owner's approval.

## Kept (both machines hold a copy, sha256 checked)

Paths are under `~/personal_projects/balatro_rl/` on both machines.

| What | Path | Size | Where |
|---|---|---:|---|
| Phase 1 OUT (capture store, acceptance ledger) | `runs/round32_phase1/phase1_mac/` + `phase1_mac.SHA256SUMS` | 426 MB | Mac original, Linux copy |
| Phase 1 results v1 and v2, identity runs (Linux and Mac), host ledgers, launch scripts and logs, saved smokes | `runs/round32_phase1/` (everything else) | about 75 MB | both; 211 Mac-only and 37 Linux-only files cross-copied 26 Nov, sha256 match |
| Phase 2 Mac record, units, timing, D log, ledger prefix, scoring run | `runs/round32_phase2/mac_b/` + `mac_b.files`, `mac_b.SHA256SUMS` | 128,839,403 bytes (about 129 MB; `du` shows 125M) | Mac original, Linux copy (sha256 all OK) |
| Superseded first Mac record (host-name evidence) | `runs/round32_phase2/mac/` (Mac), its provenance files in `runs/round32_phase2/mac_superseded/` (Linux) | small | both |
| Phase 2 Linux record and units, replay-gate output, estimate | `runs/round32_phase2/{linux,gate,phase2_estimate.json}` | 52 MB | Linux original, Mac copy (13 files, sha256 match) |
| Committed results | `notes/decisions/rust_port/round32/results/` (phase 1 v2 result, Phase 2 estimate gz, rule tables, sha256 lists), `data/round32_phase2_rule_table.tsv` | small | git |

**Not moved to `archive/round32/`.** The campaign records and the Phase 1 result pin absolute paths under `runs/`
(the loader re-checks them), so moving the kept folders would break a reproduction from the records. Recommendation:
keep them in place under `runs/`. Moving them is the owner's call.

## Proposed removals (owner approval needed; nothing removed yet)

Revised 26 Nov 2026 after the trail review (`advisor/round32_trail_review_sol.md`). All items are scratch: test temp
folders, review scratch, clean exports for reproduction checks, job copies, and superseded copies.

**Per-file check before any removal.** A clean `git status` says nothing about ignored files. Before removing a job
copy, list `git status --porcelain --ignored` in it; every ignored file other than `__pycache__/` must have a
same-sha256 copy outside `jobs/` (the home checkout, `archive/` or `runs/`), or the copy is not removed. The trail
review already matched the three model ZIPs in the Mac Phase 1 job copy to `archive/jru/shop20_work/run/runs/
jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip` and its three manifests to their shop19 archive
counterparts. Check also `notes/decisions/disk/backup/` and the step manifests so no last copy goes.

**Linux**
1. The worktree's `jobs/` folders (17.1 GB; test basetemps, review scratch, three 4.1 GB `git archive` exports),
   one by one under the per-file check.
2. Untracked probe temp folders under `notes/decisions/rust_port/round32/facts/`: all 100 untracked folders in
   `p2s1_cr_sol3/` (made by Sol's stage 1 r3 probes; 13 name families plus one pytest temp: copy-dest, copy-source, foreign, keep-known,
   missing-buy-kind, missing-capture, missing-eval, moved-cache, publish-interrupted, receipt-failure,
   recoverable-invalid, short-pairs, transient-out; and pytest.qcucD0) and `p2s2a_cr_sol2/pytest/` (about 40 MB).
   The committed files in those folders stay.
3. `~/personal_projects/balatro_rl/jobs/round32/gate` (4.1 GB; job copy of the replay-gate run, output kept in
   `runs/round32_phase2/gate`), under the per-file check.
4. `runs/round32_phase2/mac_record/` and `mac_b_record/` (53 MB; copies of Mac record files also in `mac_b/` and in
   `mac_superseded/`).

**Mac**
5. `jobs/round32/run`, `jobs/round32/analysis` (4.4 GB each; Phase 1 job copies) and `jobs/round32_p2/run`,
   `jobs/round32_p2/tmp` (4.4 GB and 41 MB; Phase 2 job copy), under the per-file check.
6. From `runs/round32_phase2/mac/` (the first Mac record, written before the host-name change, never used for a
   launch; no ledger, no games), only `units.json` (53 MB; identical to `mac_b/units.json` apart from the random routing
   tokens). Its provenance files stay on the Mac and are copied to Linux `runs/round32_phase2/mac_superseded/`
   (`campaign.json`, `capture_index.json`, `units_step.exit`, `units_step.out`, `units_summary.json`; sha256 match).
7. `archive/round24/replay_c2/exits/` (14 MB; copied to the Mac on 25 Nov so the launch tests could run there; all 450
   files match Linux by path and sha256). `exits.SHA256SUMS` stays as the transfer evidence.

## Disk report (Linux, 26 Nov, before removals)

`scripts/disk_report.py`: job copies (`jobs/`) 17.09 GB in 342,599 files; 148.5 GB free of 501.8 GB.
