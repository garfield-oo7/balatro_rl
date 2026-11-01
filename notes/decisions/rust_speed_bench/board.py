"""The shared benchmark board (JOB 2, notes/decisions/rust_speed_measurement.md): Red Deck, stake 1, the first blind of a
run, five jokers (upstream perf.rs's set: none rolls the RNG), and the same 8-card hand in both engines."""
JOKERS = ["j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker"]
RNG_JOKER = "j_bloodstone"          # a second board: one joker that rolls the RNG on every Heart (bounds path)
HAND = ["H_A", "H_K", "H_Q", "H_J", "H_9", "S_2", "D_5", "C_7"]   # fronts: suit letter, rank letter
COMBOS = {"flush5": (0, 1, 2, 3, 4), "pair2": (0, 5), "high1": (0,)}
STRUCTURAL = [(0,), (0, 1, 2, 3, 4)]   # structural_combos(HAND) on the Python side (bench_py prints it); shop C scores only these
