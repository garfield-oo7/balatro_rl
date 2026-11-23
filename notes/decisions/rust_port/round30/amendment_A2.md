# Round 30 amendment A2: Stage A timing after the battery pause (23 Nov 2026)

Amends the frozen plan `rust_port/round30_plan.md` v4 (sha256 8484b832…) as amended by A1 (`round30/amendment_A1.md`,
sha256 33b514f4…). It changes how Stage A's measured timing enters the 7.6 sizing record. Nothing else changes: the
rule, eligibility, gates, measures, stop rules, the sizing formula, the region thresholds, routes and deal permissions
stay as frozen. Written and committed before `round30_check.py stage-a` runs (the check has not run; no Stage A outcome
has been read).

**Council:** Sol (gpt-6.2-sol, xhigh, priority) AGREE A and Opus (claude-opus-5-5, high) AGREE A in round 1
(`advisor/round30_timing_{sol,opus}_r1.md`; brief `round30/stageA_timing_brief.md`). This text is the union of both
seats' required rules; where they differ, the stricter rule applies.

## Why
Stage A ran on the Mac at run head `d75ca286b`, W = 12. At 08:21:35Z the Mac went on battery and the launcher
(`round30/stageA.sh`, sha256 654c42e4) stopped the treatment job's process group (`kill -STOP`), as the AGENTS.md
power rule requires; at 09:57:39Z it resumed on AC (`kill -CONT`). Pause P = 5,764 s. Per-game checkpoint `seconds` are
`time.perf_counter()` wall time (`rust_shop_panel.py:481`), so the 12 games in flight (one per worker) carry the
pause: 5,809.6-6,002.4 s against at most 332.5 s for the other 521. Uncorrected, t = 252.2 s against 122.4 s
corrected, which adds about 0.0059 h per offered deal to T(N) (+4.1 / +5.0 / +8.5 h at N = 700 / 850 / 1,450) and can
move the 7.6 region. The plan's hour lines are in active Mac hours (the launcher already takes the pause out of S3's
active hours), so stopped time inside `t` is a unit error, not a conservative choice. The Mac did not sleep (`pmset -g
log`: no Sleep, Wake or DarkWake events 15:00-19:59 SGT; the launcher ran under `nohup caffeinate -i`).

## A2.1 The pause correction (rule)
Inputs: the launcher's `stageA_timing.txt` (fields: name, start, end, paused seconds; sha256
`ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9`) and `stageA_status.txt` (sha256
`bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050`), copied from the Mac with the outs, passed to
`stage-a` as `--timing FILE --timing-sha256 SHA --status FILE --status-sha256 SHA`. The checker compares each file's
bytes with its sha256 and with these pinned values.

(a) **Record checks.** P is the 4th field of the `stageA_treatment` row (5,764). The `stageA_skip` and `stageA_rerun`
rows show 0 paused seconds. The status file holds exactly one `PAUSED stageA_treatment` line and exactly one
`RESUMED stageA_treatment` line, and no pause line for any other job. Their UTC timestamps (08:21:35Z and 09:57:39Z)
lie strictly inside the treatment row's start-end interval and differ by P within 2 s.

(b) **Spanning set.** The spanning games are the treatment checkpoint lines whose `seconds` exceed P. They must be
exactly these 12 (copy, deal) keys: copy 1 deals 980170, 980266, 980485, 980708, 980776, 980844; copy 2 deals 980012,
980067, 980162, 980243, 980350, 980433. Each comes from a distinct part file (full file name, copy included). The skip
and rerun samples hold no line over P.

(c) **Bounds.** Every other treatment game has `seconds` < P / 2. Each corrected value `seconds - P`, at full
precision, is positive, finite and within the range (minimum to maximum) of the 521 unaffected treatment games. The sum
of the 12 corrected values is at most 12 × (P + 1). All 533 treatment timings are present, positive and finite (the
frozen timing gate).

(d) **Downstream use.** For the 12 games the corrected seconds replace the raw ones everywhere downstream: `t` (over
all 533 games), the 7.4 timing quantiles, and the summed seconds of the wall factor. Every other game, and the skip
and rerun samples, use the raw seconds. No ±60 s tolerance: subtract exactly P (the battery play before the STOP, 8-35
s by the Mac's power log, was real compute and stays in).

(e) **Wall.** The wall is the active wall from the same timing file: last end - first start - the total paused
seconds = 12,374 - 5,764 = 6,610 s. The checker derives it from the file and refuses a `--wall-seconds` that differs
(the thread passes `--wall-seconds 6610 --active-hours 1.8361`). Active hours are cross-checked as the active wall /
3600. f = max(1.42, 6,610 × 12 / summed corrected seconds) = max(1.42, 1.0959) = 1.42.

(f) **Log.** The readout and the sizing record log: both files' sha256, P, the pause bounds, raw and active wall, the 12
keys with raw and corrected seconds, raw and corrected `t`, both summed-seconds totals, both measured wall factors and
f. As a disclosure line only, they also log T(N_sized) and the region computed with the raw `t`; the corrected inputs
govern.

(g) **Failure.** Any failure of (a)-(e) is a `Refused` raised before any readout or sizing file is written, so the
run-once is not spent. It is never a gate failure (INVALID EVIDENCE). It goes back to the council with the discrepancy.

## A2.2 Build and binding
- The change lives in `scripts/round30_check.py` (stage-a) and its tests only; no file under `native/`, no `V2_SOURCES`
  file, nothing on the play path. Built by an Opus 5.5 high child (pstack poteto-mode) with failing-first tests on
  synthetic checkpoint lines only (never Stage A data): a clean correction; a key outside the 12 over P; two spanning
  games in one part; a game between P/2 and P; a non-positive or out-of-range correction; a mismatched
  `--wall-seconds`; a status file with two pause pairs; a non-zero skip or rerun pause; a sha256 mismatch; raw and
  corrected `t` both in the record. One fresh Sol code review (read-only).
- The Stage A manifests bind `git` = d75ca286b and `code` = {dc_rule_sha256, recorder, v2_digest}; they do not hash
  `round30_check.py`. The check runs from a copy at the reviewed checker commit with `--build-head d75ca286b`. The
  sizing record binds `build_head` d75ca286b, so Stage B still plays at d75ca286b (`rust_shop_panel.py` checks
  `build_head == --round30-head`). The checker commit is logged in the stage-a row.
