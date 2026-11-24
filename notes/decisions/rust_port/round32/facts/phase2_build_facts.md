# Round 32 Phase 2 build facts

Written 25 Nov 2026 by a read-only facts agent (Opus 5.5, high) for the Phase 2 build brief. It maps each Phase 2
deliverable of `round32_plan.md` v4 (FROZEN) section 6 onto the code and data that exist, and lists every point where
the frozen text leaves a choice open. Facts only. Nothing was built and nothing was committed. Each claim is cited to a
file line or a probe output. A claim not read or measured directly is marked **inferred**.

Engine: `~/.cache/jdvenvs/py-rust023` (the README's `.venvs/py-rust023` does not exist on Linux). `engine_provenance()`:
jackdaw 0.2.3, official wheel `jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`, sha256 `07d093d1...`. Rust source
read at `~/personal_projects/jackdaw-upstream-pr` (`v0.2.3-2-gfff1cec`; its two commits past the tag change only
`AGENTS.md` and `CLAUDE.md`). Engine source lines below are `jd:` paths under `crates/jackdaw-core/src/`.

Data rules kept: no rule count, exposure value, score or outcome was printed. Probes print schema, booleans, counts of
state shapes and pooled hidden-field counts. The probes are in `facts/phase2/` (list at the end).

## Summary

- **No infeasible section 6 mechanism was found in what was probed.** `Game.from_dict` of a fixture snapshot gives
  the recorded pre-firing hash, and re-stepping the recorded helper actions as engine actions gives every recorded
  post-step hash (one disclosed smoke game: 13 of 13 fixtures, 24 of 24 steps). A public-only rebuild imports on all 88
  states tried. R's `evaluate` and AO v1 run on a bare `Game`. **Not stepped:** no rebuilt state was stepped past
  `legal_actions` and R's own preflight copies, and no cash-out, later shop or next-blind chain was run on a rebuild.
- **The main risk is the replay gate's Check 2, the plan's single point of failure.** R's `evaluate` reads hidden
  game fields. On 87 Round 24 states, a public-only rebuild over fresh-run defaults gave R's exact result on 82 and the
  same outcome on 83. Copying back the game-level parameters gave 86 and 87. The last difference came from the drawn
  Idol target. The plan's earlier "87 of 87" (`r_seed.py`) kept every hidden field except the deck, RNG and run seed,
  so it says nothing about a public-only rebuild.
- **All 20 replay fixtures exist.** The 49 evaluations, 29 estimator evaluations and 5 trades the plan states are in
  the records, and each evaluation names its decision row and public artifact.
- **The roster allocation reproduces at rule level** from `phase1_result_v2.json.gz` and `sample.tsv` (frames,
  reserves and all four slot columns). Stratum-level quotas and the hash encodings have no frozen reference.
- Ten gaps need an amendment or a recorded ruling: four large (G1-G4) and six smaller (G5-G10). Eight choices are
  delegated to the frozen map or the allocation and D logs (M1-M8). The rest is engineering (E1-E7).

## 1. Reconstruction (plan 6.1)

**Engine APIs for building a state.**
- `Game.from_dict(snapshot)` builds a run from a canonical snapshot (wheel `jackdaw/core/game.py:95-97`), through
  `_core.Game.from_snapshot`. `rust_score.game_from_dict` is the same call without the Python float walk
  (`scripts/rust_score.py:1107-1117`).
- `Game.replace_state(snapshot)` keeps the runtime a snapshot does not carry (deck limit, shop areas, highlights)
  (`game.py:103-109`). No repo code uses it for a continuation.
- `Game.new(back, stake, seed)` makes a fresh run (`game.py:84-93`). `debug_add`, `debug_set` and `apply_setup` exist
  (`game.py:148-177`) but cover only money, chips, ante, round, hands, discards and card adds. I did not check them as
  a route for the other fields. The dict route is the one every probe used.
- The snapshot fields are exactly those of `jd:snapshot.rs:803-980` (`export`). Import refuses an unknown key at any
  level and requires `sim.next_sort_id` above every sort id, at most 2^24 (`jd:snapshot.rs:1349-1360`).
- RNG and run seed: `rust_score.fresh_rng(seed)` returns `{"seed", "hashed_seed", "streams": {}}`
  (`rust_score.py:161-163`). Import refuses a `rng.seed` that differs from `run.seed` (refusal seen in
  `public_rebuild_residual.py`'s first run).
- Deck order: the `areas.deck` list order. The engine's shuffle first sorts the area by `sort_id`, then shuffles with
  the seed (`jd:area.rs:1230-1240`). So the analysis deck order matters only until the next shuffle at blind start.
  It does matter for a pack dealt in the shop: `pack_deal` draws from the deck in order (`jd:packs.rs:333-336`,
  `jd:flow.rs:150-180`). Canonical sort ids feed every later shuffle.
- Per-round targets: `current_round.idol_card`, `mail_card`, `ancient_card`, `castle_card` (`jd:snapshot.rs:930-933`).
- Pool flags: `sets.pool_flags` (`jd:snapshot.rs:943`). The only key seen in the smoke game is `gros_michel_extinct`
  (`derive_probe.out`).
- Duplicate prevention: `sets.used_jokers` holds only Joker, Tarot, Planet, Spectral and Voucher keys
  (`jd:snapshot.rs:629-645`, `:940`).

**How the Round 24 probes rebuilt a bare `Game`.** `round24_clear.sanitize` refuses a non-shop base
(`rao.invariant_failures`), deep-copies, replaces `areas.deck` with R's scrubbed public pool (`pillar_pool(pool_of)`),
and replaces `rng` and `run.seed` with `fresh_rng(seed)` (`scripts/round24_clear.py:39-53`). Every other hidden field
stays. `facts/r_bare.py:10-15` and `facts/r_seed.py:7-21` call `sanitize`, then `game_from_dict`, read sellable jokers
from `SellCard(area='jokers')` legal actions, and call R's `evaluate`. `facts/ao_bare.py:16-29` does the same for AO
and steps `SwapJokersLeft`. None of the three rebuilds from the public part alone.

**The Phase 1 artifact.**
- Writer: `round32_capture.split` puts exactly the `PUBLIC_ALLOWLIST` paths into `public`, with the deck and discard
  sorted by canonical card text, and a per-round target only while its joker is held (`scripts/round32_capture.py:57-84`,
  `:134-171`). `hidden` holds the rest of the tree plus the permutations that restore the deck and discard order.
- Dedup: each part value is stored once per game under its sha256 (`BlobStore`, `:376-388`). Each decision row carries
  `public_ref` and `public_sha256` (`:579`).
- Reassembly: `reassemble(public, hidden)` and `boundary_hash` (`:359-373`). `record_state` expands a record from the
  blob stores (`:988-998`). The scorer loader `load_public` refuses any file outside `public/` and any document that
  fails the frozen schema (`:910-927`, `:939-976`).
- Checks: `round32_check._hidden` and `_boundary` (`scripts/round32_check.py:807-853`). Files: `capture/{records,
  public,hidden,fixtures}/shop13c_s<copy>+ov2_<deal>.json.gz`, 1,655 of each of the first three (`fixtures_schema.out`).

**Public paths** (seen in a Phase 1 game, `fixtures_schema.out`): `areas/{jokers, consumables, hand, deck, discard,
pack_cards, shop_jokers, shop_booster, shop_vouchers}`, `pack`, `hands`, `blind`, `game/{dollars, interest_cap,
blind_on_deck}`, `current_round/{reroll_cost, free_rerolls}`, `round_resets/{ante, blind_choices, blind_states,
blind_tags}`, `sets/used_vouchers`, `tags`, and the four targets while held.

**Hidden top-level keys:** `areas` (the play area), `consumeable_usage`, `current_round`, `game`, `modifiers`, `phase`,
`rng`, `round_bonus`, `round_resets`, `run`, `schema`, `sets`, `sim`, `starting_params`.

**Which hidden fields a rebuild must supply** (pooled over all 104,004 Phase 1 records, `hidden_mass_probe.out`):
- **Always the fresh-run default in Phase 1:** `game.consumable_slots`, `discount_percent`, `base_reroll_cost`,
  `starting_deck_size`, `shop_joker_max`, `round_resets.reroll_cost`. No record holds a voucher (`sets/used_vouchers`
  never non-empty), which matches G3 of `phase0_code.md`.
- **Differ from the default; set by held jokers and editions** (**inferred** except `joker_slots`, which was read):

  | Field | Records | Games |
  |---|---:|---:|
  | `game.hand_size` | 8,080 | 215 |
  | `game.joker_slots` (a Negative joker adds one, `jd:cards.rs:136-144`, `:200-212`) | 3,874 | 112 |
  | `game.bankrupt_at` (Credit Card, **inferred**) | 2,818 | 162 |
  | `round_resets.discards` | 1,532 | 46 |
  | `game.interest_amount` | 115 | 7 |
  | `round_resets.hands` | 72 | 7 |
  | `game.probabilities_normal` | 39 | 7 |

- **Private history:**

  | Field | Records | Games |
  |---|---:|---:|
  | `game.ecto_minus` (an Ectoplasm was used; it lowers hand size) | 41 | 1 |
  | `consumeable_usage` non-empty | 39,171 | 1,036 |
  | of which a Tarot used (Fortune Teller's mult, `jd:joker/batch_e.rs:80-89`) | 4,969 | 175 |
  | Fortune Teller or Satellite held (Satellite reads `by_key`, `jd:round.rs:372-380`) | 918 | 38 |
  | `game.last_tarot_planet` set (The Fool's output, `jd:consumables.rs:427-433`) | 39,102 | 1,035 |

- **Tags and free rerolls:** tags held in 86 records (3 games), unexplained (section 10); free rerolls in 408 records
  (81 games).
- **Within one game** (the disclosed smoke, copy 1 of 980607, `smoke_probe.out`), these hidden fields change:
  `consumeable_usage`, the four targets, `current_round.{reroll_cost_increase, voucher, jokers_purchased, hands_played,
  discards_used, most_played_poker_hand}`, `game.{round, hands_played, unused_discards, last_hand_played,
  last_tarot_planet, orbital_choices, pack_size}`, `round_resets.blind_ante`, `sets.{bosses_used, pool_flags,
  used_jokers}`, `sim.{last_score, next_sort_id}`, `rng.streams`.
- **Derivable on that one game** (`derive_probe.out`): `sets.used_jokers` equals the pool-read keys of the visible
  cards in 110 of 110 records. `current_round.voucher` equals the shelf voucher in 110 of 110.
  `reroll_cost_increase = reroll_cost - round_resets.reroll_cost` holds in 101 of 101 records without a free reroll.
  The 9 records with a free reroll are not covered.
- **No effect in the late horizon (inferred):** `sets.bosses_used`. At Ante 8 only showdown bosses are eligible
  (`jd:select.rs:161-200`), and none is used before Ante 8. The map must still list every boss key, or `get_new_boss`
  panics (`jd:select.rs:180-182`).

**Fields that can make a state unscorable under 6.1** ("a state whose required effect depends on an unreconstructable
flag or private history"):
- the hand size after an Ectoplasm (`ecto_minus`; hand size follows Ectoplasm, **inferred** from the field names);
- `consumeable_usage` while Fortune Teller or Satellite is held, or is bought later;
- `last_tarot_planet` when an arm uses The Fool;
- `pool_flags` when an effect needs `gros_michel_extinct` (the plan declares the flags empty);
- the four targets when their joker is not held (the plan draws them);
- a free-reroll state, if `reroll_cost_increase` cannot be derived.

**State shapes in Phase 1** (`shapes_probe.out`): kind a shop 58,358, kind a pack opened from a shop 3,239, kind b
14,973, kind c 27,434. **No pack opened by a tag** (no kind a row with phase `pack_opening` and no visit). Every first
anchor of the 8 roster rules is a shop-phase row of kind a, b or c. K12's anchors are kind a non-exit rows only
(`anchor_shapes_probe.out`).

**A naive public-only rebuild imports.** One early kind c state of the smoke game imported, with legal `BuyAndUse`,
`BuyCard`, `NextRound`, `Reroll` and `SellCard` (`smoke_probe.out`). The rebuild laid the public paths over a fresh
Red Deck run and set `next_sort_id` above every sort id. The same rebuild imported on all 87 late full-board Round 24
states (`public_rebuild_probe.out`).

## 2. RR78's rule R and the bare-Game adapter (plan 6.2)

**Where each piece lives** (`scripts/replacement_rule.py` unless noted):

| Piece | Location | Input source |
|---|---|---|
| frozen constants: margin 0.15, z 2.33, 32 samples, reserve 25 | `Config`, `:89-97` | constant |
| RR constants: 5 rerolls, floor max(25, interest_cap) | `RRConfig`, `:1312-1318`; `rr_floor`, `:1369` | snapshot |
| frozen RR78 identity and digest | `rr78_config`, `:1354`; scope `ANTES_78`, `:82` | constant |
| `evaluate` (slot test, no_offer, gate J, Stone, pairs, estimator, preflight, ranking) | `:435-558` | snapshot plus `sellable`, `hidden`, `owns_stone`, `deal`, `visit` |
| slot test | `slots = game.joker_slots`, `:448`, `:456-457` | **hidden field** |
| Negative offers skipped | `:470-471` | snapshot |
| pair eligibility: class, Eternal, Negative sale, affordability, $25 reserve, Stone | `ineligible`, `:374-388` | snapshot (`spendable_dollars` reads `bankrupt_at`, `rust_shop_state.py:234-236`) |
| estimator seed | `Estimator(d, deal, visit)` seeds `deal*100 + visit`, `:282`; draws `:293-306` | `deal`, `visit` |
| estimator reads | `game.hand_size` (`:301`), `probabilities_normal` (`:347`), blind chips from `round_resets`, `modifiers`, `starting_params` (`:253-255`) | **hidden fields** |
| two-leg check on a throwaway copy | `preflight`, `:391-410` (from dict, `SellCard`, `BuyCard` by sort id) | snapshot |
| RR78 loop, stop order | `fire_rr`, `:1487-1545`: outcome not in (no_pass, no_offer) gives "outcome"; preflight or scorer failure gives "failure"; `no_offer_guard` gives "guard"; else `reroll_stop` | snapshot plus wrapper |
| `reroll_stop` (cash_joker, cap5, illegal, floor) | `:1389-1405`; `cash_held`, `:1379` | snapshot plus reroll legality |
| gate J, Stone | `pv.gate_j`, `pv.owns_stone` (`scripts/public_view.py:143-144`, `:162-164`); `STONE_SUPPRESS` (`:45`) | the `Game` only |
| live reroll and trade | `reroll`, `:1408-1470`; `execute`, `:567-613` | **wrapper**: table, base mask, `env.step`, step caps |

**Inputs that come from the wrapper.**
- `sellable`: table entries of type SellJoker on the base mask (`:1505`).
- Reroll legality: the table's Reroll entry on the base mask (`:1533-1534`).
- `rw.action_table`, `rw.env.action_masks()`, `env.step`, and the `RunWrapper` step counters, which `reroll` and
  `execute` assert.
- The live call: `rao.fire_rr(env, rw, seed, steps, len(ctrl.visits), ...)` (`scripts/rust_scripted_shop.py:2171`).
  So the estimator seed is the deal and the visit ordinal `len(ctrl.visits)`.

**What the adapter must replace.**
- `sellable` from `SellCard(area='jokers')`: `r_bare.py` and `r_seed.py` already do it.
- Reroll legality from a `Reroll` legal action.
- Steps as `Reroll()`, `SellCard(area='jokers', card_index=i)` and `BuyCard(shop_index=k)`
  (`jackdaw.engine.actions`). The smoke probe used these to reproduce the recorded hashes.
- Everything else (`evaluate`, `reroll_stop`, `no_offer_guard`, `preflight`, `ineligible`) is pure over the snapshot
  and runs unchanged on `g.to_dict()`.

**The surrogate seed fits.** The first 8 bytes of SHA-256 give a 63-bit integer. `x*100 + visit` is 70 bits, and
`np.random.default_rng` accepts it (checked inline).

**Probe results on a bare `Game`.**
- `r_bare.out`: 87 states, 0 errors.
- `r_seed.out`: 87 of 87 equal raw versus sanitized under the recorded seed, and 52 of 87 under deal + 7.
- New, `public_rebuild_probe.out` (same 87 states):
  - public paths over fresh-run defaults: R exact 82, R outcome 83, AO order 87;
  - plus 14 game-level fields copied back: 86, 87, 87;
  - plus `consumeable_usage` and `last_tarot_planet` as well: 86, 87, 87.
- `public_rebuild_residual.out`: the one remaining difference (deal 952002, visit 13) had the same outcome and chosen
  pair. Only copying `current_round.idol_card` back restored it: an Idol offer's post-trade score depends on the hidden
  Idol target.

## 3. Replay fixtures and the 20-firing gate (plan 3.2 item 6, 6.2)

- **Writer.** `Capture.before_rr` stores a fixture when the visit is an anchor. It holds the schema, copy, deal,
  visit, step, the anchor row, `pre_hash = game.state_hash()` and the decision snapshot (`round32_capture.py:636-646`).
  `after_rr` adds the firing key, stop, reroll count and `helper_trace` (`:707-709`).
- **Checker.** `round32_check._compare_fixtures` checks the anchor's step, stop and reroll count, the snapshot's hash,
  and equality with the rebuilt fixture (`round32_check.py:770-804`).
- **Files.** `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac/capture/fixtures/`: 6 files, one per
  anchor game, 20 fixtures, matching all 20 anchors of `lists/rr78_replay20.tsv` with none extra
  (`fixtures_schema.out`).
- **Format.**
  - Fixture keys: `anchor, copy, deal, firing, helper_trace, pre_hash, rerolls, schema, snapshot, step, stop, visit`.
  - `helper_trace` entries: `card_sids, cards, entity, entity_key, entity_sid, hash_after, index, rule, step,
    trace_index, type`.
  - The snapshot has the full canonical top level, rng included.
- **R evaluations are not in the fixtures.** They are in the game's records: `rr_firings[*].evals[k]` (`k, outcome,
  next, rerolls_before, pairs, decision_row, eval`) and `r_pairs` (`i, slot, sell_key, sell_sid, buy_key, buy_sid,
  cost, sell_value, a, status, passes, mean_old, mean_new, wins, r, lb`; `round32_capture.py:666-705`, `:768`).
  - Across the 20 anchor firings: 49 evaluations, 29 reaching the estimator (`eval.current_attempt`) and 5 trades
    (`next == "trade"`), equal to the plan.
  - All 49 evaluations name a decision row: kind a at k = 0, kind b at k >= 1, each with a `public_ref`.
  - So Check 2's inputs exist.
- **What a checker needs.**
  - Check 1: the fixture (snapshot, `pre_hash`, `helper_trace`), the deal and visit, and the adapter.
  - Check 2: the 49 decision rows' public artifacts, the reconstruction map, `rr_firings` and `r_pairs`.
- **Check 1's stepping mechanism works.** On the disclosed smoke copy of 980607 copy 1 (13 of the 20 anchors, fix C
  head), `from_dict(snapshot)` matched `pre_hash` 13 of 13, and re-stepping each recorded helper action matched
  `hash_after` 24 of 24 (`smoke_probe.out`). This replays recorded actions only. It is not the gate, which also needs
  the adapter to choose the same actions. I did not open the production fixtures' contents.

## 4. P32 and S32 (plan 6.3)

**Preview-best-play** (`round24_clear.policy_step`, `scripts/round24_clear.py:75-93`):
- Previews every 1-5-card combo that contains The Bell's forced card.
- Each preview runs on `game_from_dict(reseed(e, preview_seed))`. `reseed` swaps only `rng` and `run.seed`
  (`:39-43`), so the preview copy keeps the simulated deck order.
- Plays the best combo (ties: fewer cards, then first) when it clears the rest, no discard is left, or best x hands
  left reaches the rest. Otherwise it discards up to 5 cards outside the best combo, lowest rank first.
- `play_round` runs up to 60 steps to `round_eval` or `game_over` and flags a Mr. Bones save (`:96-116`).
- `enter` steps `NextRound` then `SelectBlind` (`:60-72`).
- `Game.preview_play` steps a clone with the copy's own RNG (`game.py:334-342`).
- No face-down handling exists. No code reorders the unseen deck for a preview.

**Bare-Game hand play.** `PlayHand(card_indices=...)` and `Discard(card_indices=...)` (`round24_clear.py:112`).

**S32 and later shops, by engine action:**

| Step | Action | Notes |
|---|---|---|
| cash out | `CashOut()` at `round_eval` | no existing chain from a cleared blind through a shop |
| buy a joker | `BuyCard(shop_index=k)` | `shop_jokers` also holds Tarot and Planet offers. Filter on `center` starting `j_`, while `len(jokers) < joker_slots` |
| AO v1 | `SwapJokersLeft(idx)` | section 6 |
| next blind | `NextRound()`, then `SelectBlind()` | P32 never skips |

`phase0_code.md` C6 already noted that no named public shop policy exists. Round 24 never cashed out or entered a
shop. The rule arms' own steps need engine actions too:
- K1 use: `UseConsumable`, or `BuyAndUse(shop_index)`;
- K2, K5, K7 and K9 open and pick: `OpenBooster`, `PickPackCard(card_index, target_indices)`, `SkipPack`;
- K11: `RedeemVoucher(card_index)`;
- K4's held Tarot: `UseConsumable(card_index, target_indices)`.

**Selectors on a bare Game.** `round32_rules.legal_tuples` and `entity_legal` read the captured row's `targeting`
facts: type, entity and card masks and `consumable_target_info` (`scripts/round32_rules.py:207-261`). A bare `Game`
has `_core.Game.consumable_target_info` and `default_targets`. It also has `action_mask`, which is `&mut`
(`phase0_code.md` C2) but harmless on a simulation copy. No bare-Game source of those facts exists yet.

## 5. Targets, frames and weights (plan 6.4, 6.5)

- **`phase1_result_v2.json.gz` schema.**
  - `table[rule].windows[window]` holds `games[]` with `copy, deal, anchors` (next-blind cell ordinals 0-23),
    `exists, first` (the decision key `[step, order, kind]`), `possible_first` and `blocked`.
  - It also holds `cells{cell: {lower, upper}}`, `winners{certain, possible}`, `w1`, `roster`, `gate`, `status` and
    `reason`.
  - `rules[rule].prefix` holds `k`, `non_arrival_weight` and the deal lists.
- **Labels** come from `lists/sample.tsv` (`end_cell, won, a8_boss_arrival, design_weight`). The code is in
  `round32_rules.py`: `terminal_cell` (`:518-523`), `horizon` (`:508-510`), `loss_cell` (`:754-755`), `unit`
  (`:892-925`), `conversion_table` (`:730-744`).
- **Reproduction** (`frames_probe.out`). For all 8 late rules:
  - every exposed game's first anchor is settled to one row and one cell (`anchor_shapes_probe.out`);
  - the loss frame, clear frame and winner reserve equal the roster under every reading tried (settled, certain or
    possible exposure; minimum or every anchor);
  - all four slot columns equal the roster under Sol r2's stated method (75 equal shares, rule-id order, remainders
    and released slots redistributed, the reserve first within the clear quota);
  - `prefix.k` is 500 with non-arrival weight 2.0 for every roster rule, and `sample.tsv`'s `design_weight` is 1 for
    arrivals and 2 otherwise.
- **Not reproducible against a frozen reference.** Stratum quotas (copy x cell), the minimum-allocation cycling for
  K1 and K9, largest-remainder ties, inclusion probabilities and the hash-string encodings. The roster freezes only
  rule-level totals.
- **AUC multiplicity.** The (copy, deal, target, label) unit can be counted across the 8 frames from the same inputs.

## 6. AO v1 on a bare Game

- **Entry points** (`scripts/joker_order_rule.py`): `board_ctx` (`:178-189`), `classify` (`:192-215`), `noop_reason`
  (`:218-231`), `target` (`:290`), `swap_plan` (`:300`), `in_scope` (Antes 3-8, `:53`, `:330-331`).
- **`fire`** (`:356-399`) needs `env` and `rw` and asserts no face-down joker (`:362-363`). `ao_bare.py` used the pure
  functions and stepped `SwapJokersLeft(idx)` on a bare `Game`: 254 of 254 reorderable boards reached the target.
- **AO reads hidden fields.** `board_ctx` reads `consumeable_usage.totals.tarot` (Fortune Teller's value) and
  `game.starting_deck_size`. AO's order matched in 87 of 87 under the public-only rebuild
  (`public_rebuild_probe.out`).
- **AO is required.** AGENTS.md "Joker reorder: never drop it", and plan 6.2 (`round32_plan.md:404-407`).

## 7. Timing (plan 6.6)

- **Measured on the Mac, Phase 1** (`rr_timing_probe.out`; worker-seconds at W = 12, pooled over 1,655 games and
  14,613 firings): RR78 costs 0.311 s per firing, 0.154 s per R evaluation and 0.271 s per evaluation that reached the
  estimator. Source: the per-game `rr_seconds` (`replacement_rule.py:1590`). The capture drops per-evaluation
  `seconds` (`round32_capture.py:767`).
- **Round 24** (`round24/results/results.md:15`): 21.9 and 19.1 Mac core-seconds per exit (56.4 on Linux) for about
  12 x 32 + 4 x 256 one-blind rounds per exit (`round24/facts2_plan.md:134-135`). That is about 0.014 Mac s per round
  (**inferred**).
- **Rough forecast, all inferred.** Per state at D = 256, 2 arms x 2 banks x 256 draws:
  - RR78 about 320 s at one firing per draw and arm;
  - P32's blinds at about 6 x 1,024 x 0.014 s, about 86 s.
  - About 400 s per state.
- **Budget, inferred.** The cap is 6 active Mac hours. At 12 workers, 0.8 of the cap is about 207,000 worker-seconds.
  Distinct states are at most 1,200 (fewer where clear pairs share a state). D = 64 looks likely.
- No per-state timing exists yet. The plan's own timing step is the measurement.

## 8. Gaps needing an amendment

Each gap is ambiguous or silent frozen text that could change a score, a status or a gate. G1-G4 are the large ones.

**G1. Game-level parameters outside the public allowlist.**
- *Clause.* Section 2 public state (`round32_plan.md:74-78`); 3.2 item 4 "Scoring uses the public part and the
  declared control descriptor"; 6.1 "private simulator fields are rebuilt from public state and fixed defaults".
- *Facts.* `hand_size`, `joker_slots`, `bankrupt_at`, `round_resets.hands` and `discards`, `interest_amount` and
  `probabilities_normal` differ from the default in up to 8,080 records (section 1). R reads several of them (section
  2). Dropping them moved R's outcome on 4 of 87 states. The decision rows carry `joker_slots`, `consumable_slots` and
  `interest_amount` (`round32_capture.py:559-562`), but not `hand_size`, `hands`, `discards` or `bankrupt_at`.
- *Readings.*
  - (a) Derive each field from the board and vouchers by a frozen formula, and mark a state unscorable where history
    enters (Ectoplasm: 41 records, 1 game).
  - (b) Treat the parameters the player sees (hand size, hands, discards, slots) as public, carried in the control
    descriptor from the capture.
  - (c) Derive as in (a). A checker, never the scorer, then confirms derived equals hidden on every sampled state, and
    a mismatch makes that state unscorable.
- *The text favours (a).* "Rebuilt from public state" is literal, but the text gives no formula, and (a) and (b)
  differ wherever a formula is wrong. Recommend (c).

**G2. Private consumable history.**
- *Clause.* 6.1 "required effect depends on ... private history is unscorable".
- *Facts.* Fortune Teller's mult, Satellite's money and AO's Fortune Teller value read `consumeable_usage`. The Fool
  reads `last_tarot_planet` (section 1). Fortune Teller or Satellite is held in 918 records (38 games). S32 can buy
  either one later.
- *Readings.*
  - (a) Unscorable when either joker is held at the anchor, or is bought in the horizon, or an arm uses The Fool.
  - (b) Rebuild usage as empty and declare the approximation, as the plan does for pool flags.
  - (c) Carry the joker's displayed value as public while it is held, as section 2 does for the four targets.
- *The text favours (a)* for a recorded Fool use. "Required effect" is undefined for a held Fortune Teller, which
  changes every hand's score.

**G3. Check 2 against the reconstruction.**
- *Clause.* 6.2 Check 2: "from the reconstructed public state ... the same R evaluation (outcome, eligible pairs,
  chosen pair)" (`round32_plan.md:386-391`).
- *Facts.* R's result depends on G1's fields, G2's usage and the drawn targets (section 2, the residual probe). The
  text does not say what happens when one of the 49 states is unscorable under the map, or when a drawn target changes
  pair statistics without changing the three compared items.
- *Readings for an unscorable state.* The gate fails; the gate is incomplete; or that evaluation is excluded and
  reported.
- *Readings for statistics.* Compare only the three named items, or also each pair's statistics.
- *The text favours* the three named items only, and is silent on unscorable states. This is the plan's single point
  of failure (`round32_plan.md:394-397`), so the rule should be frozen before the gate runs.

**G4. Treatment when the recorded first decision is refused outside RR78.**
- *Clause.* 6.2 first bullet: treatment "then attempts the recorded first decision if that action remains legal and
  affordable"; "A refusal of a required control action makes the draw unsupported"; "The table reports how often the
  treatment cannot execute the subsequent baseline action" (`round32_plan.md:311-316`).
- *Readings.*
  - (a) Skip the refused action and continue with the arm's V (S32 and then the exit sequence, or the pack's return
    phase).
  - (b) Treat the draw as unsupported.
- *The text favours (a).* Only a control refusal is named unsupported, and a treatment refusal is counted, not
  dropped. A one-line confirmation would settle it, because (b) would drop the treatment's most affected draws.

**Smaller gaps that change a score or a status.** The plan does not delegate P32's text or section 7 to a pre-run
artifact, so each of these needs an amendment or a recorded one-line ruling.

**G5. The face-down rule** (6.3, `round32_plan.md:414-416`).
- *Clause.* "The first legal play tuple in displayed position order, ordered first by tuple length".
- *Readings.* Ascending length, which plays one card at position 0, or descending length.
- *Why it matters.* Several late bosses turn cards face down, as read in the engine (section 11.3): Amber Acorn, an
  Ante 8 showdown boss, turns the jokers face down, and The House, The Wheel, The Mark and The Fish turn hand cards face
  down. Under the ascending reading, such hands are played one card at a time in both
  arms, which drives many Ante 8 Boss draws to a loss.
- *The text favours ascending.* Freeze it and report the share of face-down decisions, since AUC validation is where it
  shows.

**G6. Clear and Mr. Bones** (6.4, `round32_plan.md:434-437`; the clause is at `:436`).
- *Clause.* "Earlier termination is a failed reach-and-clear."
- *Readings.* A Mr. Bones save at `round_eval` counts as a clear, or only chips at or above the target count.
- *Facts.* Round 24 counted `round_eval` as cleared and flagged a save (`round24_clear.py:107-110`). The archive's
  blinds beaten counts a save as beaten (**inferred**).
- *The text favours* `round_eval` as clear, which matches the archived labels the AUC compares against.

**G7. The per-round targets' draw** (6.1 "drawn from the analysis seed (suffix `:targets`)").
- *Readings.* The engine's own round-end reset rule on the rebuilt pool, or a uniform draw over ranks and suits.
- *Why it matters.* The drawn Idol target alone moved R's pair statistics on one of 87 states (section 2). It also
  sets the score of an Idol, Mail-In Rebate, Ancient Joker or Castle bought by S32 before the next reset.
- *The text favours* the engine's rule, because 6.1 asks for fields rebuilt "as the engine supports".

**G8. Unsupported shapes in the build gate** (6.1 "on fixtures of each shape").
- *Facts.* Phase 1 has no tag-pack state. No roster anchor is a pack state (section 1).
- *Readings.* Build and test all three shapes with synthetic fixtures, or test the shop shape and fail closed
  ("unsupported") on the other two.
- *The text favours* all three. Failing closed changes nothing for the 8 roster rules, because their anchors are all
  shop states. A ruling avoids building two unused shapes.

**G9. Free-reroll states** (6.1). `reroll_cost_increase` is not derivable from the public part while a free reroll is
available. That covers 408 records in 81 games. Section 11.4 narrows it to 6 records (Chaos the Clown is the source,
`jd:flow.rs:99`).
- *Readings.* Derive the increase from the visit's recorded reroll count (records, not public), or mark the state
  unscorable.
- *The text favours* unscorable ("private history"). That moves status mass, so a ruling is needed.

**G10. Winner risk when the Ante 8 Boss cell is not validated** (6.4 and section 7, `round32_plan.md:451-453`,
`:523-524`).
- *Clause.* E is recomputed "on each rule's validated cells". W counts "every winner without a usable estimate as a
  full loss". The text does not say whether an unvalidated Ante 8 Boss cell makes a sampled winner's estimate unusable.
- *Readings.* (a) A scored winner's Ante 8 Boss change is usable whatever the AUC says. (b) It is unusable, so every
  winner counts as a full loss.
- *Why it matters.* Five roster rules get clear observations only at the Ante 8 Boss (`phase2_roster.md`), so this cell
  decides their validation, and under (b) it also decides W.
- *The text is silent.* (b) is the conservative reading.

**Section 7 also examined; these points are open but cannot change a status:**
- "E - W minus the harm over matched non-winner clears" (`round32_plan.md:525-526`). "Matched" is not defined
  anywhere. It is a reported readout only.
- Phase 2's deal-level intervals. A2 item 4 replaced the bootstrap only for Phase 1, so the plan text applies: resample
  deals with their copies, 2,000 draws, seed 32 (`round32_plan.md:93-94`). How strata and inclusion weights enter the
  resample is not stated. The intervals are reported, and the gates use E and the missing-data bounds.
- Direction when bank B's bounds straddle zero is covered by 6.5: "a gate stays unresolved when coverage can change the
  direction" (`round32_plan.md:489-490`). A bank B estimate of exactly zero has no stated sign. That is an edge case,
  and the conservative reading is "not matching".

## 9. Choices the plan delegates to the frozen map or the allocation and D logs

Each choice changes a draw, a sampled unit or D, but not the estimand, provided it is fixed and logged before scoring.
6.1 delegates the map, and 6.5 and 6.6 delegate the logs. No plan text change is needed.

- **M1. String encodings** of `round32-phase2-v1:<rule>:<copy>:<deal>:<target>:<label>` (rule "K1" or "1", copy 1-3
  or "s1", target as a cell name or ordinal, label words) and the rank direction. The text favours ascending, as in
  `sample.tsv`. The same applies to `round32-p2-<bank>:<draw>` and `round32-rr78-v1:<bank>:<draw>` (bank "A" or "a",
  draw 0- or 1-based).
- **M2. Analysis-seed derivations:** the deck-order generator, the per-decision preview seed (Round 24 used
  `<seed>/P<t>`, `round24_clear.py:111`), and the engine run seed string. Import refuses a `rng.seed` that differs
  from `run.seed` (`jd:snapshot.rs:1306`).
- **M3. Canonical sort-id assignment and reference rebinding.** It must depend only on public data. It feeds every
  later shuffle (`jd:area.rs:1230-1240`) and R's chosen-pair identities in Check 2.
- **M4. The preview copy's unseen-deck reorder.** 6.3 requires it, and Round 24's `policy_step` does not do it. Port
  `policy_step` with a reorder. The plan's choice-invariance test covers this.
- **M5. Stratum allocation details** with no frozen reference:
  - largest-remainder ties;
  - "design-weighted size" (the sum of design weights in the stratum);
  - inclusion probability n/N within a stratum;
  - the reserve's m = min(M, clear quota), the reading the roster's numbers imply.

  Sol r2's one stratum-level statement, 15 ordinary clear strata each for K1 and K9, reproduces
  (`frames_probe.out`).
- **M6. The timing order and the forecast.**
  - "The first 20 distinct states in the frozen sampling order": no cross-rule order is defined. Use, for example, the
    rule-id order, then the hash rank.
  - The forecast formula: a mean or an ante-weighted mean per state, times the distinct-state count, over W workers.
  - These set D.
- **M7. The control descriptor's contents.**
  - The worker needs the visit ordinal (R's seed is `x*100 + visit`), the recorded firing key, reroll count and next
    decision, the recorded action with its sort ids, the rule's candidate action, and the state shape.
  - The dispatcher list in 6.2 (`round32_plan.md:373-379`) names none of these.
  - The visit ordinal and reroll count come from the records, not the public part. They carry no deal identity.
  - If G1 is settled as (b), the game parameters go here too.
- **M8. Derived fields that are constant but not default.** On the smoke game, `game.first_shop_buffoon`, `game.round`,
  `game.hands_played`, `game.unused_discards`, `game.last_hand_played`, `current_round.hands_played` and
  `current_round.voucher` differ from a fresh run in every record (`smoke_probe.out` part d). `first_shop_buffoon`
  false would force a Buffoon pack into the next shop (`jd:shop.rs:166-167`). Derive it as true after the first shop.
  Derive `round` from the ante and blind, since the arm never skips (`phase0_data.md` D1). Derive the rest from the
  public part or fixed defaults, and list each in the map.

## 10. Engineering choices (cannot change a result)

- **E1.** The RR78 adapter: a bare-Game `fire_rr` that reuses `evaluate`, `reroll_stop`, `no_offer_guard`, `preflight`
  and `ineligible`, and steps engine actions (section 2). Plan 6.2 lists its tests.
- **E2.** A bare `isolation_state`. The existing one needs a `RunWrapper` (`rust_scripted_shop.py:1753-1764`). Phase 2
  checks the source artifact and the process RNG states (6.1).
- **E3.** A bare-Game source of the targeting facts for `round32_rules` resolvers, tested against Phase 1 rows (section
  4).
- **E4.** K1's use path: `BuyCard` then `UseConsumable`, or `BuyAndUse`. No effect difference is expected
  (**inferred**). Check one fixture.
- **E5.** `bosses_used` and `orbital_choices` take fresh-run defaults with every boss key present. They have no effect
  in the late horizon (**inferred**, section 1), and P32 never skips a blind.
- **E6.** `pool_flags` are empty, as declared. The only flag seen is `gros_michel_extinct`.
- **E7.** Process isolation for the worker: no access to `capture/` or `fixtures/`. The deal-identity invariance test
  is in 6.2.

**Moved out of engineering after review: S32's "affordable".** Plan 4.2 defines it as cost <= cash. The engine also lets
a Credit Card holder go into debt (`spendable_dollars` subtracts `bankrupt_at`, `rust_shop_state.py:234-236`).
`bankrupt_at` differs from the default in 162 games. Attributing that to Credit Card is **inferred**. The text is
explicit (4.2), so use it. The choice can change a later buy for those games, so the map should record it.

**Tags held in 3 games** (86 records): explained in section 11.1 (Diet Cola sales).

## Probes (`notes/decisions/rust_port/round32/facts/phase2/`)

| Script | Output | Reads |
|---|---|---|
| `fixtures_schema.py` | `fixtures_schema.out` | Phase 1 fixtures (keys and counts); records of the 6 anchor games (firing and eval keys, the 49/29/5 counts, decision-row links); one hidden and one public part (path names) |
| `smoke_probe.py` | `smoke_probe.out` | fix C smoke capture of 980607 copy 1 (disclosed): hidden-field variability, fixture re-step, naive rebuild |
| `derive_probe.py` | `derive_probe.out` | the same smoke game: three derivations, pool-flag key names |
| `shapes_probe.py` | `shapes_probe.out` | all 1,655 Phase 1 records files: kind, phase, visit of each decision row |
| `anchor_shapes_probe.py` | `anchor_shapes_probe.out` | `phase1_result_v2` late-window games for the 8 roster rules; their first-anchor rows' kind, phase, visit and proposal type |
| `frames_probe.py` | `frames_probe.out` | `phase1_result_v2` late-window games and prefix fields; `sample.tsv` labels and weights |
| `public_rebuild_probe.py` | `public_rebuild_probe.out` | 15 Round 24 copy-2 exit sidecars (87 states) |
| `public_rebuild_residual.py` | `public_rebuild_residual.out` | the same 87 states |
| `hidden_mass_probe.py` | `hidden_mass_probe.out` | all 1,655 Phase 1 public and hidden parts (pooled counts) |
| `rr_timing_probe.py` | `rr_timing_probe.out` | all 1,655 Phase 1 checkpoint rows: `rr_seconds`, `rr_firings`, `rr_evaluations`, `rr_current_attempts`, `seconds`, trace length |

Two inline one-off checks were not saved as scripts: the key walk of `phase1_result_v2.json.gz` and its per-game keys
(schema only), and the numpy seed check in section 2.

## Files read

- Plan and decisions: `round32_plan.md` (sections 0-12 in full); `round32/phase2_roster.md`, `amendment_A1.md`,
  `amendment_A2.md`, `disclosure_addendum.md`, `process_note_review_rounds.md`; `round32/facts/phase0_code.md`
  (summary, G1-G3, C2, C6, C7a, C7); `lists/rr78_replay20.tsv` (all columns but `firing_stop` printed, which the plan
  also lists); `lists/sample.tsv` (header; labels read by probes).
- `advisor/round32_phase1_sol_r2.md` lines 15, 17, 27-33 and 45-47. Line 15 printed K13 exposed copy-deal counts by
  window, which go beyond the roster. They are recorded here and not repeated.
- `round24/results/results.md` lines 10-20; `round24/facts2_plan.md` lines 130-140.
- `round32/facts/phase0_data.md`: a grep for timing lines (38, 417, 425-429).
- `scripts/rust_shop_panel.py` (329, 407), `scripts/balatro_wrappers.py` (`engine_provenance`), `scripts/shop25_check.py`
  (grep for `rr_seconds`), `tests/test_rs_support.py` (267), `notes/decisions/disk/move_home.md` (grep for the venv).
- Probe scripts: `facts/r_bare.py`, `r_seed.py`, `ao_bare.py`, `rr78_replay_list.py`, and the heads of `r_bare.out`
  and `r_seed.out`.
- Code: `scripts/round32_capture.py` (1-175, 355-395, 397-490, 492-766, 905-998); `round32_check.py` (outline,
  770-853); `round32_rules.py` (outline, 201-262, 487-625, 730-790, 892-935); `round32_phase1.py` (outline, 133-140);
  `replacement_rule.py` (80-140, 200-642, 1300-1560); `rust_scripted_shop.py` (132, 1470-1500, 1753-1770, 2150-2275);
  `round24_clear.py` (1-140); `joker_order_rule.py` (outline, 178-232, 330-399); `public_view.py` (45, 143-178);
  `rust_score.py` (161-163, 994-1023, 1107-1125); `rust_shop_state.py` (228-246).
- jackdaw wheel: `jackdaw/core/game.py` (69-200, 320-345); `jackdaw._core` symbol list; `jackdaw.engine.actions`
  dataclasses.
- jackdaw source (`crates/jackdaw-core/src`): `snapshot.rs` (620-700, 750-765, 803-981 and grep hits), `select.rs`
  (160-200), `area.rs` (1220-1240), `flow.rs` (132-180), `packs.rs` (325-340), `cards.rs` (136-146, 200-232, 395-410),
  `round.rs` (365-382), `joker/batch_e.rs` (78-92), and grep hits in `consumables.rs`, `shop.rs`, `tags.rs`,
  `game.rs`, `legal.rs`.
- Phase 1 data (`~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac/`), only as the probes above list:
  - fixtures: keys and counts, not contents;
  - records: the 6 anchor games' firing records; every game's decision rows (kind, phase, visit), and the roster
    rules' first-anchor rows (proposal type);
  - public and hidden parts of every game: pooled field-deviation counts;
  - checkpoint rows: the timing fields only.
- `round32/results/phase1_result_v2.json.gz`: schema; late-window `games` and `prefix` for the 8 roster rules.
- Saved smoke `saved_smokes/round32_fixc_smoke/walk13/on/capture/` (980607 copy 1).
- Round 24 exit sidecars `archive/round24/replay_c2/exits/` (first 15 files).

## 11. Follow-ups (before A3)

Added 25 Nov 2026 at the coordinator's request, under the same rules. New probes are `tags_probe.py`,
`reroll_increase_probe.py` and `continuation_probe.py` in `facts/phase2/`, with their `.out` files.

**11.1 Tags in 3 games: a Diet Cola sale, not a skip.**
- *Sources.* The engine creates a tag in three places:
  - a blind skip, which also adds 1 to `game.skips` (`jd:select.rs:80-89`);
  - selling Diet Cola, which queues a Double Tag (`jd:joker/batch_e.rs:114-120`);
  - the Anaglyph Deck after a boss (`jd:tags.rs:325-332`), which is not in play on Red Deck.
- *The three games.* 980272 copy 1, 980387 copy 1 and 980425 copy 3 hold only `tag_double`. Each has `game.skips` 0 in
  every record and exactly one Diet Cola sale in its event stream (`tags_probe.out`).
- *M8's premise holds.* Hidden `game.round` equals the next-blind ordinal (1-24) minus 1 in all 104,004 Phase 1
  records, these three games included. The next-blind ordinal comes from the public `round_resets.ante` and
  `round_resets.blind_states` (`round32_capture.next_blind_of`, `:413-423`). No other public field is needed.
- *Held Double Tag.* It is public (`tags`). Under P32 no tag is ever gained, so it never fires.

**11.2 One continuation on a public-only rebuild: every step is legal, and no derived field bit.**
- *Setup* (`continuation_probe.py`). The disclosed smoke game, copy 1 of 980607, fix C capture. The kind c shop exit
  of each of Antes 4-8 (5 states) is rebuilt from its public part only, over a fresh Red Deck run, with the derivations
  in the script's docstring:
  - `hand_size`, `round_resets.hands` and `discards`, `bankrupt_at`, `interest_amount` and `probabilities_normal`
    follow `add_to_deck` (`jd:cards.rs:94-135`);
  - `joker_slots` and `consumable_slots` are the base plus Negative cards (`jd:cards.rs:136-144`);
  - `round`, `first_shop_buffoon`, `hands_played`, `current_round.voucher`, `reroll_cost_increase` and
    `sets.used_jokers` as in M8 and section 1.
- *Comparison.* The same chain ran on the hidden-reassembled state of each record. Both got the same fresh RNG and
  the same deck order, so any difference comes from hidden fields.
- *Derived equals hidden* in all 5 states for these fields: `round`, `first_shop_buffoon`, `hands_played`,
  `hand_size`, `joker_slots`, `consumable_slots`, `bankrupt_at`, `interest_amount`, `probabilities_normal`,
  `round_resets.{hands, discards, blind_ante, reroll_cost}`, `current_round.{voucher, reroll_cost_increase}`,
  `sets.used_jokers`.
- *Not derived and left at the fresh default:* `game.unused_discards`, `game.last_hand_played`,
  `current_round.hands_played`, and in 4 of 5 states `current_round.most_played_poker_hand`.
- *Chain.* NextRound, SelectBlind, the blind under `round24_clear.policy_step` (1-2 plays, cleared every time),
  CashOut, one S32-like shop, NextRound, then SelectBlind legal. Every step was legal in all 10 runs. At Ante 4 the
  board had a free slot and S32 bought a joker.
- *No difference.* The rebuilt and hidden runs gave the same phase, dollars, round, dealt hand size, hands and
  discards left, joker count, shelf (boosters, voucher, jokers), blind and `first_shop_buffoon` after every step
  (`continuation_probe.out`, `continuation_probe_antes.out`). So no forced Buffoon pack, no wrong hand count and no
  wrong voucher appeared.
- *Why the non-derived fields did not bite, from the source.* `unused_discards` feeds only the Garbage Tag
  (`jd:tags.rs:155`, `jd:round.rs:42`). `last_hand_played` feeds only a Blue Seal's Planet at round end
  (`jd:event.rs:313`), and a hand is always played before that.
- *Limits.*
  - One game. No Ectoplasm, Fortune Teller or Satellite was on the board.
  - The next shop was in the same ante, so a new ante's voucher draw was not exercised.
  - Only the fields above were compared, not whole states.

**11.3 Face-down sources, read in the engine (replaces G5's inferred list).**
- *Jokers.* Amber Acorn flips every joker face down when the blind is set, if the board is not empty
  (`jd:blind.rs:135-140`). Defeating the blind flips them back (`jd:blind.rs:543-549`). Amber Acorn is a showdown
  boss, so it can appear only at Ante 8 (`jd:select.rs:172-176`).
- *Hand cards.* `stay_flipped` decides it for each card drawn to the hand (`jd:blind.rs:439-468`; called at
  `jd:flow.rs:223` and `:303-316`), and only while the boss is active, not disabled (`jd:blind.rs:67-72`):
  - The Wheel: each card with probability `probabilities_normal / 7`;
  - The House: every card drawn before the first hand or discard;
  - The Mark: face cards, with Pareidolia counting every card;
  - The Fish: cards drawn after the first hand (`blind.prepped`);
  - the `flipped_cards` challenge modifier, which Red Deck does not set.
- *Deck and discard* are face down by area (`jd:area.rs:250-253`). That is not a public-view issue: the plan's pool is
  an unordered multiset.
- *Other.* The only other `Facing::Back` writer outside snapshot import is card creation into the deck
  (`jd:run.rs:858-864`). No joker or consumable flips cards.
- *Consequence for R.* `pv.gate_j` (a face-down joker) can trigger only under Amber Acorn, and
  only during the blind, never in a shop.

**11.4 G9: the reroll-cost increase is zero at shop entry.**
- *Engine.*
  - `new_round_body` sets `reroll_cost_increase = 0` at every blind start (`jd:flow.rs:86-100`).
  - The only increment is in `calculate_reroll_cost` with `skip_increment` false (`jd:cards.rs:402-421`).
  - The only caller passing false is a reroll that used no free reroll (`reroll_body`, `jd:shop.rs:208-212`).
  - Nothing rerolls between blind start and shop entry, so the increase is 0 when a shop visit starts.
- *How it can be positive while a free reroll shows.* Free rerolls are spent before paid ones (`jd:shop.rs:210-211`).
  So `free_rerolls > 0` with a positive increase needs a Chaos the Clown gained after a paid reroll in the same visit
  (`jd:cards.rs:116-119`).
- *Counts* (`reroll_increase_probe.out`, all 104,004 records):
  - Without a free reroll, `increase = reroll_cost - base` holds in 103,596 of 103,596 records.
  - With a free reroll, the increase is 0 in 402 records: 244 at visit entry (68 games) and 158 mid-visit (77 games).
  - It is positive in 6 records (6 games), all mid-visit.
  - No visit-entry record has a positive increase.
- *Revised G9.* The rule "0 while a free reroll shows" is exact except in those 6 mid-visit records. They are
  derivable only from the visit's recorded paid-reroll count (records, not public), or must be marked unscorable.

## 12. Sizing A3 item 2's Fortune Teller clause (Round 24 only)

Added 25 Nov 2026 at the coordinator's request, under the A3 v3 item 1 firewall. The probe
`facts/phase2/ft_clause_probe.py` (output `ft_clause_probe.out`) reads only the Round 24 development states:
`archive/round24/replay_{952000,c2,c3}/exits/`, 1,350 games (3 copies x 450 deals, 952000-952449) and 8,764 shop
exits. It opens no Phase 1 production, smoke or fixture state and no `rr78_replay20` firing record.

**How this data differs from Phase 2.** The Round 24 arm is LH2RAOa4. It runs R once per exit at k = 0, in Antes 4-6
only, with no RR78 rerolls. So every count below is per k = 0 R evaluation in Antes 4-6. Ante 7-8 figures are
extrapolations.

**12.1 Base rate** (Part 1; FT = Fortune Teller, SAT = Satellite).

| Ante | R evaluations | FT on board | SAT on board | FT offered | FT in an eligible pair | Any clause |
|---|---:|---:|---:|---:|---:|---:|
| 4 | 3,573 | 43 | 0 | 60 | 51 | 94 (2.63%) |
| 5 | 3,119 | 34 | 3 | 49 | 41 | 78 (2.50%) |
| 6 | 2,072 | 21 | 0 | 34 | 34 | 55 (2.65%) |
| all | 8,764 | 98 (1.12%) | 3 (0.03%) | 143 | 126 (1.44%) | 227 (2.59%) |

- *Definitions.* "FT in an eligible pair" means R reaches its pairs and some pair that passes `ineligible` buys FT,
  using the exit's recorded sellable set. That is an R trial on a board holding FT. "Any clause" means FT or SAT is on
  the board, or FT is in an eligible pair.
- *Reached the estimator* (Part 3, from the recorded `r_row.current_attempt`): all 126 FT-pair exits, 55 of the 98
  FT-on-board exits, and none of the 3 SAT exits.
- *Trial rate.* An R trial on a board holding FT happens at 126 + 55 = 181 exits, 2.07% per evaluation. The two sets
  are disjoint in practice, since a held FT is not offered again (**inferred**).
- *Game level* (Part 4): 139 of 1,350 games (10.3%) have at least one clause exit. Games average 6.5 R evaluations.
- *By ante.* The rate is flat across Antes 4-6, from 2.50% to 2.65%.

**12.2 Effect at those 227 evaluations** (Part 2). R ran on three states each:
- raw: the captured snapshot;
- A: the public part over a fresh run, the 14 game-level fields copied back, and `consumeable_usage` empty, as A3
  initializes it;
- B: A plus the hidden `consumeable_usage` and `last_tarot_planet`.

Results:
- *Decisions.* A and B gave the same outcome, the same eligible pair set, the same chosen pair and the same next step
  in 227 of 227. Both also equal raw in 227 of 227.
- *Pair statistics* differed in 13 of 227 evaluations, all of them FT-pair cases where a Tarot had been used before
  (Part 3: 13 of 126 FT-pair exits had a Tarot used; 0 of 98 FT-on-board exits did). Only the pairs that buy FT moved.
  - With usage empty, their mean score after the trade is 3% to 45% lower. For example, at deal 952045, visit 16,
    selling Fibonacci for FT scores 1,343.9 with usage empty and 2,182.1 with the hidden usage.
  - All 13 were `no_pass` under both A and B, and those pairs were `fail` both ways (`ft_clause_probe.out`).
- *FT on the board did not matter here.* No FT-on-board exit had a Tarot used, so its Fortune Teller added 0 mult in
  both states.
- *Conclusion for this data.* Leaving `consumeable_usage` empty never changed an R decision. A3's clause turns these
  evaluations into missing mass whose decisions in fact matched. In this arm the clause costs coverage without
  removing an observed error.

**12.3 What that implies for Phase 2 (inferred).**
- *Chance that the 49-evaluation replay gate holds at least one clause evaluation.* The formula is 1 - (1 - p)^n.
  - Independent evaluations, n = 49: 72% at the clause rate (2.59%), 64% at the trial rate (2.07%), 51% at the
    FT-pair rate (1.44%).
  - Independence overstates this. The 49 evaluations come from 20 firings in 6 games (`lists/rr78_replay20.tsv`), and
    a board's Fortune Teller persists across k and across visits.
  - Treating the 20 firings as independent at the k = 0 clause rate gives 41%. Treating the 6 games as independent at
    the game-level rate (10.3%) gives 48%.
  - A range of about 40-50% is the better estimate. None of this reads the 20 firings themselves.
- *Share of Ante 7-8 shop-exit R evaluations lost as missing mass.*
  - The Antes 4-6 rate is flat, so about 2.6% per k = 0 evaluation, assuming the same arm mix. A state holding FT or
    SAT is unscorable outright (all draws missing).
  - FT in an eligible pair at k = 0 removes every draw of that pair, because the k = 0 shelf is fixed by the public
    state.
  - At k >= 1 the shelf is redrawn per draw, which adds roughly 1.4% per extra evaluation. Phase 1 averages 2.02
    evaluations per firing (`rr_timing_probe.out`: 29,586 / 14,613).
  - So about 2.6% + 1.0 x 1.4%, roughly 4% of Ante 7-8 firings, would carry clause mass.
  - Not counted: draws where an arm acquires FT or SAT later in the horizon (S32 buys), which the clause also stops.
- *A caveat on the arm.* The Round 24 arm used Tarots rarely: 0 of 98 FT boards had a Tarot used. Section 1 shows the
  Phase 1 baseline has a Tarot used in 4,969 of 104,004 records. So the decision-equality result in 12.2 may not carry
  over where FT and Tarot use coincide. The base rate in 12.1 depends on FT appearing, not on Tarot use.
