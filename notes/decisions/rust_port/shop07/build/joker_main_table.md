# Joker main-stage table (jackdaw Rust engine)

What every Joker center returns in the `Kind::JokerMain` context, for the joker-order scoring surrogate.

## Method and limits

- Read-only reading of the vendored engine at `native/third_party/jackdaw/crates/`. Nothing was compiled, run or tested.
- Joker list: every `Center` in `jackdaw-data/src/generated.rs` with `set: CenterSet::Joker` (150 keys). `blueprint_compat`, `rarity` and `config` were read from those entries.
- Dispatch: `jackdaw-core/src/joker/mod.rs:165-175` maps each center to Blueprint, Brainstorm, `PASSIVE` (shared rules only, mod.rs:183-224) or the function from a batch registry (`batch_a..e.rs` `lookup`). All 150 keys resolve; none is `Unported`.
- Every JokerMain call first runs `joker_main_shared` (mod.rs:328-332, 347-385) and only reaches the joker's own function when the shared rules return nothing. A row's file:line cites the code that produces the value.
- Abbreviations: `A`, `B`, `C`, `D` and `E` stand for `jackdaw-core/src/joker/batch_a.rs` to `batch_e.rs`. `mod` is `joker/mod.rs`, `scoring` is `jackdaw-core/src/scoring.rs`, `cards` is `jackdaw-core/src/cards.rs` and `card` is `jackdaw-core/src/card.rs`.
- Snapshot field names follow `jackdaw-core/src/snapshot.rs:310-341`: `ability.mult`, `ability.t_mult`, `ability.t_chips`, `ability.x_mult`, `ability.extra` (a number, or a table such as `extra.mult`), `ability.caino_xmult`, `ability.hands_played_at_create`, `ability.loyalty_remaining` and so on. The center config key `Xmult` becomes `ability.x_mult` (card.rs:685). A table key keeps its case: `extra.Xmult` stays `Xmult`.
- `ability.tally` is **not in snapshots** (card.rs:612-617). Steel Joker, Stone Joker and Driver's License must be computed from card counts. `update_cards` recomputes Stencil `x_mult`, Swashbuckler `mult` and Throwback `x_mult` after every event in the settle loop (game.rs:315-317; cards.rs:326-341), so the snapshot values are fresh at a decision point.
- Out of scope, as briefed: per-card stages (Individual and Repetition on played or held cards), Before, After, Discard and EndOfRound. They appear below only where they change a main-stage value between the snapshot and JokerMain ("snapshot drift").
- Hand-type triggers use "the hand **contains** X": `ctx.has_hand(h)` = `poker_hands[h]` is non-empty (mod.rs:131-133; hand_eval.rs:244-245). This note does not list which poker hands contain which.
- Scratch files I made in `/tmp` and `/dev/shm` while reading have been deleted. This file is the only output. Checks run: the table has 150 rows, its keys equal the Joker keys in generated.rs, and its (key, bp_compat) pairs equal generated.rs.

### Timing facts used in the formulas
- `G.GAME.hands_played` (`gs.hands_played`) increases only in `AfterPlay`, after scoring (event.rs:226-229). At JokerMain it counts the hands played **before** the current one.
- `current_round.hands_left` is already decremented for the hand being scored, because `EaseHandsPlayed(-1)` is queued at play (flow.rs:424). On the last hand it is 0.
- `G.GAME.hands[hand].played` and `.played_this_round` already include the current hand (scoring.rs:237-239).
- `dollar_buffer`: money earned earlier in the same hand (gold seals scoring.rs:194-197, Golden Ticket, Business Card, Rough Gem, To Do List in Before, and Matador in JokerMain) is added at once (api.rs:157-160). `gs.dollars` itself changes only through queued events.

## Main table

Class key: plus = returns `mult_mod`; x = returns `xmult_mod`; chips_only = returns `chip_mod`; none = nothing from JokerMain that touches chips or mult; copy; other_joker.
"Copy guard" = whether a JokerMain path checks `ctx.blueprint`. **No JokerMain arm in the engine checks it** (see section (c)). Where a copy differs, it is because the growth stage is guarded, which the column notes.

| key | class | value (snapshot fields) | trigger | random? | bp_compat | copy guard | file:line |
|---|---|---|---|---|---|---|---|
| j_joker | plus | `ability.mult` (4) | always, even when 0 | no | true | none | A:24 |
| j_greedy_joker | none | per scored Diamond `extra.s_mult` (Individual) | — | no | true | — | A:31-41 |
| j_lusty_joker | none | per scored Heart `extra.s_mult` (Individual) | — | no | true | — | A:31-41 |
| j_wrathful_joker | none | per scored Spade (Individual) | — | no | true | — | A:31-41 |
| j_gluttenous_joker | none | per scored Club (Individual) | — | no | true | — | A:31-41 |
| j_jolly | plus | `ability.t_mult` (8), shared rule | hand contains Pair | no | true | none | mod:370-376 |
| j_zany | plus | `ability.t_mult` (12), shared | contains Three of a Kind | no | true | none | mod:370-376 |
| j_mad | plus | `ability.t_mult` (10), shared | contains Two Pair | no | true | none | mod:370-376 |
| j_crazy | plus | `ability.t_mult` (12), shared | contains Straight | no | true | none | mod:370-376 |
| j_droll | plus | `ability.t_mult` (10), shared | contains Flush | no | true | none | mod:370-376 |
| j_sly | chips_only | `ability.t_chips` (50), shared | contains Pair | no | true | none | mod:377-383 |
| j_wily | chips_only | `ability.t_chips` (100), shared | contains Three of a Kind | no | true | none | mod:377-383 |
| j_clever | chips_only | `ability.t_chips` (80), shared | contains Two Pair | no | true | none | mod:377-383 |
| j_devious | chips_only | `ability.t_chips` (100), shared | contains Straight | no | true | none | mod:377-383 |
| j_crafty | chips_only | `ability.t_chips` (80), shared | contains Flush | no | true | none | mod:377-383 |
| j_half | plus | `ability.extra.mult` (20) | `#full_hand` (all played cards, scoring or not) <= `ability.extra.size` (3) | no | true | none | B:83-86 |
| j_stencil | x | `ability.x_mult`, kept by `update_cards` at `(joker_slots - #G.jokers.cards) + #Stencils` (cards.rs:333) | shared rule when `x_mult > 1`. Own fallback B:92-95 (empty slot > 0, returns `x_mult`) cannot fire with a fresh value | no | true | none | mod:363-369; cards.rs:333 |
| j_four_fingers | none | passive (hand evaluation) | — | no | false | — | mod:218 |
| j_mime | none | held-card retrigger | — | no | true | — | C:456-467 |
| j_credit_card | none | passive | — | no | false | — | mod:207 |
| j_ceremonial | plus | `ability.mult` | `ability.mult > 0` | no | true | none (growth at SettingBlind guarded, D:104) | D:116-119 |
| j_banner | chips_only | `ability.extra` (30) × `current_round.discards_left` | discards_left > 0 | no | true | none | B:98-101 |
| j_mystic_summit | plus | `ability.extra.mult` (15) | `discards_left == ability.extra.d_remaining` (0) | no | true | none | B:104-108 |
| j_marble | none | SettingBlind (adds Stone card) | — | no | true | — | D:240-254 |
| j_loyalty_card | x | `ability.extra.Xmult` (4) | `r = (extra.every - 1 - (G.GAME.hands_played - ability.hands_played_at_create)) mod (extra.every + 1)`, fires when `r == extra.every`. With every=5 that is when `(hands_played - hands_played_at_create) mod 6 == 5`, i.e. every 6th hand since the card was created (`hands_played_at_create` is stamped at creation, card.rs:827). `hands_played` excludes the current hand. The snapshot's `ability.loyalty_remaining` is the value from its **last JokerMain evaluation** (a debuffed Loyalty Card skips the update, mod:254), so recompute it | no | true | none (a copy also writes `loyalty_remaining` on the Loyalty card) | mod:350-351, 389-409 |
| j_8_ball | none | Individual (Tarot roll on 8s) | — | (yes) | true | — | C:181-203 |
| j_misprint | plus | uniform integer in `[ability.extra.min, ability.extra.max]` (0..23 inclusive): `floor(u*(max-min+1))+min` (rng.rs:140-142) on stream `'misprint'` | always | **yes** (each copy rolls its own) | true | none | B:111-118 |
| j_dusk | none | retrigger on last hand | — | no | true | — | C:430-433 |
| j_raised_fist | none | held stage: `h_mult = 2 × nominal` of lowest-ranked held card | — | no | true | — | C:387-410 |
| j_chaos | none | passive | — | no | false | — | mod:208 |
| j_fibonacci | none | Individual `+extra` mult per scored A,2,3,5,8 | — | no | true | — | C:269-272 |
| j_steel_joker | x | `1 + ability.extra (0.2) × N_steel`, where `N_steel` = Steel cards among all playing cards (deck+hand+discard+play, debuffed included). Tally not in snapshot | `N_steel > 0` | no | true | none | B:122-125 (reads `ability.tally`); count at cards.rs:300, set at cards.rs:330 |
| j_scary_face | none | Individual `+extra` chips per scored face | — | no | true | — | C:215-218 |
| j_abstract | plus | `ability.extra` (3) × number of Joker-set cards in `G.jokers` (itself and debuffed ones included) | always | no | true | none | B:128-130; api.rs:221-228 |
| j_delayed_grat | none | passive (dollar bonus) | — | no | false | — | mod:216 |
| j_hack | none | retrigger 2-5 | — | no | true | — | A:45-54 |
| j_pareidolia | none | passive | — | no | false | — | mod:221 |
| j_gros_michel | plus | `ability.extra.mult` (15) | always | no (extinction roll is EndOfRound) | true | none | A:74 |
| j_even_steven | none | Individual `+extra` mult per scored 10/8/6/4/2 | — | no | true | — | C:276-280 |
| j_odd_todd | none | Individual `+extra` chips per scored A/9/7/5/3 | — | no | true | — | C:283-287 |
| j_scholar | none | Individual `extra.chips` + `extra.mult` per scored Ace | — | no | true | — | C:237-240 |
| j_business | none | Individual money | — | (yes) | true | — | C:259-266 |
| j_supernova | plus | `G.GAME.hands[scoring_name].played`, **including the current play** (scoring.rs:237) | always (a scoring hand exists) | no | true | none | B:134-137 |
| j_ride_the_bus | plus | `ability.mult` | `ability.mult > 0`. **Drift:** Before (B:342-358, guarded by `blueprint == 0`) first adds `extra` (1) if no scoring face card, else resets to 0 | no | true | none | B:360-363 |
| j_space | none | Before level-up roll | — | (yes) | true | — | B:370-379 |
| j_egg | none | EndOfRound sell value | — | no | false | — | D:715-726 |
| j_burglar | none | SettingBlind | — | no | true | — | D:170-175 |
| j_blackboard | x | `ability.extra` (3) | every card left in `G.hand` (held, not played) is Spade or Club by `is_suit(.., flush_calc=true)` with Smeared; **an empty hand qualifies** | no | true | none | B:209-219 |
| j_runner | chips_only | `ability.extra.chips` | always, even 0. **Drift:** Before adds `extra.chip_mod` (15) if the hand contains Straight (guarded, B:398) | no | true | none | B:402 |
| j_ice_cream | chips_only | `ability.extra.chips` (100 at start) | always. Its After step (−`chip_mod`) runs after scoring | no | true | none | B:494 |
| j_dna | none | Before | — | no | true | — | D:333-353 |
| j_splash | none | passive | — | no | false | — | mod:222 |
| j_blue_joker | chips_only | `ability.extra` (2) × `#G.deck.cards` (cards left in the draw pile at scoring) | deck > 0 | no | true | none | B:140-143 |
| j_sixth_sense | none | DestroyingCard | — | no | false | — | D:389-404 |
| j_constellation | x | `ability.x_mult` (shared) | `x_mult > 1` | no | true | none (growth guarded, E:69) | mod:363-369 |
| j_hiker | none | Individual perma_bonus | — | no | true | — | C:132-138 |
| j_faceless | none | Discard money | — | no | true | — | D:561-580 |
| j_green_joker | plus | `ability.mult` | `ability.mult > 0`. **Drift:** Before adds `extra.hand_add` (1) every hand (guarded, B:443-447), so JokerMain sees snapshot `mult + 1` | no | true | none | B:448-451 |
| j_superposition | none | creates Tarot in JokerMain (Ace in scoring hand + contains Straight + room); returns an effect with no chips or mult | — | no | true | none | B:291-305 |
| j_todo_list | none | Before money | — | no | true | — | D:358-385 |
| j_cavendish | x | `ability.extra.Xmult` (3) | always | no (extinction roll is EndOfRound) | true | none | A:75 |
| j_card_sharp | x | `ability.extra.Xmult` (3) | `hands[scoring_name].played_this_round > 1` (the count includes the current play, so the hand type was already played this round) | no | true | none | B:146-150 |
| j_red_card | plus | `ability.mult` | `ability.mult > 0` | no | true | none (growth guarded, E:210) | E:215; E:43-46 |
| j_madness | x | `ability.x_mult` (shared) | `x_mult > 1` | no | true | none | mod:363-369 |
| j_square | chips_only | `ability.extra.chips` | always, even 0. **Drift:** Before adds `extra.chip_mod` (4) if `#full_hand == 4` (guarded, B:385) | no | true | none | B:389 |
| j_seance | none | creates Spectral in JokerMain (contains `extra.poker_hand`) | — | no | true | none | B:309-319 |
| j_riff_raff | none | SettingBlind | — | no | true | — | D:192-200 |
| j_vampire | x | `ability.x_mult` (shared) | `x_mult > 1`. **Drift:** Before adds `extra` (0.1) × enhanced non-debuffed scoring cards (guarded, B:546) | no | true | none | mod:363-369 |
| j_shortcut | none | passive | — | no | false | — | mod:219 |
| j_hologram | x | `ability.x_mult` (shared) | `x_mult > 1` | no | true | none (growth guarded, E:94) | mod:363-369 |
| j_vagabond | none | creates Tarot in JokerMain (`gs.dollars <= extra`) | — | no | true | none | B:323-332 |
| j_baron | none | held stage: `x_mult extra` (1.5) per held King | — | no | true | — | C:358-368 |
| j_cloud_9 | none | passive (dollar bonus) | — | no | false | — | mod:214 |
| j_rocket | none | EndOfRound | — | no | false | — | D:747-754 |
| j_obelisk | x | `ability.x_mult` (shared) | `x_mult > 1`. **Drift:** Before (guarded, B:460) resets to 1 when no other visible hand has `played >= ` this hand's `played` (current play counted), else adds `extra` (0.2) | no | true | none | mod:363-369; B:459-479 |
| j_midas_mask | none | Before | — | no | false | — | B:527-540 |
| j_luchador | none | SellingSelf | — | no | true | — | E:107-113 |
| j_photograph | none | Individual: `x_mult extra` (2) on the first scoring face card | — | no | true | — | C:172-176 |
| j_gift | none | EndOfRound | — | no | false | — | D:730-743 |
| j_turtle_bean | none | EndOfRound | — | no | false | — | D:758-771 |
| j_erosion | plus | `ability.extra` (4) × `(G.GAME.starting_deck_size − #G.playing_cards)` | difference > 0 | no | true | none | B:153-156; api.rs:192-198 |
| j_reserved_parking | none | held money | — | (yes) | true | — | C:372-383 |
| j_mail | none | Discard money | — | no | true | — | D:588-602 |
| j_to_the_moon | none | passive | — | no | false | — | mod:210 |
| j_hallucination | none | OpenBooster | — | (yes) | true | — | E:55-65 |
| j_fortune_teller | plus | `G.GAME.consumeable_usage_total.tarot` (Tarots used this run; game state, not ability) | present and > 0 | no | true | none | E:82-89 |
| j_juggler | none | passive | — | no | false | — | mod:203 |
| j_drunkard | none | passive | — | no | false | — | mod:204 |
| j_stone | chips_only | `ability.extra` (25) × `N_stone` (Stone cards among all playing cards). Tally not in snapshot | `N_stone > 0` | no | true | none | B:160-163 (reads `ability.tally`); count at cards.rs:301, set at cards.rs:332 |
| j_golden | none | passive (dollar bonus) | — | no | false | — | mod:213 |
| j_lucky_cat | x | `ability.x_mult` (shared) | `x_mult > 1`. **Drift:** grows by `extra` (0.25) in the per-card stage of the same hand, on each Lucky trigger (guarded, C:144) | (yes, via Lucky rolls) | true | none | mod:363-369 |
| j_baseball | other_joker | `ability.extra` (1.5) as `xmult_mod` | in OtherJoker: the visited joker's center rarity == 2 (Uncommon), debuffed or not, and it is not Baseball itself | no | true | none | C:475-482 |
| j_bull | chips_only | `ability.extra` (2) × `(G.GAME.dollars + dollar_buffer)` | that sum > 0. **Order-dependent:** a Matador to the left that pays this hand adds 8 to the buffer | no | true | none | B:167-170; B:74-76 |
| j_diet_cola | none | SellingSelf | — | no | true | — | E:116-121 |
| j_trading | none | Discard | — | no | false | — | D:606-621 |
| j_flash | plus | `ability.mult` | `ability.mult > 0` | no | true | none (growth guarded, E:196) | E:201; E:43-46 |
| j_popcorn | plus | `ability.mult` (20 at start) | `ability.mult > 0` | no | true | none | B:513-516 |
| j_trousers | plus | `ability.mult` | `ability.mult > 0`. **Drift:** Before adds `extra` (2) if the hand contains Two Pair or Full House (guarded, B:417-419) | no | true | none | B:425-428 |
| j_ancient | none | Individual: `x_mult extra` (1.5) per scored card of the round's suit | — | no | true | — | C:324-328 |
| j_ramen | x | `ability.x_mult` (shared; 2 at start, −0.01 per discarded card) | `x_mult > 1` | no | true | none | mod:363-369; D:677-689 |
| j_walkie_talkie | none | Individual 10/4 | — | no | true | — | C:243-246 |
| j_selzer | none | retrigger | — | no | true | — | C:437-451 |
| j_castle | chips_only | `ability.extra.chips` | `extra.chips > 0` | no | true | none | D:642-645 |
| j_smiley | none | Individual `+extra` (5) mult per scored face | — | no | true | — | C:221-224 |
| j_campfire | x | `ability.x_mult` (shared) | `x_mult > 1` | no | true | none | mod:363-369 |
| j_ticket | none | Individual money | — | no | true | — | C:227-234 |
| j_mr_bones | none | EndOfRound | — | no | false | — | D:775-791 |
| j_acrobat | x | `ability.extra` (3) | `current_round.hands_left == 0` (the last hand; already decremented) | no | true | none | B:173-176 |
| j_sock_and_buskin | none | retrigger faces | — | no | true | — | C:417-420 |
| j_swashbuckler | plus | `ability.mult` = sum of `sell_cost` of every **other** card in `G.jokers`, debuffed included (cards.rs:334-341) | `ability.mult > 0` | no | true | none | B:180-183 |
| j_troubadour | none | passive | — | no | false | — | mod:206 |
| j_certificate | none | FirstHandDrawn | — | no | true | — | D:296-302 |
| j_smeared | none | passive | — | no | false | — | mod:220 |
| j_throwback | x | `ability.x_mult` = `1 + G.GAME.skips × extra` (0.25), kept by `update_cards` (cards.rs:326-327); shared rule | `x_mult > 1` | no | true | none | mod:363-369; E:250-252 |
| j_hanging_chad | none | retrigger first scoring card | — | no | true | — | C:423-426 |
| j_rough_gem | none | Individual money | — | no | true | — | C:290-297 |
| j_bloodstone | none | Individual: `extra.Xmult` on a scored Heart, 1 in `extra.odds` | — | (yes) | true | — | C:312-319 |
| j_arrowhead | none | Individual `+extra` (50) chips per scored Spade | — | no | true | — | C:306-309 |
| j_onyx_agate | none | Individual `+extra` mult per scored Club | — | no | true | — | C:300-303 |
| j_glass | x | `ability.x_mult` (shared) | `x_mult > 1` | no | true | none (D:424 guards the whole function, but the shared rule returns first) | mod:363-369 |
| j_ring_master | none | passive | — | no | false | — | mod:223 |
| j_flower_pot | x | `ability.extra` (3) | the scoring hand covers Hearts, Diamonds, Spades and Clubs: non-Wild cards fill their first free suit (debuffed cards count), then each non-debuffed Wild fills one | no | true | none | B:224-247 |
| j_blueprint | copy | the right neighbour's JokerMain result | see (c) | — | true | — | mod:301-308, 312-321 |
| j_wee | chips_only | `ability.extra.chips` | always, even 0. **Drift:** grows by `chip_mod` (8) per scored 2 in the per-card stage (guarded, C:159) | no | true | none | C:166 |
| j_merry_andy | none | passive | — | no | false | — | mod:205 |
| j_oops | none | passive | — | no | false | — | mod:209 |
| j_idol | none | Individual: `x_mult extra` (2) per scored card of the round's rank and suit | — | no | true | — | C:207-212 |
| j_seeing_double | x | `ability.extra` (2) | the scoring hand has a Club and a card of another suit (non-Wild cards count every suit, debuffed cards none; each Wild fills one empty suit, Clubs first). Excluded from the shared `x_mult` rule by name (mod:363) | no | true | none | B:252-283 |
| j_matador | none | JokerMain returns `dollars = extra` (8) and pays into `dollar_buffer` immediately | `G.GAME.blind.triggered` | no | true | none | D:408-419 |
| j_hit_the_road | x | `ability.x_mult` (shared; +0.5 per discarded Jack this round) | `x_mult > 1` | no | true | none | mod:363-369 |
| j_duo | x | `ability.x_mult` (2), shared | contains Pair | no | true | none | mod:363-369 |
| j_trio | x | `ability.x_mult` (3), shared | contains Three of a Kind | no | true | none | mod:363-369 |
| j_family | x | `ability.x_mult` (4), shared | contains Four of a Kind | no | true | none | mod:363-369 |
| j_order | x | `ability.x_mult` (3), shared | contains Straight | no | true | none | mod:363-369 |
| j_tribe | x | `ability.x_mult` (2), shared | contains Flush | no | true | none | mod:363-369 |
| j_stuntman | chips_only | `ability.extra.chip_mod` (250) | always | no | true | none | B:186-188 |
| j_invisible | none | SellingSelf / EndOfRound | — | no | false | — | E:127-164 |
| j_brainstorm | copy | the leftmost joker's JokerMain result | see (c) | — | true | — | mod:309, 312-321 |
| j_satellite | none | passive (dollar bonus) | — | no | false | — | mod:215 |
| j_shoot_the_moon | none | held stage: `h_mult 13` per held Queen (hard-coded 13, not `extra`) | — | no | true | — | C:341-355 |
| j_drivers_license | x | `ability.extra` (3) | `N_enhanced >= 16`, where `N_enhanced` = playing cards whose center != `c_base` (any enhancement). Tally not in snapshot | no | true | none | B:192-195 (reads `ability.tally`); count at cards.rs:303, set at cards.rs:329 |
| j_cartomancer | none | SettingBlind | — | no | true | — | D:219-225 |
| j_astronomer | none | passive | — | no | false | — | mod:211 |
| j_burnt | none | PreDiscard | — | no | true | — | D:546-557 |
| j_bootstraps | plus | `ability.extra.mult` (2) × `floor((G.GAME.dollars + dollar_buffer) / ability.extra.dollars)` (5) | the floor >= 1. **Order-dependent** on Matador to its left, as for Bull | no | true | none | B:199-205 |
| j_caino | x | `ability.caino_xmult` | `caino_xmult > 1` | no | true | none | D:518-521 |
| j_triboulet | none | Individual: `x_mult extra` (2) per scored King/Queen | — | no | true | — | C:331-334 |
| j_yorick | x | `ability.x_mult` (shared; +`extra.xmult` every `extra.discards` discarded cards) | `x_mult > 1` | no | true | none | mod:363-369; D:693-708 |
| j_chicot | none | SettingBlind | — | no | false | — | D:269-278 |
| j_perkeo | none | EndingShop | — | no | true | — | E:223-228 |

Counts: plus 23, x 28, chips_only 15, both 0, copy 2, other_joker 1, none 81. Total 150.

Notes on the shared rule (mod:347-385). It runs for **every** joker before its own function, in this order:
1. If the name is not "Seeing Double", `ability.x_mult > 1`, and the type check passes, it returns `xmult_mod = ability.x_mult`. For a center with no `type` this means any hand; for a typed center the hand must contain that type.
2. Otherwise, if `ability.t_mult > 0` and the hand contains the center's `type` (a typeless joker fails here), it returns `mult_mod = t_mult`.
3. Otherwise, if `ability.t_chips > 0` and the hand contains the type, it returns `chip_mod = t_chips`.

So any joker whose `ability.x_mult` exceeds 1 scores through the shared rule, whatever its own function does. In the base data the only such jokers are the 18 marked "shared" above.

## (a) Full list of Joker keys (150)

j_joker, j_greedy_joker, j_lusty_joker, j_wrathful_joker, j_gluttenous_joker, j_jolly, j_zany, j_mad, j_crazy, j_droll, j_sly, j_wily, j_clever, j_devious, j_crafty, j_half, j_stencil, j_four_fingers, j_mime, j_credit_card, j_ceremonial, j_banner, j_mystic_summit, j_marble, j_loyalty_card, j_8_ball, j_misprint, j_dusk, j_raised_fist, j_chaos, j_fibonacci, j_steel_joker, j_scary_face, j_abstract, j_delayed_grat, j_hack, j_pareidolia, j_gros_michel, j_even_steven, j_odd_todd, j_scholar, j_business, j_supernova, j_ride_the_bus, j_space, j_egg, j_burglar, j_blackboard, j_runner, j_ice_cream, j_dna, j_splash, j_blue_joker, j_sixth_sense, j_constellation, j_hiker, j_faceless, j_green_joker, j_superposition, j_todo_list, j_cavendish, j_card_sharp, j_red_card, j_madness, j_square, j_seance, j_riff_raff, j_vampire, j_shortcut, j_hologram, j_vagabond, j_baron, j_cloud_9, j_rocket, j_obelisk, j_midas_mask, j_luchador, j_photograph, j_gift, j_turtle_bean, j_erosion, j_reserved_parking, j_mail, j_to_the_moon, j_hallucination, j_fortune_teller, j_juggler, j_drunkard, j_stone, j_golden, j_lucky_cat, j_baseball, j_bull, j_diet_cola, j_trading, j_flash, j_popcorn, j_trousers, j_ancient, j_ramen, j_walkie_talkie, j_selzer, j_castle, j_smiley, j_campfire, j_ticket, j_mr_bones, j_acrobat, j_sock_and_buskin, j_swashbuckler, j_troubadour, j_certificate, j_smeared, j_throwback, j_hanging_chad, j_rough_gem, j_bloodstone, j_arrowhead, j_onyx_agate, j_glass, j_ring_master, j_flower_pot, j_blueprint, j_wee, j_merry_andy, j_oops, j_idol, j_seeing_double, j_matador, j_hit_the_road, j_duo, j_trio, j_family, j_order, j_tribe, j_stuntman, j_invisible, j_brainstorm, j_satellite, j_shoot_the_moon, j_drivers_license, j_cartomancer, j_astronomer, j_burnt, j_bootstraps, j_caino, j_triboulet, j_yorick, j_chicot, j_perkeo.

(Order = `CENTERS` order in generated.rs:311 onward; the `j_joker` entry starts at generated.rs:312.)

## (b) +Mult / xMult main-stage jokers with blueprint_compat = false

**None.** The 29 `blueprint_compat: false` jokers are four_fingers, credit_card, chaos, delayed_grat, pareidolia, egg, splash, sixth_sense, shortcut, cloud_9, rocket, midas_mask, gift, turtle_bean, to_the_moon, juggler, drunkard, golden, trading, mr_bones, troubadour, smeared, ring_master, merry_andy, oops, invisible, satellite, astronomer and chicot. All of them are class none.

Also: **the engine never reads `blueprint_compat`.** A grep of `jackdaw-core/src` finds no use; it appears only in `jackdaw-data` (types.rs, generated.rs) and `xtask/src/codegen.rs`. The copy path (mod:299-321) has no compat check, so a copy's behaviour comes only from the `ctx.blueprint` guards inside each joker's function. (In the Lua game the flag is also only a UI hint. That is from memory and was not checked here.)

## (c) How Blueprint and Brainstorm resolve copies (mod:294-343)

- Target. Blueprint takes the joker at its own index + 1 in `G.jokers` (mod:301-308). Brainstorm takes `jokers().first()`, the leftmost joker (mod:309). A Blueprint in the rightmost slot has no target. A Brainstorm in the leftmost slot targets itself, and `filter(|&o| o != id)` drops that (mod:312).
- Copy call (mod:312-321): `ctx.blueprint += 1`, and `ctx.blueprint_card` is set to the **first** copier in the chain (mod:314). The engine then calls `calculate_joker(other, ctx)` with `id = other`, so the copied joker's function reads the **copied joker's own ability** (its `mult`, `x_mult`, `extra` ...). It runs the full path for that joker: debuff check (mod:254), the shared rules, then its function. A result gets `ret.card = blueprint_card` (credit only) and is returned.
- Loop and depth. A chain (Blueprint → Blueprint → X, or Brainstorm → Blueprint → Brainstorm ...) recurses. Each level adds 1 to `ctx.blueprint`. When `ctx.blueprint > #G.jokers + 1`, the call returns `None` (mod:315-317), so a cycle ends with no effect.
- Fall-through. If the copied call returns `None` (target debuffed, condition false, or the loop cutoff), the copier continues with its **own** JokerMain: `joker_main_shared(copier)` (Blueprint's and Brainstorm's ability has `x_mult` 1 and `t_*` 0, so nothing), then `Dispatch::Blueprint/Brainstorm` → `None` (mod:323-342). A failed copy gives nothing.
- Debuffed copier: `calculate_joker` returns `None` before any copy (mod:254-256).
- Copy guards. No JokerMain arm checks `ctx.blueprint`. The only JokerMain arm with a guard is Gros Michel versus Cavendish (`JokerMain if gros`, A:74), which is not a copy guard. The `blueprint` checks in the batches all sit in Before, After, Discard, SettingBlind, Individual, UsingConsumeable, PlayingCardAdded, SellingCard, RerollShop and SkippingBooster arms (greps listed at B:342,385,398,419,437,443,460,485,528,546; C:144,159,440; D:104,140,271,390,424,501,508,608,627,654,678,694; E:69,94,129,170,196,210). The dispatcher also refuses copies of the plain EndOfRound branch (mod:325-327). For the main stage, then, **a copy returns exactly what the copied joker returns at that moment**. Misprint rolls fresh for each copy, and Matador pays again for each copy.
- Loyalty Card through a copy runs `loyalty_card(id = Loyalty)` and rewrites Loyalty's `loyalty_remaining` with the same value. No other side effect.
- Comment versus code. The doc comment at mod:387-388 says "Without a Blueprint the shared rules still run after it when it returns nothing", but the code returns `self.loyalty_card(...)` directly (mod:350-352), so the shared rules never run for Loyalty Card. No value changes: Loyalty's `x_mult` is 1 and its `t_mult` and `t_chips` are 0 (its config has only `extra`).

## (d) Editions around a joker (scoring:517-578)

For each card in `G.jokers` **and then each card in `G.consumeables`** (scoring:517-519), in left-to-right order:
1. The card's own edition, `edition_mods(id)` (scoring:160-168 via `get_edition`, which returns `None` for a **debuffed** card, card.rs:1040-1042):
   - Foil: `hand_chips += 50` (scoring:523-526).
   - Holo: `mult += 10` (scoring:527-530).
   Values come from `e_foil` / `e_holo` / `e_polychrome` `config.extra` = 50 / 10 / 1.5 (generated.rs:9075, 9106, 9137; card.rs:321-337).
2. The card's JokerMain effect, applied as `mult += mult_mod`, then `chips += chip_mod`, then `mult *= xmult_mod`, then dollars, recorded only (scoring:532-553).
3. The OtherJoker pass: every joker `v` is called with `other_joker = id`, and returned `mult_mod` / `chip_mod` / `xmult_mod` apply at once (scoring:554-573).
4. Polychrome: `mult *= 1.5` (scoring:574-577), **after** the joker's own effect and after any Baseball hit on it.

Copies and editions. The edition is looked up by the loop's `id`, the copier itself (scoring:520). So a Blueprint or Brainstorm applies **its own** edition at **its own** position, around the copied effect: Foil or Holo before, Polychrome after. The copied joker's edition is not copied, because `calculate_joker` returns only the joker effect. A debuffed joker gets neither its edition nor its effect.

Consumables. Planet cards in the consumable area go through the same loop after all jokers. With the Observatory voucher, a Planet whose hand equals the scored hand returns `xmult_mod = 1.5` (mod:265-291). Consumable editions apply in the same way. After the loop comes the deck's final step (Plasma, scoring:580-584).

## (e) Baseball Card (C:475-482; scoring:554-573)

- It acts only in `Kind::OtherJoker`. For each joker `id` the main loop reaches (and each consumable; consumables have no rarity, so they never qualify), the engine calls every joker in `G.jokers` with `other_joker = id`. Baseball returns `xmult_mod = ability.extra` (1.5) when `rarity(other) == 2` (Uncommon) and `other != Baseball`.
- Position. The x1.5 lands at the **Uncommon joker's position**: right after that joker's own JokerMain effect and before that joker's Polychrome x1.5 (scoring:554-577). It does not land at Baseball's position.
- It fires for every Uncommon, whether or not that joker produced a main effect, and **even if that Uncommon is debuffed**. The OtherJoker loop visits every id, and Baseball's check reads only the center's rarity. Baseball itself must not be debuffed (mod:254).
- Baseball, Blueprint and Brainstorm are all rarity 3 (generated.rs:3234, 4207, 4684). So Baseball never hits itself or a copier, and a Blueprint copying an Uncommon gets no extra Baseball hit at its position.
- Copies of Baseball. Blueprint or Brainstorm targeting Baseball, in the OtherJoker call, recurses into `calculate_joker(baseball, ctx)` with Baseball's id (mod:318). It returns the same x1.5 for each Uncommon, so **each copy of Baseball adds another x1.5 per Uncommon**, also applied at the Uncommon's position. The order among Baseball and its copies is the `G.jokers` order of the callers, which does not matter for pure multiplication.
- Uncommon jokers (rarity 2, generated.rs): stencil, four_fingers, mime, ceremonial, marble, loyalty_card, dusk, fibonacci, steel_joker, hack, pareidolia, space, burglar, blackboard, sixth_sense, constellation, hiker, card_sharp, madness, seance, vampire, shortcut, hologram, cloud_9, rocket, midas_mask, luchador, gift, turtle_bean, erosion, to_the_moon, stone, lucky_cat, bull, diet_cola, trading, flash, trousers, ramen, selzer, castle, mr_bones, acrobat, sock_and_buskin, troubadour, certificate, smeared, throwback, rough_gem, bloodstone, arrowhead, onyx_agate, glass, ring_master, flower_pot, merry_andy, oops, idol, seeing_double, matador, satellite, cartomancer, astronomer, bootstraps.

## Surprises worth acting on

1. Steel Joker, Stone Joker and Driver's License read `ability.tally`, which snapshots do not carry. Count Steel, Stone and enhanced cards over deck+hand+discard+play (`playing_cards()`, game.rs:343-345; area.rs:257). `update_cards` is the only writer of `tally` (cards.rs:324-332), and it does not run inside the single `EvaluatePlay` event (game.rs:307-317). So the tally used at JokerMain equals the count at the last settle (the snapshot count). Before-stage changes in the same hand (Vampire stripping enhancements, Midas Mask making Gold cards, DNA copying a card) do **not** move Steel Joker, Stone Joker or Driver's License.
2. Snapshot-to-JokerMain drift for Green Joker (+1 every hand), Ride the Bus, Spare Trousers, Runner, Square, Obelisk, Vampire, Lucky Cat and Wee. Supernova and Card Sharp counters include the current hand; Acrobat's `hands_left` is already decremented. DNA (first hand of the round, one card) copies the card in Before and calls `playing_card_joker_effects` (D:340-347). That grows Hologram's `x_mult` by `extra` before JokerMain, and Erosion's live `#G.playing_cards` count rises by one.
3. Loyalty Card's stored `loyalty_remaining` comes from its last JokerMain evaluation. Recompute it from `G.GAME.hands_played − ability.hands_played_at_create`.
4. Ordering matters beyond +/x: Matador pays into `dollar_buffer` during JokerMain, so Bull and Bootstraps to its right gain value. Baseball's x1.5 sits at each Uncommon's slot, before that slot's Polychrome.
5. `blueprint_compat` is ignored by the engine. No JokerMain path is copy-guarded.
