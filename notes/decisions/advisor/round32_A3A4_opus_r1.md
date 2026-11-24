# Round 32 A3 v1 and A4 v1: Opus seat, council round 1 (25 Nov 2026)

Seat: Opus 5.5 (high), read-only. Brief: `notes/decisions/rust_port/round32/A3A4_council_brief.md`. Drafts judged:
`round32/amendment_A3.md` v1 and `round32/amendment_A4.md` v1 (commit 9a2e04178). Plan v4 sha256 checked:
`3945a7c15515f20f6c98fb8e87c78b7fccbad6834d471a17b000b58db22bb84e`.

No game was played and no Phase 2 score, rule effect or per-rule exposure was computed or printed. Engine facts below
were read in the jackdaw source at `~/personal_projects/jackdaw-upstream-pr/crates/jackdaw-core/src` (`jd:` paths).

Each DISAGREE gives a complete replacement item, to be applied verbatim, and is labelled:
- **result-changing**: the draft text can change a score, a scorable set, the replay gate or a status;
- **clarifying**: the draft text leaves a builder choice that cannot move a score or status, or fails closed either
  way. The coordinator may adopt these without a contested round.

## A3

### A3 item 1: DISAGREE (result-changing)

Three problems.
1. **Development firewall.** The draft freezes the map before Check 2, but does not stop the builder from comparing
   rebuilds with Phase 1 hidden parts while writing the formulas. A formula tuned on the 49 Check 2 states or on the
   sampled anchors would make the checker pass by construction. That would be a pass by fitting, which the gate cannot
   detect. The disclosed smoke game, copy 1 of 980607, is run order 1 and holds 13 of the 20 replay anchors (plan 6.2),
   and facts 11.2 already compared derived with hidden values at five of its exits. So it cannot serve as a further
   development set either.
3. **No formula needs the control descriptor** once the paid-reroll count is gone (item 5). Naming it as a formula
   input would let a visit record back in.
2. **The checked set is not closed.** A builder cannot tell which map rows the checker compares. The list must be
   explicit, and it needs `current_round.most_played_poker_hand` under The Ox's condition (see item 6).

> The reconstruction map derives each game-level parameter outside the public allowlist (hand size, joker and
> consumable slots, hands and discards per round, the debt limit, interest amount, probabilities, `round_resets`, the
> round counter, the reroll-cost increase, and `current_round.most_played_poker_hand` under item 6's condition) by a
> frozen formula from the public part and fixed defaults. Each formula
> cites the engine rule it follows (file and line) and holds no per-state value. Before scoring, a scorability checker
> that is not the scoring process compares each of these derived parameters with the hidden part at the anchor state
> of every selected unit, before that unit is dispatched. A mismatch makes that state unscorable, reason
> "reconstruction gap"; its weight enters the missing-data bounds. Every other derived row of the map is a declared
> approximation, marked as such in the map, and is not compared. The checker's verdict per state, and its per-field
> mismatch counts as a readout, are the only outputs of the hidden part that reach Phase 2; no hidden value enters the
> scorer. The checker runs the same way on the 49 Check 2 states. Before the map is frozen (item 6), no rebuild is
> compared with any Phase 1 hidden part beyond what the facts note already disclosed (pooled field-level counts, and
> the smoke game's probes listed in the disclosure). Formulas are developed on the Round 24 development states only.
> The checker first runs on a Check 2 state or a selected unit's anchor after the freeze.

### A3 item 2: DISAGREE (clarifying)

The facts note's G2 reading (a) named The Fool; the draft drops it with the reason "The Fool is outside L_T and P32
uses no held consumable". That covers the rule arms and P32, but not the control, which replays the network's
recorded first decision, and that decision can be a use of The Fool. With `last_tarot_planet` rebuilt empty, the
engine makes The Fool unusable (`jd:consumables.rs:259-297`: its only enabling branch needs a set
`last_tarot_planet`, and no later branch applies to it), so the control's replay is refused and the draw becomes
unsupported. The draw fails closed either way. The text should say so at state level.

> A state where Fortune Teller or Satellite is held at the anchor, or whose recorded first decision uses The Fool, is
> unscorable, reason "private history". A draw in which either arm acquires Fortune Teller or Satellite within the
> horizon is unsupported for that draw, and the pair of draws is missing at its draw weight. `consumeable_usage` and
> `last_tarot_planet` are otherwise rebuilt empty, a declared approximation: The Fool is outside L_T and L_S, P32 uses
> no held consumable outside a rule arm's own use rule, and S32 buys no Tarot or Planet. With `last_tarot_planet`
> empty the engine refuses a use of The Fool (`jd:consumables.rs:259-297`).

### A3 item 3: DISAGREE (result-changing)

Check 2 has no bank or draw, and item 6 derives every analysis seed string from a bank and a draw. The rebuild's deck
order, drawn targets and run seed for the 49 states therefore have no named string. The map freeze already stops a
reseed after the gate runs, so the only gap is that the builder must invent a string. The drawn target can move R
(`public_rebuild_residual.out`: the drawn Idol target moved R's pair statistics on one of 87 states). One sentence
closes it.

> Check 2 compares, at each of the 49 evaluations: R's outcome; the set of eligible pairs, each pair identified by
> the captured `sort_id`s of its sell and buy cards mapped through the map's rebinding; the chosen pair by the same
> identities; and the next stop or step. Pair statistics (means, bounds, wins) are reported, not compared. Every Check
> 2 rebuild takes its analysis draws (deck order, per-round targets, run seed) from bank A, draw 0, under item 6's
> strings (`round32-p2-A:0` and its suffixes). R's estimator alone uses the original deal with the recorded visit
> ordinal. Check 2 is not rerun under another analysis seed. If any of the 49 states is unscorable under the map or
> the checker of item 1, Check 2 is incomplete, and an incomplete Check 2 has the consequence of a failed one. Check 1
> runs on the full fixture snapshot and is unaffected by the map.

### A3 item 4: DISAGREE (result-changing)

"The engine's own round-reset rule" cannot be called directly, because the reset functions are `pub(crate)`
(`jd:round.rs:282-320`). It also cannot be applied as written to Ancient Joker: the engine excludes the current suit
(`jd:round.rs:299-312`), and the current suit is hidden while the joker is not held. "The unit's analysis seed
string" is also wrong: item 6 makes the string per bank and draw, not per unit. The text below writes out the
distribution the engine uses (`non_stone_pick`, `jd:round.rs:228-260`: a uniform pick over the non-Stone playing
cards).

> Where a per-round target's joker is not held, the target is drawn once per draw, before either arm acts, and is the
> same in both arms. The generator is seeded by the draw's analysis seed string plus `:targets` and is listed in the
> map (item 6). The distributions follow the engine's round-reset rules (`jd:round.rs:228-320`). The Idol's suit and
> rank, Mail-In Rebate's rank and Castle's suit each come from a separate non-Stone playing card of the reconstructed
> pool, chosen uniformly, with cards in canonical `sort_id` order (item 6). If the pool has no non-Stone card, the
> engine's fallbacks apply: Ace of Spades, Ace and Spades. Ancient Joker's suit is uniform over the four suits. This
> is a declared approximation, because the engine excludes the current suit, which is hidden. The draws are made in
> this order: Idol, Mail-In Rebate, Ancient Joker, Castle.

### A3 item 5: DISAGREE (result-changing)

The draft puts "the count of paid rerolls earlier in the visit" into the control descriptor to derive the reroll-cost
increase while a free reroll shows. That count is a visit record, not public state, and it is not among the inputs
plan 6.2 names for the descriptor (visit ordinal; firing key, reroll count and next decision). Plan 6.1 says private
simulator fields are rebuilt "from public state and fixed defaults", and that private history makes a state
unscorable. The facts note says "The text favours unscorable" (G9). The draft is also internally unclear: with the
count, the 6 Chaos the Clown records are derivable, yet the text says the checker "settles" them.

The conservative reading is just as easy to build: the increase is exact at visit entry (`jd:flow.rs:86-100`), and
the checker marks the 6 Phase 1 mid-visit records unscorable. **Cost:** at most 6 records. Under item 3, if one of them
were among the 49 Check 2 states, Check 2 would fail. I did not look up whether any is, and the check should not be
made before A3 freezes. This change requires A4 item 9 to drop the count too.

> The reconstruction map and the build gate cover the shop shape in full. Every Phase 2 roster anchor is a shop state
> (facts note section 1); packs opened within an arm are engine states, not reconstructions. A pack opened from a shop
> and a pack opened by a tag fail closed as "unsupported", and the build gate tests that they do. The control
> descriptor carries the visit ordinal and, at an RR78 anchor, the recorded firing key, reroll count and next
> decision. These are records of what the player saw in the visit and carry no deal identity. The reroll-cost increase
> is the public reroll price minus `round_resets.reroll_cost` when no free reroll shows, and 0 when a free reroll shows
> (exact at visit entry: `jd:flow.rs:86-100`, `jd:shop.rs:208-212`). Item 1's checker compares it. A state where it
> does not match is unscorable, reason "reconstruction gap". Phase 1 has 6 such records, all mid-visit, after a Chaos
> the Clown was gained.

### A3 item 6: DISAGREE (result-changing)

The draft gives `current_round.most_played_poker_hand` a fixed default (High Card). That value is live in the late
horizon.
- The engine sets it only at a boss's round end, from the hand play counts (`jd:round.rs:43-54`).
- The Ox reads it (`jd:blind.rs:324-333`): playing that hand sets cash to $0. The Ox is a non-showdown boss with
  minimum ante 6 (`jackdaw-data/src/generated.rs`, `bl_ox`), so it can be the Ante 7 Boss of a late-window horizon.
- Cash feeds Bull and Bootstraps scoring, interest and later S32 buys.
- The facts note's continuation probe found the default unequal to the hidden value in 4 of 5 states
  (`continuation_probe.out` line 2, `current_round/most_played_poker_hand: False`).
- Neither R nor AO reads it (`grep most_played scripts/` finds only `owner_habits_rule.py`, which Phase 2 does not
  use).

The public play counts give it exactly when the next blind is a Small blind, because no hand has been played since the
boss ended. Otherwise it may differ, so the checker compares it, but only where it can act: when the current ante's
boss, which is public, is The Ox. The next ante's boss reads a value the engine recomputes itself.

I checked the three other defaults. They cannot change play from a shop state:
- `unused_discards` feeds only the Garbage Tag (`jd:tags.rs:155`).
- `last_hand_played` feeds only a Blue Seal at round end (`jd:event.rs:313`).
- `current_round.hands_played` is reset at blind start (`jd:flow.rs:93`). In a shop it is read only by The Serpent's
  draw rule (`jd:flow.rs:166-168`), which needs an active boss, and a defeated blind is reset to an empty blind
  (`jd:blind.rs:545`, `jd:event.rs:260`).

> The map is a file, `round32/phase2_map.md`, frozen by sha256 in a campaign-log row before Check 2 runs. It lists
> every snapshot field the rebuild sets, with its source: a public path, a formula over public paths, a fixed
> default, or an analysis-seed draw with its seed string. Seed strings derive from
> `round32-p2-<bank>:<draw>` (bank `A` or `B`, draw 0-based) with fixed suffixes (`:deck`, `:targets`, `:run`,
> `/P<t>` for preview seeds). Canonical `sort_id`s are assigned in displayed order of the public areas (jokers,
> consumables, shelf, vouchers, packs, hand, then the unseen pool sorted by a canonical card key), and every reference
> is rebound through that assignment. `game.round` is the next blind's ordinal minus 1 (true in all 104,004 Phase 1
> records; facts section 11). `first_shop_buffoon` is true after the first shop. `current_round.most_played_poker_hand`
> is derived by the engine's boss-end rule (`jd:round.rs:43-54`) from the public hand play counts; it is exact when
> the next blind is a Small blind. The Ox reads it (`jd:blind.rs:324-333`), so item 1's checker compares it at every
> state whose current ante's boss is The Ox, and only there. `unused_discards`, `last_hand_played` and
> `current_round.hands_played` take fixed defaults, declared; from a shop state none of them changes play
> (`jd:tags.rs:155`, `jd:event.rs:313`, `jd:flow.rs:93` and `:166-168`, `jd:blind.rs:545`).

### A3 disclosure: DISAGREE (clarifying)

It matches the facts note's "Files read" and probe table, including the grep of `advisor/round32_phase1_sol_r2.md`
that went beyond the roster. It does not say that the smoke game is the game of 13 of the 20 replay anchors, or that
the five exits compared derived with hidden values in that game's Ante 4-8 visits. The text below adds that sentence
and changes nothing else.

> The Phase 2 facts child read, besides code and schemas: the Round 24 shop-exit snapshots (952000 range, 87 and 88
> states), which are the development set for the map; copy 1 of 980607 (already disclosed), on which it replayed the 13
> fixtures' helper steps and ran 5 shop exits (Antes 4-8) through NextRound, a blind, CashOut, one S32-like shop and
> NextRound from public-only and hidden-part rebuilds; the production fixtures' file names, keys and counts (not their
> contents); field-level counts over all 104,004 Phase 1 artifact records (which game-level fields differ from
> defaults, free-reroll and tag records, `game.round` against the ordinal); and, through a grep of
> `advisor/round32_phase1_sol_r2.md`, K13 exposure counts beyond the roster. Copy 1 of 980607 is run order 1 and holds
> 13 of the 20 replay anchors, so those 5 exits compared derived with hidden values (facts section 11.2) in the Ante
> 4-8 visits of Check 2's main game. It printed no Phase 2 score and no rule's effect. The full list is the facts
> note's "Files read".

## A4

### A4 item 1: DISAGREE (clarifying)

The rule is right, and plan 6.2's text favours it. The last sentence, "Only a refusal of a required control action
makes a draw unsupported", reads as a global rule. It would override the plan's other unsupported causes: an
unreconstructable public action or preview (6.3), a relabelled horizon (6.4), and A3 item 2's acquisition of Fortune
Teller or Satellite. Scope it, and say which clause governs at an RR78 anchor.

> When the treatment cannot execute the recorded first decision because it is no longer legal or affordable, the
> treatment skips it and continues with its V (S32 and the exit sequence, or the pack's return phase). At an RR78
> anchor, plan 6.2's RR78 clause applies instead. The draw stays supported. The table reports the count and weight of
> such draws by rule. A treatment skip of the recorded first decision never makes a draw unsupported. A refusal of a
> required control action does, and every other cause of an unsupported draw in the plan and its amendments stands.

### A4 item 2: AGREE

"Ordered first by tuple length" plainly reads as ascending. The face-down list matches the engine read in facts
section 11.3. Non-blocking note: under the frozen text, a draw at an Amber Acorn Ante 8 Boss plays one card per hand in
both arms. That drives most such draws to a loss and lowers the Ante 8 Boss AUC. Together with item 4, this puts K2,
K4, K5, K7 and K11 at risk: their clear observations are only at the Ante 8 Boss, so if that cell does not validate,
every triggered winner counts as a full loss in W. This follows from the plan's text, and the reported face-down share
will show it.

### A4 item 3: AGREE

It matches the archive's beaten predicate (`scripts/blind_recorder.py:12-16`) and Round 24
(`scripts/round24_clear.py:107-110`). A win needs no special case: the engine sets `won` at the Ante 8 Boss's round
end, a Mr. Bones save included, without leaving the round-end path (`jd:round.rs:19-39`).

### A4 item 4: AGREE

An estimate in an unvalidated cell is not usable under 6.4 ("Recompute ... E on each rule's validated cells"), and
section 7 counts every winner without a usable estimate as a full loss. This is the conservative reading.

### A4 item 5: AGREE

Non-blocking: the target format `A<ante>-<Small|Big|Boss>` differs from `sample.tsv`'s `end_cell` (`A8_Boss`). Once
frozen this is harmless, but the code must build the string as written.

### A4 item 6: DISAGREE (clarifying)

"t is the hand decision's index within the draw" does not say whether t counts per arm or across both arms, whether
it counts discards, or where the preview copy's RNG comes from. These choices change which random numbers are used,
not any expectation. The replacement keeps plan 6.3's words ("uses the public view").

> The preview copy uses the public view of the arm's current state, with a fresh RNG and run seed from the preview seed
> `<draw seed>/P<t>`, where `<draw seed>` is `round32-p2-<bank>:<draw>` and t counts that arm's hand decisions (plays
> and discards) in that draw from 0, so both arms use the same preview seed at the same t. Its unseen deck is
> reordered by a permutation drawn from the same preview seed. Round 24's preview-best-play sequence then runs on it.

### A4 item 7: DISAGREE (clarifying)

"The code reproduces ..." does not say what happens if it does not. The roster says "report any difference". Fail
closed before timing.

> A stratum's design-weighted size is the sum of its units' Phase 1 design weights. Largest-remainder ties go by rule
> id, then copy, then cell order (ante, then Small, Big, Boss). Within a stratum, n of N units are taken by the frozen
> hash and each has inclusion probability n/N. A rule's reserved winner frame takes m = min(M, the rule's clear quota).
> The code reproduces `round32/phase2_roster.md`'s rule-level table and Sol r2's 15 ordinary clear strata for K1 and
> K9, and logs every stratum quota before scoring. If either reproduction differs, the build stops before timing and
> the difference goes to the council.

### A4 item 8: DISAGREE (result-changing, through D and the cap)

"Anchor states" does not say from which set: all frame units or the selected units. "The elapsed factor" has no
formula. The order "rule-id order, then ascending unit hash" makes all 20 timing states K1's (K1 alone has 161 selected
units). One rule's states can misprice the forecast. An under-forecast can end in a capped interruption, which turns
allocated units into missing mass and so can move a status. The plan's own words are "the first 20 distinct states
in the frozen sampling order"; a hash order across all selected units follows them and samples every rule.

> The timing states are the first 20 distinct anchor states among the units selected by the full-cap allocation
> (item 7), in ascending unit hash across all rules (ties by rule id). The forecast, in elapsed seconds, is the mean measured
> worker-seconds per state at D = 32 (both arms, both banks), times D / 32, times the predeclared count of distinct
> anchor states among the selected units, divided by the worker count, times the timing batch's elapsed factor. The
> elapsed factor is the batch's wall-clock seconds times the worker count, divided by the sum of its per-state
> worker-seconds.

### A4 item 9: DISAGREE (follows A3 item 5)

> The control descriptor holds: the opaque unit id; the state shape; the rule and its candidate action with captured
> identities; the recorded first decision with captured identities; the visit ordinal; at an RR78 anchor the firing
> key, reroll count and next decision; the target cells. It holds no deal, copy, archive path, outcome, label or trace
> hash, and no other record of the visit.

### A4 item 10: DISAGREE (clarifying)

"Matched non-winner clears ... at the Ante 8 Boss" is an empty set: a clear of the Ante 8 Boss is a win. The draft
also counts the Ante 8 Boss whether or not it is validated. This is a readout only.

> Bank B's E of exactly zero does not match bank A's sign. "Matched non-winner clears" are the rule's scored clear
> units outside its reserved winner frame, in its validated cells. Phase 2 deal-level intervals resample deals with
> their copies within each allocated stratum (2,000 draws, seed 32), with inclusion weights fixed; they are readouts
> and enter no gate.

## Brief questions, summarised

- **Pass by exclusion (A3).** None in the drafts. Item 3 counts an unscorable Check 2 state as a failure, which is
  correct. The only route to a gate that passes without being earned is the missing development firewall (item 1).
  The replacement stops further fitting. What the facts note already compared on the smoke game (five exits of
  Check 2's main game) cannot be undone, so it is named in the disclosure.
- **Hidden values reaching the scorer.** None, once the paid-reroll count is out of the descriptor (A3 item 5, A4
  item 9). The checker's per-state verdict is the only hidden-derived output, and it selects on reconstruction
  fidelity, not outcomes. Its mass is bounded.
- **Frozen candidates, thresholds, horizons, caps, roster.** No item changes any of them. A4 item 4 reads silent text
  in its conservative direction.

## Blocking points outside the items

None. The two gate-relevant gaps, the development firewall and Check 2's seed, are handled inside A3 items 1 and 3.

## Non-blocking notes

1. A3 item 3 accepts a known risk: the drawn Idol target can make Check 2 fail on an otherwise exact adapter, as it
   moved R's statistics on one of 87 development states. That is the plan's design. It is a true infidelity of the
   public-only rebuild, not a defect of the amendment.
2. A4 item 10's intervals as readouts agree with plan 7: the floor is `E >= 0.363` on the point estimate, and
   unresolved status comes from the missing-data bounds (6.5, 7).
3. Item 6's sort-id order omits the discard pile. That is harmless in a shop, because the engine returns the discard
   pile to the deck at round end (`jd:round.rs:74`, `jd:event.rs:244-254`) and a closed pack's hand to the deck
   (`jd:packs.rs:297-311`).
4. Not checked here: whether any of the 6 Chaos the Clown records, or any Fortune Teller, Satellite or The Fool
   state, is among the 49 Check 2 states. That check should wait until A3 freezes.

## Files read

Beyond the brief's list (both drafts; facts note sections 1-11 in full; plan v4 sections 0-2, 3.1-3.2, 4.2-4.3, 6, 7;
`phase2_roster.md`; A1 v2; A2 v4):
- `round32/facts/phase2/anchor_shapes_probe.out`; `continuation_probe.out` (line 2); grep for discard in
  `continuation_probe.py` and `public_rebuild_probe.py`.
- `round32/lists/sample.tsv`: header and the first two rows (columns incl. `end_cell` `A8_Boss`, `won`).
- `scripts/blind_recorder.py` (docstring, lines 1-40; grep for `won`); `scripts/round24_clear.py` (95-120); grep for
  `most_played` in `scripts/`.
- jackdaw source `crates/jackdaw-core/src`: `round.rs` (1-80, 205-320, incl. `non_stone_pick`), `blind.rs` (95-110,
  315-335, 535-560; grep for blind reset), `flow.rs` (155-200, 390-400; grep), `event.rs` (236-258; grep), `packs.rs`
  (295-312), `consumables.rs` (125-140, 240-300, 415-440; grep for `last_tarot_planet`, `c_fool`), `joker/batch_d.rs` (330-338,
  392-397), greps over the crate for `most_played_poker_hand`, `hands_played`, `unused_discards`, `last_hand_played`,
  `AreaId::Discard`, `DiscardToDeck`; `crates/jackdaw-data/src/generated.rs` (`bl_ox`, 10785-10805); grep for
  `j_bull`, `j_bootstraps` in `joker/batch_b.rs`.
- No Phase 1 record, fixture, hidden part or result file was opened.

## Verdict

A3: DISAGREE (items 1, 2, 3, 4, 5, 6, disclosure)
A4: DISAGREE (items 1, 6, 7, 8, 9, 10)
