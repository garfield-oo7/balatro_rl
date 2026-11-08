| 710001_b218_a640 | 22 | pack_opening | 1 | OpenBooster 1 | pack_cards[*].costs.cost: S_T: 0 != 1, D_3: 0 != 1; pack_cards[*].costs.sell_cost: S_T: 0 != 1, D_3: 0 != 1 | K_A6_card_costs | t25 |
| 710002_b200_a500 | 18 | pack_opening | 2 | OpenBooster 1 [bl_pillar] | pack_cards[*].costs.cost: D_K: 0 != 1, H_8: 0 != 1; pack_cards[*].costs.sell_cost: D_K: 0 != 1, H_8: 0 != 1; pack_cards[*].costs.extra_cost: H_K: 0 != 5 | K_A6_card_costs | t21 |
| 710002_b200_a640 | 17 | pack_opening | 2 | OpenBooster 1 [bl_pillar] | pack_cards[*].costs.cost: D_K: 0 != 1, H_8: 0 != 1; pack_cards[*].costs.sell_cost: D_K: 0 != 1, H_8: 0 != 1; pack_cards[*].costs.extra_cost: H_K: 0 != 5 | K_A6_card_costs | t21 |
| 710002_b218_a640 | 16 | pack_opening | 1 | OpenBooster 0 | pack_cards[*].costs.cost: H_T: 0 != 1, S_5: 0 != 1; pack_cards[*].costs.sell_cost: H_T: 0 != 1, S_5: 0 != 1 | K_A6_card_costs | t19 |
| 710003_b218_a500 | 8 | shop | 1 | PickPackCard 1 [3, 5, 7] (c_world) | deck[*].base.suit_nominal_original: S_4: 0.004 != 0.002, S_5: 0.004 != 0.002 | N_G50_suit_tiebreak | no (27) |
| 710004_b218_a500 | 31 | shop | 2 | PickPackCard 0 [6] (c_cryptid) [bl_psychic] | ORDER:deck: 54 | G38_pack_routing | t38 |
| 710005_b200_a640 | 24 | shop | 2 | PickPackCard 2 [6] (c_world) [bl_pillar] | deck[*].base.suit_nominal_original: S_4: 0.004 != 0.003 | N_G50_suit_tiebreak | no (38) |
| 710005_b218_a500 | 19 | pack_opening | 1 | OpenBooster 0 | pack_cards[*].costs.cost: C_K: 0 != 1, H_3: 0 != 3; pack_cards[*].costs.sell_cost: C_K: 0 != 1, H_3: 0 != 1; pack_cards[*].costs.extra_cost: H_3: 0 != 2 | K_A6_card_costs | t23 |
| 710005_b218_a640 | 23 | selecting_hand | 1 | UseConsumable 0 [2, 7] (c_world) [bl_pillar] | hand[*].base.suit_nominal_original: S_2: 0.004 != 0.002, S_T: 0.004 != 0.001; discard[*].debuff: D_Q: false != true, H_9: false != true | N_G50_suit_tiebreak, DB_G13_discard_debuff | no (42) |
| 710006_b200_a500 | 6 | shop | 1 | Reroll | shop_jokers[*].ability.to_do_poker_hand: j_todo_list: "High Card" != "Full House" | O_G182_todo_hand | t7 |
| 710008_b200_a640 | 24 | selecting_hand | 2 | SelectBlind [bl_pillar] | current_round.reroll_cost: 5 != 0; round_resets.temp_reroll_cost: null != 0 | RR_G53_d6_reroll_cost | no (31) |
| 710008_b218_a500 | 15 | selecting_hand | 1 | SellCard jokers 0 (j_scholar) [bl_pillar] | discard[*].debuff: C_A: false != true, D_3: false != true | DB_G13_discard_debuff | t16 |
| 710008_b218_a640 | 27 | blind_select | 2 | SkipBlind [bl_pillar] | round_resets.boss_rerolled: false != true | X_G41_boss_rerolled | no (36) |
| 710010_b218_a500 | 16 | shop | 1 | PickPackCard 0 [1, 6, 7] (c_star) | deck[*].base.suit_nominal_original: D_9: 0.001 != 0.003, D_2: 0.001 != 0.004 | N_G50_suit_tiebreak | no (26) |
| 710011_b200_a500 | 13 | selecting_hand | 1 | SellCard jokers 0 (j_scary_face) [bl_pillar] | discard[*].debuff: C_T: false != true, H_T: false != true | DB_G13_discard_debuff | t17 |
| 710011_b218_a500 | 52 | pack_opening | 2 | OpenBooster 1 | pack_cards[*].costs.cost: C_7: 0 != 1, H_9: 0 != 1; pack_cards[*].costs.sell_cost: C_7: 0 != 1, H_9: 0 != 1 | K_A6_card_costs | t59 |
| 710011_b218_a640 | 24 | pack_opening | 1 | OpenBooster 0 | pack_cards[*].costs.cost: D_T: 0 != 4, H_9: 0 != 1; pack_cards[*].costs.extra_cost: D_T: 0 != 3; pack_cards[*].costs.sell_cost: D_T: 0 != 2, H_9: 0 != 1 | K_A6_card_costs | t25 |
| 710013_b200_a640 | 9 | shop | 1 | CashOut | shop_jokers[*].ability.to_do_poker_hand: j_todo_list: "High Card" != "Full House" | O_G182_todo_hand | t17 |
| 710013_b218_a640 | 5 | shop | 1 | CashOut | shop_jokers[*].ability.to_do_poker_hand: j_todo_list: "High Card" != "Full House" | O_G182_todo_hand | t7 |
| 710014_b200_a640 | 13 | selecting_hand | 1 | PlayHand [1, 2, 3, 4] [bl_hook] | ORDER:discard: 13 | G57_hook_order | t19 |
| 710014_b218_a640 | 21 | pack_opening | 1 | OpenBooster 1 | pack_cards[*].costs.cost: D_7: 0 != 1, S_8: 0 != 1; pack_cards[*].costs.sell_cost: D_7: 0 != 1, S_8: 0 != 1 | K_A6_card_costs | t24 |
| 710015_b218_a500 | 17 | shop | 1 | PickPackCard 1 None (c_black_hole) | hands.Five of a Kind.visible: true != false; hands.Flush Five.visible: true != false; hands.Flush House.visible: true != false | SH_G35_secret_visible | no (52) |
| 710016_b218_a500 | 31 | pack_opening | 2 | OpenBooster 0 [bl_psychic] | pack_cards[*].costs.cost: C_J: 0 != 1, S_Q: 0 != 1; pack_cards[*].costs.sell_cost: C_J: 0 != 1, S_Q: 0 != 1 | K_A6_card_costs | t38 |
| 710017_b200_a640 | 7 | shop | 1 | PickPackCard 1 [1, 5] (c_star) | deck[*].base.suit_nominal_original: D_K: 0.001 != 0.004 | N_G50_suit_tiebreak | no (29) |
| 710018_b200_a500 | 34 | shop | 2 | PickPackCard 1 None (c_grim) [bl_window] | deck[*].base.suit: C_A: "Clubs" != "Diamonds", H_A: "Hearts" != "Clubs"; deck[*].base.suit_nominal: C_A: 0.02 != 0.01, H_A: 0.03 != 0.02; deck[*].front: C_A: "C_A" != "D_A", H_A: "H_A" != "C_A"; deck[*].base.suit_nominal_original: | G38_pack_routing+G60_grim_suit, N_G50_suit_tiebreak, G38_pack_routing | no (52) |
| 710018_b218_a500 | 13 | blind_select | 1 | SkipBlind | round_resets.boss_rerolled: false != true | X_G41_boss_rerolled | no (22) |
| 710018_b218_a640 | 24 | shop | 1 | PickPackCard 1 None (c_grim) | deck[*].base.suit: C_A: "Clubs" != "Diamonds", H_A: "Hearts" != "Clubs"; deck[*].base.suit_nominal: C_A: 0.02 != 0.01, H_A: 0.03 != 0.02; deck[*].front: C_A: "C_A" != "D_A", H_A: "H_A" != "C_A"; deck[*].base.suit_nominal_original: | G38_pack_routing+G60_grim_suit, N_G50_suit_tiebreak, G38_pack_routing | no (52) |
| 710020_b218_a500 | 18 | shop | 2 | CashOut [bl_psychic] | sim.shop_free: false != true | SF_G42_shop_free | no (41) |
| 710021_b200_a640 | 23 | selecting_hand | 1 | SellCard jokers 0 (j_greedy_joker) [bl_pillar] | discard[*].debuff: C_K: false != true, D_K: false != true | DB_G13_discard_debuff | t26 |
| 710024_b200_a500 | 10 | pack_opening | 1 | OpenBooster 1 | pack_cards[*].costs.cost: C_6: 0 != 1, D_5: 0 != 1; pack_cards[*].costs.sell_cost: C_6: 0 != 1, D_5: 0 != 1 | K_A6_card_costs | t15 |
| 710024_b218_a640 | 7 | pack_opening | 1 | OpenBooster 1 | pack_cards[*].costs.cost: C_6: 0 != 1, D_5: 0 != 1; pack_cards[*].costs.sell_cost: C_6: 0 != 1, D_5: 0 != 1 | K_A6_card_costs | t10 |
| 710025_b218_a500 | 11 | shop | 1 | CashOut | sim.shop_free: false != true | SF_G42_shop_free | t21 |
| 710025_b218_a640 | 16 | pack_opening | 1 | OpenBooster 0 | pack_cards[*].costs.cost: D_2: 0 != 1, D_6: 0 != 1; pack_cards[*].costs.sell_cost: D_2: 0 != 1, D_6: 0 != 1 | K_A6_card_costs | t19 |
| 710026_b200_a640 | 39 | pack_opening | 2 | OpenBooster 1 | pack_cards[*].costs.cost: S_8: 0 != 1, C_J: 0 != 1; pack_cards[*].costs.sell_cost: S_8: 0 != 1, C_J: 0 != 1 | K_A6_card_costs | t43 |
| 710028_b218_a640 | 23 | selecting_hand | 1 | PlayHand [0, 1, 3, 4] [bl_manacle] | jokers[*].ability.loyalty_remaining: j_loyalty_card: 5 != 4 | LY_G59_loyalty | t24 |
| 710029_b200_a500 | 16 | selecting_hand | 1 | PlayHand [3, 4, 5, 6, 7] [bl_hook] | ORDER:discard: 11 | G57_hook_order | no (21) |
| 710029_b200_a640 | 30 | round_eval | 2 | PlayHand [0, 1, 2, 4, 5] [bl_hook] | ORDER:deck: 52 | G57_hook_order | t31 |
| 710029_b218_a500 | 18 | selecting_hand | 1 | PlayHand [4, 5, 6, 7] [bl_hook] | ORDER:discard: 6 | G57_hook_order | no (24) |
| 710029_b218_a640 | 11 | selecting_hand | 1 | PlayHand [2, 3, 4] [bl_hook] | ORDER:discard: 17 | G57_hook_order | t14 |
| 710030_b200_a500 | 23 | selecting_hand | 1 | PlayHand [0, 1, 3, 4, 6] [bl_hook] | ORDER:discard: 7 | G57_hook_order | t29 |
| 710030_b218_a500 | 25 | selecting_hand | 1 | PlayHand [0] [bl_hook] | ORDER:discard: 13 | G57_hook_order | t29 |
| 710030_b218_a640 | 30 | round_eval | 2 | PlayHand [3, 4, 5] [bl_hook] | ORDER:deck: 52 | G57_hook_order | t31 |
