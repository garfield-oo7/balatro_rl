"""Stage 1 step 7 (change 3): the classified divergences of the T tapes, read by tests/test_rs_p1_replay.py under
JRU_P1_STRICT=1. No tests here.

ALLOWLIST: tape stem -> the tape's events in order: its first game-state divergence and every later onset (an ungated
step after a gated one). Each event: t, sig (the class signature test_rs_support.classify_diff computes: class names,
ORDER:/MOVE: keys, other paths), label (the class from notes/decisions/rust_port/stage1/classify/report.md, or a
class documented in stage1/build/notes_7.md with its Rust, 42404f6 and Lua lines and a reproducer) and src ("report":
the classify report checked this event by hand; "notes_7": checked in step 7's finish).
OBS_ALLOW: tape stem -> {t: {class, cols}}: observation columns that differ on a gated step for a named reason the
state comparison cannot see (G12-obs).
"""
# Labels (class: evidence). In stage1/classify/report.md "Classes": G38_standard_pick (repro G38_pick),
# G38_pack_routing (+G60_grim_suit; G38p_cryptid, G38p_G60_grim), G50_suit_tiebreak (N_world; "(downstream position)" =
# the same cards in another hand position after an earlier G50), G57_hook_order (W_hook), G182_todo_hand (O_todo),
# G13_discard_debuff (DB_sell), G41_boss_rerolled (X_bosstag), G42_shop_free (SF_coupon), G59_loyalty (LY_loyalty),
# G35_secret_visible (SH_blackhole), G55_marble_stone_shuffled_in (G55_marble), G37_hand_grows_draws (G37_sell_andy),
# G265_lost_round_events (G265_lost_bean). Documented in stage1/build/notes_7.md (step 7 finish, tapes3; reproducers in
# build/repro_7.py): G38_bought_playing_card (G38, a shop playing card to the deck bottom; G38_bought),
# G182_todo_payout (the $4 paid for Rust's To Do List hand; G182_payout_downstream), G30_death_copies_ability (G30,
# G30_death_ability), G50 via Death (G50_death), G13_redebuff_on_enhancement (G13, G13_magician_pillar).
ALLOWLIST: dict[str, list[dict]] = {
    'p1_710001_b218_a640': [
        {"t": 23, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710002_b200_a500': [
        {"t": 19, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710002_b200_a640': [
        {"t": 18, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710002_b218_a640': [
        {"t": 17, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710003_b218_a500': [
        {"t": 8, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710004_b218_a500': [
        {"t": 31, "sig": ["ORDER:deck"], "label": 'G38_pack_routing', "src": 'report'},
    ],
    'p1_710005_b200_a640': [
        {"t": 24, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710005_b218_a500': [
        {"t": 20, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710005_b218_a640': [
        {"t": 23, "sig": ["G13_discard_debuff", "G50_suit_tiebreak"], "label": 'G13_discard_debuff+G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710006_b200_a500': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710008_b218_a500': [
        {"t": 15, "sig": ["G13_discard_debuff"], "label": 'G13_discard_debuff', "src": 'report'},
    ],
    'p1_710008_b218_a640': [
        {"t": 27, "sig": ["G41_boss_rerolled"], "label": 'G41_boss_rerolled', "src": 'report'},
    ],
    'p1_710010_b218_a500': [
        {"t": 16, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710011_b200_a500': [
        {"t": 13, "sig": ["G13_discard_debuff"], "label": 'G13_discard_debuff', "src": 'report'},
    ],
    'p1_710011_b218_a500': [
        {"t": 54, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710013_b200_a640': [
        {"t": 9, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710013_b218_a640': [
        {"t": 5, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710014_b200_a640': [
        {"t": 13, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710014_b218_a640': [
        {"t": 22, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 32, "sig": ["G182_todo_hand", "ORDER:deck"], "label": 'G182_todo_hand+G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710015_b218_a500': [
        {"t": 17, "sig": ["G35_secret_visible"], "label": 'G35_secret_visible', "src": 'report'},
    ],
    'p1_710016_b218_a500': [
        {"t": 32, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710017_b200_a640': [
        {"t": 7, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710018_b200_a500': [
        {"t": 34, "sig": ["$.areas.deck[*].base.suit", "$.areas.deck[*].base.suit_nominal", "$.areas.deck[*].front", "G50_suit_tiebreak", "ORDER:deck"], "label": 'G60_grim_suit+G50_suit_tiebreak+G38_pack_routing', "src": 'report'},
    ],
    'p1_710018_b218_a500': [
        {"t": 13, "sig": ["G41_boss_rerolled"], "label": 'G41_boss_rerolled', "src": 'report'},
    ],
    'p1_710018_b218_a640': [
        {"t": 24, "sig": ["$.areas.deck[*].base.suit", "$.areas.deck[*].base.suit_nominal", "$.areas.deck[*].front", "G50_suit_tiebreak", "ORDER:deck"], "label": 'G60_grim_suit+G50_suit_tiebreak+G38_pack_routing', "src": 'report'},
    ],
    'p1_710020_b218_a500': [
        {"t": 18, "sig": ["G42_shop_free"], "label": 'G42_shop_free', "src": 'report'},
        {"t": 21, "sig": ["G42_shop_free", "G50_suit_tiebreak"], "label": 'G42_shop_free+G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710021_b200_a640': [
        {"t": 23, "sig": ["G13_discard_debuff"], "label": 'G13_discard_debuff', "src": 'report'},
        {"t": 46, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710024_b200_a500': [
        {"t": 11, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 22, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710024_b218_a640': [
        {"t": 8, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710025_b218_a500': [
        {"t": 11, "sig": ["G42_shop_free"], "label": 'G42_shop_free', "src": 'report'},
    ],
    'p1_710025_b218_a640': [
        {"t": 17, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710026_b200_a640': [
        {"t": 41, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710028_b218_a640': [
        {"t": 23, "sig": ["G59_loyalty"], "label": 'G59_loyalty', "src": 'report'},
    ],
    'p1_710029_b200_a500': [
        {"t": 16, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710029_b200_a640': [
        {"t": 30, "sig": ["ORDER:deck"], "label": 'G57_hook_order', "src": 'report'},
        {"t": 35, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710029_b218_a500': [
        {"t": 18, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710029_b218_a640': [
        {"t": 11, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
        {"t": 18, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710030_b200_a500': [
        {"t": 23, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710030_b218_a500': [
        {"t": 25, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710030_b218_a640': [
        {"t": 30, "sig": ["ORDER:deck"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710031_b218_a500': [
        {"t": 26, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710032_b200_a640': [
        {"t": 30, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710032_b218_a500': [
        {"t": 21, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710032_b218_a640': [
        {"t": 19, "sig": ["ORDER:deck"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710033_b200_a500': [
        {"t": 17, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710033_b218_a500': [
        {"t": 19, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710033_b218_a640': [
        {"t": 11, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710034_b200_a500': [
        {"t": 21, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710035_b218_a500': [
        {"t": 21, "sig": ["ORDER:deck"], "label": 'G57_hook_order', "src": 'report'},
        {"t": 44, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710035_b218_a640': [
        {"t": 14, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
        {"t": 34, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710037_b200_a640': [
        {"t": 7, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710037_b218_a500': [
        {"t": 11, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710039_b200_a500': [
        {"t": 12, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
        {"t": 27, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710039_b200_a640': [
        {"t": 23, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710039_b218_a500': [
        {"t": 22, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710039_b218_a640': [
        {"t": 17, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 20, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'notes_7'},
    ],
    'p1_710041_b200_a640': [
        {"t": 21, "sig": ["MOVE:deck->hand", "MOVE:hand->deck"], "label": 'G55_marble_stone_shuffled_in', "src": 'report'},
    ],
    'p1_710041_b218_a640': [
        {"t": 22, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710042_b200_a500': [
        {"t": 11, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 47, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'notes_7'},
    ],
    'p1_710043_b200_a500': [
        {"t": 1, "sig": ["G41_boss_rerolled"], "label": 'G41_boss_rerolled', "src": 'report'},
        {"t": 30, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710043_b200_a640': [
        {"t": 16, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710043_b218_a500': [
        {"t": 20, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710044_b218_a500': [
        {"t": 27, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710044_b218_a640': [
        {"t": 43, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710047_b200_a640': [
        {"t": 27, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 67, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710047_b218_a500': [
        {"t": 1, "sig": ["G41_boss_rerolled"], "label": 'G41_boss_rerolled', "src": 'report'},
        {"t": 6, "sig": ["G41_boss_rerolled", "ORDER:discard"], "label": 'G41_boss_rerolled+G57_hook_order', "src": 'notes_7'},
    ],
    'p1_710049_b200_a500': [
        {"t": 21, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710049_b218_a640': [
        {"t": 24, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710050_b200_a500': [
        {"t": 16, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710050_b200_a640': [
        {"t": 19, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710050_b218_a500': [
        {"t": 19, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710050_b218_a640': [
        {"t": 20, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'report'},
    ],
    'p1_710051_b200_a500': [
        {"t": 20, "sig": ["MOVE:deck->hand"], "label": 'G37_hand_grows_draws', "src": 'report'},
    ],
    'p1_710051_b218_a500': [
        {"t": 29, "sig": ["MOVE:deck->hand"], "label": 'G37_hand_grows_draws', "src": 'report'},
    ],
    'p1_710051_b218_a640': [
        {"t": 27, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710053_b218_a500': [
        {"t": 1, "sig": ["G41_boss_rerolled"], "label": 'G41_boss_rerolled', "src": 'report'},
        {"t": 22, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710053_b218_a640': [
        {"t": 26, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710056_b200_a500': [
        {"t": 99, "sig": ["G265_lost_round_events"], "label": 'G265_lost_round_events', "src": 'report'},
    ],
    'p1_710056_b218_a500': [
        {"t": 9, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710058_b200_a500': [
        {"t": 24, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710058_b200_a640': [
        {"t": 13, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710058_b218_a500': [
        {"t": 26, "sig": ["ORDER:discard"], "label": 'G57_hook_order', "src": 'report'},
    ],
    'p1_710059_b200_a640': [
        {"t": 8, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'report'},
    ],
    'p1_710060_b200_a500': [
        {"t": 18, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710061_b218_a500': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 12, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710061_b218_a640': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 14, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710062_b200_a640': [
        {"t": 49, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 87, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710062_b218_a500': [
        {"t": 74, "sig": ["$.areas.hand[*].ability.played_this_ante", "G50_suit_tiebreak"], "label": 'G30_death_copies_ability+G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710062_b218_a640': [
        {"t": 89, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710064_b200_a640': [
        {"t": 20, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 50, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710064_b218_a640': [
        {"t": 36, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710069_b200_a500': [
        {"t": 35, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710069_b200_a640': [
        {"t": 45, "sig": ["ORDER:deck"], "label": 'G38_bought_playing_card', "src": 'notes_7'},
    ],
    'p1_710069_b218_a500': [
        {"t": 19, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710070_b200_a500': [
        {"t": 48, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710070_b218_a640': [
        {"t": 27, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710071_b200_a500': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 20, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710071_b200_a640': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 12, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710071_b218_a500': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 20, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710071_b218_a640': [
        {"t": 6, "sig": ["G182_todo_hand"], "label": 'G182_todo_hand', "src": 'notes_7'},
        {"t": 20, "sig": ["$.game.dollars", "$.sim.last_score.dollars", "G182_todo_hand"], "label": 'G182_todo_hand+G182_todo_payout', "src": 'notes_7'},
    ],
    'p1_710073_b200_a500': [
        {"t": 13, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710073_b200_a640': [
        {"t": 12, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710074_b200_a500': [
        {"t": 20, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 32, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 47, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 77, "sig": ["$.areas.hand[*].debuff", "G13_discard_debuff"], "label": 'G13_discard_debuff+G13_redebuff_on_enhancement', "src": 'notes_7'},
    ],
    'p1_710075_b218_a500': [
        {"t": 13, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710079_b200_a500': [
        {"t": 8, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710083_b200_a640': [
        {"t": 25, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710083_b218_a640': [
        {"t": 11, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710085_b218_a500': [
        {"t": 38, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710085_b218_a640': [
        {"t": 40, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710086_b200_a640': [
        {"t": 76, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
        {"t": 99, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710086_b218_a500': [
        {"t": 50, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710086_b218_a640': [
        {"t": 21, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
    'p1_710087_b200_a500': [
        {"t": 19, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710087_b200_a640': [
        {"t": 14, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710087_b218_a500': [
        {"t": 20, "sig": ["G50_suit_tiebreak"], "label": 'G50_suit_tiebreak', "src": 'notes_7'},
    ],
    'p1_710087_b218_a640': [
        {"t": 37, "sig": ["ORDER:deck"], "label": 'G38_standard_pick', "src": 'notes_7'},
    ],
}
OBS_ALLOW: dict[str, dict[int, dict]] = {
    # G12 rule part, observation only (coordinator decision, 9 Nov; report "G12-obs"): Luchador sold at blind select
    # after a beaten boss; 42404f6 disables its stale boss (game.py:179 + 1382), Rust emptied it (blind.rs:543-545).
    "p1_710035_b218_a640": {22: {"class": "G12_obs_luchador", "cols": [123]}},
}
