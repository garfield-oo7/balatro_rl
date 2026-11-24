# Round 31 verdict council brief (round 1, both seats; protocol step 6)

Repository: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` (branch round31, head b746ecf85 or later).

Read: the frozen plan `notes/decisions/rust_port/round31_plan.md` (v3) sections 4 and 5; `round31/amendment_A1.md`;
the pilot report `round31/facts/stageP.md`; `round31/facts/pilot_check.json`; the Stage F report
`round31/facts/stageF.md` and its review `advisor/round31_stageF_sol.md`; the lever decision
`round31/lever_decision.md`; the last 12 rows of `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

Raw pilot outputs are on host `mac` under `~/personal_projects/balatro_rl/jobs/round31/out/pilot/` (ledger,
manifest, `ckpt/` records), with the job copy at `~/personal_projects/balatro_rl/jobs/round31/run` and Python
`~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python`. Read-only ssh access is allowed; run at most one
`nice -n 10` process there at a time.

## Questions

1. Is the pilot complete with every validity stop clear (section 4, stops 1-9), on the evidence?
2. Are the go-rule inputs and arithmetic right (Δ, s, r_c, c, t, N, H(N) at base and the three sensitivities; (b)'s
   win count)? Recompute at least Δ, s, t and H(N) at base independently from the records or `pilot_check.json`.
3. Is the frozen route "adopt nothing; Round 31 closes with its facts and pilot readouts; the offer collection goes
   to a separate shop-records facts pass" the correct application of section 5?
4. Anything in the readouts that would make the result invalid, or that the close-out write-up must say (for example
   the 0/152 Ante 8 Boss saves, the 9 saves' cells, LD's ~2.7 discards per acted game)?
5. In one paragraph: what the close-out should propose as the next experiment, given this result (the plan names the
   shop-records facts pass; say whether you agree and why).

**AGREE** means you accept the verdict "adopt nothing" and the route as written. **DISAGREE** only for a blocking
objection, with the exact correction.

## Limits

Read-only: no edits, commits, games, training, or Mac jobs. Small diagnostics only (at most 2 cores, `nice -n 10`).
Scratch under `/tmp/round31_verdict_<seat>/`.

## Output

- Sol: `notes/decisions/rust_port/advisor/round31_verdict_sol_r1.md`
- Opus: `notes/decisions/rust_port/advisor/round31_verdict_opus_r1.md`

First line exactly `AGREE` or `DISAGREE`. Then blocking items, should-fix items, what you verified (with paths), and
the next-experiment paragraph. End with one line starting `RECOMMENDATION:`.
