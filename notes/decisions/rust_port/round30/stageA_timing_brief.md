# Round 30 council brief: Stage A timing after a battery pause (timing only; r1)

**Goal.** Round 30 (DC) sizes Stage B from Stage A (plan `rust_port/round30_plan.md` v4 section 7.6, as amended by
`round30/amendment_A1.md`). Stage A's games are done and valid to the extent known (copied, sha256 checked), but the
run-once checker `scripts/round30_check.py stage-a` has **not** been run. A battery pause put about 5,764 s into the
per-game timing of 12 treatment games. Decide how Stage A's timing inputs enter the sizing record before the run-once
check, so that the 7.6 region (launch / council / stop) is not decided by a power artifact.

## What happened (facts; each checkable)
- Stage A ran on the Mac at run head `d75ca286b` (code head `a821a5a2b`), W = 12, `--chunks 12`, launcher
  `round30/stageA.sh` (sha256 654c42e4, commit 31f22b76f). Status log: `jobs/round30/from_mac/out/stageA_status.txt`
  on Linux (copied from the Mac).
- 07:46:33Z stageA_treatment started. **08:21:35Z the launcher paused it** (`kill -STOP` of the job's process group,
  the Mac on battery; AGENTS.md power rule; no owner permission to run on battery). **09:57:39Z resumed** on AC
  (`kill -CONT`). Pause = 5,764 s. The launcher polls every 60 s, so up to 60 s of play ran on battery before the stop
  (that is real compute time).
- Per-game `seconds` in each checkpoint line is `time.perf_counter()` wall time around the game
  (`scripts/rust_shop_panel.py:481`). A stopped worker's game therefore includes the pause.
- `stageA_timing.txt` (launcher): treatment start 1795419993, end 1795431522, paused 5764; skip 1795431526-1795431946,
  paused 0; rerun 1795431947-1795432367, paused 0. `stageA_wall.txt`: wall_seconds 12374, active_hours 1.8361.
- Treatment, 533 games: sum of seconds 134,424, mean **252.2**. Exactly **12 games** (one per worker) exceed the pause,
  with 5,809.6-6,002.4 s; minus 5,764 they are 45.6-238.4 s. All other 521 games are at most 332.5 s (mean 121.9).
  With the pause subtracted from the 12: sum 65,256, mean **122.4**. The 12 keys (copy, deal, part, seconds):
  s1 980170 p1 5850.9; s1 980266 p2 5997.4; s1 980485 p4 6002.4; s1 980708 p7 5848.8; s1 980776 p8 5891.0;
  s1 980844 p9 5824.7; s2 980012 p0 5945.8; s2 980067 p1 5955.2; s2 980162 p2 5898.1; s2 980243 p3 5925.7;
  s2 980350 p4 5809.6; s2 980433 p5 5982.1.
- Skip check (30): mean 119.0, no game spans the pause. Control rerun (36): mean 98.8, none spans.
- No Mac sleep: caffeinate -i ran; every spanning game is longer than the pause by 46-238 s (if the clock had stopped
  during sleep, some would be shorter than the pause).

## How the inputs enter the sizing (frozen 7.6)
T(N) = [3·N·c + N·q_buy·t + N·q_skip·u + 6·M(N)·c0] × f / (12 × 3600). The checker sets
`t = mean(treatment seconds)` (`round30_check.py:1352`) and `f = max(1.42, wall × 12 / summed seconds)`
(`:1170`, `:1354`). c, c0 come from the archive (clean), u from the skip check (clean), the rerun ratio from the rerun
(clean).
- **f is 1.42 under every consistent choice:** wall 12,374 with raw seconds gives 1.049; wall 6,610 (active) with
  corrected seconds gives 1.096; both below the 1.42 floor. (Inconsistent pairings give 0.56 or 2.05.)
- **t is the only input at stake:** 252.2 (pause in) vs 122.4 (pause out). The difference adds about
  N × 1.38 × 129.8 × 1.42 / 43,200 ≈ 0.0059 h per offered deal to T: about +4.1 h at N = 700, +5.0 h at N = 850,
  +8.4 h at N = 1,450. That can move a schedule from launch to council (16 h line) or from council to stop (30 h line).
- `--active-hours` (S3, 4 h): 1.84 h; clear either way.

## Options
- **(A) Amend, then run the check once.** A small checker change (not in `native/` or `V2_SOURCES`, so allowed on
  round30): `stage-a` takes the launcher's pause record (`--pause` with start/end and its source file's sha256, or the
  timing file) and subtracts the pause from exactly the treatment games whose checkpoint seconds exceed it, at most one
  per worker part; `--wall-seconds` = active wall 6,610. The sizing record logs raw and corrected t, the 12 keys and the
  pause. Built by an Opus child with a failing-first test, one fresh Sol code review; the checker still binds
  `--build-head d75ca286b` (the outs' manifests), so no game is replayed. A dated amendment A2 states it before the run.
- **(B) Run the frozen checker unchanged** (t = 252.2, f = 1.42). Overstates T, so it errs toward council/stop. No
  amendment.
- **(C) Exclude the 12 games from t** (mean 121.9 over 521). Simpler than (A) but length-biased: a game in flight at a
  random instant is longer than average, so dropping them lowers t a little.
- **(D) Replay the 12 games** on the Mac into a new out for timing only. Costs ~5 min; adds a timing-only out the
  frozen checker does not read.

## Questions
1. Which option, and why? If (A) or (C): the exact rule (which games, which pause bounds, ± 60 s handling).
2. Does the change need any other guard (for example, require that the corrected seconds of each spanning game be
   positive and within the range of the clean games; fail closed if the pause record and the checkpoint lines disagree)?
3. Anything in the facts above you cannot reproduce?

## Limits
Read-only: no code edits, no runs of `round30_check.py stage-a` (it is computed once and would expose W_A), no games.
At most 2 cores of small diagnostics. **Read only timing fields** (`seconds`, `row.seed`, part file names) of the Stage A
outs under `~/personal_projects/balatro_rl/jobs/round30/from_mac/out/`; never read blinds, wins, bosses or anything
that gives W_A (plan 7.4: W_A is never read in a sizing or council decision). Write your answer to the output path you
are given: first line `AGREE <option>` or `DISAGREE`, then the reasons and any required text.
