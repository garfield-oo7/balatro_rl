"""Stage 2 follow-up 1 (decision 11) and follow-up 3 (council r1: `obs_record` per case) COPY of stage1/obsdiff/obs_py.py: the same cases, `snap` from the Stage 2
converter (tests/parity/convert.py) with the walk's history (exporter.Tracker); copy_diff_f1.txt lists the changes.

Stage 1 Q2 obsdiff PROTOTYPE, Python side: a copy of stage0/vi/export_py.py (same states, same edits) that records
42404f6's base observation (encode_observation(gs) -> to_game_observation -> the frozen make_base_env's _build_obs)
instead of the action tables; game_over states are included (variant "walk").
Original docstring follows.
Stage 0 (vi) PROTOTYPE, Python side (py-42404f6 + frozen checkout's balatro_wrappers.make_base_env).

Part (b), transferred states: replays every walk tape /tmp/jru/wb/w<seed>.jsonl from reset(seed) with py_step (as
iii/passives_py.py does), checks conv(gs_t) against the stored snap, and for each state and each config
(budget 218/200 x slots 500/640) builds 42404f6's action table with the numpy generator seeded default_rng(K).
Synthetic edits on copies of walk states add: hands of 9/10/11/12 cards (Juggler, Troubadour, Turtle Bean),
Cerulean Bell with a forced card (8 and 10 cards), every Tarot/Spectral/Planet held in hand play, shop and blind
select, every Tarot/Spectral as a pack card in an Arcana (and relabelled Spectral) pack, Aura with an editioned card.
Writes gzip JSONL cases: {id, seed, t, variant, snap (only for edited states; walk states point at the tape),
mask, cti, cfg: {name: {K, table, rng_after}}}.
Usage: export_py.py OUT.jsonl.gz [SEED_LO SEED_HI]"""
import copy, dataclasses, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import s1conv as S1
import numpy as np
import canon
import balatro_wrappers as bw
from jackdaw.env.balatro_env import _action_mask_to_game
from jackdaw.env.action_space import get_consumable_target_info
from jackdaw.env.observation import encode_observation
from jackdaw.engine.game import step as py_step
from jackdaw.engine import actions as A
from jackdaw.engine.blind import Blind
from jackdaw.engine import card as card_module
from jackdaw.engine.card_factory import create_joker, create_consumable
from jackdaw.engine.data.prototypes import TAROTS, SPECTRALS, PLANETS

CFGS = [("b218_a500", True, 500), ("b218_a640", True, 640), ("b200_a500", False, 500), ("b200_a640", False, 640)]
out_path = sys.argv[1]
lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (700101, 700143)
env42 = bw.make_base_env()  # installs the full card table (Bell filter off); budgets/slots set per call below

def act(t):
    name, *vals = t; cls = getattr(A, name)
    kw = {f.name: (tuple(v) if isinstance(v, list) else v) for f, v in zip(dataclasses.fields(cls), vals)}
    return cls(**kw)

def ph(gs):
    p = gs.get("phase"); return p.value if hasattr(p, "value") else str(p)

HIST = [None]   # the walk's history at the current row (exporter.Tracker)


def snap_of(gs):
    return S1.snap(gs, HIST[0].copy())


def proto_of(gs):
    return S1.X.snap(gs, HIST[0], off=S1.CV.ALL_MAPPINGS)   # = the pinned prototype's output

def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]

def tables(gs, kbase):
    mask = env42._inner._action_mask(gs); gm = _action_mask_to_game(mask)
    res = {}
    for i, (name, full, slots) in enumerate(CFGS):
        bw.set_combo_budget(full); bw.set_action_space(slots)
        K = kbase * 4 + i
        env42._rng = np.random.default_rng(K)
        tab = env42._enumerate_actions(gm, {"raw_state": gs})
        res[name] = {"K": K, "table": [fa(a) for a in tab], "rng_after": str(env42._rng.bit_generator.state["state"]["state"])}
    m = {"type_mask": [bool(x) for x in gm.type_mask], "card_mask": [bool(x) for x in gm.card_mask],
         "entity_masks": {str(int(k)): [bool(x) for x in v] for k, v in gm.entity_masks.items()},
         "min": int(gm.min_card_select), "max": int(gm.max_card_select), "forced": gm.forced_card}
    cti = []
    for area in ("consumables", "pack_cards"):
        for j, c in enumerate(gs.get(area) or []):
            if getattr(c, "ability", {}).get("set") in ("Tarot", "Spectral", "Planet"):
                cti.append([area, j, c.center_key, list(get_consumable_target_info(c))])
    return res, m, cti

out = gzip.open(out_path, "wt"); nid = 0; drift = 0; counts = {}
def emit(seed, t, variant, gs, with_snap):
    global nid
    o = env42._build_obs(encode_observation(gs).to_game_observation())
    rec = {"id": nid, "seed": seed, "t": t, "variant": variant, "phase": ph(gs), "n_hand": len(gs.get("hand") or []),
           "obs": {k: v.tolist() for k, v in o.items()}, "dtype": {k: str(v.dtype) for k, v in o.items()},
           "shape": {k: list(v.shape) for k, v in o.items()}}
    if with_snap: rec["snap"] = snap_of(gs)
    rec["obs_record"] = S1.X.obs_record(gs)   # council r1: the layer's installed-state record (state fields only)
    out.write(json.dumps(rec) + "\n"); nid += 1
    counts[variant] = counts.get(variant, 0) + 1

def holding(raw, card):
    r = copy.deepcopy(raw); r["jokers"] = list(r["jokers"]) + [card]; card.add_to_deck(r); return r

def bigger_hand(gs, jokers, n_extra):
    r = gs
    for k in jokers: r = holding(r, create_joker(k))
    r = copy.deepcopy(r) if not jokers else r
    for _ in range(n_extra):
        if r["deck"]: r["hand"].append(r["deck"].pop())
    return r

def with_bell(gs, k):
    r = copy.deepcopy(gs); ante = r["round_resets"]["ante"]
    r["blind"] = Blind.create("bl_final_bell", ante)
    for c in r["hand"]: c.ability["forced_selection"] = None
    r["hand"][k % len(r["hand"])].ability["forced_selection"] = True
    return r

CONS = sorted(TAROTS) + sorted(SPECTRALS) + sorted(PLANETS)
TARGETED = sorted(TAROTS) + sorted(SPECTRALS)
done_sweep = {"selecting_hand": 0, "shop": 0, "blind_select": 0, "pack_opening": 0}

for seed in range(lo, hi + 1):
    assert not (100000 <= seed <= 100299 or 200000 <= seed <= 200029)
    path = f"/tmp/jru/wb/w{seed}.jsonl"
    if not os.path.exists(path): continue
    rows = [json.loads(l) for l in open(path)]
    card_module.reset_sort_id_counter()  # walk_py ran one seed per fresh process (counter 0)
    env = bw.BalatroGymnasiumEnv(adapter_factory=bw.DirectAdapter); env.reset(seed=seed); gs = env._inner._adapter._gs
    tracker = S1.X.Tracker(); tracker.observe(gs); HIST[0] = tracker.hist
    n_sh = 0
    for r in rows:
        t = r["t"]
        dl = [d for d in canon.diff(proto_of(gs), r["snap"], limit=100000) if not d.split(":")[0].endswith("sort_id")]
        if dl:  # absolute sort_id values differ (walk_py's helpers made cards); anything else is drift
            drift += 1; print("DRIFT", seed, t, dl[:3]) if drift < 4 else None
        if ph(gs) == "game_over":
            emit(seed, t, "walk", gs, False)
        else:
            emit(seed, t, "walk", gs, False)
            p = ph(gs)
            saved_sid = card_module._sort_id_counter  # synthetic cards must not move the live game's sort ids
            if p == "selecting_hand" and n_sh < 2:
                n_sh += 1
                emit(seed, t, "hand9_juggler", bigger_hand(gs, ["j_juggler"], 1), True)
                h10 = bigger_hand(gs, ["j_troubadour"], 2)
                emit(seed, t, "hand10_troubadour", h10, True)
                emit(seed, t, "hand11_juggler_troubadour", bigger_hand(gs, ["j_juggler", "j_troubadour"], 3), True)
                emit(seed, t, "hand12_jug_trou_turtle", bigger_hand(gs, ["j_juggler", "j_troubadour", "j_turtle_bean"], 4), True)
                h12 = bigger_hand(gs, ["j_juggler", "j_troubadour", "j_turtle_bean"], 4)
                h12["consumables"] = [create_consumable("c_star"), create_consumable("c_moon")]
                emit(seed, t, "hand12_star_moon", h12, True)  # 4 x 218 entries: past 640 slots
                h12a = bigger_hand(gs, ["j_juggler", "j_troubadour", "j_turtle_bean"], 4)
                h12a["consumables"] = [create_consumable("c_star"), create_consumable("c_aura")]
                emit(seed, t, "held:c_aura+c_star_hand12", h12a, True)
                emit(seed, t, "bell12_star_moon", with_bell(h12, t + 5), True)
                emit(seed, t, "bell8", with_bell(gs, t), True)
                emit(seed, t, "bell10", with_bell(h10, t + 3), True)
            if p in ("selecting_hand", "shop", "blind_select") and done_sweep[p] < 3 and r["action"] is not None:
                done_sweep[p] += 1
                for key in CONS:
                    g2 = copy.deepcopy(gs); g2["consumables"] = [create_consumable(key)]
                    emit(seed, t, f"held:{key}", g2, True)
                if p == "selecting_hand":
                    g2 = copy.deepcopy(gs); g2["consumables"] = [create_consumable("c_aura")]
                    g2["hand"][0].set_edition({"foil": True})
                    emit(seed, t, "held:c_aura+foil_first", g2, True)
                    g2 = bigger_hand(gs, ["j_troubadour"], 2); g2["consumables"] = [create_consumable("c_aura"), create_consumable("c_magician")]
                    emit(seed, t, "held:c_aura+c_magician_hand10", g2, True)
            if p == "pack_opening" and gs.get("hand") and done_sweep[p] < 3:
                done_sweep[p] += 1
                for kind in ("Arcana", "Spectral"):
                    for key in TARGETED:
                        g2 = copy.deepcopy(gs); g2["pack_cards"] = [create_consumable(key)]; g2["pack_type"] = kind
                        emit(seed, t, f"pack{kind}:{key}", g2, True)
            card_module._sort_id_counter = saved_sid
        if r["action"] is None: break
        gs = tracker.step(gs, act(r["action"])); tracker.observe(gs)
    print("seed", seed, "rows", len(rows), "cases so far", nid, flush=True)
out.close()
print("DONE cases", nid, "snap drift", drift, "counts", json.dumps(counts))
