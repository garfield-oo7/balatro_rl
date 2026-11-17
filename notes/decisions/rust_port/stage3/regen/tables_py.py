"""Stage 3 step 2: the game-independent 42404f6 answers the step-1 helpers are checked against (py-42404f6, one core).

Writes one JSON file with:
- `blind_chips`: `Blind.create(key, ante, scaling, ante_scaling).chips` for every blind key x ante 1-8 x scaling 1-3 x
  every ante_scaling a back or stake gives (1.0, 2.0 Plasma; 1.5 is not a vanilla value but is checked as a float
  case), plus each blind's `mult` and `boss` flag;
- `hand_types`: 42404f6's HandType order (`HandLevels._hands` insertion order, the order `most_played` scans) and
  `hand_features.HAND_TYPES` of the frozen checkout;
- `level_up`: for every hand type x start level 1-10, (level, chips, mult, visible) after `level_up(ht)` on a fresh
  HandLevels set to that level;
- `most_played`: 42404f6's answer on hand-built played-count tables (none played, ties, single winners);
- `tarots`: `sorted(TAROTS)`; `boosters`: `BOOSTERS[key].config` per key; `targets`: per Tarot / Spectral / Planet key,
  `get_consumable_target_info` of a fresh card and `deck_value.target_size`.
Usage: tables_py.py OUT.json"""
from __future__ import annotations

import itertools
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[4]
sys.path.insert(0, str(PORT / "tests" / "parity"))
import exporter as X  # noqa: E402,F401  (puts the frozen scripts on sys.path)

import deck_value  # noqa: E402
from hand_features import HAND_TYPES  # noqa: E402
from jackdaw.engine.blind import Blind  # noqa: E402
from jackdaw.engine.data.prototypes import BLINDS, BOOSTERS, PLANETS, SPECTRALS, TAROTS  # noqa: E402
from jackdaw.engine.hand_levels import HandLevels  # noqa: E402
from jackdaw.env.action_space import get_consumable_target_info  # noqa: E402


def fresh_levels():
    return HandLevels()


def main():
    out = {}
    rows = []
    for key in sorted(BLINDS):
        for ante, scaling, asc in itertools.product(range(1, 9), (1, 2, 3), (1.0, 1.5, 2.0)):
            b = Blind.create(key, ante, scaling=scaling, ante_scaling=asc)
            rows.append([key, ante, scaling, asc, b.chips])
    out["blind_chips"] = rows
    out["blind_meta"] = {k: {"mult": BLINDS[k].mult, "boss": BLINDS[k].boss is not None} for k in sorted(BLINDS)}
    hl = fresh_levels()
    out["hand_types"] = [str(ht.value) for ht in hl._hands]  # noqa: SLF001
    out["hand_features_HAND_TYPES"] = [str(getattr(ht, "value", ht)) for ht in HAND_TYPES]
    lv = []
    for ht in hl._hands:  # noqa: SLF001
        for start in range(1, 11):
            h = fresh_levels()
            st = h.get_state(ht)
            if start > 1:
                h.level_up(ht, start - 1)
            before = [st.level, st.chips, st.mult]
            h.level_up(ht)
            lv.append([str(ht.value), start, before, [st.level, st.chips, st.mult, bool(st.visible)]])
    out["level_up"] = lv
    mp = []
    names = out["hand_types"]
    cases = [{}, {"Pair": 1}, {"Pair": 2, "Flush": 2}, {"High Card": 3, "Pair": 3}, {"Two Pair": 1, "Straight": 1},
             {"Flush Five": 1, "High Card": 1}, {"Full House": 4, "Three of a Kind": 5}]
    cases += [{n: 1} for n in names] + [{a: 2, b: 2} for a, b in itertools.combinations(names, 2)]
    for case in cases:
        h = fresh_levels()
        for n, k in case.items():
            h.get_state(n).played = k
        mp.append([case, str(h.most_played().value)])
    out["most_played"] = mp
    out["tarots"] = deck_value.tarot_keys()
    out["boosters"] = {k: dict(BOOSTERS[k].config) for k in sorted(BOOSTERS)}
    tg = {}
    for k in sorted(set(TAROTS) | set(SPECTRALS) | set(PLANETS)):
        c = deck_value.make_tarot(k)
        tg[k] = {"info": list(get_consumable_target_info(c)), "target_size": list(deck_value.target_size(c))}
    out["targets"] = tg
    json.dump(out, open(sys.argv[1], "w"), indent=0, sort_keys=True)
    print("blind rows", len(rows), "level_up", len(lv), "most_played", len(mp), "targets", len(tg))


if __name__ == "__main__":
    main()
