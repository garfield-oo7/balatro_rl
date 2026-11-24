# Round 32 amendment A3 v1 DRAFT (25 Nov 2026): reconstruction and the replay gate

**Status.** Draft for the two-seat council (Sol + Opus), at most 3 rounds. Each seat answers per item: AGREE, or a
verbatim replacement text. After round 3 the more conservative text is applied and logged. Nothing in Phase 2 build
stage 1 that depends on these items is briefed before A3 freezes.

**Source.** The Phase 2 build facts note `round32/facts/phase2_build_facts.md` (sections 8, 9 and 11; probes in
`facts/phase2/`) found points where plan v4 (sha256 3945a7c1...) section 6.1 and the replay gate of 6.2 leave a
choice open that could change a score, a scorable set or the gate. A3 covers only the reconstruction map and the
replay gate (build stage 1). Amendment A4 covers the arms, P32 and the statuses (stage 2).

**Pre-declared before the gate runs.** These readings are frozen before the adapter is run on any of the 49 Check 2
evaluations from a reconstructed state. If either check misses, plan 6.2's branch applies ("control lacks RR78"); no
reading in A3 or in the map is revised after the gate has run.

The texts below replace or extend the named plan clauses. Everything else in the plan, A1 v2 and A2 v4 stands.

## 1. Game-level parameters (G1; plan 6.1, "private simulator fields are rebuilt from public state ...")

> The reconstruction map derives each game-level parameter outside the public allowlist (hand size, joker and
> consumable slots, hands and discards per round, the debt limit, interest amount, probabilities, `round_resets`, the
> round counter and the reroll-cost increase) by a frozen formula from the public part, the control descriptor's
> visit facts (item 5) and fixed defaults. Before scoring, a scorability checker that is not the scoring process
> compares each derived parameter with the hidden part at every sampled anchor state. A mismatch makes that state
> unscorable, reason "reconstruction gap"; its weight enters the missing-data bounds. The checker's verdict is the
> only output of the hidden part that reaches Phase 2; no hidden value enters the scorer. The checker runs the same way
> on the 49 Check 2 states.

## 2. Private consumable history (G2; plan 6.1, "... depends on an unreconstructable flag or private history is unscorable")

> A state where Fortune Teller or Satellite is held at the anchor is unscorable, reason "private history". A draw in
> which either arm acquires Fortune Teller or Satellite within the horizon is unsupported for that draw, and the pair
> of draws is missing at its draw weight. `consumeable_usage` and `last_tarot_planet` are otherwise rebuilt empty, a
> declared approximation (The Fool is outside L_T and P32 uses no held consumable).

## 3. Check 2's comparison and unscorable evaluations (G3; plan 6.2 "Replay gate", Check 2)

> Check 2 compares, at each of the 49 evaluations: R's outcome; the set of eligible pairs, each pair identified by
> the captured `sort_id`s of its sell and buy cards mapped through the map's rebinding; the chosen pair by the same
> identities; and the next stop or step. Pair statistics (means, bounds, wins) are reported, not compared. If any of
> the 49 states is unscorable under the map or the checker of item 1, Check 2 is incomplete, and an incomplete Check 2
> has the consequence of a failed one. Check 1 runs on the full fixture snapshot and is unaffected by the map.

## 4. The per-round targets (G7; plan 6.1, "drawn from the analysis seed (suffix `:targets`)")

> Where a per-round target's joker is not held, the target is drawn by the engine's own round-reset rule for that
> target, applied to the reconstructed pool, with the RNG seeded from the unit's analysis seed string plus `:targets`.

## 5. State shapes and the visit facts (G8, G9; plan 6.1 "Build gate")

> The reconstruction map and the build gate cover the shop shape in full. Every Phase 2 roster anchor is a shop state
> (facts note section 1); packs opened within an arm are engine states, not reconstructions. A pack opened from a shop
> and a pack opened by a tag fail closed as "unsupported", and the build gate tests that they do. The control
> descriptor carries the visit ordinal, the recorded RR78 firing key, reroll count and next decision, and the count of
> paid rerolls earlier in the visit; these are records of what the player saw in the visit and carry no deal identity.
> The reroll-cost increase is derived from the public reroll price, or, while a free reroll is available, from that
> paid-reroll count (it is zero at visit entry: jackdaw `flow.rs:86-100`); item 1's checker settles the 6 records where
> a Chaos the Clown gained mid-visit makes it non-derivable.

## 6. The frozen map (M2, M3, M8; plan 6.1 "a reconstruction map is frozen")

> The map is a file, `round32/phase2_map.md`, frozen by sha256 in a campaign-log row before Check 2 runs. It lists
> every snapshot field the rebuild sets, with its source: a public path, a formula over public paths and the control
> descriptor, a fixed default, or an analysis-seed draw with its seed string. Seed strings derive from
> `round32-p2-<bank>:<draw>` (bank `A` or `B`, draw 0-based) with fixed suffixes (`:deck`, `:targets`, `:run`,
> `/P<t>` for preview seeds). Canonical `sort_id`s are assigned in displayed order of the public areas (jokers,
> consumables, shelf, vouchers, packs, hand, then the unseen pool sorted by a canonical card key), and every reference
> is rebound through that assignment. `game.round` is the next blind's ordinal minus 1 (true in all 104,004 Phase 1
> records; facts section 11). `first_shop_buffoon` is true after the first shop. `unused_discards`,
> `last_hand_played`, `current_round.hands_played` and `most_played_poker_hand` take fixed defaults, declared.

## Disclosure (adds to plan section 12 and the disclosure addendum)

> The Phase 2 facts child read, besides code and schemas: the Round 24 shop-exit snapshots (952000 range, 87 and 88
> states), which are the development set for the map; copy 1 of 980607 (already disclosed), on which it replayed the 13
> fixtures' helper steps and ran 5 shop exits (Antes 4-8) through NextRound, a blind, CashOut, one S32-like shop and
> NextRound from public-only and hidden-part rebuilds; the production fixtures' file names, keys and counts (not their
> contents); field-level counts over all 104,004 Phase 1 artifact records (which game-level fields differ from
> defaults, free-reroll and tag records, `game.round` against the ordinal); and, through a grep of
> `advisor/round32_phase1_sol_r2.md`, K13 exposure counts beyond the roster. It printed no Phase 2 score and no rule's
> effect. The full list is the facts note's "Files read".
