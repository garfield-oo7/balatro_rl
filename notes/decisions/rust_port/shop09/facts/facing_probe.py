import sys, json
sys.path.insert(0, sys.argv[1])
import step1_facts as S
from rust_score import game_to_dict
from collections import Counter
env = S.mk()
obs = S.advance_to_boss(env, 909002, "bl_house")
g = S.game(env)
hid = [i for i, c in enumerate(g.hand) if c.face_down]
base = S.parts(env)[1]; mask = env.action_masks()
one = [i for i, fa in enumerate(base._action_table) if int(fa.action_type) == 1 and mask[i] and len(fa.card_target) == 1 and fa.card_target[0] in hid]
env.step(one[0])
d = game_to_dict(S.game(env))
for a in ("hand", "deck", "discard"):
    print(a, dict(Counter(c["facing"] for c in d["areas"][a])))
# Fish after one play; Wheel with a face-down card; then Luchador sale
for key, seeds in (("bl_fish", range(909201, 909221)), ):
    for s in seeds:
        env = S.mk()
        obs = S.advance_to_boss(env, s, key, pre=lambda g: g._g.debug_add("j_luchador", None, None))
        if key == "bl_fish":
            obs, *_ = S.take(env, S.PLAY)
        g = S.game(env)
        n = sum(c.face_down for c in g.hand)
        if n == 0:
            continue
        jk = list(g.jokers); li = next(i for i, j in enumerate(jk) if "luchador" in j.key)
        b = S.parts(env)[1]
        idx = [i for i in S.legal(env, S.SELLJ) if b._action_table[i].entity_target == li]
        obs, *_ = env.step(idx[0])
        g = S.game(env)
        print(json.dumps({"boss": key, "seed": s, "face_down_before_sale": n, "after_sale": sum(c.face_down for c in g.hand), "key": g.blind.key, "disabled": g.blind.disabled}))
        break
