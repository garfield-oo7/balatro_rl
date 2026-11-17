"""shop07 facts: descriptive readouts from the shop06 recorder folders (no games, no engine; stdlib only, python3.9+).

Usage: python3 -I g1_facts.py BASE_DIR > g1_facts.txt
BASE_DIR holds shop04c_s1+ownshopG1 (arm A, the G1 recorder row) and shop04c_sK+shopAF (arm AF, the ban row; same
hand player, boards differ only in AF-exposed games). G1 is the primary source; AF copies are supporting, labelled.

Sections:
 A. losing blinds: discards left, by bucket; chips/target by bucket.
 B. discards used per blind by ante (beaten vs lost).
 C. hands at Antes 5-8: hand-type mix and mean score per type, lost vs beaten blinds; a LOWER BOUND on discards still
    available when a Pair or High Card was played (entry discards minus every non-hand step taken earlier in the
    blind; non-hand steps include discards and any other in-blind action, so the true count is >= the bound).
 D. board order at blind entry, Antes 4-8: copy jokers and their position; boards where a joker_main xMult joker sits
    LEFT of a joker_main +Mult joker (this script's own lists; a key-only proxy, with false positives and negatives).
 E. money: at shop entry by ante, share above $25 (the interest cap) and above $50; money at the losing blind's end.
 F. shop joker swaps (a joker sale followed by a joker buy in the same visit) at Antes 4-7: count, per game.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from math import comb
from statistics import mean, median

csv.field_size_limit(10**9)
BASE = Path(sys.argv[1])
ROWS = [("G1 s1 (arm A)", "shop04c_s1+ownshopG1")] + [(f"AF s{k}", f"shop04c_s{k}+shopAF") for k in (1, 2, 3)]

# joker_main effects apply left to right after the scored cards; per-card and held-in-hand effects do not depend on
# joker position relative to joker_main effects. Lists are this script's labels (Balatro wiki semantics), not the engine's.
MAIN_XMULT = {"j_cavendish", "j_card_sharp", "j_madness", "j_vampire", "j_hologram", "j_obelisk", "j_lucky_cat",
              "j_ramen", "j_campfire", "j_acrobat", "j_throwback", "j_glass", "j_flower_pot", "j_seeing_double",
              "j_hit_the_road", "j_duo", "j_trio", "j_family", "j_order", "j_tribe", "j_drivers_license",
              "j_constellation", "j_blackboard", "j_stencil", "j_caino", "j_yorick", "j_loyalty_card", "j_steel_joker"}
# Baseball Card is left out: the engine applies it at each other Uncommon joker's position (Sol facts r1.4,
# jackdaw-core joker/batch_c.rs:473-481). Editions (+Mult before, xMult after each joker) are not read: keys only.
# bosses that limit hand choice or discards (The Needle: 1 hand; The Water: 0 discards; The Hook: discards 2 random
# cards per hand; The Psychic: 5 cards; The Eye / The Mouth: hand-type limits; Cerulean Bell / Verdant Leaf / Plant /
# Head / Club / Goad / Window: debuffs or forced cards). This script's grouping.
CONSTRAINING = {"bl_needle", "bl_water", "bl_hook", "bl_psychic", "bl_eye", "bl_mouth", "bl_final_bell"}
MAIN_PLUS_MULT = {"j_joker", "j_jolly", "j_zany", "j_mad", "j_crazy", "j_droll", "j_half", "j_mystic_summit",
                  "j_misprint", "j_abstract", "j_gros_michel", "j_supernova", "j_ride_the_bus", "j_green_joker",
                  "j_red_card", "j_erosion", "j_fortune_teller", "j_flash", "j_popcorn", "j_trousers", "j_ceremonial",
                  "j_swashbuckler", "j_bootstraps"}
COPY = {"j_blueprint", "j_brainstorm"}


def read(folder, name):
    p = BASE / folder / name
    return list(csv.DictReader(open(p))) if p.exists() else []


def keys(board_json):
    return [j["key"] for j in json.loads(board_json or "[]")]


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else f"{a}/0"


for label, folder in ROWS:
    blinds, hands, visits, events = (read(folder, f) for f in ("blinds.csv", "hands.csv", "visits.csv", "events.csv"))
    if not blinds:
        print(f"== {label}: no blinds.csv"); continue
    print(f"===== {label} ({folder}): {len(blinds)} blinds, {len(hands)} hands")
    for b in blinds:
        b["_t"] = int(b["target"]); b["_r"] = int(b["chips"]) / b["_t"] if b["_t"] else 0.0
    lost = [b for b in blinds if b["outcome"] == "lost"]

    # A
    dl = Counter(int(b["discards_left"]) for b in lost)
    print(f"A. losing blinds {len(lost)}: discards left " + ", ".join(f"{k}: {v}" for k, v in sorted(dl.items())))
    print(f"   with >=1 left {pct(sum(v for k, v in dl.items() if k >= 1), len(lost))}, >=2 left "
          f"{pct(sum(v for k, v in dl.items() if k >= 2), len(lost))}; entry discards on losing blinds "
          + str(dict(sorted(Counter(int(b['entry_discards_left']) for b in lost).items()))))
    for lo, hi, name in ((0, 0, "0 left"), (1, 1, "1 left"), (2, 9, "2+ left")):
        rs = [b["_r"] for b in lost if lo <= int(b["discards_left"]) <= hi]
        if rs:
            print(f"   {name:8s} n {len(rs):3d}  chips/target median {median(rs):.2f}  share >= 0.80: "
                  f"{pct(sum(r >= 0.8 for r in rs), len(rs))}")
    late_lost = [b for b in lost if 4 <= int(b["ante"]) <= 8]
    print(f"   Antes 4-8 losing blinds {len(late_lost)}: >=1 discard left {pct(sum(int(b['discards_left']) >= 1 for b in late_lost), len(late_lost))}; "
          f"bosses {pct(sum(b['boss'] == 'True' for b in late_lost), len(late_lost))}; boss keys among them: "
          + ", ".join(f"{k} {v}" for k, v in Counter(b['blind_key'] for b in late_lost if b['boss'] == 'True').most_common(8)))

    # B
    print("B. discards used per blind by ante (mean; beaten / lost), entry discards mean")
    for a in range(1, 9):
        be = [int(b["discards_used"]) for b in blinds if int(b["ante"]) == a and b["outcome"] == "beaten"]
        lo = [int(b["discards_used"]) for b in blinds if int(b["ante"]) == a and b["outcome"] == "lost"]
        en = [int(b["entry_discards_left"]) for b in blinds if int(b["ante"]) == a]
        print(f"   ante {a}: beaten {mean(be):.2f} (n {len(be)})" + (f", lost {mean(lo):.2f} (n {len(lo)})" if lo else "")
              + f", entry {mean(en):.2f}")

    # C
    key = lambda r: (r["seed"], r["blind_no"])
    bl = {key(b): b for b in blinds}
    hb = defaultdict(list)
    for h in hands:
        hb[key(h)].append(h)
    print("C. hands at Antes 5-8 by blind outcome: type share, mean score (total) / target")
    for out in ("beaten", "lost"):
        mix, tot = Counter(), defaultdict(list)
        for k, hs in hb.items():
            b = bl.get(k)
            if not b or b["outcome"] != out or int(b["ante"]) < 5:
                continue
            for h in hs:
                mix[h["hand_type"]] += 1; tot[h["hand_type"]].append(int(h["total"]) / b["_t"])
        n = sum(mix.values())
        print(f"   {out}: n {n}; " + ", ".join(f"{t} {100 * c / n:.0f}% ({mean(tot[t]):.2f})" for t, c in mix.most_common(6)))
    # step identity: the actions inside a blind are steps entry+1 .. end; other = steps - hands - discards
    other = Counter((int(b["end_step"]) - int(b["entry_step"])) - int(b["hands_played"]) - int(b["discards_used"])
                    for b in blinds)
    print("   step check, (end_step - entry_step) - hands_played - discards_used over all blinds: "
          + ", ".join(f"{k}: {v}" for k, v in sorted(other.items())))
    # lower bound on discards available at each Pair / High Card hand, Antes 5-8, LOST blinds only
    lb = Counter(); lbc = Counter(); n_ph = n_phc = 0; last_hand_types = Counter()
    for k, hs in hb.items():
        b = bl.get(k)
        if not b or int(b["ante"]) < 5 or b["outcome"] != "lost":
            continue
        constrained = b["blind_key"] in CONSTRAINING
        hand_steps = sorted(int(h["step"]) for h in hs)
        entry, ed = int(b["entry_step"]), int(b["entry_discards_left"])
        for h in hs:
            s = int(h["step"])
            nonhand_before = (s - entry - 1) - sum(1 for t in hand_steps if t < s)   # steps entry+1 .. s-1 not hands
            bound = max(0, ed - nonhand_before)
            if h["hand_type"] in ("Pair", "High Card"):
                if constrained:
                    n_phc += 1; lbc[min(bound, 2)] += 1
                else:
                    n_ph += 1; lb[min(bound, 2)] += 1
        last = max(hs, key=lambda h: int(h["step"]))
        last_hand_types[last["hand_type"]] += 1
    print(f"   LOST Ante 5-8 blinds, Pair/High Card hands, discards still available (a lower bound): other blinds n {n_ph}: "
          f"0: {lb[0]}, 1: {lb[1]}, 2+: {lb[2]} -> >=1 {pct(lb[1] + lb[2], n_ph)}; constraining bosses n {n_phc}: "
          f"0: {lbc[0]}, 1: {lbc[1]}, 2+: {lbc[2]}")
    nl = sum(last_hand_types.values())
    print(f"   last hand of losing Ante 5-8 blinds (n {nl}): " + ", ".join(f"{t} {pct(c, nl)}" for t, c in last_hand_types.most_common(5)))

    # D
    ent = [b for b in blinds if 4 <= int(b["ante"]) <= 8]
    n_copy = n_bp_right = n_bad = n_both = 0; exp_bad = 0.0; copy_keys = Counter()
    for b in ent:
        ks = keys(b["entry_board"])
        for i, k in enumerate(ks):
            if k in COPY:
                n_copy += 1; copy_keys[k] += 1
                if k == "j_blueprint" and i == len(ks) - 1:
                    n_bp_right += 1
        xi = [i for i, k in enumerate(ks) if k in MAIN_XMULT]
        pi = [i for i, k in enumerate(ks) if k in MAIN_PLUS_MULT]
        if xi and pi:
            n_both += 1
            # uniform random order of these x + p labelled jokers: P(some xMult left of some +Mult) = 1 - 1/C(x+p, x)
            exp_bad += 1 - 1 / comb(len(xi) + len(pi), len(xi))
            if min(xi) < max(pi):
                n_bad += 1
    print(f"D. Antes 4-8 blind-entry boards {len(ent)}: copy jokers held {n_copy} ({dict(copy_keys)}), Blueprint rightmost "
          f"(copies nothing) {n_bp_right}; boards with both a joker_main xMult and a joker_main +Mult joker {n_both}, of which "
          f"an xMult sits left of a +Mult {pct(n_bad, n_both)} ({pct(n_bad, len(ent))} of all boards); expected under a "
          f"uniform random order given each board's counts {exp_bad:.0f} ({100 * exp_bad / n_both:.0f}%) "
          f"(boards repeat within games: not independent)")
    lost_late = [b for b in lost if 4 <= int(b["ante"]) <= 8]
    nb = sum(1 for b in lost_late for ks in [keys(b["entry_board"])]
             if any(k in MAIN_XMULT for k in ks) and any(k in MAIN_PLUS_MULT for k in ks)
             and min(i for i, k in enumerate(ks) if k in MAIN_XMULT) < max(i for i, k in enumerate(ks) if k in MAIN_PLUS_MULT))
    print(f"   losing Ante 4-8 blinds whose entry board has an xMult left of a +Mult: {pct(nb, len(lost_late))}")

    # E
    print("E. money at shop entry by ante: mean, share > $25, share > $50 (visits)")
    for a in range(1, 9):
        ds = [int(v["dollars_in"]) for v in visits if int(v["ante"]) == a]
        rr = [int(v["rerolls"]) for v in visits if int(v["ante"]) == a]
        if ds:
            print(f"   ante {a}: n {len(ds)}  ${mean(ds):.1f}  >$25 {100 * sum(d > 25 for d in ds) / len(ds):.0f}%  "
                  f">$50 {100 * sum(d > 50 for d in ds) / len(ds):.0f}%  rerolls/visit {mean(rr):.2f}")
    de = [int(b["dollars_end"]) for b in lost_late]
    if de:
        print(f"   money held at the end of losing Ante 4-8 blinds: median ${median(de)}, mean ${mean(de):.1f}, >$25 "
              f"{pct(sum(d > 25 for d in de), len(de))}")

    # F
    swaps = Counter(); n_visits = Counter()
    by_seed = defaultdict(list)
    for e in events:
        by_seed[e["seed"]].append(e)
    # board size at shop entry = the preceding beaten blind's end board (visit k follows beaten blind k of the seed);
    # inside the visit +1 per joker bought or picked, -1 per joker sold (other joker creation or destruction is not tracked; sizes are inferred)
    beaten_by_seed = defaultdict(list)
    for b in sorted(blinds, key=lambda b: (b["seed"], int(b["blind_no"]))):
        if b["outcome"] == "beaten":
            beaten_by_seed[b["seed"]].append(int(b["n_jokers_end"]))
    imm = Counter(); imm_games = defaultdict(set); misaligned = 0
    for seed, evs in by_seed.items():
        sold = False; v = 0; sizes = beaten_by_seed.get(seed, [])
        n = sizes[0] if sizes else None; prev = None
        for e in evs:
            a = int(e["ante"]) if e["ante"].isdigit() else 0
            if e["action"] == "NextRound":
                sold = False; n_visits[a] += 1; v += 1; prev = None
                n = sizes[v] if v < len(sizes) else None
                continue
            is_jbuy = e["action"] in ("BuyCard", "PickPackCard") and e["set"] == "Joker"
            if sold and is_jbuy:
                swaps[a] += 1; sold = False
            if prev is not None and is_jbuy:
                imm[a] += 1; imm_games[a].add(seed)
            prev = None
            if e["action"] == "SellJoker" and e["phase"] == "shop":
                sold = True
                if n == 5:
                    prev = "sale_at_5"
            if n is not None:
                n += 1 if is_jbuy else -1 if e["action"] == "SellJoker" else 0
        if v != len(sizes):
            misaligned += 1
    s47 = sum(swaps[a] for a in range(4, 8))
    i47 = sum(imm[a] for a in range(4, 8))
    print(f"F. tracked count: a joker sale followed later in the same visit by a joker buy/pick, Antes 4-7: {s47} over "
          f"{sum(n_visits[a] for a in range(4, 8))} visits ({s47 / 300:.2f} per game); by ante "
          + ", ".join(f"{a}: {swaps[a]}" for a in range(1, 9)))
    print(f"   strict: a sale from a 5-joker board immediately followed by a joker buy/pick, Antes 4-7: {i47} "
          f"({len(set().union(*[imm_games[a] for a in range(4, 8)]))} games); by ante "
          + ", ".join(f"{a}: {imm[a]}" for a in range(1, 9))
          + f"; seeds where visits != beaten blinds (visit-count check only; does not validate sizes): {misaligned}")
    print()
