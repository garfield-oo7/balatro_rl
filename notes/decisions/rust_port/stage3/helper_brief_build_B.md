# Helper brief, builder B: Stage 3 steps 8-9 (hand players and lookahead nodes; shop view and heads)

You are an Opus 5.5 builder on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`. Builder A is working
in parallel in the same worktree on steps 4-7.

## Your task
Do plan-draft steps 8 and 9, plus the step 2.2 data that step 8 needs.
- **2.2, the lookahead node records:** seeds 793001+, stored per node as id arrays and totals in npz, generated on the
  Mac. Add a regen script under `stage3/regen/` and add its own manifest file. Do not rewrite `MANIFEST.json`;
  builder A also adds to that folder.
- **Step 8:** greedy, greedy-discard, lookahead and menu-argmax, with the plain evaluator. Replay the CLI's
  worker-chunk RNG seeding.
- **Step 9:** the shop view, shop head and slot head. Rebuild the compatibility encoder field by field. Aura is the
  allowed difference, and must be cited. Any field that cannot be rebuilt is reported per field as an owner question.
  Never drop a field.

Write your notes to `notes/decisions/rust_port/stage3/build/notes_89.md`, in the same layout as notes_123.

## Files
- **You own:** new modules for the hand players and the shop view and encoder ports.
- **Tests:** `tests/test_rs_lookahead.py`, `test_rs_baselines.py`, `test_rs_shop_view.py`,
  `test_rs_shop_head.py`, `test_rs_slot_head.py`.
- **Data:** your files under `stage3/regen/` and `stage3/build/`.
- **Do not edit** `scripts/rust_score.py` or `scripts/rust_shop_state.py`. Builder A owns them. If you need a
  change there, put a wrapper in your own module and list the change you would want in your notes.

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
