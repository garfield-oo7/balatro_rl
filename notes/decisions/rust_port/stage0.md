# Stage 0: spike and freeze (prototypes)

**Gate: PASSED 9 Nov 2026 (council round 2: GPT-6.1-Sol AGREE `advisor/rust_port/stage0_sol_r2.md`; Claude Opus 5.5 AGREE `stage0_opus_r2.md`, refinements 1-6 recorded below as later-stage obligations).**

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
| conv | Converter prototype `py_state_to_snapshot` (base: upstream oracle exporter); field audit; same-seed diff; load/re-export diff; `state_hash` stability | **done (prototype)**: strict import, re-export and `state_hash` stable on 720 walk steps in every phase; the 207 differing transfer steps fall into 24 classes (16 conventions with a mapping, 1 converter gap, rule-fix candidates G09/G12/G38/G39/G41/G50/G57/G182/G205); with the mappings 90 steps remain, all ignorable or rule-fix candidates; the Stage 2 converter must keep tape history (classes A, M, F); sort ids to be renumbered by rank | `stage0/field_audit.md`, `stage0/conv_classes/report.md` |
| (i) | Exact bounds by board edit vs `Scorer.bounds`, combo by combo, 200 transferred states; certain-effect cases; Lucky at `normal` 8; Bull/Bootstraps `dollar_buffer` reproducer; Matador x boss | **exact on every field** for 260 states (13 variants, 3,128 combos x low/high) and 90 Matador x boss fixtures; Lucky under Bull/Bootstraps at `normal` 8 exact by a `lucky_money` stream edit (the predicted owner question has a local route); `dollar_buffer` differences pass the gate (Lucky high 476/476, Tooth+Matador 14/14); Cerulean Bell 352/352 with the forced flag cleared (refused without the edit) | `stage0/i/` |
| (ii) | `NOPEEK` boards vs Python `PseudoRandom` sequences; provenance test; scoring-path `pseudorandom` key audit | **exact**: 9 stream keys, hand-play and shop boards, 7,848 previews + 72 carried plays; `hashed_seed` 1,109/1,109; provenance 48/48 with a working control; key audit done. One rule-fix candidate: G22 `8ball` (stream only, score exact). Hook needs the plan's `disabled` edit (then exact) | `stage0/ii/report.md` |
| (iii) | Shop-origin boards via `from_dict`; Hiker, debuffed, scaling, editioned, Planet levels; `_passives` by engine step, 150 jokers, add and remove | `_passives`: **exact 1,816/1,816**; shop C stage-1 boards (pad route): **192/200 boards exact, 27,440 previews; the 8 others are the Bull/Bootstraps `dollar_buffer` fix (33 combos exact with it switched off) plus 1 Lucky-money combo open (goes to (i))** | `stage0/iii/` |
| (iv) | Frozen-context tally routes (swap, pad) per full-deck reader and per combination, every sampled-hand caller; `from_dict` recomputes `tally` | **pad** (shop C stage 1, `hand_pool` uses the same boards and seeds): exact, every reader alone and combined ((iii)); **swap** (lookahead, depth 1 and 2 nodes): exact 2,638/2,638 combos; **swap + low bound** (discard menu, honest counters): exact 2,587/2,587; `from_dict` derives the tallies from the areas (no stored tally; every edited deck scored right); **deck_value** (C3, pad route with enhanced pads): exact 134,892/134,892 combos (30,444 boards, 7 Tarots x 7 joker sets, 3 seeds, incl. an opened-pack deck); the frozen-count case (Steel/Stone Joker + Chariot/Tower/Death copying Stone) needs the joker-parameter route: 550/550 at counts 0-3, but 4 float misses at counts 18-38; 0 occurrences in 1,024 real C3 valuations. `BoardSequence` in (x) **Round 2 (council r1):** reader audit (`stage0/readers/report.md`): every reader of a frozen field, Classes A-E, per caller; C1 29,521/29,563 (42 = `dollar_buffer`), lookahead 2,754/2,754, discard menu 2,739/2,739; 8 more Tarot kinds 115,577/115,577 (15/15 valued kinds); new rule-fix candidate Stencil/Swashbuckler debuffed-joker count. C3 domain (`stage0/deckvalue/report_r2.md`): `size = min(hand_size, pool)`; exact for every board reachable with distinct hand-size jokers (size <= 18, 309,477/309,477 on a grid to pc 51 and size 52); first failing board Stone 18 / size 19 (needs duplicate hand-size jokers): owner decision 3 | `stage0/iii/`, `stage0/deckvalue/report.md`, `report_r2.md`, `stage0/readers/report.md` |
| (v) | `debug_add` refill vs per-hand board: board classes where bit-equal | **measured**: refill equals the per-hand board on every combo when the sampled cards carry only default per-card fields (front, seal, edition, enhancement) and the board has no full-deck reader and no random effect; differs with Hiker `perma_bonus`, with Steel/Stone/Erosion/License/Wild readers, and on random boards (shared rng); 29 us vs 4.5 ms per hand | `stage0/v/refill_result.txt` |
| (vi) | `CompatGymEnv` tables vs 42404f6 entry for entry on transferred states (oversized, forced selection) | **equal** on 8,404/8,832 builds (2,208 states x budgets 218/200 x 500/640 slots; entries, mask, numpy generator state); 404 differ only by the Aura expansion (equal with it off); 24 by round-eval sells (G203, explained; proposed compatibility edit (e)); `consumable_target_info` 1,347/1,347; native lockstep 171/172 runs equal to game over with (e), the one left is G38 | `stage0/vi/report.md` |
| (vii) | Divergence depth: greedy, greedy-discard, 30 non-panel seeds, both engines | **no divergence**: 30/30 seeds identical to game over for each player (1,081 steps, 162,512 combos equal); narrow scope (no jokers, Antes 1-2) | `stage0/vii/report.md` |
| (viii) | `won` at an Ante 8 loss | **rechecked**: at an Ante 8 boss loss the raw `Game.won` and `run.won` are **True**; `game_state().won` is False, `.done` True; at a win `game_state().won` True. The plan's route (`game_state()`, never the raw flag) is right | `stage0/viii/won_result.txt` |
| (ix) | Board and state counts and costs on 20 regenerated non-panel shop visits | **measured**: greedy + C, 34 visits (seeds 700201-700204): 7.7 boards and 247 hands per visit, 83% of hands refill-eligible; Python 0.30 s per visit, Rust estimated 0.12 s with the refill (0.52 s loading every hand). Greedy + C2 (stage 2), 22 visits: 2,232 hands per visit; Python 3.27 s, Rust estimated 6.4 s (one load per sequence hand) (the C2 Rust estimate is superseded by (x)'s prototype: about 30 s per visit, engine-only floor about 10 s) | `stage0/ix/cost_table.txt` |
| (x) | `BoardSequence` on 10 regenerated stage-2 boards | **exact** on 11 boards x 16 samples: winners, RNG on Python's streams, mutations, state 1,584/1,584 hands; payouts and round RNG 528/528; dollars 176/176; means 171/176, the 5 others `dollar_buffer` (gate 7/7); four negative controls each fail; untested cases listed **Round 2:** 20 boards (Blue, Steel, Stone, Erosion, License alone and combined; Vampire and Midas changed tallies, route F + License fallback; Sixth Sense destruction, route D; Cloud 9 shattered 9 on the last play, route C `nine_pad`) exact, 2,880 hands, 960 round ends. **Round 3:** Stencil, Swashbuckler, Abstract, Blueprint/Brainstorm, Throwback, Fortune Teller, Loyalty, Card Sharp exact, 15,120 hands, 5,040 round ends (route L). No rank change in sequence play | `stage0/x/report.md`, `report_r2.md`, `report_r3.md` |

## Case x route table (filled as results come in)

| Case | Route | Exact? | Evidence | Cost |
|---|---|---|---|---|
| bounds, chance jokers and Lucky at the Oops levels tested in (i) (no two-Oops `normal` 4 fixture yet: Stage 2), mixed, money fields | low/high board edits; per-joker odds; `lucky_money` stream edit at 5 <= normal < 15 | yes, every field (3,128 combos x 2) | (i) below | about 4 ms per combo (two loads + previews) |
| Lucky under Bull/Bootstraps at normal 8 (predicted owner question) | low: stream edit; high: rule fix `dollar_buffer`, gate passes | yes (low exact; high gate 476/476) | (i) below | as above |
| Matador x Tooth/Hook/Psychic/Eye/Mouth | caller edits (Hook disabled, Tooth pre-charge) | yes; Tooth+Bootstraps by the `dollar_buffer` gate (14/14) | (i) below | as above |
| shop C stage-1 boards, every full-deck reader alone and combined | pad route | yes (192/200 boards; 8 = `dollar_buffer`, Gold seal gate 33/33, 1 Lucky combo, closed in (i) by the `lucky_money` stream edit) | (iii) below | 1.7 ms per preview |
| `debug_add` refill (optimisation only) | clone + `debug_add` on an empty-hand board | yes only for: default per-card fields, no full-deck reader, deterministic board (Lucky cards in the sample count as random); else per-hand board | (v) | 29 us vs 4.5 ms per hand |
| lookahead nodes (depth 1, 2), every full-deck and counter reader alone and combined | swap: deck = live deck + hand minus node hand; `hands_left + 1` | yes, 2,638/2,638 | (iv) | one `from_dict` per node (about 2.5 ms) |
| discard menu (honest view, low bound) | swap + low-bound edits, live `hands_left` | yes, 2,587/2,587 | (iv) | as above plus the low edits |
| `NOPEEK` independent boards: successive rolls, every scoring key | seed-only rng section (`rng.seed = run.seed = NOPEEK<n>`, Rust's own `hashed_seed`, empty streams) | yes; `8ball` stream differs with full consumable slots (G22, rule-fix candidate, score unaffected) | (ii) | no extra cost |
| C3 `deck_value` (Tarot before/after), the 7 valued Tarots (Cryptid is never valued) x full-deck readers | pad route, pads carrying Steel/Stone/enhanced counts, deck length and `starting_deck_size` as Python's frozen view | yes, 134,892/134,892 combos on pad-feasible boards (the 96 combos on 20 pad-infeasible boards are the next row) | (iv) `deck_value` | as the pad route |
| C3 frozen-count case: Steel Joker + Chariot or Death copying Steel, Stone Joker + Tower or Death copying Stone, all such cards in the hand | joker-parameter route (`extra x python/rust count`), License `extra = 1` when the hand alone crosses 16; per-board float check | yes for every board reachable with distinct hand-size jokers (size <= 18; 309,477/309,477 grid, 20 natural boards, 550/550 built); **not** at Stone 18 / size 19 and the other unfixable counts (Stone 18, 70, 134, ...; Steel 37, 70, 144, ...; need duplicate hand-size jokers): Python 13432, Rust 13433 on 64/2,552 combos; owner decision 3 (stand-in joker where its check passes, else Rust's value, logged) | (iv) `deck_value`, `deckvalue/report_r2.md` | none extra |
| compatibility action table, every phase, budgets 218/200, 500/640 slots, oversized hands and tables, Bell | `CompatGymEnv` edits (a)-(d) (+ proposed (e)) | yes: 8,404/8,832 builds equal entry for entry incl. mask and generator state; 404 differ only by the Aura expansion; 24 by G203 (equal under (e)) | (vi) | about 1 ms per table (10 s for 8,832) |
| `BoardSequence` (stage 2), spec items 1-8; full-deck readers alone and combined; changed tallies (Vampire, Midas); Sixth Sense; Cloud 9 shattered 9; the 8 context readers | `RustBoardSequence` prototype + routes F (deck re-centred to frozen counts, License fallback), D (Sixth Sense scratch replay), C (`nine_pad`), H (`set_ability` fields), L (`loyalty_remaining`) | yes: round 1 1,584 hands; round 2 2,880 hands / 960 round ends; round 3 15,120 hands / 5,040 round ends; means 171/176 in round 1, the 5 others `dollar_buffer` | (x), `x/report_r2.md`, `x/report_r3.md` | prototype 0.11-0.15 s per sample (Python 0.017 s) |
| divergence depth, greedy and greedy-discard | same seed, same rule, copy-mode scoring | no divergence on 30/30 seeds each (narrow scope) | (vii) | - |
| `won` at an Ante 8 loss | `game_state().won` / `.done`, never the raw flag | yes | (viii) | - |
| shop visit counts and costs | (iii)/(v) boards; (x) sequences | measured and estimated | (ix) | C 0.12 s per visit est.; C2 see (ix) |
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
seal case is the pre-named rule fix (Rust: Bull and Bootstraps read `dollars + dollar_buffer`, `joker/batch_b.rs:72-76` (buffer), `:165-170` (Bull), `:199-205` (Bootstraps); 42404f6: frozen money, `jokers.py:1076-1081, 1185-1196`) and passes the plan's gate (fixed effect switched off,
totals bit-equal). The Lucky money case under Bull needs a route that turns off only `lucky_money`; it is tried in (i).
Cost: about 1.7 ms per preview including one `from_dict` per sample (stage 1 boards would use the `debug_add` refill where
(v) proves it exact).

### (i) exact bounds by board edit (prototype result, 9 Nov)

Python side (`stage0/i/bounds_py.py`): 260 `selecting_hand` states replayed from the walk tapes (seeds 700101-700143),
each with one injected variant (table below); combos = structural + 8 random; 42404f6 `Scorer(prepare_state(raw),
hand).bounds(combo)`, every returned field (total, chips, mult, hand type, dollars earned). Rust side
(`stage0/i/bounds_rs.py`): the converted state as a board, caller edits for `prepare_state`'s unadjusted view
(`hands_left + 1`; Hook disabled; Bell's forced selection cleared; Tooth: `dollars + len(combo)` before the preview).
*High*: `probabilities_normal = 1e9`, Misprint `min = max`. *Low*: a global N from the Lucky constants (1e-300 if the
live value is below 5; 5 if 5 <= live < 15; 1e9 if 15 or more); every chance joker with its own odds (Business,
Space, 8 Ball, Bloodstone, Reserved Parking, Gros Michel, Cavendish, Hallucination) gets `odds = N` when Python's low
roll would fire it (live >= odds) and `odds = 1e308` otherwise; Misprint `max = min`; at 5 <= live < 15 the
`lucky_money` stream is set to a value whose next 12 rolls are all >= 5/15, found offline from the board's own seed hash
with 42404f6's pseudorandom code (no live value copied).

| Variant | live normal | low | high |
|---|---|---|---|
| Misprint + Bloodstone; Space; deterministic | 1 | exact | exact |
| Bloodstone at one Oops (certain); Space at two Oops (certain) | 2, 4 | exact | exact |
| Lucky cards in hand at normal 1, 8 (mult certain, money not), 16 (both certain) | 1, 8, 16 | exact | exact |
| mixed: Misprint, Bloodstone, Space, Business, Lucky | 2 | exact | exact |
| mixed: Bloodstone, Business, Reserved Parking, two Lucky | 8 | exact | exact |
| Business + Reserved Parking (money only) | 1 | exact | exact |
| Bull + Lucky; Bootstraps + Lucky | 8 | exact | 276 of 476 combos differ: `dollar_buffer` (below) |
| Matador on Tooth (+ Bootstraps), Hook, Psychic, Eye (Pair, High Card used), Mouth (Pair, High Card), Club, Flint | 1 | exact except 7 Tooth combos | exact except 7 Tooth combos |

Controls and gates: without the `lucky_money` edit the low bound differs on 171 combos (dollars; totals under Bull and
Bootstraps), with it on none (`i/bounds_result_nolucky.txt`). The Bull/Bootstraps high differences pass the plan's
rule-fix gate: a board with every chance effect on except `lucky_money` gives Python's total on 476/476 combos
(`i/bounds_result_gate.txt`). The 7 Tooth differences are Matador's $8 read by Bootstraps under `dollar_buffer`; re-scored
without Matador the totals equal Python's 14/14 (`i/matador_gate_result.txt`).
Caveat, stated for the reviewers: "impossible" is `odds = 1e308` (or N = 1e-300), which fires only on a roll of exactly
0.0 (probability 2^-52 per roll); the rolls are deterministic per board, so Stage 2 can assert none is 0.0.
Cerulean Bell (30 states, a forced card set, Matador held): 352/352 combos exact low and high with `forced_selection`
cleared; without the edit Rust refuses a combo lacking the forced card (`IllegalActionError`), `i/bounds_result_bell.txt`.
Not yet covered here: Oops at two copies with Lucky (normal 4). Cost: about 2 previews per combo on one `from_dict` board each; 25 s for 6,256
previews including JSON.

### (iv) frozen-context routes (prototype result, 9 Nov)

Lookahead (`stage0/iv/swap_py.py`, `swap_rs.py`, `board.swap_board`): 80 `selecting_hand` states from the walk tapes,
each with one reader group injected (Blue; Steel + Stone; Erosion; Driver's License; Acrobat + Dusk; Banner + Mystic
Summit; all of them with Bull; plain), 5 Steel, 4 Stone and 11 Bonus cards in the deck and a Steel card in hand, and on
every other state 6 deck cards destroyed so Erosion reads 52 - 46 (checked: Erosion changes the total on all 82 combos
tried). Nodes as `Lookahead` builds them (play the best combo or discard a keep-set complement, refill from the local
deck, then one more play: depth 1 and 2), each scored on the frozen `prepare_state` view in copy mode. Rust: hand =
the node hand, deck = (live deck + live hand) minus the node hand, `hands_left + 1` fixed, live rng. **2,638/2,638
combos exact.**
Discard menu (same scripts, `S0IV_MODE=discard`): the honest view (`honest_scoring_view(player_view(raw))`, face-down
states skipped as Python skips them), `best_low`'s inner low pass per combo; reader groups plus Bloodstone + Misprint,
Bootstraps + Matador, Space + Oops. Rust: the swap board with the live `hands_left` (the view pre-lowered it) and the
(i) low-bound edits, Tooth pre-charge. **2,587/2,587 combos exact.** No Tooth state occurred in these walks (Stage 2's
discard fixtures include Bootstraps under The Tooth, as the plan requires).

## Rule-fix candidates found so far (each to be admitted individually where parity shows it)

| Fix | Rust source | 42404f6 | Reproducer | Where it shows |
|---|---|---|---|---|
| Bull and Bootstraps read `dollars + dollar_buffer` (pre-named in the plan) | `joker/batch_b.rs:72-76` (`dollars_with_buffer`), `:165-170` (Bull), `:199-205` (Bootstraps), `joker/api.rs:155-158`, `card.rs:1046` | `jokers.py:1076-1081, 1185-1196` (frozen money) | Gold seal (iii), Lucky money (i), Matador on The Tooth (i) | totals of boards with Bull/Bootstraps and an in-hand dollar source; gate passes everywhere (switched off: bit-equal) |
| Transfer-step classes O, M, Q, G, N, F, W, X (G182, G09, G39, G38, G50, G205, G57, G41) | see `conv_classes/report.md` | see there | `conv_classes/repro.py` | game flow after a play, sort, pack picks, round end; none changes a hand's score on a board. **G182 confirmed live upstream** (correction, Stage 1 council r1 Opus: commit 11580aa, an ancestor of v0.2.3, `docs/parity/gaps.md:130` 'Confirmed live ... on all 12 seeds tried'; `v0.2.3:crates/jackdaw-core/src/hand_eval.rs:62-66`; the capture is upstream's, not ours); G09's tie rule rests on the same `pairs` order; G182 changes dollars (To Do List). G12 and G40 stay candidates with incomplete evidence rows (no transferred-state reproducer yet; G40 Rust `select.rs:53` on, 42404f6 `engine/tags.py:231-234`): to complete before any parity gate admits them |
| G203: selling jokers and consumables at round eval (card.lua:1640-1653) | `crates/jackdaw-env/src/mask.rs:191-195` | `action_space.py:262-265` (CashOut and consumables only) | (vi) 700103 t=18 | the round-eval action table; **proposed handling: compatibility edit (e)** keeping 42404f6's round-eval legality (like edit (b) for G206), so tables stay equal entry for entry |
| G206: idle swaps legal at more decision points | `mask.rs:169, 197, 237-238` | `action_space.py` legality | (vi) | handled by the plan's edit (b) |
| Debuffed jokers counted by Joker Stencil and Swashbuckler (Lua `card.lua:4203-4207, 4240-4247`, no debuff test) | `cards.rs:333, 334-342` (count all) | `jokers.py:1123, 1995` (skip debuffed) | `readers/debuff_py.py`, `debuff_rs.py`: 22/22 combos differ per case, Rust = a Lua-rule patch of 42404f6 on all | reachable only through Crimson Heart (Ante 8 showdown boss) on the live-blind callers (lookahead, discard menu, honest/legacy views); not shop C, `hand_pool`, `deck_value`. Stage 2 fixture on a real Crimson Heart state |

**Correction (9 Nov, Stage 2 step 9, `stage2/build/notes_9_10.md` open issue 8):** 42404f6's Joker Stencil already counts a debuffed non-Stencil joker, as Lua does (`joker_count = len(jokers)`, `state.py:430`); it skips only a debuffed Stencil. Swashbuckler differs whenever any joker is debuffed. Reproducer: `tests/test_rs_rulefix_crimson.py`.
| Sixth Sense + Glass: Rust rolls `glass` for a non-debuffed Glass card even after a joker destroyed it (Lua 1.0.1o `functions/state_events.lua:957-968`) | `scoring.rs:586-602` | `scoring.py:931-958` (`if not destroyed`) | council r2 Opus, by source; fixture at Stage 3 | stream only: one extra `glass` draw shifts later Glass rolls; reachable in `BoardSequence` (route: restore the `glass` stream) and live play (Stage 1 lockstep) |
| Sixth Sense on a debuffed six: Rust and Lua destroy it and make a Spectral (`card.lua:2604`, no debuff test) | `scoring.rs:586-602` | `scoring.py:931-958` (`if sc.debuff: continue`) | council r2 Opus, by source; Stage 1 lockstep fixture | live game flow only (Valuation plays `bl_small` with debuffs cleared, `scripted_shop.py:162-166`); score unaffected |
| G22: 8 Ball rolls only with consumable room (b8e8bba; Lua `card.lua:3106-3120`) | `joker/batch_c.rs:183-187` | `jokers.py:2108` (always rolls) | (ii) HP4 | the `8ball` stream when slots are full; no score or dollars change |

### (ix) counts and costs (prototype estimate, 9 Nov)

Python: greedy + arm C and greedy + arm C2 through `scripted_shop.play_seed` on non-panel seeds 700201-700204
(`ix/visits_py.py`, `Valuation._eval` and `Scorer.total` wrapped to count; refill eligibility per (v)'s class rule).
Rust primitives measured on the (iii) boards (`ix/rust_costs.txt`): `from_dict` 2.0 ms, `clone` 9 us, `preview_play`
17 us, refill 29 us per hand; the prototype's own `shop_board` edit + load takes 5.4 ms because it deep-copies the whole
base dict in Python, which the Stage 2 module should avoid. Stage 2 hands are costed as one load + previews + one real
play (0.1 ms, assumed) plus one load per round end; (x) replaces that with a measurement. Speed is not a gate (plan
section 10); the plan's forecast for C (0.12-0.5 s per visit) holds. **C2, reconciled with (x)'s measurement:** the
untuned (x) prototype takes 0.11-0.15 s per sample against Python's 0.017 s; a C2 visit holds about 248 sequence
samples (2,232 hands / 9), so about 30 s per visit against Python's 3.3 s; with the Python `deepcopy` removed the
engine-only floor (12 loads of about 1.2 ms per sample) is about 3x Python (about 10 s per visit). The estimate line
above (6.4 s) undercounts round-end boards and JSON conversion; (x)'s figure replaces it.

### (iv) `deck_value` (C3): route, its domain, and owner decision 3 (9 Nov)

`DeckValuation._score` scores the Tarot-changed pool cards on C's frozen view of the **live** state
(`deck_value.py:140-155` builds `base._view(...)` from `self.raw`), so Python's tallies (`steel_tally`, `stone_tally`,
`enhanced_card_count`, `playing_cards_count`, `deck_cards_remaining`; read by the jokers through the snapshot,
42404f6 `scoring.py:475-480`) are the counts before the Tarot. Rust derives the tallies from the cards on the board each
frame (`game.rs:340-345`). Route: the pad route with synthetic pads carrying the enhancements needed so that deck +
hand reproduce the pre-Tarot counts (Steel, Stone, enhanced), deck length and `starting_deck_size` as in (iii). It is
exact whenever the changed hand holds no more cards of a category than the whole pre-Tarot deck. It cannot be exact when
a held Steel Joker (or Stone Joker) meets a Tarot that adds that enhancement (The Chariot, The Tower) and every card of
that category in the deck (often none) is in the sampled hand: Python's frozen count is then lower than the cards Rust
sees, and no board edit lowers a derived tally. ~~Driver's License is never affected (16 cards cannot be crossed by a hand of at most 14)~~ **Retracted in round 2:** C3's size is `min(hand_size, pool)` (`deck_value.py:112`, `scripted_shop.py:171, 308-315`; the `+ 6` never binds), hand size reaches 18 with distinct jokers and is unbounded with duplicates, so License can cross 16 (route: `extra = 1`, exact 3,862/3,862). Blue Joker and Erosion are adjusted by pads. Candidate local route for the failing case: scale the held
joker's own `extra` on the board by Python's count over Rust's (Steel Joker `1 + extra x count`, Stone Joker `extra x
count`): exact when Python's count is 0 (`extra = 0`), otherwise only where the float result is bit-equal, checked per
board. Prototyped against Python below; its domain is closed by round 2 (owner decision 3 for the residual).

**Measured (9 Nov, Opus 5.5 helper, `stage0/deckvalue/report.md`; seeds 700103-700105).** Pad route with enhanced pads: 30,444 boards, 134,892 combos before and after the Tarot, all bit-equal (7 Tarots x none / Steel / Stone / License / Blue / Erosion / all four together; an opened-pack variant with Python's deck count 38 under a pool of 46). Without the enhanced pads 1,653/34,546 differ (control). The frozen-count failure is real: 20 natural boards (Chariot, Tower, and also **Death copying a Stone card**, not predicted), plain route 0/96; built on purpose at Python counts 0-3, plain 0/550, joker-parameter route 550/550. Not exact in general: on the C3 line (Rust count = Python count + 1) the float result misses by 1 ulp at Steel 19, 37, 38 and Stone 18 (checked to 60); a neighbouring `extra` fixes Steel 19 and 38, nothing fixes Steel 37 or Stone 18, so Stage 2 checks the route per board (round 2 below). Real C3 play (greedy + C3, same seeds): 1,024 Tarot valuations (69 Chariot, 75 Tower), Steel and Stone Joker never held, so 0 occurrences. Cryptid is never valued (`apply_tarot` returns None). Citation fix: Rust sets the tallies in `crates/jackdaw-core/src/cards.rs:253-332` (v0.2.3); `game.rs:340-345` is the card list they are counted over.

**Round 2 (9 Nov, `stage0/deckvalue/report_r2.md`, seed 700103).** Domain: hand-size sources in 42404f6 (table in the report) give size <= 18 with distinct jokers, so pc <= 17, where every count is bit-equal for both readers. Board grid (pc 0-51, size 8-52; Steel + Chariot, Stone + Tower, Steel + Death copying Steel (new), Stone + Death copying Stone, License + Chariot, License + Empress): joker-parameter route 309,477/309,477 after-Tarot combos, plain route 0. First failing board (built from `flip_predict.py`): Stone pc 18, size 19, Abstract + Stone Joker + Steel Joker with 2 Steel cards in the deck: one single-Stone-card play scores Python 13432, Rust 13433 (64 of 2,552 combos); no float neighbour fixes it. Candidate stand-in route (Stuntman at `chip_mod = 25 x pc`): 14,213/14,213 on 5 boards; not identity-safe (rarity 3 vs 2; Baseball Card, Blueprint/Brainstorm, joker identity readers), Steel analogue untested. Owner decision 3 below.

## The frozen-count class (closed by routes, one residual decided by the owner)

Python froze the deck counts (`steel_tally`, `stone_tally`, `enhanced_card_count`, `playing_cards_count`,
`deck_cards_remaining`) when it built a scoring view; Rust derives them from the board's cards every frame
(`cards.rs:253-332`). Two callers change cards after the view is frozen. **`BoardSequence`**: Vampire and Midas Mask
(the only in-play card changes; no rank change in sequence play) are exact by route F (deck re-centred to the frozen
counts; Steel and Stone only fall, so always feasible) plus the License fallback ((x) round 2). **`deck_value`**: exact
by enhanced pads, and by the joker-parameter route when pads are infeasible, on every board reachable with distinct
hand-size jokers; the residual at unfixable counts with duplicate hand-size jokers is owner decision 3.

## Proposed compatibility measure for the council

**(e) Round-eval sell legality** (from (vi)): `CompatGymEnv` keeps 42404f6's round-eval table (no SellJoker /
SellConsumable at round eval), as edit (b) keeps 42404f6's idle legality. Reason: the one-to-one rule and table equality
entry for entry; trained policies' indices keep their meaning. G203 stays recorded as a rule fix the policy cannot use.
Alternative: admit G203 (round-eval UseConsumable indices then shift). Coordinator recommends (e). **Round 1: both reviewers accept (e)** (Sol, Opus), with the conditions that Stage 1 asserts the round-eval table equals 42404f6's entry for entry and that G203 is recorded as never admitted (a rule fix the policy cannot use).

## Owner decisions (9 Nov)

1. Retrain scope: **B**, shortest chain first (run07 -> teacher data -> gapw01 -> ft01 -> shop01b -> shop02 -> shop03), the
   rest a dated backlog. Applies at Stage 7.
2. Upstream filings beyond the Aura PR: **none now**.
3. **C3 frozen-count residual** (raised at this gate, answered 9 Nov): where neither the pads nor the joker-parameter
   route give Python's value (unfixable counts, e.g. Stone 18 / size 19), use a stand-in joker with a fixed effect at
   Python's exact value where its per-board check passes (no joker identity or rarity reader affected); otherwise use
   Rust's value, meaning **the joker-parameter route's output** (on the failing board 13433 against Python's 13432; the
   plain derived-tally board, 14098 there, is never used), and log each case with its count. Applies at Stage 3's `deck_value` build; the stand-in's identity
   caveats and the Steel analogue are Stage 3 tests.
4. No from-scratch longer-training experiment after the port (not added to the backlog).

## Owner questions raised at this gate

1. C3 frozen-count residual: raised 9 Nov with the round 2 facts, answered (owner decision 3). None open.

## Stage 2/3 obligations from Stage 0 (each passes only under its own stage's tests)

- Bounds (Stage 2): size the `lucky_money` stream search to the board's worst-case roll count (Lucky cards x retriggers:
  Red seal, Dusk, Seltzer, Hack...) or assert after each preview that the stream advanced at most n times; fail closed;
  assert no relevant roll is exactly 0.0; add the two-Oops Lucky fixture (`normal` 4) and retrigger cases (Sol r1 ref 3,
  Opus ref 5). The (i) bounds `dollars` overwrite is a total-only switched-effect control, labelled as such (Sol Q2).
- Rule-fix evidence (before any admission): G12, G40 rows and transferred-state reproducers; G38 with the Lua
  `CardArea:emplace` line; G182/G09 marked unconfirmed against vanilla (Sol ref 4, Opus ref 6).
- Stencil/Swashbuckler debuff fixture on a real Crimson Heart state (Stage 2).
- C3 (Stage 3): Rust `UseConsumable` reproduces Python's after-Tarot dicts per valued Tarot kind (Death copy fields,
  Strength rank wrap, Hanged Man destroy, suit changes), and Fortune Teller's Tarot count and the consumables area are
  restored after it (or the after-Tarot board is built by `from_dict`); a Fortune Teller board in the C3 parity inputs
  (Opus ref 3, reader audit); the stand-in route's identity caveats (Baseball Card, Blueprint/Brainstorm, joker-count
  readers) and the Steel analogue (owner decision 3).
- `hand_pool` per-hand outputs in Stage 3's A gate (Opus ref 9).
- (vii) is narrow (no jokers, Antes 1-2): Stage 1's T on 30 seeds and Stage 3's T (greedy + C, lookahead + C) are the
  real divergence tests (Opus ref 8).
- (x) remaining: a Glass six destroyed by Sixth Sense (order differs, see the rule-fix table; BS route: restore Rust's `glass` stream after such a play), Pareidolia + Midas, Satellite, 8 Ball (G22),
  Cavendish extinction, DNA's copy, a Negative joker, Blueprint copying Loyalty: Stage 3 fixtures; any mismatch is
  rebuilt, admitted as a proven rule fix, or blocks that gate.
- Valuation's board cache keys on `(chips, mult)` only (`scripted_shop.py:202`); the port keeps it; Stage 3's A gate includes a board pair differing only in `played` counts (Card Sharp, Supernova) (Opus r2 ref 6).
- Owner decision 3 stand-in check (Stage 3) also covers `sell_cost` (Swashbuckler, Temperance sum it: the stand-in carries Stone Joker's) and excludes any reader of `center` keys, next to Baseball Card and Blueprint/Brainstorm (Opus r2 ref 3). Stage 3's gate cites this file's "Owner decisions" 3 and the TSV row as the source of the allowed difference (the plan is hash-frozen) (Opus r2 ref 2).
- BS round-end money readers (Stage 3 fixtures or argument): Delayed Gratification (`discards_left`, `discards_used`), Satellite (planet usage), interest (money, cap) and To the Moon; expected equal by construction (frozen view, the sequence never discards) (Opus r2 ref 4).
- Sixth Sense fixtures: Glass six (Stage 3 BS, `glass` stream restore) and debuffed six (Stage 1 lockstep) (Opus r2 ref 1).

## Converter notes

(see `stage0/field_audit.md`)
