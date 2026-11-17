# Stage 0 (iv): `deck_value` (shop C3) route against Python (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_deckvalue.md`). This is a prototype, not a stage gate. Engines:
`py-42404f6` with the frozen checkout's project code (`deck_value.py`, `scripted_shop.py`, `pure_score.py`), and
`py-rust023` (official 0.2.3 wheel). I read the Rust source at `~/personal_projects/jackdaw-balatro` tag `v0.2.3`
(ec7a49f). `~/.cache/jdrust/src` is v0.2.2 plus 2 commits. Game seeds: walk seeds 700103, 700104 and 700105 only.
`NOPEEK` seeds are `seed_base + k`. Everything ran on one core, one process at a time.

## Verdict

- **Pad route with enhanced pads: exact.** 30,444 boards, 134,892 combos, before and after the Tarot. This covers
  7 Tarots, 7 joker sets, 3 seeds and one opened-pack variant. Every combo's total is bit-equal.
- **Predicted failure: real.** A held Steel Joker or Stone Joker can meet more cards of its kind in the after-Tarot hand
  than in Python's frozen pre-Tarot pool. The plain route then fails on every combo: 0 of 96 equal in the natural cases,
  0 of 550 in the constructed ones. It occurred naturally on 20 boards: The Chariot, The Tower, and also **Death** when
  it copies a Stone card.
- **Joker-parameter route: exact on every case tried.** It sets `extra' = extra x pc / rc`. It was bit-equal on all 96
  natural combos and on all 550 constructed combos for Python counts 0, 1, 2 and 3, for Steel and for Stone.
- **It is not exact in general.** On an infeasible C3 board the deck holds none of the category. One Tarot adds at
  most one card of it (Chariot and Tower: one target; Death: one copy). So rc = pc + 1 always, as in all 20 natural
  cases. On that diagonal, for pc 0..60, the naive `extra'` misses by one ulp at Steel pc 19, 37, 38 and Stone pc 18.
  A float neighbour fixes Steel 19 and 38; nothing fixes Steel 37 or Stone 18. The port must check each board.
- **Real C3 play: the failing condition occurred 0 times.** In 1,024 `DeckValuation.value` calls on the 3 seeds, no
  call had Steel Joker or Stone Joker held. All 144 Chariot and Tower valuations had permutations where the after-hand
  holds more Steel (Stone) than the pool, because the pool had none. So the condition needs only the joker to happen.

## Commands (from `stage0/deckvalue/`)

```bash
./run_batch.sh 700103:main 700104:main 700105:main 700103:pack \
  700103:fail_steel_{0,1,2,3} 700103:fail_stone_{0,1,2,3}             # -> out/batch.txt, out/dv*.jsonl, out/dv*.rs.txt
S0DV_CONTROL=nofix ~/.cache/jdvenvs/py-rust023/bin/python -I dv_rs.py out/dv700103_main.jsonl > out/dv700103_main.nofix.rs.txt
python3 -I float_check.py > out/float_check.txt                        # plus the rc-pc <= 3 listing appended
~/.cache/jdvenvs/py-42404f6/bin/python -I c3_visits.py out/c3_visits.json 700103 700104 700105   # -> out/c3_visits.log
```

## Cases

`dv_py.py` replays each walk tape to its first shop state. In that state the deck holds 52 cards, and the hand and the
discard pile are empty. The script then makes synthetic edits:

- 2 Steel and 2 Stone cards.
- 12 Bonus, Mult or Wild cards, so 16 cards are enhanced (Driver's License fires).
- 6 cards deleted, so Erosion reads 52 - 46.
- Variant `pack` also moves 8 deck cards to the hand. Python's `deck_cards_remaining` is then 38 against a pool of 46,
  as inside an opened Arcana pack.

For each joker set, the script builds `raw2 = raw + jokers`, `Valuation(raw2, seed, n_hands=16, stage=1)` and
`DeckValuation(val, raw2, seed)`. The joker sets are none; Steel Joker; Stone Joker; Driver's License; Blue Joker;
Erosion; Steel + Stone + Blue + Erosion.

The Tarots are The Chariot, The Tower, Strength, The Hanged Man, Death, The Empress, The Star and Cryptid. Targets come
from `dv.candidates` on a random hand, as `arcana_estimate` builds them. One more target set holds a Steel or Stone pool
card, so that Death, The Tower and The Hanged Man change a counted card. `apply_tarot` returns None for Cryptid (its
result has `add_to_deck`), so Cryptid is not valued: 140 skips.

Per permutation, the dump holds `_score`'s exact loop: pool indices, with destroyed cards skipped; sort ids; every
structural combo's total, before and after. It also holds the changed pool cards as converted dicts. Assertions:

- The per-permutation bests equal `dv._score(...)`, before and after.
- `dv.value(...)` equals `p_hit x mean(after - before) / target` from those bests.
- The view's frozen tallies equal the dumped counts.
- After the Tarot, the pool's sort ids are unique and unchanged. Death keeps the left card's id.
- `export_card` of every unchanged pool card equals the base snapshot's dict: 46/46 on every seed.

The Rust side is `dv_rs.py`. The hand is the permutation's cards, using the after-Tarot dicts where changed. The deck is
the pre-Tarot rest of the pool, destroyed cards included, plus inert pads up to Python's `deck_cards_remaining`. The
script then re-centres the deck cards so that deck + hand hold Python's frozen Steel, Stone and enhanced counts. Deck
cards are never scored. It also sets `starting_deck_size = sds_py - pcc_py + len(deck) + len(hand)`. The rest of the
board follows `board.shop_board`: `bl_small`, `NOPEEK{seed_base+k}`, and Python's hand size, probabilities and levels.
Every combo is compared through `preview_play` on a clone.

A board is "pad-infeasible" when a held Steel (Stone) Joker meets more Steel (Stone) cards in the hand than Python's
frozen count. The same test with the 16 threshold applies to Driver's License. No deck edit can lower the derived
tally. Rust sets the tally in `crates/jackdaw-core/src/cards.rs:253-332` (`update_cards`). It counts over the
`playing_cards()` iterator at `game.rs:340-345` (deck, hand, discard and play), the line stage0.md cites.

## Per Tarot x joker set (3 seeds + `pack`, totals)

| Tarot | joker set | targets valued | boards | combos | equal | pad-infeasible boards | their combos | plain equal | joker-param equal |
|---|---|---|---|---|---|---|---|---|---|
| c_chariot | none | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_tower | none | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_strength | none | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | none | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | none | 19 | 608 | 2744 | 2744 | 0 | 0 | 0 | 0 |
| c_empress | none | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | none | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | steel | 20 | 633 | 2793 | 2793 | 7 | 62 | 0 | 62 |
| c_tower | steel | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_strength | steel | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | steel | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | steel | 19 | 608 | 2744 | 2744 | 0 | 0 | 0 | 0 |
| c_empress | steel | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | steel | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | stone | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_tower | stone | 20 | 638 | 2811 | 2811 | 2 | 13 | 0 | 13 |
| c_strength | stone | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | stone | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | stone | 19 | 607 | 2740 | 2740 | 1 | 4 | 0 | 4 |
| c_empress | stone | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | stone | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | license | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_tower | license | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_strength | license | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | license | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | license | 19 | 608 | 2744 | 2744 | 0 | 0 | 0 | 0 |
| c_empress | license | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | license | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | blue | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_tower | blue | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_strength | blue | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | blue | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | blue | 19 | 608 | 2744 | 2744 | 0 | 0 | 0 | 0 |
| c_empress | blue | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | blue | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | erosion | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_tower | erosion | 20 | 640 | 2824 | 2824 | 0 | 0 | 0 | 0 |
| c_strength | erosion | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | erosion | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | erosion | 19 | 608 | 2744 | 2744 | 0 | 0 | 0 | 0 |
| c_empress | erosion | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | erosion | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |
| c_chariot | combo | 20 | 633 | 2793 | 2793 | 7 | 62 | 0 | 62 |
| c_tower | combo | 20 | 638 | 2811 | 2811 | 2 | 13 | 0 | 13 |
| c_strength | combo | 19 | 608 | 2769 | 2769 | 0 | 0 | 0 | 0 |
| c_hanged_man | combo | 19 | 608 | 2684 | 2684 | 0 | 0 | 0 | 0 |
| c_death | combo | 19 | 607 | 2740 | 2740 | 1 | 4 | 0 | 4 |
| c_empress | combo | 19 | 608 | 2704 | 2704 | 0 | 0 | 0 | 0 |
| c_star | combo | 20 | 640 | 2735 | 2735 | 0 | 0 | 0 | 0 |

Totals: 952 targets valued, 30,444 feasible boards, 134,892 / 134,892 combos equal. 20 pad-infeasible boards hold 96
combos: 0 equal on the plain route, 96 equal on the joker-parameter route. The infeasible boards break down as follows:

- Chariot x {steel, combo}: 7 + 7 (pc 2, rc 3).
- Tower x {stone, combo}: 2 + 2 (pc 2, rc 3).
- Death x {stone, combo}: 1 + 1 (pc 2, rc 3). Death copies a Stone card onto a hand card.

Per seed: 700103 34,546/34,546; 700104 28,788/28,788; 700105 36,662/36,662; 700103 `pack` 34,896/34,896.

Control (`S0DV_CONTROL=nofix`, the (iii) pads with no re-centring, 700103 main): 32,893 / 34,546 combos equal. The
differences are in Chariot, Tower, Death and Empress under Steel Joker, Stone Joker, Driver's License and combo. So the
enhanced pads matter. Blue Joker and Erosion are exact even without them. The rest of the pool keeps the destroyed
cards, and the pads keep the deck length.

## Failure construction and the joker-parameter route

The modes are `fail_steel_<pc>` and `fail_stone_<pc>` on seed 700103. The pool is all 52 cards, with exactly pc Steel
(Stone) cards and Steel Joker (Stone Joker) held. The Chariot (The Tower) goes on the first base card. The script builds
16 permutations whose first 8 cards hold the target and every pc card, and scores them through `dv._score` (asserted
equal). After the Tarot, the Rust tally is rc = pc + 1 on every after board. The before boards (16 per mode) are exact
on the plain pad route.

| Joker | pc | rc | extra' (naive) | after combos | plain equal | joker-param equal | effect bit-equal |
|---|---|---|---|---|---|---|---|
| Steel | 0 | 1 | 0.0 | 62 | 0 | 62 | yes (Rust applies x1.0, Python skips the joker) |
| Steel | 1 | 2 | 0.1 | 74 | 0 | 74 | yes |
| Steel | 2 | 3 | 0.13333333333333333 | 69 | 0 | 69 | yes |
| Steel | 3 | 4 | 0.15000000000000002 | 70 | 0 | 70 | yes |
| Stone | 0 | 1 | 0.0 | 62 | 0 | 62 | yes |
| Stone | 1 | 2 | 12.5 | 74 | 0 | 74 | yes |
| Stone | 2 | 3 | 16.666666666666668 | 69 | 0 | 69 | yes |
| Stone | 3 | 4 | 18.75 | 70 | 0 | 70 | yes |

The before boards of each mode hold the same number of combos, all equal (`out/batch.txt`). On the plain route, the size of the difference matches one extra counted card,
for example Steel pc 1: Python 107, Rust 125; Stone pc 2: Python 105, Rust 130 (+25 chips).

Float check (`float_check.py`, `out/float_check.txt`), on the C3 diagonal rc = pc + 1, pc 0..60:

| Joker | pc misses | error in the effect | float neighbour fixes it |
|---|---|---|---|
| Steel (`1 + extra' x rc`) | 19, 37, 38 | -8.9e-16, +1.8e-15, -1.8e-15 | 19 and 38 (1 ulp); 37 none within 64 ulps |
| Stone (`extra' x rc`) | 18 | +5.7e-14 | none |

Every other pc up to 60 is bit-equal with the naive ratio. A one-ulp error in the effect may or may not change the final
total; I did not test that on boards. Footnote, the general range (rc pc+1..pc+14, not reachable from one C3 Tarot):
42/854 Steel and 43/854 Stone pairs miss, the first ones already at small pc (Steel (2, 11), Stone (1, 11)). The worst
error is 1.8e-15 in xmult and 1.1e-13 in chips. A neighbour fixes 16 Steel misses and no Stone miss.

## Count in real C3 visits

`c3_visits.py` runs the greedy hand player with `ShopController("C3")` through `play_seed`, as `ix/visits_py.py`
does, on 700103, 700104 and 700105. That gave 31 shop visits, 10 of them with deck valuations. There were 1,024
`DeckValuation.value` calls; 41 came from inside an opened pack, where the deck is smaller than the pool. The Tarots
were 15 kinds, 63 to 76 calls each, including 69 Chariot and 75 Tower.

The held joker sets were Abstract/Brainstorm/Ice Cream/Joker/Scary Face, Even Steven/Odd Todd/Stencil and similar.
**Steel Joker or Stone Joker held: 0 calls. Failing condition: 0.** Every pool had 0 Steel and 0 Stone cards, so each
Chariot or Tower valuation had permutations that would fail if the joker were held. The condition depends only on
whether the joker is held, which these three greedy games never reached. The sample is small; Stage 3 should still
count the case on its parity inputs.

## What is exact and what is not

- Exact: the pad route with enhanced pads on every tested Tarot and joker set, before and after. This covers Hanged Man
  destroys (Erosion and Blue read the frozen counts), Death, Strength, Star and Empress. It also covers the
  opened-pack case, where `deck_cards_remaining` is below the pool size.
- Exact on everything tried, not in general: the joker-parameter route. It was bit-equal for pc 0-3 (constructed) and
  pc 2 (natural). On the C3 diagonal rc = pc + 1 the float result misses at Steel pc 19, 37, 38 and Stone pc 18
  (pc <= 60). The port should check `extra' x rc == extra x pc` per board, try a float neighbour, and raise the owner
  question where both fail.
- Scope note: the `pack` variant's targets came from a random pool hand. Real `_decide_tarot` targets the dealt hand's
  cards. The route does not depend on which pool cards are the targets.
- Not tested: Driver's License crossing 16 in the hand alone. A hand holds at most 14 cards, so it cannot cross.
  Lucky cards (random) and Cryptid (not valued by C3) were also not tested.
- Files: `dv_py.py`, `dv_rs.py`, `run_batch.sh`, `float_check.py`, `c3_visits.py`, `out/`.
