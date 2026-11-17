# Stage 0 item (x): `BoardSequence` on Rust 0.2.3 (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_x.md`); saved by the coordinator (the helper's harness refuses
report writes). Not a stage gate: Stage 3's parity tests must pass on their own. Engines: `py-42404f6` with the frozen
checkout's project code; `py-rust023`. Source lines cite `upstream/dev` 06b1ada (differs from v0.2.3 only in `run.rs`).
Game seeds: walk seeds 700103-700107 (first shop state of each tape); `SEQ` seeds `seed_base + k` = 700103000-700107015.
One core.

## Verdict

| Spec item (plan section 3) | Result |
|---|---|
| 1 `SEQ{seed_base+k}`, empty streams, carried | exact: stream state equals Python's on every key Python drew after every play (1,584/1,584) and round end (528/528) |
| 2 winner on clones in caller order, then played for real | exact: winners 1,584/1,584; the `step` total equals the winner's preview on every hand (asserted) |
| 3 re-edit from the frozen view + Python's carried set | exact: card, joker (incl. costs, stickers), consumable and hand-level mutations 1,584/1,584; hand size and probabilities equal after every play and round |
| 4 `dollars` = Python's running value | exact: `dollars` 176/176 samples; Bull/Bootstraps with no in-hand money source exact (`bull_plain` 144/144) |
| 5 blind chips out of reach until the last play; `hands_left = hands - h` | no scoring reader of `blind.chips` in either engine (audit below); final play on the `chips = 0` board equals the same play at `1e300` on 528/528 round ends (asserted); Acrobat, Dusk, Banner, Mystic Summit exact (`counters` 144/144) |
| 6 engine round end; held-card effects neutralised; created/destroyed cards undone | exact: payout, round RNG, jokers and consumables, pool flags 528/528 |
| 7 `jokers_removed` undo passives | exact: Ice Cream melts in play (16); Turtle Bean dies at round end, hand size undone; Gros Michel extinct (pool flag on 41 round ends) |
| 8 means and `dollars` bit-equal | means 171/176; the 5 others are the `dollar_buffer` rule fix, gate 7/7 |

On `bull_rich`, 7 of 144 hands differ in total; each plays the Gold-seal card (sort id 47) with Bull and Bootstraps
held (Rust `joker/batch_b.rs:72-75, 165-169`; 42404f6 `jokers.py:1078-1081, 1187-1196`). With the seal removed from the
Rust board the winner's total equals Python's on 7/7; winner, dollars and every later checkpoint stay equal. Reproducer:
`bull_rich`, seed 700105, k = 2, hand 6 (Rust 2516, Python 2130, gate 2130). **No case without an exact route; no owner
question.**

## Commands (from `stage0/x/`)

```bash
./run_batch.sh 4      # 5 seeds x 11 boards, N = 4 -> out/n4/, out/batch_n4.txt
./run_batch.sh 16     # N = 16 -> out/n16/, out/batch_n16.txt
python3 coverage.py out/n16/*.jsonl.gz > out/coverage_n16.txt
for c in no_gold no_shatterproof live_cashout no_card_reset; do S0X_CONTROL=$c ~/.cache/jdvenvs/py-rust023/bin/python -I seq_rs.py out/n4/seq<seed>.jsonl; done   # -> out/controls_n4.txt
```

Scripts: `seq_py.py` (replays the walk to its first shop; on `rich` seeds synthetic pool edits: Hiker bonus on 6 cards
incl. 2 Glass, Steel, 4 Glass, 2 Gold, Lucky, Bonus, Mult, Polychrome, Foil, Stone, Gold/Blue/Red seals incl. a Red seal
on a Gold card; `Valuation(raw, seed, n_hands=N, stage=2)` and a logged copy of `_sequences` with `play` verbatim plus
a winner capture; asserts the logged means and dollars equal `val._eval(...)` on every board); `rust_board_sequence.py`
(the prototype); `seq_rs.py` (Rust side + comparison); `coverage.py`; `spike_rs.py` (first probe).

## Boards

| Seed | Pool | Board | Jokers (edits) | Exercised (N = 16) |
|---|---|---|---|---|
| 700103 | rich | `scaling` | Hiker, Green Joker, Ride the Bus, Runner, Square | perma bonus carried on 144 hands; 10 shattered Glass cards carried with their bonus |
| 700103 | rich | `round_end_a` | Gros Michel, Popcorn, Turtle Bean (h_size 2), Golden Joker, Cloud 9 | `gros_michel` rolls, 11 extinctions; Turtle Bean decays and dies; payout every round |
| 700104 | plain | `bull_plain` | Bull, Bootstraps, Golden Joker, Rocket, Egg | money after each payout read as Python's |
| 700104 | plain | `round_end_b` | Cavendish, Gros Michel, Ice Cream, Gift Card, Egg (rental) | `cavendish`/`gros_michel` rolls; Egg and Gift Card bumps; rent |
| 700104 | plain | `counters` | Acrobat, Dusk, DNA, Banner, Mystic Summit | `hands_left`, `hands_played`, `discards_left` readers |
| 700105 | rich | `bull_rich` | Bull, Bootstraps, Hiker, Delayed Gratification, Cloud 9 | `dollar_buffer` (7 hands); Delayed Gratification payout |
| 700105 | rich | `levels_scaling` | Supernova, Obelisk, Ride the Bus, Square, Turtle Bean; Pair +6, Two Pair +4, High Card +3 | `played` counts carried; 36 Blue-seal Planets dropped; 24 Glass cards restored |
| 700106 | plain | `high_early` | Cavendish, Supernova, Obelisk, The Duo, Popcorn; Pair +10, High Card +8 | about 16,000 per hand from the first hand |
| 700106 | plain | `random` | Misprint, Bloodstone, Space Joker, Gros Michel, Business Card | 5 random streams; 16 extinctions; Business money on 34 hands |
| 700107 | rich | `rental_money` | Rocket, Golden Joker (rental), Gift Card, Egg (rental), Joker (rental) | 3 rents per round; negative sequence dollars |
| 700107 | rich | `held_mime` | Mime, Baron, Hiker, Ice Cream (chips 10), Popcorn (mult 4) | held Gold x Mime x Red seal at round end; Ice Cream melts; Popcorn dies |

## Checkpoints (all 11 boards)

| Checkpoint | N = 4 | N = 16 |
|---|---|---|
| hands compared / winners equal | 396 / 396 | 1,584 / 1,584 |
| scores equal (total, chips, mult, hand type) | 395 | 1,577 |
| `dollars_earned`, `jokers_removed`, RNG after play, mutations, state after play | 396 each | 1,584 each |
| rounds compared / payouts, RNG after round end, jokers and consumables, state, pool flags | 132 / 132 each | 528 / 528 each |
| samples with equal means / equal `dollars` | 43 of 44 / 44 of 44 | 171 of 176 / 176 of 176 |

After a play Rust drew no stream Python did not draw; after a round end the four target streams (`idol`, `mail`, `anc`,
`cas<ante>`) are restored (528 each). Cards compared on `center`, `front`, `base`, `ability`, `edition`, `seal`,
`stickers`, `costs` (`debuff`, `facing` are reset fields; `added_to_deck` left out).

**Controls** (each switches off one part of the route, each makes the comparison fail): `no_gold` breaks payouts on 4
boards; `no_shatterproof` breaks mutations (and `held_mime` scores); `live_cashout` breaks payouts everywhere and the Bull
scores; `no_card_reset` breaks mutations everywhere.

Prototype errors found and fixed: a shattered Glass card lost its Hiker bonus (Rust deletes it, `scoring.rs:586-634`;
fixed by the shatter-proof replay); `played_this_ante` set to `None` instead of removed.

## Rust side effects the prototype undoes

| Side effect | Rust source | Undone by |
|---|---|---|
| blind reward, hands-left money, interest in the cash-out | `round.rs:323-355` (:326-330, :335, :350, `SetCashout` :355) | `blind.dollars = 0`, `modifiers.no_extra_hand_money`, `modifiers.no_interest` (only readers `round.rs:335, 350`); payout = `sim.pending_cashout` (joker `calculate_dollar_bonus`, :345) + the dollar change at round end (rent, `round.rs:159-161`) - held Gold money |
| tags in the cash-out | `round.rs:349` | `tags = []` on the board |
| held Gold-card money | `round.rs:85-125` (:119; :136-137; Red seal and Mime repetitions) | subtracted as h_dollars x (1 + Red seal + Mime); $363 at N = 16 |
| Blue-seal Planet | `round.rs:140-145`, `event.rs:312` | consumables not in Python's set dropped (36) |
| idol / mail / ancient / castle re-rolls | `round.rs:214-217` -> `:282-320` via `ante_seed` (:276) | streams restored to pre-round values; targets frozen from the base |
| round eval phase, blind defeat, blind states | `round.rs:184-200`; `event.rs:259-260` | blind and `round_resets` rebuilt from the frozen view every hand |
| hand to discard, discard to deck | `round.rs:58`, `flow.rs:580`; `event.rs:244` | areas rebuilt from the pool every hand; the engine's deal never used |
| `unused_discards`, temp hand size, `discarded` and `forced_selection` flags | `round.rs:42, 208, 218-223` | frozen from the base every hand |
| `base.times_played`, `ability.played_this_ante` | `flow.rs:427-430` | reset from the pre-play card (6,316 and 5,306 resets); 42404f6 never wrote them; the control shows no scoring reader here |
| shattered Glass card deleted | `scoring.rs:586-634` | shatter-proof replay: the same play on a scratch copy with that card's Glass odds (`ability.extra`, read only by the shatter roll, `scoring.rs:598-605`) set to 1e308; post-play dict carried, `extra` put back (86 cards) |
| `current_round.hands_played`, game `hands_played` | `event.rs:226-230` | set per hand, frozen |
| `played_this_round` reset | `flow.rs:95-97` | never reached (stops at `round_eval`) |

`blind.chips` readers: 42404f6 `scoring.py:578-579, 1003-1004` (Mr. Bones, only at `hands_left == 0`, which the sequence
never reaches: `hands_left >= 1`, asserted); Rust `joker/batch_d.rs:779` (Mr. Bones at round end with `game_over`),
`event.rs:232` (`HandPlayedCheck`), `event.rs:279` (boss only), `round.rs:20, 328`: none on the scoring path.

## Limits (not shown here)

- Combo lists are Python's `structural_combos` from the dump; starting hand size and probabilities are Python's
  `_passives` outputs ((iii)'s route).
- Frozen counts: the Rust deck derives counts from the carried pool cards; Python's are frozen at view time. They agree
  unless a card changes enhancement or rank during the sequence (Vampire, Midas Mask, Strength): untested.
- Cloud 9 with a shattered 9 on the final play: untested (the shatter-proof board for the final play would close it).
- Destruction by a joker (not Glass): no route yet (the prototype asserts and stops; none occurred).
- Not exercised: Satellite (Rust reads `consumeable_usage.by_key`, Python `planet_types_used`), 8 Ball (G22), a
  Cavendish extinction, DNA's copy.

## Cost per sample (9 hands, 3 round ends)

Rust prototype 0.11-0.15 s; Python about 0.017 s (0.25-0.35 s per 16-sample board). Profile: 2.2 s of 3.4 s in Python
`deepcopy` of the base snapshot; engine `to_dict` about 0.9 ms, `from_dict` about 1.2 ms + JSON; 12 `from_dict` per
sample (+1 per shattered card). Untuned.
