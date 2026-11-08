# Stage 0: spike and freeze (prototypes)

Plan: `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (frozen v4 + erratum, sha256 3ea36fa8...), section 2 row 0
and section 3. **Everything here is a prototype.** A later stage's gate passes only through that stage's own tests.
Engines: Python side `~/.cache/jdvenvs/py-42404f6` (jackdaw 42404f6) with project code from the frozen checkout
`~/.t3/worktrees/balatro_rl/pre-rust-port` (tag `pre-rust-port` = main 38087c5); Rust side `~/.cache/jdvenvs/py-rust023`
(official 0.2.3 wheel, sha256 07d093d1...). No panel (100000-100299) or pilot (200000-200029) seed is used anywhere;
probe seeds are named strings or integers from 700000 up.

Code: `notes/decisions/rust_port/stage0/`. Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Status

| Item | What | Status | Result file |
|---|---|---|---|
| conv | Converter prototype `py_state_to_snapshot` (base: upstream b347a14 `py_export.py`); field audit; same-seed diff; load/re-export diff; `state_hash` stability | in progress | `stage0/convert.py`, `stage0/field_audit.md` |
| (i) | Exact bounds by board edit vs `Scorer.bounds`, combo by combo, 200 transferred states; certain-effect cases; Lucky at `normal` 8; Bull/Bootstraps `dollar_buffer` reproducer; Matador x boss | not started | |
| (ii) | `NOPEEK` boards vs Python `PseudoRandom` sequences; provenance test; scoring-path `pseudorandom` key audit | not started | |
| (iii) | Shop-origin boards via `from_dict`; Hiker, debuffed, scaling, editioned, Planet levels; `_passives` by engine step, 150 jokers, add and remove | `_passives`: **exact 1,816/1,816**; shop C stage-1 boards (pad route): **192/200 boards exact, 27,440 previews; the 8 others are the Bull/Bootstraps `dollar_buffer` fix (33 combos exact with it switched off) plus 1 Lucky-money combo open (goes to (i))** | `stage0/iii/` |
| (iv) | Frozen-context tally routes (swap, pad) per full-deck reader and per combination, every sampled-hand caller; `from_dict` recomputes `tally` | pad route on shop C stage 1: exact for Blue, Steel, Stone, Erosion, Driver's License alone and combined (in the (iii) boards); swap route and the other callers: not started | `stage0/iii/` |
| (v) | `debug_add` refill vs per-hand board: board classes where bit-equal | not started | |
| (vi) | `CompatGymEnv` tables vs 42404f6 entry for entry on transferred states (oversized, forced selection) | not started | |
| (vii) | Divergence depth: greedy, greedy-discard, 30 non-panel seeds, both engines | not started | |
| (viii) | `won` at an Ante 8 loss | verified in planning (facts / council r1-r2); recheck recorded here | |
| (ix) | Board and state counts and costs on 20 regenerated non-panel shop visits | not started | |
| (x) | `BoardSequence` on 10 regenerated stage-2 boards | not started | |

## Case x route table (filled as results come in)

| Case | Route | Exact? | Evidence | Cost |
|---|---|---|---|---|
| `_passives`, all 150 jokers, add and remove, editions, debuffed, decayed Turtle Bean, Oops with Oops, Eternal, crowded board | throwaway snapshot + `BuyCard` / in-place `SellCard`; clear `added_to_deck` and `eternal` on the throwaway | yes, 1,816/1,816 | (iii) below | about 5 ms per case (9.3 s / 1,816 incl. JSON) |

### (iii) `_passives` by engine step (prototype result, 9 Nov)

Route (plan section 3): throwaway snapshot = converted live shop state with the caller's baseline `hand_size`, phase
`shop`, no pack, `joker_slots` raised, `dollars` 10^6; add = the actual candidate dict in `shop_jokers`, `BuyCard 0`;
remove = the held joker sold in place, `eternal` stripped on the throwaway, `SellCard jokers i`. Read `game.hand_size`,
`game.probabilities_normal`. Python side: 42404f6 `scripted_shop._passives` on the same state (frozen checkout).
Base: first shop state of walk seed 700103 (no jokers held), plus a crowded board (Juggler foil, Oops, Stuntman, Turtle
Bean decayed to h_size 3, Troubadour).

| Cases | Count | Exact |
|---|---|---|
| add, 150 jokers x {none, foil, holo, polychrome, negative} (+ decayed Turtle Bean, second Oops) | 752 | 752 |
| remove, same set held (+ decayed Turtle Bean, one of two Oops, an Eternal Juggler) | 753 | 753 |
| add, debuffed candidate, 150 jokers | 150 | 150 |
| add onto the crowded board, 150 jokers | 150 | 150 |
| remove each of the 5 crowded-board jokers | 5 | 5 |
| add, candidate dict flagged `added_to_deck` (6 passive jokers) | 6 | 6 after the route clears the flag on the throwaway copy; 0/6 without (Rust's `BuyCard` skips a flagged card's passive) |

Python's fallback (baseline on an exception) fired for no joker in either direction (`/tmp` probe over 150 x add/remove x
{none, negative}), so the port mirrors no fallback. Every current `add` caller (`scripted_shop.py:299, 337, 539, 552, 577,
589, 644, 695`; `record_shop_labels.py:66`) passes a shop or pack candidate, which carries `added_to_deck` false; the
flag-clearing step is a guard, recorded for the reviewers. Scripts: `stage0/iii/passives_py.py`, `passives_rs.py`;
result `stage0/iii/passives_result.txt`.

### (iii)/(iv) shop C stage-1 boards on the pad route (prototype result, 9 Nov)

Python side (`stage0/iii/shopboard_py.py`): the first shop state of 5 walk seeds (700103-700107), with synthetic edits so
every reader fires (6 Hiker-touched cards, a stale debuff, Steel, Stone, Glass, Lucky, Bonus, Mult, Foil, Polychrome,
Gold and Red seals; variant `thin` also destroys 8 cards and enhances 12 more so Erosion and Driver's License fire).
`Valuation(raw, seed, n_hands=32, stage=1)` and its exact `_eval` loop (`set_rng_mode("independent", seed_base)`, one
`Scorer` per sample, every structural combo), asserted equal to `val.board()`. 20 boards per state: empty, plain,
editioned, scaling (values set), held-card effects, each full-deck reader alone and combined, Hiker + face jokers, random
jokers (Misprint, Bloodstone + Oops, mixed), Bull + Bootstraps, Acrobat/Dusk/Banner/Mystic Summit, the shop's own
candidates, Planet (Pair +1 level).
Rust side (`stage0/board.py` `shop_board`, `stage0/iii/shopboard_rs.py`): one `from_dict` board per sample (plan section 3
pad route: hand = the sampled cards' dicts by `sort_id`, debuff cleared, face up; deck = the rest plus one inert pad per
sampled card; `starting_deck_size` + pads; `bl_small` at Python's chips; `hands_left = hands`, `discards_left = discards`;
candidate jokers as dicts with new sort ids; Python's hand size, probabilities and levels; rng `NOPEEK{seed_base+k}`, empty
streams), every combo by `preview_play` on a clone.

| Result | Count |
|---|---|
| boards exact (every combo, every sample) | 192 / 200 |
| previews compared | 27,440 |
| boards with a difference | 8, all `money_bull` (Bull + Bootstraps) |
| differing combos with a Gold-seal card played | 33: all equal Python's total once the seal is removed on the Rust board (`iii/bull_gate_result.txt`) |
| differing combo with only a Lucky card's money roll | 1: open, see (i) |

Reading: the pad route reproduces Python's frozen shop view for every full-deck reader tested, alone and combined, and
the independent `NOPEEK` boards roll Python's values for Misprint, Bloodstone (with Oops), Space and Lucky mult. The Gold
seal case is the pre-named rule fix (Rust: Bull and Bootstraps read `dollars + dollar_buffer`, `joker/batch_b.rs:72-75,
165-169`; 42404f6: frozen money, `jokers.py:1078-1081, 1187-1196`) and passes the plan's gate (fixed effect switched off,
totals bit-equal). The Lucky money case under Bull needs a route that turns off only `lucky_money`; it is tried in (i).
Cost: about 1.7 ms per preview including one `from_dict` per sample (stage 1 boards would use the `debug_add` refill where
(v) proves it exact).

## Owner questions raised at this gate

None yet.

## Converter notes

(see `stage0/field_audit.md`)
