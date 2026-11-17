# Mac job 01: Stage 0 round-2/3 batches rerun on the MacBook, compared with Linux (9 Nov 2026)

Brief: `../../mac_job_01_brief.md`. Helper: Opus 5.5, no sub-agents, no commits.

## Result

**Every rerun result matches the Linux copy.** All 52 log and stdout files (6 batch stdout, 22 `x` logs, 24 `readers` logs) are identical once the timing tokens
are ignored. The 23 data dumps are identical too, apart from the per-board `py_seconds` timing field in the 11
`x/` dumps. The only line that is not a timing value is the `DONE` at the end of the Linux `swap_batch.txt`. It
comes from whatever wrapper captured the Linux run, because `run_swap.sh` never prints it. The three result lines
above it are identical.

## Inputs (checked before the run)

- The Mac's port copy is at commit `40a29af`. `stage0/` last changed at `a3190bf`, and the sha256 of every `x/*.py`,
  `x/*.sh`, `readers/*.py` and `readers/*.sh` is equal on both machines.
- The walk tapes `/tmp/jru/wb/w700103..w700108.jsonl` have equal sha256 on both machines.
- Venvs: the Mac `~/.cache/jdvenvs/py-42404f6` and `py-rust023` from `mac_setup.md`. `tally_r3.py` uses only the
  standard library, so it ran under the Mac's system `python3` (3.9.6).

## What was changed to run on macOS

- **Copies**: `rsync` of the whole `~/jru/port/notes/decisions/rust_port/stage0/` to `~/jru/mac_job_01/stage0/`,
  without `x/out`, `readers/out` and `__pycache__`. The whole tree is needed because the scripts import
  `canon`, `board`, `convert`, `upstream_0ca1802/` and `i/` from `stage0/`. The rsynced originals were not touched.
- **taskset**: `run_dv.sh`, `run_sb.sh` and `run_swap.sh` pin to core 3 with `taskset -c 3`, and macOS has no
  `taskset`. The scripts were not edited. A shim `~/jru/mac_job_01/bin/taskset` (copied here as `bin/taskset`)
  drops the `-c LIST` argument and runs the command without pinning. `run_job.sh` puts the shim first on `PATH`.
  `run_batch.sh` does not use `taskset`.
- `readlink -f` works on this macOS (Darwin 27), so the scripts' `$H` resolved correctly.

## Wall time on the Mac

The five batches ran at the same time under `nohup`, one process each with `OMP_NUM_THREADS=1`, so they shared the
Mac. These times do not compare with the Linux timing lines in the reference files.

| Batch | Command | Wall s | rc |
|---|---|---:|---|
| x r2 | `./run_batch.sh 16 r2` | 28 | 0 |
| x r3 | `./run_batch.sh 16 r3` | 145 | 0 |
| x tally | `python3 tally_r3.py out/n16/seq7001*_r3.rs.log` (after r3) | <1 | 0 |
| readers dv | `./run_dv.sh 700103 700104 700105` | 133 | 0 |
| readers sb | `./run_sb.sh 700103 700104 700105` | 39 | 0 |
| readers swap | `./run_swap.sh` | 17 | 0 |

Start 03:15:26 Mac time (+08). The last batch finished at 03:17:51.

## Per-file comparison

The method is in `compare.py`. A timing token is a number followed by `s` or `ms`, optionally with a `/unit`. The
raw `diff` of every log is in `rawdiff.txt`. Every raw-differing line pairs with its Linux line once the timing
tokens are masked. The masked tokens sit only in `Valuation._eval; Ns`, `total Ns`, `samples N  Ns  N s/sample`
and `previews N  Ns  N ms/preview`. The full output is in `compare_out.txt`.

**Batch stdout** (Linux `stage0/x/out/` or `stage0/readers/out/` against Mac `logs/`)

| File | Verdict |
|---|---|
| `batch_r2_n16.txt` | identical (timing masked; 32 of 84 lines differ in timing only) |
| `batch_r3_n16.txt` | identical (timing masked; 115 of 335 lines) |
| `tally_r3_n16.txt` | identical (raw); "105 boards: 15120 hands, 5040 round ends, 1680 samples / all equal" |
| `dv_batch.txt` | identical (raw) |
| `sb_batch.txt` | identical (timing masked; 6 of 6 lines) |
| `swap_batch.txt` | lines 1-3 identical. Linux has a 4th line `DONE` that `run_swap.sh` does not print (a Linux wrapper artefact) |

**`x/out/n16/` logs**: 22 files, all identical once timing is masked. For each `.py.log`, every line carries timing.
For each `.rs.log`, only the closing `samples N  Ns  N s/sample` line differs.
Files: `seq7001{03,04,05,06,07}_r3.{py,rs}.log`, `seq700103_readers16`, `seq700105_readers16`,
`seq700107_readers15`, `seq700104_sixth`, `seq700106_cloud9`, `seq700105_license16` (`.py.log` and `.rs.log` each).

**`readers/out/` logs**: 24 files. 15 are identical raw: `debuff.{py.log,rs.txt}`, `dv70010{3,4,5}_more.py.log`,
`sb*_{full,thin}.py.log` (6), `swap_{look,disc}.{py.log,rs.txt}`. 9 are identical once timing is masked, with
only the closing `previews ...` line differing: `dv70010{3,4,5}_more.rs.txt` and `sb70010{3,4,5}_{full,thin}.rs.log`.
These include the 2 known mismatch boards per sb file, which are the same on both machines.

**Dumps** (compared on Linux. Mac copies are in `/tmp/jru/mac_job_01/` and were not committed, because of their size)

| Dumps | Verdict |
|---|---|
| `readers/out/*.jsonl` (12: debuff, dv x3, sb x6, swap_look, swap_disc) | identical (raw) |
| `x/out/n16/*_{r3,readers16,readers15,sixth,cloud9,license16}.jsonl.gz` (11, Linux gunzipped) | identical except the `py_seconds` field (Python-side wall time) on every board line. No other field differs |

## Not in this job

The following Linux files were made by other scripts or rounds and were not rerun: `x/out/` `batch_n4/n16`,
`controls_*`, `coverage_n16.txt`, `fire_r3_n16.txt`, `probe_stencil2_r3.rs.log` and the round-1 `n16/seq7001NN.*`.
In `readers/out/` the same applies to `bull_gate_all.txt`, `fire_check.txt`, `copied_from.sha256` and
`readers_files.sha256`.

## Files here

`logs/` holds the batch stdout, `*.time` (wall time and rc) and `tally_r3_n16.txt`. `x_out_n16/` and `readers_out/`
hold the Mac `.log` and `.txt` files. Also here: `bin/taskset` (shim), `run_job.sh` (launcher), `compare.py`,
`compare_out.txt` and `rawdiff.txt`. The scratch on the Mac is under `~/jru/mac_job_01/`. Nothing outside `~/jru/`
or `/tmp/jru/` was written.

**Gitignore caveat.** The repo's `.gitignore` line 5 (`logs/`) and line 10 (`*.log`) hide all of `logs/`, all 22
files in `x_out_n16/` and the 12 `.log` files in `readers_out/`. They exist only in this worktree (and on the Mac)
unless the coordinator force-adds them (`git add -f`) or renames `logs/`. The verdict does not depend on them:
`compare_out.txt`, `rawdiff.txt` and the wall-time table above keep the evidence in tracked files.
