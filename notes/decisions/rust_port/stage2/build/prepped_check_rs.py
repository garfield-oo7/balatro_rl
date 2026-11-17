"""A3 check, Rust side (py-rust023): native prepped at the Fish / Crimson Heart deal, and the converted fish_prepped_at_deal / ch_stencil_swashbuckler stepped by PlayHand((0,)) after the blind is raised as fixtures_py.Fx.play does. Pair: prepped_check_py.py."""
import sys, gzip, json
sys.path.insert(0,'/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/stage0/upstream_0ca1802'); import canon
from jackdaw.core import GameBuilder, Game
from jackdaw.engine.actions import PlayHand
fx = {r["id"]: r for r in (json.loads(l) for l in gzip.open('/tmp/jru/stage2_testdata/fixtures/fixtures.jsonl.gz','rt'))}
g = GameBuilder("b_red", 1, "751999").boss("bl_fish").select_blind().build(); print("native fish prepped", g.to_dict()["blind"]["prepped"])
b = GameBuilder("b_red", 1, "751998").ante(8); print("ante after debug_set", b._game.to_dict()["round_resets"]["ante"])
g = b.boss("bl_final_heart").select_blind().build(); d = g.to_dict(); print("native heart prepped", d["blind"]["prepped"], d["blind"]["key"], [ (j["center"], j["debuff"]) for j in d["areas"]["jokers"]])
for fid in ("fish_prepped_at_deal", "ch_stencil_swashbuckler", "fd_fish_after_play", "ch_after_play_prepped"):
    print(fid, "converted prepped", fx[fid]["snap"]["blind"]["prepped"])
# behavioural: Fish after a play on the transferred state
s = canon.from_json_compatible(fx["fish_prepped_at_deal"]["snap"]); s["blind"]["chips"] = 10**6
g = Game.from_dict(s); g.step(PlayHand(card_indices=(0,)))
d = g.to_dict(); print("rust fish after play: facedown", sum(c["facing"] == "back" for c in d["areas"]["hand"]), "prepped", d["blind"]["prepped"], d["phase"])
print("42404f6 fd_fish_after_play facedown", sum(c["facing"] == "back" for c in fx["fd_fish_after_play"]["snap"]["areas"]["hand"]))
# the same with prepped flipped True (Rust's own value at the deal?)
s["blind"]["prepped"] = True; g = Game.from_dict(s); g.step(PlayHand(card_indices=(0,))); d = g.to_dict()
print("rust fish after play, prepped True: facedown", sum(c["facing"] == "back" for c in d["areas"]["hand"]))
# Crimson Heart after a play on the transferred state: which joker debuffed
s = canon.from_json_compatible(fx["ch_stencil_swashbuckler"]["snap"]); s["blind"]["chips"] = 10**6
g = Game.from_dict(s); g.step(PlayHand(card_indices=(0,))); d = g.to_dict()
print("rust heart after play debuffed", [j["center"] for j in d["areas"]["jokers"] if j["debuff"]], "prepped", d["blind"]["prepped"])
for fid in ("fish_prepped_at_deal", "ch_stencil_swashbuckler"):
    s = canon.from_json_compatible(fx[fid]["snap"]); s["blind"]["chips"] = max(s["blind"]["chips"], 10**6)
    g = Game.from_dict(s); g.step(PlayHand(card_indices=(0,))); d = g.to_dict()
    print(fid, "rust after play: facedown", [c["front"] for c in d["areas"]["hand"] if c["facing"] == "back"], "debuffed", [j["center"] for j in d["areas"]["jokers"] if j["debuff"]], "prepped", d["blind"]["prepped"])
