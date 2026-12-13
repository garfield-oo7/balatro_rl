# v3 night 1: the one dead end in copy 3 (diagnosis, 13 Dec 2026)

## The record

`runs/jackdaw_0.2.3/v3_0_s3/dead_ends.jsonl` (copy in `night1_s3_dead_ends.jsonl`), about 10:34 SGT on 13 Dec:
step 25,005,480, `phase pack_opening, ante 7, blind_on_deck Small, table_len 0, action 632, dollars 106, hand 0 of
hand_size 7, jokers [], consumables [], shop 1, seed_prefix TRAIN3x1, episode_count 40293, step_count 140`.

The episode counter is incremented at reset, so the game is deal **TRAIN3x1_40292** (`deals.jsonl`: the autoreset
row `TRAIN3x1_40292` carries `episode_count 40293`; `joker_layer.jsonl` has its episode_end row with 13 blinds and
`truncated: true`).

## Hypotheses

1. **The 30-move visit cap emptied the mask** (only SkipPack allowed, SkipPack illegal). **Ruled out.** The cap edits
   the mask, never the table, and before day 1 it raised `visit cap: no legal action of type 7` when no exit was legal
   (`table::visit_cap_mask`, `RunWrapper._cap_mask`): that would have crashed the copy with a Traceback, not written a
   dead-end row. `table_len 0` means jackdaw's own legal-action list was empty. `run/forced_exits` was 0 all night.
2. **A pack opened with no hand cards** (the deck empty when the pack dealt). **Refuted as the route.** The state comes
   from a hand that was dealt and then destroyed inside the pack, with 45-50 cards still in the deck (below). The
   general shape stands: an Arcana or Spectral pack with an empty hand and no usable card cannot be skipped.
   Shape: jackdaw follows the game's `G.FUNCS.can_skip_booster` (button_callbacks.lua:2132-2141, ported in
   `jackdaw-core/src/packs.rs` `can_skip_booster`): an Arcana or Spectral pack can be skipped only once its hand is
   dealt, unless the hand size is 0 or below. A pack card is pickable only if it is usable (`jackdaw-env/src/mask.rs`
   `pack_pick_allowed`); a Tarot or Spectral that needs selected cards is not usable with no hand. So with no hand
   cards, no usable pack card, no jokers and no consumables, nothing is legal: the table is empty, and the policy's
   all-masked distribution samples any index (632 here), which the wrapper ends as a dead end (truncated, reward 0).

## Evidence

- **Constructed state, both routes** (`tests/test_v3_stuck_pack.py::test_unskippable_pack_with_nothing_held_is_a_dead_end`):
  a Mega Arcana from a Charm tag, hand and deck emptied, five Tarots that need targets: table `[]`, mask all false,
  and an action at 632 is a dead end with the same record on both routes.
- **A crash risk found on the way** (`::test_capped_visit_in_an_unskippable_pack_keeps_the_uncapped_mask`): the same
  pack inside a visit that has used its cap made both routes raise `visit cap: no legal action of type 7`, which would
  kill a training copy. Fixed on day 1 (b4b9e215): the cap applies only when its exit is legal; otherwise the mask stays
  uncapped (the agent can still sell, use or pick). Failing test first (253c8ff0). v3 test set 269 passed, 1 skipped;
  cargo tests pass; `golden_v12` identical (1,594 records), so v1/v2 are unchanged. Blockers-only review by Opus 5.5:
  none (`advisor/v3_day1_cap_fix_review_opus.md`).
- **Exact replay of the game: not possible.** Two replays of copy 3 from checkpoint 24,035,328 (the RECIPE, same
  threads) first matched the original (2,200 finished episodes verbatim) and then drifted from it and from each other
  (first differences at replay rows 2,203-2,298, about 0.25M steps in), the second on an idle Mac. Resume restores the
  saved state exactly (`night1_resume_check.md`, `day1_resume_check.md`), but a long continuation is not bit-for-bit
  reproducible on the Mac: small differences in the updates change sampled moves. Both replays are parked unchanged in
  `jobs/v3_diag/run/runs/jackdaw_0.2.3/v3_0_s3_diverged{1,2}`. This affects diagnostics only, not any result.
- **A legal route from a normally dealt pack** (`day1/legal_route.py`, output `day1/legal_route_output.txt`): held
  items and the pack's contents set by hand, every move after that legal. Ectoplasm (hand size 8 -> 7), a Mega Arcana
  deals 7 (deck 45), Hanged Man destroys 2, a held Immolate destroys 5: hand 0 of 7 with 45 cards in the deck, SkipPack
  illegal, only the joker sale legal, then nothing.
- **The agent's own play** (`day1/stuck_pack_sampler.py`; summary `day1/sampler_25018368_summary.json`, one game in
  full `day1/sampler_25018368_example_game.json`; all games `jobs/v3_diag/sampler_25018368/hits.jsonl` on the Mac,
  sha256 5a3caa1f): copy 3's checkpoint 25,018,368 (saved 13k steps after the dead end), the training env stack (AO1,
  sampled moves), one env:
  - deal TRAIN3x1_40292, 1,500 games: **235 dead ends (15.7%)**;
  - deals TRAIN3x1_40000-41499, one game each: **0 dead ends**, and no pack that could not be skipped.
  - Every one of the 235 took the same route: hand size 5 (Ectoplasm's -1 and Stuntman's -2), a **Spectral pack
    bought in the Ante 7 shop deals 5 cards, the agent picks Immolate** ("destroy 5 random cards in hand, gain $20"),
    which destroys the whole hand. Deck 45-50 cards at that moment, never empty. No stranded cards: in all 9,862 shop
    states and 4,342 blind-select states of these 235 games, hand, discard and play were empty (every card back in
    the deck), and every drop in the number of playing cards came from a pack pick (394 drops, all type 14).
  - The pack still has one choice (Medium, Trance, Sigil and the like, which all need cards in hand), SkipPack is
    illegal, so the only legal moves are joker sales. The agent sells them one by one (selling Stuntman returns the
    hand size to 7), and with nothing left the table is empty: a dead end. All 235 records have `pack_opening`, Ante
    7, Small on deck, hand 0 of 7, no jokers and no consumables, as the night-1 record; shop 1 in 213 (2 in 22);
    dollars 34-145 (106 among them); step_count 110-195 (140 among them); blinds beaten 11-16 (13 in 123).
- **The real game.** The game's Lua is not on either machine (no Balatro install). jackdaw cites
  `button_callbacks.lua:2132-2141` for the rule, and its own test of it (`tests/parity/test_audit_flow.py`, G202) was
  checked against jackdaw's former Python oracle, not the live game. Players report the same softlock in the real
  game: "Small hand size soft lock" (Steam, 14 Mar 2024): Stuntman plus a -1 hand size Spectral, Immolate in a pack,
  "Now I am stuck in tarot pack hell"; "Luxury Tax Challenge can lead to a no way out pack purchase" (Steam, 21 Mar
  2024): hand size cut to nothing, "Both options were grayed out under the cards and so was the option to skip the
  pack." Both reports are from March 2024 (game 1.0.0); no source found for a later fix. jackdaw targets Balatro
  1.0.1o (`docs/validation.md`), and its port of the rule (1.0.1o line numbers) has an exception for hand size 0 or
  below but none for an empty hand. Reported then; not verified in the current game.

## What it means

The deck was never empty and no card went missing. The agent destroyed its own pack hand with Immolate at hand size
5, which, as far as the evidence goes, softlocks the real game too. It is a real (if rare) game state reached by legal
play, not a fault in our wrapper or a lost-card bug in jackdaw. It is deal-specific: 15.7% of samples on this deal, 0
of 1,500 other training deals, 1 in about 40,000 training episodes, 0 in the 3,000 greedy V3_DEV games.

The day-1 cap fix (b4b9e215) stays: it removes a crash in the same state and changes no game rule.

Open for the owner (`decisions.md`): whether the simulator keeps this softlock. Once Immolate is picked the outcome is
forced, so the pick is the only decision point. (1) Keep it: the simulator stays faithful to the game and the rare
dead end remains. (2) Allow SkipPack with an empty hand: no softlock, but the game no longer matches the real one,
and the policy could learn a line that softlocks the real game at validation. (3) Mask a pick or use that would
destroy the last cards in hand while a pack choice remains: restricts one legal move (precedents: the masked swaps,
D6, and the visit cap). Nothing is built until the owner answers; the merge waits for it.

Sources: https://steamcommunity.com/app/2379780/discussions/0/7410182519535314914 ,
https://steamcommunity.com/app/2379780/discussions/0/4294818016874461844 , https://balatrowiki.org/w/Bugs (no entry).

## Decision and fix (13 Dec)

Owner: keep the real-game rule and count the stuck game as a loss (`decisions.md`). Built test-first (43088407, then
bd5fff26): under the v3 reward a dead end is terminated with the step term plus r_loss (-1), on both routes; the
`run/dead_end` record and counter stay; legacy reward and v1/v2 unchanged (golden_v12 identical). From the next
training pass. Note for later readers: AO1's `episode_end` rows now show `truncated: false` for a v3 dead end; find
dead ends by `run/dead_end` or `dead_ends.jsonl`. Blockers-only review (Opus 5.5): none
(`advisor/v3_day1_dead_end_loss_review_opus.md`).
