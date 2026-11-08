# Stage 0 item (vii): divergence depth, greedy and greedy-discard (PROTOTYPE)

9 Nov 2026, by an Opus 5.5 helper (brief `../helper_brief_ii_vii.md`); saved by the coordinator. Seeds 700001-700030
(non-panel), one process each. Full table: `out/compare.txt`.

## Setup

- **Python** (`py_players.py`): the frozen checkout's `baselines.ScriptedPlayer`, env built as `play_seeds` builds it
  (`RunWrapper(make_base_env(seed_prefix="BASE"))`, `env.reset(seed=sd)`). A logging wrapper around `best_play` stores
  every combo's total; the choice is unchanged. Game seed = `str(seed)` (`gymnasium_wrapper.py:257-258`).
- **Rust** (`rs_players.py`, prototype of the same rule): combos 1-5 cards in itertools order (42404f6's table order,
  `_card_combos`), filtered by Cerulean Bell's forced card; each scored by `preview_play` on the live game (copy mode);
  first strict maximum. Greedy-discard plays if the best score covers what the blind still needs or no discards are
  left; else keeps the best combo's scoring cards (if at least 2), discards the first 5 others, falls back to the
  closest offered discard. Other phases: first legal of CashOut, SelectBlind, NextRound, SkipPack. Ends at game over,
  a win or 600 steps.
- **Shop, both sides:** leave at once, never skip a blind, skip any pack (none opened; the fallback was never used).

```bash
OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I py_players.py
~/.cache/jdvenvs/py-rust023/bin/python -I rs_players.py
python3 compare.py > out/compare.txt
```

Compared every step: phase, ante, blind, hand fronts in order, action (type and fronts), dollars; chips, hands left and
discards left in `selecting_hand` only (outside a round the engines keep different leftover values, the converter walk's
timing classes); the episode end.

## Results

| Player | Seeds identical to game over | Steps | Hand decisions, best score equal | Combos scored, total equal |
|---|---|---|---|---|
| greedy | 30 / 30 | 318 | 201 / 201 | 43,422 / 43,422 |
| greedy-discard | 30 / 30 | 763 | 559 / 559 | 119,090 / 119,090 |

Divergence distribution: none, so no first divergence to classify and no prototype mismatch. Runs end at Ante 1
(greedy, all 30) or Ante 1-2 (greedy-discard: 21 and 9) after 0-4 blinds. Bosses met: Head, Pillar, Club, Hook, Goad,
Manacle, Psychic, Window.

## Scope and predicted divergence sources

Exact for play with no jokers, consumables or purchases, hand size 8 or 7, Antes 1-2. Not exercised:
1. The Hook with held-card effects: Rust's preview runs it, Python's scorer does not ((ii) HP5); the fix is the plan's
   `blind.disabled = True` (HP5d exact). The prototype has a `--hook-off` flag, unused here.
2. G22 `8ball` with full consumable slots: the live `8ball` stream desyncs, and later Tarot creation with it.
3. Hands of 9+ cards: above 218 combos 42404f6 subsamples with the env's numpy generator, which this prototype does not
   copy (the (vi) compatibility table does).

Divergence depth for players that shop (greedy + C, lookahead + C) is measured at Stage 3's T; the converter walk
(`../walks/`) already lists the engine classes such players will meet.
