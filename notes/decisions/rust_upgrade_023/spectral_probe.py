"""Probe (game seed SPECPROBE1, not panel/pilot): what 0.2.3 shows for an open Spectral pack and a held Spectral."""
import numpy as np
from jackdaw.core import GameBuilder
from jackdaw.engine.actions import PlayHand, CashOut
from jackdaw.env.observation import encode_observation
np.set_printoptions(linewidth=200)
b = GameBuilder(seed="SPECPROBE1").select_blind().chips(10**6).step(PlayHand(card_indices=(0,)), CashOut())
b = b.shop_item("p_spectral_normal_1").money(50)
g = b.build(); print("phase", g.phase, "boosters", [c.key for c in g.shop_boosters])
op = [a for a in g.legal_actions() if type(a).__name__ == "OpenBooster"]
g.step(op[-1]); print("phase", g.phase, "pack", [(c.key, c.face_down) for c in g.pack_cards], "hand", [c.front for c in g.hand])
o = encode_observation(g); print("pack_card rows:"); print(np.round(o.pack_cards, 3))
print("legal", [a for a in g.legal_actions()][:12])
h = GameBuilder(seed="SPECPROBE1").select_blind().consumable("c_talisman").consumable("c_aura").build()
o = encode_observation(h); print("held rows", [c.key for c in h.consumables]); print(np.round(o.consumables, 3))
