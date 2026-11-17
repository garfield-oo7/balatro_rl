# shop19 arm AOV: code checks of the vouchers (read only, 15 Nov 2026)

Sources: the pinned jackdaw source `native/third_party/jackdaw` at cb107f4 (jackdaw 0.2.3 + score API 597d581; paths
below are under `crates/`), the project's native crate `native/crates/balatro_native/src/`, and `scripts/`. No outcome
data was used to choose the whitelist: the only data read was the list of keys in `facts/out/money.txt` [1e], which
says which vouchers are offered.

## 0. The test applied to each voucher

A voucher is **SAFE** when, after its redemption, what the network reads and the action menu stay within what the
fixed agents were trained on. Two tests, both from code:

- **Structural.** EXCLUDE if the voucher makes an entity array longer than its fixed row count (`MAX_COUNTS = [8, 5, 2,
  10, 5]` rows for hand, jokers, consumables, shop items, pack cards; `balatro_native/src/types.rs:15`,
  `jackdaw-env/src/env.rs:24`), makes the hand-play table subsampled, adds an action the table never lists, or puts a
  new kind of item in an array.
- **Value.** EXCLUDE if an observation feature takes a value it cannot take in a game where no voucher is redeemed:
  the feature's only writer in the engine is the voucher itself (grep of every writer, section 3).

One caveat is common to every voucher, so it cannot choose between them: the observation has an owned-vouchers block,
`global[90:122]`, one bit per voucher key (`jackdaw-env/src/observation.rs:68-69, 85-118, 715-721`). The fixed agents
redeemed no voucher in 900 greedy games ([2c] of money.txt), so at test time these bits were always 0. Every AOV
redemption sets one of them. Whether training's sampled play ever set them is not known from these files. This is an
arm-level caveat of AOV, stated here and in the smoke report; it does not block a key.

## 1. What each voucher does in the engine

Redemption, every voucher (`jackdaw-core/src/vouchers.rs:11-38`): the card leaves `ShopVouchers`, its key goes into
`sets.used_vouchers` (:23), `ease_dollars(-cost)` (:24), `current_round.voucher = None`, then `apply_voucher(name,
ability.extra)` (:41-111). Tier 2 vouchers enter the shop pool only once their `requires` key is in `used_vouchers`
(`jackdaw-core/src/pools.rs:236-242`). Every voucher costs $10 (`jackdaw-data/src/generated.rs:6783-7776`, `cost:
Some(10.0)`; no Clearance Sale discount and no inflation at White Stake). `extra` below is the center's config
(`generated.rs`, same range).

| Key (tier 2 it unlocks) | Effect in jackdaw 0.2.3 | Code |
|---|---|---|
| v_overstock_norm (v_overstock_plus) | `shop_joker_max += 1`; while the shop is open the new slot is filled at once | vouchers.rs:44-46, 115-143 |
| v_tarot_merchant (v_tarot_tycoon) | `tarot_rate = 4 x extra` (2.4 -> 9.6; Tycoon 8 -> 32) | vouchers.rs:47-49 |
| v_planet_merchant (v_planet_tycoon) | `planet_rate = 4 x extra` (2.4 -> 9.6; Tycoon 8 -> 32) | vouchers.rs:50-52 |
| v_hone (v_glow_up) | `edition_rate = extra` (2; Glow Up 4) | vouchers.rs:53-55 |
| v_magic_trick (v_illusion) | `playing_card_rate = extra` (4): playing cards in the shop | vouchers.rs:56-58 |
| v_crystal_ball (v_omen_globe) | `consumable_slots += 1`; Omen Globe: Spectral cards in Arcana packs (20%) | vouchers.rs:59-61; packs.rs:95-99 |
| v_clearance_sale (v_liquidation) | `discount_percent = extra` (25; 50), every cost recomputed | vouchers.rs:62-71; card.rs:853 |
| v_reroll_surplus (v_reroll_glut) | `round_resets.reroll_cost -= 2`, current reroll cost -2 (floor 0) | vouchers.rs:72-82 |
| v_seed_money (v_money_tree) | `interest_cap = extra` (50; 100) | vouchers.rs:83-85 |
| v_grabber (v_nacho_tong) | `round_resets.hands += 1`, current hands +1 | vouchers.rs:86-89 |
| v_paint_brush (v_palette) | hand size +1 (`change_size(Hand, 1)`) | vouchers.rs:90; cards.rs:350-365 |
| v_wasteful (v_recyclomancy) | `round_resets.discards += 1`, current discards +1 | vouchers.rs:91-94 |
| v_blank (v_antimatter) | Blank: nothing (only unlocks Antimatter). Antimatter: `joker_slots += 1` | vouchers.rs:95-97, 109 |
| v_hieroglyph (v_petroglyph) | ante -1 (`EaseAnte(-1)`, `blind_ante -= 1`); Hieroglyph -1 hand, Petroglyph -1 discard | vouchers.rs:98-107 |
| v_telescope (v_observatory) | Telescope: a Celestial pack's first card is the Planet of the most played hand. Observatory: a held Planet multiplies its own hand's score by 1.5 | vouchers.rs:109; packs.rs:108-114, 174-176; joker/mod.rs:258, 264-283 |
| v_directors_cut (v_retcon) | allows the action RerollBoss ($10; once per ante, Retcon unlimited) | vouchers.rs:109; select.rs:110-137; legal.rs:53-54 |

## 2. How blinds beaten and the win are counted

- **Blinds beaten** is a counter in the run wrapper, not a value derived from the ante: after every step, if the
  previous phase was `selecting_hand` and the new phase is neither `selecting_hand` nor `game_over`, `blinds += 1`
  (`balatro_native/src/obscompat.rs:500-503`, the port of `scripts/balatro_wrappers.py:278-305`). It is written as
  `run/blinds_beaten` at episode end (`obscompat.rs:483-486`), and `rust_scripted_shop._play_seed` copies it into the
  row's `blinds` (`int(info["run/blinds_beaten"])`, the row dict at the end of `_play_seed`). A skipped blind never
  enters `selecting_hand`, so it does not count.
- **Win**: the engine sets `gs.won = true` at the end of a round when `round_resets.ante == win_ante` (8) and the
  blind is the Boss (`jackdaw-core/src/round.rs:33-36`; `win_ante: 8.0`, `run.rs:69`). The wrapper ends the episode
  on `won` (`obscompat.rs:509-517`); the row's `won` is `run/won`.
- **Can a voucher move the count without better play?** Hieroglyph and Petroglyph lower `round_resets.ante` by 1
  (`event.rs:205` via `vouchers.rs:99-100`). The counter then counts the replayed, easier ante's blinds as new blinds
  beaten, so `blinds` rises without better play, and a win needs 27 blinds instead of 24 (the win test reads the
  ante, `round.rs:34`). They also change `run/ante` only through `max_ante` (`obscompat.rs:505-508`). Both are
  excluded. No other voucher writes the ante or the blind counter (vouchers.rs:41-111 is the only voucher effect
  code; `EaseAnte` has two queuers, `round.rs:72` and `vouchers.rs:99`).

## 3. What the network reads and the menu: SAFE or EXCLUDE

Other writers checked by grep over `jackdaw-core/src` (snapshot loading excluded):
`interest_cap` vouchers.rs:84 only; `discount_percent` vouchers.rs:65 only; `playing_card_rate` vouchers.rs:57 only;
`shop_joker_max` vouchers.rs:116 only; `round_resets.reroll_cost` vouchers.rs:75 only (run.rs:320 is the run start);
`round_resets.hands` also Troubadour (cards.rs:127) and The Needle (blind.rs:130), current hands also Burglar (+3,
joker/batch_d.rs:168-177); `round_resets.discards` also every `d_size` joker (cards.rs:100: Drunkard +1,
generated.rs:3132; Merry Andy +3, generated.rs:4294); hand size also Juggler/Troubadour/Turtle Bean/Stuntman
(cards.rs:97, 120-129); `consumable_slots` also negative consumables (cards.rs:141).

| Key | Verdict | Reason from code |
|---|---|---|
| v_paint_brush, v_palette | EXCLUDE | Hand size 9 (10): the observation keeps 8 hand rows (`MAX_COUNTS[0] = 8`), so the 9th card is invisible; 9 cards give 381 play combos, above the 218 budget, so the PlayHand/Discard blocks are a random subsample (`table.rs:32, 110-118, 70-83`) and slot k is no longer the k-th combo (the slot head switches off above 8, `scripts/slot_head.py:17-19, 67`). Structural. |
| v_crystal_ball, v_omen_globe | EXCLUDE | A 3rd consumable slot: the observation keeps 2 consumable rows (`MAX_COUNTS[2] = 2`), so a 3rd held consumable is invisible while its Use/Sell entries are in the table. Structural. Omen Globe is reachable only after Crystal Ball. |
| v_magic_trick, v_illusion | EXCLUDE | Playing cards in the shop: a shop row of set Default/Enhanced (set index 0/1, `balatro_native/src/shop.rs:478-491`; `observation.rs:633-634`) and a BuyCard row for a playing card, a kind the agents never met in a shop: `playing_card_rate` has no writer but the voucher. Value/new kind. |
| v_seed_money, v_money_tree | EXCLUDE | `interest_cap` has no writer but the voucher: `global[23] = interest_cap / 100` moves from 0.25 to 0.5 (1.0), and the interest bracket `global[229]` is rescaled to the new cap (`observation.rs:694, 806-810`). Value. Also, the rule's $25 is the base interest cap that these vouchers move. |
| v_clearance_sale, v_liquidation | EXCLUDE (borderline) | `discount_percent` has no writer but the voucher: `global[24] = discount_percent / 50` moves from 0 to 0.5 (1.0) (`observation.rs:695`). Value. Prices themselves stay inside trained ranges; the coordinator may flip this one, since its only out-of-range input is one scalar of the same kind as the owned-voucher bits. |
| v_directors_cut, v_retcon | EXCLUDE (no-op) | RerollBoss (type 21) is skipped when the project's table is built (`table.rs:33-34, 140-144`, edit (a)), so the agent can never use what it buys. |
| v_blank | EXCLUDE (no-op) | No effect (vouchers.rs:109); only unlocks Antimatter. |
| v_antimatter | EXCLUDE | A 6th joker slot: the observation keeps 5 joker rows (`MAX_COUNTS[1] = 5`). Structural. Reachable only after Blank. |
| v_hieroglyph, v_petroglyph | EXCLUDE (ante) | Lower the ante; inflate blinds beaten (section 2). |
| v_overstock_norm, v_overstock_plus | SAFE | One (two) more shop joker. Shop items stay within the 10-row array (3 or 4 jokers + 1-2 vouchers + 2 packs; a Voucher Tag already gives 2 vouchers, `tags.rs:300-311`). The shop head scores each of its first 32 table rows from that row's own content (`scripts/shop_head.py:5-22`, `shop_view.N_ROWS = 32`); the largest shop table is about 27 rows (Reroll, NextRound, 4 BuyCard, 5 SellJoker, 2 SellConsumable, 2 UseConsumable, 1 Redeem, 2 Open, 8 joker swaps), so the extra BuyCard row and the swap rows stay under 32 (`table.rs:273-310`). No scalar feature reads `shop_joker_max`. |
| v_tarot_merchant, v_tarot_tycoon, v_planet_merchant, v_planet_tycoon | SAFE | Change only the shop's draw rates (`tarot_rate`, `planet_rate`), which no observation feature reads; the items are the usual Tarots and Planets. |
| v_hone, v_glow_up | SAFE | Change only `edition_rate`; editioned jokers are already seen in shops. |
| v_reroll_surplus, v_reroll_glut | SAFE | Reroll cost at shop entry 3 (1) instead of 5: `global[21] = reroll_cost / 10`. Costs of 1, 2, 3, 4 occur without the voucher under the D6 Tag (`temp_reroll_cost` 0 plus $1 per reroll, `cards.rs:403-421`). |
| v_grabber, v_nacho_tong | SAFE | 5 (6) hands per round: `global[13] = hands_left / 10`; Burglar gives 7 hands without a voucher. Out of round the compatibility layer keeps the recorded hands until the next blind for any voucher (`obscompat.rs:274-283`, `scripts/obs_compat.py:214-222`), as it does today. |
| v_wasteful, v_recyclomancy | SAFE | 4 (5) discards: `global[14] = discards_left / 10`; Drunkard (+1) and Merry Andy (+3) reach these values. Same compatibility-layer note. |
| v_telescope | SAFE | Changes which Planet a Celestial pack shows first; pack rows are the usual Planets. |
| v_observatory | SAFE | Multiplies the score of a hand whose Planet is held. The menu channels score each play by a real `PlayHand` step on a clone of the live game (`balatro_native/src/bounds.rs:6-27`), so they include it. |

## 4. Proposed whitelist

Every SAFE voucher that is not a no-op and does not touch the ante (16 keys; tier 2 can only appear after its tier 1):

    v_grabber, v_hone, v_overstock_norm, v_planet_merchant, v_reroll_surplus, v_tarot_merchant, v_telescope, v_wasteful,
    v_glow_up, v_nacho_tong, v_observatory, v_overstock_plus, v_planet_tycoon, v_recyclomancy, v_reroll_glut, v_tarot_tycoon

Excluded (16): Paint Brush, Palette, Crystal Ball, Omen Globe, Magic Trick, Illusion, Seed Money, Money Tree,
Clearance Sale, Liquidation (borderline), Director's Cut, Retcon, Blank, Antimatter, Hieroglyph, Petroglyph.

The list is `voucher_rule.WHITELIST` (version 1); `tests/test_shop19_voucher.py` checks that it and `EXCLUDED`
partition the 32 vouchers of `observation.rs`.

## 5. Points for the coordinator (not decided here)

- **The voucher bits** (section 0): every redemption shows the network a bit it never saw set in greedy play.
- **No ante gate.** As briefed, the rule fires at any ante once `dollars - price >= 25`. In the money facts the first
  surplus-affordable voucher visit falls at Ante 4 in most games, but an early-game redemption is possible.
- **The $25 threshold** is the base interest cap; Seed Money and Money Tree, which move it, are excluded.
- **Accounting.** A redemption is a scripted step (no step cost, not an agent step, the inner step cap raised by one),
  as AO's swaps. AOV rows satisfy `steps = engine_steps = agent_steps + rule_swaps + aov_redeems`, so shop11's AO
  accounting check (`steps = agent_steps + rule_swaps`) needs the extra term for this arm.
