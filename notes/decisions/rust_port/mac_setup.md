# The MacBook as a second worker for the port (set up 9 Nov 2026)

Reached from the Linux box with `ssh mac` (`~/.ssh/config`: Tailscale 100.81.143.41, user garfield007; key login).
MacBook: Darwin arm64, 15 physical cores, 24 GB, 926 GB disk (701 GB free); idle when set up (load 1.5 background).

**Nothing in the Mac's own checkout is touched.** `~/personal_projects/balatro_rl` (branch `exp/run04-run05-5M`,
clean) and its `.balatro` venv stay as they are until Stage 6. The port lives in a scratch area:

| Path on the Mac | What |
|---|---|
| `~/jru/wheel023/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl` | official release wheel, sha256 `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1` (downloaded independently on both machines, equal; the release publishes no digests). The Linux wheel re-downloaded matches the plan's `07d093d1...` |
| `~/jru/venvs/py-rust023` | Python 3.13 (uv), jackdaw 0.2.3 from that wheel, numpy 2.5.4, gymnasium 1.4.0 |
| `~/jru/venvs/py-42404f6` | Python 3.13, jackdaw @ 42404f6 (same git pin as `requirements.txt:9`) + the frozen checkout's requirements (torch 2.14.1, sb3-contrib 2.9.0) |
| `~/jru/pre-rust-port/` | rsync copy of the frozen checkout's `scripts/` and `requirements.txt` (tag `pre-rust-port` = 38087c5) |
| `~/jru/port/notes/decisions/rust_port/` | rsync copy of this folder (commit in `~/jru/port/COMMIT`) |
| `~/.t3/worktrees/balatro_rl/pre-rust-port` | symlink to `~/jru/pre-rust-port` (the scripts expect that path); remove with the rest of `~/jru` when done |

Code moves by rsync only: the port branch is not pushed (owner rule 9). Refresh before a Mac batch:
`rsync -a --exclude=__pycache__ notes/decisions/rust_port mac:jru/port/notes/decisions/` (and the frozen scripts if
they change, which they should not).

## Cross-machine check (prototype, 9 Nov)

Same inputs on both machines, 8 parallel processes on the Mac:
- 42404f6: all 43 walk tapes regenerated on the Mac equal the Linux tapes (sort ids compared by rank): **43/43**.
- Rust 0.2.3: the transfer-step difference aggregates over the 43 tapes: **43/43** identical; the per-seed summaries
  including the native lockstep's first difference: **43/43** identical (3 Linux logs were first stale from the run
  before the blind-select ignore rule; rerun, identical).
- Wall time on the Mac: 2 s per side for all 43 seeds (8 processes).

This is early evidence for Stage 4's "provenance verified on both machines; a representative parity subset on the
MacBook"; Stage 4 repeats it on its own fixtures. Until then the Mac runs port diagnostics and parity batches only; no
training (owner rule 7: training only through per-experiment pre-registration).

## Added 9 Nov, 03:20 SGT (owner: Mac available all day)

- `~/.cache/jdvenvs` on the Mac is a symlink to `~/jru/venvs`, so scripts that hardcode `~/.cache/jdvenvs` run unchanged.
- `/tmp/jru/wb/` on the Mac holds the 43 walk tapes unzipped from `stage0/walks/tapes/` (regenerate after a reboot).
- How work reaches the Mac: a helper thread on this box (T3 `delegate_task` or Agent) drives it over `ssh mac`, runs
  batches under `nohup` with logs in `~/jru/<job>/`, and rsyncs results back to `notes/decisions/rust_port/mac_jobs/`.
  The Mac's own T3 server (`~/.t3`, `t3 serve`) is a separate environment that this box's T3 tools cannot address, so
  threads run here and the work runs there.
- Mac job 01 (cross-machine rerun of the Stage 0 round-2/3 batches): brief `mac_job_01_brief.md`.

## Added 9 Nov, 15:35 SGT: Stage 2 gate on the Mac

- `mac_gate.sh 8` at mirror commit 85c7c28 (scripts and tests identical to 0f7f078, the Linux gate run): **440 passed,
  0 failed, 0 skipped**, plus `check_convert` 7 passed. The same totals as Linux, with no machine-specific failures.
- Wall time about 1 m 45 s on 8 shards, against about 13 min on one Linux core.
- `/tmp/jru` on the Mac is a symlink to `~/jru/tmpdata`, which survives a reboot; the script recreates the link.
