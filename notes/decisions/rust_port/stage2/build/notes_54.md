# Stage 2 build, steps 5 and 4: card adapter, shared helpers, memo; `Scorer`, `bounds`, compatibility layer

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_54.md`). Linux, one core (`taskset -c 5`,
`OMP_NUM_THREADS=1`); the Mac was not needed (the only export ran in 0.6 s). No commit, no push, no install, no
sub-agent. Advisor: the built-in advisor tool (Fable), before the build and at close-out. Not touched: `pure_score.py`,
`hand_features.py`, `honest_view.py`, `discard_menu.py`, `baselines.py`, every existing test file, `tests/parity/`.

Seeds. New 42404f6 states: game seeds 755001-755024 (this build's block 755001-756999). Rust-only probes: run seeds
`"755101"`-`"755120"`, `"755201"`, `"755202"`. Reused inputs: the step 1-2 data (751001-751608 and the discard fixture's
random part 11-40) and, for the NOPEEK rerun, the step 3 trace's game seeds 754001-754010 (the comparison needs the
trace's own games). No panel or pilot seed anywhere: `check_seeds54.py` on the new data checks 84 seeds, 0 violations;
its planted-panel-seed control exits 1.

**Q1 is open with the owner.** It is not decided here. Every field Rust can produce is built and compared; the list is
one constant, `rust_score.COMPARED_FIELDS` = total, chips, mult, hand type, dollars, debuffed, `scoring_cards`,
`jokers_removed`, `cards_destroyed`, `joker_creates`. `breakdown` and `saved` are `NOT_PRODUCED` (reading them on a Rust
result raises `NotProducedError`); they are reported in their own row below, not compared.

## Result

| Check | Result |
|---|---|
| Card adapter = 42404f6 `base.id / suit / nominal` | 223,280 card instances on 4,298 2.1 states (56 Stone, 8,638 Wild), from the Rust views and from the snapshot dicts: all equal. Strength and Death (6 states, 7 changed cards): transferred and used natively on Rust, all equal, same hand order |
| `structural_combos`, `draw_gaps`, `keep_sets` | bodies byte-identical to 42404f6; same lists in the same order on 2,338 2.1 states (legacy and honest view hands), 542 2.2 states (keep-sets) and 10,992 drawn hands |
| Names | every center (299) and blind (30) key in 42404f6's data: `centers.json` / `blinds.json` names equal 42404f6's `ability["name"]` / `Blind.name` |
| `discards_left` memo | replayed 2.2 walks on Rust, both tables: 792 / 792 states equal 42404f6 (lockstep hand check at each), 192 absent, 240 stale; resets at reset |
| `Game.last_score.total` | 792 / 792 replayed states; converter level 5,090 records (2.1 and 2.2) |
| Field parity, 2.1 (legacy score; honest low, high) | 5,275 + 5,286 + 5,286 combos: every field equal except 3 + 3 + 3 `dna_held_copy` and 7 legacy `red_seal_held` (both reproduced, new rule-fix candidates); 0 unexplained, 0 route errors |
| Field parity, 2.3 fixtures (131 records) | 597 + 569 + 569 combos: differences only `dollar_buffer` (gate reproduced), `ox_matador` (new candidate, reproduced) and `crimson_stencil` (the step 9 candidate); 0 unexplained, 0 route errors |
| Deterministic shortcut (Q6) | 1,794 statically deterministic combos: 42404f6's dynamic class agrees on all, and the shared result equals both per-hand boards on all; 2,242 combos are dynamically deterministic but not statically (a chance card held, not played): counted |
| `dollar_buffer` gate | every Bull / Bootstraps total difference (44 combos over 4 fixture records, all three passes) is 42404f6's total with the in-hand dollar sources switched off |
| Rust's bounds hold Rust's own play | 5,539 honest combos (2.1 and 2.3, no Hook or face-down reason): the live Rust play lies in [low, high]; 32 refused by the live game (Cerulean Bell) |
| NOPEEK rerun through the Rust callers | copy and independent hand-feature arms: 234 + 234 calls equal the 42404f6 trace call for call (kind, mode, seed, game, step) |
| Rust suite `JRU_P1_STRICT=1 tests/test_rs_*.py` | 250 passed, 0 skipped, after the last edit |

## Files and functions built

New modules (jackdaw 0.2.3 only; none imports 42404f6's `jackdaw.engine` modules, `pure_score` or a Stage 3 script):

- `scripts/rust_view.py`
  - `adapt(card) -> RsCard`: 42404f6's attribute names (`sort_id`, `center_key`, `card_key`, `base.id / suit / nominal /
    value`, `ability` with `"name"`, `facing`, `seal`, `debuff`) over a `CardView` (id and nominal derived from the rank,
    `RANK_ID`, `RANK_NOMINAL`) or a snapshot card dict (`base` read as written). `rank_id(c)` = `int(c.base.id)`.
  - `center_name(key)`, `center_set(key)`, `blind_name(key)` from the installed `centers.json` / `blinds.json` (`""` for
    the three unnamed centers, as 42404f6 writes).
  - `DiscardsLeftMemo`: `value` (None while absent), `get(default)`, `before_step(game, action)` (writes
    `Game.discards_left` for a PlayHand table entry or dataclass), `reset()`. Reads no hand (Stage 1 rule K2). The
    wrappers own one per env (steps 6-8 wire it into `HandSummaryWrapper`).
- `scripts/hand_combos.py`: `structural_combos`, `draw_gaps`, `keep_sets`, `MAX_DISCARD`, `rank_id` (R2: the
  Rust-importable home; the ported `hand_features` and `discard_menu` import from here).
- `scripts/rust_rng.py`: Balatro's PRNG copied from 42404f6 `rng.py` (`pseudohash`, the pseudoseed step `advance`, the
  LuaJIT TW223 seed and draw; the warm-up as 10 plain steps instead of 42404f6's tables, checked bit-equal on 3,000
  values and 3,000 five-roll streams in a scratch run, and against Rust's own Lucky rolls in a test), plus
  `stream_start`, `rolls`, `roll_of`, `count_advances`.

Extended:

- `scripts/rust_score.py` (step 3's module; `pseudohash` now imported from `rust_rng`, same values):
  - `Scorer(live, hand=None, view="legacy" | "honest" | "discard")` with `score(combo, full=False)`, `total(combo)`,
    `bounds(combo, state_patch=None, full=False)`, `bounds_per_hand` (the Q6 test's route), `switched_off(combo,
    which)` (the gate's board). `.hand` (adapted board hand), `.seed`, `.deterministic`, `.tooth`.
  - `View`, `VIEWS`: legacy (hands_left + 1, Tooth pre-charge), honest (no counter edit, the engine charges The Tooth,
    face-down cards removed from the board), discard (honest counters, Tooth pre-charge; defined for step 8, only its
    Tooth route is tested here). Every view: The Hook `disabled`, Cerulean Bell `forced_selection` cleared.
  - `hand=` takes cards from the live hand or deck (CardViews, dicts, adapted cards or sort ids); the rest of the live
    hand goes to the deck (Stage 0 (iv)'s swap formula).
  - `RsScore` (42404f6 field names, `dollars_earned` = `dollars`), `COMPARED_FIELDS`, `NOT_PRODUCED`, `EFFECT_FIELDS`,
    `NotProducedError`, `BoundsRouteError`.
  - Bounds: `_LowPlan` (global N, stream edits), `_apply_low`, `_apply_high`, `lucky_roll_bound`,
    `stream_state_with_rolls_at_least`, `is_static_deterministic`, `Scorer._check_rolls`.
  - Effects from the stepped clone: `Scorer._effects`, `creates_from_python`, `creates_from_rust`.
  - `pure_score(live, played, held, view)`, `score_total`, `mismatch_reasons(live, played)`.
- New tests (all `py-rust023`): `tests/test_rs_score_cards.py` (12), `test_rs_score_memo.py` (5),
  `test_rs_score_parity.py` (5), `test_rs_score_bounds.py` (19), `test_rs_score_compat.py` (33),
  `test_rs_score_nopeek.py` (3), and `test_rs_score_support.py` (helpers, no tests; run as a script it writes the
  parity tables).
- 42404f6 side, under this folder: `export54_py.py` (names, rank changes, 24 step-4 fixtures; reuses
  `fixtures_py.Fx` on this block), `check_seeds54.py`. Output in `/tmp/jru/stage2_54/` (`names54.json`,
  `ranks54.jsonl.gz`, `fixtures54.jsonl.gz`, `parity54.json`; sha256 below).

### How the main decisions were made

- **Global N per combo.** 42404f6's low roll is `1 - 2^-52`, so an effect of odds o fires iff `normal >= o`, code
  constants too. The scoring-path constants are Glass 4, Lucky mult 5, Lucky money 15 (stage0/ii source audit). N is the
  largest constant the played cards reach that the live odds make certain, else 1e-300; every reached constant above
  the live odds that N would leave possible gets a stream edit. At two Oops (normal 4) with a Glass and a Lucky card
  played this gives N = 4 (Glass breaks, as in 42404f6) with `lucky_mult` (rolls >= 0.8) and `lucky_money` (>= 4/15)
  edited. Stage 0's rule (1e-300 below 5) would have missed `cards_destroyed` there. Per-joker odds: N or 1e308.
- **Stream edits** search a fixed candidate sequence (i x golden ratio mod 1, 13 decimals, as Stage 0) with the board's
  own hashed seed, for a state whose next n rolls all miss; n is `lucky_roll_bound` (Lucky cards x (1 + Red seal +
  Hack / Sock and Buskin / Dusk / Seltzer `repetitions(extra)` + copies), + Hanging Chad once; Glass: one per Glass card).
  Budget 500,000 candidates, then `BoundsRouteError`. After every low preview on a chance board the stepped clone's
  streams are checked: each edited stream advanced at most n times with every roll above its threshold, and no roll of
  any chance stream was exactly 0.0. Any failure raises. No fixture needed more than the budget.
- **Stepped clone.** `full=True` (and every low preview on a chance board) steps a clone of the board and reads its
  snapshot. A play that clears the blind would run Rust's round end (Gros Michel, Popcorn, Mr. Bones), which 42404f6's
  `score_hand` never ran: that clone gets round chips -1e300 first and must score exactly as the plain play, else
  `BoundsRouteError`. `jokers_removed`: live-joker positions missing afterwards; `cards_destroyed`: played positions
  missing from every playing-card area; `joker_creates`: new sort ids, normalised to `("consumable", set)` /
  `("playing_card", front, center)`, against 42404f6's descriptors filtered by its own room rule (game.py:2755-2772).
- **Tooth pre-charge** by `debug_set(money = live + len(combo))` on the trial clone: proven bit-equal (every field,
  full) to a per-combo snapshot board on the three Tooth fixtures, legacy and discard views.

## Red, then green

- Step 5: `test_rs_score_cards.py` and `test_rs_score_memo.py` were written first: 2 collection errors
  (`ModuleNotFoundError: No module named 'rust_view'`). With the modules: 16 passed, 1 failed
  (`test_names_equal_...`: `KeyError: 'name'` on `soul`; fixed by 42404f6's own "" for unnamed centers), then 17 passed.
- Step 4: the code came before the tests. I wrote an exploratory parity script first (`/tmp/s254/parity1.py`) and turned
  it into the tests afterwards. This departs from the brief's order. Evidence that the tests test the code: against
  HEAD's `rust_score.py` (no `Scorer`), the four step-4 files give 3 collection errors (parity, bounds, compat:
  `AttributeError`) and 3 failed (nopeek). Every edit test also has a control that removes the edit and must fail (table
  below). Two tests failed on their first run because their thresholds were wrong, not the code: the static-deterministic
  count (1,794, not > 3,000) and the Bell combos the live game refuses. One control (`test_hook_disabled...`) passed
  vacuously and was rebuilt: that fixture has no held-card reader, so the control now makes the hand Steel.

## Tests

| Test | What it checks | Result |
|---|---|---|
| `test_rs_score_cards::test_adapter_equals_42404f6_base_on_every_21_card` | adapter from views and from dicts = 42404f6 base, every playing card of every 2.1 state | pass (223,280) |
| `::test_adapter_after_strength_and_death_transferred_and_native` | ranks54: transferred after-state, and the Tarot used natively on the transferred before-state: same cards, order, adapter values | pass (6 states) |
| `::test_adapter_derives_rank_values` | the derived id / nominal table; view attributes | pass |
| `::test_names_equal_42404f6_ability_names_for_every_center` | names54.json: every center and blind | pass |
| `::test_adapted_card_ability_carries_the_name` | `ability["name"]` on adapted jokers and cards | pass |
| `::test_helper_bodies_byte_identical_to_42404f6[3]` | source text, def line to end, against this worktree's and the frozen checkout's files | pass |
| `::test_structural_combos_and_draw_gaps_on_every_21_state` | combo lists (legacy hand; honest visible hand) and `hand_summary[26:28]` | pass (2,338) |
| `::test_keep_sets_and_drawn_hand_combos_on_every_22_state` | keep-sets; each drawn hand rebuilt from the Rust game's deck order has 42404f6's cards and combos | pass (542 states, 10,992 hands) |
| `::test_copied_prng_reproduces_rust_lucky_rolls` | rust_rng: unused-stream start, advance count, Lucky money paid = predicted, 20 Rust games at normal 8 | pass |
| `::test_count_advances_fails_closed` | cap behaviour | pass |
| `test_rs_score_memo::test_memo_semantics_on_a_rust_game` | absent, not written by a discard, written by a play, stale, reset | pass |
| `::test_memo_reads_action_types_from_the_table` | table-entry form | pass |
| `::test_memo_and_last_score_reproduce_42404f6_on_every_22_step[640, 500]` | lockstep replay (hand equal), memo, live counter, `last_score.total` | pass (396 + 396) |
| `::test_converted_last_score_equals_42404f6_on_every_record` | converter level | pass |
| `test_rs_score_parity::test_compared_field_list_is_one_constant` | Q1 constant; NOT_PRODUCED fields raise | pass |
| `::test_field_parity_on_every_21_golden_combo` | table below; only the two classified classes | pass |
| `::test_field_parity_on_every_23_fixture_combo` | table below; class membership by fixture; the effect / band fixtures have no difference | pass |
| `::test_effect_fields_are_exercised` | removal, destruction and creation non-empty on both sides and equal | pass |
| `::test_mismatch_reasons_and_pure_score_on_every_21_legacy_combo` | `mismatch_reasons` on 5,275 combos; `score_total` on every 4th | pass |
| `test_rs_score_bounds::test_low_plan_global_n_from_the_constant_odds[9]` | N and stream edits per band (normal 1, 2, 4, 8, 16) and card mix | pass |
| `::test_low_and_high_joker_edits` | per-joker odds N / 1e308; Misprint max = min, min = max; high N | pass |
| `::test_lucky_roll_bound_counts_retriggers` | worst-case count with Red seal, Hack, Sock and Buskin, Chad, Blueprint | pass |
| `::test_stream_edit_exact_and_its_control` | low exact on the Lucky fixtures at normal 4 and 8; control 1 (live stream): fails closed; control 2 (check off): low differs | pass |
| `::test_worst_case_bound_fails_closed_when_too_small` | a bound of 1 on Lucky + Red seal + Hack raises | pass |
| `::test_zero_roll_check_fires` | a 0.0 roll raises | pass |
| `::test_stream_search_fails_closed` | budget exhausted raises | pass |
| `::test_deterministic_shortcut_and_static_vs_dynamic_class` | Q6 (above) | pass |
| `::test_dollar_buffer_gate_switched_effect_control` | labelled total-only switched-effect control: 44 combos gated | pass |
| `::test_rust_bounds_contain_rusts_own_play` | 5,539 real Rust plays inside Rust's bounds | pass |
| `::test_bounds_do_not_read_the_live_rolls` | every live stream mutated: bounds unchanged on 7 chance fixtures; control: copy-mode `score` changes | pass |
| `test_rs_score_compat::test_hands_left_edit[2]` | Acrobat + Dusk last hand, Lucky + Dusk: parity both views; control without + 1 differs | pass |
| `::test_tooth_precharge_debug_set_route_equals_a_per_combo_board[6]` | the route proof (3 Tooth fixtures x legacy, discard) | pass |
| `::test_tooth_honest_charged_legacy_precharged[3]` | parity (Bull board: dollar_buffer only); controls on the Bootstraps board | pass |
| `::test_tooth_state_patch_accepted_only_as_the_honest_charge` | 42404f6's patch accepted on the honest view only | pass |
| `::test_hook_disabled_and_its_control` | parity; control (Steel hand, Hook re-enabled) drops totals | pass |
| `::test_bell_forced_selection_cleared_and_refused_without[8, 10, 12]` | parity; control refused ("forced card") | pass |
| `::test_psychic_eye_mouth_unedited[3]` | board blind = live blind; parity | pass |
| `::test_matador_on_each_boss` | Matador x Tooth, Hook, Psychic, Eye, Mouth: all core fields and scoring cards | pass |
| `::test_times_played_has_no_scoring_reader[4]` | `times_played` 50 on every card changes no field | pass |
| `::test_post_scoring_effects_stay_on_the_clone` | guard on; live and board state hashes unchanged after full scoring (Glass, 8 Ball, DNA, Sixth Sense, Ice Cream, Mr. Bones, Gros Michel) | pass |
| `::test_honest_view_drops_face_down_cards_from_the_board[8]` | board hand = visible cards; deck length unchanged; parity | pass |
| `test_rs_score_nopeek::test_nopeek_sequence_through_the_rust_callers_equals_42404f6[copy_hf, indep_hf]` | the rerun (above) | pass |
| `::test_control_an_extra_seed_per_call_diverges` | a pure_score taking two seeds is caught | pass |

## Per-field parity

Cells: equal / compared. "legacy" = `Scorer.score` on the legacy view (copy mode, the live RNG), "low" / "high" =
`Scorer.bounds` on the honest view. `breakdown` and `saved`: not produced (Q1), not compared, no reader
(`stage2.md` decision 1).

**2.1 golden states** (2,338 hand-play states with answers; 0 unexplained, 0 route errors):

| Pass | combos | total | chips | mult | hand_type | dollars | debuffed | scoring_cards | jokers_removed | cards_destroyed | joker_creates | classes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| legacy | 5275 | 5272/5275 | 5275/5275 | 5272/5275 | 5275/5275 | 5268/5275 | 5275/5275 | 5275/5275 | 5275/5275 | 5275/5275 | 5275/5275 | dna_held_copy 3, red_seal_held 7 |
| low | 5286 | 5283/5286 | 5286/5286 | 5283/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | dna_held_copy 3 |
| high | 5286 | 5283/5286 | 5286/5286 | 5283/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | 5286/5286 | dna_held_copy 3 |

The 2.1 data has non-empty `cards_destroyed` (174 legacy, 584 high) and `joker_creates` (22, 15, 24), but no
`jokers_removed` and no `saved`; the export54 fixtures cover those.

**2.3 fixtures, all** (131 records: fixtures_py 107, export54 24; 0 unexplained, 0 route errors):

| Pass | combos | total | chips | mult | hand_type | dollars | debuffed | scoring_cards | jokers_removed | cards_destroyed | joker_creates | classes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| legacy | 597 | 559/597 | 584/597 | 568/597 | 597/597 | 594/597 | 597/597 | 597/597 | 597/597 | 597/597 | 597/597 | dollar_buffer 13, ox_matador 3, crimson_stencil 25 |
| low | 569 | 533/569 | 558/569 | 537/569 | 569/569 | 566/569 | 569/569 | 569/569 | 569/569 | 569/569 | 569/569 | dollar_buffer 11, ox_matador 3, crimson_stencil 25 |
| high | 569 | 524/569 | 549/569 | 530/569 | 569/569 | 566/569 | 569/569 | 569/569 | 569/569 | 569/569 | 569/569 | dollar_buffer 20, ox_matador 3, crimson_stencil 25 |

**2.3 bounds fixtures** (family `bounds`, 30 records: Lucky at normal 1, 4, 8, 16, the retrigger cases, Bull / Bootstraps
on The Tooth with Matador, the random jokers, 8 Ball):

| Pass | combos | total | chips | mult | hand_type | dollars | debuffed | scoring_cards | jokers_removed | cards_destroyed | joker_creates | classes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| legacy | 145 | 138/145 | 138/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | dollar_buffer 7 |
| low | 145 | 138/145 | 138/145 | 142/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | dollar_buffer 7 |
| high | 145 | 134/145 | 134/145 | 135/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | 145/145 | dollar_buffer 11 |

This build's band fixtures (6: Glass at normal 1 and 4, Glass + Lucky at 4 and 8, Lucky + retriggers at 8, Lucky + Bull
at 8) differ only by `dollar_buffer` (2 legacy, 5 high); its effect fixtures (12) only by `dollar_buffer` (4 per pass,
`e54_bull_gold_seal`). Every one of the differences is in a class; the classes by fixture:
- `dollar_buffer`: bd_bull_bootstraps_tooth_matador (+dm), e54_bull_gold_seal, g54_lucky_bull_normal8;
- `ox_matador`: boss_matador_ox (+dm);
- `crimson_stencil`: ch_stencil_swashbuckler, ch_after_play_prepped, ch_stencil_debuffed (each + dm).

## Differences found, for the gate (none patched)

Each is reproduced by the classifier in `tests/test_rs_score_support.py`. dollar_buffer is pre-named in the plan;
crimson_stencil is the known step 9 candidate; **the other three are new rule-fix candidates** (Rust follows Lua,
42404f6 does not). They are not admitted here. Each needs its admission row (R5) or goes to the owner.

| Class | Rust | 42404f6 | Lua 1.0.1o | Where | Reproduction |
|---|---|---|---|---|---|
| `dollar_buffer` (pre-named) | `joker/batch_b.rs:72-76, 165-170, 199-205` | `jokers.py:1076-1081, 1185-1196` | (plan section 1) | Bull / Bootstraps with Gold seal, Lucky money, Matador on The Tooth: 44 combos | switched-off board = 42404f6's total, 44 / 44 |
| `dna_held_copy` (new) | `joker/batch_d.rs:333` (copy into the hand during `before`) | copy made after scoring from `joker_creates` (`game.py:740-743`) | `card.lua:3501-3509` (`G.hand:emplace(_card)` in `before`) | 751043 t=6, 12, 13: DNA copies a Steel King, the held copy adds x1.5 (total 22 -> 33); 3 combos x 3 passes | board with DNA debuffed = 42404f6, every field but `joker_creates` |
| `red_seal_held` (new) | `scoring.rs:460-463` (held Red seal repeats only if the card had an effect on the first pass) | `scoring.py:779-784` (always repeats) | `state_events.lua:812-818` (`next(effects[1]) or #effects > 1`) | Reserved Parking with a held Red-seal face card: dollars 2 vs 1 (751048 t=3-5, 751078 t=8), 7 legacy combos; the bounds cannot show it (certain or impossible rolls) | 42404f6's rule computed offline on the board's own `parking` stream (rust_rng) = 42404f6's dollars |
| `ox_matador` (new) | `blind.rs:324-333` (The Ox triggers in `debuff_hand`, during scoring; money set to 0 there) | `game.py:745-760` (after `score_hand`) | `blind.lua:560` | Matador on The Ox, most-played hand: dollars 0 vs 8; 3 combos per pass | board with Matador's payout 0 = 42404f6 |
| `crimson_stencil` (step 9) | `cards.rs:333-342` | `jokers.py:1123, 1995` | `card.lua:4203-4207, 4240-4247` | Stencil / Swashbuckler with an engine-debuffed joker: 25 combos per pass | classified by condition only; the reproducer is step 9's |

`ox_matador` reaches beyond Matador: on Rust The Ox zeroes the money during scoring, so Bull and Bootstraps would read
$0 there, while 42404f6 reads the pre-play money. No fixture holds Bull with The Ox. `dna_held_copy` reaches every
held-card reader (Steel, Baron, Shoot the Moon, Raised Fist, Reserved Parking) on a single-card first hand with DNA.

Mapping E (bare editions): transferred states follow it. No native Rust Aura / Wheel / Ectoplasm case occurs in this
build's tests (the only native steps are Strength and Death), so no native G26 case is flagged for step 9.

## Commands

```bash
W=~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade; B=$W/notes/decisions/rust_port/stage2/build; cd $W
P="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python"
R="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python"
$P -I $B/export54_py.py /tmp/jru/stage2_54                     # 42404f6 side, 0.6 s (names, ranks, 24 fixtures)
python3 $B/check_seeds54.py /tmp/jru/stage2_54                 # 84 seeds, 0 violations; --control exits 1
$R tests/test_rs_score_support.py /tmp/jru/stage2_54/parity54.json      # the parity tables (38 s)
$R -m pytest -q -p no:cacheprovider tests/test_rs_score_*.py           # this build's tests
JRU_P1_STRICT=1 $R -m pytest -q -p no:cacheprovider -rs tests/test_rs_*.py   # the whole Rust suite
```

Data (`JRU_S2DATA` default `/tmp/jru/stage2_testdata`, `JRU_S54DATA` default `/tmp/jru/stage2_54`), sha256:
`fixtures54.jsonl.gz` 14ecc4f6...92505, `names54.json` 8a2f8e50...a13dc, `ranks54.jsonl.gz` 9987ea35...202fc.

## Suite

- `JRU_P1_STRICT=1 tests/test_rs_*.py`, after the last edit: **250 passed, 0 skipped** in 378 s on one core (92 of
  them `test_rs_score_*.py`: this build's 77 plus step 3's 15, which still pass with the extended module).

## Open issues

1. **Q1 (owner).** The gate's field list is `COMPARED_FIELDS`. If the owner takes the recommendation, nothing changes;
   if a field is dropped, edit that one line. `breakdown` and `saved` cannot be produced. `saved` could be derived from
   the stepped clone (Mr. Bones removed and the run going on), but the brief says not to decide it.
2. **Three new rule-fix candidates** (`dna_held_copy`, `red_seal_held`, `ox_matador`, table above), unadmitted. Until
   each is admitted with its Rust, 42404f6 and Lua lines, a transferred reproducer and the switched-off gate, or the
   owner rules on it, Stage 2's gate cannot pass (nor with `crimson_stencil` unadmitted). `red_seal_held` and
   `ox_matador` also change live play (C, T). Mime is a likely sibling of `red_seal_held`: 42404f6's `_mime`
   (jokers.py:973-978) repeats a held card unconditionally, while Lua's Mime has the same has-effect condition as the
   Red seal. That is from the source only; no Mime fixture was run, so the admission row should cover both. The `ox_matador` admission also needs a Bull / Bootstraps under The Ox reproducer: the
   classifier verifies only the Matador payout.
3. **NOPEEK, discard-menu arms.** `indep_dm_base` and `copy_dm` need `best_low` inside `compute_discard_menu` (step 8).
   The two hand-feature arms are rerun here. The dm arms' Scorer builds come from `score_bounds` (step 7).
4. **`roll_counts`** is still absent (notes_3 open issue 2). `_check_rolls` now has the per-stream advance count it
   would need, but only on low previews of chance boards.
5. **Cost.** A chance board's low preview reads the stepped clone's snapshot (about 1.4 ms) for the roll checks. Each
   `full=True` play does the same. Deterministic boards use one plain preview per combo. Speed is step 13.
6. **`switched_off` covers the dollar sources met so far** (Gold seal, Lucky money, Business, Reserved Parking,
   Matador, Golden Ticket, Rough Gem, To Do List). A new source under Bull or Bootstraps shows up as unexplained, not as
   a pass.
7. **The `discard` view** is defined (honest counters, Tooth pre-charge, swap) and only its Tooth route is tested here.
   Step 8 owns its A gate (`best_low` per drawn hand against the 2.2 `combo_low` entries).
8. **Static deterministic class.** The key audit lists Misprint, Bloodstone, Space, Business, Reserved Parking and 8 Ball,
   and Lucky / Glass cards in the hand. 42404f6's dynamic class agreed on every combo. 2,242 combos are dynamically
   deterministic only because a chance card is held and not played. They take the edited route and are exact.
9. **`check_seeds.py`** (step 1-2's) does not allow this block. `check_seeds54.py` checks the new files.
