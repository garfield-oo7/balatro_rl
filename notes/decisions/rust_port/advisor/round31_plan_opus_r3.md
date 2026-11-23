AGREE

# Round 31 plan council, Opus seat, round 3 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). I reviewed `notes/decisions/rust_port/round31_plan.md` (DRAFT v3) at round31
head 999062dbd against the r3 brief, my round 2 review and Sol's round 2 review. Read-only. I ran one diagnostic: a
single-core list-scheduling simulation over the archived per-game seconds (`nice -n 10`; script
`/tmp/round31_plan_opus/barrier_sim.py`), plus a count of the smoke list by cell. I also read one archived checkpoint
record. No game or engine step ran. I consulted the advisor tool (Fable) once after drafting. I checked each of its
points against the code or the data before I applied it: the smoke-load point (should-fix 2), the elapsed-factor
wording, and three line citations.

I would freeze v3 exactly as written. I read the full v2 to v3 diff (`git diff 763a37c0e 999062dbd --
notes/decisions/rust_port/round31_plan.md`, 75 lines changed). Each change maps to an item in section 11, and I found no
change that section 11 leaves out. None of the v3 changes adds a blocking problem. The should-fix items below are
leftover wording from v2's four-job design. Each one either fails closed or is settled by the section 4 text it
contradicts.

## Q1. Do the v3 changes (section 11) add a blocking problem?

No. Item by item:

1. **Machine and timing (Sol r2 item 1).** The Linux route now needs a frozen launch amendment that binds the smoke
   on that host, the repeat check, the start estimate and the cap in Mac-equivalent units. This covers my r2
   should-fix 2 and fails closed: no Linux pilot game can run without the amendment. The rule now names "the project
   power gate" instead of the AGENTS.md battery steps, and that gate includes those steps (F7 line 211 says the same).
   The pause-interval rule applies to the right four inputs: F5, F8's r, the f readout and gate (a)'s t. It also fails
   closed ("Require complete timing records for the gates").
2. **Ordered dispatch (Sol r2 item 2).** Under this rule a cell opens only after the whole previous cell has finished
   and passed, and the checker must pass a worker's last game before the worker starts another. Every worker waits at
   15 barriers (the screen block plus 14 cells), and three cells hold 1, 2 and 4 games. I checked whether this idle
   time endangers the 8.0 h cap. The cap matters because a pilot it cuts short ends with "adopt nothing". See
   premise 1: on the archived seconds, the barriers add about 0.10 to the elapsed factor from scheduling idle time
   alone (1.002 without barriers, 1.106 with them). The pipeline's other overhead (Round 30 Stage A measured
   f = 1.096) comes on top, so I expect a real factor near 1.2, still below the frozen f = 1.42 used for R. At the
   archive times x 1.0555 that gap is about 0.9 h on a 5.4 h price. Saved games that play on after a save lengthen
   the tail of their cell. About 17 saves are expected, and each lengthens at most one barrier by its continuation, so
   I expect them to fit inside that gap. I did not measure them. If they do not fit, the cap ends the pilot as
   incomplete, which fails closed. The ordering itself costs nothing in validity.
3. **Shop and pack records at the cut (Sol r2 item 3).** This rule is needed, and it is correct (see premise 2). The
   archived game always ends at the cut. Stop 4 requires the first LD action at the archived terminal candidate, and
   stop 5 forbids an action with Mr. Bones. So every archived shop and pack row comes before the cut, and an exact
   comparison of the ordered prefix is well defined. A save that adds a same-ante shop after the cut no longer counts
   as a mismatch.
4. **Sol r2 should-fix.** The `ARM_THRESHOLDS` pins and the admission refusals are in section 7. The audit-only row
   at (1, 980980) is a readout and has no effect on validity.
5. **My r2 should-fix 1-4.** All four are in v3: the job wording, the Linux smoke, Bell C2 and the stop 6 wording.
   The Bell C2 text, `(hand \ c) ∪ {f}` with at most 5 cards and in `offered_disc`, is what I proposed. The new
   stop 6 wording ("before its cut, or all of them when LD never acts") does what I asked.

## Q2. New blocking problems in v3

None.

## Blocking

None.

## Should-fix (not blocking), with replacement text

1. **Leftover "job" wording in the cap paragraph (line 257).** "Check each job's AO stream, pins and completeness.
   Each of the four jobs is a staging job. Treat the jobs as one LD pilot panel" still describes v2's four sequential
   jobs. v3 replaced those jobs with one ordered dispatcher whose four groups are "staging and storage units". The
   meaning is clear, so this is wording only. Replace with:
   > Check each group's AO stream, pins and completeness. Each of the four groups is a staging unit. Treat the groups
   > as one LD pilot panel

   and replace "and the cell outputs" with "and the group outputs" if the builder writes one output per group.
2. **F8: the smoke must keep 12 games running at once.** F8 still says "`--chunks 12`, as the pilot runs" (line
   214). The pilot no longer runs as `rust_shop_panel` chunks, and section 4 now says "F8 uses the same dispatcher".
   If the smoke also takes the cell barriers, it never runs 12 games at once. With the plan's smoke hash, the 36
   games fall in 10 cells: Ante 8 Boss 5, Ante 8 Big 1, Ante 7 Boss 7, Ante 7 Big 4, Ante 6 Boss 9, Ante 6 Big 2,
   Ante 5 Boss 4, Ante 5 Big 1, Ante 4 Boss 2, Ante 4 Big 1. Then r is measured at a lighter load than the pilot's
   and the archive's (both at W = 12), so R comes out too low, which is the case my r1 item 5 guarded against. Replace
   "(on the Mac at W = 12, `--chunks 12`, as the pilot runs; Opus r1 should-fix 5)" with:
   > (on the Mac at W = 12 with the pilot's dispatcher and checker gate, the 36 games submitted as one block in hash
   > order with no cell barriers, so 12 run at once; Opus r1 should-fix 5)

   This is not blocking. The frozen f = 1.42 has room for it, and gate (a) takes t from the pilot, not the smoke.
   Validity does not depend on dispatch order. F6's end-to-end equality and the zero-LD archive equality already
   assume that a game's outcome depends only on its deal, and stop 7 would catch any break.
3. **F7's "each cell launch" (line 211).** With workers that persist across cells, a cell has no launch. Replace
   "and each cell launch" with "and each cell opening".
4. **The build list (section 7, line 389) still describes v2's launcher.** It names the per-game record check, the
   stop and the deadline. It leaves out three things section 4 v3 now requires: cell barriers, power-pause intervals
   on the monotonic clock, and the pre-action step attached to replay shop and pack events. Section 4 binds the
   builder anyway. Replace the line with:
   > - The pilot dispatcher and launcher (also used by F8): screen block first, cells in the section 4 order with a
   >   barrier per cell, a per-game checker gate before each worker's next game, stop on a validity failure, hard
   >   deadline at the cap, power-pause intervals on the same monotonic clock as the game timers; the replay-only
   >   pre-action step on shop and pack events; all tested on fixtures (a failure at a game boundary, an expiry
   >   during a game, a same-ante shop after a Small or Big Blind save, a missing or extra shop event before the cut).

## Premises verified

1. **Barrier dispatch cost** (diagnostic, `/tmp/round31_plan_opus/barrier_sim.py` over `candidate_rows.json`, 1,245
   terminal non-hidden games). Cell sizes 152, 16, 1, 195, 150, 8, 340, 108, 2, 200, 19, 4, 43, 7 match section 4. I
   ran greedy list scheduling on 12 workers in the section 4 order with a hash order inside each cell (my hash, not
   the plan's). At archived seconds, the ideal is 3.60 h, with no barriers 3.61 h (f 1.002) and with barriers 3.99 h
   (f 1.106, 4.6 idle worker-hours). At the archive times x 1.0555 the barrier run takes 4.21 h. At x 1.37 (a dig of
   about 40 s per game) it takes 5.47 h. The simulation measures scheduling idle time only, so the barriers add about
   0.10 to f. With Round 30's measured 1.096 on top, I expect about 1.2, against the frozen 1.42 (x 1.0555 prices at
   5.40 h, `plan_facts_ops.md` line 423). Not modelled: checker latency per game, the screen block, and saved-game
   continuations.
2. **Step-less shop records.** `rust_scripted_shop.event` (`:1479-1495`) returns `seed, ante, phase, action, key, set,
   cost, dollars, rule`, with no step. The Round 29 Boss comparator compares shop and pack events by
   `ante <= ante` (`round29_check.py:466-467`). In the archive (`archive/round29/out/B02_treatment`, copy 3), deal
   980107 has 47 shop events, four of them at Ante 6 (SellJoker, Reroll, Reroll, NextRound). Its candidate row
   (`candidate_rows.json`) is Ante 6 Small, step 106, terminal, lost, 15 blinds. A saved Ante 6 Small would add
   another Ante 6 shop visit, and an `ante <= 6` comparison would reject that valid save. Sol's ordered-prefix rule
   fixes this.
3. **Panel timer and dispatch.** `rust_shop_panel.py:481` writes `"seconds": time.perf_counter() - t1` per checkpoint
   game. `chunk_jobs` (`:491`) splits each job into contiguous seed ranges. Under the executor at `:942`, `:943` runs
   them with `pool.map(_run_job_ckpt, ...)`, with no check of one game before the next starts. Sol r2 items 1 and 2
   close these two gaps. The A2 comment and constants at `round30_check.py:1285-1290` say Round 30 subtracted a
   battery pause from the 12 games in flight. That is the precedent for the timing rule. I read the comment and the
   constants, not the code that subtracts.

RECOMMENDATION: Freeze round31_plan.md v3 as written (AGREE). Apply should-fix 1-4 in the freeze if the editor touches the file, else as one amendment row before the build starts. They are leftover v2 wording in the cap paragraph, F7 and the section 7 build line, plus F8's smoke run as one 12-wide block so that r is measured at the pilot's load.
