# P0 table-size probe (v3 build plan 4.0), 12 Dec 2026

Branch `v3-build` at `c9893ee78`, Linux, 2 cores, `nice`. Env: `make_native_env(honest_menu, discard_menu,
shop_actions, obs_version="v2")` with `actions=4096` (no subsample); two states re-checked at `actions=640`. Types 21/22 are
counted from jackdaw's vanilla mask (`_core.Game.action_mask`) on the same snapshot. Worst cases: snapshot edits (JSON,
or `debug_add` on a scratch game) loaded with `inject_snapshot`. Natural states: game seeds 789001-789399.
Scripts -> output (this folder): `probe.py` -> `probe_out.txt`, `probe_rows.json` (Q1, Q2, Q4); `natural.py` ->
`natural_out.txt` (natural Mega Arcana, random play); `checks.py` -> `checks_out.txt` (shop after a pack, full shop,
Q2 joker sweep).

## How the table is counted (code facts)

- **Entry order.** Entries are enumerated in action-type order 0..22. Types 21 and 22 are skipped (`table.rs:34,144`).
  The whole table is then subsampled to A, keeping the original order (`table.rs:209`). Shop rows are table entries
  0..cap-1. In shop phases, `shop_head` gives every index at or past the cap a logit of -1e8 (`scripts/shop_head.py:5,60`).
  An entry past the row cap therefore cannot be chosen.
- **Entries per targeting card.** A targeting consumable (held: UseConsumable 11; in a pack: PickPackCard 14) gives
  every combination of min..mod_num cards of the n-card hand, subsampled to 218 (`table.rs:110-118,183-196`,
  `action.rs:260-275`). Aura gives one entry per editionless hand card (`table.rs:194-203`). Any other consumable
  gives one entry.
- **Target sizes (measured `consumable_target_info`; no other Tarot or Spectral takes targets).**

  | Cards | min..max | Entries at n = 8 / 9 / 10 / 11+ |
  |---|---|---|
  | Star, Moon, Sun, World | 1..3 | 92 / 129 / 175 / 218 |
  | Magician, Empress, Hierophant, Strength, Hanged Man | 1..2 | 36 / 45 / 55 / 66 (78 at n = 12) |
  | Death | 2..2 | 28 / 36 / 45 / 55 |
  | Lovers, Chariot, Justice, Devil, Tower; Talisman, Deja Vu, Trance, Medium, Cryptid | 1..1 | n |
- **Idle entries.** Hand swaps and sorts appear only in `selecting_hand`. Joker swaps appear only in `selecting_hand`
  and `shop` (`table.rs:134-135`).
- **Formula, pack_opening.**
  `1 SkipPack + j SellJoker + k SellConsumable + sum(use of each held card) + sum(pick of each pack card)`.
- **Formula, selecting_hand at n >= 8.**
  `218 Play + 218 Discard + 2 sorts + 2(n-1) hand swaps + j sells + 2·max(j-1,0) joker swaps + k sells + sum(use)`.

## Q1: shop and pack_opening table length (192 rows)

| Case (pack_opening unless marked) | n | jokers | held | table | +21/22 |
|---|---|---|---|---|---|
| natural Mega Arcana, seed 789001 (World, Chariot, Strength, Devil, Wheel) | 8 | 0 | 0 | 145 | 145 |
| Mega Arcana Star, Moon, Sun, World, Death | 8 | 0 | 0 | 397 | 397 |
| Mega Arcana 5 x Strength-class (2-target) | 8 | 0 | 0 | 181 | 181 |
| no-dup max: Star, Moon, Sun, World, Strength | 8 | 5 | 0 / 2 / 3 (Magician, Empress, Hierophant) | **410 / 484 / 521** | same |
| Showman only: 5 x World, 0 / 2 / 3 / 5 held World | 8 | 5 | 0/2/3/5 | 466 / 652 / 745 / 931 | same |
| Showman only: 5 x World, 0 / 1 / 3 held World | 10 | 5 | 0/1/3 | 881 / 1057 / 1409 | same |
| Showman only: 5 x World, 5 held World | 12 | 5 | 5 | 2191 | 2191 |
| 5-card pack: Aura, Talisman, Deja Vu, Trance, Cryptid | 8 | 5 | 0 | 46 | 46 |
| natural Spectral pack, seed 789001 | 8 | 0 | 0 | 9 | 9 |
| shop: 4 cards (Star, Death, Jupiter, Hermit), $500, 10 jokers, 3 held | 0 | 10 | 3 | 38 | 40 (22: 2) |
| shop: 4 cards (2 jokers, Jupiter, Hermit), 6 jokers, 2 held | 0 | 6 | 2 | 29 | 31 (22: 2) |

**Natural sample.** We opened the Mega Arcana pack of 399 seeds (Charm Tag on the Small blind, then skip) on an
8-card hand, holding nothing:
- median table 139, p90 230, p99 314, max 341;
- **101 of 399 (25%) are longer than 192**, and none is longer than 640.

Uniform-random play over 399 games (`natural.py`):
- pack_opening: max 286, and 7 of 49 states longer than 192.
- shop: max 7, but only 12 shop states, because random play rarely beats a blind. Treat these counts as lower
  bounds.

**Types 21 and 22 in shop phases.** Neither is legal in `pack_opening` (`mask.rs:221-240`), so the count there is
always +0. In `shop`, RerollBoss is never legal (it lives only in `BlindSelect`, `mask.rs:157-166`). BuyAndUse adds at
most one entry per affordable, usable consumable among the shop cards, so at most the number of shop slots (2-4).

Without Showman no center is live twice (shop, pack, held: `set_ability` marks it used, `pools.rs:228-234,336`), so a
pack holds at most the 4 suit Tarots plus one 2-target card, and held cards are other ones. Duplicates need Showman.

**Verdict: 192 is not enough.** It fails on a natural Mega Arcana with nothing held in 25% of sampled packs. The shop
phase stays far below 192 (about 3 entries per joker). Minimum row cap at hand 8 and 5 jokers: 341 natural (observed,
nothing held); without Showman 410 (nothing held), 484 (2 held), 521 (3 held, Crystal Ball); with Showman 466 / 652 /
745. Derived, hand >= 11 with Showman (every suit Tarot at 218): `1 + j + k + 218(5 + k)` = 1534 at j = 5, k = 2.
Rows can never exceed A (the table is subsampled to A first), so a cap above 640 also needs A above 640.

## Q2: hand play against A = 640

Hand 8, 2 held World, by joker count (`checks_out.txt`):

| Jokers | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Table length | 638 | 639 | **642** | 645 | 648 | 651 |

Hand 8 with 5 jokers, by held cards (`probe_out.txt`):

| Held | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| World x k | 465 | 558 | **651** | **744** | **837** | **930** |
| Strength x k | 465 | 502 | 539 | 576 | 613 | **650** |
| Death x k | 465 | 494 | 523 | 552 | 581 | 610 |
| Chariot x k | 465 | 474 | 483 | 492 | 501 | 510 |

- At hand 10 with 5 jokers, 1 held World already gives 645, and 5 held World give 1349.
- Hand sizes above 8 occur: random play reached a 14-card hand (seed 789079), giving 464 entries with nothing held.
- At A = 640, the state with hand 8, 5 jokers and 2 held World (651 entries) is subsampled. Only 215 of 218 plays and
  212 of 218 discards survive, and the first non-play entry sits at index 215 instead of 218 (`probe_out.txt`, last
  block). The play and discard slots therefore move.

**Verdict: 640 is not enough.** It overflows at the base two consumable slots: any two of Star/Moon/Sun/World held
(184 use entries, the same as 2 x World) plus 2 or more jokers at hand 8. Minimum A at hand 8, 5 jokers, held suit
Tarots: 651 (2 held), 744 (3), 837 (4: all four suit Tarots, no Showman needed), 930 (5, Showman; 874 without it, the
fifth a 2-target card). Bound for j >= 1: `465 + 2(n-8) + 3(j-5) + sum over held of (1 + use)` (j = 0: 2 more),
`use` capped at 218. Derived, not run: 1349 (4 held) and 1568 (5 held) at n = 12, j = 5. The pack-phase minimums
from Q1 apply to the same A.

## Q3: BuyAndUse on a target-needing consumable in the shop

**Never legal.** The mask's `buy_and_use` asks `consumable_usable(id, check_use=false)` (`mask.rs:317-325`). For any
card with a selection size (`selection_size`: `min_highlighted`, or 1 for Aura; `legal.rs:237-244`), that check returns
false whenever the hand holds fewer cards than the size (`legal.rs:269-276`). The hand is empty in `shop` every time we
looked:
- the injected shop;
- all 12 random-play shop states;
- the shop after opening a Mega Arcana from it and finishing the pack, both by skipping and by picking.

Constructed case, shop cards [Star, Death, Jupiter, Hermit] at $500: the type-22 entity mask is
`[False, False, True, True]` (`probe_out.txt`). After a pack, with shop [Star, Jupiter] and World held, the type-22 mask
is `[False, True]` and UseConsumable has no entries (`checks_out.txt`).

So a BuyAndUse row is always a card without targets, and `default_targets` returns `None` for it
(`action.rs:333-336`, `legal.rs:290-292`). The engine never picks targets for a BuyAndUse.

## Q4: RerollBoss

- **Legality.** Legal only in `BlindSelect` (`mask.rs:157-166`), and only with $10 spendable and either Retcon, or
  Director's Cut while `boss_rerolled` is false (`select.rs:132-138`).
- **Measured** (Small blind, 3 jokers, Jupiter and World held):

  | Vouchers and money | Type 21 legal |
  |---|---|
  | no voucher, $100 | 0 |
  | Director's Cut, $100 | **1** |
  | Director's Cut, $100, already rerolled | 0 |
  | Director's Cut, $9 | 0 |
  | Retcon + Director's Cut, $100, already rerolled | **1** |

- **Index** (derived from the type-order loop, because type 21 is still skipped). There are no idle entries at
  `blind_select` (`table.rs:134-135`), and type 21 follows every type present there. Restored, it would therefore land
  last, at index = the current table length: `2 + sellable jokers + held consumables + usable no-target consumables`
  on the Small or Big blind, one less on the Boss (no SkipBlind).
- **Examples.** The measured case gives index 8 (table `[2, 3, 9x3, 10x2, 11]`). With nothing held the index is 2, or
  1 on the Boss. The index varies; it is not fixed.
