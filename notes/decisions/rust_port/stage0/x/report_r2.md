# Stage 0 item (x), round 2: `BoardSequence` full-deck readers, changed tallies, destruction, Cloud 9 (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_x2.md`), answering council round 1 objection 1 (`notes/decisions/advisor/rust_port/stage0_sol.md`). The helper's harness refused the report write, so the coordinator saved this file. This is a prototype, not a stage gate. Engines: `py-42404f6` with the frozen checkout's project code, and `py-rust023`. Rust lines cite tag `v0.2.3`. Game seeds: walk seeds 700103-700107 only (first shop state of each tape). `SEQ` seeds are `seed_base + k`. Everything ran on one core (`taskset -c 5`). Coordinator spot-check: `out/batch_r2_n16.txt` per-board counters (hands 144, every "eq" 144, rounds 48, every round "eq" 48) on the sixth, cloud9 and license16 boards.

## Verdict

- Every new case is **exact by a stated route**: 20 boards, 2,880 hands, 960 round ends and 320 samples at N = 16. Winners, totals, mutations, RNG, payouts, dollars and means are all equal. Each route has a switched-off control, and every control except the stream-hygiene one makes the comparison fail.
- Round 1 is unchanged. `run_batch.sh 16` gives byte-identical Rust logs (apart from timing) on all 11 boards, including every "undone" counter. The Python logs are identical too.
- **No case without an exact route. No owner question from this round.**

| Case | Boards | Plain route (control) | Route | With the route |
|---|---|---|---|---|
| Readers alone and combined, no changed tally | `blue`, `steel`, `stone`, `erosion`, `license`, `readers_all`, `readers_scaling` (700103); `license` (700107, frozen 15) | already exact | round 1's board (pool + pads) | 8 x 144 hands, all equal |
| Changed tallies: Vampire, Midas Mask | `vamp_steel`, `vamp_stone`, `vamp_license`, `midas_steel`, `changed_all` (700105); `midas_license`, `changed_all` (700107); `sixth_vamp` (700104) | `no_frozen`: totals equal on 45, 82, 24, 101, 34, 29, 20, 139 of 144 | **F**: deck re-centred to the frozen counts | 8 x 144, all equal |
| Hand alone holds more enhanced cards than the frozen count, across 16 | `license_hand16` (700105) | `no_frozen` 16/144; `no_license_param` 20/144 | **F fallback**: Driver's License `extra` = 1 on the board | 144/144 (fired on 124 boards) |
| set_ability in play (`hands_played_at_create`, `played_this_ante`) | every Vampire/Midas board | `no_hpac`: mutations equal on 30, 28, 29, 46, 6 of 144 | **H** | all equal |
| Destruction by Sixth Sense | `sixth`, `sixth_vamp` (700104) | `no_sixth_route`: mutations 135/144, totals 143/144, means 15/16 | **D**: scratch replay with Sixth Sense debuffed | 2 x 144, all equal (8 sixes each) |
| Cloud 9, a 9 shattered on the round's last play | `cloud9_glass`, `cloud9_glassjoker` (700106) | `no_c9_route`: payouts 35/48, dollars 5/16 | **C** `nine_pad` | 2 x 48 round ends, all equal (17 such nines each) |

## Commands (from `stage0/x/`)

```bash
./run_batch.sh 16        # round 1, unchanged: out/n16/seq<seed>.*  (byte-identical Rust logs to round 1)
./run_batch.sh 16 r2     # round 2: out/n16/seq<seed>_<variant>.*, out/batch_r2_n16.txt
S0X_CONTROL=<c> ~/.cache/jdvenvs/py-rust023/bin/python -I seq_rs.py out/n16/seq<seed>_<variant>.jsonl --diffs
S0X_C9=shatterproof   ...same...                                           # -> out/controls_r2_n16.txt (all controls)
```

The dumps are gzipped in `out/n16/*.jsonl.gz`; `seq_rs.py` needs them unzipped. Uncompressed copies are in `/tmp/jru/x_out/r2/`. Round 1's rerun dumps are in `/tmp/jru/x_out/r1_rerun/`; they differ from round 1's dumps only by the new `frozen` key in line 1. The changed files are `seq_py.py` (new variants and boards; the dump header now records Python's frozen view counts), `rust_board_sequence.py` (routes F, D, C, H), and `run_batch.sh` (the `r2` list).

## Pools and boards

`seq_py.py` edits the raw shop state before `Valuation`, so both engines see the edits through the converter:

| Variant | Seed(s) | Pool edits | Frozen view (Python) |
|---|---|---|---|
| `readers16` | 700103, 700105 | 6 base cards deleted; 5 Steel (incl. a King and a Queen), 4 Stone, Glass, 3 Bonus, 2 Mult, Gold | Steel 5, Stone 4, enhanced 16, cards 46/52 |
| `readers15` | 700107 | as above with one Bonus fewer | enhanced 15 (Driver's License off) |
| `sixth` | 700104 | hand size 1; 12 cards changed to rank 6 (16 sixes); three sixes Bonus, Steel, Mult | Steel 1, enhanced 3 |
| `cloud9` | 700106 | 4 cards changed to rank 9; all 8 nines Glass | 8 nines |
| `license16` | 700105 | hand size 16; pool cut to 17: 4 base Kings + 13 Gold cards (ranks 2, 3, 4, 7, 8) | enhanced 13 |

Boards (jokers): `blue`, `steel`, `stone`, `erosion`, `license` (one reader each); `readers_all` (Blue, Steel, Stone, Erosion, License); `readers_scaling` (Steel, Stone, Erosion, License, Hiker); `vamp_steel` (Vampire, Steel, Hiker); `vamp_stone` (Vampire, Stone, Blue); `vamp_license` (Vampire, License, Erosion); `midas_steel` (Midas, Steel, Golden); `midas_license` (Midas, License, Hiker); `changed_all` (Vampire, Midas, Steel, Stone, License); `sixth` (Sixth Sense, Hiker, Blue, Cloud 9, Golden); `sixth_vamp` (Sixth Sense, Vampire, Hiker, Steel, Glass Joker); `cloud9_glass` (Cloud 9, Oops! All 6s, Hiker, Golden); `cloud9_glassjoker` (Cloud 9, Oops, Glass Joker, Hiker, Steel); `license_hand16` (Midas, License).

Exercised at N = 16 (Rust counters, `out/batch_r2_n16.txt`):

- Vampire stripped 39 Steel and 14 Stone cards in play on `vamp_steel`, and 31 and 21 on `vamp_stone`.
- Midas turned 96 base faces and 14 Steel faces Gold on `midas_steel`.
- `changed_all` on 700105 had 94 base faces turned Gold, 19 Steel and 19 Stone stripped, and 11 Steel faces turned Gold.
- Route F re-centred 469-638 deck cards per changed-tally board.
- Each sixth board had 8 sixes destroyed by Sixth Sense.
- Each Cloud 9 board had 46 Glass cards shattered, 17 of them nines on a round's last play.

## Case 1: full-deck readers on `BoardSequence`

Python freezes `steel_tally`, `stone_tally`, `enhanced_card_count`, `playing_cards_count` and `deck_cards_remaining` in `pure_score.scoring_view` (`pure_score.py:136-156`). `Valuation._view` builds that view once. The readers are at `jokers.py:1035-1090`, fed through `scoring.py:475-480`.

Rust derives the Steel, Stone, nine and enhanced tallies from the board's cards in `update_cards` (`cards.rs:253-332`), after every event in `settle` (`game.rs:300-320`). Readers: Steel Joker `joker/batch_b.rs:122`, Blue Joker `:140` (deck length), Erosion `:153` (`starting_deck_size - playing_card_count`), Stone Joker `:160`.

Round 1's board gives the frozen counts whenever no card changes in the sequence: the whole pool split into hand + rest, plus inert pads, with `starting_deck_size` raised by the pad count. All 8 reader boards were equal on every checkpoint, with Erosion reading 6 missing cards.

**Same-play timing (measured).** A Vampire strip or Midas conversion happens in the `before` step of the same play that the reader scores. Rust does not refresh the tally between `before` and `joker_main`:

- On route F the pre-play board holds the frozen count, and all 144 totals are equal on `vamp_steel`, although 39 Steel cards were stripped by the scoring play itself. A mid-play refresh would lower Steel Joker's X by 0.2 on those hands.
- On the plain route, an N = 4 `midas_license` probe gilded a face in hand 0 and that hand's total was equal. The mismatch began only at hand 1.

So one re-centred board is valid for every candidate combo, and no per-combo board is needed.

## Case 2: changed tallies

**What can change a card during a sequence play in 42404f6:**

- Vampire: `set_ability("c_base")` on scoring enhanced cards (`jokers.py:1797-1820`).
- Midas Mask: `set_ability("m_gold")` on scoring face cards (`jokers.py:2310-2326`).
- No other joker or scoring handler calls `set_ability`, `change_rank` or `change_suit`. `Card.change_rank` (`card.py:348`) is called only from `_apply_consumable_result` (`game.py:2566`, call at `:2597-2600`), reached from Strength (`consumables.py:625`) and the hand-wide rank change at `:1098`, so only through consumable use, which `BoardSequence` never performs. **No rank changes in sequence play.**
- Rust has the same two handlers: `joker/batch_b.rs:527-566`, `set_ability` at `card.rs:820-830`.

Neither handler can make a card Steel or Stone, so in a sequence the Steel and Stone carried counts can only fall below the frozen counts. The enhanced count can fall (Vampire) or rise (Midas on a base face).

**Plain route (control `no_frozen`)** fails on every changed-tally board. Reproducers:

- `vamp_steel`, 700105, k = 0, hand 3: Rust 142 (X 6.48), Python 158 (X 7.2). Steel Joker sees one Steel fewer.
- `midas_license`, 700107, k = 0, hand 1: Rust 549, Python 183. One Gold face lifts Rust's enhanced count from the frozen 15 to 16, so Driver's License fires in Rust only.

**Route F.** Every board's deck is re-centred so that deck + hand hold Python's frozen Steel, Stone and enhanced counts, using pads first, then rest-of-pool cards: to raise a count it adds Steel, Stone or Bonus; to lower the enhanced count it makes non-Steel, non-Stone enhanced cards base; it never re-centres a rank-9 card to or from Stone (Cloud 9's count). Deck cards are never scored or held, and only hand cards are carried back into the pool. This is `deckvalue/report.md`'s enhanced-pad route applied to every sequence board. Steel and Stone are always feasible here because the counts only fall; the route asserts this. Result: all 8 boards exact.

**Fallback (Driver's License only).** When the hand alone holds more enhanced cards than the frozen count and the two counts lie on different sides of 16 (needs a hand of 16 or more, `Valuation.max_size = min(pool, hand_size + 6)`), the board sets Driver's License's `extra` to 1. X1.0 is exact in floating point; the carried joker keeps its real `extra`.

- Fixture `license_hand16`: fallback fired on 124 boards, 144/144 hands equal.
- Control `no_license_param`: totals 20/144. Reproducer: k = 0, hand 1, Rust 2100, Python 700.

No joker-parameter scaling for Steel or Stone is needed in sequences, so `deckvalue/report.md`'s float caveat does not arise here.

**Route H (set_ability field differences, no score reader).** 42404f6's Vampire and Midas call `set_ability` without `hands_played`, which gives 0 (`card.py:214-294`), and rebuild the ability dict without `played_this_ante` (`:244-264`). Rust stamps `G.GAME.hands_played` (`card.rs:827`), as Lua's `card.lua:337` does. On a playing card the field has no reader (only Loyalty Card reads its own copy, `joker/mod.rs:396`). Detection: hand cards go on the board with a sentinel value (-7); only `set_ability` writes this field, so a changed value marks a call (including Midas re-gilding a Gold face). The carried card then gets Python's 0 and loses `played_this_ante` and `discarded`. Control `no_hpac` breaks mutations (6 to 46 of 144 equal). Reproducer: 700105 `vamp_steel`, k = 0, hand 1, card 45: Python 0, Rust 3.

## Case 3: destruction by a joker

**Inventory in 42404f6.** Phase 11 of `score_hand` (`scoring.py:929-963`) destroys a scored card in two ways: a joker answering `destroying_card` with `remove=True` (only Sixth Sense, `jokers.py:2168-2185`), and the Glass shatter roll. The other `remove=True` returns (`jokers.py:967, 1593, 1615, 2233, 2256, 2581, 2604, 2634`) remove jokers. Trading Card (`:1365-1374`) destroys only on a discard, which a sequence never makes. No round-end handler destroys a playing card. Python's `BoardSequence` keeps every destroyed card in its pool (class docstring). Rust's Sixth Sense: `joker/batch_d.rs:389-404`.

**Route D.** When a played six is missing after the play, and the play was a single 6 at `hands_played == 0` with Sixth Sense held, the six's post-play dict comes from a scratch replay of the same pre-play board with every Sixth Sense debuffed. Round 1's Glass route is unchanged. Any other missing card raises "no route"; none occurred.

**Stream hygiene.** Rust's Sixth Sense makes a Spectral (`create_consumable_later`, key `Spectralsixth<ante>`, plus `_resample2`). The consumable is dropped as in round 1, and the stream is put back to its pre-play value, so after a play Rust holds no stream Python lacks. Control `no_sixth_stream` leaves 42 + 6 Rust-only keys after plays and 14 + 2 after rounds; Python never reads them, so every comparison stays equal; this control demonstrates the checkpoint only.

**Results.** 16 x 9 hands on each of `sixth` and `sixth_vamp`, 8 sixes destroyed on each, all equal (on `sixth_vamp` together with route F and Vampire stripping). Control `no_sixth_route` (pre-play dict carried): mutations 135/144, totals 143/144, means 15/16. Reproducer: 700104 `sixth`, k = 0, hand 0, card 2, `perma_bonus` Python 5, Rust 0 (Hiker's bonus lost). At `SEQ_HANDS = 3`, Sixth Sense (first hand only) cannot fall on a round's last play.

## Case 4: Cloud 9 with a 9 shattered on the last play

Python's round end counts nines over the carried pool, shattered cards included (`game.py:1977-1992`). Rust deletes the shattered card in the play (`scoring.rs:586-634`) before its round end counts the nines. Round 1 restored the card only after the payout.

**Route C, `nine_pad` (default).** The prototype plays the last hand on its clone checkpoint; each 9 that this play destroys turns one deck pad on the round-end board into that card's rank (front and base). The play's destruction and every other effect stay real. Result: `cloud9_glass` and `cloud9_glassjoker` 48/48 payouts, 16/16 dollars, everything else equal (17 such nines each). Control `no_c9_route`: payouts 35/48, dollars 5/16. Reproducer: 700106 `cloud9_glass`, k = 1, round 0: Rust 10, Python 12.

**The brief's proposal, a shatter-proof board for the last play (`S0X_C9=shatterproof`), is not exact.** It is exact on `cloud9_glass` but fails on `cloud9_glassjoker` (totals 99/144, round jokers 22/48): Glass Joker grows only when a card really shatters. Reproducer: k = 1, round 0, Glass Joker X Python 4.0, Rust 2.5, then later totals 424 against 265. `nine_pad` is exact on both boards, so it is the route.

## What is exact and what is not

- Exact: every case above, on its route, with counts: each reader alone and combined, changed tallies by Vampire and Midas including same-play changes, the 16-card-hand Driver's License case, Sixth Sense destruction, Cloud 9 with nines shattered on the last play.
- No exact route missing. No owner question.
- Limits: hand size 1 and the 16-card hand are constructed fixtures. A Glass six destroyed by Sixth Sense was not built (42404f6's Sixth Sense pre-empts the shatter roll, `scoring.py:953`; Rust's order not checked). Pareidolia with Midas not tested. Satellite, 8 Ball, a Cavendish extinction and DNA's copy still unexercised (round 1's list). The route F counter counts re-centred deck cards per non-final board.
- Cost: unchanged order (0.10-0.17 s per sample on the Rust prototype).
