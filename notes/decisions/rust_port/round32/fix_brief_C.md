# Round 32 fix brief C (capture head) after code review r2

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first).

**Goal.** Make the capture, checker and dispatcher on the Round 32 capture head pass code review r3, so that the
30-pair identity batch and the Phase 1 capture can run. This is the last review round. Each fix must make a
whole *family* of defects impossible by construction, not just the probe that found it. Read
`round32/process_note_review_rounds.md` first: r1's examples were fixed one by one and r2 found new members of every
family.

**Start.** Branch `t3/round32-fix-c` from `origin/t3/round32-fixes` (ad3b532b2). Read:
- the r2 review `notes/decisions/rust_port/advisor/round32_code_review_sol_r2.md` (`git show
  origin/round32:<path>`);
- its probe `round32/facts/cr_sol2_probe.py` (it reads fix A's smoke output at
  `/home/lostcase/.t3/worktrees/balatro_rl/t3-7cb1a6bd-61ec7366cec35b4e/runs/round32_fixa_smoke/walk1_13`, read only);
- the frozen plan `round32_plan.md` (v4), amendment `round32/amendment_A1.md`;
- `round32/build_brief.md` (rules, limits, models), the "Fix A" section of `round32/build_report.md`.

**Do not edit** `scripts/round32_rules.py` (an analysis child owns it, in a separate checkout). Do not touch **crash
handling** (fix A point 3) or **which masks the capture reads** (fix A point 5): amendment A2
(`round32/amendment_A2.md`, under review by both seats) decides both, and you will get a steer with the frozen text.
Leave both as they are until then.

## Items (r2's text is the specification; the property below is the acceptance)

1. **B1 certification is recomputed, never read.** `certification_failures` and the production receipt must rebuild
   the verdict from the accepted files:
   - exactly the 30 pinned keys in each cell (off and on);
   - each line and receipt hash re-verified;
   - the on/off comparison and the coverage tally recomputed;
   - the acceptance-ledger digest bound into the receipt;
   - a start and a stop row for the manifest's run ID, on the right host and the reviewed head;
   - Linux certification for every production route, plus a Mac certification when the Mac produces.

   On a mismatch, record the first failure, keep it (later shutdown errors must not replace it) and terminate
   in-flight work. Do not drain it (`round31_dispatch.py:303-311,335-365` drains; do not inherit that). Regression:
   r2's empty-ledger probe fails.
2. **B2: the public document is an allowlist at every level.**
   - Exact keys for the top level, every record envelope and every nested public shape.
   - Unreferenced blobs are rejected.
   - The same validator runs on write (capture) and on read (`load_public`, every loader).

   The deployed reader must never return bytes outside the allowlist. Regression: r2's unreferenced-RNG-blob probe
   fails at read and at write.
3. **B3: coverage rebuilds and compares whole records.** For each record family:
   - Rebuild the expected canonical record independently from the trace, the archive line and the table/events.
   - Compare whole canonical records, not chosen fields.
   - Reject duplicates and omissions.

   The families: dealt cards (the full ordered brief), visit identities (shop entries and exits, pack return
   phase, no shop visit for tag packs), helper and resolved descriptors (including steps with no decision row),
   CashOut count, order and interest (from the archived interest series and the trace's blind progression), shelf
   briefs on every row a rule reads (K12's displayed price), forced/card masks and target info, offer-point
   metadata and transitions.

   A failure blocks its field and keeps the game's weight; it never raises. Regression: r2's four probes (dealt rank,
   visit, helper identity in both copies, erased CashOuts) each fail their field, plus a test per family that alters
   one field the comparison was not written for, so a field-picking checker would miss it.
4. **B4, capture half.** Every capture-on line gets a persisted coverage receipt, including a line with no capture
   parts (all fields failed). Provide one function that returns a **finalized accepted-run snapshot**, which the
   analysis driver will call. It checks the current run path, disposition and ledger digest, and refuses an
   invalidated or incomplete run. `read_prefix` must recompute the prefix from that snapshot or verify it against
   the snapshot; it must not trust a printed status. Document the snapshot's format in the report.
5. **B5: the budget is cumulative across launches and retries.**
   - Certification and production require the campaign ledger (`~/personal_projects/balatro_rl/runs/round32_phase1/
     host_ledger.jsonl` on each host) and its prior charges.
   - Launch and settlement are serialized per host, for example with `flock` on the ledger.
   - Settlement uses verified worker termination and a conservative time bound. Consider running each worker in a
     systemd user unit with `RuntimeMaxSec`, control-group kill, and a stop row written on exit. The unit's own
     accounting then bounds the time, which needs less custom ledger code than mtimes and heartbeats.
   - Writes between disk scans are bounded, including staged, crash and launcher files.
6. **Fix A point 15.** Verify all list pins before any job starts. Refuse a later pin mismatch, including at the
   fixture-list read. Do not turn `SystemExit` or interrupts into missing fields.
7. **Should-fix:** keep the earliest failure reason in the manifest and log, with the game key and run ID.

## Rules

As in `build_brief.md`:
- Pinned files and rule modules stay untouched, and so does `round32_rules.py`.
- Only 980000-980999 copy-deals of the frozen lists; no Mac.
- At most 4 cores with `nice -n 10`; the box is loaded by other work, so keep runs short.
- At most 3 smoke games from `identity30.tsv` at your final code. Charge them to the campaign ledger.

Each r2 probe becomes a regression test that fails before your fix; show it. Commit in small verified units and push;
do not merge. Write `round32/fix_report_C.md` item by item, with test evidence, the smoke result, and every new
constant or interpretation numbered. Final message: branch, head SHA, the tests and results, the open points.
