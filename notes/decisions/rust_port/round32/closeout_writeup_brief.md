# Round 32 close-out write-up brief: notebook entry 73, README row, results page

**Goal.** Write the owner-facing record of Round 32 (Phase 1 and Phase 2) on branch `round32`, following AGENTS.md
"After every training run" and the `technical-writing` and `unslop` skills. The owner is learning RL: plain language,
terms explained on first use or linked to the primer. Nothing is published or merged now: a merge hold applies until
the Round 33 lever council. Commit only.

## Sources (read these; do not re-derive numbers)

- Plan v4 `notes/decisions/rust_port/round32_plan.md` (sections 0, 1, 6, 7, 8) and the roster `round32/phase2_roster.md`.
- Phase 1: `round32/results/phase1_table_v2.tsv`, the Phase 1 result reviews `advisor/round32_phase1_sol*.md`, and the
  handoff's Round 32 section.
- Phase 2: `round32/facts/phase2_result/facts.md` (with its section 6, the corrections), the Sol result review
  `advisor/round32_phase2_result_sol.md` (RESULT SOUND), `round32/results/phase2_rule_table.md`,
  `data/round32_phase2_rule_table.tsv`.
- The campaign log rows for Round 32 (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`).
- The owner's direction for the next round, in `notes/decisions/handoff.md`: keep shop26 Stage C and Round 32
  separate until the Round 33 lever council; "give the agentic shop a better try i think we have very few trys for
  that right now".

## What to write

1. **Lab notebook entry 73** in `site/lab_notebook.html`, after the last entry (71 on this branch; Stage C's entry 72
   lives on `shop26-stageC-build` and lands at the merge, so leave room: 73 goes where 72 would go plus one, and say
   nothing about 72's content). Follow the existing entries' HTML structure. Cover: the question and hypothesis; what
   Phase 1 measured and which rules reached Phase 2; what Phase 2 did (same-state replay, two arms, D 128, 1,075 units,
   the Mac run); the verdict per the frozen rule (all 8 late rules unresolved, "unvalidated horizon"; no win-rate
   estimate, no ranking, no direct pilot; inherited Phase 1 statuses incl. K13 late failure); why (the five cells that
   could not validate at the frozen allocation, and the Ante 8 Boss lower bound 0.640 vs the 0.70 gate); the
   post-mortem (the pre-freeze allocation-only ceiling check that would have caught it); what it does and does not
   mean; the primer section that explains AUC/validation or the nearest one; the next step (Round 33 lever council;
   the owner's direction toward the learned shop). **Sol's reporting rule binds:** cite no per-cell change and no W
   number as evidence for a strategy, a win-rate change or a rule preference.
2. **README results table row** for Round 32 after the Round 31 row, in the same style.
3. **Results page.** Add a Round 32 Phase 2 table to `scripts/build_results_page.py` in the Round 31 pattern
   (a `round32_table()` reading `data/round32_phase2_rule_table.tsv`, a `__ROUND32_TABLE__` placeholder after
   `__ROUND31_TABLE__` in the Rust card, and a clause in the card's intro sentence). Show status and reason per late
   rule, labelled clearly; keep diagnostic columns out or labelled "unvalidated diagnostic". Rebuild the page with the
   script and commit the output, without publishing.

## Rules

- Edit only `site/lab_notebook.html`, `README.md`, `scripts/build_results_page.py` and the page file the script
  writes. Change no number from its source; if two sources disagree, stop and report.
- No runs, no games. At most 2 cores. No `/tmp` (scratch under `jobs/round32_closeout_writeup/`).
- Commit only your own files with `git commit -- <paths>`. Do not push.

**Report.** End with the files changed, the commit, and any number you could not source.
