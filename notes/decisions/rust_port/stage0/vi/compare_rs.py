"""Stage 0 (vi) PROTOTYPE, Rust side (py-rust023): transferred-state tables, entry for entry.

For every case export_py.py wrote: Game.from_dict(conv(S)) (walk states from the tape's stored snap, edited states
from the case's own snap), then for each config the prototype CompatGymEnv's table with default_rng(K), compared
with 42404f6's table entry for entry (type, entity, card target, order), the generator state after the call, the
action mask (MaskablePPO's vector), the mask parts the copy reads (card_mask, forced_card, min/max select, the
non-idle type and entity masks), and consumable_target_info against 42404f6's get_consumable_target_info.
Usage: compare_rs.py CASES.jsonl.gz OUT.json"""
import collections, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); S0 = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(S0, "upstream_0ca1802")]
import numpy as np
import canon
import compat_env as ce
import jackdaw.env.gymnasium_wrapper as _jw
from jackdaw.core import Game

CFGS = {"b218_a500": (True, 500), "b218_a640": (True, 640), "b200_a500": (False, 500), "b200_a640": (False, 640)}
env = ce.make_base_env()
walk_cache = {}

def walk_snap(seed, t):
    if seed not in walk_cache:
        walk_cache.clear()
        walk_cache[seed] = {json.loads(l)["t"]: json.loads(l)["snap"] for l in open(f"/tmp/jru/wb/w{seed}.jsonl")}
    return walk_cache[seed][t]

def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]

def group(variant):
    if variant.startswith("held:c_aura") or variant.endswith(":c_aura"): return "aura:" + variant
    if variant.startswith("held:"): return "held_consumable"
    if variant.startswith("pack"): return variant.split(":")[0]
    return variant

def aura_expected(py_tab, game):
    """42404f6's table with each untargeted Aura entry replaced by one entry per editionless hand card."""
    out = []
    for e in py_tab:
        t, ent, card = e
        if t in (11, 14) and card is None:
            cards = game.consumables if t == 11 else game.pack_cards
            if ent < len(cards) and cards[ent].key == "c_aura":
                out.extend([[t, ent, [i]] for i, c in enumerate(game.hand) if c.edition is None]); continue
        out.append(e)
    return out

stats = collections.defaultdict(lambda: collections.Counter())
diffs = []; load_fail = []; cti_stats = collections.Counter(); cti_diffs = []; mask_diffs = collections.Counter(); mask_ex = {}
for line in gzip.open(sys.argv[1], "rt"):
    c = json.loads(line)
    snap = c["snap"] if "snap" in c else walk_snap(c["seed"], c["t"])
    key = (c["phase"], group(c["variant"]))
    try:
        g = Game.from_dict(canon.from_json_compatible(snap))
    except Exception as e:
        load_fail.append([c["id"], c["variant"], str(e)[:200]]); stats[key]["load_fail"] += 1; continue
    # consumable_target_info, every consumable 42404f6 listed
    for area, j, k, pyinfo in c["cti"]:
        rs = list(g._g.consumable_target_info(area, j))
        cti_stats["compared"] += 1
        if rs != pyinfo:
            cti_stats["differ"] += 1; cti_diffs.append([area, k, pyinfo, rs])
    first_mask = None
    for name, (full, slots) in CFGS.items():
        py = c["cfg"][name]
        ce.set_combo_budget(full); ce.set_action_space(slots)
        rng = np.random.default_rng(py["K"])
        tab, gm = ce.table_for_game(env, g, rng)
        rs_tab = [fa(a) for a in tab]
        st = stats[key]; st[f"states:{name}"] += 1; st[f"entries:{name}"] += len(py["table"])
        env._action_table = tab
        rs_mask = env.action_masks(); py_mask = np.zeros(slots, dtype=bool); py_mask[:len(py["table"])] = True
        rng_eq = str(rng.bit_generator.state["state"]["state"]) == py["rng_after"]
        if rs_tab == py["table"] and rng_eq and np.array_equal(rs_mask, py_mask):
            st[f"equal:{name}"] += 1
        else:
            st[f"differ:{name}"] += 1
            first = next((i for i, (a, b) in enumerate(zip(rs_tab, py["table"])) if a != b), min(len(rs_tab), len(py["table"])))
            only_py = collections.Counter(e[0] for e in py["table"] if e not in rs_tab)
            only_rs = collections.Counter(e[0] for e in rs_tab if e not in py["table"])
            aura = key[1].startswith("aura")
            aura_ok = aura and rs_tab == aura_expected(py["table"], g)
            aura_off_equal = None
            if aura:  # the same table with edit (c) switched off must be 42404f6's, entry for entry and generator state
                ce.AURA_EXPAND = False
                rng2 = np.random.default_rng(py["K"]); tab2, _ = ce.table_for_game(env, g, rng2)
                ce.AURA_EXPAND = True
                aura_off_equal = [fa(a) for a in tab2] == py["table"] and str(rng2.bit_generator.state["state"]["state"]) == py["rng_after"]
            diffs.append({"id": c["id"], "seed": c["seed"], "t": c["t"], "variant": c["variant"], "phase": c["phase"],
                          "cfg": name, "len_py": len(py["table"]), "len_rs": len(rs_tab), "first_index": first,
                          "py_at": py["table"][first] if first < len(py["table"]) else None,
                          "rs_at": rs_tab[first] if first < len(rs_tab) else None,
                          "only_py_types": dict(only_py), "only_rs_types": dict(only_rs), "rng_equal": rng_eq,
                          "aura_expansion_exact": aura_ok, "aura_off_equal": aura_off_equal})
        if first_mask is None:
            first_mask = gm
    # mask parts the copy reads (the same for every config)
    pm = c["mask"]; gm = first_mask
    checks = {"card_mask": [bool(x) for x in gm.card_mask] == pm["card_mask"], "forced": gm.forced_card == pm["forced"],
              "min_max": (int(gm.min_card_select), int(gm.max_card_select)) == (pm["min"], pm["max"]),
              "type_mask_0_14": [bool(x) for x in gm.type_mask[:15]] == pm["type_mask"][:15],
              "entity_masks_non_idle": {str(int(k)): [bool(x) for x in v] for k, v in gm.entity_masks.items() if int(k) < 15}
                                        == {k: v for k, v in pm["entity_masks"].items() if int(k) < 15},
              "type_mask_15_20": [bool(x) for x in gm.type_mask[15:21]] == pm["type_mask"][15:21],
              "types_21_22_set": bool(gm.type_mask[21] or gm.type_mask[22])}
    for k, ok in checks.items():
        bad = ok if k == "types_21_22_set" else not ok
        if bad:
            mask_diffs[(c["phase"], group(c["variant"]), k)] += 1
            mask_ex.setdefault((c["phase"], group(c["variant"]), k), [c["id"], c["seed"], c["t"], c["variant"]])

res = {"stats": {f"{k[0]}|{k[1]}": dict(v) for k, v in sorted(stats.items())}, "load_fail": load_fail,
       "cti": dict(cti_stats), "cti_diffs": cti_diffs, "table_diffs": diffs,
       "mask_part_diffs": {"|".join(k): v for k, v in mask_diffs.items()},
       "mask_part_examples": {"|".join(k): v for k, v in mask_ex.items()},
       "idle_rust_vs_42404f6": {f"{k[0]}|{k[1]}": v for k, v in ce.IDLE_DISAGREE.items()}}
json.dump(res, open(sys.argv[2], "w"), indent=1)
tot = collections.Counter()
for k, v in stats.items():
    for kk, vv in v.items(): tot[kk.split(":")[0]] += vv
print("TOTAL", dict(tot)); print("load_fail", len(load_fail), "cti", dict(cti_stats), "table diffs", len(diffs))
print("mask part diffs", dict(mask_diffs)); print("idle disagree", dict(ce.IDLE_DISAGREE))
for d in diffs[:10]: print(" ", d)
