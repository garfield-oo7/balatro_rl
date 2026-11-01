# jackdaw upgrade: facts (JOB 1 pin ca0c061 -> 42404f6; JOB 2 Rust 0.2.2 speed)

Written 31 Oct 2026 by the jackdaw-upgrade thread (worktree `jackdaw-42404f6`). Two fact-finders worked independently
from the same brief: Claude Opus (this thread) and GPT-6.1-Sol (T3 delegate_task, read-only, round 1
`jackdaw-upgrade-sol-facts-r1`). Section 9 says what the reconciliation changed. Decision log:
`notes/decisions/jackdaw_upgrade_campaign.tsv`. Status labels: **AGREED** (both found it, or one found it and the
other checked it), **OPUS** / **SOL** (one side only, checked by the other in round 2 below), **OPEN** (needs a run
the box cannot take yet).

## 1. Versions and history
- AGREED. `requirements.txt:9` pins `TylerFlar/jackdaw-balatro@ca0c0616315eb19f08192d9ac08458ebef7b2487`.
- AGREED. `42404f61538439576be90ba471a7d543195e7ffb` is upstream main's last Python-engine commit on the mainline:
  dated 22 Oct 20:14 -0700 (23 Oct SGT). The next first-parent change, `b539372`, merges the Rust port.
  `git log ca0c061..42404f6` holds PRs #26-#30 and the Cerulean Bell fix.
- AGREED (correction to the brief). "#31" is **issue** #31, fixed by commit `fd00874` on branch
  `fix/issue-31-cerulean-bell` (merge `953b9e5`), not a pull request (`GET /pulls/31` -> 404; the issue is closed).
- AGREED. Upstream main `a9604a6` is version 0.2.2; tag v0.2.2 (`aadf138`) differs from it by one line of
  `docs/arena.md`.

## 2. The breakage and our patches of jackdaw internals
- AGREED. `scripts/balatro_wrappers.py:68-98` replaced `_jw._card_combos` with a 3-argument cached wrapper. At 42404f6,
  `_card_combos(legal_cards: tuple, first, stop, required=None)` (`gymnasium_wrapper.py:88-103`, stop exclusive), and
  `_cached_card_actions` (lines 109-124) calls it with 4 arguments. **Reproduced** (Opus, my 42404f6 venv):
  `reset` builds a 2-entry table; the first `step` (SelectBlind, which deals a hand) raises
  `TypeError: _fast_card_combos() takes 3 positional arguments but 4 were given` at `gymnasium_wrapper.py:123`.
  Accepting a 4th argument would not be enough: the 3rd argument changed from inclusive max to exclusive stop.
- AGREED. Upstream now caches card actions itself (PR #27): `_cached_card_actions`, lru 128 entries, selection spaces
  up to 1,024 combos; `_target_action` lru 1024; the budget subsample runs **after** the cached population is
  fetched, with the current `CARD_COMBO_BUDGET`. So `set_combo_budget` (218 full table / 200 legacy dropout) and
  `set_action_space` (`MAX_ACTIONS`, 500 or 640) keep their meaning; both globals are still read at call time
  (lines 146, 149, 234, 298, 382). `FactoredAction` is the same frozen dataclass; our interning is now redundant.
- AGREED. `BALATRO_FAST_ENUM=0` stops the patch being installed but does not undo one already installed in the process.
- OPUS, built test-first (allowed before the plan): `tests/test_fast_enumeration.py` plays the same seed and random
  actions with the patch and with jackdaw's own functions, budgets 218 and 200, and requires identical tables at
  every step. Red on 42404f6, green on ca0c061; fix: `install_fast_enumeration` returns when jackdaw has
  `_cached_card_actions`. Green on both.
- AGREED. `tests/test_slot_head.py:64` calls `jw._card_combos(np.arange(h), 1, 5)`; at 42404f6 the 5 is an exclusive
  stop (sizes 1-4), so that test fails even with the patch gone. `scripts/slot_head.py:48` enumerates with its own
  `itertools.combinations` and is not affected by the signature.
- AGREED. Other internals we touch still exist at 42404f6 with compatible signatures: `_inner`, `_adapter.raw_state`,
  `_action_table`, `_build_obs`, `_rng`, `_subsample` (`failure_analysis.py:132-145` patches it; 3-arg interface kept),
  `observation._compute_hand_analysis / encode_global_context / encode_playing_cards_batch` (honest_view), and the
  engine imports (`scoring.score_hand`, `ScoreResult`, `rng.PseudoRandom`, `card._sort_id_counter`,
  `game._joker_end_of_round_effects`, `hand_eval.evaluate_hand`, `blind.Blind`, `economy.spendable_dollars`,
  `data.prototypes`, `data.enums`, `data.hands`, `card_factory`, `hand_levels`). `git diff ca0c061 42404f6` shows no
  signature change in scoring, card_factory, hand_levels, economy, blind, card; hand_eval reorganises `get_x_same`
  internally, same signature.

## 3. Cerulean Bell (issue #31): engine and action table
- AGREED. Engine: `forced_card_index()` helper; play and discard clear every card's forced flag after validating the
  selection; flags also clear on blind disable and blind win (`game.py`, `_clear_forced_selection`). Before, a played
  or discarded forced card **kept** the flag, so when dealt again in a later round, at any blind, every play and
  discard had to include it, and a later Bell round skipped its roll. That is a rules fix our mask never supplied.
- AGREED. Action table: `ActionMask.forced_card` is new; `_enumerate_actions` passes it to `_card_actions`, which
  **drops** every PlayHand/Discard combo without the forced card. For 8 cards: 218 -> 99 combos per block. Our wrapper
  (`balatro_wrappers.py:173-198`, note 6) keeps the full table and masks those entries. With upstream's filter, index k
  no longer means the k-th lexicographic combo of the hand; the Discard block and every later action type move up.
- AGREED. Consequences:
  - Every network's base logits are per index and were trained on the full table, so under Cerulean Bell they point at
    different combos.
  - The scored menus follow the live table (`hand_features.py:165-177`, `discard_menu.py:97`), so the menu bias stays
    aligned with the new slots, but the base logits do not.
  - `slot_head.slot_layout` (`slot_head.py:39-75`) assumes full blocks, keyed only by hand size, hands > 0 and
    discards > 0; it has no forced-card input. Under the filtered table its card and kind features describe the wrong
    slots. Affected recipes: slot01, slot01both, gapw01, ft01.
- AGREED (round 2 verified `blinds.json` `showdown: true`; `blind.py:553-569` allows showdown bosses when
  ante % 8 == 0). Cerulean Bell is a showdown boss, so in our runs (which end at the win) it shows up only at the Ante 8 boss: the blind that decides a win. The
  index shift therefore lands on exactly the decision the project's headline number (win rate) depends on.
- Decision for the plan (not a fact): keep our full table plus mask (undo upstream's filter for our envs, take the
  engine fix), or accept the filtered table.

## 4. Face-down observation (PR #30)
- AGREED. At 42404f6 (`observation.py`), computed from face-up hand cards only: global [211:223] hand-type indicators,
  [223:226] base chips/mult/score, [226] score/blind ratio, [227:229] flush/straight proximity, [230:232] outs, [234]
  urgency, and hand-card feature 13 (in the best hand). [232] becomes face-up debuffed / **full** hand size. A
  face-down **joker** (Amber Acorn, also a showdown boss) encodes only its position (feature 9); all else is zero.
  Dimensions unchanged. Interest [229] and spendable [233] unchanged.
- AGREED. Our `honest_view.hide_in_base_obs` (`honest_view.py:63-77`, used by run07 onward via `hand_features.py:315`)
  already recomputes [211:235] and the hand rows from face-up cards when a hand card is face down. Differences from
  #30: our [232] divides by the **face-up** hand size (we overwrite upstream's value, so honest agents keep ours); we
  never blank face-down jokers, so #30 changes honest agents' joker rows under Amber Acorn.
- AGREED. Who is affected: run01-run06 (legacy and hand-feature observations) get the corrected base hand features
  when a card is face down (The Wheel, The House, The Mark, The Fish); every recipe gets blanked joker rows under
  Amber Acorn. run05/05r/06's own legacy features are not made honest by the base-encoder fix. Direction and size of
  the panel change: OPEN (a hypothesis until the replay).

## 5. Equivalence claims (#27, #28, #29)
- AGREED. #27 (cached enumeration, snapshot reuse, encoder micro-optimisations) claims identical values, exceptions,
  RNG calls and order; #28 (one lazy JokerContext per scoring pass) claims equivalence for normal states; #29
  (table-driven TW223 warm-up) claims bit-identical. #26 adds upstream golden trajectories (fingerprints of state,
  RNG, observations, masks, tables, rewards) and action tapes.
- AGREED after round 2 (wording narrowed). Differential check: 200 random-play episodes (seed prefix EQTAPE, seeds
  1000-1199, same action indices) on both versions in separate venvs. The recorded per-step digests match on all
  **1,815 of 1,815 steps**: 48-bit SHA-1 of every post-step observation array and of the pre-step action table, plus
  action index, table length, reward, terminated, truncated (`/tmp/jdu/eq/tape.py`). Not recorded: reset
  observations, full state, RNG state, `info`, ante, joker count. All 200 episodes ended by game over, none truncated;
  no step had a face-down hand card, a face-down joker or a forced card. Random play loses early, so this covers the
  early game only; the panel replay is the real check (section 6).
- OPUS (measured 31 Oct, niced beside ft01; both venvs, worktree `runs/` linked so nothing skips). Full suite:
  **ca0c061 154 passed, 0 skipped**; **42404f6 151 passed, 3 failed** (with the fix). The three failures:
  `test_honest_view::test_honest_observations_are_bit_identical_to_the_fixture` and
  `test_pure_score::test_legacy_observations_are_bit_identical_to_the_fixture` fail because `tests/fixtures/42404f6/`
  does not exist (`tests/golden.py:27`, by design: fixtures are recorded on purpose after the checks);
  `test_slot_head::test_layout_matches_jackdaws_enumeration_for_every_hand_size` is the `_card_combos(..., 1, 5)`
  signature change in the test (section 2). Everything else passes on 42404f6, including the shop C, lookahead,
  run10 (640 actions), forced-card, pure_score guard and full-combo-table tests.
- OPUS. Cross-version fixture check: on 42404f6, with `golden.jackdaw_commit` redirected to `ca0c061`, both golden tests
  **pass**: the honest observation (run07 onward: hand summary, menus, `global`, `hand_card`; 120 seeds, at most 200 steps each:
  2,357 states, 5 face-down hand states from the walk plus 4 injected; legacy fixture 2,353 states) and the legacy fixture (run05r, run06: only our `hand_summary` and `menu`, not
  jackdaw's `global` / `hand_card`) are bit-identical to ca0c061's fixtures. Both walks (`tests/test_pure_score.py:65-78`, `golden_walk`) take
  random legal actions on panel seeds with jokers injected (`inject`), so joker scoring through `pure_score` is covered.
  Control: redirected to a missing folder, both fail. Meaning: on these walks #27-#30 change nothing our honest and
  legacy encoders output (our `hide_in_base_obs` overwrites upstream's face-down fields, so #30's hand-feature change
  is invisible to run07+ here). Not covered: face-down jokers (Amber Acorn), Cerulean Bell, jackdaw's base
  observation (`global`, `hand_card`) for the legacy and plain recipes (run01-run06) under face-down cards.

## 6. What the last upgrade did (entry 21, ca0c061) and what the tooling assumes
- AGREED. Entry 21: pin the exact commit; fix `pure_score` for the new engine (it then passed held consumables); check
  the global-context layout, random scoring paths and the scorer's write guard (full suite with
  `BALATRO_SCORE_GUARD=1`); keep old golden fixtures and record new ones in `tests/fixtures/<commit>/`
  (`tests/golden.py` fails when the installed commit has none: needs `tests/fixtures/42404f6/`); replay every
  recorded agent with `reevaluate.py` into `data/jackdaw_<commit>/`; baselines with `baselines.py --out`; paired
  per-seed comparison (`notes/decisions/reevaluate_ca0c061_paired.txt`); lookahead not replayed (over an hour).
- AGREED. `reevaluate.py` ROWS has 138 rows (106 greedy, 31 sampled, 1 random); 17 point at model files absent on this box
  (run09_s2-s5 and @2M, teacher01_s1-s3 greedy and sampled, ft01_sK@2M) and have no row in data/eval_summary.csv or data/jackdaw_ca0c061/ (checked); the script has
  no skip for a missing model, so a bare full run would fail. 120 model-backed rows have their file present, plus
  `random` (whether each loads and replays is shown only by running it). `reevaluate.py` resolves models under its own
  `ROOT/runs`; the worktree had none (git-ignored), so it now has `runs/` made of real directories with per-file
  symlinks to the main checkout's files (6,023 links, made 31 Oct). Anything that writes into `runs/` must be pointed
  at worktree-only paths, never at a linked file (`scripted_shop.py --out runs/...` creates new folders, which land in
  the worktree).
  `data/jackdaw_ca0c061/eval_summary.csv` has 177 rows; **70 are not in ROWS**: every `+shopB/C/C2/C2s/D/D2/E2` panel
  row (65) and 5 scripted rows. Those come from `scripted_shop.py --record` and `lookahead_shop_panel.py`. The win-rate
  headline (run07 + C: 11 wins in 3,600 games) lives in those rows, so `reevaluate.py` alone cannot say whether a
  win-rate conclusion changes.
- AGREED. Hard-coded comparison bases: `reevaluate.py:147,161,174` compares with `data/eval_summary.csv` (e66de78),
  not ca0c061; `build_results_page.py:23` has `UPGRADE = "ca0c061"`; nine scripts read `data/jackdaw_ca0c061/`
  directly (scripted_shop, shop_log, board_matched, failure_analysis, build_results_page, shop_analysis, run_endings,
  lookahead_shop_panel, shop_sample_size). `reevaluate.py` writes only at the end (no per-game resume).
  `tests/golden.py:18-19` and `reevaluate.jackdaw_commit` read the commit from `direct_url.json` (a VCS install).
- AGREED, costs on this box: 5 run10-style plain rows took 18 min at 6 workers (ft01 log, 08:22-08:40 UTC 31 Oct);
  a 300-seed shop C panel of one model about 30 min at 6 workers (`ft01_facts.md:42-44`); the step-0 lookahead
  panel (4 arms) took 6.2 h at 8 workers. A whole-registry replay time is not measured (OPEN).

## 7. Speed of 42404f6 here
- OPEN. 20k-step steps/s smoke, ca0c061 against 42404f6, my two venvs, same box, same load: waits for ft01's units.
- AGREED after round 2 (Opus's first claim REFUTED by Sol). The main `.balatro` has `torch 2.14.1+cpu`
  (`torch/version.py`: `cuda = None`), with leftover `cuda-bindings`, `cuda-pathfinder`, `cuda-toolkit` packages; my two
  venvs (`/home/lostcase/.cache/jdvenvs/py-{ca0c061,42404f6}`) have the same 43 packages and versions as each other.
  Timing still compares my two venvs only, so the comparison differs in the jackdaw commit alone.

## 8. JOB 2: the Rust engine (0.2.2, a9604a6)
- AGREED. Workspace crates: jackdaw-core, jackdaw-data, jackdaw-env, jackdaw-bot, jackdaw-py, xtask. Python >= 3.12,
  maturin >= 1.9.4 < 2, extension `jackdaw._core`; `rust-toolchain.toml` pins Rust 1.98.1. No Rust toolchain on the
  box (`which cargo rustc` empty, no `~/.cargo`).
- AGREED. Prebuilt wheel: GitHub release v0.2.2 has `jackdaw-0.2.2-cp312-abi3-manylinux_2_28_x86_64.whl` (glibc here
  2.43, so it qualifies). PyPI's `jackdaw` (0.4.1, 0.2.2) is an unrelated project (skelsec/jackdaw): never install
  jackdaw from PyPI.
- AGREED. The Rust version deletes the Python engine modules we import (scoring, hand_eval, rng, card, card_factory,
  game, economy, blind, hand_levels, data.enums/hands/prototypes); `jackdaw/engine/` keeps only `actions.py` and data
  JSON. Action version 2 (RerollBoss 21, BuyAndUse 22, joker reorder, 10-free-move cap), sampler and rules changes,
  and the live state is a `Game` object instead of a mutable `raw_state` dict. Seeds do not play the same runs.
- AGREED. Benchmarks: `crates/jackdaw-core/tests/perf.rs` (`cargo test --release -p jackdaw-core --test perf --
  --ignored --nocapture`): best of 5 runs, step times have the `clone_from` copy-back subtracted, mimalloc allocator;
  "play 5 cards, 5 jokers" is a full step (score plus state update), not scoring alone.
  `tests/benchmarks/test_env_bench.py` (`pytest -m benchmark`): best of 3, policy time excluded. Neither is an
  end-to-end PPO number.
- AGREED. Upstream's speed table (`docs/api.md`, Ryzen 9 9950X3D, Windows, MSVC release): new run 4 us, clone 0.3 us,
  play no jokers 1.0 us, play five jokers 2.1 us, cash out + shop 2.2 us, booster 1.7 us, reroll 1.1 us, RNG draw
  0.05 us; Gym env about 180k steps/s; CHANGELOG: about 100x engine, 15-30x envs. Not measured here yet (OPEN).
- AGREED. Rust Python API equivalents of shop C's core operation: `game.clone()` (copy) and
  `game.preview_play(indices)` (the real play on a copy: jokers, boss, RNG). What it does **not** offer:
  `score_hand` on arbitrary inputs (hypothetical boards and hands), a stand-in RNG for the lower/upper bounds
  (`pure_score.Scorer.bounds`, used by the honest menus, shop C and the discard menu), or an independent RNG.
  `preview_play` (`a9604a6:jackdaw/core/game.py:334-342`) clones and runs a real PlayHand, so it rolls the copy's real
  RNG: entry 20's leak ("the menu sees random outcomes before they happen"; entry 19 is the separate mutation
  post-mortem). Round 2 qualified "no independent RNG": `to_dict` / `from_dict` / `replace_state` expose editable
  snapshots whose schema includes the RNG seed and stream values, a possible route to independently seeded
  hypothetical states. No exposed call scores arbitrary cards and jokers or gives lower/upper bounds. So: no direct
  equivalent of `Scorer.bounds`; a port needs adaptation work (snapshots, `GameBuilder`) or new upstream API.
- AGREED, our reference numbers: run07-recipe PPO about 1,300 steps/s on 8 workers (`linux_dev_box_audit.md:157-160`:
  rollout fps 1,292-1,368; whole smoke 1,201). ft01 about 15 steps/s per lane (campaign rows: 15.9 / 15.1 / 14.9; 14
  including the gate panel).
- AGREED, ft01 profile (`ft01_campaign.tsv` line 8 = row 7; `ft01_facts.md` section 6; cProfile, 1 env, pool 0,
  1,024 steps, overhead included; `/tmp/ft01_prof.out` is gone, so not rechecked): learn 172 s; shop C 136.1 s (79%;
  228k scored hands; `pickle.loads` 15.9 s); discard menu 22.2 s (13%); slot head forward 5.0 s; PPO updates 7.6 s.
- AGREED, Amdahl bounds (overall speedup = 1 / (1 - p + p/s); ceiling 1 / (1 - p) when the sped-up part costs
  nothing): shop C free -> at most 172 / 35.9 = **4.8x**; shop C and discard menu free -> at most 172 / 13.7 =
  **12.6x**. These are ceilings, not forecasts: the 79% and 13% include our own Python (board construction, sampling,
  pickling), so the engine-only share is unknown until measured.
- AGREED after round 2 (correction to the brief, and to Opus's first reading). The step-0 panel
  (`data/jackdaw_ca0c061/step0_lookahead_shopC/summary.txt:5-6`; 8 workers, 22,309 s wall) measured the lookahead
  **player's own** time: **3.255 s per decision on its own boards (+A)** and **6.502 s per decision on shop C's boards
  (+C)**. Shop C's time is not in either number; the +C figure is higher because shop C's boards carry more jokers to
  score. (Opus first wrote "3.0 s alone", from the pre-registration's pilot line, which is a lookahead + C pilot.)

## 9. What the reconciliation changed
Sol round 1 and Opus agreed on every fact both checked; no contradiction needed a rerun. What each side added that
the other then verified:
- From Sol: #31 is an issue, not a PR; 42404f6 is 23 Oct in SGT; the replay registry (138) does not match the CSV
  (177), the 70 shop/scripted rows are outside `reevaluate.py`; `reevaluate.py` compares with e66de78;
  `build_results_page.py` and eight more scripts hard-code `jackdaw_ca0c061`; `BALATRO_FAST_ENUM=0` does not undo an
  installed patch; the TypeError fires at the first card-select step, not at reset; the menus follow the live table
  (so only base logits and the slot head misalign under Cerulean Bell); "the engine package is deleted" is too strong
  (`actions.py` and the data stay); #30's exact field list.
- From Opus: the TypeError reproduced at runtime; the fix and its test; the 17 registry rows with missing models (a bare
  full replay fails); the differential tape (1,815 matching steps, early game only); the lookahead timing (corrected
  in round 2); Cerulean Bell and Amber Acorn are showdown bosses (Ante 8); the torch builds (corrected in round 2);
  `preview_play` rolls the real RNG (entry 20's concern).
- Round 3 (Sol, `jackdaw-upgrade-sol-facts-r3`): VERIFIED the suite results, the cross-version fixture check (rerun:
  2 passed against ca0c061, 2 failed against a missing folder) and that the honest `global` / `hand_card` are recorded
  after `hide_in_base_obs`; counted the states (2,357 honest, 2,353 legacy; 5 face-down hand states per walk, no
  face-down joker); caught one wrong citation (fixed). No substantive disagreement remains.
- Round 2 (Sol checked the Opus-only items, `jackdaw-upgrade-sol-facts-r2`): VERIFIED the runtime crash and the fix's
  logic, the 17 missing-model rows, the tape match, the showdown bosses, the `preview_play` RNG point. REFUTED two Opus
  claims, both now corrected above and checked here against the files: "lookahead 3.0 s alone" (it is 3.255 s on its
  own boards, 6.502 s on shop C's boards, both the player's time) and "main .balatro has CUDA torch" (it is the CPU
  build). Narrowed: the tape wording, "121 replayable" (120 files present plus random; worktree needed `runs/`), "no
  independent RNG" in Rust. Hardened on Sol's suggestion: `tests/test_fast_enumeration.py` now clears upstream's
  `_cached_card_actions` before each walk, so a warm cache cannot hide a bad `_card_combos` (green on both versions).
  No open disagreement remains.

## 10. Still open
The 20k-step speed smoke; the panel replay; every Rust measurement. All need the
box free of ft01 units.
