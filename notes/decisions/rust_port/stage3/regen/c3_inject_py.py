"""Stage 3 step 2.4: C3 shop visits with Fortune Teller, Steel Joker and Stone Joker held (O1-O3), 42404f6 side.

The natural C3 walks (790xxx) never valued a Tarot with Fortune Teller held, nor The Chariot or The Tower with Steel
Joker or Stone Joker held. This runs `shop_visits_py.py`'s recorder unchanged (same hooks, same record format, arm C3,
greedy driver) on seeds 794201+ with one edit to the game: at the round_eval state of the first CashOut, the three
jokers are appended to `jokers` (cost set, joker slots raised by the overflow), so every later C3 valuation (Arcana
estimates, Tarot picks) runs with them held. The edit is made before the state is exported, so both engines see it.
Usage: c3_inject_py.py FIRST_SEED N_GAMES OUT        (seeds 794201-794299; output tag C3_inject)"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shop_visits_py as sv  # noqa: E402  (installs the recorder's hooks)

from jackdaw.engine.card_factory import create_joker  # noqa: E402

sv.SEED_BLOCK = (794201, 794299)
INJECT = ("j_fortune_teller", "j_steel_joker", "j_stone")
_record = sv.ss.ShopController.record_action          # the recorder's hook (writes the cashout record)
_done: set = set()


def record(self, raw, phase, fa, rule=""):
    if int(fa.action_type) == 4 and self.episode_seed not in _done:
        _done.add(self.episode_seed)
        for k in INJECT:
            c = create_joker(k)
            c.set_cost()
            raw["jokers"].append(c)
        over = len(raw["jokers"]) - int(raw.get("joker_slots", 5))
        if over > 0:
            raw["joker_slots"] = int(raw.get("joker_slots", 5)) + over
    return _record(self, raw, phase, fa, rule)


sv.ss.ShopController.record_action = record

if __name__ == "__main__":
    first, n, out = sys.argv[1], sys.argv[2], sys.argv[3]
    sys.argv = [sys.argv[0], "C3", first, n, out, "--tag", "C3_inject"]
    sv.main()
