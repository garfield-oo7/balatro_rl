| tape | t | kind | phase | ante | label | context (42404f6 before the action) | paths (42404f6 != Rust) |
|---|---:|---|---|---:|---|---|---|
| 710001_b218_a640 | 23 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 0, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710002_b200_a500 | 19 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_pillar Standard c_base | `ORDER:deck` [53] |
| 710002_b200_a640 | 18 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_pillar Standard c_base | `ORDER:deck` [53] |
| 710002_b218_a640 | 17 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 2, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710003_b218_a500 | 8 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 1, [3, 5, 7]] bl_small Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_4: 0.004 != 0.002', 'S_5: 0.004 != 0.002'] |
| 710004_b218_a500 | 31 | first | shop | 2 | G38_pack_routing | ['PickPackCard', 0, [6]] bl_psychic Spectral c_cryptid | `ORDER:deck` [54] |
| 710005_b200_a640 | 24 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 2, [6]] bl_pillar Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_4: 0.004 != 0.003'] |
| 710005_b218_a500 | 20 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 2, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710005_b218_a640 | 23 | first | selecting_hand | 1 | G13_discard_debuff+G50_suit_tiebreak | ['UseConsumable', 0, [2, 7]] bl_pillar c_world | `$.areas.hand[*].base.suit_nominal_original` ['S_2: 0.004 != 0.002', 'S_T: 0.004 != 0.001']; `$.areas.discard[*].debuff` ['D_Q: false != true', 'H_9: false != true'] |
| 710006_b200_a500 | 6 | first | shop | 1 | G182_todo_hand | ['Reroll'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "High Card" != "Full House"'] |
| 710008_b218_a500 | 15 | first | selecting_hand | 1 | G13_discard_debuff | ['SellCard', 'jokers', 0] bl_pillar j_scholar | `$.areas.discard[*].debuff` ['C_A: false != true', 'D_3: false != true'] |
| 710008_b218_a640 | 27 | first | blind_select | 2 | G41_boss_rerolled | ['SkipBlind'] bl_pillar | `$.round_resets.boss_rerolled` ['false != true'] |
| 710010_b218_a500 | 16 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 0, [1, 6, 7]] bl_big Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_9: 0.001 != 0.003', 'D_2: 0.001 != 0.004'] |
| 710011_b200_a500 | 13 | first | selecting_hand | 1 | G13_discard_debuff | ['SellCard', 'jokers', 0] bl_pillar j_scary_face | `$.areas.discard[*].debuff` ['C_T: false != true', 'H_T: false != true'] |
| 710011_b218_a500 | 54 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710013_b200_a640 | 9 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "High Card" != "Full House"'] |
| 710013_b218_a640 | 5 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "High Card" != "Full House"'] |
| 710014_b200_a640 | 13 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [1, 2, 3, 4]] bl_hook | `ORDER:discard` [13] |
| 710014_b218_a640 | 22 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710014_b218_a640 | 32 | onset | shop | 2 | G182_todo_hand+G38_standard_pick | ['PickPackCard', 1, None] bl_hook Standard m_glass | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Four of a Kind" != "Three of a Kind"']; `ORDER:deck` [54] |
| 710015_b218_a500 | 17 | first | shop | 1 | G35_secret_visible | ['PickPackCard', 1, None] bl_big Celestial c_black_hole | `$.hands.Five of a Kind.visible` ['true != false']; `$.hands.Flush Five.visible` ['true != false']; `$.hands.Flush House.visible` ['true != false'] |
| 710016_b218_a500 | 32 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 2, None] bl_psychic Standard m_mult | `ORDER:deck` [53] |
| 710017_b200_a640 | 7 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 1, [1, 5]] bl_small Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_K: 0.001 != 0.004'] |
| 710018_b200_a500 | 34 | first | shop | 2 | G60_grim_suit+G50_suit_tiebreak+G38_pack_routing | ['PickPackCard', 1, None] bl_window Spectral c_grim | `$.areas.deck[*].base.suit` ['C_A: "Clubs" != "Diamonds"', 'H_A: "Hearts" != "Clubs"']; `$.areas.deck[*].base.suit_nominal` ['C_A: 0.02 != 0.01', 'H_A: 0.03 != 0.02']; `$.areas.deck[*].base.suit_nominal_original` ['C_A: 0.002 != 0.001', 'H_A: 0.003 != 0.002'] |
| 710018_b218_a500 | 13 | first | blind_select | 1 | G41_boss_rerolled | ['SkipBlind'] bl_small | `$.round_resets.boss_rerolled` ['false != true'] |
| 710018_b218_a640 | 24 | first | shop | 1 | G60_grim_suit+G50_suit_tiebreak+G38_pack_routing | ['PickPackCard', 1, None] bl_big Spectral c_grim | `$.areas.deck[*].base.suit` ['C_A: "Clubs" != "Diamonds"', 'H_A: "Hearts" != "Clubs"']; `$.areas.deck[*].base.suit_nominal` ['C_A: 0.02 != 0.01', 'H_A: 0.03 != 0.02']; `$.areas.deck[*].base.suit_nominal_original` ['C_A: 0.002 != 0.001', 'H_A: 0.003 != 0.002'] |
| 710020_b218_a500 | 18 | first | shop | 2 | G42_shop_free | ['CashOut'] bl_psychic | `$.sim.shop_free` ['false != true'] |
| 710020_b218_a500 | 21 | onset | shop | 2 | G42_shop_free+G50_suit_tiebreak | ['PickPackCard', 1, [1, 5]] bl_psychic Arcana c_moon | `$.areas.deck[*].base.suit_nominal_original` ['C_9: 0.002 != 0.004']; `$.sim.shop_free` ['false != true'] |
| 710021_b200_a640 | 23 | first | selecting_hand | 1 | G13_discard_debuff | ['SellCard', 'jokers', 0] bl_pillar j_greedy_joker | `$.areas.discard[*].debuff` ['C_K: false != true', 'D_K: false != true'] |
| 710021_b200_a640 | 46 | onset | shop | 2 | G38_standard_pick | ['PickPackCard', 3, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710024_b200_a500 | 11 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 3, None] bl_big Standard m_gold | `ORDER:deck` [53] |
| 710024_b200_a500 | 22 | onset | shop | 2 | G38_standard_pick | ['PickPackCard', 2, None] bl_window Standard c_base | `ORDER:deck` [54] |
| 710024_b218_a640 | 8 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710025_b218_a500 | 11 | first | shop | 1 | G42_shop_free | ['CashOut'] bl_big | `$.sim.shop_free` ['false != true'] |
| 710025_b218_a640 | 17 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710026_b200_a640 | 41 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710028_b218_a640 | 23 | first | selecting_hand | 1 | G59_loyalty | ['PlayHand', [0, 1, 3, 4]] bl_manacle | `$.areas.jokers[*].ability.loyalty_remaining` ['j_loyalty_card: 5 != 4'] |
| 710029_b200_a500 | 16 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [3, 4, 5, 6, 7]] bl_hook | `ORDER:discard` [11] |
| 710029_b200_a640 | 30 | first | round_eval | 2 | G57_hook_order | ['PlayHand', [0, 1, 2, 4, 5]] bl_hook | `ORDER:deck` [52] |
| 710029_b200_a640 | 35 | onset | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 0, [1, 2, 4]] bl_hook Arcana c_moon | `$.areas.deck[*].base.suit_nominal_original` ['C_5: 0.002 != 0.003', 'C_J: 0.002 != 0.003'] |
| 710029_b218_a500 | 18 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [4, 5, 6, 7]] bl_hook | `ORDER:discard` [6] |
| 710029_b218_a640 | 11 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [2, 3, 4]] bl_hook | `ORDER:discard` [17] |
| 710029_b218_a640 | 18 | onset | blind_select | 2 | G50_suit_tiebreak | ['PickPackCard', 0, [1, 2]] bl_hook Arcana c_moon | `$.areas.deck[*].base.suit_nominal_original` ['C_J: 0.002 != 0.003'] |
| 710030_b200_a500 | 23 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 1, 3, 4, 6]] bl_hook | `ORDER:discard` [7] |
| 710030_b218_a500 | 25 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0]] bl_hook | `ORDER:discard` [13] |
| 710030_b218_a640 | 30 | first | round_eval | 2 | G57_hook_order | ['PlayHand', [3, 4, 5]] bl_hook | `ORDER:deck` [52] |
| 710031_b218_a500 | 26 | first | pack_opening | 2 | G38_standard_pick | ['PickPackCard', 3, None] bl_goad Standard c_base | `ORDER:deck` [53] |
| 710032_b200_a640 | 30 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0]] bl_hook | `ORDER:discard` [22] |
| 710032_b218_a500 | 21 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [2, 3]] bl_hook | `ORDER:discard` [4] |
| 710032_b218_a640 | 19 | first | round_eval | 2 | G57_hook_order | ['PlayHand', [1, 2, 3, 4, 6]] bl_hook | `ORDER:deck` [52] |
| 710033_b200_a500 | 17 | first | shop | 2 | G182_todo_hand | ['CashOut'] bl_goad | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Straight Flush" != "Four of a Kind"'] |
| 710033_b218_a500 | 19 | first | shop | 2 | G182_todo_hand | ['CashOut'] bl_goad | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Straight Flush" != "Four of a Kind"'] |
| 710033_b218_a640 | 11 | first | shop | 2 | G182_todo_hand | ['CashOut'] bl_goad | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Straight Flush" != "Four of a Kind"'] |
| 710034_b200_a500 | 21 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 3, None] bl_psychic Standard m_gold | `ORDER:deck` [53] |
| 710035_b218_a500 | 21 | first | round_eval | 2 | G57_hook_order | ['PlayHand', [1, 2, 3, 4, 5]] bl_hook | `ORDER:deck` [52] |
| 710035_b218_a500 | 44 | onset | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 0, [3]] bl_big Arcana c_moon | `$.areas.deck[*].base.suit_nominal_original` ['C_8: 0.002 != 0.004'] |
| 710035_b218_a640 | 14 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [2, 3]] bl_hook | `ORDER:discard` [8] |
| 710035_b218_a640 | 34 | onset | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 2, [0, 2, 3]] bl_small Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_6: 0.004 != 0.001', 'S_9: 0.004 != 0.001'] |
| 710037_b200_a640 | 7 | first | pack_opening | 1 | G182_todo_hand | ['OpenBooster', 0] bl_small | `$.areas.pack_cards[*].ability.to_do_poker_hand` ['j_todo_list: "Pair" != "Flush"'] |
| 710037_b218_a500 | 11 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710039_b200_a500 | 12 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [1, 2, 4, 5, 6]] bl_hook | `ORDER:discard` [15] |
| 710039_b200_a500 | 27 | onset | pack_opening | 2 | G38_standard_pick | ['PickPackCard', 3, None] bl_hook Standard m_bonus | `ORDER:deck` [53] |
| 710039_b200_a640 | 23 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 1, 2]] bl_hook | `ORDER:discard` [10] |
| 710039_b218_a500 | 22 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [1, 2, 3]] bl_hook | `ORDER:discard` [5] |
| 710039_b218_a640 | 17 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710039_b218_a640 | 20 | onset | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 1, 3, 4, 6]] bl_hook | `ORDER:discard` [7] |
| 710041_b200_a640 | 21 | first | selecting_hand | 1 | G55_marble_stone_shuffled_in | ['SelectBlind'] bl_big | `MOVE:hand->deck` ['D_9', 'D_J']; `MOVE:deck->hand` ['D_A', 'D_K'] |
| 710041_b218_a640 | 22 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 0, [2, 3, 4]] bl_big Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_T: 0.001 != 0.002', 'D_6: 0.001 != 0.004'] |
| 710042_b200_a500 | 11 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard m_bonus | `ORDER:deck` [53] |
| 710042_b200_a500 | 47 | onset | selecting_hand | 2 | G57_hook_order | ['PlayHand', [1, 2, 3, 4]] bl_hook | `ORDER:discard` [15] |
| 710043_b200_a500 | 1 | first | blind_select | 1 | G41_boss_rerolled | ['SkipBlind'] | `$.round_resets.boss_rerolled` ['false != true'] |
| 710043_b200_a500 | 30 | onset | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_window Standard c_base | `ORDER:deck` [53] |
| 710043_b200_a640 | 16 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Four of a Kind" != "Three of a Kind"'] |
| 710043_b218_a500 | 20 | first | selecting_hand | 1 | G50_suit_tiebreak | ['UseConsumable', 1, [0, 3, 4]] bl_big c_world | `$.areas.hand[*].base.suit_nominal_original` ['S_5: 0.004 != 0.002', 'S_8: 0.004 != 0.002'] |
| 710044_b218_a500 | 27 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 0, [0, 3]] bl_manacle Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_6: 0.001 != 0.003'] |
| 710044_b218_a640 | 43 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 0, [4, 5]] bl_small Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_4: 0.001 != 0.003', 'D_5: 0.001 != 0.004'] |
| 710047_b200_a640 | 27 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710047_b200_a640 | 67 | onset | shop | 3 | G50_suit_tiebreak | ['PickPackCard', 0, [2, 5]] bl_big Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_5: 0.001 != 0.004'] |
| 710047_b218_a500 | 1 | first | blind_select | 1 | G41_boss_rerolled | ['SkipBlind'] | `$.round_resets.boss_rerolled` ['false != true'] |
| 710047_b218_a500 | 6 | onset | selecting_hand | 1 | G41_boss_rerolled+G57_hook_order | ['PlayHand', [0]] bl_hook | `ORDER:discard` [13]; `$.round_resets.boss_rerolled` ['false != true'] |
| 710049_b200_a500 | 21 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 4, 5, 6, 7]] bl_hook | `ORDER:discard` [13] |
| 710049_b218_a640 | 24 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 3, 4, 5, 7]] bl_hook | `ORDER:discard` [16] |
| 710050_b200_a500 | 16 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Full House" != "Two Pair"'] |
| 710050_b200_a640 | 19 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Full House" != "Two Pair"'] |
| 710050_b218_a500 | 19 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Full House" != "Two Pair"'] |
| 710050_b218_a640 | 20 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_big | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Full House" != "Two Pair"'] |
| 710051_b200_a500 | 20 | first | selecting_hand | 1 | G37_hand_grows_draws | ['SellCard', 'jokers', 1] bl_hook j_merry_andy | `MOVE:deck->hand` ['D_7'] |
| 710051_b218_a500 | 29 | first | selecting_hand | 1 | G37_hand_grows_draws | ['SellCard', 'jokers', 0] bl_hook j_merry_andy | `MOVE:deck->hand` ['C_K'] |
| 710051_b218_a640 | 27 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [2, 3, 4, 5, 6]] bl_hook | `ORDER:discard` [12] |
| 710053_b218_a500 | 1 | first | blind_select | 1 | G41_boss_rerolled | ['SkipBlind'] | `$.round_resets.boss_rerolled` ['false != true'] |
| 710053_b218_a500 | 22 | onset | shop | 2 | G38_standard_pick | ['PickPackCard', 1, None] bl_manacle Standard c_base | `ORDER:deck` [53] |
| 710053_b218_a640 | 26 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_window Standard c_base | `ORDER:deck` [53] |
| 710056_b200_a500 | 99 | first | game_over | 4 | G265_lost_round_events | ['PlayHand', [0, 3, 4, 7]] bl_big | `$.game.hand_size` ['11 != 12'] |
| 710056_b218_a500 | 9 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 2, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710058_b200_a500 | 24 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 1, 4, 5]] bl_hook | `ORDER:discard` [6] |
| 710058_b200_a640 | 13 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 0, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710058_b218_a500 | 26 | first | selecting_hand | 1 | G57_hook_order | ['PlayHand', [0, 1, 3, 4]] bl_hook | `ORDER:discard` [14] |
| 710059_b200_a640 | 8 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 1, [3, 4, 5]] bl_small Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_9: 0.001 != 0.002', 'D_T: 0.001 != 0.003'] |
| 710060_b200_a500 | 18 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
