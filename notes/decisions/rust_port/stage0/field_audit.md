# Converter field audit (Stage 0 PROTOTYPE)

`convert.py` maps a 42404f6 state to `jackdaw.snapshot/1`. Base: upstream's oracle exporter
`tests/parity/py_export.py` at 0ca1802 (verbatim copy in `upstream_0ca1802/`; the b347a14 version, one commit after
42404f6, is in `upstream_b347a14/`). Every edit for 42404f6 is marked `42404f6:` in the code. The Stage 2 converter
replaces this prototype; this file is the list it starts from.

## Checks passed by the prototype

- Strict import: every converted state of 43 walks (720 steps, all phases: blind_select, selecting_hand, round_eval,
  shop, pack_opening) loads with `Game.from_dict`; Rust's re-export equals the converted dict (no field rewritten on
  import); `state_hash` is stable across a load/re-export cycle.
- Same seed, same opening: a converted fresh state equals Rust's native state for the same seed string in every field
  except A4, A6, A7 (deck order, sort ids, every rng stream but `orbital`).
- `rng.hashed_seed` equals Rust's own on 43/43 walk seeds and on 1,109 seed strings ((ii)).

## Rows: edits made in the prototype

| Id | Field | Rust schema | 42404f6 | Prototype mapping | Evidence |
|---|---|---|---|---|---|
| A1 | `added_to_deck` | true for owned jokers and consumables; playing cards only when bought / Standard pick / DNA / Cryptid (schema :164) | no attribute; passives of a debuffed joker stay on (no G15) | jokers, consumables true; every other card false | strict import; class F (G205) shows the picked-card case needs the tape |
| A2 | `blind` | empty blind (`key ""`, `prepped` true) before the first select and from each defeat on (schema :137-138) | `None` before the first select | empty blind when 42404f6 has `None`; class B: also when no blind state is "Current" (to add) | strict import; walk class B, Z |
| A3 | `blind.prepped` | Fish / Crimson Heart one-shot flag | no attribute | `getattr(blind, "prepped", False)` | to check at Stage 2 with Fish and Crimson Heart fixtures |
| A4 | `game.orbital_choices`, `rng.streams.orbital` | Orbital hands rolled when the blind-select screen is built (G40) | rolled at tag use | `{}`, no stream | strict import; G40 rule difference, reaches only the Orbital Tag |
| A5 | `game.hand_sort` | `"desc"` or `"suit desc"` | `gs["sort"]` | copied from `gs["sort"]` | strict import |
| A6 | playing-card `costs` | $1 / $1 (G122) | $0 / $0 | kept as 42404f6's (no reader: playing cards are never sold, pack picks free) | class K |
| A7 | `current_round.hands_left`, `discards_left` before the first blind | refilled at cash out | refilled at select | kept; ignored in blind_select comparisons | class H (mapping below) |

## Rows: mappings to add (from `conv_classes/report.md`; the mapped run cut differing steps from 207 to 90)

| Class | Mapping | Needs the tape? |
|---|---|---|
| B, Z | empty blind when no blind state is "Current" | no |
| D | `blind_on_deck`: round_eval step back one slot; shop: step back when that slot is "Defeated", and "Select" -> "Upcoming" | no |
| T | at round_eval, run 42404f6's `reset_round_targets` on a copy (exact 41/41) | no |
| A | next ante's blinds at round_eval after a boss: pre-defeat values from the last selecting_hand state | yes |
| C | `game.chips` 0 outside a round (shop, blind_select, pack) | no |
| H | hands/discards: `max(1, rr.hands + rb.next_hands)`, `max(0, rr.discards + rb.discards)` outside a round | no |
| L | `sim.last_blind_was_boss`: in a round `blind.boss`, otherwise false (converter gap; reaches the Investment Tag) | no |
| I | round_eval after a boss with an Investment Tag: `pending_cashout += 25`, drop the tag | no |
| U | `sets.used_jokers` gains the shop vouchers' centers | no |
| R | drop `ssjr*` / `packssjr*` streams when rentals are off (White Stake) | no |
| P | `hands_played_at_create` of shop vouchers, boosters, pack cards = `game.hands_played` | no |
| K | extend A6 to `pack_cards` | no |
| M | `most_played_poker_hand` frozen at the last boss defeat | yes |
| F | `added_to_deck` true on cards that came in by a Standard pick, purchase, DNA or Cryptid | yes |
| sort_id | renumber every card's `sort_id` to its rank (only order is read; import refuses ids >= 2^24; 42404f6's counter is process-global) | no |
| chips | write `float(chips)` | no |

Unread fields kept as they come (S `pack_size`, J `jokers_purchased`, BT `blind.triggered`): each has a cited
"no reader" in the classes report.

## Rule-fix candidates seen on transfer steps (not converter work; each admitted where its stage's parity shows it)

G182 To Do List hand order (O) and most-played hand (M), G39 SortHand (Q), G38 Standard-pick deck position (G), G50
suit tiebreak (N), G205 picked card `added_to_deck` (F), G57 Hook discard order (W), G41 `boss_rerolled` (X), G12 stale
blind effects (B), G40 Orbital (A4), G22 8 Ball ((ii)), Bull/Bootstraps `dollar_buffer` ((i), (iii)). Reproducers:
`conv_classes/repro.py` and the item reports.

## Design consequence for the Stage 2 converter

Classes A, M and F need history: the converter is a **tape-aware exporter** (it keeps the previous selecting_hand state
and a small run history along the regenerated walks), not a pure function of one state. Comparisons on round_eval states
after a boss start at the shop otherwise.
