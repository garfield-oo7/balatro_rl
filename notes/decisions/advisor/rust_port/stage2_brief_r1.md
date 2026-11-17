# Council review, Stage 2 round 1: scoring stack of the jackdaw Rust port (balatro_rl)

You are one of two independent reviewers. The other is a different model, working in parallel on the same brief.
- Stage 2 passes only when both reviewers say AGREE with no open objection.
- Every objection cites file:line, an output file, or a command you ran.
- There are up to three rounds. Anything still disputed after round 3 goes to the owner.

## Context

balatro_rl trains a MaskablePPO agent to win Balatro (Red Deck, White Stake) in the `jackdaw` simulator. It is porting
from jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3 **one to one**.
- **What may differ:** only named Rust game-rule fixes, each with a source line and a reproducer, and Aura's choosable
  target.
- **What blocks:** an unexplained mismatch blocks the gate.

The plan is frozen: `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, sha256 3ea36fa8...1d1be. Stages 0 and 1
passed (`notes/decisions/rust_port/stage0.md`, `stage1.md`).

**Stage 2** is the plan's stage table row 2 (plan:159), with sections 3 and 5:
- **Builds:** `rust_score.py`, both `hand_features` passes, `honest_view.py`, `discard_menu.py`, and the converter and
  exporter.
- **Gate:**
  - A on the regenerated golden walks;
  - the discard-menu fixtures;
  - the converter round-trip and field audit;
  - the rare-case fixtures;
  - C on 300 non-panel games;
  - the honest-menu speed table.

## Read (repo root `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`)

- **The stage report:** `notes/decisions/rust_port/stage2.md`. It holds:
  - decisions 1-18, of which decision 1 is the owner's answer to Q1 (compare 11 fields, `saved` included);
  - what was built;
  - the results against each plan-row test;
  - the rule fixes proposed for admission;
  - the open items.
- **Supporting:**
  - `stage2/facts.md`, `stage2/plan_draft.md`;
  - the build notes `stage2/build/notes_3.md`, `notes_12.md`, `notes_54.md`, `notes_678.md`, `notes_9_10.md`,
    `notes_11_13.md` and `notes_saved.md`, with their follow-up sections;
  - the outputs under `stage2/build/` (`out_12/`, `t11/`, `c12/`, `speed13/`).
- **Code:**
  - `scripts/rust_score.py`, `rust_view.py`, `hand_combos.py`, `rust_rng.py`, `hand_features.py`, `honest_view.py`,
    `discard_menu.py`, `discard_fixture.py`;
  - `tests/parity/convert.py`, `exporter.py`, `check_convert.py`;
  - the tests `tests/test_rs_*.py`.
  - The whole change: `git diff 5066526 HEAD -- scripts tests`, where 5066526 is the start of Stage 2's work.
- **Decision log:** `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, the rows from "Stage 2 started" on.
- **Environments:**
  - Python side: the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` (`py-42404f6`).
  - Rust side: `py-rust023`.
- **Data:** test data in `/tmp/jru/stage2_*`, with manifests in the repo.
- **Sources:**
  - upstream, read-only: `git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`, and `11580aa:docs/parity/gaps.md`;
  - Lua 1.0.1o: `/tmp/balatro_src_1.0.1o/`.
- **The suite:** `OMP_NUM_THREADS=1 JRU_P1_STRICT=1 taskset -c <your core> ~/.cache/jdvenvs/py-rust023/bin/python -m
  pytest -q tests/test_rs_*.py tests/test_fast_enumeration.py` takes about 13 minutes on one core. The 42404f6-side
  checks run with `~/.cache/jdvenvs/py-42404f6/bin/python -m pytest -q tests/parity/check_convert.py`.

## Questions

1. **Gate.** Does Stage 2 meet its row? Is every listed test present and passing, or deferred by a recorded decision you
   accept? Name anything missing or weaker than the row asks. Check in particular:
   - golden walks regenerated on non-panel seeds, with the frozen tests' minimums (decision 6);
   - "every field `Scorer.bounds` returns", read per the owner's decision 1;
   - the discard-menu intermediates;
   - C's coverage (decision 17).
2. **Coordinator decisions.** These were taken without the council, and the gate confirms them: decisions 2-18 in
   `stage2.md`. Confirm or object, item by item. Look hardest at:
   - 8: G40, refusal by next action, with a native reproducer;
   - 10 and 14: the non-scoring A classes, and 1,388 / 2,251 obs cases equal;
   - 15: the `saved` stepped clone given one more hand;
   - 18: `global[232]` written back.
3. **Admission.** Is each proposed rule fix (the `stage2.md` table; full rows in `notes_9_10.md`) correctly evidenced?
   Each needs the Rust, 42404f6 and Lua lines, a transferred-state or native reproducer, and a switched-off gate that
   gives 42404f6's values. Check at least two Lua citations yourself. Should any be held, or put to the owner?
4. **Soundness.** Check each of these against plan section 3 and 42404f6, with nothing approximate:
   - the board routes (clone, `replace_state`, `from_dict`);
   - the NOPEEK counter and its consumption points;
   - the bounds edits, including the `lucky_money` stream search and its fail-closed checks;
   - the compatibility layer items;
   - the stale `discards_left` memo;
   - the converter mappings, with the history they need.
5. **Harness integrity.** Are there tests that could pass vacuously? Look for skips, conditional evidence, pinned counts
   without attribution, or controls that could not fail. Is there now exactly one converter and one state-diff
   definition in the suite?
6. **Speed (not a gate; decision 16).** Is the measurement sound? The figures: 0.19-0.25x 42404f6 on random play; the
   call-site count `notes_11_13.md`, Follow-up 1. Is the coordinator's treatment right? It treats sharing the avoidable
   reads as a Stage 2-compatible fix, and a score-with-edits API (branch `jackdaw-score-api`) as a plan amendment after
   this gate. Must anything about speed be done before Stage 2 passes?
7. **Verdict:** AGREE, AGREE WITH CHANGES (give the exact changes), or OBJECT (blocking). Keep blocking items apart from
   refinements that later stages can settle.

## Disclosures

- **Reports saved by the coordinator.** Where a helper's harness refused writes, the coordinator saved the report.
  Helpers wrote some step 4 code before its tests; the controls' failing evidence is in `notes_54.md`.
- **A misreading, corrected.** The step 13 note first said "about 10 `to_dict` per decision". That was a misreading of
  the profile: the views share the decoder. It was corrected after the call-site probe, on the owner's explainer page
  too.
- **Concurrent runs.** Several suite runs overlapped helpers' edits. The final clean run is recorded in the decision log
  after this brief.
- **Data on tmpfs.** The test data lives on tmpfs (`/tmp/jru/...`). The commands to regenerate it are in each notes file.

## Limits

- **Read-only:** do not edit any repo file except your output file, and make no commits.
- **Cores:** at most 1 core (`taskset -c 6` for Sol, `taskset -c 7` for Opus). Check `uptime` first.
- **Seeds:** never game seeds 100000-100299 or 200000-200029.
- **Not allowed:** training, panels, `reevaluate.py`, `scripted_shop.py --record`, anything under `data/`, anything
  upstream, Fable sub-agents.

Write your review to `notes/decisions/advisor/rust_port/stage2_<sol|opus>.md`. If the write is refused, put the full
text in your final reply.
