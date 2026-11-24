# Round 32 fix brief D (analysis checkout) after code review r2 and amendment A2

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first).

**Goal.** Make the Phase 1 analysis pass code review r3 before any Phase 1 count is read. Two parts:
- fix the rules module's open review items;
- build the Phase 1 driver, which turns a finalized, checked capture run into each rule's table, gates, statuses,
  estimates and readouts.

This is the last review round. Each fix must make a whole family of defects impossible by construction, not just
close the example that found it. Read `round32/process_note_review_rounds.md` first.

**Start.** Branch `t3/round32-analysis` from `origin/t3/round32-fixes` (ad3b532b2). This branch stays off the capture
head. A parallel child (fix C, branch `t3/round32-fix-c`) owns these files, and you must not edit them:
- `scripts/round32_capture.py`
- `scripts/round32_check.py`
- `scripts/round32_dispatch.py`
- `scripts/rust_scripted_shop.py`
- `scripts/rust_shop_panel.py`

You may edit:
- `scripts/round32_rules.py`
- a new `scripts/round32_phase1.py` (the driver)
- `tests/test_round32_rules.py`
- a new `tests/test_round32_phase1.py`

Read (on `origin/round32` unless noted; use `git show origin/round32:<path>`):
- the code review r2 `notes/decisions/rust_port/advisor/round32_code_review_sol_r2.md`, and its probe
  `round32/facts/cr_sol2_probe.py`;
- **amendment A2 v4, FROZEN** (`round32/amendment_A2.md`, sha256 39659fdaf4ad...), items 3-6;
- the plan `round32_plan.md` (v4) sections 3.1, 3.4, 4, 5(c), 6.5 and 7, and A1 v2;
- `round32/fix_report_B.md` and the "Fix A" section of `round32/build_report.md` (on `t3/round32-fixes`).

## Items (the review and A2 texts are the specification)

1. **B6: feasible first anchors.**
   - A purchase decision selects at most one offer. `first_rows` must respect that exclusivity: one unresolved row
     cannot supersede two earlier certain selections. r2's `Walk` example must not admit row 3.
   - Use the feasible set for the all-later, horizon and winner calculations.
   - Count recurrence certainty from distinct certain candidates, even when a candidate's row is unresolved. Label the
     possible count an upper bound.
   - Publish the unknown weight for each affected quantity: uncertain winners, and cases where the action or anchor is
     unresolved but the horizon bit agrees.
2. **B7, rules side.**
   - Query the independently established absent cases (legal but not in the table) and report them.
   - Record scripted exclusions from the recorded decision, separately from any policy mask.
   - A missing selected tuple on a type that needs one stays `unknown`, even when the query supplied no cards.
   - Classify an action only after its coverage fields pass.
   - The wrapper layer is "not applicable" at kind (b) and usually at kind (c) (A2 item 2). It must not turn into
     `unknown` where the plan does not need it: plan 3.3's `wrapper_masked` is defined by the network mask.
3. **B8: readouts.**
   - Compute metrics by point kind from the original rows, never from coalesced rows. Coalescing is for the qualifying
     walk only.
   - Restrict each published scope, and its per-exit R records, to its checked population. A blocked or refused game
     neither crashes another scope nor enters a checked one. Mark a partial census as partial. The unchecked `all`
     scope is never labelled checked.
   - Check the per-exit trade readouts against the reconciled R data.
4. **A2 items 3-6, as frozen:**
   - **Item 3:** the rule-specific field-checked prefix; the coverage ledger for blocked non-arrivals; the
     two-scenario recomputation on the archive-checked prefix before each of three decisions:
     - a Phase 1 gate outcome;
     - a failed status under the all-later ceiling, including the early row;
     - Phase 2 roster eligibility.

     The current `status()` takes a single "withheld" flag, so restructure it so each decision runs the test. A
     decision withheld by item 3 has the reason "incomplete coverage", not "unvalidated horizon".
   - **Item 4:** the Phase 1 bootstrap holds the 341 census arrivals fixed and resamples the k prefix deals. Include
     prefix deals with zero non-arrivals, and share one set of draws among rules with the same k.
   - **Item 5:** 2.0236 at k = 500 only; unavailable below.
   - **Item 6:** the K11 list share from one unrestricted voucher walk with a common anchor. A tie at the first
     anchor is broken in plan 4.2's displayed area order. The frozen K11 ceiling is reported separately.
5. **The Phase 1 driver, `scripts/round32_phase1.py`** (review r2, "Before Phase 1 gates").
   - **Input:** one finalized, checked accepted-run snapshot. Fix C provides the function that returns it and
     documents its format in `round32/fix_report_C.md` on `origin/t3/round32-fix-c`. Fetch that branch when it
     appears.
   - **Until then:** code against a narrow adapter in the driver. The adapter takes the snapshot (accepted games with
     their lines, coverage receipts and capture paths, the run's disposition and ledger digest) and refuses an
     invalidated or incomplete run. The coordinator wires the adapter to fix C's function at merge. State the adapter's
     interface in your report.
   - **What the driver does:**
     - reads the pinned labels (`sample.tsv`, the archive);
     - derives each rule's prefix from its required coverage fields;
     - carries blocked games by archived label and keeps unknown weights;
     - calls the table, the gates and statuses (with item 3's test), the estimates and the readouts.
   - **Output:** JSON bound to the input digests (snapshot, lists, plan, A1, A2, head) and to the result's own digest.
     It reports blocked fields, first-anchor keys, the census and prefix per rule, denominators and reason codes. The
     JSON alone must show which prefix each rule used.
   - **Scope:** no raw diagnostic path in the driver.
   - **Tests on fixtures:** a complete census with a truncated prefix; a blocked arrival; a blocked non-arrival that
     flips a decision in one scenario; a stale or invalidated acceptance record (refused).

## Rules

- Pinned files and rule modules untouched (`build_brief.md`).
- No game is played: use the saved smoke captures read-only. They are in the build worktree
  `/home/lostcase/.t3/worktrees/balatro_rl/t3-8a90f4a3-358f47bf9d5983fa/runs/round32_smoke/` and the fix A worktree
  `/home/lostcase/.t3/worktrees/balatro_rl/t3-7cb1a6bd-61ec7366cec35b4e/runs/round32_fixa_smoke/`.
- **Do not print rule counts, exposure values or gate outcomes from those games in your report or final message.**
  Report test results and match counts only. A2's disclosure lists what has been read; add any new read to your
  report.
- At most 4 cores with `nice -n 10`; Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`.
- Each r2 rules probe becomes a regression test that fails before your fix; show it.
- Commit in small verified units and push; do not merge.
- Write `round32/fix_report_D.md` item by item, with test evidence and every new constant or interpretation numbered.
- Final message: branch, head SHA, the tests and their results, the adapter interface, and the open points.
