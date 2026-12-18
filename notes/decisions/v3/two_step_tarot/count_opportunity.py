"""Count the Tarot targeting opportunity in A2's recorded V3_DEV games (3 copies x 1,000 deals).

    python3 notes/decisions/v3/two_step_tarot/count_opportunity.py \
        ~/personal_projects/balatro_rl/jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json

Read-only; no engine, no model. The record holds the agent's shop and pack actions (`events`), its in-hand
consumable uses (`hand_events`) and per-game mechanics (`mech` in ckpt/*.jsonl). It holds no shop offers
(`offer_log` False), so offers are estimated from booster weights, never counted. Consumables used or sold at
blind select or round end are in neither stream (`events` keeps shop and pack_opening, `hand_events` keeps
selecting_hand), so 26 Tarot uses and 4 sales that `mech` counts are missing here; no targeting use is legal there.

Targeting consumables (need hand cards picked): the centers with `max_highlighted` in jackdaw's
`jackdaw-data/src/generated.rs`, plus Aura (`legal.rs` `selection_size`). A targeting use is only legal in
SelectingHand, TarotPack, SpectralPack or PlanetPack (`consumables.rs` `can_use_consumeable_with`), so a shop
Buy and Use is never one.
"""
import collections as C
import glob
import json
import os
import sys

TARGETING_TAROT = {"c_magician", "c_empress", "c_heirophant", "c_lovers", "c_chariot", "c_justice", "c_strength",
                   "c_hanged_man", "c_death", "c_devil", "c_tower", "c_star", "c_moon", "c_sun", "c_world"}
TARGETING_SPECTRAL = {"c_talisman", "c_deja_vu", "c_trance", "c_medium", "c_cryptid", "c_aura"}
TARGETING = TARGETING_TAROT | TARGETING_SPECTRAL


def pack_kind(key):
    return key.split("_")[1]                      # p_arcana_jumbo_1 -> arcana


def pack_size(key):
    return key.split("_")[2]                      # normal / jumbo / mega


def family(e):
    """What kind of pack a pick comes from. Black Hole (Spectral) also turns up in Celestial packs."""
    if e["set"] == "Planet" or e["key"] == "c_black_hole":
        return "Planet"
    return "Standard" if e["set"] in ("Default", "Enhanced") else e["set"]


def tag_pack_ended(p, e):
    """Skip-tag packs follow each other with no shop event between them (Small and Big Blind both skipped, or a
    Double tag copying a pack tag), so the event stream does not mark where one ends. One ends at a SkipPack, at
    its second pick (every pack tag gives a Mega pack, choose 2, except Ethereal: a Spectral pack, choose 1), or
    when the next pick comes from another kind of pack."""
    if p["skip"] or len(p["picks"]) >= 2:
        return True
    if p["fams"] == {"Spectral"} and p["picks"]:
        return True
    return e["action"] == "PickPackCard" and bool(p["fams"]) and family(e) not in p["fams"]


def main(path):
    d = json.load(open(path))
    out = C.defaultdict(C.Counter)                 # section -> counter
    per_kind = C.defaultdict(C.Counter)            # tarot key -> {picked, used_hand, used_pack, sold, bought}
    copies = {}
    for res in d["results"]:
        name = res["agent"]
        rows = res["rows"]
        games = len(rows)
        cc = C.Counter(games=games, wins=sum(r["won"] for r in rows), visits=sum(r["shop_visits"] for r in rows))
        by_seed = C.defaultdict(list)
        for e in res["events"]:
            by_seed[e["seed"]].append(e)
        for seed, evs in by_seed.items():
            open_pack = None
            for e in evs:
                ph, act, key, st = e["phase"], e["action"], e["key"], e["set"]
                if ph == "shop" and act == "OpenBooster":
                    if open_pack is not None:
                        close(open_pack, out, per_kind, cc)
                    open_pack = {"key": key, "picks": [], "skip": 0, "use_held": [], "ante": e["ante"], "sets": set(), "fams": set()}
                    out["open"][pack_kind(key)] += 1
                    continue
                if ph == "pack_opening":
                    if open_pack is not None and open_pack["key"].startswith("p_tag") and tag_pack_ended(open_pack, e):
                        close(open_pack, out, per_kind, cc)
                        open_pack = None
                    if open_pack is None:              # a pack from a tag: no OpenBooster before it
                        open_pack = {"key": "p_tag_unknown_0", "picks": [], "skip": 0, "use_held": [], "ante": e["ante"],
                                     "sets": set(), "fams": set()}
                        out["open"]["from_skip_tag"] += 1
                    if act == "PickPackCard":
                        open_pack["picks"].append(key)
                        open_pack["sets"].add(st)
                        open_pack["fams"].add(family(e))
                    elif act == "SkipPack":
                        open_pack["skip"] += 1
                    elif act == "UseConsumable":
                        open_pack["use_held"].append(key)
                        per_kind[key]["used_in_pack"] += 1
                    elif act == "SellConsumable":
                        per_kind[key]["sold"] += 1
                    continue
                if open_pack is not None:          # back in the shop: close the pack
                    close(open_pack, out, per_kind, cc)
                    open_pack = None
                if act == "BuyCard" and st in ("Tarot", "Spectral"):
                    per_kind[key]["bought"] += 1
                    cc["bought_targeting" if key in TARGETING else "bought_other_tarot"] += 1
                elif act == "SellConsumable":
                    per_kind[key]["sold"] += 1
                    cc["sold_targeting"] += key in TARGETING
                elif act == "UseConsumable" and key in TARGETING:
                    cc["shop_targeting_use_IMPOSSIBLE"] += 1
            if open_pack is not None:
                close(open_pack, out, per_kind, cc)
        for e in res["hand_events"]:
            if e["action"] == "UseConsumable":
                per_kind[e["key"]]["used_in_hand"] += 1
                if e["key"] in TARGETING:
                    cc["hand_targeting_use"] += 1
                    out["hand_use_ante"][e["ante"]] += 1
                else:
                    cc["hand_other_use"] += 1
        for e in res["events"]:
            if e["phase"] == "pack_opening" and e["action"] == "SellConsumable" and e["key"] in TARGETING:
                cc["sold_targeting"] += 1
        copies[name] = cc
    # Buy and Use by set, from the per-game mechanics rows
    ckdir = os.path.join(os.path.dirname(path), "ckpt")
    bu = C.Counter()
    for f in glob.glob(os.path.join(ckdir, "*.jsonl")):
        for line in open(f):
            o = json.loads(line)
            for m in o.get("mech", []):
                bu.update(m.get("buy_use", {}))
    return copies, out, per_kind, bu


def close(p, out, per_kind, cc):
    kind, size = pack_kind(p["key"]), pack_size(p["key"])
    if kind == "tag":                              # a skip-tag pack: its kind from what was taken from it
        sets = p["sets"]
        if "Tarot" in sets:                        # Tarots come only from Arcana packs
            kind = "arcana"
        elif "Planet" in sets:                     # Black Hole (Spectral) also turns up in Celestial packs
            kind = "celestial"
        elif "Joker" in sets:
            kind = "buffoon"
        elif sets & {"Default", "Enhanced"}:
            kind = "standard"
        elif "Spectral" in sets:
            kind = "spectral"
        else:                                      # skipped without a pick: kind not in the record
            kind = "unknown"
        size = "tag"
        out["tag_pack_kind"][kind] += 1
    if kind not in ("arcana", "spectral"):
        return
    tag = f"{kind}/{size}"
    out["pack_open"][tag] += 1
    out["pack_ante"][(kind, p["ante"])] += 1
    tgt = [k for k in p["picks"] if k in TARGETING]
    oth = [k for k in p["picks"] if k not in TARGETING]
    out["pack_outcome"][(kind, "picked >=1 targeting" if tgt else ("picked non-targeting only" if oth else "picked nothing"))] += 1
    out["pack_picks"][(kind, "targeting")] += len(tgt)
    out["pack_picks"][(kind, "non-targeting")] += len(oth)
    out["pack_picks"][(kind, "skip")] += p["skip"]
    for k in p["picks"]:
        if k.startswith("c_"):
            per_kind[k]["picked_in_" + kind + ("_tag" if size == "tag" else "")] += 1
    if kind == "arcana":
        cc["arcana_open"] += 1
        cc["arcana_with_targeting_pick"] += bool(tgt)


if __name__ == "__main__":
    copies, out, per_kind, bu = main(os.path.expanduser(sys.argv[1]))
    games = sum(c["games"] for c in copies.values())
    visits = sum(c["visits"] for c in copies.values())
    print(f"games {games}, shop visits {visits} ({visits / games:.2f}/game)")
    print("\n## per copy")
    for n, c in copies.items():
        print(n, dict(c))
    for sec in ("open", "tag_pack_kind", "pack_open", "pack_outcome", "pack_picks", "pack_ante", "hand_use_ante"):
        print(f"\n## {sec}")
        for k, v in sorted(out[sec].items(), key=lambda kv: str(kv[0])):
            print(f"  {k}: {v}  ({v / games:.3f}/game)")
    print("\n## Buy and Use by set (shop only; never a targeting use)")
    for k, v in bu.items():
        print(f"  {k}: {v} ({v / games:.3f}/game)")
    print("\n## per consumable kind (targeting kinds marked *)")
    cols = ["picked_in_arcana", "picked_in_arcana_tag", "picked_in_spectral", "picked_in_spectral_tag", "used_in_hand", "used_in_pack", "bought", "sold"]
    print("  key".ljust(22) + "".join(c.replace("picked_in_", "pick_")[:14].rjust(16) for c in cols))
    for k in sorted(per_kind, key=lambda k: (k not in TARGETING, -sum(per_kind[k].values()))):
        if k.startswith("c_"):
            print(("* " if k in TARGETING else "  ") + k.ljust(20) + "".join(str(per_kind[k][c]).rjust(16) for c in cols))
    tot = C.Counter()
    for k, v in per_kind.items():
        if k in TARGETING:
            tot.update(v)
    print("  TARGETING TOTAL".ljust(22) + "".join(str(tot[c]).rjust(16) for c in cols))
