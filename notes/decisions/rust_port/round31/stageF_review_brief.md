# Round 31 Stage F review brief (fresh Sol, protocol step 6)

Repository: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` (branch round31, head a3b45c550 or later). Run
head on the Mac: `c236e8c12` (job copy `~/personal_projects/balatro_rl/jobs/round31/run` on host `mac`).

Read: the frozen plan `notes/decisions/rust_port/round31_plan.md` (v3) sections 3, 4 and 5; `round31/amendment_A1.md`;
the Stage F report `round31/facts/stageF.md`; `round31/facts/stageF_F3ab.md` (F3(a-b), by an Opus sub-agent);
`round31/facts/f6_check.json`, `f5_d16.json`, `f8_receipt.json`; `round31/build_report.md` sections "Mac minimum
tests" and the open points; the campaign log rows dated 2026-11-23T19:58Z onward in
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

Raw outputs are on the Mac under `~/personal_projects/balatro_rl/jobs/round31/out/` (`shadow/`, `smoke/`,
`f5_d16.json`, `f8_receipt.json`, `f6_check.json`, the `*.log` and `*_launch_pmset.txt` files). You may read them over
`ssh mac` and run read-only checks there with the job copy's Python
(`~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python`, `nice -n 10`, one process at a time, e.g.
`scripts/round31_check.py shadow ../out/shadow` from the job copy). The Linux Python is
`~/.cache/jdvenvs/py-rust023/bin/python`.

## Question

Does Stage F close, so Stage P (the pilot) may start at head `c236e8c12` with receipt sha256 `c9ed0b4f...`?
1. Is each item's pass rule (F1-F8) met by the evidence, in the plan's order (F7, F1-F4 and F6 before F5, F8 last)?
2. F3(a-b): spot-check at least three of the class verdicts in `stageF_F3ab.md` against the source it cites, and the
   claim that every pre-total random draw comes from `CHANCE_JOKERS`, `CHANCE_CARDS` or The Hook.
3. F6 / F3(c): do the checker's outputs show identity for all 467 games and 334/334 roll coverage with no failed
   comparison? Is anything the plan asks F6 to report missing from `stageF.md`?
4. F5 and F8: are the timing, r and R computed as the plan says (R = f x r x S / 43,200 + 0.25, f = 1.42)?
5. The test-only change at `c236e8c12` (the Round 30 golden test restores the pre-Round-31 scripted trace label):
   acceptable at the run head? The two minimum-test failures left on the Mac: rightly pre-existing?
6. Anything that should block the pilot launch.

## Limits

Read-only: no edits, commits, games or training. Do not launch any job on the Mac, and nothing that plays a game.
Small diagnostics only (at most 2 cores, `nice -n 10`). Scratch under `/tmp/round31_stageF_sol/`.

## Output

`notes/decisions/rust_port/advisor/round31_stageF_sol.md` (absolute path under the repository above). First line
exactly `STAGE F: CLOSE` or `STAGE F: HOLD`. Then blocking items (with the exact fix), should-fix items, and what you
verified, with paths. End with one line starting `RECOMMENDATION:`.
