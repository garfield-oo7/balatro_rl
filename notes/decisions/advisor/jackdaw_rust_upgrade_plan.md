# Advisor plan v4: the move from jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3

**v4, 9 Nov 2026, about 02:00 SGT**, by the same fresh Claude Fable advisor (Fable 5.1) after council round 3
(`advisor/council_r3_sol.md`: OBJECT, 2 blocking points; `advisor/council_r3_opus.md`: AGREE WITH CHANGES, 6
non-blocking edits; the reviewers agree on content, Opus withdrawing its round-2 encoder class (ii), which is Sol's point
1). v4 applies exactly those eight edits as the coordinator ruled, with no other design change; the responses are in
section 15. v1 is commit `1e35014`, v2 `6ed4082`, v3 `e822d3e`. The v3 text below is kept where unchanged.

**v3, 9 Nov 2026, about 01:00-01:40 SGT**, after council round 2
(`advisor/council_r2_sol.md`: OBJECT, 5 objections; `advisor/council_r2_opus.md`: AGREE WITH CHANGES, 6 changes) and the
coordinator's rulings for v3. Round 3 is the last council round; what both
reviewers still object to after it goes to the owner. Responses: section 13 (round 1), section 14 (round 2 and the
round-1 items marked PARTLY). Inputs as v2 plus the two round-2 notes and three short source reads (42404f6's
`_subsample` and `reset` seeding at `gymnasium_wrapper.py:72-78, 238, 254`; `scripted_shop._passives` and `_size_of`
at `:124-136, 296-316`; the lookahead's and the discard menu's scoring-view use at `baselines.py:124-169, 198, 229` and
`discard_menu.py:84-111`). No new probes this round; nothing written but this file.

**Rules in force (owner, 8 Nov; coordinator rulings 9 Nov).** The port is **one-to-one**: every existing behaviour,
script, CLI and test has a Rust equivalent that gives the same answer on the same state, proven by parity checks. Exactly
two kinds of difference are allowed: **a named Rust game-rule fix, with its upstream source line and a reproducer**, and
**the Aura target improvement**. Nothing else is a "listed difference": not upstream's env code (sampler, encoder
formulas), not a project-side approximation, not a residual "with its size". **A stage gate with any unexplained
mismatch blocks**, and the mismatch becomes one specific owner question (the case, its count on the parity inputs, its
reproducer, the options); until the owner answers, the stage does not pass. Every stage is reviewed in parallel by
GPT-6.1-Sol and Claude Opus 5.5, passes only when both agree, at most three rounds, then the owner; council agreement is
the owner's approval for process steps; experiments keep their own pre-registration. `main` switches to Rust only after
the full port has passed. shop03 runs on 42404f6 meanwhile (approved).

## Decision needed (owner)

1. **Retrain scope on Rust** (all recipe code is ported either way). (A) rebuild every historical trained recipe,
   about 80-120 box-hours; (B) rebuild the shortest chain to today's recipe first (run07 from scratch, teacher data,
   gapw01's clone, ft01's fine-tune, shop01b's head, shop02, shop03), about 30-40 box-hours, the rest as a dated backlog.
   **Recommend (B) first, backlog kept and dated.**
2. **New upstream filings beyond the already-authorised Aura PR.** Candidates: an issue or PR for `preview_play` RNG
   modes (only needed if Stage 0 finds a bounds case no snapshot edit can express; section 3); later, a `set_area` setup
   op and runtime `GymEnv` table options. File now / later / not. **Recommend: none now; each later with its measurement
   and its own authorisation.**

### Reasons

1. No network transfers (per-index logits, table version 2, different deals after the first divergence). (B) gives the
   trained-from-scratch reference and today's recipe with one pre-registration per step; "every baseline" is then the
   scripted players exactly, (B)'s recipes, and a dated backlog, not a redefinition. Section 6.
2. Exact bounds and exact independent RNG are reachable through snapshot edits for every case verified so far; the one
   open case (Lucky cards' fixed odds under Oops, section 3) is a Stage 0 result, and if it has no snapshot route the
   remedy is an RNG-mode binding, which is exactly what decision 2 would authorise. Section 11.

## 0. What is settled and what changed since v2

Settled: full scope, no cuts; version names `data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`; shop03 continues; Aura
selectable; council process (three rounds); two owner questions.

Changed in v4 (the eight round-3 edits, section 15): the encoder has no "wrong feature value" class (an encoder-only
correction on the same game state is rebuilt to 42404f6's value or asked of the owner per field); bounds parity holds for
**every field** `Scorer.bounds` returns, whether or not a current caller reads it; Bull's and Bootstraps's `dollar_buffer`
is pre-named as a 0.2.0 rule-fix candidate with the gate for boards it changes, and the Lucky low-bound case under Bull or
Bootstraps at three Oops! All 6s is a predicted owner question; the RNG contract covers the scripted players' single frozen
live-RNG copy and `nopeek_check`'s process-wide `NOPEEK` counter; `BoardSequence` resets the Idol, Mail-In, Ancient and
Castle targets before every hand, carries over an explicit allowlist and compares RNG only on the streams Python drew;
`_passives` strips Eternal on the throwaway and sells a held joker in place; `CompatGymEnv` copies `_card_actions`,
`_cached_card_actions` and the numpy `_subsample` with `_enumerate_actions`, the seams patch the copy, and Stage 1 compares
consumable target info.

Changed in v3 (coordinator rulings on the round-2 objections):
- **The allowed-difference list is two items** (section 1). v2's "listed difference 2" (table version 2 and the
  xoshiro sampler) and "listed difference 4" (upstream encoder values) are gone. The table's subsampler is **reproduced**
  from 42404f6 (numpy `Generator.choice`, sorted, `default_rng()` at construction, `default_rng(seed)` at a seeded
  reset); the encoder passes only a field whose game state differs because of an admitted rule fix, and every other
  differing field is **rebuilt project-side** to 42404f6's value (v4). Types 21/22 removal, the cap and refusal settings are
  **compatibility measures** that preserve Python's behaviour, each proven, not differences.
- **No residual passes a gate.** The Lucky-bounds, tally and `BoardSequence` clauses of v2 are replaced by: exact route
  or the gate blocks and the owner gets a specific question (sections 3, 5).
- **The lookahead and the discard menu keep one frozen scoring view per decision**, as Python did; only the search state
  (hand, local deck, hands left, need, depth) changes per node. The board reproduces the frozen view's fields at every
  node (section 3, policy table; Stage 0 proof).
- **`_passives` is exactly Python's**: two outputs (hand size, probabilities) on add; hand size only on remove; no slots,
  discards or hands; computed by the engine on the **actual candidate dict**, not a fresh default joker (section 3).
- **`BoardSequence` has a full specification** (persistent `SEQ` RNG, best combo on clones, card state by `sort_id`,
  money reset to Python's running total, blind chips out of reach until the last play, round-end neutralisations, per-
  sample results and money bit-equal) (section 3).
- **`CompatGymEnv` overrides `_enumerate_actions` in full** (types 21/22 skipped, Aura expanded before both budgets, the
  numpy subsampler), tested entry for entry against 42404f6 (section 4).
- **Matador** joins the boss coverage with The Tooth, Hook, Psychic, Eye and Mouth (sections 3, 5).

Evidence base unchanged from v2 (all verified by probes recorded in v1/v2 or by the council): exact bounds by board edit
(13 / 318 / 78 on VERR1A); `NOPEEK` boards roll Python's values (5, 12); same opening on both engines (8 of 8 first-deal
cards); `debug_add` does not carry `perma_bonus` (215 vs 15) and polls `edi{ante}`; `from_dict` loads any phase
(2.5 ms); Python's `score_hand` scores 0 under The Psychic (short hand), The Eye (repeat) and The Mouth (other hand) and
Rust's live preview does too (Opus r2: OPUSR2A-E); Cerulean Bell: Python 16, Rust refuses until `forced_selection` is
cleared, then 16; Acrobat follows `current_round.hands_left` edits; `_passives` changes its outputs for exactly six
jokers on a default dict (Juggler, Merry Andy, Oops, Stuntman, Troubadour, Turtle Bean; Opus r2 probe over all 150).

## 1. Scope: everything moves; the two allowed differences; the compatibility measures

**Inventory.** Every module gets a Rust equivalent, a parity gate and a review row; nothing is dropped. "Gate" names the
parity part (section 5).

| Module (lines) | Rust route | Gate |
|---|---|---|
| `balatro_wrappers.py` (308) | composition adapter on jackdaw's Python-table path; `CompatGymEnv` (full `_enumerate_actions` override, numpy subsampler, 21/22 skipped, Aura expanded); `max_free_moves=None`, `on_refusal="raise"`; `_MASK_TABLE` rebound; one state read per step; `game_state().won`/`.done` | A (tables entry for entry, masks, rewards, terminals), T |
| `pure_score.py` (355) -> `rust_score.py` | `Board` (`from_dict`-built; `NOPEEK` or `SEQ` seeded, or live RNG in copy mode), `Scorer` (per-hand board; proven refill as an optimisation), `bounds` by board edit, `BoardSequence` (section 3), `score_guard` by `state_hash` | A (per-combo totals, bounds, dollars bit-equal) |
| `hand_features.py` (326) both passes, `honest_view.py` (160), `discard_menu.py` (113) | legacy pass = copy mode, `hands_left + 1`, Tooth pre-charged; honest pass = live engine state; face-down cards by a visible-only board whose derived fields are scattered back to the original rows; one frozen scoring view per decision | A (every key, shape, dtype, value), T |
| `shop_view.py` (162), `shop_head.py` (183), `slot_head.py` (126) | rows from `Game` views + `center_key_id`; the encoder sub-rows rebuilt to 42404f6's values (compatibility encoder, section 3) | A (rows bit-equal), T |
| `scripted_shop.py` (1,204) arms A, B, C, D, C2, C2s, D2, C3; `hand_pool.py` (112); `record_shop_labels.py` (175); `shop_in_loop.py` (128) | `Valuation` stages 1 and 2 over `Board`; `_passives` by engine step on the actual candidate dict; `spendable_dollars`, `can_afford` reimplemented from the data tables | A (per-candidate `best` arrays, valuation vectors, decisions, events bit-equal), T |
| `deck_value.py` (221), `deck_precheck.py` (297) (C3) | Tarot effects by `UseConsumable` on a board clone holding the actual Tarot dict; pack contents by opening the pack on a clone | A |
| `baselines.py` (313), `train_bc.py` (445), `lookahead_shop_panel.py` (265), `diagnose_hand_play.py` (208) | lookahead over `Scorer` with one frozen view per decision; `evaluate_hand(played).scoring_cards` reimplemented over `CardView`s (the plain evaluator), not `Game.scoring_cards` | A (intermediate scores, options, sampled hands, labels bit-equal), T |
| `train_ppo_baseline.py` (407), `evaluate.py` (135), `reevaluate.py` (243), `sim_smoke.py` | env factory; versioned paths and manifests (section 8) | suite, T |
| `failure_analysis.py` (482), `board_matched.py` (248), `run_endings.py`, `shop_log.py`, `shop_analysis.py`, `shop_sample_size.py`, `diagnose_shop.py`, `facedown_play.py`, `bounds_field_check.py`, `nopeek_check.py`, `proto_discard_feature.py` (187), `export_tb_curves.py` | same CLIs; each run on both engines on the same non-panel input and compared | A |
| `build_results_page.py` (742) | new engine-move card (section 7) | page from fixture CSVs |
| tests: 40 files (25 import jackdaw, 6 `jackdaw.engine`, 18 `raw_state`; 3,138 lines) | every behaviour test ported; 42404f6 fixtures kept as the record; 0.2.3 fixtures recorded on purpose | suite green in `py-rust023` |

**The two allowed differences.**
1. **Named Rust game-rule fixes** (0.2.0's engine corrections; facts section 3; `notes/upstream/jackdaw_spectral_fixes.md`
   M1-M5 among them), each admitted **individually** at the state where parity shows it, with the upstream source line
   and a minimal reproducer on a transferred state. "It differs and upstream changed something" is not enough.
   **Pre-named candidate (Opus r3-1): Bull and Bootstraps count `dollar_buffer`.** Rust reads `dollars + dollar_buffer`,
   "money held plus money earned earlier in the hand being scored" (`crates/jackdaw-core/src/joker/batch_b.rs:72-75,
   165-169`; the buffer is fed at `joker/api.rs:155-158` and `card.rs:1046`); 42404f6's Bootstraps reads the frozen
   `ctx.game.money` (`jackdaw/engine/jokers.py:1078-1081, 1187-1196`), so money earned during the hand (a Gold seal's +3,
   a Lucky card's +20, Business Card, Reserved Parking, Rough Gem) never reached it. The facts already list Bull and
   Bootstraps among 0.2.0's fixes. Stage 0 reproducer: Bull with a Gold-seal card, scored on both engines. **The gate on a
   board an admitted rule fix changes:** Python's value is reproduced with the fixed effect switched off (here: the same
   board re-scored without the in-hand dollar sources), and the totals must be bit-equal; then Rust's own bounds must
   contain Rust's real plays (part C) and equal the extreme board edits. The same pattern applies to every admitted fix.
2. **Aura gets a choosable target** (owner): one `UseConsumable(entity, card)` / `PickPackCard(entity, card)` per
   editionless hand card, in hand play and in Arcana and Spectral packs; the mask allows editionless targets only; no extra
   default untargeted action. Vanilla 1.0.1o: `c_aura` config `{}` (game.lua:575), `can_use` needs exactly one highlighted
   editionless card (card.lua Aura branch, about line 1512). Executable on 0.2.3 (`to_engine` passes `card_target`
   through, `action.rs:310-313`; `can_use`, `consumables.rs:241-249`; Opus r2). Its only side effect on the table is the
   expansion itself: in a state holding an Aura, the one Aura entry becomes n entries and later indices shift by n - 1;
   in every other state the table is 42404f6's entry for entry (gate in section 4).

**Compatibility measures** (project code that keeps Python's behaviour on the Rust engine; each proven, none a
difference): types 21/22 (`RerollBoss`, `BuyAndUse`) skipped before enumeration (Python had no such actions; test: never
legal, and the table equals 42404f6's entry for entry); idle types 15-20 enumerated with 42404f6's legality (the Rust
mask allows joker swaps at more decision points; the compat enumeration keeps Python's entries, gate: entry-for-entry
equality on transferred states); `max_free_moves=None` (Python had no cap) and `on_refusal="raise"` (42404f6 raised on a
refused action; our wrapper's dead-end handling is unchanged), with a reachability test rather than an unreachability
claim; the numpy subsampler; the compatibility encoder; the scoring compatibility layer (section 3).

## 2. Stages, gates and the council process

**Council process.** Each stage ends with a report under `notes/decisions/rust_port/<stage>.md` (built, parity tables,
tests, open items, and which measurements are prototypes rather than passed gates). Sol and Opus review in parallel into
`notes/decisions/advisor/rust_port/<stage>_<reviewer>.md`; pass needs both; three rounds; then the owner. Any unexplained
mismatch at a gate is written up as an owner question at that gate. Decision log: `jackdaw_rust_upgrade_campaign.tsv`.

**Isolation.** `.balatro` and `main` stay on 42404f6 until Stage 6. The port lives in this worktree against
`~/.cache/jdvenvs/py-rust023`; the Python side of parity runs in `~/.cache/jdvenvs/py-42404f6` from a frozen checkout
(tag `pre-rust-port` on `main`'s head, its own worktree). Candidate `requirements.txt` on the branch (Stage 4);
activation on `main` only at Stage 6. Checkpoints keep their original engine provenance (e66de78, ca0c061, 42404f6),
never a blanket label.

| # | Stage | Builds | Gate (all required; any unexplained mismatch blocks and becomes an owner question) | Box | Agent time |
|---|---|---|---|---|---|
| 0 | **Spike and freeze** (prototypes, labelled as such) | (i) exact bounds by board edit vs `Scorer.bounds` combo by combo on 200 transferred non-panel states: Misprint, Bloodstone, Space Joker, Lucky cards; certain effects (`normal >= odds`): Bloodstone certain at one Oops, Lucky mult certain and money uncertain (`normal` 8), both certain (16), mixed certain and uncertain jokers and cards on one board; totals **and** `dollars`; (ii) `NOPEEK` boards: several rolls on one stream, `lucky_mult`, `lucky_money`, `bloodstone`, `space`, hand-play and shop-origin boards, against Python's `PseudoRandom` sequences; the provenance test that no live stream value was copied; the source audit of every scoring-path `pseudorandom` key; (iii) shop-origin boards (`from_dict`; phase, blind, counters, candidate jokers and cards as dicts, sort ids), Hiker bonuses, debuffed cards, scaling and editioned jokers, Planet levels; `_passives` by engine step on the actual dict for all 150 jokers, add and remove, editions and a decayed Turtle Bean, vs `py-42404f6`'s `_passives`; (iv) the frozen-context tally routes (swap, pad; section 3) per full-deck reader (Blue, Steel, Stone, Erosion, Driver's License, every other reader the audit finds) **and per combination of readers on one board**, on every sampled-hand caller (shop C stage 1, `hand_pool`, lookahead multi-node, discard menu, `BoardSequence`, `deck_value`), plus the check that `from_dict` recomputes the derived `tally` before the first preview; (v) the `debug_add` refill: on which board classes it equals the per-hand board bit for bit; (vi) `CompatGymEnv` tables vs 42404f6 entry for entry on transferred states incl. oversized tables and forced selection; (vii) divergence depth: greedy and greedy-discard on 30 non-panel seeds in both engines; (viii) `won` at an Ante 8 loss (verified); (ix) board and state counts and costs on 20 regenerated non-panel shop visits; (x) `BoardSequence` on 10 regenerated stage-2 boards (section 3 items) | one table "case x route: exact yes/no, cost"; every case exact by some route, or an owner question; both reviewers pass | 2 cores, 1-2 days | 3-4 days |
| 1 | **Env layer** | `balatro_wrappers.py`, `evaluate.py`, `sim_smoke.py`: the adapter, `CompatGymEnv`, per-step state cache, `_MASK_TABLE`, `game_state().won`, versioned run paths | tests: masks (idle never legal; Bell keeps the 99 of 218 with the forced card; no all-false mask; 21/22 never legal; invalid masks never fall back to a suppressed action); tables (entry for entry vs 42404f6 on transferred states and tapes at 500 and 640 slots, budgets 200 and 218, oversized hands and tables, forced selection, states with an Aura with only the expansion differing); rewards and terminals (blind, ante, win at the Ante 8 boss, **loss at the Ante 8 boss is not a win**, truncation, dead end, `max_agent_steps`, scripted steps, action counts); cap and refusal reachability with a fixed tape; cache invalidation on reset and scripted steps, at most one `Game.hand` read per step; Aura (capacity, pack and held use, no editionless target masked, editioned first card, each target executes and the hand matches vanilla's rule; `shop_view` row and head cap with the expansion); T of the plain env with a fixed action tape on 30 non-panel seeds; speed table of the plain env only | 1-2 cores | 1 week |
| 2 | **Scoring stack** | `rust_score.py`, both `hand_features` passes, `honest_view.py`, `discard_menu.py`, the converter and exporter (section 5) | A on the regenerated golden walks (2,357 + 2,353 states, non-panel seeds): per-combo totals, bounds and dollars, `mismatch_reasons`, menus, hand summary, `menu_hidden`, hidden rows and counts bit-equal; discard-menu fixtures with Blue, Steel/Stone, Driver's License, Acrobat/Dusk and enhanced draws comparing intermediate scores; converter round-trip and field audit; hand-built fixtures for rare cases; C in play on 300 non-panel games; honest-menu speed table | 2 cores | 1-2 weeks |
| 3 | **Shop C (all arms), teachers, shop view, heads, C3, readouts** | the rest of the inventory | A on regenerated shop visits and teacher decisions: per-candidate `best` arrays, valuation vectors, `_passives` outputs and sampled-hand sizes, decisions, events, labels, BC inputs, `shop_actions` rows, `BoardSequence` per-hand winners, RNG state, mutations, payouts and next-round inputs, lookahead multi-node intermediate scores and options, all bit-equal; T for greedy + C and lookahead + C on 30 non-panel seeds; every readout script compared on the same non-panel input | 2 cores | 2 weeks |
| 4 | **Tooling, fixtures, candidate install** | `jackdaw_version()`, `data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`, provenance rules, manifests, the page's card, candidate `requirements.txt` with hashed wheel URLs, scratch installs on both machines | suite green in `py-rust023`; old suite green in the frozen checkout; provenance verified on both machines; the wrong-hash install refused with uv and pip on both; smoke and a representative parity subset on the MacBook | 1 core | 3-5 days |
| 5 | **Scripted baselines replayed** (after shop03 closes) | random (fixed tape on the compat table), greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the 300 panel seeds; the step-0 panel | rows in `data/jackdaw_0.2.3/`; paired-by-seed table with divergence depth; win-rate and blinds intervals; both reviewers | 6 workers, 2-4 h (forecast) | 1 day |
| 6 | **Activation: pin switch and merge** (the move's "done") | `requirements.txt` on `main`, `.balatro` rebuilt on both machines, rebase, fast-forward, entry, README, page | Stages 0-5 passed by both reviewers with no open owner question; suite green in `.balatro` on 0.2.3 on both machines; provenance check; the owner has the URLs | - | 1 day |
| 7 | **Retrain** (decision 1; first Rust campaigns on `main`) | each recipe its own pre-registration | rows; both reviewers per close-out | 6 workers; 30-40 h (B) or 80-120 h (A), forecasts | weeks |
| 8 | **Follow-on** | Spectral v1's env needs; the Aura upstream PR; decision 2 items | own authorisations | - | - |

Stages 0-4 overlap with shop03 (at most 2 cores, no panel, no `data/` writes). Stage 5 waits for shop03's close. "Done" =
Stage 6. Stage 0 results are prototypes; a later stage's gate is passed only by that stage's own tests.

## 3. The hypothetical-state route: exact routes only

**Board (`rust_score.Board`).** From the live `Game`: `to_dict()` (1.35 ms), edit, `Game.from_dict` (2.5 ms; any phase;
`replace_state` only when the phase is unchanged, 1.5 ms). Edits, per the caller's policy (table below):
`phase = "selecting_hand"`; `blind` as the caller's view builds it (shop C: `bl_small` at the ante with `Blind.create`'s
chips; honest and legacy views: the live blind with `disabled = True` for **The Hook only** and `forced_selection` cleared
for Cerulean Bell; Psychic, Eye and Mouth stay live because `score_hand` applied their debuff too); `current_round`
counters as the view sets them (shop C: `hands_left = hands` since the preview lowers it by one, `discards_left =
discards`, `hands_played = 0`, `chips = 0`; honest view: live values; legacy view and the lookahead: `hands_left + 1`);
`areas.jokers` as the candidate set, **copied as dicts** (full `ability`, edition, stickers, new unique `sort_id`s,
`next_sort_id` raised); `game.hand_size` and `game.probabilities_normal` as the caller's `_view` passes them (from
`_passives`, below); `areas.hand` = the sampled cards **as dicts copied from the pool's own entries** (so `perma_bonus`,
`base` history, seals, editions and enhancements carry); `areas.deck` and `areas.discard` per the frozen-context policy;
RNG per the mode. Scores by `preview_play(combo)` on a `clone()`: `total`, `chips`, `mult`, `hand_type`, `dollars`.

**RNG contract.** *Copy mode* (the module default, `pure_score.py:72`): a clone of the live game carries the live RNG, so
a preview rolls what the real play will roll, exactly Python's copy of `gs["rng"]`; it keeps its historical future-roll
information on purpose. Its consumers: the legacy pass; `nopeek_check`'s first arm; and **the scripted players and
readouts: greedy, greedy-discard, lookahead (every node), menu-argmax, `failure_analysis` and `diagnose_hand_play`**, whose
`best_play` builds `Scorer(gs, hand)` (`baselines.py:61`) on `prepare_state(raw)` and whose `_freeze` pickles `gs["rng"]`
(`pure_score.py:181-184`), so every node and every combo is scored from **the same, never-advanced copy of the live
RNG**; the board carries the live RNG, unadvanced, for every node and every combo. *Independent mode* (`nopeek_check`'s
second arm; shop C stage 1, `hand_pool`, `deck_value`, the discard menu): a **process-wide counter** with Python's
consumption points, one `NOPEEK<n>` per `Scorer` build, per `pure_score` call and per `best_low` call (`pure_score.py:184`;
`discard_menu.py:66-67` consumes one only to keep the sequence aligned); `set_rng_mode(mode, base)` restarts it at `base`
(`nopeek_check.py:75` passes no base, so its seeds start at 0); `seed_base + k` is the special case shop C stage 1,
`hand_pool` and `deck_value` get from it. Each independent board has `run.seed = rng.seed = "NOPEEK<n>"`, `hashed_seed =
pseudohash(seed)` (the hash copied from 42404f6's `rng.py:269-290`), `streams = {}`; every candidate board of hand k shares
the seed (as `set_rng_mode("independent", seed_base)` restarts the sequence per candidate); pool helpers get the serial
path's seeds. **Stage 2 test:** a `nopeek_check`-style run on non-panel seeds whose `NOPEEK` seed sequence matches
Python's **call for call**. *Sequence mode* (`BoardSequence`): `SEQ{seed_base+k}`, carried across the whole sequence (below).
Tests: hold the visible state and the hypothetical seed fixed and vary only the live RNG state and the run seed:
independent and sequence predictions unchanged, copy predictions follow the live RNG; **provenance**: the seeded board's
`rng` section is built from the seed alone (no field copied from the live snapshot), checked by construction and by a
test that mutates every live stream value before the build and sees no change; the Stage 0 audit lists every scoring-path
`pseudorandom` key in `jackdaw-core` and Python's `SCORE_ROLL_KEYS`.

**Bounds (`Scorer.bounds`).** Two boards per hand on boards with a chance effect: *high* = `probabilities_normal = 1e9`,
range fields `min = max`; *low* = `probabilities_normal = 1e-9`, range fields `max = min`, and each chance joker whose
effect is **certain** at the live odds keeps firing by setting its own `odds` to a tiny value. **Parity holds for every
field `Scorer.bounds` returns** (two `ScoreResult`s, `pure_score.py:240-247`: total, chips, mult, hand type, dollars
earned and the rest), whether or not a current caller reads it; `_BoundRandom` forces the low roll near 1 for every chance
key (`:89-95`), and Python's low pass never awards uncertain money. **Lucky cards, Stage 0 (i):** their odds are code
constants (`card.rs:1004` mult 5, `:1057` money 15), so at 5 <= `normal` < 15 the mult roll is certain and the money roll is
not, and no single `probabilities_normal` makes `lucky_mult` certain while keeping `lucky_money` impossible. For the
`.total` of a board without Bull or Bootstraps, keeping `normal` at its live value is exact when every score-affecting roll
is certain (to verify against the Stage 0 key audit, not assume). The `dollars` field at 5 <= `normal` < 15 and, under
the admitted `dollar_buffer` fix, **the total itself when Bull or Bootstraps is held** (Opus r3-1: `lucky_money` then
changes the score) have no `probabilities_normal` route; the only snapshot edit left is to the `lucky_money` stream state
(a state whose next roll is at least `normal / 15`), which is fragile and must still pass the provenance test. Stage 0 (i)
tries it, with the `normal` 8 Lucky fixture, Lucky with Bull or Bootstraps at three Oops! All 6s, and its count on the
parity inputs; **this case is a predicted owner question** unless Stage 0 finds an exact stream edit or another local
compatibility route (local compatibility work is in scope; an upstream filing is not the only remedy). Any combination
without an exact route **blocks Stage 2's gate** and goes to the owner. No sampled or approximate bound is used anywhere. Deterministic boards (no scoring-path key reachable, per the audit's key list) use `high = low =
preview`; a test asserts that for every board classed deterministic the shared and per-hand results are bit-equal.

**Frozen scoring context per caller (Sol r2 3, Opus r2 2).** Python built **one** scoring view per decision and kept it
through every hypothetical hand: `pure_score.scoring_view` fixed `deck_cards_remaining = len(deck)`, the composition
tallies (`playing_cards_count`, `steel_tally`, `stone_tally`, `enhanced_card_count` over the live deck + hand + discard),
`money`, the round counters and the blind (`pure_score.py:136-155`); the lookahead passed the same `gs` through every node
and changed only `hand`, the local `deck`, `hands_left`, `need` and `depth` as search state (`baselines.py:124-169, 198,
229`); the discard menu scored `kept + drawn` against one `honest_scoring_view` (`discard_menu.py:93-109`). The Rust board
must therefore reproduce the **frozen** fields at every node while the **search** state changes, and every reader of those
fields (Blue Joker: deck remaining; Steel, Stone, Driver's License: tallies; Erosion: `starting_deck_size -
playing_cards_count`; Acrobat, Dusk: `hands_left`; Bull, Bootstraps: **Python's money, plus the in-hand earnings under
the admitted `dollar_buffer` rule fix** (section 1, with its gate); Banner, Mystic Summit: discards; every other
reader the Stage 0 audit finds) must read Python's value. Two candidate routes (Opus r2), both Stage 0 (iv) items, gated
per reader **and per combination of readers on one board**, on every sampled-hand caller:

| Caller | Frozen fields (Python) | Search state | Board route to test |
|---|---|---|---|
| Honest view (`score_bounds`) | live view minus face-down cards (dropped from hand and tallies, `honest_view.py:50-57`) | the live hand's combos | the live board; face-down cards removed from the hand; combos mapped back through `visible`; Hook disabled, Bell flag cleared |
| Legacy pass | live view, unadjusted `hands_left`, pre-charge money | live hand | live board; `hands_left + 1`; `dollars + len(combo)` **before** the preview (Bootstraps reads money during scoring) |
| Shop C `Valuation` stage 1, `hand_pool` | shop-origin: live hand empty, deck = whole composition, so `deck_cards_remaining` 52 and each card counted once | sampled hand of `hand_size` | **pad**: deck = composition minus the sampled cards plus as many inert pads (base, unenhanced, not Stone, not a 9) as sampled cards; `starting_deck_size` raised by the pad count so Erosion's offset cancels; Blue reads 52, tallies count each real card once |
| Lookahead (`prepare_state`, unadjusted) | live deck count, live tallies, live `hands_left` (unadjusted), live money, live blind at **every node** | per-node hand, local deck, `hands_left`, `need`, `depth` | **swap**: board hand = node hand; board deck = live deck with each drawn card replaced by one card that left the node's hand (discarded or played), so deck length and deck ∪ hand multiset equal the live ones; counters fixed at live `hands_left + 1` (never per node); intermediate scores, options and sampled hands compared per node |
| Discard menu (honest view) | honest view's fields, live deck; **money pre-charge**: `best_low(gs, hand)` passes no state patch (`discard_menu.py:64-74, 109`) while `score_bounds` patches The Tooth in (`honest_view.py:107`), so Python's discard menu scored drawn hands at pre-charge money | kept + drawn | swap, with the honest counters and, under The Tooth, the legacy pass's `dollars + len(combo)` pre-edit; a Bootstraps board under The Tooth is in the Stage 2 discard fixtures |
| `BoardSequence` (stage 2) | Python's `_game_state`: the sequence's running `dollars`, `hand_size`, `probabilities`, `hands_left = hands - 1 - h`, `hands_played` | sequence hands from the pool | section below |
| `deck_value` (C3) | its own view after the Tarot | sampled hands | pad or swap as its sampling dictates; Stage 0 decides |

Where a route cannot make every reader on a board exact (e.g. two readers whose Python values conflict on one physical
board), the gate blocks and the owner gets the case. No chip tolerance; no residual list.

**`_passives` (Sol r2 5, Opus r2 3).** Exactly Python's contract (`scripted_shop.py:124-136`): `_passives(raw, card, add)`
returns `(hand_size, probabilities)` after running the engine's own add or remove passive of **the actual candidate** on
a scratch state whose baseline is the caller's (`{**raw, "hand_size": size}`); the remove path is consumed as hand size
only (`_size_of`, `:308-315`), so probabilities stay at the live value when a held Oops is removed from a sub-board; no
slots, discards or hands are returned. Implementation: a throwaway snapshot with the live `game` fields and the caller's
baseline `hand_size`, with the preconditions Python's copy never checked but Rust's `BuyCard` / `SellJoker` do: phase
`shop`, no open pack, `joker_slots` raised above the candidate count, `dollars` set high; the **actual candidate dict**
placed in `areas.shop_jokers` (add: then `BuyCard`), or, on the remove path, **the held joker sold in place** where it
already sits in the live `areas.jokers` (never a second copy, which would duplicate its `sort_id`; then `SellJoker`),
`from_dict`, step, read `game.hand_size` and `game.probabilities_normal`. **On the throwaway only, the `eternal` sticker
is stripped before `SellJoker`** (Rust refuses to sell an Eternal joker; Python's `remove_from_deck` worked on it; the
sticker reads neither output field). The engine runs `add_to_deck` / `remove_from_deck` on that card's own fields (a
decayed Turtle Bean's `h_size`, Oops's multiply and divide); no edition is polled (`debug_add` is not used); `SellJoker`
side effects (Luchador, Diet Cola, Invisible Joker) stay on the throwaway and touch neither field; nothing escapes it.
**Debuffed and already-added (`added_to_deck`) candidates:** 42404f6's `add_to_deck` checked neither (`card.py:752-800`),
Rust's guards may skip or double the passive; Stage 0 (iii) records Rust's result against Python's for both, and a
difference is a mismatch that goes to the owner unless a named rule fix covers it (it is not an "engine refusal" case).
Python's fallback (the baseline on an exception from `add_to_deck` / `remove_from_deck`) is mirrored only for the cards on
which Python's `_passives` itself fell back, as measured in `py-42404f6` (Opus r2's probe found none on a default dict);
any other engine refusal is a mismatch that blocks, never a silent baseline. Gate (Stage 0 (iii), Stage 3): outputs equal `py-42404f6`'s `_passives` for all 150 jokers, add and remove,
with Negative, Foil, Holographic and Polychrome editions, debuffed candidates, a decayed Turtle Bean, and Oops bought or
sold with another Oops held; sampled-hand sizes compared before scores.

**Optimisation only.** The `clone` + `debug_add` refill (17 us per hand) is allowed on a board class when Stage 0 (v)
proves bit-equality with the per-hand `from_dict` board for that class (deterministic, default per-card fields, no
full-deck reader); otherwise 2.5 ms per hand. The gate test runs both routes on every parity board.

**`BoardSequence` (shop C stage 2; `pure_score.py:270-345`, `scripted_shop.py:270-286`).** Specification, each item a
Stage 3 parity test and a Stage 0 (x) prototype:
1. One board per sample k, RNG `SEQ{seed_base+k}` with empty streams, **carried across the whole sequence** (never
   `NOPEEK`, never re-seeded between hands).
2. Each play: every candidate combo previewed on a **clone** of the current board (so each candidate sees the same current
   RNG state, as the thawed copies did), the winner chosen as Python's `max` in caller order (first maximum), then **the
   winner alone played for real on the kept board**, advancing the RNG once.
3. Card state carried from the board's post-play state into the next hand's re-edit, **mapped by `sort_id`** (Hiker's
   `perma_bonus` and other mutations survive; the pool identity is the sort id). **The carried set is exactly what Python's `BoardSequence` carries** (`pure_score.py:288-307`): playing cards by `sort_id`; `hand_levels` including `played` and `played_this_round` (never reset within the sequence); the blind copy; joker dicts; consumables; Python's `SEQ` streams; the `state` fields (`hand_size`, `dollars`, `probabilities`, `round_resets`, `current_round`, `pool_flags`, `used_jokers`, slots, rental, inflation, discount); and the hands-played-this-round counter. Before every hand the re-edit sets every other field from the frozen view, and it runs before items 4, 5 and 7's edits. Any Rust round-transition reset of a carried field (for example `flow.rs:95-97`) is undone and listed with its source line, as in item 8. [Freeze erratum, Opus freeze check, applied by the coordinator.] The frozen-view fields include the `current_round` targets (Idol, Mail-In, Ancient, Castle),
   which Rust's `end_round` re-rolls on their own streams (`crates/jackdaw-core/src/round.rs:214-217`) while Python's
   `self.gs` kept `idol_card`, `ancient_suit` and `mail_card_id` frozen for the whole sequence (`pure_score.py:152-154`);
   likewise `played_this_ante`, the temporary hand size, and the cards' `discarded` and `forced_selection` flags
   (`round.rs:200-223`).
4. `dollars` re-edited before every play to Python's running value (scoring dollars plus joker round-end payouts minus
   rentals); the engine's own blind reward, interest, hands-left bonus and any settlement cash are **removed** before the
   next hand so Bull and Bootstraps read Python's money.
5. The blind's `chips` set out of reach on every non-final play of a round and reachable on the final one so the engine
   ends the round itself; Stage 0 first confirms that nothing on the scoring path reads `blind.chips` in either engine (else
   this edit is not allowed and the round end needs another route, which blocks the gate). `hands_left` set per play to
   `hands - h` so the engine's decrement gives Python's `hands - 1 - h`; discards at the round end as Python sets them.
6. Round end: **every joker's `end_of_round` handler plus perishable and rental processing, as
   `_joker_end_of_round_effects` ran them** (42404f6 `engine/game.py`, `on_end_of_round`, Gift Card's bump included; the
   docstring's list Popcorn ... Turtle Bean is only examples); held-card round-end effects are neutralised because Python ran `end_round` with `hand: []`: the
   held cards must stay in hand for the final play's scoring (Steel, Baron), so the payout is corrected by the known Gold
   card amounts and a Blue seal's created Planet is removed from the consumables before the next hand; created cards
   removed and destroyed cards restored from the pool before the next hand; the engine's deal at the next round is
   **not** used (hands come from the sequence's dicts by re-edit).
7. `jokers_removed` undo their passives on the board as `remove_from_deck(self.state)` did (hand size only).
8. Gate: per hand the winner, score, RNG state after the play, card and joker mutations; per round the payout **and the
   RNG state after the round end, compared on the stream keys Python's `SEQ` generator drew** (this is what catches
   settlement rolls interleaved differently from Python's `SEQ` sequence, e.g. Gros Michel's and Cavendish's round-end
   rolls, so the route fails closed rather than by assumption); **any other stream the Rust round end touched is restored
   before the next hand and listed with its source line** (the target re-rolls of item 3 among them), so a stream Python
   never drew from cannot cause a spurious block; per sample the mean score and `dollars` **bit-equal**, including a
   high-scoring early hand, random round-end jokers, and a following Bull or Bootstraps hand.

**Scoring compatibility layer (Sol r1 6).** `preview_play` is a real play: it lowers `hands_left`, charges The Tooth,
runs The Hook's discards, increments `times_played`, applies boss restrictions, refuses illegal selections, and runs
`press_play` and the debuffed-hand path (Matador pays on a boss trigger). `score_hand` ran the blind's hand-debuff check
(Psychic, Eye, Mouth score 0 on both engines) and nothing else of that list. Items, each with a transferred-state test:
`hands_left` (above); The Tooth (honest view wants the charge; legacy board `dollars + len(combo)` before the preview);
The Hook (`disabled = True`); Cerulean Bell (`forced_selection` cleared); Psychic, Eye, Mouth (no edit; the 0s agree);
**Matador** x Tooth, Hook (disabled), Psychic, Eye, Mouth: Python's `score_hand` paid Matador where its own check
triggered and never through `press_play`, so the board's result must equal Python's `dollars` and `total` on each
(Stage 0 (i), Stage 2); `times_played` (audited: no scoring reader in either engine, or a board edit); post-scoring effects
(Glass break, 8 Ball, card creation) happen on the clone and are discarded; the plain evaluator for `evaluate_hand`
(Splash, Stone, Four Fingers, Shortcut, Smeared tested).

**Compatibility encoder (Sol r2 1, Sol r3-1, Opus r3-2).** Fields of `observation_buffer()` that differ from 42404f6 for
the same state are classified field by field on at least 200 transferred or trajectory-matched states, with two outcomes
only: (i) the game state itself differs because of an individually admitted game-rule fix, or the field is necessary for
the authorised Aura change (exempt, cited); (ii) **anything else, including an upstream correction of a feature value that
was wrong in 42404f6, is reproduced project-side to 42404f6's value, even if the old value was wrong**: an encoder-only
correction on an unchanged game state changes what the policy sees and is neither a game-rule fix nor Aura. Any
additional correction a stage report wants to keep needs an explicit owner amendment, asked per field at that stage's
gate, before the gate can pass; a field that cannot be rebuilt is the same owner question. Field-by-field evidence and the
full observation gates (every key, shape, dtype, value, row identity, center-key mapping) stay. Face-down handling keeps
42404f6's rows, positions and counts (the scatter).

## 4. The env layer and the action table

Measured (v1): fast path 61,000 steps/s random play; jackdaw's Python-table path through a composition adapter 6,900
steps/s with upstream's defaults, and `Discrete(640)` with 218 + 218 full blocks when our patches are applied (verified);
the Python engine 2,269 steps/s. Primitive costs: `clone` 1.6 us, `action_mask` 0.3, `observation_buffer` 0.8, `env_view`
1.6, `hand` view 185 us, `to_dict` 1,353 us, `from_dict` about 2,500 us.

**Design.** `make_base_env` builds `CompatGymEnv(adapter_factory=PyAdapter, max_free_moves=None, on_refusal="raise", ...)`;
`PyAdapter` delegates to a `DirectAdapter` (a wrapper object is not a `DirectAdapter`, so the Python-table path is taken);
the live `Game` is `env._inner._adapter.game`. **`CompatGymEnv._enumerate_actions(mask, info)` is a full copy of
upstream's method (`gymnasium_wrapper.py:512-571`) with these edits:** (a) types 21 and 22 skipped; (b) idle types 15-20
enumerated under 42404f6's legality (as measured entry for entry; a no-op if the Rust mask agrees); (c) Aura expanded
**in place**: for a `UseConsumable` / `PickPackCard` entity whose card key is `c_aura`, one entry per editionless hand card
where upstream builds the single `_target_action`, before the whole-table budget; (d) the card budget and the whole-table
budget applied with **42404f6's subsampler**: `rng.choice(len(items), size=budget, replace=False)`, sorted, order kept
(42404f6 `gymnasium_wrapper.py:72-78`), on a `np.random.default_rng()` made at construction and replaced by
`default_rng(seed)` at a seeded `reset` and kept at an unseeded one (`:238, 254`). **The copy takes its helpers with it
(Opus r3-6):** `CompatGymEnv` also copies `_card_actions`, `_cached_card_actions` and 42404f6's `_subsample` onto the numpy
generator (upstream's module-level `_card_actions` takes an `Xoshiro256` and calls upstream's `_subsample`, so the method
copy alone would still sample card combos with the wrong generator); `install_full_card_table` (Bell filter off) and
`set_combo_budget` **patch the globals the copy reads**, not `_jw`'s; the copy reads the forced card from the mask and its
legal-card set must match 42404f6's; Python's `get_consumable_target_info(card)` becomes `game._g.consumable_target_info
(area, e_idx)`, and **the Stage 1 table gate also compares `consumable_target_info` with 42404f6's
`get_consumable_target_info` for every targeted consumable**. 42404f6's and upstream's `_enumerate_actions` match in
structure and call sites (once at `reset`, once per non-terminal step: 42404f6 `:266, 284`, upstream `:356, 377`), so the
copy reproduces 42404f6's call count and order. `set_action_space` rebinds `_jw.MAX_ACTIONS` **and** `_jw._MASK_TABLE`.
`RunWrapper` keeps one per-step `StateCache` (phase, ante, dollars, `won`/`done` via `game_state`, `hand` view read once
and only in hand play, `forced_card` from `ActionMask`), invalidated on every `reset` and every step including scripted
ones; `HandSummaryWrapper` and `ShopActionsWrapper` read the cache.

**Gates (Stage 1).** Tables: equal to 42404f6's **entry for entry** on transferred states and on fixed action tapes, at
500 and 640 slots, budgets 200 and 218, hands above 8 cards (381 combos), tables past `MAX_ACTIONS`, forced selection,
**or differing only by an admitted rule fix's mask change, cited** (e.g. Negative jokers at full slots, sticker
eligibility); states with an Aura differ only by the expansion (later indices shift by n - 1 and nothing else in that
table; where the expanded table exceeds a budget, `rng.choice` sees a different argument and the numpy generator advances
differently, so later tables of that episode diverge too, and T classifies such downstream divergences as "Aura
expansion"). `NotPortedError` truncations on the Python-table path count 0 in every parity run (42404f6 had none; any is an
engine gap to report upstream, not a port finding to absorb). Masks: idle never legal;
Bell 99 of 218; no all-false mask; 21/22 never legal; invalid masks never fall back to a suppressed action. Rewards and
terminals: `r_blind`, `r_ante`, `r_win` at the Ante 8 boss, **loss at the Ante 8 boss is not a win**, `r_loss`,
`r_truncation`, dead end, `max_agent_steps`, scripted steps carry no step cost, action counts. Cap and refusal:
reachability with a fixed tape (with `max_free_moves=None` and `on_refusal="raise"` the behaviour is 42404f6's; the test
shows it). Aura: capacity, held use, pack use, no editionless card (masked), editioned first card, each target executes
and the resulting hand matches vanilla's rule; `shop_view` row and head cap with the expansion. Cache: at most one
`Game.hand` read per step; invalidation after reset and scripted steps. T of the plain env with a fixed tape (the tape's
indices name the same actions on both engines because the tables are equal). Speed table of the plain env only.

## 5. Parity: the acceptance contract

Three parts; all required; no feature "skipped and reported"; an uncovered feature blocks its stage; an unexplained
mismatch blocks and becomes an owner question.

**T. Trajectory parity (same seed, both engines).** Games open identically. For each scripted player (random with a fixed
tape, greedy, greedy-discard, lookahead, greedy + C, lookahead + C) and the ported wrapper stack, the same **non-panel**
seeds (30 per player in Stages 1-3) run on 42404f6 (frozen checkout, `py-42404f6`) and on 0.2.3, exporting per step:
every observation key, hand summary and menus, mask, table, reward, terminal and truncation flags, counters, the chosen
action, shop C's valuation vectors and events, the lookahead's options. Compare step by step to the first divergence;
classify it (an admitted rule fix with source line and reproducer; the Aura expansion; a bug). Report the divergence-depth
distribution. Pairing by seed stays valid after the games diverge.

**A. Transferred-state parity (the converter).** `py_state_to_snapshot(raw_state)` maps the Python engine's state onto
`jackdaw.snapshot/1`; `Game.from_dict` validates it. Inputs are **regenerated**: the frozen checkout replays the golden
walks, shop visits and teacher decisions with the **original policy checkpoint, env flags and action tape**, and exports
each `raw_state` and every Python answer (scores, bounds, dollars, `mismatch_reasons`, menus, observations, masks, tables,
`_passives` outputs, valuations, `best` arrays, `BoardSequence` per-hand records, options, labels, decisions) as JSON-safe
records; the port answers the same questions in `py-rust023`. Converter invariants: round-trip stable, a field audit
listing every source field and its target (unmapped fields are stage findings), `state_hash` stable across a no-op edit.
Mandatory coverage by feature and phase: every action type; every boss kind (debuff, restriction, face-down) with
**Matador** present; face-down cards (middle, all hidden, forced hidden, hidden held effect); every random joker and card;
Oops at one and two copies; the full-deck readers alone and in combination; Hiker-touched decks; editioned, sticker,
Negative and debuffed jokers; full slots; packs of every kind; vouchers; tags; Ante 8 wins and Ante 8 losses; dead ends;
oversized tables and hands; multi-node lookahead and discard fixtures with intermediate values; `BoardSequence` with a
high early hand, random round-end jokers and a following Bull or Bootstraps hand. Hand-built fixtures fill what the walks
do not reach. Gated outputs: everything listed above, bit-equal.

**B. Matched boards built independently** (`GameBuilder` on Rust, injection on Python): the converter's honesty check,
20 boards including random, full-deck-reader, restriction-boss and Matador cases.

**C. In play.** 300 non-panel games of each ported recipe env with the score check on: the engine's actual score inside the
menu's bounds every time (`score/mismatch_unexplained = 0`), dead ends and refusals 0.

**No panel or pilot seed** (100000-100299, 200000-200029) in any port diagnostic or parity input.

## 6. Networks

No trained network transfers (per-index logits, table version 2 after the Aura expansion, different games after the first
divergence); none is fine-tuned on Rust. Option B's chain and forecasts are v1's section 6 (about 30-40 box-hours; the
whole chain 80-120); each step is its own pre-registration on `main` after activation, judged within 0.2.3, with the
Python twin's row quoted unpaired and the paired-by-seed scripted players as the shared reference.

## 7. Baselines, the version break and reporting

**Replayed exactly (Stage 5):** random, greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the panel.

**Version break.** `jackdaw_version()` = `importlib.metadata.version("jackdaw")`; `data/jackdaw_0.2.3/`,
`tests/fixtures/0.2.3/`; old folders, CSVs, checkpoints and fixtures immutable. `reevaluate.py`'s ROWS gains an
engine-version column (each checkpoint's **original** provenance); a model replays only when its version equals the
installed one; others are listed as "recorded on <version>, not replayable"; a model without recorded provenance fails
the run.

**Reporting, modelled on entry 37, paired where it pairs.** The scripted players pair by seed: per player, the 42404f6
mean and the 0.2.3 mean with CIs, the paired by-seed difference with its CI, wins before and after as seeds won and as
games won with intervals, and the divergence depth (step and blind of the first difference, distribution per player, with
the admitted rule fix behind each class). M1-M5 cannot be the cause of any move in these rows (shop C never opens a
Spectral pack); each attribution rests on a transferred-state check. Speed tables from Stages 1-3 beside entry 37's. The
page gets a card "Engine move: jackdaw 0.2.3 (Rust)" with that table; `UPGRADES` is not extended.

## 8. Install, provenance and versioned artefacts

`requirements.txt`:
```
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl#sha256=07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8 ; sys_platform == "linux"
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl#sha256=<hash when downloaded> ; sys_platform == "darwin"
```
(uv 0.13.1 refuses a wrong fragment, verified by Opus r2; Stage 4 repeats it with pip and on the MacBook; "never install
`jackdaw` from PyPI"). Versioned artefacts: `runs/jackdaw_0.2.3/<name>/`, `logs/jackdaw_0.2.3/`,
`data/jackdaw_0.2.3/teacher/`; every run writes `manifest.json` (wheel URL and hash, engine version, `ACTION_VERSION`,
observation layout version, project commit, env flags, source checkpoint and its version) and refuses to overwrite.

## 9. Aura and the Spectral v1 needs

Aura is core (allowed difference 2; section 4 gates). Spectral v1's needs (pack-card identity from `Game.pack_cards`,
held-consumable rows, targeted actions for the five Spectrals that have them, Ectoplasm masking by key) are follow-on.
**Correction to `spectral_cards.md` section 3:** Aura is one untargeted action on both engines today. **Upstream Aura PR**
(authorised; filed when the contribution itself has passed both reviewers): mask + enumeration through
`consumable_target_info`, regression test citing game.lua:575 and card.lua's Aura branch, `ACTION_VERSION` bump per
CONTRIBUTING.

## 10. Cost and risks

Agent time about 7-9 weeks for Stages 0-6 (exact routes everywhere, the converter, `BoardSequence`, the compatibility
encoder and the full enumeration copy are the long poles), plus up to three review rounds per stage. Box: Stages 0-4 at
most 2 cores; Stage 5 about 2-4 h; Stage 7 per decision 1. Speed is not part of "done"; forecasts (replaced by Stage 0
(ix)): shop C per visit about 0.12-0.5 s against 0.33 s today depending on the share of boards on the per-hand path;
honest-menu recipes about 1.2-1.6x on deterministic boards and slower on random boards (two extra loads per decision,
about 5 ms); plain env about 3x.

Risks: a bounds combination without a snapshot route (owner question with the RNG-mode remedy; decision 2); a tally
combination without an exact board (owner question); `BoardSequence` effects that cannot be isolated by board edits
(owner question; a compatibility binding would be the dependency); a converter gap (stage finding; B and hand-built
fixtures); an unclassified difference (stops the stage; `diagnosing-bugs`; upstream report if the engine is wrong);
reviewers disagree after three rounds (owner); shop03 and the port collide (separate venvs and worktrees; no `data/`
writes; the campaign log says who holds the box).

## 11. Upstream contributions

Authorised: the Aura PR. Needing the owner (decision 2): `preview_play` RNG modes (only if Stage 0 (i) finds a bounds
case without a snapshot route), a `set_area` setup op, runtime `GymEnv` table options. Drafts and measurements can be
prepared without filing. No filing is needed for any compatibility code inside the port.

## 12. Checks of the facts

As v2 (v1's verified list and corrections 1-6; the same-opening correction; the Psychic/Eye/Mouth/Bell/Acrobat probes in
both venvs). No new probes in v3; the round-2 reviewers' source citations relied on here are: 42404f6 `_subsample` and
reset seeding (`gymnasium_wrapper.py:72-78, 238, 254`, read by me this round); upstream `_enumerate_actions` structure and
its internal `_subsample` (`:512-571`, read in v1); `_passives` and `_size_of` (`scripted_shop.py:124-136, 296-316`, read
this round); the lookahead's single `gs` (`baselines.py:124-169, 198, 229`) and the discard menu's loop (`discard_menu.py:84-
111`), read this round; Lucky thresholds (`card.rs:1004, 1057`, Sol r2); `debug_add` edition poll (`debug.rs:144-148`,
Opus r1/r2); Rust tallies derived per frame (`game.rs:340-345`, `card.rs:614-618`) and Erosion (`batch_b.rs:154`), Opus r2.

## 13. Response to council round 1 (unchanged from v2; items marked PARTLY in round 2 are closed in section 14)

| # | Objection (short) | Disposition | Change made (section) |
|---|---|---|---|
| Sol 1 | Full scope; no cuts; no encoder-row drop; inventory | Accepted | section 1 inventory |
| Sol 2 | Remove the sampled-bounds interim | Accepted | section 3 bounds |
| Sol 3 | RNG contract: copy mode, `NOPEEK` per hand, fallback, tests, audit | Accepted (PARTLY in r2: `SEQ`) | section 3 RNG contract; closed in section 14 |
| Sol 4 | Shop boards from `from_dict` with full state; `_view` inputs; `_passives` | Accepted (PARTLY in r2: passives) | section 3 Board; closed in section 14 |
| Sol 5 | No tolerance; per-caller tally semantics | Accepted (NOT RESOLVED in r2) | section 3 frozen context; closed in section 14 |
| Sol 6 | Scoring compatibility layer; own evaluator | Accepted | section 3 layer (Hook, Bell, Tooth, counters; Psychic/Eye/Mouth measured 0 in both venvs; Matador added in v3) |
| Sol 7 | Hidden-card positions; encoder contract | Accepted (PARTLY in r2: encoder) | sections 3 and 5; closed in section 14 |
| Sol 8 | Parity as a contract | Accepted (PARTLY in r2: hatches, sequence) | section 5; closed in section 14 |
| Sol 9 | 21/22 before budget; sampler; Aura tests | Accepted (PARTLY in r2: sampler) | section 4; closed in section 14 |
| Sol 10 | Stage consistency, frozen checkout, provenance, hashes | Accepted | sections 2, 7, 8 |
| Sol 11 | Three rounds; owner questions | Accepted | header; decisions |
| Opus 1 | Exact bounds by board edit | Accepted (PARTLY in r2: Lucky hatch) | section 3; closed in section 14 |
| Opus 2 | `NOPEEK` per hand | Accepted | section 3 |
| Opus 3 | Same opening; trajectory parity; pairing | Accepted | sections 5, 7 |
| Opus 4 | Shop boards | Accepted (PARTLY in r2: passives) | section 3; closed in section 14 |
| Opus 5 | Tallies, no tolerance | Accepted (PARTLY in r2) | section 3; closed in section 14 |
| Opus 6 | Encoder rows; upstream encoder; Bell/Psychic | Accepted (b tightened in r2) | sections 1, 3 |
| Opus 7 | Three rounds; no panel seeds; hash in URL | Accepted | header; sections 5, 8 |

## 14. Response to council round 2

| # | Objection (short) | Disposition | Change made (section) | Evidence |
|---|---|---|---|---|
| Sol r2 1 | Sampler and encoder changes are unauthorised; reproduce the old sampler (init, advance, select, order, both budgets, 500/640); gate table identity on state and sampler state; Aura shifts stated narrowly; encoder differences reproduced unless a demonstrated rule correction | **Accepted** | section 1 (allowed list is two items; compat measures); section 4 (`CompatGymEnv` full override with 42404f6's `rng.choice` sorted subsampler and `default_rng` seeding; entry-for-entry gates at 500/640, 200/218, oversized, forced; Aura shift stated as n - 1 in Aura states only); section 3 compatibility encoder (v3 admitted a "wrong-value fix" class; **removed in v4**: rule fix or Aura only, else rebuilt or owner) | 42404f6 `gymnasium_wrapper.py:72-78, 238, 254` (read); upstream `:95-97, 165, 168, 568-569` |
| Sol r2 2 | "List the residual" bypasses exactness (bounds, tallies, sequence); gate combinations of readers; expand certain-effect tests (Lucky mult certain / money uncertain, both, mixed) | **Accepted** | header rule; Stage 0 (i) combinations incl. `dollars`; section 3 bounds (open Lucky case blocks Stage 2 and goes to the owner; no approximate bound); frozen-context table gated per reader and per combination; `BoardSequence` item 8; section 10 risks all end in owner questions | `card.rs:1004, 1057` (Sol r2) |
| Sol r2 3 | Lookahead and discard menu change the frozen scoring context per node; separate search state from frozen fields; enumerate the fields; fixtures with Blue, Steel/Stone, Driver's License, Acrobat/Dusk, enhanced draws, intermediate values | **Accepted** | section 3 "Frozen scoring context per caller" (fields enumerated; swap route keeps deck length and multiset; counters fixed at live `hands_left + 1`, never per node); Stage 0 (iv), Stage 2 and 3 gates with intermediate scores, options, sampled hands | `baselines.py:124-169, 198, 229`; `discard_menu.py:84-111`; `pure_score.py:136-155` (read) |
| Sol r2 4 | `BoardSequence`: persistent `SEQ` RNG, winner on clones, state restoration, no early completion, settlement cash removed, blind target preserved, per-hand gates | **Accepted** | section 3 `BoardSequence` items 1-8 (`SEQ` carried; clones share the current RNG; first-max tie order; `sort_id` carry-over; money reset to Python's running total; chips out of reach until the last play with the Stage 0 check that no scoring reader uses `blind.chips`, else the gate blocks; settlement cash removed; held-card round-end effects neutralised; no engine deal; per-hand winner, RNG state, mutations, payout, next-round input bit-equal) | `pure_score.py:289-345`; `scripted_shop.py:275-286`; `batch_b.rs:72-75, 165-169`, `flow.rs:613-627` (Sol r2) |
| Sol r2 5 | `_passives` must use the actual card and both directions; fields; baseline; fixtures (Oops with Oops, decayed Turtle Bean, Negative, debuffed); no escape of mutations | **Accepted** | section 3 `_passives` (engine `BuyCard` / `SellJoker` of the actual dict on a throwaway `from_dict` snapshot with the caller's baseline; two fields on add, hand size on remove; fallback mirrored; all 150 jokers both directions with editions) | `scripted_shop.py:124-136, 296-316` (read); `debug.rs:125-155`, `cards.rs:120-122, 187-188` (Sol r2) |
| Opus r2 1a | Sampler reproduced, not listed; Stage 1 oversized-table test | **Accepted** | as Sol r2 1 | same |
| Opus r2 1b | Encoder: only rule fixes or wrong-value fixes pass; else rebuilt or owner | **Accepted in v3; the wrong-value class withdrawn by Opus in round 3 and removed in v4** | section 3 compatibility encoder (rule fix or Aura only) | - |
| Opus r2 1c | No residual clauses; owner question at the gate | **Accepted** | header rule; sections 3, 5, 10 | - |
| Opus r2 2 | Lookahead and discard rows wrong; tally problem on every sampled-hand caller; swap and pad routes; `from_dict` recomputes `tally` | **Accepted** | section 3 frozen-context table (swap for lookahead and discard menu, pad for shop-origin incl. `starting_deck_size` offset); Stage 0 (iv) incl. the derived-`tally` check | `game.rs:340-345`, `card.rs:614-618`, `batch_b.rs:154`, `snapshot.rs:870, 1399` (Opus r2) |
| Opus r2 3 | `_passives` exactly two fields two directions; no slots; test all jokers with editions and decayed Turtle Bean | **Accepted** | section 3 `_passives`; Stage 0 (iii) | Opus r2 probe (six jokers change outputs) |
| Opus r2 4 | `BoardSequence` items 1-7 | **Accepted** | section 3 `BoardSequence` items 1-8 | - |
| Opus r2 5 | `CompatGymEnv` must override `_enumerate_actions` in full; entry-for-entry test with and without Aura | **Accepted** | section 4 design and gates | upstream `:512-571` |
| Opus r2 6 | Add Matador x Tooth/Hook/Psychic/Eye/Mouth | **Accepted** | section 3 layer; section 5 coverage; Stage 0 (i) | - |
| r1 PARTLY: Sol 3 | `SEQ` seed and carried RNG for the sequence | **Closed** | section 3 RNG contract (sequence mode) and `BoardSequence` item 1 | - |
| r1 PARTLY: Sol 4 / Opus 4 | passives route | **Closed** | section 3 `_passives` | - |
| r1 PARTLY: Sol 5 / Opus 5 | tallies and caller context, no residual | **Closed** | section 3 frozen-context table; gate blocks and owner question; no tolerance, no residual | - |
| r1 PARTLY: Sol 8 | acceptance exceptions and sequence coverage | **Closed** | header rule; section 5 coverage incl. `BoardSequence` and multi-node fixtures | - |
| r1 PARTLY: Sol 9 | sampler identity | **Closed** | section 4 | - |
| r1 PARTLY: Opus 1 | Lucky hatch | **Closed** | section 3 bounds: open case blocks and goes to the owner | - |
| Sol r2 refinement (§2) | leak test should check that live values were not copied, not forbid equal values | **Accepted** | section 3 RNG contract: provenance test (built from the seed alone; mutate live streams, no change) | - |
| Sol r2 §3 | Aura insertion seam: the base method builds its local list, so expand inside a copied enumeration | **Accepted** | section 4 (full copy, in-place expansion) | - |
| Sol r2 §4 | Stage 0 results are prototypes; main activation waits for every path incl. C2/C2s/D2 and C3; keep original checkpoint provenance | **Accepted** | section 2 (report labels prototypes; Stage 6 gate; provenance per checkpoint) | - |
| Sol r2 §1 | free-move cap and refusal truncation need reachability tests and exact old behaviour | **Accepted** | section 1 compat measures (`max_free_moves=None`, `on_refusal="raise"`) and Stage 1 reachability test | upstream constructor args `gymnasium_wrapper.py:240-250` (read in v1) |

Rejected: none.

## 15. Response to council round 3 (the eight edits the coordinator ruled; no other design change)

| # | Objection (short) | Disposition | Change made (section) | Evidence |
|---|---|---|---|---|
| Sol r3-1 | Remove encoder class (ii) "upstream fix of a wrong feature value"; such fields are rebuilt to 42404f6's value or asked of the owner per field; only named game-rule fixes and Aura are exempt | **Accepted** | section 3 compatibility encoder rewritten (two outcomes: exempt by admitted rule fix or Aura, else rebuilt or owner amendment per field); section 0 and section 14 rows made consistent | Sol r3 evidence plan:12-16 vs :273-278; Opus r3-2 withdraws its r2 1b |
| Sol r3-2 | Bounds dollars parity holds for every field `Scorer.bounds` returns, not only where a current caller reads it | **Accepted** | section 3 bounds: "parity holds for every field `Scorer.bounds` returns"; the consumer-conditioned clause deleted; the `normal` 8 Lucky fixture required; local compatibility routes named as in scope | `pure_score.py:240-247, 89-95`; `card.rs:1004, 1057` |
| Opus r3-1 | Name Bull/Bootstraps `dollar_buffer` as a 0.2.0 rule-fix candidate with sources and a reproducer; define the per-combo gate on boards it changes; correct the Lucky low-bound text (Lucky with Bull or Bootstraps at three Oops is a predicted owner question unless Stage 0 finds an exact stream edit) | **Accepted** | section 1 allowed difference 1 (pre-named candidate, Bull + Gold-seal reproducer, gate: re-score with the fixed effect off, totals bit-equal, then Rust bounds contain Rust plays and equal the extreme edits); frozen-context reader line (money plus in-hand earnings under the fix); section 3 bounds (the predicted owner question with its count) | `batch_b.rs:72-75, 165-169`, `joker/api.rs:155-158`, `card.rs:1046`; 42404f6 `jokers.py:1078-1081, 1187-1196` (coordinator verified) |
| Opus r3-2 | Same as Sol r3-1 | **Accepted** | as Sol r3-1 | - |
| Opus r3-3 | RNG contract covers the scripted players' single frozen live-RNG copy and `nopeek_check`'s process-wide `NOPEEK` counter; Stage 2 test that the seed sequence matches Python call for call | **Accepted** | section 3 RNG contract (copy-mode consumers listed incl. every lookahead node and the readouts; independent mode as a process-wide counter with Python's three consumption points; `set_rng_mode(mode, base)`; `seed_base + k` as the special case; the Stage 2 call-for-call test) | `baselines.py:61`; `pure_score.py:72, 181-184`; `nopeek_check.py:75`; `discard_menu.py:66-67` |
| Opus r3-4 | `BoardSequence` resets Idol/Mail-In/Ancient/Castle targets to frozen values before every hand; carries over only cards, joker dicts and Python's `SEQ` streams; compares RNG only on streams Python drew; item 6 becomes "every joker's end-of-round handler" | **Accepted** | section 3 `BoardSequence` items 3, 6 and 8 | `round.rs:200-223`; `pure_score.py:152-154, 340-355` |
| Opus r3-5 | `_passives` buy/sell route: strip Eternal on the throwaway; on remove, sell the held joker in place; Stage 0 measures debuffed and already-added cases, any difference a mismatch | **Accepted** | section 3 `_passives` implementation | 42404f6 `card.py:752-800` |
| Opus r3-6 | Copy `_card_actions`, `_cached_card_actions` and the numpy `_subsample` with `_enumerate_actions`; point `install_full_card_table` and `set_combo_budget` at the copy; compare consumable target info in Stage 1 | **Accepted** | section 4 design | 42404f6 `gymnasium_wrapper.py:329-385`; upstream `:512-571`; `balatro_wrappers.py:66-68, 106-121` |

Rejected: none. Both reviewers' round-3 content agrees; the two blocking points (Sol r3-1, r3-2) are the content of Opus
r3-2 and r3-1 respectively, so v4 closes both reviewers' lists with the same eight edits.

RECOMMENDATION (v4): GO, one-to-one with exactly two allowed differences (named Rust rule fixes with source lines; the
Aura target), in eight stages with Sol + Opus gates (three rounds, then the owner), where any unexplained mismatch blocks
the gate and becomes a specific owner question. Stage 0 proves the exact routes case by case (bounds incl. Lucky and
certain-effect combinations, `NOPEEK` and `SEQ` RNG, `from_dict` shop boards, engine-driven `_passives` on the actual
candidate, frozen-context tally routes per reader and per combination on every sampled-hand caller, the `debug_add`
refill classes, the compat tables entry for entry, divergence depth, `BoardSequence`); Stages 1-3 port the env layer
(full enumeration override with 42404f6's subsampler, 21/22 skipped, Aura in place, no cap, refusals raise), the scoring
stack (exact bounds, frozen views, compatibility layer incl. Matador, compatibility encoder) and every shop arm, teacher,
view, head and readout; Stage 4 prepares version-named data, fixtures, provenance manifests and hashed wheels; Stage 5
replays the six scripted players paired by seed with divergence depth; Stage 6 activates `main`; Stage 7 retrains per the
owner's decision 1. Two owner questions remain: retrain scope (recommend the shortest chain first, backlog dated) and any
new upstream filing (recommend none now).


## 16. Freeze record

Frozen 9 Nov 2026 after both council reviewers said AGREE on v4: Sol (GPT-6.1-Sol) `council_freeze_sol.md`, Opus (Claude Opus 5.5) `council_freeze_opus.md`. One text erratum from Opus's freeze check applied by the coordinator (section 3 item 3: `BoardSequence` carries exactly Python's carried state, checked against `scripts/pure_score.py:270-307`). Non-blocking note kept for the build: the stage table rows (Stage 0 (i), (iii), (x)) do not cross-reference the tests section 3 assigns them; they bind through section 3. Owner rules in force: council agreement stands for owner approval of the plan; the owner gets a plain-language summary at freeze. Open owner questions: retrain scope; new upstream filings beyond the authorised Aura PR. Plan authorship after freeze: Opus 5.5 only (owner rule of 9 Nov: no Fable sub-agents).
