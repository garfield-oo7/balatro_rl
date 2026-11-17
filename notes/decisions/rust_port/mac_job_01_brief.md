# Mac job 01: rerun Stage 0 round-2/3 batches on the MacBook and compare with Linux (cross-machine check)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port. Coordinator worktree (Linux, read-only for you except the
output folder below): `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Do not start sub-agents. No
commits, pushes, installs.

## The Mac

- Reach it with `ssh mac` (key login; Darwin arm64, 15 cores, 24 GB). Read `notes/decisions/rust_port/mac_setup.md`.
- Its copy of this folder is `~/jru/port/notes/decisions/rust_port/` (rsynced at the commit in `~/jru/port/COMMIT`).
  Venvs: `~/.cache/jdvenvs/py-42404f6`, `py-rust023` (symlink to `~/jru/venvs`). Walk tapes unzipped at
  `/tmp/jru/wb/w7001xx.jsonl`. Frozen checkout: `~/.t3/worktrees/balatro_rl/pre-rust-port` (symlink).
- Write on the Mac ONLY under `~/jru/` and `/tmp/jru/`. Never touch `~/personal_projects/balatro_rl` or its `.balatro`.
- Up to 6 Mac cores at once (several independent batches in parallel, `OMP_NUM_THREADS=1` each). Run long jobs inside
  `nohup ... &` with logs under `~/jru/mac_job_01/`, so a dropped connection does not kill them.
- Never use game seeds 100000-100299 or 200000-200029.

## Task

On the Mac, in copies of the folders under `~/jru/mac_job_01/` (copy `stage0/x`, `stage0/readers` there first, so the
rsynced originals stay clean), rerun:
1. `x`: `./run_batch.sh 16 r2` and `./run_batch.sh 16 r3` (then `python3 tally_r3.py out/n16/seq7001*_r3.rs.log`).
2. `readers`: `./run_dv.sh 700103 700104 700105`, `./run_sb.sh 700103 700104 700105`, `./run_swap.sh`.
Scripts may pin CPUs with `taskset`, which macOS lacks: if so, run the commands without it (make a local shim or edit the
copies), and say what you changed.

Compare every result file with the Linux copies in the coordinator worktree (`stage0/x/out/batch_r2_n16.txt`,
`tally_r3_n16.txt`, `out/n16/*_r2*/r3*` logs; `stage0/readers/out/*`), ignoring timing lines. Report identical / differs
per file, with the first differing line if any. Record wall time per batch on the Mac.

## Output

Copy the Mac logs back to `notes/decisions/rust_port/mac_jobs/01/` on Linux (rsync from the Mac) and write
`notes/decisions/rust_port/mac_jobs/01/report.md` (if the harness refuses the report, put it in your final reply).
Final reply: a 10-line summary.
