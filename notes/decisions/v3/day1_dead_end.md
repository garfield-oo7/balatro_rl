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
2. **A pack opened with no hand cards.** **Confirmed as the mechanism** (exact route open until the replay below).
   jackdaw follows the game's `G.FUNCS.can_skip_booster` (button_callbacks.lua:2132-2141, ported in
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
- **Exact replay of the game**: REPLAY_PENDING

## What it means

REPLAY_PENDING
