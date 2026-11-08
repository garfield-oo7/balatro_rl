# Helper brief: Stage 2 build, step 5 then step 4: card adapter, shared helpers, memo; `Scorer`, `bounds`, compat layer

You are an Opus 5.5 helper building Stage 2 of the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`, HEAD
  5407462.
- **What you may edit or add:**
  - `scripts/rust_score.py` (extend it);
  - new modules under `scripts/` that steps 4-5 need (for example a card adapter and a Rust-importable
    `keep_sets` / `structural_combos` home, per R2);
  - new tests `tests/test_rs_score_*.py`;
  - 42404f6-side export scripts and notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:**
  - `scripts/pure_score.py`, `hand_features.py`, `honest_view.py`, `discard_menu.py` and `baselines.py`. The
    coordinator ports these in steps 6-8 and keeps their 42404f6 versions as the record.
  - Every existing test file, and `tests/parity/`, except to import it.
- **Not allowed:** commits, pushes, installs, sub-agents.
- **Cores:** at most 1 Linux core (`taskset -c 5`, `OMP_NUM_THREADS=1`). The Mac (`ssh mac`, up to 8 processes; see
  `notes/decisions/rust_port/mac_setup.md` and how `stage2/build/mac_batch.sh` did it) is for any big export.
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your new block is 755001-756999. The data from steps 1-2
  (seeds 751001-753999) is your main input.
- If the harness refuses a write, put the text in your final reply.

Environments:
- Rust side: `~/.cache/jdvenvs/py-rust023`.
- 42404f6 reference: the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`.
- Upstream: read-only.

## Read first

- `notes/decisions/rust_port/stage2.md`: decisions, binding. Decision 1 is still open with the owner; see below.
- `stage2/plan_draft.md` steps 4 and 5, and R1-R3.
- `stage2/facts.md`: sections 3, 4, 7 and 8.
- `stage2/build/notes_12.md`: the data, the exporter records and the mapping E finding.
- `stage2/build/notes_3.md`: `Board`, the RNG modes, the guard, and the open items "callers rerun" and `roll_counts`.
- Plan section 3, bounds, frozen context and the scoring compatibility layer
  (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:207-277, 315-326`).
- `stage0.md`: the `lucky_money`, two-Oops and `dollar_buffer` obligations.
- The Stage 0 prototypes for (i) bounds under `stage0/i/`.

## Build (test-first; write each test and see it fail before the code)

1. **Step 5:**
   - the card adapter: `rank_id`, suit and `nominal`, equal to 42404f6 on every 2.1 state, including Stone, Wild, and
     ranks changed by Strength or Death;
   - `structural_combos`, `draw_gaps` and `keep_sets` with byte-identical bodies over the adapter, giving the same lists
     in the same order on every 2.1 and 2.2 state;
   - joker and playing-card names from `centers.json`, and blind keys mapped to names;
   - the per-episode `discards_left` memo (R3): absent before the first play, stale afterwards, reset at `reset`,
     reproducing 42404f6 on every 2.2 step;
   - `Game.last_score.total` equal to `last_score_result.total` after every play.
2. **Step 4:**
   - `Scorer(game, hand=None, view=...)` with `score`, `total` and `bounds`; `score_total`; `mismatch_reasons`;
   - the low and high board edits: global N, per-joker odds, Misprint;
   - the `lucky_money` stream edit, sized to the worst-case roll count, with an after-preview advance assertion and a
     no-roll-is-0.0 assertion, failing closed;
   - the deterministic shortcut, with the static-vs-dynamic class agreement test (Q6);
   - the `dollar_buffer` switched-off gate;
   - every scoring-compatibility-layer item, each with a transferred-state test;
   - the two-Oops (`normal` 4) and retrigger fixtures;
   - the NOPEEK sequence rerun through the real callers (`Scorer` builds, `pure_score`-style calls) against 42404f6,
     call for call.

**Q1 is open with the owner.** It decides which `ScoreResult` fields the gate compares. Build and compare every field
Rust can produce: total, chips, mult, hand type, dollars, debuffed, `scoring_cards`, and `jokers_removed` /
`cards_destroyed` / `joker_creates` from a stepped clone. Report `breakdown` and `saved` separately as "not produced";
do not decide them. Keep the compared-field list in one constant, so the gate can change it.

On transferred states, editions follow mapping E (42404f6's no-bonus value). Do not treat the native G26 bonus as a
mismatch to fix; flag any native case for step 9.

Keep 42404f6 behaviour one to one. Report any mismatch you cannot explain; do not patch over it.

## Output

`stage2/build/notes_54.md` covering:
- the files and functions built;
- each test: its name, what it checks, pass or fail;
- per-field parity counts on the 2.1 states and the 2.3 bounds fixtures;
- the commands;
- open issues.

Final reply: a 10-line summary.
