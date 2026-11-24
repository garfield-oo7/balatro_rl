# Round 32 fix brief A (capture, checker, dispatch) after code review r1

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md.

**Goal.** Fix the capture, checker and dispatcher findings of the fresh Sol code review r1 so the Round 32 identity
batch and Phase 1 capture can run safely. A parallel child (fix B) fixes `scripts/round32_rules.py`; do not edit it.

**Start.** Branch `t3/round32-fix-a` from `origin/t3/round32-build` (head eabbfa947). Read:
`notes/decisions/rust_port/advisor/round32_code_review_sol_r1.md` (on `origin/round32`, commit c0c8749c4; `git show
origin/round32:notes/decisions/rust_port/advisor/round32_code_review_sol_r1.md`), the frozen plan
`notes/decisions/rust_port/round32_plan.md` (v4), `round32/build_brief.md` (rules, limits, models) and
`round32/build_report.md` (what exists).

**Your items** (the review's text is the specification; each with a regression test that fails before the fix):
- **B1** identity as a required, durable launch gate (all 30 pairs, two cells, bound pins and reports; per-pair check
  as the on record arrives; persisted mismatch; smoke mode separate from certification; coverage per field in the
  identity report).
- **B2** the public allowlist enforced at write and read (move the five `EXTRA_PUBLIC` paths to the hidden
  complement, keep phase, slot counts and interest inputs in decision rows, schema validation of the public record,
  blob-hash and partition checks).
- **B3** coverage that independently reconciles masks, shelves and pack contents, action descriptors, offer fates,
  RR78 evaluations, pair counts, helper ranges and fixtures; malformed or missing data returns a coverage failure with
  its game and field weight; add the review's five mutation cases and a missing referenced record as tests.
- **B4** quarantine and coverage attached to the accepted run (staged outputs or an immutable acceptance record
  required by every reader; resume verifies capture bindings and coverage receipts; archive mismatch persisted as a
  pass failure; coverage defects kept separate).
- **B5** budget bound to the run (shared per-host Phase 1 ledger including the smoke time already spent, frozen
  reprice receipt, finite positive limits, refuse an over-cap Linux forecast, launcher outputs charged, disk cut-off
  before accepting over-cap output) and **census-first dispatch** (a barrier after the 341 arrivals; their prefix
  weights preserved on a capped exit). Expose the checked census and accepted prefix as a file the rules module reads
  (fix B consumes it; agree the format by writing it into your report and a small reader function in
  `round32_check.py`).
- **B7, capture side**: carry the plan's base-to-network mask semantics explicitly (base = engine-legal table prefix,
  network = the policy mask; keep the wrapper layer if useful), capture the held base mask at scripted states, record
  scripted exclusions separately.
- Review points 8, 10, 12, 13, 14 (engine-backed PickPackCard legality and identity fixtures), 19, and should-fix 1-3.

**Rules.** As in `build_brief.md`: pinned files and rule modules untouched; only 980000-980999 copy-deals of the frozen
lists; no Mac; at most 4 cores, `nice -n 10`; at most 3 smoke games from `identity30.tsv` to prove the fixes on real
captures. Commit in small verified units; push; do not merge. Append a "Fix A" section to
`round32/build_report.md` (item by item, with test evidence). Final message: branch, head SHA, tests run and results,
open points numbered.
