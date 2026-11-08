"""Check plan v2 claim: under The Psychic a one-card preview scores 0 on 0.2.3 (seed VERV2A)."""
from jackdaw.core import GameBuilder
g = GameBuilder(seed="VERV2A").boss("bl_psychic").select_blind().build()
print(g.blind.key if g.blind else None, "phase", g.phase)
try: print("one card", g.preview_play((0,)).total)
except Exception as e: print("one card raises", type(e).__name__, e)
print("five", g.preview_play((0,1,2,3,4)).total)
