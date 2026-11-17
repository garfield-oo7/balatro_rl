# Helper brief, builder A: Stage 3 steps 4-7 (shop boards and Valuation, BoardSequence and stage-2 arms, controller and arms A-E2, C3)

You are an Opus 5.5 builder on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`. Builder B is working
in parallel in the same worktree on steps 8-9.

## Your task
Do plan-draft steps 4, 5, 6 and 7, in that order. Each step's acceptance check must pass before the next step starts.
- **Step 4:** shop-origin boards on the pad route, `Valuation` stage 1 and `hand_pool`.
- **Step 5:** `BoardSequence` and the stage-2 arms. Build the 2.4 fixtures it needs (O6/O8/O9 and the rest), with
  seeds 794001+. If per-hand RNG and mutation checks need deeper records, rerun the stage-2 arms on the Mac with deeper
  hooks (notes_123 open point 3).
- **Step 6:** the controller, arms A-E2 and the shop driver. Settle notes_123 open point 4 here: either refresh
  `SeenJokers` on hand-play steps, or show the case never occurs. Use `current_round`, `DiscardsLeftMemo` or
  `round_interest`, never 42404f6's scratch keys.
- **Step 7:** C3, with owner decision 3 as written in the plan draft.

Write your notes to `notes/decisions/rust_port/stage3/build/notes_4567.md`, in the same layout as notes_123.

## Files
- **You own:** `scripts/rust_score.py` (additive changes only; the Stage 2 gate must stay green),
  `scripts/rust_shop_state.py`, and new modules for the shop, valuation and C3 ports.
- **Tests:** `tests/test_rs_shop_valuation.py`, `test_rs_hand_pool.py`, `test_rs_board_sequence.py`,
  `test_rs_shop_decisions.py`, `test_rs_deck_value.py`.
- **Data:** `stage3/regen/` (add, don't rewrite: extend the manifest) and `stage3/build/`.
- **Do not edit** builder B's files: anything for `baselines`, `lookahead`, `shop_view`, `shop_head` or
  `slot_head`.

## Limits (both builders)
- **Linux:** at most 1 core, `taskset -c 4`, `OMP_NUM_THREADS=1`. Linux is only for short checks. Every batch runs on
  the MacBook.
- **Mac:** `ssh mac`, worktree mirror `~/jru/wt`, notes in `mac_setup.md`. **Your share: at most 2 processes.** The other
  builder has the other 2. Do not rsync over the whole mirror while the other builder runs there. Use your own mirror
  instead: `~/jru/wt_<A|B>`, made with the rsync line in `mac_gate.sh` with the target changed. Write a one-line
  `COMMIT` file.
- **Seeds:** only from your sub-blocks in `stage3/plan_draft.md` "Ground rules". Never game seeds 100000-100299 or
  200000-200029.
- **Not allowed:** training, panels, `reevaluate.py`, `scripted_shop.py --record`, anything under `data/`, the main
  checkout, the frozen checkout (read and import only), `~/personal_projects/jackdaw-balatro` (read only), commits,
  pushes, sub-agents.
- **Tests first:** each step writes its failing tests and its negative controls first, then the code.
- **Mismatches:** class each one as in the plan draft. Never exclude an unexplained mismatch to get a pass: report it.
  A first divergence blamed on a rule fix needs a switched-off control run on that node (`stage3.md` decision 6).
- **Before you finish:** run `mac_gate.sh 2` on your own mirror (pass the mirror path; edit a copy of the script if
  needed, never the original). It must give 0 failed, 0 errors and 0 skipped.

## Read first
- `notes/decisions/rust_port/stage3.md`: decisions 1-9 and the steps 1-3 record, with its carried points.
- `notes/decisions/rust_port/stage3/plan_draft.md`: ground rules and your steps.
- `stage3/facts.md`; `stage3/build/notes_123.md`, which describes what steps 1-3 built and the data in
  `/tmp/jru/stage3_*` and on the Mac in `~/jru/tmpdata/stage3_*`, with the manifest at `stage3/regen/MANIFEST.json`.
- `scripts/rust_shop_state.py`, `scripts/rust_score.py`, `scripts/rust_view.py`, `tests/parity/`.

## Final reply
A 10-line summary: what was built, the counts, the test results, any unexplained mismatch, open points.
