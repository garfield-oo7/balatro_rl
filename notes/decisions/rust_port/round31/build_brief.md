# Round 31 build brief (LD, the last-hand dig)

**Goal.** Build the code that the frozen Round 31 plan needs before any game is played: the LD rule, its arms and
admission, the checker, the list script and the pilot dispatcher, each with tests. No game, smoke, shadow run or
training happens in the build; the coordinating thread runs those after a fresh Sol code review.

**Read first, in this order.**
1. `notes/decisions/rust_port/round31_plan.md` (v3, FROZEN, sha256 9999c71a...) and
   `notes/decisions/rust_port/round31/amendment_A1.md` (A1 wins where they differ). Sections 2 (LD exactly), 3 (Stage
   F items F1-F8), 4 (the comparator, dispatch, stops, readouts) and 7 (the build list) are your specification.
2. `notes/decisions/rust_port/round31/facts/plan_facts_code.md` and `plan_facts_ops.md`: code paths with line numbers
   (LH v2 `choose` and `note`, LHF plain path, `rust_score` high board, routing and guards in
   `rust_scripted_shop.py`, the panel driver, the Round 29/30 checkers).
3. Precedent: Round 30's DC build (`scripts/dc_rule.py`, the `dc` arm wiring and `ROUND30_*` admission in
   `scripts/rust_scripted_shop.py` and `scripts/rust_shop_panel.py`, `scripts/round30_check.py`, `tests/test_round30*.py`).
4. `AGENTS.md` (joker reorder never drops; `tests/test_ao_rule.py`), `notes/minimum_tests.md`.

**Deliverables (plan section 7 plus A1 item 4).**
1. `scripts/ld_rule.py`: `LDHand(lhf_rule.LHFHand)` per plan section 2 (trigger state, bound U, candidates C1/C2/
   fallback with the Bell rules, the public-key ranker over `structural_combos_v2`, D = 16 by count, seeds 909540,
   `note` passing the baseline index, `ld_log` and `declined` rows, the shadow mode), `module_sha256()`, `config()`.
2. Arms `LHF2RR78LDAOa4` and `LHF2RR78LDsAOa4` (`ld=True` / `ld="shadow"`, `ao=True`), `ROUND31_ARMS` in
   `tests/test_ao_rule.py` `PINNED_ROUTES`, `ARM_THRESHOLDS` at the baseline's value.
3. The Round 31 admission (route P on 980000-980999, the pinned list files only, these two arms only, bypassing
   `check_round29_deal` in the `:545-546` pattern; refuses an LD arm outside its named (copy, deal) list and outside
   all reserved ranges); hand-event steps on; the `ld` identity block. `ROUND30_RESERVED` / `ROUND30_HELD` untouched.
4. Per-step `(step, action, state_hash)` traces for the shadow, smoke and pilot games, and the live pre-action step on
   replayed shop and pack events.
5. `scripts/round31_lists.py`: the shadow (377 + 60 + 30), smoke (36), screen (20 hidden-only + 40 no-candidate) and
   pilot cell lists exactly as the plan defines them, from the world loader, with an output sha256 manifest. Commit
   the generated lists under `notes/decisions/rust_port/round31/lists/`.
6. `scripts/round31_check.py`: the Round 31 archive comparator (plan section 4, including the `ld_*` strip list, the
   LD cut, the ordered shop and pack comparison, the two modes), the F3(c) and F6 shadow checks, the Stage P stops
   1-9 (stop 6 as A1 item 1), and the readouts.
7. The dispatcher and launcher for F5, F8 and Stage P: cell barriers (pilot only; none for the smoke, A1 item 2), a
   per-game checker gate before a worker's next game, a hard deadline that terminates in-flight work, power-pause
   intervals on the same monotonic clock as the game timers and pause-corrected active worker-seconds, the pmset gate.
   Tested on fixtures: a failure at a game boundary, an expiry during a game, a pause overlapping a game.
8. Tests that settle the build-level Stage F items, failing first where they test new behaviour: F1 (LHF plain vs LH
   v2 all-zero), F2 (routing and rows, both responding paths, both step-aside paths, a changed LD action), F3(a-b)
   (each named source class with at least 200 forced roll outcomes, monotonicity), F4 items 1-7. Record which pass,
   with evidence, in `notes/decisions/rust_port/round31/build_report.md`.

**Rules.**
- Do not edit the pinned files: `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_score.py`, `public_view.py` and the
  other `V2_SOURCES`, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py`, `native/`.
  `tests/test_round30.py`'s D1 pin and `tests/test_round29.py`'s pins must keep passing.
- No games on the archive deals, no Mac jobs, no training. Fixture states only, built as the existing tests build them.
- Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` (official jackdaw 0.2.3; `rust_score.api_available()`
  is False). Run tests with at most 4 cores, `nice -n 10`. Keep `/tmp` use small; route big output to `/dev/shm` if
  you hit EDQUOT.
- If a plan rule cannot be built as written, stop that item, write the conflict in the build report with evidence,
  and continue with the rest. Do not reinterpret the frozen plan.
- Commit on your branch in small verified units; push the branch. Do not merge into `round31` or `main`.
- The report ends with: branch, head SHA, tests run and their results, every deviation or open point numbered.
