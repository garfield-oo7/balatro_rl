# Stage 2 (scoring stack): facts with evidence

9 Nov 2026, Opus 5.5 helper (brief `helper_brief_facts.md`). Read-only fact gathering; no project code changed. Probes:
five small diagnostics on one core (`taskset -c 5`, `OMP_NUM_THREADS=1`), game seeds 720001 and 720002+t (t < 400),
720011, 720021, 720031-720050 (no panel or pilot seed). Citation keys:
- `plan` = `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (frozen v4).
- `s0` = `notes/decisions/rust_port/stage0.md`; `s1` = `stage1.md`; `s1f` = `stage1/facts.md`.
- `ps`, `hf`, `hv`, `dm` = `scripts/pure_score.py`, `hand_features.py`, `honest_view.py`, `discard_menu.py` in this
  worktree. These four files are unchanged from the frozen checkout: `git diff pre-rust-port -- scripts` touches only
  `balatro_wrappers`, `compat_env`, `obs_compat`, `evaluate`, `sim_smoke` and `train_ppo_baseline`.
- `py:` = 42404f6 as installed in `~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/`.
- `up:` = upstream `v0.2.3` (`git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`).

Every Stage 0 number below is a prototype, not a passed gate (`s0:6`).

## 1. What Stage 2 must deliver

- **Stage row** (plan:159). The stage builds `rust_score.py`, both `hand_features` passes, `honest_view.py`,
  `discard_menu.py`, and the converter and exporter. Budget: 2 cores, 1-2 weeks.
- **Inventory rows.** plan:102 covers `pure_score.py` -> `rust_score.py`: `Board`, `Scorer`, `bounds` by board edit,
  `BoardSequence`, `score_guard` by `state_hash`; gate A. plan:103 covers the three observation modules. The legacy pass
  is copy mode with `hands_left + 1` and The Tooth pre-charged. The honest pass reads the live engine state. Face-down
  cards go through a visible-only board whose derived fields are scattered back. Each decision keeps one frozen scoring
  view. Its gate is "A (every key, shape, dtype, value), **T**". The stage row lists no T; see Q8 in the plan draft.
- **Design text.** plan section 3: Board edits (plan:170-184), the RNG contract (:185-206), bounds (:207-225), frozen
  context per caller (:226-251), "Optimisation only" (:275-277), the scoring compatibility layer (:315-326) and the
  compatibility encoder (:327-337). Section 5: A (:398-412), B (:413-415), C (:416-418), no panel seed (:419).
- **`BoardSequence` boundary.** The inventory puts it in `rust_score.py` (plan:102). Section 3 says "each item a Stage 3
  parity test and a Stage 0 (x) prototype" (plan:279-280), and Stage 3's gate names "`BoardSequence` per-hand winners"
  (plan:160). Reading: Stage 2 builds `Board`, `Scorer`, `bounds`, the RNG modes, `mismatch_reasons` and `score_guard`;
  `BoardSequence` is built and gated in Stage 3. Confirm with the council (Q7).
- **Part B (matched boards, plan:413-415)** is the converter's honesty check: 20 boards built independently,
  `GameBuilder` on Rust and injection on Python. The stage row does not list it, but the converter is a Stage 2
  deliverable (Q9).

## 2. Gate tests mapped to the code they touch

| # | Test (plan wording) | Code it touches | Existing test / Stage 0 evidence |
|---|---|---|---|
| G1 | A on regenerated golden walks: per-combo totals, bounds, dollars, `mismatch_reasons`, menus, hand summary, `menu_hidden`, hidden rows and counts, bit-equal (plan:159) | `rust_score.Scorer.score/bounds`; `hf.score_structural` (:113-126), `compute_features` (:129-162), `compute_menu` (:165-178); `hv.score_bounds` (:87-109), `compute_honest_features` (:112-130), `compute_honest_menus` (:133-149); `mismatch_reasons` (ps:256-267), `honest_mismatch_reasons` (hv:152-160); `HandSummaryWrapper._augment`/`_augment_honest` (hf:233-243, 314-326) | `tests/test_pure_score.py:90-100` (legacy golden), `tests/test_honest_view.py:168-175` (honest golden, keys `hand_summary, menu, menu_high, menu_hidden, global, hand_card`, hf:144); fixtures `tests/fixtures/42404f6/obs_golden_{legacy,honest}.npz` (panel seeds, section 5) |
| G2 | Discard-menu fixtures: Blue, Steel/Stone, Driver's License, Acrobat/Dusk, enhanced draws; intermediate scores compared | `dm.compute_discard_menu` (:80-113), `best_low` (:64-77), `_state_seed` (:58-61); `baselines.keep_sets` (`scripts/baselines.py:69-`); swap + low-bound board (plan:245) | `tests/test_run10_recipe.py:38-82`; `tests/fixtures/discard_menu.pkl` via `scripts/discard_fixture.py` (part panel seeds, section 5); Stage 0 (iv) discard menu 2,587/2,587 and readers 2,739/2,739 (`s0:153-157`, `stage0/readers/report.md`). No Tooth state was reached; plan:245 adds Bootstraps under The Tooth |
| G3 | Converter round-trip and field audit; `state_hash` stable across a no-op edit (plan:403-405) | the Stage 2 converter (successor of `stage0/convert.py`) and the tape-aware exporter | Stage 0 prototype: strict import, re-export and `state_hash` stable on 720 walk steps (`s0:18`; `stage0/field_audit.md`); Stage 1: 13,202 loads, 0 drift (`stage1/testdata/report.md`) |
| G4 | Hand-built fixtures for rare cases (plan:159, 405-412) | as G1 and G2 | section 7 lists the obligations; plan:405-411 lists the coverage |
| G5 | C: 300 non-panel games of each ported recipe env, score check on: engine score inside the bounds every time (`score/mismatch_unexplained = 0`), dead ends and refusals 0 (plan:416-418) | `HandSummaryWrapper._pending_check`/`_record_check` (hf:254-302), reading `Game.last_score` | `tests/test_pure_score.py:256-276` (score check, 60 panel seeds); `tests/test_honest_view.py:52-68` (in-bounds); `scripts/bounds_field_check.py` (a readout). The plan does not name the driving policy (Q4) |
| G6 | Honest-menu speed table (plan:159; "beside entry 37's", plan:442-443) | `evaluate.make_env(honest_menu=True)` and `(discard_menu=True, actions=640)` | section 10 |
| G7 | `NOPEEK` sequence matches Python call for call in a `nopeek_check`-style run (plan:199-200) | process-wide counter; one seed per `Scorer` build (ps:184), per `pure_score` call, per `best_low` call (dm:66-67); `set_rng_mode` restart (ps:122-129) | `tests/test_pure_score.py:320-336`; Stage 0 (ii) exact (`s0:20`) |
| G8 | Provenance: a seeded board's `rng` is built from the seed alone; mutate every live stream and see no change (plan:201-206) | `Board` independent mode | Stage 0 (ii) 48/48 with a working control |
| G9 | Every field `Scorer.bounds` returns, at parity (plan:209-211) | `bounds` low/high boards | Stage 0 (i) compared five fields: total, chips, mult, hand type, `dollars_earned` (`stage0/i/bounds_py.py:4, 66`). `ScoreResult` has 12 (section 3) (Q1) |
| G10 | Deterministic boards: shared result equals the per-hand result on every board classed deterministic (plan:223-224) | `bounds` shortcut. Python's shortcut is dynamic per combo (`low_rng.calls == 0`, ps:245-246); the plan's class is static, by the key audit | none (Q6) |
| G11 | Scoring compatibility layer, each item with a transferred-state test (plan:315-326): `hands_left`; The Tooth (honest charged, legacy `dollars + len(combo)` before the preview); The Hook `disabled = True`; Cerulean Bell `forced_selection` cleared; Psychic, Eye and Mouth unedited; **Matador** x Tooth, Hook, Psychic, Eye and Mouth; `times_played`; post-scoring effects discarded on the clone | `Board` caller edits | Stage 0 (i): Matador x boss 90 fixtures exact apart from the `dollar_buffer` gate (14/14); Bell 352/352 (`s0:129-139`); Tooth + Bootstraps by `tests/test_honest_view.py:124-136` |
| G12 | Refill optimisation, if used: both routes run on every parity board (plan:275-277) | `Scorer` refill path | Stage 0 (v): the class rule (`s0:23, 38`) |
| G13 | Frozen context per caller (plan:240-246): honest (face-down dropped from the hand **and the tallies**), legacy, discard menu (swap, honest counters, Tooth pre-charge) | `Board` routes | Stage 0 (iv) swap and discard menu; readers audit classes A-D |
| G14 | Compatibility encoder: face-down handling keeps 42404f6's rows, positions and counts (plan:335-337) | `hv.hide_in_base_obs` (:63-78) | probe in section 6: a no-op on 42404f6 for 80 states (Q2) |

## 3. Every 42404f6 jackdaw call in the scoring stack, with its 0.2.3 equivalent

**Headline.** `py-rust023`'s `jackdaw/engine/` holds only `__init__.py`, `actions.py` and `data/` (JSON tables), as
shown by `ls` and by `git ls-tree v0.2.3 jackdaw/`. Every `jackdaw.engine.<module>` import below except `actions` and
`data` is **missing**, and so are the three private encoder helpers. `scripts/baselines.py` (keep_sets),
`diagnose_hand_play.py` (prepare_state) and `pure_score.py` cannot be imported in `py-rust023` today. The chain is
`dm:41` -> `baselines:42, 44` -> `diagnose_hand_play:32` -> `ps:61-63`.

| Where | 42404f6 call | 0.2.3 equivalent |
|---|---|---|
| ps:61, 163 | `jackdaw.engine.card._sort_id_counter` (guard fingerprint) | missing. The guard becomes `Game.state_hash()` before and after (plan:102). `sim.next_sort_id` is in the snapshot |
| ps:62, 79-104, 184 | `jackdaw.engine.rng.PseudoRandom`; subclasses `_BoundRandom` (low returns `1 - 2^-52`, high `0.0`, ranges min/max) and `_CountingRandom` | missing. Copy mode: a `clone()` of the live `Game` (live streams). Independent mode: snapshot `rng = {seed, hashed_seed, streams: {}}`, `run.seed` = `NOPEEK<n>` (`stage0/board.py:13-16`). Bounds: board edits, `probabilities_normal` 1e9 / per-joker odds / Misprint `min = max` / `lucky_money` stream edit (`s0:113-118`) |
| ps:76, 92, 103; `nopeek_check.py:35` | `roll_counts` (rolls by stream key) | missing. Derive per preview by comparing `rng.streams` on the clone before and after (`to_dict`), or drop it with the readout (Stage 3). Python's deterministic shortcut also depends on whether a roll happened (G10) |
| ps:63, 204-208 | `jackdaw.engine.scoring.score_hand(played_cards, held_cards, jokers, hand_levels, blind, rng, probabilities_normal, game_state, back_key, blind_chips, consumables)` | `Game.preview_play(indices)` on an edited board: a real play on a clone (up: `jackdaw/core/game.py:334-342`) |
| ps:63; `py:engine/scoring.py:134-172` | `ScoreResult`: `hand_type, scoring_cards, chips, mult, total, dollars_earned, debuffed, breakdown, jokers_removed, cards_destroyed, saved, joker_creates` | `Score`: `hand_type, chips, mult, total, dollars, debuffed` (up: `jackdaw/core/views.py:113-135`). `scoring_cards`: `Game.scoring_cards(positions)` (up: `game.py:111-119`) or `last_play.scoring` with `record_scoring` on (:305-322). `jokers_removed`, `cards_destroyed`, `joker_creates`: only by stepping a clone and diffing its areas. `breakdown`, `saved`: missing (Q1) |
| ps:342 | `jackdaw.engine.game._joker_end_of_round_effects` (`BoardSequence.end_round`) | Stage 3 (the engine's own round end on the board, plan:279-) |
| ps:337 | `Card.remove_from_deck(state)` (`BoardSequence`) | Stage 3 |
| ps:136-156 `scoring_view` | reads `current_round.{hands_left, hands_played, discards_left, discards_used, mail_card.id, idol_card, ancient_card.suit}`, `dollars`, `deck`/`hand`/`discard_pile` lengths and `center_key` tallies, `consumable_usage_total.tarot` | Rust derives the tallies from the board's cards every frame (`s0:208-210`, up: `crates/jackdaw-core/src/cards.rs:253-332`). Counters and targets live in snapshot `current_round`/`game`; frozen-view fields per caller follow plan:240-246 |
| ps:259-266 | `j.ability["name"]` in `RANDOM_JOKERS`/`HANDS_LEFT_JOKERS`; `c.center_key == "m_lucky"`; `blind.name == "The Hook"` | `CardView.key` -> name from `jackdaw/engine/data/centers.json` (probe: `m_lucky` -> `"Lucky Card"`); `BlindView.key == "bl_hook"` (`BlindView` has no name, up: `views.py:76-99`; `blinds.json` has names) |
| hf:50, 65-67, 102-108; `baselines.py:75-77` | `c.base.id`, `c.base.suit`, `c.base.nominal` | `CardView` has `rank` (string) and `suit`. It drops `base.id` and `base.nominal` (`views.py:47-73`), which the snapshot carries (probe: `{'id': 14, 'nominal': 11, 'value': 'Ace', 'suit': 'Spades', ...}`). Read the snapshot dicts or derive from rank. 42404f6's `Suit` is a `StrEnum` (probe: `str(c.base.suit) == 'Hearts'`), so suit keys and `str()` agree with Rust's strings |
| hf:132-140 | `raw["deck"]` ranks and suits | `Game.deck` (`CardView.rank/suit`) |
| hf:117, 120 | `raw["blind"]`, `.chips`, `raw["chips"]` | `Game.blind.chips`, `Game.chips` (float) |
| hf:173, 257-263 | table entries `fa.action_type`, `fa.card_target`; `self.env.env._action_table` | unchanged on `CompatGymEnv` (`s1:40`) |
| hf:220-222, 235, 266, 269-270 | `self.env.raw_state` (removed in Stage 1, `s1:21-23`) | `StateCache.game` (`scripts/balatro_wrappers.py:125-127`), `StateCache.hand` (one `Game.hand` read per step, `s1:57`) |
| hf:274, 279 | `raw["last_score_result"].total` | `Game.last_score.total` (up: `game.py:299-303`, "None before any play"). In 42404f6 it is likewise set only at a play (`py:engine/game.py:722`) and persists |
| hv:46-47, 117, 138, 158 | `card.facing == "back"` | `CardView.face_down` |
| hv:68-77 | `jackdaw.env.observation._compute_hand_analysis`, `encode_global_context`, `encode_playing_cards_batch` | missing. 0.2.3's `jackdaw/env/observation.py` has `encode_observation(game)` over the Rust encoder (up: :145). The plan's route is a visible-only board scattered back (plan:103); section 6 has the probe |
| hv:100, 156 | `blind.name` ("The Tooth", "The Hook"), `blind.disabled` | `BlindView.key` (`bl_tooth`, `bl_hook`), `BlindView.disabled` |
| dm:38-39, 47-52 | `jackdaw.engine.data.enums.Rank, Suit`, `jackdaw.engine.data.hands.HandType` (`copyreg` by name, for pickling speed only) | missing; nothing on Rust pickles cards, so the registration goes |
| dm:58-61 | `_state_seed`: `repr` of `[(rank_id, str(suit), ability["name"])]`, `len(deck)`, `need`, the view's `hands_left`, `discards_left` -> `zlib.crc32` -> `np.random.default_rng` | rank id, suit and center name as above (playing-card names `"Default Base"`, `"Lucky Card"`; centers.json). The exact `repr` string must be reproduced (test: crc32 equal on every state) |
| dm:64-77 | `pure_score._score_frozen(..., _BoundRandom("low"))`, `_nopeek_seeds` | swap board + low edits; counter (G7) |
| dm:83 and 3 more readers | `raw.get("discards_left", 0)` at the **top level** | no counterpart (section 4) |

Rust primitives (measured in Stage 0 and the plan): `from_dict` 2.0-2.5 ms, `replace_state` 1.5 ms (same phase),
`to_dict` 1.35 ms, `clone` 1.6-9 us, `preview_play` 17 us, `debug_add` refill 29 us, `Game.hand` view 185 us (plan:340-343;
`s0:176-178`).

## 4. Two pieces of state that are not in the snapshot

1. **The top-level `discards_left` is stale.** 42404f6 writes `gs["discards_left"]` only during a play
   (`py:engine/game.py:671`, inside `play_hand` before `score_hand`). It does not exist at the top level of a fresh run:
   `run_init.py:149` puts the counter in `current_round`. `compute_discard_menu` gates on the top-level value
   (dm:83, `int(raw.get("discards_left", 0)) <= 0`), and so do `tests/test_run10_recipe.py:31`,
   `scripts/discard_fixture.py:70, 84` and `scripts/proto_discard_feature.py:148`.
   - **Probe** (`make_env(discard_menu=True)`, random play from seed 720001, reset seeds 720002+t): the top-level key is
     absent at every hand-play state before the episode's first play (`menu_discard` all zero there). Afterwards it holds
     `current_round.discards_left` as of the last play.
   - **Count:** 184 of 320 hand-play states differ from `current_round.discards_left`.
   - **Consequence:** the discard menu is silent for the whole first hand of each run. It also stays silent on the first
     hand of a round whenever the previous round's last play had no discard left.
   - **What the port needs:** a per-episode memo holding `current_round.discards_left` just before each `PlayHand` step
     (the play does not change the counter), unset at every `reset`. The exporter must carry it for A.
2. **`last_score_result`** persists until the next play (`py:engine/game.py:722`). `Game.last_score` behaves the same way.
   The score check reads it only after a pending play (hf:254-276).

No other stale top-level key is read. `score_hand`'s snapshot (`py:engine/scoring.py:470-495`) reads only keys that
`scoring_view` overwrites, plus `joker_slots`, `starting_deck_size`, `hands_played` and `skips`, which are live fields.

## 5. The golden walks and their regeneration

- **Source.** `tests/test_pure_score.py:65-78` (`golden_walk`):
  - 120 seeds at `100_000 + k` (**panel seeds**), up to 200 steps each.
  - `HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="GOLD")), scored_menu=True)`.
  - `inject(env.raw_state, k)` (:52-62): three jokers from a 30-joker pool, plus enhanced, sealed and foil deck cards.
  - Actions: random legal, from `np.random.default_rng(2026)`, one generator across all seeds.
  - The recorder `collect_obs` (:81-87) keeps `hand_summary` and `menu`.
- **Honest walk.** `tests/test_honest_view.py:147-165`: the same walk with `honest=True`, plus four forced face-down states
  (seeds 100001-100004, prefix `SWAP`, positions 0 and 3 face down). It records `hand_summary`, `menu`, `menu_high`,
  `menu_hidden`, `global` and `hand_card`.
- **The counts are panel-seed counts.** 2,353 legacy states and 2,357 honest states (= 2,353 + 4) are those walks on
  seeds 100000-100119 (`notes/decisions/jackdaw_upgrade_facts.md:109, 212`). A walk on non-panel seeds gives different
  counts. The assertions that carry over:
  - at least 800 states with a scored menu (`test_pure_score.py:97-98`);
  - at least 50 states with `menu_high > menu` (`test_honest_view.py:172`);
  - at least 4 states with `menu_hidden` (:173).
- **Fixtures.** `tests/fixtures/42404f6/obs_golden_{legacy,honest}.npz`, plus `e66de78/` and `ca0c061/`. They are named
  by `golden.jackdaw_commit()`, which reads `direct_url.json` `vcs_info` (`tests/golden.py:18-19`); on the 0.2.3 wheel
  that read raises (`s1f:173-174`).
- **How to regenerate on non-panel seeds.** Write a new script under `notes/decisions/rust_port/stage2/` that runs in
  `py-42404f6`, imports the frozen checkout's `scripts/` and `tests/test_pure_score.inject`, and repeats the 14-line loop
  with the seed offset as a parameter (for example 720101-720220). Keep everything else: prefix `GOLD`, `default_rng(2026)`,
  200 steps, the injection, and the four SWAP states on fresh seeds. Do not edit the frozen checkout. For each recorded
  state, export:
  - the converted snapshot (tape-aware exporter, section 7);
  - the stale `discards_left` memo and `last_score_result.total`;
  - the action table;
  - Python's answers: `need`, the structural combos, per combo every `ScoreResult` field of the legacy score and of the
    honest low and high, `mismatch_reasons` per combo, `honest_mismatch_reasons`, and every observation key above;
  - with the discard menu: keep-sets, discard slots, the `_state_seed` value, every `rng.choice` draw, `best_low` per
    drawn hand, and the per-combo low totals inside it.

  Cost: about 2,350 states, one core, minutes. Both venvs exist on the Mac (`mac_setup.md`).
- **The discard-menu fixture** (`tests/fixtures/discard_menu.pkl`, `scripts/discard_fixture.py`) records 30 random-play
  seeds from 11 upward (non-panel) **and** run07_s1 greedy on panel seeds 100000-100004 (`discard_fixture.py:73-82`). Its
  panel part cannot be a Stage 2 input; its random part can be regenerated as it is.

## 6. Face-down cards: what 42404f6 already does

`py:env/observation.py:340-348` (`_face_up`) and `:1148-1175` (`encode_observation`) already compute the hand analysis
from the face-up cards only. Probe: on 42404f6 (frozen `hv.hide_in_base_obs`), 80 states were tested: 20 seeds
(720031-720050), each with four face-down patterns ((0, 3), (1,), all 8 cards, (2, 5, 7)), Steel Joker and Baron on the
odd seeds. On every state `hide_in_base_obs` leaves `global` and `hand_card` unchanged.

Limits: facings were set by hand, not by The Wheel, House, Mark or Fish; there were no hidden held-card effects beyond
Steel and Baron; there was no forced card.

0.2.3's encoder is described as a bit-for-bit port of that encoder, whose best-hand analysis runs "on the whole face-up
hand" (up: `crates/jackdaw-env/src/observation.rs:1-22`). The Rust honest pass may therefore need no scatter route for
the base observation. The A gate decides (Q2).

## 7. Readers of `raw_state` (22 files; `s1:102`, `s1f` F3)

`grep -lE 'raw_state|_inner\._adapter' scripts/*.py` gives 24 files. Without `balatro_wrappers.py` and `compat_env.py`
that leaves 22.
- **Stage 2:**
  - `hand_features.py`: 7 hits, at :221-222 (the `raw_state` pass-through property), :235, :266, :269, :270 and :274.
  - `discard_fixture.py`: 3 hits (:55, :70, :84).
- **Stage 3 (the shop, C3 and teacher rows plan:104-107, the readouts row plan:109):** `baselines`, `board_matched`,
  `bounds_field_check`, `deck_precheck`, `diagnose_hand_play`, `diagnose_shop`, `facedown_play`, `failure_analysis`,
  `gap_noise_check`, `menu_ceiling`, `proto_discard_feature`, `record_shop_labels`, `record_teacher`, `run_endings`,
  `scripted_shop`, `shop_in_loop`, `shop_log`, `shop_sample_size`, `shop_view`, `slot_map_check`.

**API surface Stage 2 must keep for Stage 3** (callers found by grep):
- `Scorer` (baselines:44, failure_analysis:51, proto_discard_feature:31, diagnose_hand_play:32);
- `scoring_view`, `set_rng_mode`, `rng_mode`, `score_guard`, `set_guard`, `guard_enabled`, `_nullcontext`,
  `roll_counts`, `SCORE_ROLL_KEYS` (scripted_shop:186, 219; deck_value:144; hand_pool:40; deck_precheck:210, 225;
  shop_in_loop:100; nopeek_check:35, 75);
- `mismatch_reasons`, `score_total` (diagnose_hand_play:32);
- `score_structural`, `compute_menu`, `compute_features`, `structural_combos`, `rank_id`, `HAND_TYPES`,
  `PLAYING_PHASE`, `PLAY_HAND_TYPE` (baselines, scripted_shop, deck_value, hand_pool, failure_analysis, menu_ceiling,
  facedown_play);
- `score_bounds`, `honest_mismatch_reasons`, `honest_scoring_view`, `player_view` (bounds_field_check, proto_discard_feature,
  discard_fixture; tests `test_scripted_shop`, `test_shop_view`, `test_shop_in_loop`).

Every one of these takes `raw` (a 42404f6 state dict) today. The Rust input type has to be decided once, for example a
live `Game` plus the per-episode memo of section 4 (R1 in the plan draft).

## 8. Obligations that land in Stage 2

From Stage 0 (`s0:240-263`, `s0:34-37, 167`, `stage0/field_audit.md` A3):
- **`lucky_money` stream sizing** (`s0:242-245`). Size the stream search to the board's worst-case roll count (Lucky
  cards x retriggers: Red seal, Dusk, Seltzer, Hack, Sock and Buskin, Hanging Chad, and Blueprint/Brainstorm copies of
  them), or assert after each preview that the stream advanced at most n times. Fail closed. Assert that no relevant roll
  is exactly 0.0 (the "impossible" `odds = 1e308` / N = 1e-300 caveat, `s0:136-137`). The (i) prototype searched 12 rolls
  (`s0:117`). Label the (i) bounds `dollars` overwrite as a total-only switched-effect control (Sol Q2).
- **The two-Oops Lucky fixture** (`normal` 4) and retrigger cases (`s0:34, 140, 244`). At `normal` 4 the Lucky mult roll
  is not certain (odds 5) while Bloodstone (odds 2) is, so the global and per-joker low edits mix.
- **Stencil/Swashbuckler debuffed-joker count on a real Crimson Heart state** (`s0:167, 248`). Rule-fix candidate:
  Rust `cards.rs:333, 334-342` and Lua `card.lua:4203-4207, 4240-4247` count debuffed jokers; 42404f6 `jokers.py:1123,
  1995` skips them (`stage0/readers/report.md`, debuff table). It is reachable on the live-blind callers built in this
  stage (honest view, legacy view, discard menu); the lookahead is Stage 3. It is admitted only with the source lines and a
  transferred-state reproducer.
- **`blind.prepped` with Fish and Crimson Heart fixtures** (field_audit A3, "to check at Stage 2").
- **The Bull/Bootstraps `dollar_buffer` gate** on every board it changes: Python's value reproduced with the fixed effect
  switched off, totals bit-equal; then Rust's own bounds contain Rust's plays (C) (plan:117-125; `s0:163`).
- **Rule-fix evidence before admission:** G12 and G40 rows with transferred-state reproducers (`s0:246-247`). G12 rides
  on the class B mapping below (`advisor/rust_port/stage1_opus.md:46-53`).

From Stage 1:
- **Converter class B** (empty blind when no blind state is "Current") **and class C** (`game.chips` 0 outside a round),
  so a transferred state with a stale beaten boss cannot have a Luchador or Chicot sale end a finished round (`s1:97-99`;
  `stage1/classify/report.md:156-157`).
- **`shop_free` from tape memory** (G42 Coupon Tag, `classify/report.md:50, 156-157`).
- **Rerun the Stage 1 table gate with the final converter** (`s1:24-25, 46-47`). Today `tests/test_rs_tables.py:3`,
  `test_rs_sixth_sense.py:4`, `test_rs_p1_replay.py:4` and `test_rs_support.py:26` use the pinned prototype (sha256
  `9674e4de6e6c36e4...`, checked by `sha256sum`). `tests/test_rs_g12_obs.py:9` normalises classes B and C in the test. The
  rerun covers the 12,067 states and 48,268 builds (`s1:53`), plus G12-obs and Sixth Sense, against the converter's own
  mappings.
- **`test_run10_recipe.py`'s menu part** (`s1:107`; `stage1/build/notes_23.md:171`): :38-59 (slots, purity, guard),
  :62-67 (zero outside hand play), :70-82 (cost), :95-108 (the seed in the prefix; reads `raw_state["hand"]`), :119-133 (the
  five-weight head trains and reloads; needs sb3-contrib). It uses non-panel seeds 3, 5, 11-13 and 21.
- **The standing rule** (Sol, `s1:147-148`): every gate run provisions `py-42404f6` and reports zero skips.
- **The converter mappings to add** (field_audit "mappings to add"): B, Z, D, T, A, C, H, L, I, U, R, P, K, M, F,
  `sort_id` renumbered by rank, `float(chips)`. A, M and F need history, so the converter is a tape-aware exporter
  (`field_audit.md` last section).

## 9. Out of scope (Stage 3)

- `BoardSequence` (plan:279-314) and every Stage 0 (x) remainder (`s0:257-259`).
- Shop C, all arms: `Valuation` stages 1 and 2, `_passives`, `hand_pool` per-hand outputs (`s0:254`), `record_shop_labels`,
  `shop_in_loop`, and the board cache key on `(chips, mult)` (`s0:260`).
- C3: `deck_value` and `deck_precheck`, owner decision 3 and its stand-in checks (`s0:228-233, 249-253, 261`), Fortune
  Teller.
- `baselines` (greedy, greedy-discard, lookahead swap route), `train_bc`, `lookahead_shop_panel`, `diagnose_hand_play`, and
  the plain evaluator for `evaluate_hand` (plan:326).
- `shop_view`, `shop_head`, `slot_head`, including the Aura `shop_view` row content (`s1:28`).
- Every readout script.
- T for greedy + C and lookahead + C.
- G15 Chaos under Crimson Heart (`s1:140-144`); the `in_stretch_new` pin and overlap labelling (`s1:123, 145-146`); the
  Sixth Sense Glass six; the BS round-end money readers (`s0:262-263`).

`keep_sets` is Stage 3 code (`baselines.py:69`) that Stage 2's discard menu imports. Stage 2 needs it importable on Rust
(R2 in the plan draft).

## 10. Speed-table requirements

- The plan calls for an "honest-menu speed table" (plan:159), with the Stage 1-3 tables "beside entry 37's" (plan:442-443).
  Speed is not a gate (plan:470). Forecast: honest-menu recipes about 1.2-1.6x on deterministic boards, slower on
  random boards (two extra loads per decision, about 5 ms) (plan:472-473). There is no forecast for the run10 discard
  menu.
- **The discard menu is the cost to measure.** One swap board per drawn hand: up to about 8 keep-sets x 6 draws, each a
  `from_dict` of 2-2.5 ms plus about 10-20 previews. Python thaws a pickle per drawn hand instead.
- **Entry 37's reference rows** (`notes/decisions/rust_speed_measurement.md:83-86`): plain env 2,269, run07 recipe env
  (honest menu) 813, run10 recipe env (discard menu, 640 actions) 112 steps/s on 42404f6. Protocol: random play, one core,
  20,000 steps, median of 3.
- **Stage 1's table** (`stage1/speed/report.md`): both machines, interleaved repeats, `scripts/machine.py` printed, load
  recorded, `benchmark-checklist`.
- **The harness** `notes/decisions/rust_speed_bench/bench_env.py` (kinds `run07`, `run10`, :22-23) has two problems:
  - it imports `reevaluate.jackdaw_commit`, which raises on the wheel (`s1f:173-175`);
  - its resets use `rng.integers(1, 1 << 30)` (:36), which can land on a panel seed.

  Stage 2 needs a copy that labels the engine by package metadata and excludes 100000-100299 and 200000-200029.
- **Useful split:** per-decision cost of `score_bounds` and of `compute_discard_menu`, on deterministic and on random
  boards, beside the steps/s rows.

## 11. Smaller facts the build depends on

- **Deck order at the first deal.** The order is equal on both engines for seed 720021 (probe: hand
  `H_Ace D_Queen H_10 C_9 S_5 D_4 H_3 C_3`, deck order equal in its first 12 and last 6 cards). The discard menu indexes
  `deck[j]` by position (dm:108-109), so Rust's `Game.deck` order must equal 42404f6's list order. Transferred states
  keep the converter's order. In play the order after draws, discards and shuffles is untested (Q3).
- **Panel seeds in the tests.** The 42404f6 scoring tests use panel seeds:
  - `test_pure_score.py`: 100000-100119, 100010-100039;
  - `test_honest_view.py`: 100000-100119, 100001-100004, 100007;
  - `test_hand_features.py`: 100000-100005;
  - `test_scored_menu.py`: 100000-100005.

  Their ported versions need a fresh block. Stage 0 used 7000xx-7002xx, Stage 1 710001-710090, and this helper's probes
  720001-720400.
- **State edits in those tests.** The tests edit state in place (`create_joker`, `set_ability`, `facing = "back"`,
  `Blind.create`, `probabilities["normal"]`). On Rust each edit becomes `to_dict` -> edit -> `from_dict` (or
  `replace_state` within a phase) and is installed with the test-only `install_game` (`tests/test_rs_support.py:243`,
  `s1:33-34`). `debug_add` polls `edi{ante}` and drops `perma_bonus` (plan:88-90), so jokers are added as dicts.
- **Honest-pass edits.** The honest pass drops face-down cards from the hand **and** from the tallies (hv:50-57;
  `scoring_view` counts deck + view hand + discard, ps:147-151). On Rust that means removing them from the board, not
  moving them to the deck (plan:241).
- **sb3-contrib and torch.** They are needed by `test_run10_recipe.py:119-133` and the `test_scored_menu.py` policy tests.
  Stage 1 decision 1 installed the frozen pins into `py-rust023` on both machines (`s1:13-15`). Probe, this session:
  `import torch, sb3_contrib, pytest` succeeds in `py-rust023` on Linux (torch 2.14.1+cpu, sb3-contrib 2.9.0) and on the
  Mac over `ssh mac` (torch 2.14.1, sb3-contrib 2.9.0).
