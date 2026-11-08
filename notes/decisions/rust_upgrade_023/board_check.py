"""Check of the advisor's empty-hand board route (game seed CHKBOARD1, not panel/pilot)."""
import time
from jackdaw.core import GameBuilder
g = GameBuilder(seed="CHKBOARD1").select_blind().joker("j_joker").joker("j_greedy_joker").build()
print("dealt", [c.front for c in g.hand]); real = g.preview_play((0, 1, 2, 3, 4)).total
d = g.to_dict(); fronts = [c["front"] for c in d["areas"]["hand"]]; d["areas"]["hand"] = []
b = g.clone(); b.replace_state(d); print("board hand", len(b.hand))
def per_hand():
    h = b.clone()
    for f in fronts: h.debug_add(f)
    return h.preview_play((0, 1, 2, 3, 4)).total
h = b.clone(); [h.debug_add(f) for f in fronts]; print("refilled", [c.front for c in h.hand], "real", real, "refilled score", per_hand())
for _ in range(200): per_hand()
t = time.perf_counter(); [per_hand() for _ in range(2000)]; print("per hand us", round((time.perf_counter() - t) / 2000 * 1e6, 1))
