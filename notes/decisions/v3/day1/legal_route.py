"""Reach 'Arcana pack, hand 0 of 7, no jokers, no consumables, nothing legal' by legal moves only, from a dealt pack."""
import json, sys
sys.path[:0] = ["tests", "scripts"]
import test_v3_actions as T
from test_v3_stuck_pack import CappedPair
USE, PICK, SELL_J, SKIP_BLIND = 11, 14, 9, 3
p = CappedPair(T.DEAL + 1, cap=30)
def show(tag):
    s = p.snap(); a = s["areas"]
    legal = sorted({p.table()[i][0] for i in range(len(p.table())) if p.mask()[i]})
    print(f"{tag:38s} phase {p.phase:13s} hand {len(a['hand'])} deck {len(a['deck'])} discard {len(a['discard'])} "
          f"hand_size {s.get('hand_size', s.get('game',{}).get('hand_size'))} jokers {[c['center'] for c in a['jokers']]} "
          f"cons {[c['center'] for c in a['consumables']]} $ {s.get('dollars', s.get('game',{}).get('dollars'))} legal types {legal}")
    return s
s = p.snap()
s["round_resets"]["blind_tags"]["Small"] = "tag_charm"
p.inject(s)
s = T.add(p.snap(), ["j_joker", "c_ectoplasm", "c_immolate"]); p.inject(s)          # setup: held items (bought earlier in a real game)
show("start (blind select, held items)")
ecto = [i for i, e in enumerate(p.table()) if e[0] == USE and p.mask()[i] and p.snap()["areas"]["consumables"][e[1]]["center"] == "c_ectoplasm"]
p.step(ecto[0]); show("used Ectoplasm")
p.step_type(SKIP_BLIND); s = show("skipped Small (Charm: Mega Arcana)")
print("  pack:", s["pack"], [c["center"] for c in s["areas"]["pack_cards"]])
s = T.put(s, "pack_cards", ["c_hanged_man", "c_death", "c_star", "c_strength", "c_aura"]); p.inject(s)   # contents set
show("pack contents set")
hm = [i for i, e in enumerate(p.table()) if e[0] == PICK and p.mask()[i] and e[1] == 0 and e[2] and len(e[2]) == 2]
p.step(hm[0]); show("picked Hanged Man on 2 cards")
imm = [i for i, e in enumerate(p.table()) if e[0] == USE and p.mask()[i]]
p.step(imm[0]); s = show("used Immolate (held)")
print("  pack:", s["pack"], [c["center"] for c in s["areas"]["pack_cards"]], "table", p.table())
