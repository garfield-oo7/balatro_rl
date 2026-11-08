"""Part B (plan:413-415): 20 boards built independently on both engines, the converter's honesty check. Pure data,
importable in both venvs: the 42404f6 side (notes/decisions/rust_port/stage2/build/partb_py.py) builds each board by
injection and converts it; the Rust side (tests/test_rs_convert_partb.py) builds it with GameBuilder; the test compares
the two field by field.

Each spec: id, game seed (non-panel, Stage 2 block 751401+), the boss forced at blind select, then the blind is
selected (the engine deals the hand), then jokers [(key, edition)], playing cards added to the hand [(front, enhancement,
seal, edition)], and money. Editions are pinned on both sides ("none" = no edition) so no edition roll is involved.
Coverage: random jokers (Misprint, Bloodstone, Space, 8 Ball, Business Card, Reserved Parking, Lucky cards),
full-deck readers (Steel, Stone, Driver's License, Cloud 9, Blue Joker, Erosion), restriction bosses (Psychic, Eye,
Mouth) and debuff bosses (Club, Flint, Arm, Ox, Wall, Hook, Tooth), Matador on several, editioned jokers."""
from __future__ import annotations

SPECS = [
    {"id": "B01", "seed": 751401, "boss": "bl_hook", "jokers": [("j_misprint", None)], "cards": [], "money": 10},
    {"id": "B02", "seed": 751402, "boss": "bl_tooth", "jokers": [("j_matador", None), ("j_bloodstone", None)],
     "cards": [("H_A", "m_lucky", None, None)], "money": 25},
    {"id": "B03", "seed": 751403, "boss": "bl_psychic", "jokers": [("j_matador", None), ("j_space", None)],
     "cards": [], "money": 7},
    {"id": "B04", "seed": 751404, "boss": "bl_eye", "jokers": [("j_matador", "foil"), ("j_8_ball", None)],
     "cards": [("S_8", None, None, None)], "money": 4},
    {"id": "B05", "seed": 751405, "boss": "bl_mouth", "jokers": [("j_matador", None), ("j_business", "holo")],
     "cards": [("D_K", None, "Red", None)], "money": 12},
    {"id": "B06", "seed": 751406, "boss": "bl_club", "jokers": [("j_steel_joker", None), ("j_stone", None)],
     "cards": [("C_5", "m_steel", None, None), ("C_6", "m_stone", None, None)], "money": 3},
    {"id": "B07", "seed": 751407, "boss": "bl_flint", "jokers": [("j_drivers_license", None), ("j_cloud_9", None)],
     "cards": [("H_9", "m_bonus", None, None)], "money": 9},
    {"id": "B08", "seed": 751408, "boss": "bl_arm", "jokers": [("j_blue_joker", None), ("j_erosion", None)],
     "cards": [], "money": 15},
    {"id": "B09", "seed": 751409, "boss": "bl_ox", "jokers": [("j_matador", None), ("j_reserved_parking", None)],
     "cards": [("S_K", None, None, None)], "money": 20},
    {"id": "B10", "seed": 751410, "boss": "bl_wall", "jokers": [("j_misprint", "polychrome"), ("j_bloodstone", None),
                                                               ("j_space", None)], "cards": [], "money": 5},
    {"id": "B11", "seed": 751411, "boss": "bl_hook", "jokers": [("j_matador", None), ("j_lucky_cat", None)],
     "cards": [("H_2", "m_lucky", None, None), ("H_3", "m_lucky", "Red", None)], "money": 11},
    {"id": "B12", "seed": 751412, "boss": "bl_tooth", "jokers": [("j_bull", None), ("j_bootstraps", None)],
     "cards": [("D_A", None, "Gold", None)], "money": 30},
    {"id": "B13", "seed": 751413, "boss": "bl_psychic", "jokers": [("j_steel_joker", None), ("j_baron", None)],
     "cards": [("S_Q", "m_steel", None, None)], "money": 6},
    {"id": "B14", "seed": 751414, "boss": "bl_eye", "jokers": [("j_stone", "foil"), ("j_erosion", None)],
     "cards": [("H_7", "m_stone", None, None)], "money": 8},
    {"id": "B15", "seed": 751415, "boss": "bl_mouth", "jokers": [("j_drivers_license", None), ("j_blue_joker", None),
                                                                ("j_cloud_9", None)], "cards": [], "money": 2},
    {"id": "B16", "seed": 751416, "boss": "bl_club", "jokers": [("j_matador", None), ("j_misprint", None)],
     "cards": [("C_A", "m_glass", None, "foil")], "money": 14},
    {"id": "B17", "seed": 751417, "boss": "bl_flint", "jokers": [("j_8_ball", None), ("j_business", None),
                                                                ("j_reserved_parking", None)],
     "cards": [("H_J", None, None, None)], "money": 18},
    {"id": "B18", "seed": 751418, "boss": "bl_arm", "jokers": [("j_matador", "holo"), ("j_space", None)],
     "cards": [("D_4", "m_mult", "Blue", None)], "money": 21},
    {"id": "B19", "seed": 751419, "boss": "bl_ox", "jokers": [("j_bloodstone", None), ("j_steel_joker", None)],
     "cards": [("H_T", "m_lucky", None, "holo")], "money": 1},
    {"id": "B20", "seed": 751420, "boss": "bl_wall", "jokers": [("j_matador", None), ("j_stone", None),
                                                               ("j_drivers_license", None)],
     "cards": [("S_3", "m_stone", None, None), ("S_4", "m_steel", "Purple", None)], "money": 40},
]
