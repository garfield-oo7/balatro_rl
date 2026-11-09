# Stage 3 (shop C, teachers, shop view, heads, C3, readouts): facts with evidence

9 Nov 2026, Opus 5.5 helper (brief `helper_brief_facts.md`). Read-only apart from this folder. Cost counts were run on
the Linux box on core 4 only (`taskset -c 4`, `OMP_NUM_THREADS=1`), 42404f6 side, game seeds 790001-790035. Nothing ran
on the Mac. No panel or pilot seed was played.

Abbreviations: `plan` = `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (frozen); `s0`, `s1`, `s2` = `stage0.md`,
`stage1.md`, `stage2.md` in `notes/decisions/rust_port/`; `ss` = `scripts/scripted_shop.py`; `py:` = the 42404f6 package
in `~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/`; `rs:` = the 0.2.3 package in
`~/.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/`. Every script named below is in this worktree's
`scripts/`; none of the Stage 3 modules has been changed since the tag `pre-rust-port` (38087c5): `git diff --stat
pre-rust-port HEAD -- scripts` lists only the Stage 1-2 files.

## 1. What Stage 3 must deliver

Plan row 3 (`plan:67`): "Builds: shop C (all arms), teachers, shop view, heads, C3, readouts: the rest of the
inventory." The inventory rows that are Stage 3 (`plan` section 1 table, rows 4-7 and 9):

| Inventory row (plan section 1) | Modules | Gate named in the row |
|---|---|---|
| shop view and heads | `shop_view.py` (162), `shop_head.py` (183), `slot_head.py` (126) | A (rows bit-equal), T |
| shop C, all arms | `scripted_shop.py` (1,204) arms A, B, C, D, C2, C2s, D2, E2, C3; `hand_pool.py` (112); `record_shop_labels.py` (175); `shop_in_loop.py` (128) | A (per-candidate `best` arrays, valuation vectors, decisions, events bit-equal), T |
| C3 | `deck_value.py` (221), `deck_precheck.py` (297) | A |
| teachers and lookahead | `baselines.py` (313), `train_bc.py` (445), `lookahead_shop_panel.py` (265), `diagnose_hand_play.py` (208) | A (intermediate scores, options, sampled hands, labels bit-equal), T |
| readouts | `failure_analysis.py` (482), `board_matched.py` (248), `run_endings.py`, `shop_log.py`, `shop_analysis.py`, `shop_sample_size.py`, `diagnose_shop.py`, `facedown_play.py`, `bounds_field_check.py`, `nopeek_check.py`, `proto_discard_feature.py` (187), `export_tb_curves.py` | A: "same CLIs; each run on both engines on the same non-panel input and compared" |

Plus `pure_score.BoardSequence` (`plan` section 3 items 1-8; `s2` decision 7 Q7 moved it to Stage 3) and the plain
evaluator for `evaluate_hand` (`plan` section 3, compatibility layer, last sentence).

**Inventory gap (council question Q1 in the plan draft).** Twelve scripts in `scripts/` are in no inventory row.
Four of them read `raw_state` or import a Stage 3 module, so they break on 0.2.3 unless ported:

| Script | Why it needs porting | Evidence |
|---|---|---|
| `record_teacher.py` | the teacher route's recorder: `env.raw_state`, `ss.ShopController("C")`, the lookahead's `last_options` | `record_teacher.py:67, 77, 92, 139` |
| `menu_ceiling.py` | `prepare_state(raw)`, `score_combo` | `menu_ceiling.py:22, 42, 47` |
| `gap_noise_check.py` | `ss`, `ScriptedPlayer`, `env.raw_state` | `gap_noise_check.py:39, 41, 56` |
| `slot_map_check.py` | `ss`, `env.raw_state` | `slot_map_check.py:31, 44` |

The other eight (`shop01_gates.py`, `record_baselines.py`, `agreement_readout.py`, `scored_menu.py`, `curve_stats.py`,
`paired_panel.py`, `derive_sell_rule.py`, `shop02_checks.py`) touch no engine object (grep for `jackdaw|raw_state|
pure_score|scripted_shop|baselines|Scorer` gives 0 or 1 comment hit each) and need only an import check in `py-rust023`.
`scored_menu.py` and `agreement_readout.py` are imported by `slot_head.py:32` and `train_bc.py:107`.

## 2. Gate items mapped to the code and to the test that will check them

The gate (`plan:67`): A on regenerated shop visits and teacher decisions for every listed output, bit-equal; T for
greedy + C and lookahead + C on 30 non-panel seeds; every readout compared on the same non-panel input.

| Gate item | 42404f6 code that produces it | Rust route (plan) | Test (proposed name) |
|---|---|---|---|
| per-candidate `best` arrays | `Valuation._eval` stage 1 loop, `ss:205-234`; `hand_pool.hand_best`, `hand_pool.py:30-41` | pad-route board per sample, `plan` section 3 table row "Shop C stage 1, `hand_pool`" | `test_rs_shop_valuation.py` (per board, per sample, every structural combo) |
| valuation vectors | `Valuation.add_parts/add/remove/swap/crosses/planet`, `ss:297-347`; `record_shop_labels.c_values`, `record_shop_labels.py:60-74` | over the boards above | `test_rs_shop_valuation.py`, `test_rs_shop_labels.py` |
| `_passives` outputs | `ss:124-136`, `_size_of` `ss:308-315` | throwaway snapshot, `BuyCard` / in-place `SellCard`, `plan` section 3 `_passives` | `test_rs_shop_passives.py` (150 jokers, add and remove, editions, debuffed, decayed Turtle Bean, two Oops, Eternal) |
| sampled-hand sizes | `size = max(1, min(hand_size, self.max_size))`, `ss:217, 255`; `max_size = min(len(cards), hand_size + 6)`, `ss:171` | same formula on the Rust pool | compared before scores (`plan` section 3 `_passives` last line) |
| decisions, events | `ShopController._decide`, `_decide_pack`, `_decide_tarot`, `ss:504-716`; `_event`, `ss:783-797` | the controller over a snapshot adapter (section 4) | `test_rs_shop_decisions.py` on regenerated visits; T |
| labels, BC inputs | `record_shop_labels.play_and_label` (`:77-128`), `record_teacher.play_and_record` (`:53-110`); `train_bc` reads the npz files | same recorders on 0.2.3 | `test_rs_teacher_record.py`: npz arrays equal key by key |
| `shop_actions` rows | `shop_view.describe`, `shop_view.py:75-110` | compatibility encoder for the four sub-rows (section 3) | `test_rs_shop_view.py` |
| `BoardSequence` per-hand winners, RNG state, mutations, payouts, next-round inputs | `pure_score.py:270-355`, `ss:269-287` | `plan` section 3 items 1-8; Stage 0 (x) prototype `stage0/x/rust_board_sequence.py` | `test_rs_board_sequence.py` |
| lookahead multi-node intermediate scores and options | `baselines.Lookahead`, `baselines.py:113-169`; `hand_action`, `:197-237`; `last_options`, `:230` | swap route per node, copy-mode live RNG (`plan` section 3 RNG contract, frozen-context table row "Lookahead") | `test_rs_lookahead.py` per node: hand, local deck, `hands_left`, `need`, `depth`, every `best_play` (combo, score), option list |
| T: greedy + C, lookahead + C, 30 non-panel seeds | `lookahead_shop_panel.play_game`, `:71-80` (`ScriptedHandModel`, `:46-68`) | both engines, same seeds | extension of the Stage 1 replay harness (section 8) |
| readouts on the same non-panel input | section 6 | both engines | one comparison per script (section 6) |

## 3. Every 42404f6 jackdaw call in the Stage 3 modules, with its 0.2.3 route

"Stage 2" means a module that exists on this branch. "Missing" means 0.2.3 has no such function and the port must
reimplement it from the data tables or the snapshot, with its own test against 42404f6.

| Call (caller) | 0.2.3 route | Status |
|---|---|---|
| `env.raw_state` (20 scripts, `s2/facts.md` section 7) | `StateCache` (`balatro_wrappers.py:112-165`) plus a snapshot adapter (section 4) | `raw_state` removed in Stage 1 (`s1:21-23`, decision 3); adapter **missing** |
| `pure_score.Scorer(gs, hand)` (baselines:61, failure_analysis:210, 244, proto_discard_feature:46) | `rust_score.Scorer(live, hand, view="legacy")` (`rust_score.py:464-515`) | Stage 2; takes a live `Game`, not a `gs` dict |
| `pure_score.Scorer` on a shop-origin view (`ss:222`, `hand_pool.py:40`, `deck_value.py:151`) | pad-route board (`plan` section 3 table); prototype `stage0/board.py:shop_board` | **missing** in `rust_score` (Stage 0 prototype only) |
| `pure_score.set_rng_mode("independent", seed_base)` (`ss:219`, `hand_pool.py:39`, `deck_value.py:144`) | `rust_score.set_rng_mode(mode, seed_base)` (`rust_score.py:88`) | Stage 2 |
| `pure_score.scoring_view(raw)` (`ss:186`; `diagnose_hand_play.py:53` via `prepare_state`) | the view's frozen fields become board edits | `hand_features.scoring_view` raises (`hand_features.py:74`; `s2` "Open items" 2: renamed or raising names) |
| `pure_score.score_guard`, `guard_enabled` (`shop_in_loop.py:100-101`) | `rust_score.score_guard(live)` by `state_hash` (`rust_score.py:130-145`) | Stage 2 |
| `pure_score.roll_counts`, `SCORE_ROLL_KEYS` (`nopeek_check.py:35`) | Rust has no per-key roll counter; `rust_rng.count_advances` (`rust_rng.py:109`) on the stepped clone | **missing** (`s2` open item 2: "`roll_counts`, for `nopeek_check`") |
| `pure_score.BoardSequence` (`ss:274`) | `plan` section 3 items 1-8 | **missing** (Stage 0 (x) prototype only) |
| `pure_score.mismatch_reasons`, `score_total` (`diagnose_hand_play.py:32`) | `rust_score.mismatch_reasons`, `score_total` (`rust_score.py:756-777`) | Stage 2 |
| `jackdaw.engine.blind.Blind.create(key, ante, scaling, ante_scaling).chips` (`ss:139-144` boss target, `ss:162` `bl_small`) | reimplement from `rs:engine/data/blind_amounts.json`, `blinds.json` (`mult`) and the snapshot's `modifiers.scaling`, `starting_params.ante_scaling` | **missing**. Stage 0 (iii) passed Python's chips into the Rust board (`stage0/board.py`, `spec["blind_chips"]`), so the Rust-side computation is untested. No helper exists in `scripts/` (grep `blind_amounts|ante_scaling`) |
| `HandLevels.most_played()` (`ss:543`) | reimplement: strict `>` over 42404f6's `HandType` insertion order (`py:engine/hand_levels.py:97-109`) on the snapshot's `hands[*].played` | **missing**. The 0.2.3 snapshot's `hands` dict is in alphabetical order (probe: first keys "Five of a Kind", "Flush"), so its order must not be used. `current_round.most_played_poker_hand` is engine-computed: not used, compared on T data as a side check |
| `HandLevels.level_up(ht)` on a copy (`ss:342-347`) | edit the board's `hands[ht]`: level + 1, chips and mult by `py:engine/hand_levels.py:64-76` (`s_chips + l_chips x (level - 1)`, same for mult) from `rs:engine/data/hands.json` | **missing** |
| `economy.spendable_dollars(raw)` (`ss:457, 528`; `tests/test_scripted_shop.py:116`) | `game.dollars - game.bankrupt_at` (`py:engine/economy.py:117-125`) | **missing**, one line; `plan` section 1 row "reimplemented from the data tables" |
| `economy.can_afford(raw, cost)` (`shop_view.py:77, 96`; inside `encode_shop_item`) | `cost <= 0 or cost <= spendable` (`py:engine/economy.py:128-142`) | **missing**, one line |
| `round_earnings.interest` at CashOut (`ss:418-422`, readout `interest` in the row) | the converter maps `round_earnings` to `$.sim.pending_cashout` (`tests/parity/convert.py:778, 810`), but writes `earnings.total` there (`:410`): the snapshot holds the round's total, not its interest part | **missing**: interest recomputed (42404f6 `calculate_round_earnings`, `py:engine/economy.py:145`) from the pre-cash-out state, or read as a dollars difference; a test against 42404f6's `round_earnings.interest` |
| `card.add_to_deck` / `remove_from_deck` on a scratch dict (`ss:124-136`; `pure_score.py:334-336` `jokers_removed`) | `BuyCard` / `SellCard` on a throwaway (`plan` section 3); `BoardSequence` item 7 | **missing** in production; Stage 0 (iii) prototype `stage0/iii/passives_rs.py` exact 1,816/1,816 |
| `jackdaw.engine.data.prototypes.BOOSTERS[key].config` (`ss:638-642`, `deck_value.py:205-216`) | `rs:engine/data/centers.json` `config` (probe: `p_arcana_jumbo_1 {'choose': 1, 'extra': 5}`) | data table; equality to 42404f6's per key is a test |
| `prototypes.TAROTS` (`deck_value.py:46`) | the keys with `set == "Tarot"` in `centers.json` (22 keys) | data table; same sorted list is a test |
| `prototypes.JOKERS` (`shop_analysis.py:23`, `joker_type`) | `centers.json` | data table |
| `get_consumable_target_info(card)` on a free-standing Tarot (`deck_value.py:73-76`) | `rs:env/consumable_targets.get_consumable_target_spec(key)` (`:111-151`, takes a center key); `rs:env/action_space.get_consumable_target_info(game, area, i)` needs an area position | route exists; equality per Tarot key is a test (Stage 1 compared the positional form on 10,335 table entries, `s2` results table) |
| `Card()`, `set_ability`, `_sort_id_counter` (`deck_value.py:52-69`, `deck_precheck.py:149-157`) | a Tarot dict on a board clone; `sim.next_sort_id` on the snapshot | **missing**; `plan` section 1 C3 row: "Tarot effects by `UseConsumable` on a board clone holding the actual Tarot dict" |
| `consumables.use_consumable`, `game._apply_consumable_result` (`deck_value.py:79-100`, `deck_precheck.py:88-89`) | `UseConsumable` step on a board clone, then read the after-Tarot dicts | **missing**; `s0:250-252` obligation (section 5 row O1) |
| `packs.generate_pack_cards` (`deck_precheck.py:150-160`, logging only) | open the pack on a clone (`plan` section 1 C3 row) | **missing** |
| `jackdaw.engine.hand_eval.evaluate_hand(played).scoring_cards` (`baselines.py:220-222`, `proto_discard_feature.py:37-38`) | the plain evaluator over `CardView`s, not `Game.scoring_cards` (`plan` section 1 row and section 3 last paragraph) | **missing** (Splash, Stone, Four Fingers, Shortcut, Smeared tests, `plan` section 3) |
| `jackdaw.engine.data.hands.HAND_BASE`, `HandType` (`proto_discard_feature.py:37`) | `hands.json` | data table |
| `jackdaw.env.ActionType` (`baselines.py:43`, `ss:784`, many readouts) | `rs:env/action_space.ActionType` (`:66`) | exists; ids 0-20 equal, 21/22 skipped by `CompatGymEnv` (`s1`) |
| `env.env._action_table` (`baselines.py:184`) | `RunWrapper.action_table` (`balatro_wrappers.py:202`) | Stage 1 |
| `jackdaw.env.gymnasium_wrapper._subsample`, `MAX_ACTIONS` patched (`failure_analysis.py:140-150`) | `compat_env._subsample`, `_jw.MAX_ACTIONS` (`compat_env.py:67-73, 127-135`) | Stage 1; the readout's monkey-patch must target `compat_env` |
| `observation.center_key_id` (`shop_view.py:78, 106`), `NUM_CENTER_KEYS` (`shop_head.py:79`) | `rs:env/observation.center_key_id` (`:79-82`) | exists; **measured equal**: the full key-to-id map of `py-42404f6` and `py-rust023` diffs empty (this session, core 4) |
| `observation.encode_joker`, `encode_consumable`, `encode_shop_item`, `encode_playing_card` (`shop_view.py:78, 99-106`) | rebuild project-side to 42404f6's values (`plan` section 3 compatibility encoder; `py:env/observation.py:364-580`) | **missing**: `rs:env/observation.py` has only `encode_observation(game)` (`:145`). `encode_consumable` calls `consumable_block_reason(card, gs)` (the UseConsumable mask gate), `encode_joker` reads `base_cost`, `sell_cost`, `perish_tally`, `ability.mult/t_mult/x_mult/t_chips/bonus/extra` |
| `MaskablePPO.load(runs/...)` (every model-driven script) | unchanged (inference only, `JRU_RUNS`) | models are read-only inputs, `s2` decision 4 |
| `reevaluate.jackdaw_commit()`, `data_dir()` (`ss:1042, 1097`, `failure_analysis.py:44, 72`, `lookahead_shop_panel.py:35, 164`, `board_matched.py:51`, `shop_sample_size.py:25`) | `balatro_wrappers.jackdaw_version()` (`:329`) | raises on the wheel (`s1` open item 4); Stage 4 owns manifests. Stage 3 readouts must take an explicit `--out` outside `data/` |

## 4. The input type: what the snapshot adapter must give the Stage 3 code

Every Stage 3 module reads a 42404f6 state dict `raw` of live Python objects. The keys read (grep over the Stage 3
modules, counts in brackets): `hand` (22), `round_resets` (17), `jokers` (15), `blind` (13), `hand_size` (10), `deck` (10),
`dollars` (9), `current_round` (8), `shop_cards` (7), `hand_levels` (6), `chips` (6), `joker_slots` (5), `discards_left`
(5), `discard_pile` (5), `probabilities` (4), `pack_cards` (4), `hands_left` (4), `shop_boosters` (3), `rng` (3),
`starting_params` (2), `modifiers` (2), `round_earnings`, `interest_amount`, `consumable_slots`, `bankrupt_at`, `ante`
(1 each). Card attributes read: `cost`, `sell_cost`, `base_cost`, `ability["set"|"name"|"consumeable"|"extra"|...]`,
`edition`, `center_key`, `base.nominal`, `base.suit`, `base.id`, `facing`, `debuff`, `eternal`, `perishable`, `rental`,
`perish_tally` (`ss`, `shop_view.py`, `deck_value.py`, the 42404f6 encoders).

Name mapping to the 0.2.3 snapshot (`Game.to_dict()`; probe this session): `deck` -> `areas.deck`, `discard_pile` ->
`areas.discard`, `shop_cards` -> `areas.shop_jokers`, `shop_boosters` -> `areas.shop_booster`, `probabilities["normal"]`
-> `game.probabilities_normal`, `hand_levels` -> `hands`, `round_earnings` -> `sim.pending_cashout` (the total only, section 3). Full field map:
`stage0/field_audit.md` and `tests/parity/convert.py:745-830`.

**Identity.** 42404f6 compares cards by object identity, which a snapshot dict rebuilt each step does not have:

| Site | Use | Rust key |
|---|---|---|
| `ss:198-203` | board cache key `tuple(id(j) for j in jokers)` | `sort_id` (`s0:260`: the key also holds `(chips, mult)` levels only; a board pair differing only in `played` counts is in Stage 3's A gate) |
| `ss:180, 213, 258` (`_keep`) | keeps keyed objects alive so `id()` is not reused | not needed with `sort_id` |
| `ss:516-524` (`:522`) | `_pending`: find the card again by `c is obj` | `sort_id` |
| `ss:548-550`, `:639` | `_seen` dedup by `is`; excludes held jokers by `is` | `sort_id` |
| `ss:556-557` | `_offer_vpd` keyed by `id(c)` | `sort_id` |
| `ss:650` | C3 deck-valuation key `id(val)`, `tuple(id(j) ...)` | object id of the port's own `Valuation`; joker `sort_id`s |
| `deck_value.py:98-99` | destroyed cards by `id(c)` | `sort_id` |
| `pure_score.py:333-336` | `jokers_removed` by `j in self.jokers` | `sort_id` |

**Deck order.** `Lookahead.draw` indexes the local deck with numpy draws (`baselines.py:118-122`), so the adapter's
`deck` must be in 42404f6's list order: the snapshot's `areas.deck`, bottom = index 0 (`s2` decision 3).

One behaviour differs between a reference and a copy: `_seen` holds the **live object**, so a joker that was offered,
bought, changed in play (scaling, `sell_cost`, edition) and later sold re-enters the pack estimate (`ss:639`) with its
changed fields. A dict copied when first offered would keep the old fields. The adapter must refresh a seen joker's dict
from wherever its `sort_id` now sits (or keep the last state it had before it left the game); this needs a test with a
bought-scaled-sold joker, not an assumption. The same holds for `_pending` across the step that sells the weakest joker.

## 5. Obligations carried into Stage 3

| # | Obligation | Source | Lands in |
|---|---|---|---|
| O1 | Rust `UseConsumable` reproduces Python's after-Tarot dicts per valued Tarot kind (Death copy fields, Strength rank wrap, Hanged Man destroy, suit changes); Fortune Teller's Tarot count and the consumables area restored after it (or the after-Tarot board built by `from_dict`); a Fortune Teller board in the C3 inputs | `s0:250-253` | `deck_value` port, `test_rs_deck_value.py` |
| O2 | `deck_value` routes: enhanced pads; the joker-parameter route where pads are infeasible; per-board float check | `s0:188-215` (measured section), plan table `s0:42-43` | `deck_value` port |
| O3 | Owner decision 3: stand-in joker at Python's value where its per-board check passes, else Rust's joker-parameter output (never the plain derived-tally board), each case logged with its count; the stand-in's identity caveats (Baseball Card, Blueprint/Brainstorm, joker-count readers, any `center` reader), `sell_cost` (Swashbuckler, Temperance: the stand-in carries Stone Joker's) and the Steel analogue tested; the gate cites `s0` "Owner decisions" 3 and the TSV row | `s0:228-235, 260-261` | `deck_value` port; report |
| O4 | `hand_pool` per-hand outputs in the A gate | `s0:254` | `test_rs_hand_pool.py` |
| O5 | (vii) is narrow; Stage 3's T (greedy + C, lookahead + C) is the real divergence test | `s0:255-256`, `s1` open item 1 | T |
| O6 | `BoardSequence` fixtures not yet built: Glass six destroyed by Sixth Sense (restore Rust's `glass` stream), Pareidolia + Midas, Satellite, 8 Ball (G22), Cavendish extinction, DNA's copy, a Negative joker, Blueprint copying Loyalty; any mismatch rebuilt, admitted as a proven rule fix, or blocks | `s0:257-259`; `stage0/x/report_r2.md:118` | `test_rs_board_sequence.py` |
| O7 | Valuation cache keys on `(chips, mult)` only (`ss:198-203`); keep it; A gate includes a board pair differing only in `played` counts (Card Sharp, Supernova) | `s0:260` | `test_rs_shop_valuation.py` |
| O8 | BS round-end money readers: Delayed Gratification (`discards_left`, `discards_used`), Satellite, interest and To the Moon; fixtures or an argument | `s0:262` | `test_rs_board_sequence.py` |
| O9 | Sixth Sense Glass six (BS, `glass` stream restore) | `s0:263` | as O6 |
| O10 | `shop_view` row content with the Aura expansion (the table side passed in Stage 1) | `s1:28` decision 5 R4, `s1:58` | `test_rs_shop_view.py` |
| O11 | `test_wrapper_terminals.py`'s two `needs_model` tests and the curve-exporter test (Stage 3 consumers) | `s1` open item 6 | ported tests |
| O12 | Labelling of overlapping divergences (21 / 22 / 23 `in_stretch_new` onsets; design in `stage1/fix_r1/notes.md`) | `s1:123` | replay harness |
| O13 | G15: Chaos the Clown debuffed by Crimson Heart; Stage 3's Ante 7-8 T must expect it as a G15 rule fix with a reproducer (`11580aa:docs/parity/gaps.md:35`; v0.2.3 `cards.rs` `set_debuff_at`; 42404f6 `engine/card.py:418-419`) | `s1:140-144` | T classes; `test_rs_rulefix_g15.py` |
| O14 | Pin `in_stretch_new` at 21 / 22 / 23 under `JRU_P1_STRICT=1` until `IN_STRETCH_ALLOW` replaces it | `s1:145-146`; `s2` open item 2 | replay harness test |
| O15 | Every transfer-then-play caller passes `next_action` (G40 refusal) | `s2` decision 14 last bullet; open item 2 | A harness for shop visits and teacher decisions |
| O16 | The `discards_left` memo sees only plays stepped through `HandSummaryWrapper` | `s2` open item 2 | callers that step the env below the wrapper (scripted players use `RunWrapper` directly: `baselines.py:252`) |
| O17 | Renamed or raising names for Stage 3 callers (`scoring_view`, `honest_scoring_view`, `player_view`'s return) | `s2` open item 2 | every Stage 3 import |
| O18 | Delete the dead `known_timing` A/I windows, keeping the tapes3 710071 t=22 G182 case | `s2` decision 12, open item 2 | replay harness |
| O19 | `roll_counts` for `nopeek_check` | `s2` open item 2 | `nopeek_check` port (section 3 row) |
| O20 | The Acrobat/Dusk refusal on saved `full=True` plays (superseded by the round-1 fix, `s2` council round 1 item 1; the open-items list was not updated) | `s2` open item 2 vs council r1 | confirm closed in the Stage 3 report |
| O21 | R6: `record_from_fields` docstring note (Luchador sold outside a round on the previous boss hides G12 in [123]); pin the count (0 in four data sets, 2,626 out-of-round records) | `s2` "Stage 3 obligations" R6 | `obs_compat.py`, a test |
| O22 | R7: Stage 3 callers do not cite the 2,251 obs-compat result as timing evidence | `s2` R7 | report wording |
| O23 | R8: read 42404f6's existing panel dead-end logs (logs only, no seed played) for the G36 state; record the incidence | `s2` R8 | report (read-only task) |
| O24 | R9: `tests/conftest.py` prints the gate switch in the pytest header | `s2` R9 | `conftest.py` |
| O25 | G36 second half (game over at hand size 0 or less with an empty hand, Rust `flow.rs:152-161`, Lua `state_events.lua:356-359`): not admitted; before admitting, settle whether Rust's exclusion of `PlanetPack` matches Lua (which excludes only Tarot and Spectral packs) | `s2` "Stage 3 obligations" | only if T reaches it; else stays open |
| O26 | A firing saved-Sixth-Sense regression (Sol) | `s2` last bullet | test |
| O27 | R4 (Opus): do not reuse decision 14's weak attribution form as evidence for a new class | `s2:` council r1 Opus R4; `advisor/rust_port/stage2_opus.md:54-57` | report rule |
| O28 | The 22 later-stage readers of `raw_state` move with their stages; Stage 6: the four old tests reading `raw_state` (`test_forced_card.py`, `test_win_terminates.py`, `test_full_combo_table.py`, `test_wrapper_terminals.py`) ported or retired by then | `s1` open item 5 | Stage 3 ports the readers; the four tests may wait for Stage 6 |
| O29 | Standing rule (Sol, Stage 1): gate runs provision `py-42404f6` and report 0 skips | `s1` round 2 item 4; `s2` round 2 | gate commands |

## 6. Regenerating shop visits and teacher decisions; the seed blocks

**Seed blocks used so far** (from the stage reports and the campaign TSV; game seeds, never panel 100000-100299 or pilot
200000-200029):

| Block | User |
|---|---|
| 700001-700204 | Stage 0 (walks 700101-700143, shop visits (ix) 700201-700204, (x) and deckvalue 700103-700107) |
| 710001-741777 | Stage 1 (tapes 710001-710411, 711001-711005; speed bench 720001-741777; helper probes 720001-720430, 721001-721300) |
| 750001-770999 | Stage 2 (probe 750001-750015; golden walks 751001-753999; Board 754001-754999; 755001-756999; 757001-758999; 759001-759999; T 760001-760030; C 761001-761300; drivers 762001-769999; fixtures 770001-770999) |
| 780001-789999 | the score-API thread (branch `jackdaw-score-api`, `score_api/facts.md:180`, asserted in its scripts) |
| 900000-900103 | the old shop tests and fixtures (`tests/test_shop_view.py`, `tests/fixtures/shop01_labels`) |
| 790001-790035 | this note's cost counts (section 8) |

A first cost pass of this note used 780001-780031 before the score-API block was found; its output was deleted and the
runs were repeated on 790001+. Nothing else in this worktree, the main checkout's `notes/` or `scripts/`, or the other
worktrees uses a 79xxxx game seed (grep; the 79xxxx numbers in `stage0/deckvalue/out2/*.jsonl` are score totals).
**Proposal: Stage 3 takes 790001-799999**, with sub-blocks per build step (plan draft).

**How to regenerate.** The frozen checkout (`~/.t3/worktrees/balatro_rl/pre-rust-port`, tag `pre-rust-port` = 38087c5)
with `py-42404f6` replays the same drivers 42404f6 used, on new non-panel seeds, and exports each `raw_state` through
`tests/parity/exporter.py` (tape-aware, run history) with every Python answer:

- **Shop visits.** `ss.play_seed(env, model, ctrl, seed)` with `model = lookahead_shop_panel.ScriptedHandModel("greedy")`
  (no checkpoint needed; Stage 0 (ix) and this note use it) for arms C, C2, C2s, D, D2, E2, C3; arm B needs a checkpoint
  (`run07_s1`), arm A is the model alone. Hook points to export: `ShopController.act` (state, mask, table, decision,
  rule), `Valuation._eval` (board key, sizes, `best` per sample), `_passives` (inputs and outputs), `BoardSequence.play`
  and `end_round` (`stage0/x/seq_py.py` already logs these), `_event`.
- **Teacher decisions.** `record_teacher.play_and_record` (`record_teacher.py:53-110`) with `--teacher lookahead` and
  `greedy` (no checkpoint); DAgger mode and `record_shop_labels` need a student checkpoint (`runs/ft01_s1/...`,
  `record_shop_labels.py:21-23`), read-only through `JRU_RUNS`. `record_shop_labels.check_seeds` already refuses panel
  and pilot seeds (`:37-44`).
- **Lookahead nodes.** Wrap `Lookahead.value`, `options`, `greedy_playout` and `best_play` to log per node: hand (sort
  ids), local deck, `hands_left`, `discards_left`, `need`, `depth`, each `(combo, score)`, the draws taken from
  `self.rng` (a `np.random.default_rng(seed)` per game, `lookahead_shop_panel.py:57-60`). The Rust side replays the same
  draws, so node inputs are compared before scores.

**The 30 T seeds.** Proposed: 790101-790130 for greedy + C and the same 30 for lookahead + C (pairing by seed, as plan
section 5 T asks "the same non-panel seeds"). Greedy + C reaches deep antes on this block's neighbours (790002: 20 blinds,
Ante 7; section 8), so these games are the first realistic route to G15 (Crimson Heart is the Ante 8 showdown boss) and
to native Ante 8 states; Stage 1's T reached Ante 6 at most (`s1` open item 1).

**Old tests use panel and pilot seeds.** `test_scripted_shop.py:109, 139, 161, 206, 315-372`, `test_hand_pool.py:96,
106`, `test_deck_precheck.py:21, 90, 96`, `test_shop_in_loop.py:69, 88, 101, 139`, `test_c3_teacher.py:34, 81, 105`,
`test_pure_score.py:297, 333, 345`, `test_scored_menu.py:27-177` play 100000-100299 or 200000-200029 directly, and
`test_recipe_readouts.py:44-154` compares against recorded panel rows. The port may not play them (`plan:326`). Stage 1's
precedent (`s1:26-27`, R1): ported tests are re-seeded in the stage's block and the 42404f6 tests stay unchanged in the
frozen checkout as the record. A test that compares against recorded panel CSVs becomes "regenerate the record on the
frozen checkout at non-panel seeds, compare both engines".

## 7. The readout scripts and their non-panel inputs

Each runs on both engines on the same input; a difference is classified like a T divergence. "Model" means a
checkpoint read through `JRU_RUNS`.

| Script | What it reads | Proposed non-panel input |
|---|---|---|
| `failure_analysis.py` | replays model + C games, counterfactual greedy/lookahead, board ceiling (`:185-291`); patches `_subsample` (`:140-150`) | `--seed-offset 790201 --seeds 10`, `run07_s1` and `lookahead` (step-0 env); redirect `data_dir` |
| `board_matched.py` | model games on matched boards (`fa.replay`, `:44-120`) | 790201-790210, `run07_s1` vs `run10` |
| `run_endings.py` | model games, end phases (`:21-78`) | 790221-790240, `run07_s1` |
| `shop_log.py` | model games, shop actions (`:19-88`) | 790221-790240, `run07_s1` |
| `shop_analysis.py` | post-processes `shop_log` output; `JOKERS` for `joker_type` | the `shop_log` output above |
| `shop_sample_size.py` | C valuations repeated at several `N_HANDS` | 790241-790250, greedy driver |
| `diagnose_shop.py` | model games, `raw_state` per shop (`:67, 102`) | 790221-790240, `run07_s1` |
| `facedown_play.py` | `raw_state` per hand (`:42`) | 790251-790270, `run07_s1` (honest env) |
| `bounds_field_check.py` | `last_score_result.total` vs bounds (`:50, 64`) | 790251-790270; `last_score_result` -> `Game.last_score` (`rs:core/game.py:300`) |
| `nopeek_check.py` | `roll_counts`, `set_rng_mode` arms (`:29-80`) | 790271-790290 |
| `proto_discard_feature.py` | `Lookahead`, `best_play`, `evaluate_hand` (`:28-71`) | 790271-790290 |
| `diagnose_hand_play.py` | `prepare_state`, `Scorer`, `score_total`, `mismatch_reasons` (`:32-53`) | `--seed-offset 790291 --seeds 10`, `--player lookahead` and `run07_s1` |
| `menu_ceiling.py`, `gap_noise_check.py`, `slot_map_check.py` (inventory gap) | `prepare_state`, `ss`, `ScriptedPlayer` | 790291-790300 |
| `lookahead_shop_panel.py` | lookahead/greedy x A/C games (`:71-198`) | as T (790101-790130), 2 workers on the Mac |
| `export_tb_curves.py` | TensorBoard event files only, no engine | an existing `runs/*/tb` folder, read-only; byte-equal CSV on both venvs |
| `train_bc.py` | npz teacher/label files (`:86-445`); `shop_view`, `shop_head`, `slot_head`; `train_ppo_baseline.make_env` | regenerated teacher and label files from both engines: inputs equal array by array; one short BC epoch with a fixed torch seed, losses equal (CPU) |

## 8. Cost: scoring calls per shop visit and per lookahead decision

42404f6, frozen checkout, Linux core 4, `ss.play_seed` with `ScriptedHandModel` and plain `make_env()` (as
`lookahead_shop_panel.py:92`). Script: `stage3/cost/count_py.py` (counts `pure_score.Scorer` builds, `Scorer.total`
calls and `BoardSequence.play` previews, split by caller); outputs `stage3/cost/*.json`, summary `cost/summarize.py`.
On Rust, each `Scorer` build is one board build (`to_dict` 1.26 ms + `replace_state` 1.54 ms, `s2` decision 16; shop-origin
boards need `from_dict`, about 2.0 ms, `s0` (ix)) and each `total` is one `preview_play` (about 17 us, `s0` (ix)).

Measured on 42404f6 (counts are exact; Python seconds on one Linux core). The Rust column is an **estimate**, not a
measurement: builds x 2.0-2.8 ms plus previews x 17 us, with no JSON or Python overhead beyond that.

| Driver (seeds) | Games / shop visits | Per shop visit (42404f6) | Per hand decision (42404f6) | Rust estimate |
|---|---|---|---|---|
| greedy + C (790001-790004) | 4 / 30 (790002: 20 blinds, Ante 7) | 207 `Scorer` builds, 922 totals, 0.4 s; per decision median 64 builds, max 256 | 1 build, 212 totals, 0.07 s | 0.4-0.6 s per visit; about 6 ms per hand decision (1 build + 212 x 17 us) |
| lookahead + C (790011-790012) | 2 / 39 (790011: 23 blinds, Ante 8) | 272 builds, 1,193 totals, 0.5 s | **searched decisions (53 of 93): mean 3,717 builds (median 2,577, p90 7,910, max 16,206), mean 17,488 totals, mean 8.1 s (max 34 s)**; unsearched: 1 build | about 10.7 s per searched decision (3,717 x 2.8 ms + 17,488 x 17 us), about 290-300 s per game against 42404f6's 225 s |
| greedy + C2 (790031-790035) | 5 / 32 | 2,214 `BoardSequence` plays, 8,366 combo previews, 4.0 s | 1 build | about 32 s per visit (246 samples x 0.13 s, the Stage 0 (x) prototype rate, `s0` (ix)) |
| greedy + C3 (790021-790027) | 7 / 37 | 1,268-1,357 builds (C3's `DeckValuation` included), 5,534-8,727 totals, 2.5-4.4 s; per decision max 4,224 builds, 16.6 s | 1 build | 3-4 s per visit, plus the `UseConsumable` clone steps (not counted) |

First pass at 780001-780004 (greedy + C, 57 visits; output deleted, section 6): 232 builds and 1,316 totals per visit,
consistent with Stage 0 (ix)'s 247 hands and 1,082 previews per visit on 700201-700204.

Reading for batch sizing:
- **The lookahead is the cost.** One `Scorer` per `best_play` call (`baselines.py:59-66`) means one board build per node;
  198,000 builds in two games. On the current route that is about 290-300 s per lookahead + C game on Rust; T on 30 seeds
  is then about 2.4 h per engine on one process, about 1.2 h for both engines on 4 Mac processes (Mac speed not
  measured here). The score API's `debug_set_hand` clone route would cut the builds to about 0.02 ms each (section 10).
- Greedy + C: about 10-15 s per game on either engine; 30 seeds in minutes.
- C2: about 30 s per visit on Rust against 4 s on 42404f6 (the prototype's rate); the step 2.1 C2 data (100 visits) is
  about 1 h on one Mac process.
- C3: similar to 42404f6; the long decisions (4,224 builds) are Arcana-pack Tarot valuations.

## 9. Out of scope (Stages 4-8)

- Stage 4: `jackdaw_version()` in manifests, `data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`, the candidate
  `requirements.txt`, `reevaluate.jackdaw_commit()` in `train_ppo_baseline.py` and the record/`data_dir` paths
  (`s1` open item 4). Stage 3 readouts write only to explicit `--out` folders.
- Stage 5: every panel replay (random, greedy, greedy-discard, lookahead, greedy + C, lookahead + C on 100000-100299).
- Stage 6: `main`, `.balatro`, the four old `raw_state` tests (O28).
- Stage 7: any training (PPO, BC fine-tunes, label or teacher data at scale); Stage 3 runs `train_bc` only as a short
  parity check.
- Stage 8: Spectral v1's needs, the Aura upstream PR, the score-API upstream PR.
- The score-API wheel itself (branch `jackdaw-score-api`; section 10).

## 10. The score-API work: where Stage 3 would use it, and what Stage 3 must not assume

The score-API plan (`git show jackdaw-score-api:notes/decisions/rust_port/score_api/plan.md`) adds a bound roll mode on
`Rng` and three setters (`debug_set_blind_disabled`, `debug_clear_forced_selection`, `debug_set_hand`) to a locally built
wheel, chosen per `Scorer` by a capability check `hasattr(Game, "roll_bound")` (plan section 3), with the current route as
the fallback. Its plan section 2.3 puts **"Stage 3's shop boards (the pad route, candidate jokers)" out of scope; a
`set_area` primitive for them is "a later decision"**. Its amendment A1 (plan section 9) would add a Stage 2b "after
Stage 2 passes its council and before Stage 3 builds on `rust_score`".

Where Stage 3 would use it:
- the lookahead's per-node boards (swap route = `debug_set_hand`, legacy counter edit, Hook, Bell): every `best_play`
  call builds one `Scorer` (`baselines.py:59-66`), and section 8 shows that this is the largest Rust cost;
- greedy and greedy-discard hand decisions (one `Scorer` each), the readouts' `Scorer` uses;
- the honest-menu recipes driven in T and C (Stage 2 code).

What Stage 3 must not assume:
- no setter for shop-origin boards: shop C stage 1, `hand_pool`, `deck_value` and `BoardSequence` build on
  `Board`/`from_dict` (the `NOPEEK`/`SEQ` RNG and the pad route are outside the API);
- no fixed API names or semantics until the owner approves and the wheel passes its own gate; Stage 3 code must run and
  pass its gate on the plain 0.2.3 wheel (the capability check's fallback);
- no speed: sizing in section 8 uses the current route.

## 11. Smaller facts the build depends on

- `Valuation` stage 1 sets `set_rng_mode("independent", seed_base)` once per board (`ss:219`) and builds one `Scorer`
  per sample, so sample k gets `NOPEEK{seed_base + k}`; `hand_pool` sets the mode per sample (`hand_pool.py:39`). Both
  give the same seeds (`hand_pool.py:3-9`).
- `seed_base = (seed % 1_000_000) * 1000` with `seed = episode_seed * 100 + visit` (`ss:179, 479`); C3's
  `DeckValuation` reuses `base.seed_base` (`deck_value.py:144`) and its own `np.random.default_rng([seed, *affected])`
  draws (`:126`).
- `Valuation.__init__` clears `debuff` and turns face-down cards up on its pool copy (`ss:164-168`); the pad route does
  the same on the dicts (`stage0/board.py:shop_board`).
- `deck_value.apply_tarot` passes a copy of the **live** RNG to the Tarot handler (`deck_value.py:84`, `_copy(raw.get(
  "rng"))`); the valued Tarots that change the deck do not roll, so the board clone's RNG choice is to be confirmed by
  the O1 test rather than assumed.
- `ShopController._valuation` re-creates the `Valuation` when the visit or the pool size changes (`ss:476-486`), and
  after a Tarot pick (`ss:441-442`).
- `_pack_estimate` and `_decide_tarot` use `np.random.default_rng(episode_seed * 100 + visit)` (`ss:643, 664`): numpy
  draws, independent of the engine.
- `baselines.ScriptedPlayer.hand_action` reads `gs["discards_left"]` from `scoring_view`, which takes the live
  `current_round.discards_left` (`pure_score.py:139-142` in the frozen checkout), not the stale top-level key of `s2`'s
  discard-menu finding.
- `scripted_shop.ARMS` also has `E2` (`ss:76`), which the plan's inventory row does not list.
