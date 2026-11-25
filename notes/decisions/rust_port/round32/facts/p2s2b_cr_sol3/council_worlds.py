"""Synthetic fixture definitions from the Sol and Opus round 3 A9 council probes."""

import test_round32_p2_stage2b as sf

def sol(ea):
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 114), "A8-Boss", 1, sf.draws(0, 3))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(3, 0))
    c = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": ea, "upper": ea}
    return w, c
def straddle():
    d = sf.draws(0, 2); d[-1] = None
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 114), "A8-Boss", 1, d)
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(0, 1))
    c = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": 0.9, "upper": 0.9}
    return w, c
def direction():
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 107), "A8-Boss", 1, sf.draws(0, 3), sf.draws(0, 1))
    w.add("K1", "loss", 1, range(107, 114), "A8-Boss", 1, sf.draws(0, 3), sf.draws(0, 0))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(0, 0), sf.draws(4, 0))
    c = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": 0.9, "upper": 0.9}
    return w, c
def sol_dir(ea=0.93):
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 112), "A8-Boss", 1, sf.draws(0, 1), sf.draws(0, 1))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 2, sf.draws(1, 0), sf.draws(4, 0))
    c = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": ea, "upper": ea}
    return w, c
def sol_straddle(ea=47 / 75):
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 114), "A8-Boss", 1, sf.draws(0, 3))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4))
    w.add("K1", "loss", 1, range(300, 311), "A8-Small", 1, sf.draws(0, 0))
    w.add("K1", "loss", 1, range(311, 312), "A8-Small", 3, [None] * 4)
    c = w.add("K1", "clear", 1, range(400, 410), "A8-Small", 1, sf.draws(4, 4))
    w.emax_all["K1"] = {"lower": ea, "upper": ea}
    return w, c
def sol_fourth(ea=47 / 75, k1_small=(9, 9, 8)):
    """Sol r2: original probe losses and ceiling for K1; K1's Boss clears in the winner reserve; K1 Small clears
    9/9/8 (unit weight) across copies 1-3, both arms clearing 2 of 4; K2 8 Small clears weight 2 (all clear) and 100
    unit-weight Small losses (none clear); clear cap 20; refuse the first K2 Small clear."""
    w = sf.World()
    w.add("K1", "loss", 1, range(100, 114), "A8-Boss", 1, sf.draws(0, 3))
    w.add("K1", "clear", 1, range(200, 210), "A8-Boss", 1, sf.draws(4, 4), winner=True)
    w.add("K1", "loss", 1, range(300, 312), "A8-Small", 1, sf.draws(3, 0))
    base = 400
    for cp, n in zip((1, 2, 3), k1_small):
        w.add("K1", "clear", cp, range(base, base + n), "A8-Small", 1, sf.draws(2, 2)); base += 100
    c = w.add("K2", "clear", 1, range(5000, 5008), "A8-Small", 2, sf.draws(4, 4))
    w.add("K2", "loss", 1, range(6000, 6100), "A8-Small", 1, sf.draws(0, 0))
    w.emax_all["K1"] = {"lower": ea, "upper": ea}
    w.allocate(600, 20)
    return w, c

WORLDS = [("Sol probe (emax_all 47/75)", lambda: sol(47 / 75)), ("positive control (emax_all 0.9)", lambda: sol(0.9)),
          ("Opus straddle", straddle), ("Opus direction", direction), ("Sol direction (0.93)", sol_dir),
          ("Sol straddle (47/75)", sol_straddle), ("Sol fourth (47/75)", sol_fourth),
          ("fourth, positive control (emax_all 0.9)", lambda: sol_fourth(0.9))]


def sol_fourth_original():
    w = sf.World()
    boss, small = ('A8-Boss', 'A8-Small')
    w.add('K1', 'loss', 1, range(100, 114), boss, 1, sf.draws(0, 3))
    w.add('K1', 'clear', 1, range(200, 210), boss, 1, sf.draws(4, 4), winner=True)
    w.add('K1', 'loss', 1, range(300, 312), small, 1, sf.draws(3, 0))
    for copy, count in [(1, 9), (2, 9), (3, 8)]:
        w.add('K1', 'clear', copy, range(400, 400 + count), small, 1, sf.draws(2, 2))
    clears = w.add('K2', 'clear', 1, range(500, 508), small, 2, sf.draws(4, 4))
    w.add('K2', 'loss', 1, range(600, 700), small, 1, sf.draws(0, 0))
    w.emax_all['K1'] = {'lower': 47 / 75, 'upper': 47 / 75}
    w.allocate(clear_cap=20)
    return (w, clears)
