# Result review brief: Round 32 Phase 2 (fresh Sol)

**Goal.** Judge whether the Round 32 Phase 2 result is SOUND before it is published in the rule table, the notebook
(entry 73) and the Round 33 lever council brief. Recompute it yourself from the outputs and the frozen code first; only
then read the coordinator's facts note and check its claims.

**Inputs (read-only).**
- Outputs on Linux: `~/personal_projects/balatro_rl/runs/round32_phase2/mac_b/` (copied from the Mac; sha256 list
  `notes/decisions/rust_port/round32/results/phase2_mac_b.SHA256SUMS`). The run is `mac_b/run`; the D log, ledger
  prefix, scoring units, full-cap manifest and timing receipt are beside it. You may open this folder. Do not open
  `runs/round32_phase1/` except through the frozen loader's own reads.
- Frozen code: stage 2a at `cbbffa198`, stage 2b at `46544e0ba` (`scripts/round32_p2_*.py`). Export a clean copy with
  `git archive 46544e0ba` under `jobs/p2_result_sol/` and run the loader from there:
  `round32_p2_load.py --result notes/decisions/rust_port/round32/results/phase1_result_v2.json.gz --sample
  notes/decisions/rust_port/round32/lists/sample.tsv --out <mac_b>/run --units <mac_b>/scoring_units.json --d-log
  <mac_b>/dlog.json --ledger-prefix <mac_b>/ledger_prefix.bin --prepared <mac_b>/units.json --estimate <yours>`.
- Published estimate: `results/phase2_estimate.json.gz` (gunzipped sha256 `fa5603e5...`), tables
  `results/phase2_rule_table.md` and `data/round32_phase2_rule_table.tsv`.
- Spec: plan v4 sections 6.4-6.6, 7 and 8; amendments A3-A9 (A7, A8, A9 most relevant); the roster.
- Campaign log rows of 25-26 Nov 2026 (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`), including the Mac record
  re-write under a new host name (`mac_b`).
- After your own recompute: the coordinator's facts `round32/facts/phase2_result/facts.md` and `best_case.py`.

**Questions.**
1. Does your recompute match the published estimate byte for byte? If not, why?
2. Is each status and reason right under the frozen texts? Is "all 8 late rules unresolved, unvalidated horizon" the
   correct reading, and is any rule closer to passing or failing than the table says?
3. Are the run's provenance and integrity sound: the D log and its receipt, the ledger and its saved prefix, the
   binding, the 5 refused units, the host re-record, the cap and disk charges?
4. Check each claim in the facts note: the best-case bound reasoning, the A8-Boss decomposition, the treatment-action
   shares, and the post-mortem. Name anything overstated or wrong.
5. What must the owner report and the notebook entry say, and not say? In particular: may any per-cell change or W
   bound be shown as a finding?

**Verdict.** SOUND or NOT SOUND, with each required change. End with `RESULT: SOUND` or `RESULT: NOT SOUND`.

**Limits.** Read-only except your output and scratch. At most 2 cores (`taskset -c 4,5`). No `/tmp`: `TMPDIR` and
scratch under `jobs/p2_result_sol/`. No commits.

**Output.** `notes/decisions/advisor/round32_phase2_result_sol.md`. Scripts and outputs you want kept go under
`notes/decisions/rust_port/round32/facts/phase2_result/sol/`.
