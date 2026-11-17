# Stage 2 build, steps 6-8: legacy pass, honest pass, discard menu on Rust, with their A gates

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_678.md`). Linux, one core (`taskset -c 5`,
`OMP_NUM_THREADS=1`). The Mac was not needed: the one new 42404f6 export ran in seconds. No commit, push, install or
sub-agent. Advisor: the built-in advisor tool (Fable), before the build and at close-out. Not touched: `pure_score.py`,
`baselines.py`, every existing test file, `tests/parity/`.

Cores. Every gate, export and suite run used `taskset -c 5`. A few one-off probes of a second or less (record-format
and API prints) ran without `taskset`.

Seeds. New game seeds in the ported tests: 757011-757626, plus the board seed strings `"757997"`-`"757999"`,
`"GUARD757121"`-`"GUARD757129"`, `"TOOTH757511"`-`"TOOTH757513"` and `"SWAPB<boss>"`. Reused inputs: the 2.1 golden walks
(751001-751120, SWAP 751201-751204), the 2.2 discard walks (11-40, 751301-751330), the 2.3 fixtures (751501-751608) and
the NOPEEK trace's games (754001-754010). The new 42404f6 export (`scorecheck_py.py`) reruns the 2.1 walk on its own
seeds. No panel or pilot seed anywhere. Two exceptions carried over from 42404f6's tests and noted: the ported
`test_seed_in_prefix...` resets unseeded under prefix `TRAIN1x`/`TRAIN2x` as the original does, and
`discard_fixture.py` keeps its panel part (run07_s1 on 100000-100004) in the code. That part is not run: the Rust check
uses `--panel-seeds 0`.

## Result

| Gate | Result |
|---|---|
| Step 6, A on 2.1 legacy (2,147 states) | `hand_summary` and `menu` 2,144 / 2,147 bit-equal; 3 `dna_held_copy` (751043); need and combo list 1,167 / 1,167; per-combo `(total, hand_type)` 5,272 / 5,275; COMPARED_FIELDS 5,265 equal, 3 `dna_held_copy`, 7 `red_seal_held` (dollars only, no key moves); `mismatch_reasons` 5,275 / 5,275; **0 unexplained** |
| Step 6, score check | the walk's 645 plays replayed from the transferred pre-state: 10 checked on both engines, `score/last` and the counter that moved equal on all 10; 635 unchecked on both |
| Step 7, A on 2.1 honest (2,151 states) | `hand_summary`, `menu`, `menu_high` 2,148 / 2,151 (3 `dna_held_copy`); `menu_hidden`, `hand_card` 2,151 / 2,151; `global` 1,291 equal + 860 `obs_compat_installed` (outside a round only, below); per combo low and high: 5,283 / 5,286 fields equal, 3 + 3 `dna_held_copy`; need, visible, combo list, `honest_mismatch_reasons` 1,171 / 1,171; **0 unexplained** |
| Step 7, `hide_in_base_obs` = identity (decision 2) | `global` and `hand_card` equal on all 4 SWAP states and on all 107 fixtures, every face-down kind (middle, all, forced card hidden, hidden held effect, The Wheel, House, Mark, Fish by the engine). **No scatter needed** |
| Step 8, A on 2.2, native lockstep | 640 and 500 tables, 396 hand-play states each: hand, memo, all 8 keys and every intermediate bit-equal (per table 271 menu computations, 5,496 draws and drawn hands, 27,129 combo low totals, 5,496 `best_low`); 250 non-zero menus, 96 states with the memo absent |
| Step 8, A on 2.3 fixtures (107) | `menu_discard` 107 / 107; `menu_discard_ratio` 102 + 1 `dollar_buffer` + 4 `crimson_stencil`; intermediates 102 equal + the same 5 classified; honest keys 99 + 2 `dollar_buffer` + 6 `crimson_stencil`; 47 non-zero menus; **0 unexplained** |
| Step 8, NOPEEK dm arms | `indep_dm_base` 912 calls (78 Scorer, 678 best_low, 156 pure_score; NOPEEK754001-754912) and `copy_dm` 756 calls equal to 42404f6's trace call for call; control (an extra Scorer per best_low) diverges |
| Step 8, `discard_fixture.py` on Rust | random part, 133 states, arrays and every draw **IDENTICAL** to `tests/fixtures/discard_menu.pkl` (42404f6, 6cf8a0b); control (one seed short) refused |
| New tests | 53, all pass (6 feat_legacy, 21 feat_ported, 4 honest_gate, 5 honest_ported, 8 discard_gate, 9 discard_recipe) |
| Rust suite, `JRU_P1_STRICT=1 tests/test_rs_*.py` | 321 passed, 3 failed, 0 skipped, 683 s on one core. Failures: 2 `test_rs_score_cards::test_helper_bodies_byte_identical_to_42404f6[structural_combos, draw_gaps]` (open issue 8: the test reads this worktree's `hand_features.py` as the frozen source, which the port changes; the bodies still equal the frozen checkout's, checked); 1 `test_rs_p1_replay` (the Stage 1 file the other helper is editing, G42/G50 allowlist; it does not touch these modules) |

## Files and functions built

Ported in place (jackdaw 0.2.3 only; each module docstring says what changed against 42404f6):

- `scripts/hand_features.py`
  - Every function takes `live` (the stack's `StateCache`, or a `Game`) instead of `raw`.
  - `score_structural(live, phase)`: one `rust_score.Scorer(live, view="legacy")` per decision; combos from the
    Scorer's snapshot hand, so no second `Game.hand` read.
  - `compute_features(live, phase, scored=None)`, `features_from(deck, hand, scored)` (42404f6's body after the deck
    loop, unchanged), `deck_features`, `compute_menu` (unchanged), `live_hand`, `_game`.
  - `HandSummaryWrapper`: on `RunWrapper.cache` (`cache` property; `raw_state` gone) and owning `memo`
    (`rust_view.DiscardsLeftMemo`). `reset` clears the memo. `step` calls `memo.before_step(game, table[action])`
    before stepping (when `action < len(table)`). The score check reads `Game.last_score`.
  - Re-exported: `structural_combos`, `draw_gaps`, `rank_id` (from `hand_combos`), `score_cards`.
  - `scoring_view` raises `NotImplementedError` with a pointer.
- `scripts/honest_view.py`
  - `score_bounds(live, phase)` over `Scorer(live, view="honest")`, with 42404f6's Tooth patch, which
    `Scorer.bounds` validates.
  - `compute_honest_features`, `compute_honest_menus`, `honest_mismatch_reasons`, `is_hidden` (CardView `face_down` or
    `facing == "back"`), `player_view(live)` -> (face-up cards, indices).
  - `hide_in_base_obs` is the identity. `honest_scoring_view` raises with a pointer.
- `scripts/discard_menu.py`
  - `compute_discard_menu(live, phase, bounds, table, size, draws=6, *, memo=None)`: the gate reads the memo.
  - `best_low(live, hand)`: one `Scorer(live, hand=..., view="discard")` per drawn hand, the NOPEEK consumption point.
  - `_low_total(scorer, combo)` via `Scorer.low`. `_state_seed` has 42404f6's body over adapted cards.
  - The deck is `Game.deck` in list order. The copyreg pickling is gone.
- `scripts/discard_fixture.py`: reads `env.cache` and the memo, guards with `rust_score.score_guard`, and
  `--panel-seeds 0` compares the random part only.
- `scripts/rust_score.py`: one addition, `Scorer.low(combo, full=False)` (the low bound alone; deterministic boards
  use the shared preview), plus a docstring line.

New tests (py-rust023):
- `tests/test_rs_feat_support.py`: no tests. It holds the A gates (`legacy_gate`, `honest_gate`, `discard_walk_gate`,
  `discard_fixture_gate`), the score-check replay, `table_class`, `MenuLog`, `classify_low_entry`, `classify_log` and
  the edit helpers. Run as a script it writes `gate_{legacy,honest,dm}.json`.
- Test files: `test_rs_feat_legacy.py`, `test_rs_feat_ported.py`, `test_rs_honest_gate.py`,
  `test_rs_honest_ported.py`, `test_rs_discard_gate.py`, `test_rs_discard_recipe.py`.

42404f6 side: `notes/decisions/rust_port/stage2/build/scorecheck_py.py`. It reruns the 2.1 walk with a read-only wrap
of `HandSummaryWrapper.step` and logs per step the action and `info["score/*"]`. Its observations are checked
bit-equal to the 2.1 arrays (same walk). Output: `/tmp/jru/stage2_678/scorecheck_{legacy,honest}.jsonl.gz`, sha256
`34a56535...0af` (legacy) and `4f9316bd...ad7` (honest).

## How the A comparison works

- **Transfer.** `Game.from_dict(record snapshot)`, then the Stage 1 test-only `install_game` into a fresh stack, then
  `memo.value` = the record's memo, then the wrapper's own `_augment`. Every key is compared as float32 bytes and shape.
- **Locating a difference.** The port's feature code is fed 42404f6's per-combo answers. If that reproduces 42404f6's
  vector, the code is right and the difference is in the scores. Each differing combo is then classified with
  `test_rs_score_support.classify` (step 4's reproductions). A key difference is classified only when both hold.
- **Discard intermediates.** `MenuLog` wraps the module globals (`np` shim, `_state_seed`, `keep_sets`, `best_low`,
  `_low_total`) and writes 42404f6's `menu_log` form. The logs are compared entry for entry. A differing `combo_low`
  entry is classified on its own swap board: `dollar_buffer` when the switched-off board gives 42404f6's total,
  `crimson_stencil` by its condition. A `best_low` difference that follows from a classified combo, and a `keep_sets`
  entry whose `best` moved with the classified honest bounds, take that class.
- **`classify_log` is a condition, not a reproduction.** A differing `best_low` entry is accepted when any
  `combo_low` in the same record's log was classified, not only one in that drawn hand. This holds on this data,
  where each fixture has one cause, but it is weaker than the per-combo reproduction.
- **Shapes.** `same()` checks the shape only when the record carries `obs_shapes`. The 2.1 records do; the 2.2 and 2.3
  records do not, so there the gate compares dtype and bytes (ravelled) without the shape.
- **Native lockstep for 2.2.** These walks have no injection, so they run natively on Rust with the same policy stream.
  This is the only place the in-play deck order is tested for this feature (decision 3). The drawn cards are equal on
  all 10,992 drawn hands.

## Classes found, per key

| Key / item | Equal | Classified | Unexplained |
|---|---|---|---|
| legacy `hand_summary`, `menu` (2.1) | 2,144 each | 3 `dna_held_copy` each | 0 |
| legacy combos, COMPARED_FIELDS (2.1) | 5,265 | 3 `dna_held_copy`, 7 `red_seal_held` | 0 |
| honest `hand_summary`, `menu`, `menu_high` (2.1) | 2,148 each | 3 `dna_held_copy` each | 0 |
| honest `menu_hidden`, `hand_card` (2.1) | 2,151 | none | 0 |
| honest `global` (2.1) | 1,291 | 860 `obs_compat_installed` | 0 |
| honest low / high fields (2.1) | 5,283 / 5,283 | 3 / 3 `dna_held_copy` | 0 |
| 2.2 every key and intermediate (x 2 tables) | 396 | none | 0 |
| 2.3 honest `hand_summary`, `menu`, `menu_high` | 99 each | 6 `crimson_stencil`, 2 `dollar_buffer` each | 0 |
| 2.3 `menu_hidden`, `global`, `hand_card`, `menu_discard` | 107 | none | 0 |
| 2.3 `menu_discard_ratio`, intermediates | 102 | 4 `crimson_stencil`, 1 `dollar_buffer` | 0 |
| 2.3 low / high fields (457 combos) | 422 / 418 | `crimson_stencil` 25 / 25, `dollar_buffer` 7 / 11, `ox_matador` 3 / 3 | 0 |
| action tables (2.1 legacy; honest) | 2,102; 2,106 | 43 `subsample`, 2 `aura` | 0 |
| action tables (2.3) | 99 | 8 `subsample` | 0 |

- `red_seal_held` and `ox_matador` change dollars only, so no observation key moves.
- G26 (bare editions, mapping E): 16 card instances in the honest walk. The converter applies mapping E, and no key
  differs on those states.

Two kinds of difference are **not scoring classes**. I classified them and list them for the coordinator to confirm:

1. **`subsample` / `aura` (action tables).**
   - `subsample`: on hands over 8 cards the 218-combo budget draws a subsample from the env's own table generator.
     That generator state is not part of a transferred snapshot, so the Rust table picks other combos.
   - `aura`: an Aura offered in an Arcana pack is expanded per hand card (Stage 1 edit (c)).
   - On those states the menus (and the score-check step) use 42404f6's own slots, so the values are still compared.
2. **`obs_compat_installed` (honest `global`, outside a round only).**
   - The columns: 7, 8, 9, 13, 14, 18, 19, 20, 122, 124, 127, 128, 130, 226 (all in `obs_compat.REBUILT_COLS`).
   - Phases: pack_opening, blind_select, round_eval and shop.
   - No Stage 2 code writes `global`.
   - The converter's B, C, D, H and A mappings give the installed state Rust's timing. `obs_compat` has no
     last-round record for an installed state, so it passes the value through. In native play it rebuilds these
     columns (Stage 1 decision 2: 0 differing columns in lockstep).
   - Under plan:327-337 this is outcome (ii), already built (`obs_compat`), so it is not an owner question.
   - It means the honest out-of-round `global` is **not** A-tested on transferred states. The evidence for it is
     Stage 1's lockstep. The 2.2 lockstep records only hand-play states.

## Tests (all pass)

| Test | Checks |
|---|---|
| `test_rs_feat_legacy::test_legacy_A_gate_on_every_21_record` | step 6 A (table above) |
| `::test_score_check_replay_equals_42404f6` | 645 plays, 10 checked, all equal |
| `::test_table_class_control` | 8-card or other-type table differences are not classified |
| `::test_k2_at_most_one_hand_read_per_step_through_the_feature_stacks[legacy, honest, dm]` | at most one `Game.hand` read per step, none outside hand play (seeds 757021-757024) |
| `test_rs_honest_gate::test_honest_A_gate_on_every_21_record` | step 7 A |
| `::test_swap_face_down_states_every_key_equal` | 4 SWAP states, all six keys, [60] = 2/8 |
| `::test_honest_score_check_replay_equals_42404f6` | 10 checked, equal |
| `::test_obs_compat_class_control` | the class does not cover hand play or the hand columns |
| `test_rs_discard_gate::test_discard_walks_native_lockstep_every_key_and_intermediate[640, 500]` | 2.2 |
| `::test_discard_fixtures_every_key_and_intermediate_or_a_named_class` | 2.3 |
| `::test_classify_low_entry_control` | an invented total difference on a plain board stays unexplained |
| `::test_nopeek_discard_menu_arms_equal_42404f6_call_for_call[indep_dm_base, copy_dm]` | NOPEEK |
| `::test_nopeek_control_an_extra_scorer_per_best_low_diverges` | control |
| `::test_discard_swap_board_contract` | the deck + hand multiset, deck length and counters are live; Hook disabled; Bell flag cleared (the live hand has one); Tooth pre-charge |
| `test_rs_feat_ported::test_best_score_and_clears_match_exhaustive_scorer` | f[0], f[1], one-hot, per-type max against every combo of 1-5 cards (757101-757106) |
| `::test_deck_summary_counts_the_draw_pile_only` | [28:46] sum to the deck size |
| `::test_wrapper_adds_the_key_and_zeroes_hand_part_outside_hand_play` | shape (46,), [:28] zero at blind select, space contains, mask (500,) |
| `::test_feature_cost_is_small` | < 5 ms per call (about 3.9 ms measured) |
| `::test_menu_slots_match_the_exhaustive_scorer_and_argmax_is_the_best_play` | every scored slot is a PlayHand with the exhaustive score; max = best over all combos |
| `::test_menu_is_zero_outside_hand_play_and_in_the_observation_space` | menu zero at blind select |
| `::test_menu_wrapper_leaves_the_game_unchanged` | 120 random steps with and without the wrapper: same actions, rewards, phase, chips, dollars, hand size, state hash |
| `::test_policy_trains_the_menu_weight_and_survives_save_load` | sb3: the weight moves; two reloads in subprocesses play alike |
| `::test_bias_head_makes_a_dominant_weight_play_the_menu_argmax` | weight 1000 plays the menu argmax |
| `::test_scoring_for_the_observation_never_writes_to_the_live_game` | Midas, Vampire, Space, Supernova: state hash unchanged after 3 passes |
| `::test_exhaustive_scores_do_not_depend_on_scoring_order` | Supernova: 4 calls, one value |
| `::test_honest_policy_starts_at_run06_scale_trains_all_three_weights_and_reloads` | weights [0.5, 0.5, 0], the first two move, the hidden flag reaches its weight, reload equal |
| `::test_run06_still_loads_with_the_single_weight_head` | run06_s1 from JRU_RUNS |
| `::test_guard_is_clean_for_writing_jokers_bosses_and_enhanced_cards` | 9 bosses x joker pool chunks x Lucky / Glass / Steel / Gold / Gold seal / holo hand, guard on: quiet, state hash equal |
| `::test_guard_fires_when_the_scorer_sees_the_live_game` | a live play inside the guard raises; BALATRO_SCORE_GUARD=1 switches it on |
| `::test_game_is_identical_with_and_without_the_summary_under_jokers` | 6 games of greedy lockstep with writing jokers, guard on: state hash equal every step |
| `::test_score_check_counts_played_combos_and_explains_every_mismatch` | 60 injected games, argmax half the time: checks >= 100, matches >= 80 %, 0 unexplained |
| `::test_score_check_lands_in_info_and_not_in_the_observation` | one checked match in info, obs keys = space |
| `::test_copy_mode_sees_the_roll_and_independent_mode_does_not` | Misprint, 20 seeds: copy exact, the same real plays, independent <= 5 matches |
| `::test_independent_mode_is_reproducible` | same predictions twice; mode restored |
| `::test_observatory_held_planet_is_in_the_prediction` | prediction rises and equals the engine total |
| `test_rs_honest_ported::test_engine_score_is_always_inside_the_bounds_and_exact_when_nothing_is_random` | 120 rigged games (jokers, Oops 0-3, Lucky / Glass): low <= actual <= high, exact when low == high, counts >= 150 / 40 / 40 |
| `::test_acrobat_on_the_final_hand_is_predicted_exactly` | hands_left 1: low == high == actual |
| `::test_a_face_down_cards_properties_never_reach_the_observation` | 4 seeds x 6 donors x 4 variants (rank and suit, enhancement, edition, seal): every key identical |
| `::test_the_tooth_takes_its_money_before_bootstraps_reads_it` | 3 seeds, $12, five cards: low == high == actual |
| `::test_tooth_control_without_the_charge_the_prediction_is_higher` | control: the legacy board predicts more |
| `test_rs_discard_recipe::test_discard_menu_sits_on_discard_slots_is_pure_and_leaves_the_game_alone` | shapes and ranges, Discard slots only, silent when a play clears, recompute under the guard equal |
| `::test_discard_menu_guard_holds_with_the_guard_on` | the walk with the process-wide guard on |
| `::test_discard_menu_is_zero_outside_hand_play_and_without_discards` | blind select, shop, and the first hand (memo absent) |
| `::test_discard_menu_memo_control` | control: the memo set to the live counter gives a menu |
| `::test_discard_menu_cost_is_reported` | < 2 s per call |
| `::test_action_space_can_be_640_wide_and_the_menus_follow` | 640 slots |
| `::test_seed_in_prefix_deals_different_games_to_different_seeds` | TRAIN1x0 / TRAIN2x0 hands differ (read from the cache hand) |
| `::test_five_weight_head_trains_and_reloads` | 5 weights, reload lists menu_discard_ratio |
| `::test_discard_fixture_random_part_bit_equal_on_rust` | 133 random-part states IDENTICAL; one seed short refused |

Changes against the 42404f6 tests, each a test-design point and not a port difference:
- `_misprint_predictions` plays a combo chosen without the prediction. The original took the predicted argmax, which a
  Misprint roll can move between modes; on seed 757311 the two modes then played different combos.
- Hand-card swaps keep the card's sort id. Rust refuses two cards with one id, and the original deep-copied a deck card
  into the hand.
- Observatory is redeemed by snapshot edit (`sets.used_vouchers`): `debug_add("v_observatory")` in hand play does
  not record it.
- `roll_counts` (independent mode) is not checked: it is absent on Rust (notes_3 open issue 2).

Order of work. The code came before most tests: the gates were written against the ported modules. Red evidence:
- HEAD's `hand_features`, `honest_view` and `discard_menu` import `pure_score` and 42404f6's engine, so in py-rust023
  every new test file fails at import;
- each classifier and gate has a control that fails (table class, obs_compat class, `classify_low_entry`, the NOPEEK
  extra Scorer, the discard_fixture short walk, the memo control, the Tooth control);
- two first-run failures led to test fixes, not code fixes: the score-check replay on subsample tables (it must step
  on 42404f6's table) and the Misprint combo choice.

## Commands

```bash
W=~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade; B=$W/notes/decisions/rust_port/stage2/build; cd $W
P="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python"
R="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python"
for m in legacy honest; do $P -I $B/scorecheck_py.py /tmp/jru/stage2_testdata/golden /tmp/jru/stage2_678 $m; done  # ~30 s
for t in legacy honest dm; do $R tests/test_rs_feat_support.py $t; done        # A tables -> /tmp/jru/stage2_678/gate_*.json
$R -m pytest -q -p no:cacheprovider tests/test_rs_feat_*.py tests/test_rs_honest_*.py tests/test_rs_discard_*.py
JRU_P1_STRICT=1 $R -m pytest -q -p no:cacheprovider -rs tests/test_rs_*.py
```

Data: `JRU_S2DATA` (default `/tmp/jru/stage2_testdata`); `JRU_S678DATA` (default `/tmp/jru/stage2_678`) holds the
score-check logs; `JRU_RUNS` (default `~/personal_projects/balatro_rl/runs`) for run06_s1.

## Open issues

1. **Unadmitted classes reach the observation.**
   - `dna_held_copy` (2.1, 3 states, every Stage 2 key), `crimson_stencil` and `dollar_buffer` (2.3, honest and
     discard keys).
   - `red_seal_held` and `ox_matador` are dollars only.
   - Admission (R5) or an owner ruling is still due for `dna_held_copy`, `red_seal_held`, `ox_matador` and
     `crimson_stencil` (step 9). `dollar_buffer` is pre-named.
2. **Out-of-round `global` on installed states** (above). The coordinator should confirm the reading under
   plan:327-337. A native T on the honest stack (step 11) would cover those phases directly.
3. **The memo sees only plays stepped through `HandSummaryWrapper`.** 42404f6 wrote the key in `play_hand` for every
   caller. A Stage 3 controller that steps the inner env (`shop_in_loop`, baselines) must step through the wrapper or
   call `memo.before_step`.
4. **(Fixed in follow-up 1.) Face-down count outside hand play.** `StateCache.hand` is empty there (K2), while 42404f6 read `raw["hand"]` in
   every phase. This is equal on all 2.1 records (no face-down card outside hand play), but a face-down card in hand at
   game over or in a pack opening would differ. Not reached.
5. **Stage 3 names.**
   - `scoring_view` and `honest_scoring_view` raise.
   - `player_view` returns (cards, indices) instead of (dict, indices).
   - `compute_features`, `score_structural`, `score_bounds` and `compute_discard_menu` take `live`, and the discard
     menu takes `memo=`.
   - Callers (facts section 7): baselines, scripted_shop, deck_value, hand_pool, failure_analysis, menu_ceiling,
     facedown_play, bounds_field_check, proto_discard_feature. `discard_fixture.py`'s panel part (run07_s1 on Rust)
     is Stage 3.
6. **Score-check coverage is thin.** The random walk checks only 10 plays per mode. The ported score-check test (60
   injected games, argmax half the time) gives 0 unexplained on Rust alone. C (step 12) is the volume check.
7. **Cost.**
   - `compute_features` takes about 3.9 ms per call in hand play: one `to_dict` (1.2 ms), a board, the previews, and
     a `Game.deck` read (0.9 ms).
   - The discard menu builds one Scorer (one `to_dict`) per drawn hand.
   - The fixture walk's feature time: 8.3 s against 42404f6's recorded 14.8 s. Not comparable: the 14.8 s includes the
     panel part.
   - Step 13 measures.
8. **`tests/test_rs_score_cards.py::test_helper_bodies_byte_identical_to_42404f6` fails by construction.**
   - The test (step 5, an existing file I may not edit) takes `scripts/hand_features.py` in this worktree as the
     42404f6 source. It assumed that file was unchanged, and step 6 ports it.
   - The bodies still equal the frozen checkout's (`~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/hand_features.py`):
     checked for `structural_combos` and `draw_gaps`.
   - Fix for the coordinator: read `frozen` from the frozen checkout for `hand_features.py`.

## Follow-up 1: the face-down fraction outside hand play (coordinator ruling, 9 Nov)

This follow-up started from HEAD cce519a. Linux, one core (`taskset -c 5`). No commit, no install.

### What changed

1. **`hand_summary[60]` in every phase.**
   - Step 11's T found a difference at 760014 dm t=75: a game over under The Fish with 7 face-down cards. 42404f6
     gave 0.875 and Rust gave 0 (open issue 4 above).
   - The fix: new `hand_features.any_phase_hand(live)` returns the hand through the env's per-step memo
     (`CompatGymEnv.hand_view`). That is the same read `StateCache.hand` makes in hand play, so a step still makes at
     most one `Game.hand` read.
   - `honest_view.compute_honest_features` counts face-down cards from it in every phase, as 42404f6 did.
2. **`hide_in_base_obs` is no longer the identity for one column, [232].**
   - The new fixtures turned up the case: a face-down card and a debuffed face-up card in one hand, here at game over
     after a debuffing boss.
   - Column [232] is the debuffed share. Both encoders count the face-up debuffed cards.
     - 42404f6's honest view divided by the number of face-up cards. Its `encode_global_context` ran on
       `player_view`'s hand (py:env/observation.py:937-941).
     - 0.2.3's encoder divides by the whole hand (up: observation.rs:835-842).
   - Every other column in [211:235], and `hand_card`, reads only face-up cards in both encoders. So [232] is the only
     place 42404f6's recomputation differs.
   - Decision 2 says any difference switches the port to the scatter. The port now scatters that one column back with
     a card face down: face-up debuffed over face-up count, 0 when none is face up. **For the council:** this
     replaces decision 2's identity reading. It is reached only when face-down and debuffed cards share a hand; no
     single boss does both. In this data it appears only on the injected game-over fixtures.
   - `hide_in_base_obs` now runs on every observation and returns it unchanged when no card is face down.
3. **The K2 test.** `test_rs_feat_legacy::test_k2_...[legacy, honest, dm]` still asserts at most one read per step on
   every step. The legacy pass still reads none outside hand play. The honest and run10 stacks now read outside hand
   play (asserted > 0), still one per step.

### Fixtures

- **New 42404f6-side export:** `stage2/build/facedown_phases_py.py`.
  - It reruns the 2.1 honest walk with the exporter's hook.
  - At every state outside hand play that holds a hand (43 pack openings, 120 game overs), it turns hand positions 0
    and 3 face down and records the snapshot and 42404f6's full observation (`_all_obs`), then turns them back.
  - The walk's own observations are checked bit-equal to `honest_arrays_120.npz`.
  - Output: `/tmp/jru/stage2_678/facedown_phases.jsonl.gz`, 163 records, sha256 `fe8445d76590...`.
- **Round eval, shop and blind select** hold no hand in either engine, so no face-down card can be counted there.
  Checked on all 757 such 2.1 records (snapshot and transferred Rust game) and on every such state of the step 11
  walks.

### Tests (`tests/test_rs_honest_facedown.py`, all pass)

| Test | Checks | Result |
|---|---|---|
| `test_760014_game_over_under_the_fish_equals_42404f6` | the 760014 t=75 state from step 11's tape and walk, in the run10 stack: every honest key and both discard keys equal; [60] = 0.875 | pass |
| `test_face_down_cards_outside_hand_play_every_phase_with_a_hand` | 43 pack-opening and 120 game-over fixtures: [60] = 2/8 on 42404f6, every honest key equal (`global` outside a round under the obs_compat rule, as in the A gate) | pass |
| `test_control_hand_play_only_read_differs` | control: the old hand-play-only read makes `hand_summary` differ | pass |
| `test_round_eval_shop_and_blind_select_hold_no_hand_in_either_engine` | 757 2.1 records plus the step 11 walk states | pass |
| `test_debuffed_share_scatter_and_its_control` | with the identity, exactly 28 game-over fixtures differ, in `global[232]` only; with the scatter, none | pass |

### Reruns

- The honest A gate, the K2 tests, the step 8 discard gates, the ported honest tests and this file: **28 passed**
  (221 s). The honest A gate counts are unchanged: 2,148 / 2,151 plus 3 `dna_held_copy`; `global` 1,291 plus 860
  `obs_compat_installed`; 0 unexplained.
- **Step 11 T** (`tests/test_rs_t2_replay.py`, helper Z's file, not edited), with `JRU_P1_STRICT=1`: **6 passed**.
  Rerunning `t11_rs.replay` over all 120 tapes gives `K2_facedown_outside_hand_play` **0** (it was 1) and 0
  unexplained key differences. **The remaining difference is gone.** The T test did not fail when the case
  disappeared, so it does not pin that count; whether it should is for helper Z.
