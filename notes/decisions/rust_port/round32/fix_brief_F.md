# Round 32 fix brief F (Phase 1 analysis: card set from the pinned center table)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first). Use the `tdd` skill.

**Goal.** Repair the Phase 1 analysis defect that the fresh Sol result review found, regenerate the Phase 1 result
from the same accepted snapshot, and show exactly what changed. Read the review first:
`notes/decisions/rust_port/advisor/round32_phase1_sol.md` (verdict NOT SOUND).

**The defect.**
- `round32_capture.card_brief` (`scripts/round32_capture.py:397`) writes `"set": str(c.get("set") or "")`. The Rust
  public snapshot has no top-level `set`, so every captured card has `set == ""`.
- The center key (`key`) is captured correctly.
- `round32_rules.py` uses `o["set"]` in:
  - K13's offer choice (around :367);
  - the baseline Joker-purchase exclusion (around :619);
  - the by-set readouts (around :1363, :1385, :1389, :1416).
- The coverage checker rebuilds with the same serializer, so the gap passed coverage.
- The synthetic tests put "Joker" into the input directly (`tests/test_round32_rules.py` around :172).

**Where.** Work in the existing worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32-r3`. Do not create another:
the owner is short of disk. Branch `t3/round32-p1fix` from `origin/round32`. **Do not change** the capture,
dispatcher or checker files (`round32_capture.py`, `round32_dispatch.py`, `round32_check.py`, `rust_scripted_shop.py`,
`rust_shop_panel.py`). The capture head stays `cb467126a`, and no game is replayed. Change only the analysis:
`scripts/round32_rules.py`, `scripts/round32_phase1.py` if needed, and their tests.

## Items

1. **Derive each card's set from its center key.** Use the hash-pinned center table, the same pinned `centers.json`
   the capture checks (`round32_capture.py` around :174), through the existing center-set lookup
   (`scripts/rust_view.py` around :65) or an equivalent read of that pinned file.
   - Do it in one place, where the rules load a game, so every consumer gets it.
   - A captured non-empty `set` that disagrees with the table is an error.
   - An unknown or empty key gives `unknown`, never "Joker" and never a silent blank.
   - Check whether anything else in the rules or the driver reads a field the Rust snapshot does not carry. Name
     each one, and fix it the same way or show that it is populated.
2. **Tests on real captures, not only synthetic ones.**
   - **K13 anchors:** use Sol's four games: s1 980003 (early, step 24), s1 980607 (mid, step 70), s1 980552 (late,
     step 133) and s3 980430 (late, step 134). Read them read-only from the Linux copy
     `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac/`, verified against `phase1_mac.SHA256SUMS`.
     Assert that each rule's first anchor is the one Sol reports.
   - **Baseline exclusion:** the baseline Joker-purchase exclusion recognises a real Joker buy.
   - **No blank sets:** no by-set readout key in a real game has a blank set.

   Each test must fail at the current `round32` head; show it.
3. **Regenerate Phase 1** from the same accepted snapshot.
   - Run `scripts/round32_phase1.py` on the Linux copy of the production output, with coverage recheck on (the
     default).
   - The driver checks the snapshot's ledger digest against the host ledger the run is bound to. If it refuses
     because the Linux copy is not on the Mac or the ledger path differs, do not weaken the check. Stop and report.
     The coordinator will run it on the Mac's analysis copy instead.
   - Commit your code first: the driver refuses uncommitted code.
4. **Diff the old and new results.** Compare the new result with the published one
   (`round32/results/phase1_result.json.gz`) row by row:
   - every rule and window's status, gate, roster, both E_max values, deals, copies, W_1 and reason;
   - the K11 share;
   - the readout keys.

   Every change outside K13 and the by-set readouts needs an explanation. Write the new table as
   `round32/results/phase1_table_v2.tsv` and the full result as `round32/results/phase1_result_v2.json.gz`. Keep v1.
   The diff goes in your report.

## Rules

- No games are played. Read the production copy only.
- At most 4 cores with `nice -n 10`; Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Keep `/tmp`
  use small.
- Commit in small verified units and push. Do not merge.
- Write `round32/fix_report_F.md`: the change, the tests (red, then green), the full old/new diff, and anything else
  you found reading an absent field.

**Final message:** branch, head SHA, test results, the new K13 rows (status, E_max values, deals), any other changed
row, and open points.
