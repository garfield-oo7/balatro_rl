# Trail review brief: Round 32 (fresh Sol, independent; protocol step 7)

**Goal.** An independent review of Round 32's decision trail before the hand-off to Round 33. You did not do this
work. Judge whether the record is complete, honest and reproducible, and write an "Attention" section for the owner
and the next thread.

**Read.**
- The campaign log rows for Round 32 (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, 24-26 Nov 2026), plan v4
  (`notes/decisions/rust_port/round32_plan.md`), the roster, amendments A3-A9, the advisor reviews
  `notes/decisions/advisor/round32_*.md`.
- Results: `round32/results/` (Phase 1 v2, Phase 2 estimate and rule table), `round32/facts/phase2_result/` (with
  Sol's result review `advisor/round32_phase2_result_sol.md`, RESULT SOUND).
- Close-out: `round32/closeout/{retention.md,process_note.md}`, lab notebook entry 73 in `site/lab_notebook.html`, the
  README Round 32 row, the Round 32 block of `scripts/build_results_page.py` and `site/results_dashboard.html`.

**Questions.**
1. Does every decision that changed the experiment have a log row written before it took effect (freezes, amendments,
   rulings, the Mac re-record under a new host name, the A9-consequence test edits)? Name any gap.
2. Do entry 73, the README row and the results page say only what the frozen verdict and Sol's reporting rule allow?
   Any number that disagrees with its source (the write-up child reports three small size and time differences
   between the facts note, the log and Sol's review: 125 vs 129 MB, 2 h 20-22 min, 21 vs 22 MB)?
3. Firewall: three test runs read `runs/round32_phase1/saved_smokes` (logged). Was any Phase 1 or Phase 2 outcome read
   before stage 2b froze? Anything else the trail should disclose?
4. Is the retention list safe: no last copy of a model or raw result among the proposed removals?
5. Is the process note fair and are its rules the right ones for the next same-state design?

**Output.** `notes/decisions/advisor/round32_trail_review_sol.md`, ending with an "Attention" section: the items the
owner and the Round 33 thread must know, most important first. Then `TRAIL: OK` or `TRAIL: FIX (items)`.

**Limits.** Read-only except your output. At most 2 cores. No runs, no games, no commits. Do not open
`runs/round32_phase1/` or `runs/round32_phase2/` beyond listing files and sizes. No `/tmp`: scratch under
`jobs/round32_trail_sol/`.
