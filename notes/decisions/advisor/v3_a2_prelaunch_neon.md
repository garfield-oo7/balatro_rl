# A2 council step 3 (pre-launch check): Gemini 4 Neon, thought level high, 14 Dec 2026

Saved by the coordinator from the delegate's final message (wording kept, lightly shortened). Reviewed 421a47e1 and
the job copy at 122e562e. Its answer was complete at 17:01 SGT, but one of its read-only commands (`cat $(ls -t
.../jobs/v3a/run/logs/gate_a6* ...)`) found no file under zsh and left `cat` reading stdin, so the thread stayed
"waiting"; the coordinator stopped that `cat` at 17:31 SGT and cancelled the extra turn it started.
Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

## Verdicts
1. **Step-1 blockers and rewrite audit:** all step-1 blockers are fixed and no new blocker was introduced: macOS /bin/bash 3.2.57 behaviour, `pgrep -f` ERE patterns, process-group isolation, IST to SGT absolute `night_times`, verified-resume walk, sticky `guard.STOPPED`, bounded evaluations, `caffeinate -i` + launchd plist, and next-morning re-install all check out (one minor `pgids()` omission in `guard_v3a2.sh`).
2. **Job copy and native build:** clean and right for A2: detached HEAD 122e562e (pushed on `origin/v3-a2-run`), porcelain 0, no `.git/worktrees`, editable `.venvs/py-v3a2` pointing solely into `jobs/v3a2/run/native` (2b80ad25…, v2_digest 72f24886…, jackdaw 0.2.3 official, cb107f4), and `.venvs/py-v3` untouched (d8ebfb0f…).
3. **Anything left that would cost night 1 or night 2:** no code or script blockers; operationally the Mac was on battery (87%), so AC with the lid open before install through 08:00 SGT is the remaining gate.
4. **Smoke pass criteria:** adequate with minor tightenings.

## Blockers
None.

## Other findings
1. **`guard_v3a2.sh` omitted the own-PGID exclusion** (`guard_v3a2.sh:13` vs `supervisor_v3a2.sh:22-23`). The guard runs in the supervisor's PGID. If `stop()` fires in the fork-to-`setpgrp` window of `launch()`, `pgids()` would include its own PGID and kill the guard and supervisor. Low probability, and `guard.STOPPED` is written first; adding `me=...` and `grep -vx "$me"` closes it.
2. **Smoke pass criteria and wording** (`night_plan.md:74-78`). A young greedy policy may take no SkipBlind or RedeemVoucher in 10 games, in which case `summary.json` omits those keys; check `results.json` `mech` rows instead. Check before launch: `ref_overflow_total=0`, `subsampled_total=0`, no nan/inf or Traceback; `native_dirty` and `scripts_dirty` false, v2_digest 72f24886…, joker layer ao1, norm_reward gamma 0.99 in the manifest; verified `artifacts.jsonl` lines for the checkpoint zip, resume bundle and final. Literally appending `--run-name v3a2_smoke` leaves `--run-name v3_0_short_s1` in argv, which matches `COPY`; strip the first name, and run with `TZ=Asia/Singapore`.
3. **Minor evaluation edge cases** (`supervisor_v3a2.sh:78,103-118`). A night that starts with three verified finals enters the evaluation without an `on_ac` check (mitigated by the installer's battery refusal); a failed or cut-off curve still ends with `supervisor done` (the failure line is logged just above it).

## What was checked
All files in `notes/decisions/v3/ablation_a2/`, the step-1 reviews and both diffs; trainer and evaluator contracts (`v3_train.py`, `train_ppo_baseline.py`, `balatro_wrappers.py`, `v3_eval.py`, `rust_shop_panel.py`, `MaskablePPO.learn` for `remaining <= 0`, Ablation A's real log and `artifacts.jsonl` formats). Direct /bin/bash 3.2.57 checks: `bash -n`; `set -euo pipefail` sourcing `env.sh`; `date -j [-v+1d] -f` with TZ (including year rollover); `stop_deadline("07:40")`; `pgrep -f` ERE `( |$)` and `[123]`; `caffeinate -i` exit codes; `wait` after `kill -0`; `pmset | grep -m1` under pipefail (0/30 failures); awk scientific notation; `ps -o comm=` for the venv python; every binary in the plist PATH; `recipe_args 1` against `ABLATION_A2`. Job copy: HEAD, porcelain, `native_dirty`, `scripts_dirty`, no `.git/worktrees`, size 1.72 GB, build log, every `.pth`, module sha256s, `machine.py`, `pmset`, swap, `memory_pressure` (79% free), launchd (not loaded), no A2 processes. Could not check: live install, bootstrap/bootout, the dry run, the smoke, a real overnight stop and resume.

## Score
**9/10** for "ready to launch tonight after a passing smoke and the owner's approval". 10/10 with the guard's own-PGID filter, the smoke checked against the tightened list, and AC power with the lid open at install.
