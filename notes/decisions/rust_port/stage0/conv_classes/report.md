# Stage 0 PROTOTYPE: classes of the converter walk's transfer-step differences

9 Nov 2026, by an Opus 5.5 helper (brief `../helper_brief_conv_classes.md`); saved by the coordinator (the helper's
harness refuses report writes). Inputs: 43 walks (seeds 700101-700143), 720 XFER steps, 207 with a difference. Rust
lines cite tag `v0.2.3` (only `run.rs` differs from `upstream/dev`, in a test helper); Python lines cite 42404f6. In
examples the left value is Rust. Scripts here: `analyze.py`, `probe.py`, `repro.py`, `targets_check_py.py`,
`b347a14_checks.py`.

## Method

- `analyze.py` matches cards by sort_id rank, not list position, so a reordered area counts once: the 130 aggregate rows
  reduce to 24 classes (most per-card rows came from three reorderings: SortHand, The Hook's discard, where a
  Standard-pack pick lands).
- `analyze.py --mapped` applies the candidate converter mappings to conv(S_t) and conv(S_{t+1}) and steps Rust again:
  **steps with a difference fall from 207 to 90**, all in classes marked ignore or RULE FIX CANDIDATE.
- Known ignores in the walk: A4 (Orbital, G40), A6 (playing-card costs, G122), A7 (replaced by class H).

## Table

"Scoring" = the difference can reach a `preview_play` total, chips, mult or dollars on a selecting_hand state, a shop
board, or an action table.

| # | Class | Steps/walks | Verdict | Rust | 42404f6 | Mapping / reproducer | Scoring |
|---|---|---|---|---|---|---|---|
| B | Blind emptied at defeat vs kept to select | 41/26 | CONVENTION (+G12 rule part) | blind.rs:543-545, event.rs:260 | game.py:179 | empty blind when no blind state is "Current" | no with mapping |
| Z | Deck debuffs in shop/pack/select | 13/5 | CONVENTION (closed by B) | blind.rs:537-540 | game.py:2160-2170 | B | no with B |
| D | blind_on_deck at screen open vs round end | 41/26 | CONVENTION | select.rs:41-52, 147-152 | game.py:2191-2215 | round_eval: step back one slot; shop: step back when that slot is "Defeated", and "Select"->"Upcoming" | no |
| T | Idol/Mail/Ancient/Castle at round end vs cash out | 82/26 | CONVENTION | round.rs:214-217, 281-320 | game.py:1158-1165, round_lifecycle.py:177 | run `reset_round_targets` on a copy at round_eval (41/41) | no with mapping, yes without |
| A | Next ante's blinds at cash out vs round end | 6/6 | CONVENTION (needs the tape) | shop.rs:34-40, select.rs:147-157 | game.py:2214, 2243 | pre-defeat values from the last selecting_hand state | no with mapping |
| C | chips reset at cash out vs select | 82/26 | CONVENTION | shop.rs:33 | game.py:180 | chips 0 in shop/blind_select/pack outside a round | no |
| H | hands/discards refilled at cash out vs select | 41/26 | CONVENTION | shop.rs:44-52 | run_init.py:382-383 | max(1, rr.hands+rb.next_hands); max(0, rr.discards+rb.discards) | no |
| L | last_blind_was_boss at set_blind vs round end | 30/18 | CONVERTER GAP | blind.rs:111; read tags.rs:127, 330 | game.py:2194 | in a round: blind.boss; otherwise false | yes without fix |
| I | Investment Tag in evaluate_round vs cash out (700113) | 1/1 | CONVENTION | round.rs:349, tags.rs:120-133 | game.py:1180-1189 | round_eval after a boss: pending_cashout += 25, drop the tag | yes without fix |
| U | Shop voucher marked in used_jokers | 41/26 | CONVENTION | shop.rs:88-92 -> pools.rs:302-340 | game.py:2851-2852 | add shop_vouchers centers | no |
| R | ssjr/packssjr drawn only with rentals on | 56/24 | CONVENTION (G33, White Stake) | pools.rs:491-496 | card_factory.py:498-500 | drop the streams when rentals are off | no |
| P | hands_played_at_create on non-jokers | 51/26 | CONVENTION | pools.rs:315, card.rs:827; read joker/mod.rs:396 | card_factory.py:441 | shop vouchers/boosters/pack cards: game.hands_played; playing cards: ignore | no |
| K | Pack playing cards $1/$1 vs $0/$0 | 3/3 | CONVENTION (G122) | card.rs:830, 848-868 | card_factory.py:430-450 | extend A6 to pack_cards | no |
| S | pack_size written at open | 21/16 | CONVENTION (write-only) | packs.rs:44 | run_init.py:95 | ignore | no |
| J | jokers_purchased | 28/14 | CONVENTION (unread) | shop.rs:50, 284-286 | run_init.py:390, game.py:1252-1254 | ignore | no |
| BT | blind.triggered reset by the discard check | 4/4 | CONVENTION | flow.rs:43-49, blind.rs:276; read batch_d.rs:409 | blind.py:229-230 | ignore | no |
| O | To Do List hand order | 4/4 | RULE FIX CANDIDATE (G182) | pools.rs:325-331, hand_eval.rs:67 | card_factory.py:736, tags.py:132-145 | `repro.py todo` | yes (dollars) |
| M | most_played_poker_hand frozen at boss defeat | 6/6 | RULE FIX CANDIDATE (G09, G182) | round.rs:43-54; blind.rs:324-330 | game.py:745-758, hand_levels.py:97-109 | `repro.py mostplay` | yes (vs The Ox) |
| Q | SortHand order | 8/8 | RULE FIX CANDIDATE (G39) | flow.rs:356-390 | game.py:1836-1855 | `repro.py sort` | yes (action table; the project masks SortHand) |
| G | Pick goes to the deck bottom | 3/3 | RULE FIX CANDIDATE (G38) | area.rs:866-880 | game.py:1729 (1266) | `repro.py deckpos` | yes (next pack's dealt hand) |
| N | Suit tiebreak / original_value after a suit change | 3/3 | RULE FIX CANDIDATE (G50) | card.rs:228-244 | card.py:209 | `repro.py suittie` | ties in hand order only |
| F | added_to_deck on a picked playing card | 3/3 | RULE FIX CANDIDATE (G205) + CONVERTER GAP | cards.rs:81-92 | convert.py writes false | `repro.py addeddeck`; needs the tape | rare |
| W | The Hook discards in hand order | 5/2 | RULE FIX CANDIDATE (G57) | blind.rs:359-376, flow.rs:52-58 | game.py:3320-3337 | `repro.py hook` | none found |
| X | Boss Tag reroll sets boss_rerolled | 1/1 | RULE FIX CANDIDATE (G41) | select.rs:112-118, 132-138 | tags.py:255-256 | `repro.py bossreroll` | yes (RerollBoss with Director's Cut; 42404f6 has no such action, G45) |

## Notes per class

- **B, Z.** Rust queues `set_blind(None)` at defeat; 42404f6 keeps the defeated blind to the next select. The stale boss
  in converted shop states made Rust re-debuff deck cards on a buy or sell (the 13 Z steps). The empty-blind mapping
  closes both. Upstream a704f30 (G12) also fixes real effects of the stale blind (selling Luchador in the shop disabled a
  beaten Manacle for a permanent +1 hand size; Crimson Heart's victim stayed debuffed); the walks reach neither.
- **D.** Rust core reads `blind_on_deck` only in blind_select (legal.rs:48, action.rs:422), where both agree; the Rust
  env's observation.rs:675 and reward.rs:81 also read it (Stage 1 concern). Upstream 55d4b1a (G53) lists D, C, T, L, I,
  A and J as timing differences with the same play.
- **T.** Same draws at different moments: Rust after PlayHand equals Python after CashOut in 41/41; 42404f6's own
  `reset_round_targets` on a copy of each round_eval state matches conv(after CashOut) in 41/41.
- **A.** After a boss Python has already advanced `boss` and `Tag`, which cannot be rewound; with values from the last
  selecting_hand state the residual is 0. A stateless converter cannot represent Rust's round_eval after a boss.
- **C, H.** In the shop Rust reads `gs.chips` only in scoring and round-end code; `new_round_body` (flow.rs:91-92)
  recomputes hands and discards at select (G120, ef658f7).
- **L.** Rust follows Lua's `last_blind.boss` (false once the blind resets). Investment Tag and Anaglyph Deck read it in
  `evaluate_round`; a converted boss-fight state carried Python's round-end value (false), so Rust would not pay
  Investment. Fix: during a round write blind.boss, otherwise false.
- **I (700113).** From conv(round_eval) Rust pays $6 and keeps the Investment Tag ($4 -> $10); Python pays $6 + $25 ($35).
  The mapping closes it; interest is computed on the same dollars.
- **U.** The voucher pool excludes a voucher already in the shop (pools.rs:241), so the mark changes no draw (G121).
- **R.** Rust's roll is `enable_rentals && random(...)` (ce955c6, common_events.lua:2137-2146). Recheck before any stake
  with rentals.
- **P, K, S, J, BT.** Unread: P's only reader is Loyalty Card on itself; K: pack picks are free and playing cards
  cannot be sold; S: nothing reads pack_size; J: neither engine reads it; BT: Matador reads `triggered` only after
  scoring.rs:277 reset it in the same play (G56, G81).
- **O (G182, fba36e5).** The same `to_do` draw (0.3676) picks Straight Flush in Rust and Straight in 42404f6: the order
  of the visible-hands list. Rust uses LuaJIT `pairs` order from a probe (upstream says a live capture should confirm).
  Changes the $4 payout.
- **M (G09 08860da + G182).** Rust freezes the hand at boss defeat, ties to the last hand in pairs order; 42404f6 never
  writes the field, its Ox check uses live counts incl. the current play, ties to the first hand. Needs the tape.
- **Q (G39).** Rust sorts descending by `get_nominal` and keeps the mode; 42404f6 ascending. The sort after a draw agrees
  in all 720 steps.
- **G (G38).** The picked C_5 is Rust's bottom card but Python's next draw; a later Arcana/Spectral pack in the same shop
  would deal different cards. A shuffle erases it (sorts by sort_id first, area.rs:1037-1039).
- **N (G50).** The World makes a second Ace of Spades: tiebreaks 0.003/0.004 in Rust, 0.004/0.004 in 42404f6.
- **F (G205).** Rust flags the picked card true; when destroyed, Rust re-runs the boss debuffs. Needs the tape.
- **W (G57).** Same two cards hooked; only the discard order differs; shuffles ignore pile order.

## The three b347a14 checks

1. **sort_id per run.** Rust reads absolute sort_ids in three places: `get_nominal`'s `unique_val = 1 - sort_id/1603301`
   (card.rs:930, depends only on gaps); the `by_sort` table and target-pick bitmap (area.rs:633, round.rs:231-247, sized
   by the largest id: cost only); import refuses ids >= 2^24 (snapshot.rs:691-695, 1349-1362). Test: three converted
   states replayed 151-162 random legal steps each under shifts +10^6 and +2^24-200 and renumberings to ranks and
   ranks x 997: same game every time; +2^24 refused at import. Only order matters. 42404f6's counter is process-global, so
   a long-lived worker could pass 2^24: **renumber sort_ids to ranks in the converter.**
2. **chips as a double.** Equal below 2^53 (2^53+1 imports as 2^53; inf as inf). White Stake targets are far below; write
   `float(chips)` to match Lua.
3. **pseudohash over UTF-8.** Converted `rng.hashed_seed` equals Rust's on 43/43 walk seeds; ASCII strings agree; non-ASCII
   differ ("café": 0.6542 vs 0.3070). The project's seeds and stream keys are all ASCII.

**Converter design fact:** classes A, M and F need tape memory (the previous selecting_hand state, or history along the
run).
