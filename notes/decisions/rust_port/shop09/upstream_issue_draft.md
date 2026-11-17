# DRAFT: posting needs the owner's yes

Draft of an issue for the jackdaw repository (goal 3, shop09 plan section 7 step 11). Nobody has posted it. The
owner decides whether it goes upstream. Line numbers are for jackdaw v0.2.3 (the vendored copy at
`native/third_party/jackdaw`, commit cb107f4: v0.2.3 plus the score API, with `observation.rs` unchanged from the
v0.2.3 tag). Paths in the issue text are relative to the jackdaw repository.

---

## Title

Observation encoder v1 exposes card identities a player cannot see (discard histogram, draw outs, Stone bases, `times_played`)

## Summary

Some features of the env observation (`crates/jackdaw-env/src/observation.rs`) read card fields that the player cannot
see at that moment in real Balatro. An agent trained on these features can, in principle, use information a human
lacks. We found four places in the base encoder. All of them sit in the shared Rust encoder, so they reach both the
Python `jackdaw.env` route (`jackdaw/env/observation.py:145-153` calls `rust_observation.encode_game`) and Rust users
of `jackdaw_env::observation::Encoder`.

We do not know whether the encoder is meant to be a full-information view. The RL guide (`docs/rl-guide.md`
"Observations") does not say, and the hand rows already hide face-down cards (`observation.rs:867-874`), which
suggests the intent is a player's view. If full information is intended, a sentence in the docs would settle it. If
not, the items below are bugs.

## The four places

### 1. Discard histogram records cards discarded face down

`observation.rs:760-767` sets the suit and rank bit of `global[159:211]` for every card in `areas.discard()`. It does
not check whether the player ever saw the card. Under The Wheel, The House, The Mark and The Fish
(`crates/jackdaw-core/src/blind.rs:439-467`, `stay_flipped`), cards reach the hand face down. A player can discard
them without seeing them. Real Balatro does not flip a back-facing card when it enters the discard pile
(`cardarea.lua:38-42`), so the player never learns its identity. The histogram still records it.

### 2. Draw outs count the exact draw pile

`observation.rs:812-833` (`global[230:232]`) counts the cards in `areas.deck()` that complete the hand's best flush
or straight draw. After a face-down deal, `areas.deck()` no longer holds the cards dealt face down. A player's
remaining-deck view counts those cards as still remaining (`functions/UI_definitions.lua`, the deck preview counts
`area == G.deck or ability.wheel_flipped`). So the outs tell the agent which suits and ranks went to the hand face
down. The same function also reads Stone bases (item 3).

### 3. Stone cards expose their hidden base rank and suit

A Stone card has no visible rank or suit in the game: the front sprite is not drawn, the tooltip drops the rank and
suit, and the deck view leaves Stones out of the rank and suit tallies (`card.lua`, `functions/common_events.lua`,
`functions/UI_definitions.lua`). The encoder still reads the base:

- `observation.rs:876-883`, `encode_playing_cards`: columns 0, 1, 2 and 8 of every face-up card row (hand and
  opened Standard-pack cards) hold the base rank, suit, rank chips and face flag, Stones included.
- `observation.rs:801-804` (`global[227:229]`, draw proximity) calls `analysis::analyze_draws`, whose doc comment
  says "Stone cards included" (`observation/analysis.rs:285-301`): Stone bases count toward the flush and straight
  proximity.
- `observation.rs:812-833` (draw outs) counts Stones in the deck by their base suit and rank, and takes its target
  suit or ranks from `analyze_draws`.

`analysis.rs:128` already treats a Stone as rankless for the hand analysis (`Some(b) if !c.is_stone()`), so the
encoder is not consistent with itself here. Marble Joker creates Stones with a random base that the player never sees
(`crates/jackdaw-core/src/joker/batch_d.rs:236-264`), and Standard packs can contain Stones.

### 4. `times_played` tells identical-looking copies apart

`observation.rs:887` writes `log(base.times_played)` into column 11 of every face-up card row. The game does not show
a per-card play count. Two copies that look the same (from Death, DNA, Cryptid or generated cards) can differ in
this column, so the agent can track which physical copy is which.

## Minimal repro (description)

For each item, build two game states that look the same to a player and differ only in hidden information. Then
compare `observation_buffer()` for both.

1. **Histogram.** Under The Wheel, with one card dealt face down, discard it. In the second state, swap that card's
   identity with an undrawn card of a different rank and suit before the deal. The visible hand, piles and counters
   are the same. `global[159:211]` differs.
2. **Outs.** Same setup, without the discard: exchange a face-down hand card with an undrawn card so that the suit
   counts in the draw pile change. `global[230:232]` differs.
3. **Stone.** Give the hand one Stone card. Change only its hidden base rank and suit. The card row columns 0, 1, 2
   and 8 differ. With a flush or straight draw in hand, `global[227:229]` and `global[230:232]` can differ too.
4. **`times_played`.** Make two identical cards in hand, then play one of them in an earlier hand. Swap the two
   cards' `times_played`. Column 11 of their rows differs.

In each pair a player sees the same screen, so a player-view encoder must give identical observations.

## Suggested fix

These follow what we did in our own wrapper (an observation version 2 on top of encoder v1):

1. **Histogram.** Record only discards whose identity the player has seen. A simple version zeroes `global[159:211]`
   while the current blind is one of the four face-down bosses. A full version keeps a per-run set of known discards.
2. **Outs.** Count over the player's unknown pool (draw pile plus cards dealt face down and not yet revealed),
   matching the game's deck view, or zero the outs while a face-down boss is active.
3. **Stone.** Treat Stone as rankless and suitless at the public boundary: zero columns 0, 1, 2 and 8 in its card row,
   skip Stones in `analyze_draws` (as `analyze` already does) and leave them out of the outs count. Keep the public
   Stone fields: enhancement, edition, seal, debuff and bonus chips.
4. **`times_played`.** Zero column 11, or drop it.

Changing the encoder's output breaks bit-for-bit parity with encoder v1 and with trained policies, so the fix fits
best as a new encoder version, or as a flag that selects a player-view variant. We are happy to send a PR for
whichever the maintainers prefer.

## Not in this issue

- Our own wrapper code (discard simulations, score previews under Amber Acorn) had other leaks. Those are ours to
  fix, and we have fixed them.
- The action-table sampler is seeded by `reset(seed=...)` (`docs/rl-guide.md`, "How It Works"), so the sampled
  action subsets on oversized tables depend on the deal seed. We changed this in our wrapper. It may be worth a
  sentence in the docs, but it is a separate question.
- Real-game line references (`cardarea.lua`, `card.lua`, `functions/*.lua`) are to the installed Balatro game
  files. We read them, but we did not compare them against a live game screen.
