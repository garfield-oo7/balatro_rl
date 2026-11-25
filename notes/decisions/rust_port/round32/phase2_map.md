# Round 32 Phase 2 reconstruction map (stage 1)

**Status.** This file and its implementing revision are frozen by the campaign-log row of phase "freeze" that names
this file's sha256 (`map_sha256=`) and the revision (`gate_head=`). That row, not this line, records whether and when.
Neither is revised after the checker or a replay check has run on any Phase 1 state (A3 v3 items 1 and 6).

**What it is.** The map turns one shop decision state's public part into a full jackdaw snapshot. It implements
`round32_plan.md` v4 section 6.1 as fixed by amendment A3 v3 items 1, 2, 4, 5 and 6, A4 v3 items 6 and 9, and A5 v3.
The code is `scripts/round32_p2_map.py` (`rebuild`, `EXACT_FIELDS`, `canonical_ids`, `stream`, `permute`,
`preview_deck`). The checker is `scripts/round32_p2_check.py`.

**Inputs.** `rebuild(public, descriptor, draw_seed)` reads only these three arguments:
- `public`: one expanded public record (`round32_capture.split(snapshot)[0]`).
- `descriptor`: the control descriptor of A4 item 9.
- `draw_seed`: the analysis draw `round32-p2-<BANK>:<draw>`, with an uppercase bank and a zero-based draw.

Engine citations are `jd:` paths under `jackdaw-upstream-pr/crates/jackdaw-core/src/` at `v0.2.3-2-gfff1cec`. That is
the pinned jackdaw 0.2.3 source; its two commits past the tag change only `AGENTS.md` and `CLAUDE.md`.

## 1. Input allowlists and refusals

| Condition | Result |
|---|---|
| A key outside `round32_capture.PUBLIC_SHAPES` at any level of `public`, a missing allowlisted path, a missing nested key, or a held per-round target whose public value is absent (A3 item 4) | `Malformed` (a `ValueError`) naming the key |
| A descriptor key outside A4 item 9's allowlist at any level, or a missing required key (every key except the optional `cells`) | `Malformed` naming the key |
| A descriptor sort id (first action, candidate, RR78 sell or buy) that matches no public card, or a captured sort id held by two cards | `Malformed` |
| A first action whose entity is missing, spurious or outside the areas its type acts on (`round32_capture.describe`'s convention: SellCard the board or the consumables, BuyCard and BuyAndUse the shelf's jokers, UseConsumable the consumables, RedeemVoucher the vouchers, OpenBooster the boosters, PickPackCard the pack, the swaps their area), a target that is not a hand card, a target on a type that takes none, or SortHand (its mode is not in the descriptor) | `Malformed` |
| RR78 visit facts outside their domain (`round32_rr_bare.decision_failure`): a reroll count that is not an int in 0-5, a next decision other than `reroll`, `trade` or `stop:<reason>` for a non-swap `RR_STOPS` reason (a swap is the trade branch), a trade without two int legs, a reroll or stop with a leg; a kind (b) point without RR78 facts; a count other than 0 at kind (a) or 0 at kind (b); RR78 facts at kind (c); a sale leg not on the board or a buy leg not on the shelf (`areas/jokers`, `areas/shop_jokers`) | `Malformed` |
| Descriptor shape `pack_shop` or `pack_tag`, or a public `pack` that is not null (a pack opened from a shop or by a tag) | `Unsupported` (A3 item 5) |
| A voucher in `sets/used_vouchers` (no Phase 1 record owns one; the map models no voucher effect) | `Unsupported` |
| Fortune Teller or Satellite on the board | `Unscorable("private history")` (A3 item 2 as amended by A5) |
| A first action or candidate of type `UseConsumable`, `BuyAndUse` or `PickPackCard` whose entity is The Fool | `Unscorable("private history")` |
| The engine refuses to import the rebuilt snapshot, the rebuilt state does not split back to the rebound public part, or the first action is not exactly one legal engine action of the rebuilt state: the action its type, entity and targets build must be in `legal_actions()`, or, for a targeted selection the table lists once with default targets, pass the engine's `Game.check` | `Unscorable("reconstruction gap")` (A3 item 6) |

The checker maps `Malformed` to "reconstruction gap" (A3 item 1: a missing input), `Unsupported` to "unsupported",
`Unscorable` to its own reason, and any other exception to "reconstruction gap" (a missing checker result).

The Fool check runs before the action check. The candidate's references must resolve, and its legality is the arm's
(stage 2). That an in-scope kind (a) exit proposal carries its recorded RR78 facts is checked where the firing key is
joined: in the replay checker (`round32_replay_gate.bound_decision`) and, at stage 2, in the dispatcher. The frozen P5
test passes kind (a) exits without RR78 facts through the checker.

**Refusals in the horizon** (stage 1 builds the RR78 adapter's part; stage 2 builds the arms' part):
- An R trial whose post-trade board holds Fortune Teller returns the adapter refusal "private history"
  (`round32_rr_bare.fire`). So does a board holding Fortune Teller or Satellite, or a committed trade that buys either.
- Check 2 alone runs such trials and trades on their merits (A5, `round32_replay_gate.check2_fire`).
- An arm that needs to test, select, preview or execute a use of The Fool is refused with "private history".
- An arm that reaches an active Ox blind before an exact `most_played_poker_hand` is available is refused with
  "private history" (A3 item 6).

## 2. Analysis draws (A3 item 6, A4 item 6)

**The generator.** `stream(s)` yields, for n = 0, 1, 2 and so on, SHA-256 of the ASCII string `<s>#<n>` read as a
256-bit big-endian integer. A draw over m values takes that integer modulo m. The generator uses no library RNG and
does not touch the process `random` or `numpy` state.

**The permutation.** `permute(items, s)` is a Fisher-Yates shuffle with the stream of `s`. For i from len - 1 down to 1,
the item at position i swaps with the item at position (next draw mod (i + 1)).

| Use | Seed string | Algorithm |
|---|---|---|
| Deck order before either arm acts | `<draw>:deck` | `permute` of the deck in canonical sort-id order |
| Per-round targets | `<draw>:targets` | one stream; section 4 |
| Run seed and engine RNG | `<draw>:run` | `run.seed` and `rng.seed` both equal the string; `rng.hashed_seed` is the engine's `pseudohash` of it (from `Game.new`); `rng.streams` is empty |
| P32 preview copy at hand decision t (A4 item 6) | `<draw>/P<t>` | `preview_deck`: the unseen deck sorted by canonical card text without the sort id, ties by sort id, then `permute` with this seed. The preview game's run seed and RNG seed are the same string, with fresh streams |

Pinned vectors (the regression test `tests/test_round32_p2_map_vectors.py` checks them):
- the first draw of `round32-p2-A:0:targets` starts `0x21e14bdc5deace40c8`;
- `permute(range(10), "round32-p2-A:0:deck")` is `[5, 7, 6, 3, 8, 2, 9, 0, 1, 4]`;
- `permute(range(10), "round32-p2-A:0/P0")` is `[5, 8, 1, 2, 3, 6, 0, 9, 4, 7]`.

Both arms of one draw get the same deck order, the same targets and the same run seed, because they share the draw
string.

## 3. Canonical sort ids (A3 item 6)

1. Assign consecutive ids from 1, in displayed order within each area, in this area order: `jokers`, `consumables`,
   `shop_jokers`, `shop_booster`, `shop_vouchers`, `pack_cards`, `hand`.
2. Continue with `deck`, then `discard`. Sort each by canonical public card text with the sort id removed
   (`round32_capture.canon` of the card without `sort_id`). Break ties by the card's position in the public artifact.
3. Then permute the deck (section 2). The discard stays in canonical-id order.
4. Rebind every populated card reference and the descriptor's references (first action, candidate, RR78 sell and buy)
   through the map. Each needs exactly one matching captured id.
5. Set `sim.next_sort_id` to the largest assigned id plus 1.

`Rebuilt.ids` maps each captured id to its canonical id. `Rebuilt.descriptor` is the descriptor rebound.

## 4. Per-round targets (A3 item 4)

- **A held target** keeps its public value (`current_round/<target>` is public while its joker is held).
- **An absent target** is drawn once per draw before either arm acts, from one stream seeded `<draw>:targets`, in this
  order: Idol, Mail-In Rebate, Ancient Joker, Castle. An absent Ancient Joker target always takes the stream's next
  draw. An absent Idol, Mail-In Rebate or Castle target takes the next draw only when the pool below is non-empty; with
  an empty pool it takes its fixed fallback and no draw, so the next absent target takes that draw instead. A held
  target takes no draw.
- **The pool** for Idol, Mail-In Rebate and Castle is the reconstructed non-Stone playing cards (center not `m_stone`)
  of deck, hand and discard, in canonical sort-id order. The draw picks one card: index = draw mod pool size. Draws are
  independent, with replacement.
- **Values from the picked card's `base`:**
  - Idol: `{suit, rank: value, id}`;
  - Mail-In Rebate: `{rank: value, id}`;
  - Castle: `{suit}`.
- **An empty pool** uses the engine fallbacks (`jd:run.rs:146-149`, `jd:round.rs:282-320`): Idol Ace of
  Spades (`id` 14), Mail-In Rebate Ace (`id` 14), Castle Spades.
- **Ancient Joker** takes `SUITS[draw mod 4]`, with SUITS = Spades, Hearts, Clubs, Diamonds (`jd:round.rs:304`). This
  is a declared approximation: the engine's reset excludes the hidden prior suit (`jd:round.rs:299-312`).

## 5. Every snapshot path the rebuild sets

The rebuild starts from `Game.new("b_red", 1, "<draw>:run").to_dict()`, the fresh-run defaults. It then sets every
path below.

Sources:
- **public**: the allowlisted public path, rebound to canonical ids.
- **formula**: computed from public paths.
- **default**: the fresh Red Deck, White Stake run's value.
- **draw**: an analysis draw (section 2).

Status:
- **exact**: in the checker's exact list (section 6).
- **approx.**: a declared approximation (section 7).
- **inert**: a default the engine resets or overwrites before any read in a shop continuation, or one no rule reads.
- **fixed**: a value the shop shape or the Red Deck, White Stake run fixes. **fixed (domain)**: a default the engine
  reads, exact because no jackdaw 0.2.3 state the map receives can hold another value (the row gives the reason).

Throughout, "added" means held jokers and consumables with `added_to_deck` true.

### 5.1 Areas, shelf and top level

| Path | Source | Status |
|---|---|---|
| `areas/jokers`, `consumables`, `shop_jokers`, `shop_booster`, `shop_vouchers`, `pack_cards`, `hand` | public, rebound | public |
| `areas/deck` | public multiset, rebound, permuted by `<draw>:deck` | public (order: approx.) |
| `areas/discard` | public multiset, rebound, canonical-id order | public |
| `areas/play` | default `[]` (a shop base holds no played cards, `replacement_rule.invariant_failures`) | inert |
| `hands`, `blind`, `pack`, `tags` | public (`pack` must be null) | public |
| `phase` | fixed `shop` (the shop shape) | fixed |
| `schema` | default (`jackdaw.snapshot/1`) | fixed |
| `consumeable_usage` | default `{by_key: {}, totals: {}}` (A3 item 2) | approx. |
| `modifiers` | default `{}` (no challenge) | fixed |
| `round_bonus/discards`, `round_bonus/next_hands` | fixed default 0. The engine reads both at the start of the next blind (`jd:flow.rs:89-92`) and at cash-out (`jd:shop.rs:46-48`) before it clears them (`jd:flow.rs:101-102`), so they are not inert. They are exact on this map's domain, the states jackdaw 0.2.3 play produces: nothing in the engine writes them except the fresh-run default (`jd:run.rs:151`) and those clears, so every such state holds 0. A snapshot imported with another value (`jd:snapshot.rs:1119-1122`) is outside the domain | fixed (domain) |
| `starting_params/*` | default (Red Deck: discards 4, hands 4, hand size 8, joker slots 5, consumable slots 2, dollars 4, reroll cost 5, ante scaling 1) | fixed |

### 5.2 Run and RNG

| Path | Source | Status |
|---|---|---|
| `run/seed`, `rng/seed` | `<draw>:run` (A3 item 6); the engine refuses a `rng.seed` that differs from `run.seed` (`jd:snapshot.rs:1306`) | draw |
| `rng/hashed_seed` | `pseudohash("<draw>:run")`, the fresh run's value | draw |
| `rng/streams` | `{}` | draw |
| `run/back`, `stake`, `win_ante`, `won`, `challenge` | default (`b_red`, 1, 8, false, null) | fixed |

### 5.3 `game`

| Path | Source | Status |
|---|---|---|
| `game/dollars`, `interest_cap`, `blind_on_deck` | public | public |
| `game/round` | next-blind ordinal (from public `round_resets/ante` and `blind_states`, `round32_capture.next_blind_of`) - 1; the round counter rises at each blind select (`jd:flow.rs:75`, `jd:event.rs:206`), and P32 never skips | exact |
| `game/first_shop_buffoon` | true for the late shop anchors (`jd:shop.rs:166-167` sets it at the first shop) | exact |
| `game/hands_played` | sum of public `hands/*/played` (both rise per hand played: `jd:event.rs:228`, `jd:scoring.rs:237`) | exact |
| `game/hand_size` | 8 + sum of added `ability.h_size` + Turtle Bean and Troubadour `extra.h_size` - Stuntman `extra.h_size` (`jd:cards.rs:96-98`, `:120`, `:125-129`) | exact |
| `game/joker_slots` | 5 + Negative jokers (`jd:cards.rs:132-144`) | exact |
| `game/consumable_slots` | 2 + Negative consumables (`jd:cards.rs:132-144`) | exact |
| `game/bankrupt_at` | 0 - sum of added Credit Card `extra` (`jd:cards.rs:105`) | exact |
| `game/interest_amount` | 1 + sum of added To the Moon `extra` (`jd:cards.rs:123`) | exact |
| `game/probabilities_normal` | 1 x 2^(added Oops! All 6s) (`jd:cards.rs:122`) | exact |
| `game/discount_percent`, `base_reroll_cost`, `starting_deck_size`, `shop_joker_max` | default (0, 5, 52, 2; only vouchers change them, and an owned voucher is refused) | exact |
| `game/edition_rate`, `joker_rate`, `tarot_rate`, `planet_rate`, `spectral_rate`, `playing_card_rate`, `rental_rate`, `perishable_rounds`, `hand_sort` | default (vouchers or the stake change them; neither applies) | fixed |
| `game/inflation` | default 0 (the `inflation` challenge modifier only, `jd:shop.rs:287-288`) | fixed |
| `game/chips` | default 0 (cash-out sets chips to 0, `jd:shop.rs:33`) | fixed |
| `game/skips` | default 0 (rises only on a skip, `jd:select.rs:81`; P32 never skips; read by Throwback and the Speed Tag, `jd:cards.rs:318`, `jd:tags.rs:150`) | approx. |
| `game/ecto_minus` | default 1 (read only by the next Ectoplasm, `jd:consumables/run.rs:183-185`); the hand size it changed is exact | approx. |
| `game/unused_discards` | default 0 (feeds only the Garbage Tag, `jd:tags.rs:155`, `jd:round.rs:42`) | approx. |
| `game/last_hand_played` | default null (feeds only a Blue Seal's Planet at round end, `jd:event.rs:313`, after a hand is played) | approx. |
| `game/last_tarot_planet` | default null (The Fool's output, `jd:consumables.rs:427-433`; A3 item 2) | approx. |
| `game/orbital_choices` | default (filled per ante by the run RNG when first needed, `jd:select.rs:57-71`; the Orbital Tag only) | approx. |
| `game/pack_size` | default 2 (set at every pack open, `jd:packs.rs:44`) | inert |

### 5.4 `current_round`

| Path | Source | Status |
|---|---|---|
| `current_round/reroll_cost`, `free_rerolls` | public | public |
| `current_round/voucher` | the first `shop_vouchers` card's center, else null | exact |
| `current_round/reroll_cost_increase` | 0 while a free reroll shows; else public `reroll_cost` - (`round_resets/temp_reroll_cost` or `round_resets/reroll_cost`) (A3 item 5; `jd:flow.rs:86-100`, `jd:shop.rs:208-212`, `jd:cards.rs:402-421`) | exact |
| `current_round/most_played_poker_hand` | the Boss-end rule over public `hands/*/played`: in the order Flush House, Full House, Flush, Pair, High Card, Straight Flush, Straight, Two Pair, Flush Five, Five of a Kind, Three of a Kind, Four of a Kind, a count at or above the best so far replaces it (`jd:round.rs:44-54`, `jd:hand_eval.rs:67-80`) | exact at a shop right after a Boss; approx. elsewhere |
| `current_round/idol_card`, `mail_card`, `ancient_card`, `castle_card` | public while the joker is held; else drawn (section 4) | public or draw |
| `current_round/hands_left`, `discards_left` | default (reset at blind start, `jd:flow.rs:91-92`, before any read) | inert |
| `current_round/hands_played`, `discards_used` | default 0 (reset at blind start, `jd:flow.rs:93-94`; read in the round only, `jd:flow.rs:167-168`, `:397-398`) | inert |
| `current_round/jokers_purchased` | default 0 (written only, `jd:shop.rs:50`, `:285`) | inert |

### 5.5 `round_resets`

| Path | Source | Status |
|---|---|---|
| `round_resets/ante`, `blind_choices`, `blind_states`, `blind_tags` | public | public |
| `round_resets/blind_ante` | public `round_resets/ante` (set at a Boss cash-out, `jd:shop.rs:34-35`) | exact |
| `round_resets/hands` | 4 + added Troubadour `extra.h_plays` (`jd:cards.rs:125-128`) | exact |
| `round_resets/discards` | 4 + sum of positive added `ability.d_size` (`jd:cards.rs:99-102`) | exact |
| `round_resets/reroll_cost` | default 5 (vouchers only) | exact |
| `round_resets/temp_handsize`, `temp_reroll_cost` | default null (tags only) | exact |
| `round_resets/boss_rerolled` | default false (Director's Cut and Retcon only) | exact |

### 5.6 `sets` and `sim`

| Path | Source | Status |
|---|---|---|
| `sets/used_vouchers` | public (must be empty) | public |
| `sets/used_jokers` | sorted center keys of the visible Joker, Tarot, Planet, Spectral and Voucher cards in jokers, consumables, shelf and pack cards (`jd:snapshot.rs:629-645`, `:940`; the plan's public duplicate-prevention reconstruction) | formula |
| `sets/pool_flags` | `{}` (the plan's declared empty raw pool flags) | approx. |
| `sets/bosses_used` | default (every boss key at 0; `get_new_boss` panics on a missing key, `jd:select.rs:180-182`) | approx. |
| `sets/banned_keys` | default `[]` | fixed |
| `sim/next_sort_id` | largest canonical id + 1 (import requires it above every sort id, `jd:snapshot.rs:1355-1362`) | formula |
| `sim/last_blind_was_boss` | default false (the empty blind set at defeat clears it, `jd:blind.rs:95-111`, `jd:event.rs:260`) | fixed |
| `sim/pending_deck_bottom`, `pending_tag_packs`, `pending_cashout` | default empty or 0 (a shop base; the cash-out takes `pending_cashout`, `jd:shop.rs:31`) | fixed |
| `sim/shop_d6ed`, `shop_free` | default false (D6 and Coupon tags only, `jd:tags.rs:219-221`, `:320-321`) | fixed |
| `sim/tag_history` | default `[]` (feeds the next tag draws, `jd:tags.rs:47-62`) | approx. |
| `sim/hand_last_poll_size` | default 0 (`jd:flow.rs:141-146`) | approx. |
| `sim/last_score` | default null (written only, `jd:scoring.rs:670`) | inert |

## 6. The exact list (A3 item 1)

The checker compares these paths of the rebuilt state with the captured hidden part. An unequal or missing value
makes the state unscorable with reason "reconstruction gap". It compares `current_round/most_played_poker_hand` only
at a shop right after a Boss (A3 items 1 and 6). The list holds A3 item 1's fields, every hidden `round_resets` field,
and the four voucher-only defaults. `round32_p2_map.EXACT_FIELDS` equals this block.

```exact-fields
game/hand_size
game/joker_slots
game/consumable_slots
game/bankrupt_at
game/interest_amount
game/probabilities_normal
game/round
game/hands_played
game/first_shop_buffoon
game/discount_percent
game/base_reroll_cost
game/starting_deck_size
game/shop_joker_max
current_round/voucher
current_round/reroll_cost_increase
current_round/most_played_poker_hand
round_resets/hands
round_resets/discards
round_resets/blind_ante
round_resets/reroll_cost
round_resets/temp_handsize
round_resets/temp_reroll_cost
round_resets/boss_rerolled
```

The exact fields do not depend on the draw, so the checker rebuilds with `round32-p2-A:0`.

## 7. Declared approximations

`Rebuilt.approximations` lists those that applied to a state:
- **Always:**
  - the deck order (`<draw>:deck`);
  - the fresh RNG streams under `<draw>:run`;
  - `consumeable_usage` empty and `last_tarot_planet` unset (A3 item 2);
  - empty `pool_flags`;
  - fresh `bosses_used` and `orbital_choices`;
  - the defaults of `unused_discards`, `last_hand_played` and `current_round.hands_played`;
  - the defaults of `game.skips`, `game.ecto_minus`, `sim.tag_history` and `sim.hand_last_poll_size`.
- **When they apply:**
  - each drawn target, and the uniform Ancient Joker suit;
  - `most_played_poker_hand` at a shop that is not right after a Boss.

A default never authorizes a continuation whose required effect depends on an unreconstructed value (A3 item 6). Each
such dependency is a refusal in section 1.
