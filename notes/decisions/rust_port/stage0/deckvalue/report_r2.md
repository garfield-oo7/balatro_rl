# Stage 0 (iv) `deck_value` round 2: the domain of the C3 joker-parameter route (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_deckvalue2.md`), answering council round 1 objection 2
(`notes/decisions/advisor/rust_port/stage0_sol.md`); the helper's harness refused the report write, so the coordinator
saved this text (lightly condensed, every number and line kept). Prototype, not a stage gate. Engines as round 1
(`py-42404f6` with the frozen project code, `py-rust023`). Only game seed: walk seed 700103 (first shop state); `NOPEEK`
seeds `seed_base + k`. CPU 4, one process at a time. Round-1 files unchanged. Coordinator spot-check: `out2c/combo_tower.rs.txt`
rows `18 19 1` (2,488/2,552 equal, first diff 13432 vs 13433) and `18 24 1` (4,892/4,972).

## Verdict

- **The route is not exact throughout the reachable domain.** First failing board: Stone pc 18, rc 19, hand size 19;
  Stone Joker infeasible, Steel Joker held with 2 Steel cards outside the hand, Abstract Joker left of both. One
  single-Stone-card combo per permutation scores **Python 13432, Rust 13433** (64 of 2,552 after-Tarot combos). No float
  neighbour fixes Stone 18. This is the owner question below.
- **The natural grid is exact.** 211 configurations, every pc 0-51, hand sizes 8-52, six cases. Joker-parameter route:
  309,477/309,477 after-Tarot combos and 310,439/310,439 before-Tarot combos equal; plain route 0 after-Tarot equal. The
  grid includes Steel 19, 37, 38 and Stone 18 (effect not bit-equal there, but no grid total changed; see "Why").
- **Domain.** `size` is the raw `hand_size`, capped by the pool. With distinct jokers and vouchers `size <= 18`, so
  pc <= 17; on the diagonal rc = pc + 1 every pc <= 17 is bit-equal for both readers, so the route is exact in that tier
  for any other held jokers (round 1's pad equality covers the rest of the board). Duplicate or Negative hand-size jokers
  make `size` unbounded in 42404f6; there the misses start at Stone 18 and Steel 19.
- **Driver's License.** Hand size 16 is reachable with distinct jokers, so a hand can cross 16 enhanced cards; then
  (frozen E = 14 or 15) the plain route fails every combo, and License `extra` = 1 is exact on all 3,862 combos.
- **Retraction.** Round 1's "a hand holds at most 14 cards, so it cannot cross" (`report.md`, "Not tested") is wrong.

## Commands (from `stage0/deckvalue/`)

```bash
./run2.sh      # stopped by hand after steel_chariot pc 30; partial dump renamed out2/steel_chariot_a.*
               # (its license_chariot and license_empress runs completed: out2/license_*.{jsonl,py.log,rs.txt})
./run2b.sh     # stone_tower, steel_chariot pc 31-51 (out2/steel_chariot_b.*), steel_death, stone_death -> out2/run2b.log
OMP_NUM_THREADS=1 taskset -c 4 ~/.cache/jdvenvs/py-rust023/bin/python -I dv2_rs.py out2/steel_chariot_a.jsonl > out2/steel_chariot_a.rs.txt
./run2c.sh     # float_check2, flip_predict, combo_tower boards, dv2_best, surrogate -> out2c/ (the failing board)
```

`run2c.sh` reproduces the inline first run in `out2/combo_tower*.rs.txt` line for line (timing differs). Files:
`dv2_py.py` (Python dump, `CASE pc:size ...`); `dv2x_py.py` (+ `S0DV2_NPERM`, `S0DV2_JOKERS_FIRST`, case `combo_tower`
with `pc:size:k`); `dv2_rs.py` (round 1's `dv_rs.py` + a License route); `dv2_best.py` (per-permutation best, mean gain);
`surrogate.py` (candidate fix); `float_check2.py`, `flip_predict.py` (offline arithmetic).

## 1. Domain derivation

**Size.** `deck_value.py:112`: `size = max(1, min(base._size_of(jokers), base.max_size))`, `jokers` = every held joker;
`scripted_shop.py:308-315` `_size_of` of the full held set is the raw `hand_size`; `scripted_shop.py:171`
`max_size = min(len(cards), hand_size + 6)`, so the `+ 6` never binds: **size = min(hand_size, pool)**.

**Hand-size sources in 42404f6** (`py-42404f6/.../jackdaw/engine`):

| Source | Effect | Lines |
|---|---|---|
| Base, Red Deck White Stake | 8 | `run_init.py:42`, `stakes.py:46` |
| Juggler | +1 | `card.py:763-764`, `data/centers.json:3022` |
| Troubadour | +2 | `card.py:805-806`, `centers.json:4542` |
| Turtle Bean | +5 bought, -1 per round | `card.py:790-791`, `centers.json:4591`, `jokers.py:2630-2640`, `game.py:2014-2015` |
| Paint Brush, Palette | +1 each | `vouchers.py:265-270` |
| Merry Andy | -1 | `centers.json:3246` |
| Stuntman | -2 | `card.py:810-811`, `centers.json:4250` |
| Ectoplasm, Ouija | -1 each | `consumables.py:1099, 1136`, `game.py:2728-2729` |
| The Manacle | -1, restored after the boss | `game.py:2458, 2220` |
| Juggle Tag | +3 for one round, reverted before the shop | `tags.json:204`, `game.py:258-261, 2190` |

Negative playing cards do not change `hand_size` in 42404f6 (`_draw_hand`, `game.py:1923`, reads only `hand_size`).
Distinct jokers: 8 + 1 + 1 + 1 + 2 + 5 = **18**. Duplicates: Showman lifts the exclusion (`card_factory.py:264-275`), a
Negative joker takes no slot (`game.py:2783`, `card.py:813`), Antimatter adds a slot (`vouchers.py:285-287`), Invisible
Joker and Ankh copy jokers; no cap found on `hand_size` (the Rust board accepted 52).

**Counts.** One Tarot adds at most one Steel or Stone card (Chariot and Tower one target; Death one copy,
`consumables.py:629-651`), so rc = pc + 1 and the hand holds all pc cards plus the new one: **pc + 1 <= size**. Every
infeasible after-board here had rc = pc + added (column `rc` in the `.rs.txt` files). **License** is a threshold
(`jokers.py:1087-1091`; Rust `batch_b.rs:192-195`): infeasible only when frozen E <= 15 and the hand holds >= 16 enhanced;
a Tarot adds at most 2 enhanced (Empress, Hierophant, Magician), so E is 14 or 15 and size >= 16, reachable with distinct
jokers.

**Diagonal arithmetic** (`out2c/float_check2.txt`, pc 0..500):

| Reader | Misses fixed by a float neighbour | Not fixable |
|---|---|---|
| Steel (`1 + extra' x rc`) | 19, 38, 155 | 37, 70, 144, 146, 149, 150, 154, 279, 286, 290, 296, 298, 299, 305, 306, 308 |
| Stone (`extra' x rc`) | none | 18, 70, 134, 148, 158, 161, 266, 277, 289, 293, 315, 322, 327 |

Every pc <= 17 is bit-equal for both readers.

## 2. Board-level test across the domain

Pool: 700103's first-shop 52-card deck with exactly pc category cards. Held: the reader, Juggler, Troubadour, Turtle Bean
(no scoring effect; stand-ins for the size); raw `hand_size = size`. Tarot on base card(s); 16 forced permutations put the
target(s) and every category card in the first `size` cards, so every after-board is infeasible. Each board on the plain,
naive joker-parameter and nudged routes; Python asserts dumped bests equal `dv._score`.

| Case | Configurations (pc : size) | Before equal | After combos | Plain equal | Joker-param equal |
|---|---|---|---|---|---|
| Steel Joker + Chariot | 84: pc 0-30 at max(8, pc+1) and +9; pc 31-51 at pc+1; 37:47, 38:48 | 154,351/154,351 | 154,351 | 0 | 154,351 |
| Stone Joker + Tower | 73: pc 0-20 two sizes, 21-51 at pc+1 | 118,978/118,978 | 118,978 | 0 | 118,978 |
| Steel Joker + Death copying Steel | 23: pc 1-20, 37, 38, 51 at pc+1 | 16,624/16,624 | 16,143 | 0 | 16,143 |
| Stone Joker + Death copying Stone | 23: same | 16,624/16,624 | 16,143 | 0 | 16,143 |
| License + Chariot, E = 15 | 3: sizes 16-18 | 1,446/1,446 | 1,446 | 0 | 1,446 |
| License + Empress, E = 14, 15 | 5: 14:16-18, 15:17-18 | 2,416/2,416 | 2,416 | 0 | 2,416 |

Death copying Steel is new; Death copying Stone stays in the case list. Per-row results: `out2/<case>.rs.txt` (Death's
after counts differ because it also copies rank and suit). The nudge column counts n/a rows as 0 (hence lower nudge totals
in `run2b.log`); where a nudge exists (Steel 19, 38) it was equal everywhere. The effect is not bit-equal at Steel 19
(sizes 20, 29), Steel 37/38 (38/47, 39/48), Steel Death 19, 37, 38 and Stone 18 (Tower 19, 28; Death 19); every total on
those rows is still equal.

**Why the natural grid could not flip.** Both engines compute `floor(chips x mult)` (`scoring.py:337`, Rust
`scoring.rs:660`). Stone 18: Rust's effect is 450 + 2^-44, Python's exactly 450; with hand chips C >= 62 the Rust sum rounds
back to the exact integer; with C < 62 (single-card plays only) it stays 1 ulp high, and even then an integer mult gives an
exact integer product that floor ignores. A flip needs a single-card play **and** a mult not exact in floats. Steel: with
every Steel card in hand, 15+ are held, each x1.5 on mult; a flip needs the exact product to be an integer (chips x base
mult divisible by about 5 x 2^(h-3)); `flip_predict.py` finds none at Steel 19 or 38, one at 37 only with all 38 Steel
held and C = 334 (`out2c/flip_predict.txt`).

## 3. The first failing board

Found by `flip_predict.py` (Stone 18 with Steel Joker feasible and k Steel cards outside the hand: mult x (1 + 0.2k),
inexact), confirmed on a board (64 forced permutations, `S0DV2_NPERM=64`).

- **Board** (`out2c/combo_tower_abs.jsonl`, `18:19:2`): 52-card pool, 18 Stone, 2 Steel, 32 base; held left to right
  Abstract Joker, Stone Joker, Steel Joker, Juggler, Troubadour, Turtle Bean; hand size 19; The Tower on a base card; all
  19 Stone cards in hand, the 2 Steel in the deck. Rust tally Stone 19 vs Python's 18; Steel 2 in both (pads).
- **Combo:** one Stone card as High Card level 1, C = 5 + 50 = 55; Abstract +3 x 6 jokers -> mult 19; Steel x1.4.
  Python 505 x 26.599999999999998 = 13432.999999999998 -> 13432. Rust (naive extra' = 23.68421052631579): chips
  505.00000000000006 x 26.599999999999998 = 13433.0 -> **13433**.
- **Counts:** 64 of 2,552 after combos differ at size 19, k = 2; 64 of 2,550 at k = 9; 80 of 4,972 at size 24. k = 1 and
  pc 17 (size 18) are equal. No float neighbour fixes it.
- **Reproducer:** `S0DV2_JOKERS_FIRST=j_abstract S0DV2_NPERM=64 ~/.cache/jdvenvs/py-42404f6/bin/python -I dv2x_py.py
  /tmp/jru/wb/w700103.jsonl out.jsonl combo_tower 18:19:2`, then `~/.cache/jdvenvs/py-rust023/bin/python -I dv2_rs.py
  out.jsonl`; first row reports `(0, ([0], 13432, 13433))`.
- **Reachability:** size 19 needs a duplicate hand-size joker (Showman, or a Negative/Invisible/Ankh copy), six jokers need a
  sixth slot (Antimatter or a Negative), plus an Arcana Tower that C3 values. Death copying Stone reaches the same count.
- **Board observation** (`out2c/combo_tower_abs.best.txt`): no per-permutation best changed and the mean gain was 0.0 in
  both engines, a property of the construction (every Stone card already in hand before the Tower), not evidence the
  valuation is robust. The difference stands at combo-total level.

**Candidate exact route (tested only on these 5 boards).** Replace the Stone Joker in its slot with a Stuntman (fixed
`+chip_mod`, no tally), `chip_mod = 25 x pc`: all 14,213 after combos equal (`out2c/combo_tower_abs.surrogate.txt`). Steel
analogue (a fixed-xmult joker, no tally, `1 + 0.2 x pc`) untested. Caveats: different key and rarity (Stuntman rarity 3,
Stone Joker 2), visible to anything reading joker identity or rarity (Baseball Card, Blueprint/Brainstorm copying it,
joker-count readers); Rust adds Stuntman's hand-size passive only on `add_to_deck`, and the board sets `hand_size` directly.

## Owner question (replaces round 1's predicted question)

C3 values a Tarot with Stone Joker (or Steel Joker) held when the hand holds every card of that kind plus the new one, at
an unfixable count (Stone 18, 70, 134, ...; Steel 37, 70, 144, ...; needs hand size >= 19 Stone or >= 38 Steel, i.e.
duplicate hand-size jokers). The joker-parameter route then gives combo totals 1 point from Python's (Tower, and Death
copying Stone). Options: (1) extend local compatibility with the surrogate route at these counts (identity caveats checked,
Steel tested) — helper's recommendation; (2) admit Rust's valuation for these counts as a named difference; (3) exclude
the case: fail closed and refuse the board.

## Not covered

Pools above 52 cards (arithmetic covers pc to 500); the opened-pack state (round 1 covered it on the pad route; the
infeasible condition depends only on the hand holding pc + 1 cards); a constructed Steel total flip; multi-seed and
multi-pool variation (one walk state); Lucky cards and Cryptid, as in round 1.
