# Council round 2: review of the jackdaw Rust porting plan v2 (reviewer "Opus", Claude Opus 5.5)

9 Nov 2026, about 23:55-00:40 SGT. Brief: `notes/decisions/advisor/council_brief_r2.md`. Plan under review:
`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` v2 (cited as "plan:<line>"). Read-only: I edited no repo file except
this one. Probes ran on one core (`taskset -c 7`) at load 0.7-2.2. Game seeds: `OPUSR2A`-`OPUSR2E` only (no panel or
pilot seed). Probe scripts are in `/tmp/opus_r2/` and are quoted under "What I verified".

## Verdict

**AGREE WITH CHANGES.** v2 answers round 1 well. The exact bounds, the per-hand `NOPEEK` boards, the `from_dict` shop
boards, trajectory parity with pairing by seed, the full inventory and the three-round process are all right, and I checked
the main new claims (Eye and Mouth score 0 on Rust as Python does; Aura targets can be executed on 0.2.3; uv enforces the
wheel hash). I agree to freeze **once all six changes below are made** (objection 6 is a single coverage item). They are plan-text changes. None needs a new
design. Objections 1-3 are the ones that matter for the owner's one-to-one rule. Objections 4-6 make the stated design
implementable and its tests complete.

## Objections (numbered; evidence and the exact change)

### 1. The list of differences still holds three kinds of change the owner did not allow.

The owner allowed two kinds of difference: game-rule fixes that Rust jackdaw already has, and Aura targeting. v2 adds
more.

*(a) The table sampler (listed difference 2, plan:99-101) can be avoided.* 42404f6's `_subsample` is
`rng.choice(len(items), size=budget, replace=False)`, sorted (`py-42404f6 .../jackdaw/env/gymnasium_wrapper.py:72-78`), on
a `np.random.default_rng(seed)` created at `reset` (`:254`, unseeded `default_rng()` at `:238`). Upstream's Python-table
path calls the module-level `_subsample(items, budget, rng)` with `self._rng` (upstream `gymnasium_wrapper.py:95-97, 165,
168, 568-569`). The port controls both: its `_enumerate_actions` override (objection 5) calls a copy of 42404f6's
`_subsample` with a numpy generator, which `CompatGymEnv.reset` seeds as 42404f6 did. The subset is then the same for the
same call sequence. The sampler is upstream env code, not a game rule, so it is not an allowed difference.
**Change:** delete the sampler from listed difference 2. Reproduce 42404f6's subsampler and its seeding. Add a Stage 1 test:
on transferred states with oversized tables (hand size above 8, tables past 640), the table equals 42404f6's entry for
entry.

*(b) The encoder gate is wider than the owner's allowance (listed difference 4, plan:107-109).* "Every differing field
explained by an upstream change with its source line" accepts any upstream encoder edit, including pure encoding choices
such as normalisation, order and clipping. I asked for this list in round 1 (6b). On reflection, the gate as worded lets
through more than the rule allows. **Change:** a differing field passes only when (i) the game state itself differs because
of a listed rule fix, or (ii) the difference is an upstream fix of a wrong feature value, with its source line. Any other
difference is either reproduced on the project side to 42404f6's value (as the shop encoder sub-rows already are, plan:82)
or goes to the owner as one explicit question with the field list.

*(c) The three "listed residual" clauses contradict section 1.* plan:189 (shop tallies: "a listed residual with its
measured size"), plan:177-179 and 361-362 (Lucky at three Oops: "listed with its count") and plan:211-212 and 362
(`BoardSequence`: "lists the residual with its reproducer"). Section 1 says the list is complete and that "anything else is
a bug" (plan:91, 111-113). Sol raised the same point in round 1 (objection 8: "delete unauthorized listed-difference escape
hatches"). **Change:** a residual that cannot be made exact at a stage gate is **not** a council-listable difference. It
goes to the owner as one question: the case, its count on the parity inputs, its reproducer and the options. Until the
owner answers, it blocks the gate. Objections 2 and 4 give exact routes that should make these residuals unnecessary.

### 2. The policy rows for the lookahead and the discard menu are wrong, and the tally problem is not limited to the shop.

*Evidence.* The lookahead builds `gs = prepare_state(self.env.raw_state)` once per decision (`scripts/baselines.py:198`;
`prepare_state` = `scoring_view(deepcopy(raw))`, `scripts/diagnose_hand_play.py:48-50`). It passes the same `gs` through
every node (`baselines.py:229`, `Lookahead.value` / `options` / `greedy_playout`, :124-169). Only the hand and the local
deck list change. So Python read at **every node**:
- the live `deck_cards_remaining`,
- the live composition tallies (`playing_cards_count`, steel, stone, enhanced over the live deck + hand + discard,
  `scripts/pure_score.py:142-148`),
- the live, unadjusted `hands_left`.

The discard menu does the same with the honest view: `gs = honest_scoring_view(view)` and the live deck
(`scripts/discard_menu.py:86-109`), scoring `kept + drawn`. plan:191 instead gives the lookahead "its own remaining deck per
node" and "`prepare_state`'s" counters. With that board, Blue Joker and Erosion read per-node values. Cards drawn from the
deck sit in both the hand and the deck, so the tallies count them twice. The board's preview also lowers `hands_left` by
one, which the unadjusted `prepare_state` view never did. plan:189 states the conflict only for shop C ("in hand play the
live deck happens to match both"). That holds for the honest and legacy passes on the live hand, and fails for every
caller that scores a hypothetical hand: the lookahead, the discard menu, `BoardSequence`, `hand_pool` (shop C's helper,
which uses the same board) and, if it scores sampled hands, `deck_value` (I did not read it).

*An exact route probably exists (Stage 0 must prove it).* Rust derives the tallies per frame over the playing cards in
deck, hand, discard and play (`crates/jackdaw-core/src/game.rs:340-345`, `card.rs:614-618`). Erosion reads
`starting_deck_size - playing_card_count` (`joker/batch_b.rs:154`), and `starting_deck_size` is a snapshot field
(`snapshot.rs:870, 1399`).
- *Hand-play callers (swap):* the board's hand is the hypothetical hand. The board's deck is the live deck with every
  drawn card replaced by one card that left the hypothetical hand (the discarded cards; for lookahead play nodes, the
  played cards). Deck length stays the live length, and deck ∪ hand equals the live deck ∪ hand as a multiset. Blue,
  Steel, Stone, Erosion and Driver's License then read exactly Python's values. Counters stay at the live
  `hands_left + 1` (the unadjusted views: lookahead, legacy) or the live value (honest views: discard menu), never
  per node.
- *Shop-origin boards (pad):* deck = composition minus the sampled cards, plus as many inert pads as sampled cards
  (unenhanced, not Stone, and not a 9, so that Cloud 9's round-end count in `BoardSequence` is unchanged). Raise `starting_deck_size` by the same count. Blue reads 52, the tallies count each
  real card once, and Erosion's offset cancels.

**Change:** rewrite the lookahead and discard-menu rows of the policy table as above. Replace "no single board edit
matches" (plan:189) with these two candidate routes as Stage 0 (iv) items, gated per joker on every sampled-hand caller.
Add to Stage 0 a check that `from_dict` recomputes the derived `tally` (it is "derived, so not in snapshots",
`card.rs:614`) before the first preview.

### 3. The `_passives` route does not reproduce `_passives`.

*Evidence.* `_passives` (`scripts/scripted_shop.py:124-136`) returns only `(hand_size, probabilities)`. The add path is
used at :299, 337, 539 and 589. The remove path is used only for hand size (`_size_of`, :308-315: `size, _ = ...`), so a
board without a held Oops! All 6s keeps the live, doubled `probabilities`. Joker slots, discards and hands are never
returned, so Python valued Merry Andy, Drunkard and Troubadour without their discard and hand changes, and a Negative
candidate without its slot. My probe (`passives_py.py`, below) ran `_passives` for all 150 jokers in 42404f6, add and
remove, on a default raw dict. Six jokers change the returned fields: Juggler (8 to 9 / 7), Merry Andy (7 / 9), Stuntman
(6 / 10), Troubadour (10 / 6), Turtle Bean (13 / 3), and Oops (probabilities normal 2 on add, 0.5 on remove, which
`_size_of` discards). None hit the exception fallback. plan:156-158 instead diffs `hand_size`, `probabilities_normal`
**and slots** after a `debug_add` on a throwaway clone. That route covers only the add path. It adds slot deltas that
Python never applied (Joker Stencil reads empty slots). It does not say that discard and hand deltas are excluded.
`debug_add` also polls `edi{ante}` even when an edition is given (`crates/jackdaw-core/src/debug.rs:144-148`). That is
harmless on a throwaway clone only if slots are not diffed.

**Change:** specify the port's `_passives` as exactly two fields in two directions:
- add: hand size and `probabilities_normal`;
- remove: hand size only, with `probabilities_normal` left at the live value;
- no slots, discards or hands.

Implement it either as the engine diff restricted to those fields (add) plus an inverse for remove, or as a reimplementation
of `_passives`'s outputs. Gate it in Stage 0 (iii) with a test over every joker, add and remove, including Negative,
Foil, Holographic and Polychrome editions and a decayed Turtle Bean, against `_passives` in `py-42404f6`. My probe covers
editionless jokers on a default dict only.

### 4. `BoardSequence` (stage 2 of shop C) is under-specified.

*Evidence* (`scripts/pure_score.py:270-345`, `scripted_shop.py:270-286`):
- The RNG is `PseudoRandom(f"SEQ{seed}")` with `seed = seed_base + k`, not `NOPEEK`. It is carried across the whole
  sequence.
- Each play scores every candidate combo on a thawed copy of the board **and RNG** (`:312-319`). It then plays the best one
  on the kept board, which advances the RNG.
- Card state carries over between hands because the pool's objects are shared (Hiker's perma bonus stays on the cards).
- `dollars` accumulate only scoring dollars and the joker round-end payouts minus rentals (`:320-345`). `end_round` runs
  with `hand: []` (no held-card round-end effects) and `current_round = {hands_left: hands - SEQ_HANDS, discards_left:
  discards}`. No blind reward, interest or hands-left bonus is added.
- `jokers_removed` undoes the passives with `remove_from_deck(self.state)`.
- Each play's `hands_left` is `hands - 1 - h`.

plan:201-212 names the round-end joker effects and the payout accounting. It does not name the SEQ seed, the best-combo
choice on clones that share the current RNG state, card-state carry-over across re-edits, or the dollars carried into
later hands. The engine's real round end adds the blind reward, interest, the hands-left bonus and held Gold-card dollars
to the board's `dollars`. Bootstraps and Bull read that value in the next hand, so comparing payouts after the fact is
not enough. A real play that reaches the blind's chips also ends the round early.

**Change:** add these items to plan:201-212, each with a Stage 3 parity test:
1. A `SEQ{seed_base+k}` board with empty streams.
2. Every candidate combo previewed on a clone of the current board; the best one played on the kept board.
3. Card dicts carried from the board's post-play state into the next re-edit, mapped by `sort_id`.
4. `dollars` re-edited before every play to Python's running value: scoring dollars plus joker payouts minus rentals.
5. The blind's chips out of reach on every non-final play of a round and reachable on the final one. Stage 0 first
   confirms that nothing on the scoring path reads `blind.chips` in either engine; otherwise this edit could change a
   score. `hands_left` set per
   play to `hands - h`, so the engine's decrement gives Python's `hands - 1 - h`. Discards at the round end as Python sets
   them.
6. Held-card round-end effects (Gold, Blue seal) and created cards neutralised.
7. The gate: per-sample `best` means and `dollars` bit-equal.

### 5. The `CompatGymEnv` enumeration, as written, cannot put Aura's entries before the budget.

*Evidence.* Upstream's `_enumerate_actions` (`jackdaw/env/gymnasium_wrapper.py:512-571`) builds Aura's single
`_target_action(t, e_idx)` itself, because `consumable_target_info` is `(0, 0, False)` for Aura (`crates/jackdaw-env/src/
action.rs:259-275`). It also runs the final `_subsample(actions, MAX_ACTIONS, ...)` **inside** the same method (:568-569).
plan:237-240 says the override "clears `type_mask[21]` and `[22]` ..., expands Aura ..., then calls the base enumeration,
so budgets and the subsample see the compatibility table". Clearing two mask bits before the call works. Expanding Aura
cannot happen before the call. If the expansion runs after the call, it lands after the budget and the subsample.
Aura targeting itself can be executed on 0.2.3: `to_engine` passes a given `card_target` through to
`Action::UseConsumable { targets }` (`action.rs:310-313`; `PickPackCard` likewise). The Aura event applies the edition to
`highlighted[0]` (`crates/jackdaw-core/src/consumables/hand.rs:197-202`). `can_use` requires exactly one highlighted
editionless card (`consumables.rs:241-249`).
**Change:** `CompatGymEnv` overrides `_enumerate_actions` in full, as a copy of upstream's method with three edits: types
21/22 skipped, Aura expanded in place (editionless hand cards only), and 42404f6's numpy `_subsample` (objection 1a). A
Stage 1 test checks that the method equals 42404f6's `_enumerate_actions` table, entry for entry, on transferred states
without an Aura, and equals it with only the Aura expansion on states with one.

### 6. Add Matador to the coverage.

**Matador** pays when the boss's ability triggers. Rust's real play runs `press_play` and the debuffed-hand path;
Python's `score_hand` did not run `press_play`. Bootstraps reads the dollars. **Change:** add Matador × The Tooth, The
Hook (disabled on the board), The Psychic, The Eye and The Mouth to part A's coverage list and to the compatibility
layer's tests.

(No change needed for Eye and Mouth: plan:221 already has the test. plan:65-66 showed Rust evidence only for the
Psychic. I have now supplied it for both: see "What I verified", item 1.)

## Answers to questions 0-5

### Q0. Round-1 objections

| # | Status | Note |
|---|---|---|
| Sol 1 scope | RESOLVED | inventory plan:77-89, every module with a gate |
| Sol 2 bounds interim | RESOLVED | exact bounds by board edit; the Lucky-at-three-Oops hatch is under my objection 1c |
| Sol 3 RNG contract | PARTLY | copy and NOPEEK modes right; `BoardSequence`'s `SEQ` seed and carried RNG not specified (objection 4) |
| Sol 4 board construction | PARTLY | `from_dict` boards right; `_passives` route not Python's (objection 3) |
| Sol 5 tallies, no tolerance | PARTLY | no chip tolerance, but "listed residual" (1c); lookahead and discard-menu rows wrong (2) |
| Sol 6 compatibility layer | RESOLVED | I confirmed Eye and Mouth score 0 on Rust (OPUSR2A-E); add Matador (6a) |
| Sol 7 hidden cards | RESOLVED | visible-only board, scatter back, rare cases in part A |
| Sol 8 parity contract | PARTLY | coverage, invariants and regeneration right; residual hatches remain (1c) |
| Sol 9 action table | PARTLY | 21/22 handling right in intent; the design cannot be built as written (5); sampler listed instead of reproduced (1a) |
| Sol 10 stages, artefacts | RESOLVED | frozen checkout, candidate vs activated requirements, manifests, provenance failure |
| Sol 11 process | RESOLVED | three rounds; owner questions reduced to two |
| Opus 1 exact bounds | RESOLVED | Lucky edge goes to the owner if it remains (1c) |
| Opus 2 NOPEEK | RESOLVED | `pseudohash` source confirmed at 42404f6 `engine/rng.py:269-290` |
| Opus 3 same opening | RESOLVED | |
| Opus 4 shop boards | PARTLY | passives (objection 3) |
| Opus 5 tallies | PARTLY | as Sol 5 |
| Opus 6 (a) encoder rows, (b) upstream encoder, (c) Bell / Psychic | RESOLVED, with (b) tightened by 1b | |
| Opus 7 process, panel seeds, hash | RESOLVED | uv rejects a wrong `#sha256=` fragment (below) |

### Q1. Faithful one-to-one?

Almost. The places that still change behaviour beyond the allowed differences:

| Item | Avoidable on 0.2.3? | Disposition |
|---|---|---|
| Sampler xoshiro vs numpy (listed 2) | Yes (1a) | reproduce 42404f6's |
| Upstream encoder values (listed 4) | Partly | rule fixes and value fixes listed; encoding choices reproduced or to the owner (1b) |
| Shop, lookahead and discard tallies ("listed residual") | Probably yes (2) | exact route in Stage 0; owner if not |
| Lucky at three Oops, low bound | Unknown; rare (needs three copies of Oops, which takes Showman or copies) | Stage 0 tries; owner if not |
| `BoardSequence` residuals | Mostly yes with the re-edit items (4) | owner if any remain |
| `_passives` slots and remove path | Yes (3) | two fields, two directions |
| Types 21/22 removed before enumeration | Correct: removing them keeps 42404f6's behaviour | keep; built as in 5 |
| Joker reordering, free-move cap, refusal truncation | Unreachable with idle actions masked | keep the test that the dead-end counter catches any refusal truncation |
| `preview_play` refusing selections | Removed: the Bell flag is cleared and Psychic, Eye and Mouth score 0 on both engines | resolved |
| Per-board RNG correlation | Removed (NOPEEK per hand) | resolved |
| Bounds interim | Removed | resolved |
| Aura target | Allowed improvement | correctly listed; executable on 0.2.3 (5) |

### Q2. Hypothetical-state route and parity strength

- *No peeking:* sound. Copy mode is a clone of the live RNG, as Python's copy of `gs["rng"]` was. Independent mode uses
  `NOPEEK{seed_base+k}` boards with empty streams, so nothing of the live RNG remains. For `BoardSequence`, add `SEQ{...}`
  (objection 4).
- *Bounds boards:* need no particular RNG, because every chance roll becomes certain or impossible. The fixed-odds Lucky
  rolls follow `normal / 5` and `normal / 15` with `normal` at 1e9 or 1e-9.
- *Deck and tally fidelity:* right for the honest and legacy passes on the live hand. Wrong as written for the
  hypothetical-hand callers (objection 2). The `debug_add` refill is correctly limited to proven classes.
- *Face-down cards:* right. Python's `player_view` drops hidden cards from the hand and so from the tallies
  (`honest_view.py:50-57`, `pure_score.py:145`), and the visible-only board does the same. Indices map back through
  `visible`.
- *Parity strength:* the brief's premise "no seed plays the same game across engines" no longer holds, because games open
  identically. T (to the first divergence, each divergence classified), A (transferred states, mandatory coverage,
  invariants, field audit), B (independent boards) and C (in play) together are strong enough. Two conditions: the
  residual hatches go to the owner (1c), and T's random-tape player runs on a table built by the same subsampler (1a).
  Otherwise the tape's indices name different actions as soon as a table is oversized.

### Q3. Env layer

The composition adapter (`isinstance(adapter_factory(), DirectAdapter)` at upstream `gymnasium_wrapper.py:263`) is the
right way onto the Python-table path. The required fixes are right:
- rebind `_MASK_TABLE` with `MAX_ACTIONS` (used at :61 and :394; reached from `reset` and `step` through `_output_mask`);
- `game_state().won`;
- one hand read per step;
- invalidating the cache on reset and on scripted steps.

Missing: the full override with the subsampler (objections 5 and 1a). Also, `reset(seed)` must seed the numpy generator
as 42404f6 did, and an unseeded reset keeps the current generator, as 42404f6 did (`gymnasium_wrapper.py:252-254`:
`if seed is not None: self._rng = np.random.default_rng(seed)`).

### Q4. Stages, retrain chain, reporting, install, Aura, upstream

- *Stages and gates:* sound. Stage 0 (iii) gains the `_passives` table (3). Stage 0 (iv) gains the swap and pad routes
  and the derived-tally check (2). Stage 1 gains the table-equality tests (1a, 5). Stage 3 gains the `BoardSequence` items
  (4).
- *Retrain chain:* no error. No network transfers, which is correct for per-index logits and the new table.
- *Version break and reporting:* right. Pairing by seed with the divergence depth is the correct design. Stage 5 must use
  the same reproduced subsampler for the random player (1a).
- *Install:* right. uv 0.13.1 rejects a wrong `#sha256=` fragment (verified). The Linux wheel's hash matches the facts.
  Stage 4 should repeat the wrong-hash test with pip and on the MacBook.
- *Aura:* right, and executable without upstream changes (5).
- *Upstream:* the Aura PR is authorised, conditional on the council; no other filing.

### Q5. Decisions for the owner

The brief says six; v2 has two.
- **Decision 1, retrain scope:** owner. It sets what "every baseline" means for trained recipes and costs 30-40 against
  80-120 box-hours. I agree with (B) first, with the backlog kept and dated.
- **Decision 2, new upstream filings:** owner, because filing is outward-facing. I agree: none now; `set_area` and runtime
  table options after the port, with measurements, under their own authorisation.

v1's other four are settled by the owner's rules and the council: shop03 continues as approved; the route is the exact
board route; the bounds are exact; there are no cuts, and the version-named folders stay. Any residual that remains after
a stage gate (objection 1c) becomes a new, specific owner question at that gate. None is needed now.

## What I verified

Load: `uptime` 1.07 at the start. Every probe ran under `taskset -c 7` with `-I`. Scripts are in `/tmp/opus_r2/`.

1. **Eye and Mouth on 0.2.3** (`boss_rs.py`, `mouth_rs.py`, seeds OPUSR2A-E; `GameBuilder(seed).boss(b).select_blind()`,
   one real one-card play, then `clone().preview_play`):
   - The Eye: first High Card 15; repeated High Card **0** on six combos.
   - The Mouth: repeated High Card 15 (allowed); a Pair after the High Card **0** on OPUSR2B, C, D and E.
   - This matches plan:63-66's Python values; the plan had shown Rust only for the Psychic.
2. **`_passives` over all jokers** (`passives_py.py` in `py-42404f6`, no game seed):
   - Method: `create_joker(key)` for the 150 `j_*` centers; `scripted_shop._passives` add and remove on
     `{hand_size 8, probabilities {normal 1}, round_resets {discards 3, hands 4}, current_round {...}, joker_slots 5}`.
   - Result: no fallback. Changes: Juggler 9/7, Merry Andy 7/9, Oops 8 with normal 2 / 8 with normal 0.5, Stuntman 6/10,
     Troubadour 10/6, Turtle Bean 13/3.
   - Limits: editionless jokers, default dict.
3. **Hash enforcement:**
   - `sha256sum` of `~/.cache/jdrust/wheel023/jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl` = `07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8`, as in the facts.
   - `uv pip install --offline --no-deps -r req_bad.txt` with `jackdaw @ file://...whl#sha256=000...` into a scratch venv
     in `/tmp`: hash mismatch reported ("Computed: sha256:07d0..."), package not installed. The venv was deleted.
4. **Source reads** (`git show upstream/dev:`, checkout untouched):
   - `jackdaw/env/gymnasium_wrapper.py` 57-61, 95-97, 155-168, 263, 300-394, 512-571;
   - `crates/jackdaw-env/src/action.rs` 245-337;
   - `crates/jackdaw-core/src/consumables.rs` 90-115, 230-250;
   - `consumables/hand.rs` 195-202;
   - `legal.rs` 225-260;
   - `debug.rs` 140-152;
   - `game.rs` 335-345;
   - `card.rs` 608-628;
   - the grep for `starting_deck_size` (`batch_b.rs:154`, `snapshot.rs:870, 1399`);
   - `docs/snapshot-schema.md` 146-170.
   - 42404f6 (`py-42404f6` site-packages): `env/gymnasium_wrapper.py` 39, 72-78, 238, 254, 329-383; `engine/rng.py`
     265-290; `engine/card.py` 752-840; `engine/card_factory.py` 116-145.
5. **Project code:** `pure_score.py` 120-215 and 262-355; `scripted_shop.py` 120-345; `honest_view.py` 40-110;
   `discard_menu.py` (header and 58-111); `baselines.py` 100-232; `diagnose_hand_play.py` 40-60.
6. **Disclosure:** reading `jackdaw_rust_upgrade_campaign.tsv` for context, I saw the row that summarises Sol's round-2
   verdict and objection headings. I did not open `council_r2_sol.md`. Objections 1-4 overlap those headings; I reached
   each from the code and evidence above.

Not verified, left to the stages as stated: the swap and pad routes themselves (objection 2); `from_dict` recomputing
`tally`; the Lucky-at-three-Oops route; any `BoardSequence` run on Rust; Matador on either engine.
