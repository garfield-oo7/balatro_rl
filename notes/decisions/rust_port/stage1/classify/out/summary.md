
## out/scan_p1.json

| tape | t | phase | ante | after | first-divergence classes | paths (42404f6 != Rust, first values) | reconverged | last t |
|---|---:|---|---:|---|---|---|---|---:|
| 710001_b218_a640 | 22 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["S_T: 0 != 1", "D_3: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["S_T: 0 != 1", "D_3: 0 != 1"] | 25 | 33 |
| 710002_b200_a500 | 18 | pack_opening | 2 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_K: 0 != 1", "H_8: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["D_K: 0 != 1", "H_8: 0 != 1"] | 21 | 27 |
| 710002_b200_a640 | 17 | pack_opening | 2 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_K: 0 != 1", "H_8: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["D_K: 0 != 1", "H_8: 0 != 1"] | 21 | 29 |
| 710002_b218_a640 | 16 | pack_opening | 1 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["H_T: 0 != 1", "S_5: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["H_T: 0 != 1", "S_5: 0 != 1"] | 19 | 34 |
| 710003_b218_a500 | 8 | shop | 1 | ["PickPackCard", 1, [3, 5, 7]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["S_4: 0.004 != 0.002", "S_5: 0.004 != 0.002"] | - | 27 |
| 710004_b218_a500 | 31 | shop | 2 | ["PickPackCard", 0, [6]] | G38_pack_routing | `ORDER:deck` [54] | 38 | 55 |
| 710005_b200_a640 | 24 | shop | 2 | ["PickPackCard", 2, [6]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["S_4: 0.004 != 0.003"] | - | 38 |
| 710005_b218_a500 | 19 | pack_opening | 1 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_K: 0 != 1", "H_3: 0 != 3"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_K: 0 != 1", "H_3: 0 != 1"] | 23 | 27 |
| 710005_b218_a640 | 23 | selecting_hand | 1 | ["UseConsumable", 0, [2, 7]] | N_G50_suit_tiebreak, DB_G13_discard_debuff | `$.areas.hand[*].base.suit_nominal_original` ["S_2: 0.004 != 0.002", "S_T: 0.004 != 0.001"]; `$.areas.discard[*].debuff` ["D_Q: false != true", "H_9: false != true"] | - | 42 |
| 710006_b200_a500 | 6 | shop | 1 | ["Reroll"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"High Card\" != \"Full House\""] | 7 | 27 |
| 710008_b200_a640 | 24 | selecting_hand | 2 | ["SelectBlind"] | RR_G53_d6_reroll_cost | `$.current_round.reroll_cost` ["5 != 0"]; `$.round_resets.temp_reroll_cost` ["null != 0"] | - | 31 |
| 710008_b218_a500 | 15 | selecting_hand | 1 | ["SellCard", "jokers", 0] | DB_G13_discard_debuff | `$.areas.discard[*].debuff` ["C_A: false != true", "D_3: false != true"] | 16 | 30 |
| 710008_b218_a640 | 27 | blind_select | 2 | ["SkipBlind"] | X_G41_boss_rerolled | `$.round_resets.boss_rerolled` ["false != true"] | - | 36 |
| 710010_b218_a500 | 16 | shop | 1 | ["PickPackCard", 0, [1, 6, 7]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_9: 0.001 != 0.003", "D_2: 0.001 != 0.004"] | - | 26 |
| 710011_b200_a500 | 13 | selecting_hand | 1 | ["SellCard", "jokers", 0] | DB_G13_discard_debuff | `$.areas.discard[*].debuff` ["C_T: false != true", "H_T: false != true"] | 17 | 33 |
| 710011_b218_a500 | 52 | pack_opening | 2 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_7: 0 != 1", "H_9: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_7: 0 != 1", "H_9: 0 != 1"] | 59 | 67 |
| 710011_b218_a640 | 24 | pack_opening | 1 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_T: 0 != 4", "H_9: 0 != 1"]; `$.areas.pack_cards[*].costs.extra_cost` ["D_T: 0 != 3"] | 25 | 33 |
| 710013_b200_a640 | 9 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"High Card\" != \"Full House\""] | 17 | 19 |
| 710013_b218_a640 | 5 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"High Card\" != \"Full House\""] | 7 | 21 |
| 710014_b200_a640 | 13 | selecting_hand | 1 | ["PlayHand", [1, 2, 3, 4]] | G57_hook_order | `ORDER:discard` [13] | 19 | 26 |
| 710014_b218_a640 | 21 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_7: 0 != 1", "S_8: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["D_7: 0 != 1", "S_8: 0 != 1"] | 24 | 54 |
| 710015_b218_a500 | 17 | shop | 1 | ["PickPackCard", 1, null] | SH_G35_secret_visible | `$.hands.Five of a Kind.visible` ["true != false"]; `$.hands.Flush Five.visible` ["true != false"] | - | 52 |
| 710016_b218_a500 | 31 | pack_opening | 2 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_J: 0 != 1", "S_Q: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_J: 0 != 1", "S_Q: 0 != 1"] | 38 | 46 |
| 710017_b200_a640 | 7 | shop | 1 | ["PickPackCard", 1, [1, 5]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_K: 0.001 != 0.004"] | - | 29 |
| 710018_b200_a500 | 34 | shop | 2 | ["PickPackCard", 1, null] | G38_pack_routing+G60_grim_suit, N_G50_suit_tiebreak, G38_pack_routing | `$.areas.deck[*].base.suit` ["C_A: \"Clubs\" != \"Diamonds\"", "H_A: \"Hearts\" != \"Clubs\""]; `$.areas.deck[*].base.suit_nominal` ["C_A: 0.02 != 0.01", "H_A: 0.03 != 0.02"]; `$.areas.deck[*].base.suit_nominal_original` ["C_A: 0.002 != 0.001", "H_A: 0.003 != 0.002"]; `ORDER:deck` [53] | - | 52 |
| 710018_b218_a500 | 13 | blind_select | 1 | ["SkipBlind"] | X_G41_boss_rerolled | `$.round_resets.boss_rerolled` ["false != true"] | - | 22 |
| 710018_b218_a640 | 24 | shop | 1 | ["PickPackCard", 1, null] | G38_pack_routing+G60_grim_suit, N_G50_suit_tiebreak, G38_pack_routing | `$.areas.deck[*].base.suit` ["C_A: \"Clubs\" != \"Diamonds\"", "H_A: \"Hearts\" != \"Clubs\""]; `$.areas.deck[*].base.suit_nominal` ["C_A: 0.02 != 0.01", "H_A: 0.03 != 0.02"]; `$.areas.deck[*].base.suit_nominal_original` ["C_A: 0.002 != 0.001", "H_A: 0.003 != 0.002"]; `ORDER:deck` [53] | - | 52 |
| 710020_b218_a500 | 18 | shop | 2 | ["CashOut"] | SF_G42_shop_free | `$.sim.shop_free` ["false != true"] | - | 41 |
| 710021_b200_a640 | 23 | selecting_hand | 1 | ["SellCard", "jokers", 0] | DB_G13_discard_debuff | `$.areas.discard[*].debuff` ["C_K: false != true", "D_K: false != true"] | 26 | 55 |
| 710024_b200_a500 | 10 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_6: 0 != 1", "D_5: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_6: 0 != 1", "D_5: 0 != 1"] | 15 | 44 |
| 710024_b218_a640 | 7 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_6: 0 != 1", "D_5: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_6: 0 != 1", "D_5: 0 != 1"] | 10 | 16 |
| 710025_b218_a500 | 11 | shop | 1 | ["CashOut"] | SF_G42_shop_free | `$.sim.shop_free` ["false != true"] | 21 | 34 |
| 710025_b218_a640 | 16 | pack_opening | 1 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_2: 0 != 1", "D_6: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["D_2: 0 != 1", "D_6: 0 != 1"] | 19 | 40 |
| 710026_b200_a640 | 39 | pack_opening | 2 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["S_8: 0 != 1", "C_J: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["S_8: 0 != 1", "C_J: 0 != 1"] | 43 | 52 |
| 710028_b218_a640 | 23 | selecting_hand | 1 | ["PlayHand", [0, 1, 3, 4]] | LY_G59_loyalty | `$.areas.jokers[*].ability.loyalty_remaining` ["j_loyalty_card: 5 != 4"] | 24 | 31 |
| 710029_b200_a500 | 16 | selecting_hand | 1 | ["PlayHand", [3, 4, 5, 6, 7]] | G57_hook_order | `ORDER:discard` [11] | - | 21 |
| 710029_b200_a640 | 30 | round_eval | 2 | ["PlayHand", [0, 1, 2, 4, 5]] | G57_hook_order | `ORDER:deck` [52] | 31 | 50 |
| 710029_b218_a500 | 18 | selecting_hand | 1 | ["PlayHand", [4, 5, 6, 7]] | G57_hook_order | `ORDER:discard` [6] | - | 24 |
| 710029_b218_a640 | 11 | selecting_hand | 1 | ["PlayHand", [2, 3, 4]] | G57_hook_order | `ORDER:discard` [17] | 14 | 27 |
| 710030_b200_a500 | 23 | selecting_hand | 1 | ["PlayHand", [0, 1, 3, 4, 6]] | G57_hook_order | `ORDER:discard` [7] | 29 | 42 |
| 710030_b218_a500 | 25 | selecting_hand | 1 | ["PlayHand", [0]] | G57_hook_order | `ORDER:discard` [13] | 29 | 37 |
| 710030_b218_a640 | 30 | round_eval | 2 | ["PlayHand", [3, 4, 5]] | G57_hook_order | `ORDER:deck` [52] | 31 | 45 |

Counts by first-divergence label (a tape with two labels counts in both):

- K_A6_card_costs: 13
- G57_hook_order: 8
- N_G50_suit_tiebreak: 7
- DB_G13_discard_debuff: 4
- G38_pack_routing: 3
- O_G182_todo_hand: 3
- X_G41_boss_rerolled: 2
- G38_pack_routing+G60_grim_suit: 2
- SF_G42_shop_free: 2
- RR_G53_d6_reroll_cost: 1
- SH_G35_secret_visible: 1
- LY_G59_loyalty: 1

Later events with a label that is not a named class (downstream or UNEXPLAINED):

- 710001_b218_a640 t=24 blind_select: downstream:ORDER_deck
- 710002_b200_a500 t=20 blind_select: downstream:ORDER_deck
- 710002_b200_a640 t=19 shop: downstream:ORDER_deck
- 710002_b218_a640 t=18 blind_select: downstream:ORDER_deck
- 710003_b218_a500 t=18 shop: N_G50_suit_tiebreak (downstream position), downstream:ORDER_deck
- 710004_b218_a500 t=32 pack_opening: downstream:MOVE_deck->hand, downstream:MOVE_hand->deck, downstream:unclassified
- 710005_b218_a500 t=21 blind_select: downstream:ORDER_deck
- 710011_b218_a500 t=55 shop: downstream:ORDER_deck
- 710014_b200_a640 t=14 selecting_hand: downstream:ORDER_discard
- 710014_b218_a640 t=23 blind_select: downstream:ORDER_deck
- 710016_b218_a500 t=33 pack_opening: downstream:ORDER_deck
- 710018_b200_a500 t=35 blind_select: downstream:unclassified, N_G50_suit_tiebreak (downstream position), downstream:ORDER_deck
- 710018_b218_a640 t=25 blind_select: downstream:unclassified, N_G50_suit_tiebreak (downstream position), downstream:ORDER_deck
- 710020_b218_a500 t=40 selecting_hand: N_G50_suit_tiebreak (downstream position), downstream:ORDER_hand, SF_G42_shop_free
- 710021_b200_a640 t=47 pack_opening: downstream:MOVE_deck->hand, downstream:MOVE_hand->deck, downstream:unclassified
- 710024_b200_a500 t=12 shop: downstream:ORDER_deck
- 710024_b218_a640 t=9 blind_select: downstream:ORDER_deck
- 710025_b218_a640 t=18 blind_select: downstream:ORDER_deck
- 710026_b200_a640 t=42 blind_select: downstream:ORDER_deck
- 710029_b200_a500 t=18 selecting_hand: downstream:ORDER_discard
- 710029_b200_a640 t=39 selecting_hand: N_G50_suit_tiebreak (downstream position), downstream:ORDER_hand
- 710029_b218_a500 t=19 selecting_hand: downstream:ORDER_discard
- 710029_b218_a640 t=12 selecting_hand: downstream:ORDER_discard
- 710030_b200_a500 t=24 selecting_hand: downstream:ORDER_discard
- 710030_b218_a500 t=27 selecting_hand: downstream:ORDER_discard

HIDDEN-path differences (blind_choices, blind_tags, bosses_used at blind select / hand play):

- none

Depth: first divergence (tapes with one) and tape end (all tapes)

| ante | first divergences | tapes ending in this ante |
|---:|---:|---:|
| 1 | 29 | 79 |
| 2 | 13 | 40 |
| 3 | 0 | 1 |

First-divergence step: n=42, min 5, median 18, 90% 31, max 52. Tape length (last t): n=120, median 26, max 67; tapes without a divergence: 78.

| first-divergence step | tapes |
|---|---:|
| 0-9 | 6 |
| 10-19 | 17 |
| 20-29 | 12 |
| 30-39 | 6 |
| 40-49 | 0 |
| 50-59 | 1 |
| 60- | 0 |

## out/scan_deep.json

| tape | t | phase | ante | after | first-divergence classes | paths (42404f6 != Rust, first values) | reconverged | last t |
|---|---:|---|---:|---|---|---|---|---:|
| 710031_b218_a500 | 25 | pack_opening | 2 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["H_A: 0 != 1", "S_Q: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["H_A: 0 != 1", "S_Q: 0 != 1"] | 29 | 46 |
| 710032_b200_a640 | 30 | selecting_hand | 1 | ["PlayHand", [0]] | G57_hook_order | `ORDER:discard` [22] | - | 32 |
| 710032_b218_a500 | 21 | selecting_hand | 1 | ["PlayHand", [2, 3]] | G57_hook_order | `ORDER:discard` [4] | - | 27 |
| 710032_b218_a640 | 19 | round_eval | 2 | ["PlayHand", [1, 2, 3, 4, 6]] | G57_hook_order | `ORDER:deck` [52] | 20 | 64 |
| 710033_b200_a500 | 17 | shop | 2 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Straight Flush\" != \"Four of a Kind\""] | 22 | 42 |
| 710033_b218_a500 | 19 | shop | 2 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Straight Flush\" != \"Four of a Kind\""] | 22 | 57 |
| 710033_b218_a640 | 11 | shop | 2 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Straight Flush\" != \"Four of a Kind\""] | - | 29 |
| 710034_b200_a500 | 20 | pack_opening | 2 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["H_6: 0 != 1", "C_9: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["H_6: 0 != 1", "C_9: 0 != 1"] | 23 | 28 |
| 710035_b218_a500 | 21 | round_eval | 2 | ["PlayHand", [1, 2, 3, 4, 5]] | G57_hook_order | `ORDER:deck` [52] | 22 | 52 |
| 710035_b218_a640 | 14 | selecting_hand | 1 | ["PlayHand", [2, 3]] | G57_hook_order | `ORDER:discard` [8] | 18 | 42 |
| 710037_b200_a640 | 7 | pack_opening | 1 | ["OpenBooster", 0] | O_G182_todo_hand | `$.areas.pack_cards[*].ability.to_do_poker_hand` ["j_todo_list: \"Pair\" != \"Flush\""] | 8 | 15 |
| 710037_b218_a500 | 10 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_6: 0 != 1", "D_T: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_6: 0 != 1", "D_T: 0 != 1"] | 14 | 31 |
| 710039_b200_a500 | 12 | selecting_hand | 1 | ["PlayHand", [1, 2, 4, 5, 6]] | G57_hook_order | `ORDER:discard` [15] | 19 | 39 |
| 710039_b200_a640 | 23 | selecting_hand | 1 | ["PlayHand", [0, 1, 2]] | G57_hook_order | `ORDER:discard` [10] | 30 | 44 |
| 710039_b218_a500 | 22 | selecting_hand | 1 | ["PlayHand", [1, 2, 3]] | G57_hook_order | `ORDER:discard` [5] | 28 | 41 |
| 710039_b218_a640 | 16 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_3: 0 != 1", "C_3: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_3: 0 != 1", "C_3: 0 != 1"] | 19 | 33 |
| 710041_b200_a640 | 21 | selecting_hand | 1 | ["SelectBlind"] | G55_marble_stone_shuffled_in, G55_marble_stone_shuffled_in | `MOVE:hand->deck` ["D_9", "D_J"]; `MOVE:deck->hand` ["D_A", "D_K"] | - | 57 |
| 710041_b218_a640 | 22 | shop | 1 | ["PickPackCard", 0, [2, 3, 4]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_T: 0.001 != 0.002", "D_6: 0.001 != 0.004"] | - | 103 |
| 710042_b200_a500 | 10 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["S_9: 0 != 1", "S_T: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["S_9: 0 != 1", "S_T: 0 != 1"] | 13 | 82 |
| 710043_b200_a500 | 1 | blind_select | 1 | ["SkipBlind"] | X_G41_boss_rerolled | `$.round_resets.boss_rerolled` ["false != true"] | 26 | 40 |
| 710043_b200_a640 | 16 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Four of a Kind\" != \"Three of a Kind\""] | - | 23 |
| 710043_b218_a500 | 20 | selecting_hand | 1 | ["UseConsumable", 1, [0, 3, 4]] | N_G50_suit_tiebreak | `$.areas.hand[*].base.suit_nominal_original` ["S_5: 0.004 != 0.002", "S_8: 0.004 != 0.002"] | - | 60 |
| 710044_b218_a500 | 27 | shop | 2 | ["PickPackCard", 0, [0, 3]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_6: 0.001 != 0.003"] | - | 41 |
| 710044_b218_a640 | 43 | shop | 2 | ["PickPackCard", 0, [4, 5]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_4: 0.001 != 0.003", "D_5: 0.001 != 0.004"] | - | 52 |
| 710047_b200_a500 | 31 | pack_opening | 2 | ["SkipBlind"] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["H_2: 0 != 1", "D_J: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["H_2: 0 != 1", "D_J: 0 != 1"] | 32 | 39 |
| 710047_b200_a640 | 26 | pack_opening | 2 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["H_2: 0 != 1", "D_J: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["H_2: 0 != 1", "D_J: 0 != 1"] | 29 | 103 |
| 710047_b218_a500 | 1 | blind_select | 1 | ["SkipBlind"] | X_G41_boss_rerolled | `$.round_resets.boss_rerolled` ["false != true"] | 9 | 23 |
| 710049_b200_a500 | 21 | selecting_hand | 1 | ["PlayHand", [0, 4, 5, 6, 7]] | G57_hook_order | `ORDER:discard` [13] | 27 | 50 |
| 710049_b218_a640 | 24 | selecting_hand | 1 | ["PlayHand", [0, 3, 4, 5, 7]] | G57_hook_order | `ORDER:discard` [16] | - | 30 |
| 710050_b200_a500 | 16 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Full House\" != \"Two Pair\""] | 30 | 41 |
| 710050_b200_a640 | 19 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Full House\" != \"Two Pair\""] | 26 | 29 |
| 710050_b218_a500 | 19 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Full House\" != \"Two Pair\""] | 21 | 42 |
| 710050_b218_a640 | 20 | shop | 1 | ["CashOut"] | O_G182_todo_hand | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ["j_todo_list: \"Full House\" != \"Two Pair\""] | 23 | 33 |
| 710051_b200_a500 | 20 | selecting_hand | 1 | ["SellCard", "jokers", 1] | G37_hand_grows_draws | `MOVE:deck->hand` ["D_7"] | - | 26 |
| 710051_b218_a500 | 29 | selecting_hand | 1 | ["SellCard", "jokers", 0] | G37_hand_grows_draws | `MOVE:deck->hand` ["C_K"] | - | 49 |
| 710051_b218_a640 | 27 | selecting_hand | 1 | ["PlayHand", [2, 3, 4, 5, 6]] | G57_hook_order | `ORDER:discard` [12] | 32 | 42 |
| 710053_b218_a500 | 1 | blind_select | 1 | ["SkipBlind"] | X_G41_boss_rerolled | `$.round_resets.boss_rerolled` ["false != true"] | 19 | 32 |
| 710053_b218_a640 | 25 | pack_opening | 2 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_2: 0 != 3", "S_K: 0 != 1"]; `$.areas.pack_cards[*].costs.extra_cost` ["D_2: 0 != 2"] | - | 43 |
| 710054_b200_a640 | 47 | pack_opening | 2 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["S_A: 0 != 1", "D_A: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["S_A: 0 != 1", "D_A: 0 != 1"] | 48 | 62 |
| 710056_b200_a500 | 99 | game_over | 4 | ["PlayHand", [0, 3, 4, 7]] | G265_lost_round_events | `$.game.hand_size` ["11 != 12"] | - | 99 |
| 710056_b218_a500 | 8 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_6: 0 != 1", "S_8: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_6: 0 != 1", "S_8: 0 != 1"] | 12 | 17 |
| 710058_b200_a500 | 24 | selecting_hand | 1 | ["PlayHand", [0, 1, 4, 5]] | G57_hook_order | `ORDER:discard` [6] | - | 30 |
| 710058_b200_a640 | 12 | pack_opening | 1 | ["OpenBooster", 1] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["D_6: 0 != 1", "C_K: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["D_6: 0 != 1", "C_K: 0 != 1"] | 17 | 50 |
| 710058_b218_a500 | 26 | selecting_hand | 1 | ["PlayHand", [0, 1, 3, 4]] | G57_hook_order | `ORDER:discard` [14] | 29 | 39 |
| 710059_b200_a640 | 8 | shop | 1 | ["PickPackCard", 1, [3, 4, 5]] | N_G50_suit_tiebreak | `$.areas.deck[*].base.suit_nominal_original` ["D_9: 0.001 != 0.002", "D_T: 0.001 != 0.003"] | - | 18 |
| 710060_b200_a500 | 16 | pack_opening | 1 | ["OpenBooster", 0] | K_A6_card_costs | `$.areas.pack_cards[*].costs.cost` ["C_2: 0 != 1", "D_9: 0 != 1"]; `$.areas.pack_cards[*].costs.sell_cost` ["C_2: 0 != 1", "D_9: 0 != 1"] | 20 | 24 |

Counts by first-divergence label (a tape with two labels counts in both):

- G57_hook_order: 13
- K_A6_card_costs: 12
- O_G182_todo_hand: 9
- N_G50_suit_tiebreak: 5
- X_G41_boss_rerolled: 3
- G55_marble_stone_shuffled_in: 2
- G37_hand_grows_draws: 2
- G265_lost_round_events: 1

Later events with a label that is not a named class (downstream or UNEXPLAINED):

- 710031_b218_a500 t=28 blind_select: downstream:ORDER_deck
- 710032_b218_a500 t=22 selecting_hand: downstream:ORDER_discard
- 710034_b200_a500 t=22 blind_select: downstream:ORDER_deck
- 710035_b218_a640 t=16 selecting_hand: downstream:ORDER_discard
- 710037_b218_a500 t=12 blind_select: downstream:ORDER_deck
- 710039_b200_a500 t=13 selecting_hand: downstream:ORDER_discard
- 710039_b200_a640 t=24 selecting_hand: downstream:ORDER_discard
- 710039_b218_a500 t=24 selecting_hand: downstream:ORDER_discard
- 710039_b218_a640 t=18 blind_select: downstream:ORDER_deck
- 710041_b200_a640 t=22 selecting_hand: downstream:MOVE_discard->deck, downstream:MOVE_deck->discard, downstream:MOVE_hand->deck, downstream:MOVE_deck->hand
- 710042_b200_a500 t=12 blind_select: downstream:ORDER_deck
- 710043_b200_a500 t=31 shop: downstream:ORDER_deck
- 710043_b218_a500 t=41 selecting_hand: N_G50_suit_tiebreak (downstream position), downstream:ORDER_hand
- 710047_b200_a640 t=28 blind_select: downstream:ORDER_deck
- 710047_b218_a500 t=7 selecting_hand: downstream:ORDER_discard, X_G41_boss_rerolled
- 710049_b200_a500 t=22 selecting_hand: downstream:ORDER_discard
- 710049_b218_a640 t=25 selecting_hand: downstream:ORDER_discard
- 710051_b200_a500 t=21 selecting_hand: downstream:MOVE_deck->hand, downstream:MOVE_hand->discard, downstream:unclassified
- 710051_b218_a500 t=30 selecting_hand: downstream:MOVE_hand->discard, downstream:unclassified, downstream:MOVE_hand->deck
- 710051_b218_a640 t=28 selecting_hand: downstream:ORDER_discard
- 710053_b218_a500 t=23 blind_select: downstream:ORDER_deck
- 710053_b218_a640 t=27 blind_select: K_A6_card_costs, downstream:ORDER_deck
- 710056_b218_a500 t=10 shop: downstream:ORDER_deck
- 710058_b200_a500 t=25 selecting_hand: downstream:ORDER_discard
- 710058_b200_a640 t=14 pack_opening: downstream:ORDER_deck
- 710060_b200_a500 t=19 blind_select: downstream:ORDER_deck

HIDDEN-path differences (blind_choices, blind_tags, bosses_used at blind select / hand play):

- none

Depth: first divergence (tapes with one) and tape end (all tapes)

| ante | first divergences | tapes ending in this ante |
|---:|---:|---:|
| 1 | 32 | 65 |
| 2 | 13 | 51 |
| 3 | 0 | 1 |
| 4 | 1 | 3 |

First-divergence step: n=46, min 1, median 20, 90% 30, max 99. Tape length (last t): n=120, median 30, max 103; tapes without a divergence: 74.

| first-divergence step | tapes |
|---|---:|
| 0-9 | 6 |
| 10-19 | 15 |
| 20-29 | 20 |
| 30-39 | 2 |
| 40-49 | 2 |
| 50-59 | 0 |
| 60- | 1 |
