| tape | t | kind | phase | ante | label | context (42404f6 before the action) | paths (42404f6 != Rust) |
|---|---:|---|---|---:|---|---|---|
| 710061_b218_a500 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Flush" != "Straight"'] |
| 710061_b218_a500 | 12 | onset | selecting_hand | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [3, 4, 5, 6, 7]] bl_big | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Flush" != "Straight"']; `$.game.dollars` ['3 != 7']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710061_b218_a640 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Flush" != "Straight"'] |
| 710061_b218_a640 | 14 | onset | round_eval | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [3, 4, 5, 6, 7]] bl_big | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Straight" != "Straight Flush"']; `$.game.dollars` ['0 != 4']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710062_b200_a640 | 49 | first | shop | 3 | G38_standard_pick | ['PickPackCard', 1, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710062_b200_a640 | 87 | onset | shop | 5 | G50_suit_tiebreak | ['PickPackCard', 0, [0, 2, 7]] bl_window Arcana c_sun | `$.areas.deck[*].base.suit_nominal_original` ['H_3: 0.003 != 0.002', 'H_9: 0.003 != 0.002'] |
| 710062_b218_a500 | 74 | first | selecting_hand | 4 | G30_death_copies_ability+G50_suit_tiebreak | ['UseConsumable', 0, [2, 3]] bl_big c_death | `$.areas.hand[*].ability.played_this_ante` ['S_8: <missing> != true']; `$.areas.hand[*].base.suit_nominal_original` ['S_8: 0.004 != 0.003'] |
| 710062_b218_a640 | 89 | first | shop | 5 | G50_suit_tiebreak | ['PickPackCard', 0, [0, 7]] bl_window Arcana c_sun | `$.areas.deck[*].base.suit_nominal_original` ['H_3: 0.003 != 0.002', 'H_A: 0.003 != 0.001'] |
| 710064_b200_a640 | 20 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 1, None] bl_club Standard c_base | `ORDER:deck` [53] |
| 710064_b200_a640 | 50 | onset | shop | 3 | G38_standard_pick | ['PickPackCard', 0, None] bl_big Standard m_lucky | `ORDER:deck` [54] |
| 710064_b218_a640 | 36 | first | shop | 3 | G38_standard_pick | ['PickPackCard', 0, None] bl_needle Standard m_lucky | `ORDER:deck` [53] |
| 710069_b200_a500 | 35 | first | selecting_hand | 2 | G50_suit_tiebreak | ['UseConsumable', 0, [0, 3]] bl_psychic c_death | `$.areas.hand[*].base.suit_nominal_original` ['C_6: 0.002 != 0.004'] |
| 710069_b200_a640 | 45 | first | shop | 3 | G38_bought_playing_card | ['BuyCard', 1] bl_small | `ORDER:deck` [53] |
| 710069_b218_a500 | 19 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 2, None] bl_hook Standard m_bonus | `ORDER:deck` [53] |
| 710070_b200_a500 | 48 | first | shop | 3 | G38_standard_pick | ['PickPackCard', 0, None] bl_small Standard m_stone | `ORDER:deck` [53] |
| 710070_b218_a640 | 27 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710071_b200_a500 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Three of a Kind" != "High Card"'] |
| 710071_b200_a500 | 20 | onset | selecting_hand | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [0, 1, 2, 3, 4]] bl_psychic | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Two Pair" != "Pair"']; `$.game.dollars` ['0 != 4']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710071_b200_a640 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Three of a Kind" != "High Card"'] |
| 710071_b200_a640 | 12 | onset | selecting_hand | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [1, 3, 6]] bl_big | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Three of a Kind" != "High Card"']; `$.game.dollars` ['3 != 7']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710071_b218_a500 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Three of a Kind" != "High Card"'] |
| 710071_b218_a500 | 20 | onset | selecting_hand | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [0, 1, 2, 3, 4]] bl_psychic | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Two Pair" != "Pair"']; `$.game.dollars` ['0 != 4']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710071_b218_a640 | 6 | first | shop | 1 | G182_todo_hand | ['CashOut'] bl_small | `$.areas.shop_jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Three of a Kind" != "High Card"'] |
| 710071_b218_a640 | 20 | onset | selecting_hand | 1 | G182_todo_hand+G182_todo_payout | ['PlayHand', [0, 1, 2, 3, 4]] bl_psychic | `$.areas.jokers[*].ability.to_do_poker_hand` ['j_todo_list: "Two Pair" != "Pair"']; `$.game.dollars` ['2 != 6']; `$.sim.last_score.dollars` ['0 != 4'] |
| 710073_b200_a500 | 13 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 2, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710073_b200_a640 | 12 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710074_b200_a500 | 20 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 1, None] bl_head Standard m_gold | `ORDER:deck` [53] |
| 710074_b200_a500 | 32 | onset | shop | 2 | G38_standard_pick | ['PickPackCard', 0, None] bl_big Standard m_wild | `ORDER:deck` [54] |
| 710074_b200_a500 | 47 | onset | shop | 3 | G38_standard_pick | ['PickPackCard', 2, None] bl_small Standard c_base | `ORDER:deck` [55] |
| 710074_b200_a500 | 77 | onset | selecting_hand | 4 | G13_discard_debuff+G13_redebuff_on_enhancement | ['UseConsumable', 0, [1, 4]] bl_pillar c_magician | `$.areas.discard[*].debuff` ['C_5: false != true', 'C_T: false != true']; `$.areas.hand[*].debuff` ['D_8: true != false', 'H_K: true != false'] |
| 710075_b218_a500 | 13 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 2, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710079_b200_a500 | 8 | first | shop | 1 | G38_standard_pick | ['PickPackCard', 1, None] bl_small Standard c_base | `ORDER:deck` [53] |
| 710083_b200_a640 | 25 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 1, [1, 2, 5]] bl_head Arcana c_sun | `$.areas.deck[*].base.suit_nominal_original` ['H_5: 0.003 != 0.002', 'H_J: 0.003 != 0.002'] |
| 710083_b218_a640 | 11 | first | selecting_hand | 1 | G50_suit_tiebreak | ['UseConsumable', 0, [0, 2, 3]] bl_big c_moon | `$.areas.hand[*].base.suit_nominal_original` ['C_A: 0.002 != 0.004', 'C_Q: 0.002 != 0.004'] |
| 710085_b218_a500 | 38 | first | selecting_hand | 2 | G50_suit_tiebreak | ['UseConsumable', 0, [1, 5, 7]] bl_house c_world | `$.areas.hand[*].base.suit_nominal_original` ['S_Q: 0.004 != 0.002', 'S_6: 0.004 != 0.001'] |
| 710085_b218_a640 | 40 | first | shop | 3 | G38_standard_pick | ['PickPackCard', 1, None] bl_house Standard c_base | `ORDER:deck` [53] |
| 710086_b200_a640 | 76 | first | shop | 4 | G38_standard_pick | ['PickPackCard', 0, None] bl_big Standard c_base | `ORDER:deck` [53] |
| 710086_b200_a640 | 99 | onset | shop | 5 | G38_standard_pick | ['PickPackCard', 2, None] bl_big Standard m_mult | `ORDER:deck` [54] |
| 710086_b218_a500 | 50 | first | shop | 3 | G50_suit_tiebreak | ['PickPackCard', 2, [0, 7]] bl_big Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_J: 0.004 != 0.001', 'S_3: 0.004 != 0.003'] |
| 710086_b218_a640 | 21 | first | shop | 2 | G38_standard_pick | ['PickPackCard', 1, None] bl_goad Standard c_base | `ORDER:deck` [53] |
| 710087_b200_a500 | 19 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 2, [2, 5, 6]] bl_goad Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_8: 0.004 != 0.002', 'S_5: 0.004 != 0.001'] |
| 710087_b200_a640 | 14 | first | shop | 1 | G50_suit_tiebreak | ['PickPackCard', 1, [4, 5, 7]] bl_big Arcana c_star | `$.areas.deck[*].base.suit_nominal_original` ['D_8: 0.001 != 0.002', 'D_3: 0.001 != 0.003'] |
| 710087_b218_a500 | 20 | first | shop | 2 | G50_suit_tiebreak | ['PickPackCard', 2, [1, 2, 5]] bl_goad Arcana c_world | `$.areas.deck[*].base.suit_nominal_original` ['S_8: 0.004 != 0.002', 'S_J: 0.004 != 0.001'] |
| 710087_b218_a640 | 37 | first | shop | 3 | G38_standard_pick | ['PickPackCard', 0, None] bl_needle Standard c_base | `ORDER:deck` [53] |
