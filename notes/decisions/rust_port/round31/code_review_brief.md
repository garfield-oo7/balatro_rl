# Round 31 code review brief (round 1, fresh Sol)

Review branch `t3/round31-ld-build` at f53c8c9f2 (code head 0f16810eb) against its base 8dacc273d (branch round31).
A checkout exists at `/home/lostcase/.t3/worktrees/balatro_rl/t3-c20f8c85-d5161de4c845ab70`; review there or with
`git show`/`git diff` from `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` after `git fetch`.

Specification: `notes/decisions/rust_port/round31_plan.md` (v3, FROZEN, sha256 9999c71a...) and
`notes/decisions/rust_port/round31/amendment_A1.md` (A1 wins where they differ); the build brief
`round31/build_brief.md`; the builder's report `round31/build_report.md` on the branch (16 numbered open points).

Questions:
1. Does the code do what plan sections 2 (LD exactly), 4 (comparator, dispatch, stops 1-9, readouts) and 7 plus A1
   specify? Name any place where it differs, with file:line.
2. Can LD change the control's game before its first trigger (k, seeds, the LH row, live RNG or state), or read
   information a player cannot see? Check `scripts/ld_rule.py` against `lookahead_hand_rule.py` and `lhf_rule.py`.
3. Is the bound U computed as the plan says (static preview vs high board on the dict route, inside LD's own
   independent context; The Hook, Mr. Bones and excluded classes give no bound claim)?
4. Is the comparator sound: can it pass a replay that differs from the archive before the cut, or fail a valid save
   (Small or Big blind dig, same-ante shop after the cut)? Is the admission tight (only the pinned lists, only the two
   arms, `ROUND30_*` untouched)?
5. Does the dispatcher enforce the per-game checker gate, cell barriers (pilot only), the hard deadline in active time,
   and pause-corrected seconds? Judge the builder's open points 5, 8, 13 and 15.
6. Are the pinned files unedited (`git diff 8dacc273d f53c8c9f2 -- scripts/lookahead_hand_rule.py scripts/lhf_rule.py
   scripts/rust_score.py scripts/public_view.py native/` and the other `V2_SOURCES`) and do the Round 29/30 pins hold?

You may run the Round 31 tests and the opt-in sweep (`ROUND31_SWEEP=1`) with at most 2 cores, `nice -n 10`, Python
`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. No code edits, no commits, no games on archive deals, no Mac jobs.
Scratch under `/tmp/round31_cr_sol/`.

Output: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round31_code_review_sol_r1.md`.
First line exactly `CODE: PASS` or `CODE: NEEDS FIXES`. Blocking items (must change before Stage F runs) with
file:line and the fix; then should-fix; then what you verified. End with one line starting `RECOMMENDATION:`.
