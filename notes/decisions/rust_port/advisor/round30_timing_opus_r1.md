AGREE A

# Round 30 Stage A timing council, Opus seat, r1

Seat: Opus 5.5 (claude-opus-5-5, high). Brief: `round30/stageA_timing_brief.md` at round30 head 73cd9a583. Read-only.
I read only `seconds`, `row.seed` and the part-file names of the Stage A outs. I also read the manifests' `git` and
`code` keys and the launcher's timing and status files. I read no blinds, wins, bosses or W_A input. I did not run
`round30_check.py stage-a` and played no games.

## 1. Option (A), and why

1. **The plan's hour lines are in active Mac hours.** Plan v4 line 24: "Power ... within 16 active Mac hours". S3 is
   in active hours, and the launcher already takes the pause out of them (`active = (wall - paused) / 3600`). T(N)
   is compared with those lines. A worker stopped by SIGSTOP does no compute, so 5,764 s of stopped time inside `t`
   is a unit error. (B) is therefore not a conservative choice. It would let a power-rule artifact (t = 252.2
   against 122.4, +4 to +8.5 h of T) decide launch, council or stop.
2. **(A) keeps the plan's definition.** `t` stays "the Stage A mean over treatment games" over all 533 games, with
   each game's measured compute. The correction subtracts a recorded quantity, the launcher's own pause total. It
   uses no estimate and no outcome field. The decision is made before the checker runs, and the corrected value
   does not depend on any result.
3. **(C) needs the same checker change and amendment as (A)**, because the spanning games must still be found. It
   discards 12 real games and is length-biased. I checked the bias: the 521 clean games have mean 121.87 s and sd
   61.73 s, so a game in flight at a random instant has expected length mean + var/mean = 153.1 s. The 12 corrected
   values average 147.0 s (se 19.5). That matches the length-biased expectation. It shows the resume added no
   visible penalty and that (C)'s bias is real, though small (121.87 against 122.43). (C) is acceptable only as
   a fallback if (A)'s build fails review. It is not simpler.
4. **(D) brings no gain.** It plays new games on the play path. The 12 replayed games would run alone, not in a
   loaded 12-worker pool. It adds a timing-only out that the frozen checker does not read, so the checker still
   needs a change. The measured games are better data than a replay.

## 1b. The exact rule (text required for A2)

"**A2.1 Pause correction of Stage A treatment timing.** The pause record is the `stageA_treatment` row of the
launcher's `stageA_timing.txt` (fields: name, start, end, paused seconds), passed as `--timing FILE --timing-sha256
SHA`. A2 states that sha256, and the readout and sizing record log it. P is the 4th field of that row (5,764).

(a) **Record checks.** The `stageA_skip` and `stageA_rerun` rows show 0 paused seconds. The launcher's
`stageA_status.txt` (passed with its sha256) holds exactly one `PAUSED stageA_treatment` line and exactly one
`RESUMED stageA_treatment` line. Their UTC timestamps differ by P within 2 s. The paused total of the timing file
equals that one interval.

(b) **Spanning set.** The spanning games are the treatment checkpoint lines whose `seconds` exceed P. They must be
exactly the 12 (copy, deal) keys that A2 lists: copy 1 deals 980170, 980266, 980485, 980708, 980776, 980844; copy 2
deals 980012, 980067, 980162, 980243, 980350, 980433. At most one may come from each part file.

(c) **Bounds.** Every other treatment game has `seconds` < P / 2. Every corrected value `seconds - P` is > 0 and no
larger than the largest uncorrected treatment game. The sum of corrected treatment seconds is at most W × (end -
start - P) of the treatment row, that is 12 × 5,765 = 69,180.

(d) **Downstream use.** The corrected seconds replace the raw ones for the treatment sample everywhere downstream:
`t`, the 7.4 timing quantiles, and the summed seconds in the wall factor. The skip and rerun samples are unchanged.

(e) **Wall.** The wall time is the active wall: last end - first start - the total paused seconds, all from the
same timing file (12,374 - 5,764 = 6,610). The checker derives it from the timing file and refuses a
`--wall-seconds` that differs from it. Active hours are cross-checked as wall / 3600 (1.8361).

(f) **Log.** The readout and the sizing record log P, the timing and status files' sha256, the 12 keys with raw and
corrected seconds, raw and corrected `t`, both summed-seconds totals, and f. They also log T(N_sized) and the region
computed with the raw `t`, as a disclosure line. The corrected inputs govern.

(g) **Failure.** Any failure of (a) to (e) is a `Refused` raised before any readout or sizing file is written, so
the run-once is not spent. It is never a gate failure (INVALID EVIDENCE). It goes to the council."

**±60 s handling: none.** Subtract exactly P. The battery play before the STOP was real compute. The launcher counts
it in the active hours too, so `t` and the hour lines stay in one unit. It was also short. The Mac's power log shows
the switch to battery between 16:21:00 SGT (AC summary) and 16:21:27 SGT (Batt summary), against the STOP at
16:21:35 SGT (08:21:35Z), so 8 to 35 s of battery play. P comes from `date +%s` taken right after `kill -STOP` and
right after `kill -CONT` (`stageA.sh`), so it is the stopped interval to about 1 to 2 s. That moves the mean `t` by
less than 0.05 s.

## 2. Other guards

- **The wall pairing is the dangerous error.** With wall 12,374 and the corrected seconds, f = 2.051. That clears
  the 1.42 floor and silently adds 44% to T. With wall 6,610 and the raw seconds, f = 0.560, which the floor hides.
  Hence rule (e): the checker computes the wall itself from the pinned file.
- **No gate on which worker ran which part.** The positions are consistent. Every s1 spanning game starts after
  1,893 to 2,056 s of earlier games in its part file. Every s2 spanning game is the 1st to 3rd game of its part. The
  stop came 2,102 s after the job start. But the worker-to-part map depends on pool order and startup time, which
  were not recorded (s1 p3 ends at 2,087 s, 15 s before the stop). Within-file checks (b) and (c) are enough.
- **Tests (failing first, Opus child).** Use synthetic checkpoint lines, never Stage A data. Cover the correction on
  a clean case; refusal when a key outside the pinned 12 exceeds P; two spanning games in one part; a game between
  P/2 and P; a negative correction; a mismatched `--wall-seconds`; a status log with two pause pairs; a nonzero skip
  pause. Also check that the raw `t` and the corrected `t` both appear in the record.
- **The checker edit is allowed as far as I checked.** The Stage A manifests bind `git`
  d75ca286bc3dd9e51b9c45524028dd91b26a05ed and `code` = {dc_rule_sha256, recorder, v2_digest}. They do not hash
  `round30_check.py`. `rust_shop_panel.py` checks the sizing record's tool name and `build_head`
  (`build_head == round30_head`, line 1730). It does not check the checker's own source. With `--build-head
  d75ca286b` kept, Stage B must still play at d75ca286b. The checker change runs from another copy and is not on the
  play path. A2 should say so.

## 3. What I reproduced, and what I could not

Reproduced:
- **Treatment.** 533 games, sum 134,424.0, mean 252.20. Exactly 12 games exceed 5,764 s, one per part file, with the
  keys and seconds the brief lists. Corrected values are 45.6 to 238.4 s. The largest clean game is 332.5 s. The 521
  clean games have mean 121.87. The corrected sum is 65,256.0 and the corrected mean 122.43.
- **Skip check.** 30 games, mean 118.99, largest 247.1. **Control rerun.** 36 games, mean 98.77, largest 211.0.
  Neither spans the pause.
- **Timing file and status log.** Both match the brief: treatment 1795419993 to 1795431522, paused 5764; wall 12,374;
  active hours 1.8361; PAUSED 08:21:35Z and RESUMED 09:57:39Z.
- **Wall factors.** 1.0490 (raw seconds with wall 12,374) and 1.0959 (corrected seconds with wall 6,610). The summed
  seconds include all three samples (`measures_a`, `tot`). f = 1.42 in both. T(N) is computed as in
  `round30_schedule.hours`.
- **Launcher.** `stageA.sh` sha256 starts 654c42e42f94c281.
- **Run head.** The manifests' `git` is d75ca286b.

Differs from the brief:
- **"+8.4 h at N = 1,450".** I get +8.54 h (533/386 × 129.77 × 1.42 / 43,200 × 1,450). The +4.1 h and +5.0 h figures
  match.
- **"Up to 60 s of play ran on battery".** The bound holds. The power log narrows it to 8 to 35 s.
- **"caffeinate -i ran".** `stageA.sh` contains no `caffeinate`. I did not check how it was started. The no-sleep
  claim still holds on separate evidence. A read-only `ssh mac pmset -g log` shows no Sleep, Wake or DarkWake events
  from 15:00 to 19:59 SGT on 23 Nov, only display on and off. The PrevIdle assertion is held throughout. The power
  source is Batt from 16:21:27 SGT and AC from 17:56:48 SGT (09:56:48Z, 51 s before the RESUMED line).

Not verified: the code head a821a5a2b (the manifests carry only the run head).

Out of scope, one line: every Stage A job's status line reads `crash_files=1`. The thread should confirm what that
file is and whether any Stage A gate requires an empty crash folder. This does not block the timing decision.
