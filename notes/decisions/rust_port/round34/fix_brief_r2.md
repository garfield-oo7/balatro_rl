# Round 34 build fix round 2: brief (27 Nov 2026)

Goal: make the Round 34 route launch-safe so Sol's round 3 (the last before the owner) can pass it. Fix every finding
of `advisor/round34_build_review_sol_r2.md` (Sol r2 1-11), test first. Gate: Sol's r2 probes
`advisor/round34_r2_tests/test_review.py` (12 red now) and r1 probes `advisor/round34_r1_tests/test_review.py` (green
now) must all be green, mirrored into `tests/`. Spec: the frozen `round34/prereg.md`. Earlier rounds:
`fix_brief_r1.md`, `build_design.md` "Fix round 1".

## Why the rounds repeat, and the rule that follows

Nine of round 2's eleven findings sit in mechanisms fix round 1 added (the launch ledger, bound-receipt checks,
`TimingLog`, `LineWatch`, per-segment RSS files, the new preflight). Each new mechanism brings new edge cases for the
next round. So:

1. **No new mechanism.** Each fix removes a path or turns an ambiguous state into a refusal. Prefer deleting code to
   adding it. Finding 8 (panel export recovery) is the one place new code is unavoidable: read the existing recorder
   first and reuse its writer.
2. **Sweep by class, not by finding.** Put a table in `build_design.md` ("Fix round 2: classes"): class, every site
   in the Round 34 code where it occurs (not only the probed one), and how each is handled. Classes:
   - **Count instead of identity:** completeness judged by a count rather than the exact set of (agent, deal) games or
     segments expected (Sol r2 5, 7).
   - **Working tree instead of committed bytes:** evidence (receipts, launch ledger) read from the working tree rather
     than the committed blob. One helper, used by every receipt and ledger reader (Sol r2 1, 2, 9).
   - **Missing or empty read as "nothing happened":** a missing file, empty env value or absent field treated as a
     benign state instead of a refusal (Sol r2 5, 10).
   - **Coerced types:** anything read back from disk or env (deal ids, counts, stage names) coerced instead of
     type-checked exactly (`int("980000")`, `int(Infinity)`, `"stage": []`) (Sol r2 6, 10).
   - **Interrupted multi-file publication:** a stop between files leaves a state a retry refuses (Sol r2 8, and check
     finalize and receipts again).
3. **One game per chunk on every stage** (fresh and panel too, as the smoke and pilot already are). The game boundary
   is then the chunk boundary: the per-game validity check and the stop live in the chunk wrapper, and the shared
   `run_job` stays untouched. This should close Sol r2 4 and 7 structurally: with one timing per chunk keyed by its
   (agent, deal), a duplicate or missing sample is detectable by identity. Cost under 1% (fix-1 rerun: 4,068.8 s
   end-to-end against 4,057.8 s of game time over 12 games), and P does not move because p and c are already measured
   per one-game chunk. Confirm that certify, the watchdog's line counts, `finalize_panel.py` and the merge cope with
   9,000 checkpoint files (measure on a synthetic tree; no games).
4. **Finding 1 (authoritative ref):** pin the authoritative ref as a constant (`origin/round34-run`). Require the
   reservation row to be present at that ref (after `git fetch`) at **first launch**. A resume of the same OUT,
   manifest, host and caps needs no network (a reboot must not strand a run): verify this still satisfies Sol's
   property (a losing reservation never launches; a published, played OUT keeps its pin).
5. **Shared scripts:** findings 3 and 8 touch `finalize_panel.py` and `rust_shop_panel.record_results`, which other
   rounds use. Other callers' behaviour stays unchanged; run their suites (grep the callers).

## Findings (Sol r2), as properties

| # | Property | Tier |
|---|---|---|
| 1 | A reservation launches only when published on the pinned authoritative ref; a rejected push or stale checkout leaves the losing OUT inadmissible; resume keeps OUT, manifest, host, caps (see rule 4) | 1 |
| 2 | Certify, receipt writing and every export verify the authoritative launch row and each required receipt's committed bytes (the stage's own receipt at export too); the shared reconciliation counts committed shared receipts only; later unrelated committed receipts stay acceptable | 1 |
| 3 | Finalization verifies the actual committed list files and their combined roster for all four stages, including the two-list smoke and fresh stages | 1 |
| 4 | A recorded invalid game, or a record whose deal is not the dispatched game, stops play before that worker starts another game; the completion scan stays independent (rule 3) | 2 |
| 5 | A worker override needs bound coverage evidence for every pool segment; a missing reading forces `machine.py`'s count unless independent evidence shows that segment started no pool | 2 |
| 6 | Resume preflight checks the exact field types `run_job` uses (an exact integer deal in the chunk); malformed values refuse before workers start | 2 |
| 7 | Pricing requires exactly one end-to-end sample per expected copy-deal; missing or duplicate samples leave the price unresolved | 2 |
| 8 | An interrupted panel export can be finished from the same certified OUT, preserving complete evidence; the generic CLI's overwrite policy stays | 2 |
| 9 | Standalone certify re-derives the smoke/pilot caps and factor from the bound committed receipts | 3 |
| 10 | Every set `ROUND34_ADMISSION` value (empty included) validates before table lookup and refuses cleanly | 3 |
| 11 | `first_difference` reports the actual stream or field, key and available step for the rule that failed (fill-only and identity-only included) | 3 |

## Rules

- Do not edit `prereg.md`, facts, reviews or the campaign log. No `native/`. Do not push. Do not write to the real
  `round34_launches.tsv` from tests.
- No games except tests; rerun the Linux end-to-end check once at the end (12 `smoke_parent` games, scratch folder,
  never `jobs/`) since rule 3 changes the live pool path; commit its small files under
  `round34/results/build_fix2_e2e_linux/`.
- Run `tests/test_round34*.py`, `tests/test_ao_rule.py`, the Round 33 suites, every suite calling `check_deal` or
  `route_records`, and the suites of `finalize_panel` and `record_results` callers. All must pass. Commit in small units.
