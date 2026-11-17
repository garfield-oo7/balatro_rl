# Stage 3 (shop C, teachers, shop view, heads, C3, readouts): build plan, DRAFT for the advisor

9 Nov 2026, Opus 5.5 helper. Built on `stage3/facts.md` (cited as `facts` with its section, obligation O1-O29, or
table row). Binding sources:
- plan row 3 (`plan:67`), plan section 1 (inventory), section 3 (`_passives`, frozen context per caller, `BoardSequence`,
  RNG contract, compatibility layer and encoder), section 5 (A, T, C);
- the Stage 0-2 obligations (facts section 5);
- the owner rules: one-to-one, two allowed differences (named rule fixes with source line, reproducer and switched-off
  control; Aura's target), an unexplained mismatch blocks.

Nothing here is built. Questions are at the end, each marked **council** or **owner**, and **blocking** or
**refining**.

## Ground rules for every step

- **Venvs and machines.** Code in this worktree runs in `~/.cache/jdvenvs/py-rust023`; the 42404f6 side runs the frozen
  checkout (`pre-rust-port`, 38087c5) in `py-42404f6`, never edited. Regeneration scripts live under
  `notes/decisions/rust_port/stage3/` and import the frozen modules (as `stage0/ix/visits_py.py` does). Both venvs carry
  the same torch 2.14.1+cpu, numpy 2.5.4, sb3-contrib 2.9.0 and gymnasium 1.4.0 (checked this session), so BC and model
  inference can be compared bit for bit on one machine.
- **Seeds.** Stage 3 block 790001-799999 (facts section 6), with these sub-blocks; every data file passes a
  `check_seeds.py`-style test (record seeds, every snapshot's `rng.seed` and `run.seed`) with a negative control:

  | Sub-block | Use |
  |---|---|
  | 790001-790099 | facts cost counts (done: 790001-790035), probes |
  | 790101-790130 | T: greedy + C and lookahead + C (the same 30 seeds) |
  | 790201-790300 | readouts (facts section 7) |
  | 790301-791999 | shop-visit regeneration, arms C, D, C2, C2s, D2, E2, C3 (greedy driver), arm B (run07_s1) |
  | 792001-792999 | teacher decisions (`record_teacher` lookahead and greedy), label games (`record_shop_labels`) |
  | 793001-793999 | lookahead node records |
  | 794001-794999 | `BoardSequence` and C3 hand-built fixtures |
  | 795001-795999 | ported behaviour tests (the old tests' 1000xx / 2000xx seeds re-seeded here, facts section 6) |
- **Cores.** Linux: at most 1 core (`taskset -c <k>`, `OMP_NUM_THREADS=1`) while shop03 runs. Everything heavier goes to
  the Mac over `ssh mac`, at most 4 processes, venvs `~/jru/venvs`, worktree mirror `~/jru/wt`, rsync and commit file as
  in `mac_gate.sh`. Results come back under `notes/decisions/rust_port/stage3/mac_jobs/`. Five seeds per batch are
  cross-checked byte-identical against Linux.
- **Tests first.** Each step writes its failing tests (and a negative control that must fail), then the code, then the
  acceptance check. Ported tests are new `tests/test_rs_*.py` files, so `JRU_GATE=1` turns a skip into a failure
  (`tests/conftest.py`); the 42404f6 test files stay unchanged as the record (Stage 1 R1, `s1:26-27`).
- **Mismatch classes.** As Stage 2: a compat measure wrong (fix it); an admitted rule fix (Rust, 42404f6 and Lua lines,
  a transferred-state reproducer, the switched-off control); the Aura expansion; unexplained (blocks, owner question).
  The weak attribution form of `s2` decision 14 is not evidence for a new class (O27).
- **No `data/` writes, no panel, no training.** Readouts get an explicit `--out` under `/tmp/jru` or the Mac's
  `~/jru/tmpdata`; `reevaluate.jackdaw_commit()` is not called on the wheel (facts section 3 last row).

## Step 0. Preconditions (no code)

0.1 The council settles the blocking questions Q1-Q4 below (Q2, the Stage 2b order, changes when steps 4-8 run).
0.2 Run the Stage 2 gate at the current head on the Mac (`mac_gate.sh 4`): expected 442 passed + `check_convert` 7, 0
    failed, 0 errors, 0 skipped. This is the baseline.
0.3 Confirm O20 (the Acrobat/Dusk saved-play refusal) is closed by `s2` council round 1's fix and strike it from the open
    list in the Stage 3 report.

## Step 1. The snapshot adapter and the reimplemented helpers (facts sections 3-4)

Module: `scripts/rust_shop_state.py` (name to settle), with the card side as an extension of Stage 2's `rust_view.adapt` /
`RsCard` (`cost`, `sell_cost`, `base_cost`, `ability`, stickers) rather than a second card type: one adapter, one test surface. One read of `Game.to_dict()` per decision through `StateCache`,
giving the Stage 3 code a `raw`-shaped view: the keys of facts section 4 under their 42404f6 names, cards as dict views
with the attributes listed there (`cost`, `sell_cost`, `ability`, `edition`, `center_key`, `base`, `facing`, `debuff`,
stickers), and `sort_id` as the identity. `deck` keeps 42404f6's list order (`areas.deck`, bottom = index 0), because
`Lookahead.draw` indexes it with numpy draws (`baselines.py:118-122`). Helpers, each reimplemented from the data tables:
`blind_chips(key, ante, scaling, ante_scaling)`, `most_played(hands)` (42404f6's `HandType` order, strict `>`),
`level_up(hands, ht)`, `spendable_dollars`, `can_afford`, `round_interest` (42404f6's `calculate_round_earnings` interest part; `sim.pending_cashout` holds only the total), `booster_config(key)`,
`tarot_keys()`, `target_size(key)` (`get_consumable_target_spec`).

Tests first (`tests/test_rs_shop_state.py`):
- each helper equals 42404f6's function on every state of the step 2 data (and, for `blind_chips`, on every blind key x
  ante 1-8 x scaling 1-3 x ante_scaling of the stakes); `most_played` with ties and with nothing played; `level_up` on
  every hand type x levels 1-10; `tarot_keys()` equals `sorted(TAROTS)`; `booster_config` and `target_size` per key;
- the adapter's keys and card attributes equal the converter's export of the same 42404f6 state, key by key
  (`tests/parity/convert.py` field map);
- **identity:** a game where a joker is offered, bought, scaled in play and sold, then valued by `_pack_estimate`: the
  adapter's seen-joker dict carries the scaled fields, as 42404f6's live object does (facts section 4); control: a
  first-seen copy fails;
- `_pending` finds the bought card after the swap sale by `sort_id`.

Acceptance: all equal on the step 2 data; controls fail.

## Step 2. Test data (42404f6 side, non-panel)

Regeneration scripts in `stage3/regen/`, hooked into the frozen modules as facts section 6 lists, exporting each state
with `tests/parity/exporter.py` plus the answers:
- 2.1 **Shop visits**, greedy driver (depth), arms C, D, C2, C2s, D2, E2, C3; arm B with `run07_s1`; and a `run07_s1` + C
  set (the original policy checkpoint of the recorded shop-C data, `plan` section 5 A); per decision: state, mask,
  table, decision and rule, every `Valuation._eval` board (key, size, `best` per sample, dollars), every `_passives`
  call, every `BoardSequence.play` / `end_round` record (as `stage0/x/seq_py.py`), every `DeckValuation` call (affected
  set, draws, before/after `best`, value), `_event` rows. Targets: at least 200 visits for C, 100 for each stage-2 arm,
  100 for C3 with at least 50 Tarot valuations including Fortune Teller held (O1), Chariot or Tower with Steel or Stone
  Joker (O2-O3). Seeds 790301+.
- 2.2 **Lookahead nodes**: `ScriptedHandModel("lookahead")` with arm C; per searched decision every node of facts
  section 6 and its draws. Seeds 793001+. Size: about 17,500 scored combos per searched
  decision and about 460,000 per game (facts section 8), so 10 games give about 5M (combo, score) rows: store per node as
  id arrays and totals (npz), not JSON per combo.
- 2.3 **Teacher and label files**: `record_teacher.py --teacher lookahead` and `--teacher greedy` (TEACH prefix),
  `record_shop_labels.py` with `ft01_s1` as student at beta 1 and 0.5. Seeds 792001+.
- 2.4 **Hand-built fixtures** for what the walks miss: the O6/O8/O9 `BoardSequence` list, owner decision 3's failing
  board (Stone 18 / size 19) and its Steel analogue, Card Sharp / Supernova `played`-only board pairs (O7), Negative and
  debuffed candidates, a Crimson Heart state with Chaos (O13), Aura in shop and packs for the `shop_view` rows (O10).
  Seeds 794001+.

Acceptance: counts met; every record loads on Rust (`from_dict`) and re-exports; seed check passes with its control.

**Mac batch:** 2.1-2.3 (4 processes; the lookahead part is the long one, facts section 8).

## Step 3. `_passives` as production code (`plan` section 3)

Tests first (`tests/test_rs_shop_passives.py`): Stage 0 (iii)'s 1,816 cases rebuilt from step 2 states (150 jokers x
none/foil/holo/polychrome/negative, add and remove, debuffed candidates, a decayed Turtle Bean, Oops bought or sold with
another Oops held, an Eternal held joker, a crowded board, an `added_to_deck`-flagged candidate), plus every `_passives`
call recorded in 2.1; output `(hand_size, probabilities_normal)` equal to 42404f6's `(hand_size, probabilities["normal"])`;
`_size_of` on every sub-board; the live game unchanged (`score_guard`). Controls: without clearing `added_to_deck` the
flagged case fails; selling a second copy instead of in place fails on `sort_id`.

Build: `passives(live_snapshot, candidate, add)` on a throwaway (`phase = shop`, no pack, slots raised, dollars high,
`eternal` stripped on remove, sold in place) as `stage0/iii/passives_rs.py`, without its deep copy of the whole dict.

Acceptance: every case equal; Python's fallback mirrored for no card (`s0` (iii): it fired for none).

## Step 4. Shop-origin boards, `Valuation` stage 1 and `hand_pool` (pad route)

Tests first (`tests/test_rs_shop_valuation.py`, `tests/test_rs_hand_pool.py`):
- per recorded board: sampled-hand sizes, then `best` per sample, then the valuation numbers (`add_parts`, `add`,
  `remove`, `swap`, `crosses`, `planet`) bit-equal; every full-deck reader alone and combined (Stage 0 (iii) set); the
  `dollar_buffer` boards pass the switched-off gate;
- the cache-key pair differing only in `played` counts gives one cached board on both engines (O7);
- `hand_pool` with 1, 2 and 4 helpers equals the serial loop, per hand (O4). A Rust `Game` does not pickle, so the helpers
  receive the visit's base snapshot dict and build each pad-route board with `from_dict` themselves (42404f6 pickles `gs`
  and the card pool, `hand_pool.py:30-41, 82-105`); this fixes `ShopBoard`'s interface as dict in, scores out;
- the live game unchanged after every valuation (`score_guard`);
- independent-mode seeds: board k uses `NOPEEK{seed_base + k}` on both engines, checked call for call.

Build: a `ShopBoard` in `rust_score.py` (or a sibling module) from the pad route of `stage0/board.py:shop_board`,
built once per `(jokers, levels, size, probs)` key with the per-sample hand and pad edits on a copy of a base dict that
is built once per visit (the prototype's 5.4 ms per board was its whole-dict deep copy, `s0` (ix)). The `debug_add`
refill is an optional optimisation, only on the class `s0` (v) proved, with both routes run on every parity board
(Q6).

Acceptance: every recorded board and value bit-equal or a named class; 0 unexplained.

## Step 5. `BoardSequence` (`plan` section 3 items 1-8) and the stage-2 arms

Tests first (`tests/test_rs_board_sequence.py`): per hand the winner, score, RNG state on the keys Python's `SEQ`
generator drew, card and joker mutations; per round the payout and the round-end RNG; per sample mean and `dollars`
bit-equal; the Stage 0 (x) boards of rounds 1-3 and their four negative controls; routes F, D, C, H and L each with
its control; the O6/O8/O9 fixtures (Sixth Sense Glass six with the `glass` stream restore, Pareidolia + Midas,
Satellite, 8 Ball at full and free consumable slots, Cavendish extinction, DNA's copy, a Negative joker, Blueprint
copying Loyalty, Delayed Gratification, interest at the cap, To the Moon); a high early hand, random round-end jokers
and a following Bull or Bootstraps hand (`plan` section 5 coverage).

Build: promote `stage0/x/rust_board_sequence.py` into the port (`rust_score.BoardSequence`), every Rust round-transition
reset undone and listed with its source line (`plan` section 3 item 3). Then `Valuation._sequences` (arms C2, C2s, D2,
E2) on it.

Acceptance: every recorded sequence bit-equal or `dollar_buffer` (switched-off gate); any mismatch without a route
blocks (`plan` section 3, owner question).

**Mac batch:** the full 2.1 stage-2 arm data (about 30 s per C2 visit on the prototype, `s0` (ix)).

## Step 6. The controller, arms A-E2 and the shop driver

Tests first (`tests/test_rs_shop_decisions.py`): on every recorded decision state of 2.1, the decision index, rule and
`_pending` plan equal; `_event` rows equal; `restrict` (arm B) masks equal; `VisitStats` per visit equal (with the
seconds fields excluded); `play_seed` rows equal on 20 regenerated greedy + C games and 5 per other arm; the scripted
action is always legal; the resumable `run_job` checkpoint gives the same rows (port of
`test_scripted_shop.py:315-372`, re-seeded).

Build: the controller over the step 1 adapter; identity by `sort_id`; arm B's `restrict` with the reimplemented
`spendable_dollars`.

Acceptance: all equal; divergences only in named classes.

## Step 7. C3: `deck_value` and `deck_precheck`

Tests first (`tests/test_rs_deck_value.py`):
- after-Tarot dicts from `UseConsumable` on a board clone equal 42404f6's `use_consumable` + `_apply_consumable_result`
  per valued Tarot kind (Death copy fields, Strength rank wrap, Hanged Man destroy, suit changes, enhancements, seals);
  Fortune Teller's Tarot count and the consumables area restored (O1); the card id counter and the live game unchanged;
- `DeckValuation` values per recorded call (affected set, draws, before/after `best`, `p_hit`, value);
  `arcana_estimate` per recorded call;
- the routes: enhanced pads, then the joker-parameter route where pads are infeasible, per-board float check (O2);
- owner decision 3 (O3): the failing board (Stone 18 / size 19) gives the stand-in's Python value where its check passes,
  else the joker-parameter output (13433 there, never 14098), logged with a count; stand-in identity checks: Baseball
  Card, Blueprint/Brainstorm, joker-count readers, `center` readers, `sell_cost` (Swashbuckler, Temperance); the Steel
  analogue;
- `deck_precheck` pack contents by opening the pack on a clone, equal to `generate_pack_cards` on the same state.

Acceptance: equal or decision-3 cases (logged); 0 unexplained.

## Step 8. Hand players: greedy, greedy-discard, lookahead, menu-argmax

Tests first (`tests/test_rs_lookahead.py`, `tests/test_rs_baselines.py`):
- the plain evaluator's `scoring_cards` equals 42404f6's `evaluate_hand` on every played combo of the step 2 data and on
  Splash, Stone, Four Fingers, Shortcut and Smeared fixtures;
- per lookahead node (2.2): hand, local deck, `hands_left`, `need`, `depth`, every `best_play` (combo, score), the
  option list and values, the chosen action; the swap route per node in copy mode with the live RNG unadvanced (`plan`
  section 3 RNG contract); `last_options` equal;
- greedy and greedy-discard decisions equal on 30 games (re-seeded port of `test_baselines.py`); `baselines.py`'s CLI seeds
  the lookahead RNG once per worker chunk (`baselines.py:251`, `seed=seeds[0]`), not per game as
  `ScriptedHandModel.start` does (`lookahead_shop_panel.py:57-60`), so the port replays the same chunking;
- one `Scorer` per `best_play`, as 42404f6 (`baselines.py:59-66`).

Build: `baselines.py` and `diagnose_hand_play.prepare_state` on the adapter and `rust_score.Scorer(live, hand)`.

Acceptance: every node equal.

**Mac batch:** the node records of 2.2 (size from facts section 8).

## Step 9. Shop view, shop head, slot head (the compatibility encoder)

Tests first (`tests/test_rs_shop_view.py`, ports of `test_shop_view.py`, `test_shop_head.py`, `test_slot_head.py`):
`describe` rows bit-equal (all 62 columns, all 32 rows) on every shop and pack state of 2.1-2.3, including Standard,
Arcana, Celestial, Spectral and Buffoon packs, vouchers, Negative and stickered jokers, debt with Credit Card, and the
Aura states (O10: the rows and the head cap with the expansion, cited as the allowed difference); `encode_joker`,
`encode_consumable` (with `consumable_block_reason` = the UseConsumable mask gate), `encode_shop_item`,
`encode_playing_card` rebuilt to 42404f6's values field by field (`plan` section 3 compatibility encoder: a field that
differs only because of an admitted rule fix is exempt and cited; anything else is rebuilt or becomes a per-field owner
question); `center_key_id` already equal (facts section 3); `shop_head` and `slot_head` forward passes equal on the
same observations with fixed weights.

Acceptance: rows equal; any field that cannot be rebuilt goes to the owner per field.

## Step 10. Teachers, labels, the training-time shop

Tests first (`tests/test_rs_teacher_record.py`, `tests/test_rs_shop_labels.py`, `tests/test_rs_shop_in_loop.py`):
`record_teacher` npz arrays equal key by key (observations, `mask`, `label`, `acted`, `reward`, `phase`, `return_`,
`hands_left`, `discards_left`, `v_play`, `v_discard`) on the 2.3 games; `record_shop_labels` arrays and `c_value` equal;
`ScriptedShopWrapper` episodes equal serial and with `pool=2`; `train_bc` on the two engines' files: inputs equal array
by array, one short epoch with a fixed torch seed gives equal losses (Q9); the `needs_model` tests of
`test_wrapper_terminals.py` and the curve-exporter test ported (O11).

Acceptance: arrays equal; BC losses equal.

## Step 11. Readouts and the inventory-gap scripts

For each script of facts section 7: run both engines on the listed input with the same CLI (output under `/tmp/jru`),
compare outputs row by row (CSV or text), classify each difference. `failure_analysis` and the others that call
`reevaluate.data_dir()` / `jackdaw_commit()` get an explicit `--out`; their checks against recorded panel rows
(`runs.csv`) become checks against the frozen checkout's regenerated rows on the same non-panel seeds. `nopeek_check`
needs `roll_counts` on Rust (O19): count stream advances per key on each stepped clone. The four inventory-gap scripts
(Q1) are ported the same way; the other eight get an import check in `py-rust023`.

Acceptance: every readout equal or classified.

**Mac batch:** `failure_analysis` and `lookahead_shop_panel` on their inputs.

## Step 12. T: greedy + C and lookahead + C on 790101-790130

Extend the Stage 1 replay harness (`matched_diff`, allowlist, tape-aware exporter) with the shop and player outputs per
step: valuation vectors, events, rules, `last_options`. Housekeeping in the same harness: label overlapping divergences
(O12), pin `in_stretch_new` 21 / 22 / 23 under `JRU_P1_STRICT=1` (O14), delete the dead `known_timing` A/I windows
keeping the 710071 t=22 G182 case (O18), pass `next_action` on every transfer-then-play (O15). Expect G15 (Chaos under
Crimson Heart) at Ante 8 with its reproducer (O13); classify every first divergence; report the divergence-depth
distribution per player (`plan` section 5 T).

Acceptance: 0 unclassified first divergences.

**Mac batch:** both players x 30 seeds x both engines (cost in facts section 8; lookahead + C is the long one).

## Step 13. Remaining obligations and the old tests

O21 (`record_from_fields` docstring and the pinned count), O23 (G36 incidence in 42404f6's existing panel dead-end
logs, logs only), O24 (`conftest.py` header line), O26 (a firing saved-Sixth-Sense regression), O17 (raising names for
every Stage 3 import), O25 (only if T reaches hand size 0). Port every behaviour test of the 26 old Stage 3 test files
as `test_rs_*.py`, re-seeded in 795001+ (facts section 6); list each old test with its port or the reason it is not
ported (for example, a test of panel rows becomes a regenerated non-panel comparison).

## Step 14. Speed table (not a gate), report, council

Per visit and per decision on both machines: greedy + C, lookahead + C, C2, C3, against 42404f6 (facts section 8 is the
42404f6 side). Report `stage3.md` in the Stage 2 format (decisions, rule fixes proposed, obligations landed, open
items); gate run with `JRU_GATE=1 JRU_P1_STRICT=1` on Linux (1 core) and the Mac, 0 failed, 0 errors, 0 skipped; one
reviewer, GPT-6.1-Sol (amendment A7).

## Open questions

**Q1 (council, blocking): the inventory gap.** Four scripts that read `raw_state` or import Stage 3 modules are in no
plan inventory row: `record_teacher.py` (the teacher recorder), `menu_ceiling.py`, `gap_noise_check.py`,
`slot_map_check.py`; eight more need only an import check (facts section 1). The plan says "nothing is dropped".
Options: (A) port the four in Stage 3 under the readouts row and import-check the eight; (B) record them as retired.
Recommend (A): `record_teacher.py` makes the teacher data of the retrain chain (owner decision 1, `s0`), so the
"teachers" in the stage row need it.

**Q2 (council, then owner if it changes the stage order; blocking for steps 4-8): Stage 2b first or not.** The
score-API amendment A1 would put an optimisation step "after Stage 2 passes its council and before Stage 3 builds on
`rust_score`" (facts section 10), but it is not yet approved or built. Options: (A) build Stage 3 on the current route
now; the Stage 2b gate later re-checks Stage 3's recorded A and T outputs as well; (B) wait for Stage 2b. Recommend (A):
the shop boards are outside the API anyway, the capability check keeps the old route, and the recorded Stage 3 outputs
give Stage 2b a larger gate. Cost of (A): the lookahead and T batches run at the current route's speed (facts
section 8).

**Q3 (council, blocking): the input type.** Options: (A) one snapshot adapter per decision (`to_dict` through
`StateCache`, cards as dicts keyed by `sort_id`), keeping the Stage 3 code close to 42404f6's line by line; (B) rewrite
the Stage 3 code over `CardView`s and `Game` views. Recommend (A): one decode per decision, the code diff stays small and
reviewable, and the converter's field map already names every key (facts section 4). Identity moves to `sort_id` with
the `_seen` refresh test (step 1).

**Q4 (council, blocking): ported tests and recorded panel rows.** The old Stage 3 tests play panel and pilot seeds and
`test_recipe_readouts.py` compares against recorded panel rows (facts section 6). Recommend: Stage 1's R1 rule (ported
tests re-seeded in 795001+, old tests kept as the record); a test against recorded panel rows becomes a comparison
against the frozen checkout's regeneration on non-panel seeds.

**Q5 (council, refining): the `E2` arm.** `ss:76` has an arm `E2` (stage 2 with the late reserve) that the plan's
inventory row omits. Recommend: port and gate it with the other stage-2 arms (same code path, one more schedule).

**Q6 (council, refining): the `debug_add` refill.** Optional per plan section 3. Recommend: do not build it in Stage 3;
shop C stage 1 is about 0.4-0.6 s per visit in 42404f6 and the pad route is fast enough for the gate batches on the Mac;
leave it to the optimisation amendment.

**Q7 (council, refining): T pass rule for lookahead + C.** The lookahead scores in copy mode with the live RNG, so a
named rule fix that changes a stream (G22, Sixth Sense Glass) can change a node score and the choice before the game
state differs. Recommend: classify such a first divergence by the rule fix whose stream it reads, with the node record
as evidence and the switched-off control on that node.

**Q8 (council, refining): `train_bc` parity scope.** Recommend: inputs equal array by array, plus one short epoch with
a fixed torch seed on the same machine giving equal losses; no longer training (Stage 7).

**Q9 (council, refining): G36 second half.** Settle whether Rust's exclusion of `PlanetPack` at hand size 0 matches
Lua (Lua excludes only Tarot and Spectral packs) only if T reaches the state; otherwise it stays open for Stage 5 (O25).

No owner question is open from these documents. Owner questions arise only from unexplained mismatches at the gate, from a
compatibility-encoder field that cannot be rebuilt (step 9), or if Q2's answer changes the stage order.
