"""Check council r1 claims: exact bounds by board edit; Rust NOPEEK seeding. Seeds VERR1A (not panel/pilot)."""
import copy
from jackdaw.core import GameBuilder
g = GameBuilder(seed="VERR1A").select_blind().joker("j_bloodstone").joker("j_misprint").build()
print([c.front for c in g.hand])
d0 = g.to_dict()
def board(edit):
    d = copy.deepcopy(d0); edit(d); b = g.clone(); b.replace_state(d); return b
def hi(d):
    d["game"]["probabilities_normal"] = 1e9
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_misprint": j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]
def lo(d):
    d["game"]["probabilities_normal"] = 1e-9
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_misprint": j["ability"]["extra"]["max"] = j["ability"]["extra"]["min"]
hearts = tuple(i for i, c in enumerate(g.hand) if c.suit == "Hearts")[:5] or (0,)
live = [g.preview_play(hearts).total for _ in range(1)]
print("combo", hearts, "low", board(lo).preview_play(hearts).total, "high", board(hi).preview_play(hearts).total, "live", live)
