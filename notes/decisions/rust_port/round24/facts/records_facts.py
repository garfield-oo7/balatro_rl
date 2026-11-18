"""Round 24 facts from shop21's committed records only (no games, no engine). Usage:
    python notes/decisions/rust_port/round24/facts/records_facts.py > notes/decisions/rust_port/round24/facts/records_facts.out
Arms: R = shop13c_sK+ov2+shopLH2RAOa4 (reference), C = shop13c_sK+ov2+shopLH2AOa4 (control), K = 1..3, deals 952000-952449.
"""
import csv, gzip, collections, statistics as st, math, sys
B = "data/shop21_rao_952000/shop_baseline"
csv.field_size_limit(sys.maxsize)
RES = {"bl_water", "bl_needle", "bl_wall"}
FD = {"bl_house", "bl_fish", "bl_wheel", "bl_mark"}
ONE = {"bl_flint", "bl_psychic", "bl_head", "bl_goad", "bl_club", "bl_window", "bl_plant", "bl_pillar", "bl_manacle",
       "bl_arm", "bl_hook", "bl_ox", "bl_tooth"}
def grp(k): return "resource" if k in RES else "face_down" if k in FD else "one_hand" if k in ONE else "other"
def rd(path, gz=False):
    return list(csv.DictReader((gzip.open if gz else open)(path, "rt")))
def q(xs, ps=(0.1, 0.25, 0.5, 0.75, 0.9)):
    xs = sorted(xs)
    return " ".join(f"{xs[min(len(xs)-1, int(p*len(xs)))]:.2f}" for p in ps) if xs else "-"
def load(arm):
    out = {}
    for k in (1, 2, 3):
        d = f"{B}/shop13c_s{k}+ov2+shopLH2{arm}a4"
        out[k] = {"blinds": rd(f"{d}/blinds.csv.gz", True), "hands": rd(f"{d}/hands.csv"),
                  "lh": rd(f"{d}/lh_decisions.csv"), "runs": rd(f"{d}/runs.csv")}
        if arm == "RAO":
            out[k]["rao"] = rd(f"{d}/rao_log.csv")
    return out
R, C = load("RAO"), load("AO")

def boss_table(data, antes, title):
    print(f"\n## {title}: boss blinds, antes {antes}")
    print("boss | group | entered | lost | loss% | lost chips/target q10 q25 q50 q75 q90 | lost hands_played mean | lost discards_used mean | entry hands/discards (mode)")
    agg = collections.defaultdict(list)
    for k, D in data.items():
        for b in D["blinds"]:
            if b["slot"] == "Boss" and int(b["ante"]) in antes:
                agg[b["blind_key"]].append(b)
    tot = collections.Counter(); totl = collections.Counter(); gfr = collections.defaultdict(list)
    for key in sorted(agg, key=lambda x: (grp(x), x)):
        rows = agg[key]; lost = [b for b in rows if b["outcome"] != "beaten"]
        fr = [int(b["chips"]) / int(b["target"]) for b in lost]
        gfr[grp(key)] += fr; tot[grp(key)] += len(rows); totl[grp(key)] += len(lost)
        mode = collections.Counter((b["entry_hands_left"], b["entry_discards_left"]) for b in rows).most_common(1)[0][0]
        print(f"{key} | {grp(key)} | {len(rows)} | {len(lost)} | {100*len(lost)/len(rows):.0f} | {q(fr)} | "
              f"{st.mean(int(b['hands_played']) for b in lost) if lost else 0:.2f} | "
              f"{st.mean(int(b['discards_used']) for b in lost) if lost else 0:.2f} | {mode}")
    print("group | entered | lost | loss% | lost chips/target q10..q90 | share of losses >= 0.5 / 0.75 / 0.9 of target")
    for g in ("one_hand", "resource", "face_down", "other"):
        fr = gfr[g]
        sh = " / ".join(f"{sum(x >= t for x in fr)/len(fr):.2f}" for t in (0.5, 0.75, 0.9)) if fr else "-"
        print(f"{g} | {tot[g]} | {totl[g]} | {100*totl[g]/max(1,tot[g]):.0f} | {q(fr)} | {sh}")

boss_table(R, (5, 6), "R arm (LH2RAOa4)")
boss_table(C, (5, 6), "Control (LH2AOa4)")
boss_table(R, (4,), "R arm (LH2RAOa4)")
boss_table(R, (7, 8), "R arm (LH2RAOa4)")

# non-boss losses shortfall, antes 5-6
print("\n## R arm, Small/Big losses antes 5-6: chips/target")
for slot in ("Small", "Big"):
    fr = [int(b["chips"]) / int(b["target"]) for D in R.values() for b in D["blinds"]
          if b["slot"] == slot and int(b["ante"]) in (5, 6) and b["outcome"] != "beaten"]
    print(slot, len(fr), q(fr))

# demonstrated power: the board's best single hand and its Big-blind total in the same ante, vs the boss target
print("\n## R arm, antes 5-6 resource bosses: the same ante's earlier record vs this boss's target")
print("boss | n | outcome | max single hand in this ante's Small+Big / boss target q10..q90 | Big chips scored / boss target q10..q90 | Big hands played mean")
rows = collections.defaultdict(list)
for k, D in R.items():
    hmax = collections.defaultdict(int)
    for h in D["hands"]:
        if h["slot"] in ("Small", "Big"):
            key = (h["seed"], int(h["ante"]))
            hmax[key] = max(hmax[key], int(float(h["total"])))
    big = {(b["seed"], int(b["ante"])): b for b in D["blinds"] if b["slot"] == "Big"}
    for b in D["blinds"]:
        if b["slot"] == "Boss" and int(b["ante"]) in (5, 6) and b["blind_key"] in RES:
            kk = (b["seed"], int(b["ante"])); bg = big.get(kk)
            rows[(b["blind_key"], b["outcome"] == "beaten")].append(
                (hmax[kk] / int(b["target"]), int(bg["chips"]) / int(b["target"]) if bg else float("nan"),
                 int(bg["hands_played"]) if bg else float("nan")))
for (key, won), xs in sorted(rows.items()):
    print(f"{key} | {len(xs)} | {'beaten' if won else 'lost'} | {q([x[0] for x in xs])} | {q([x[1] for x in xs])} | {st.mean(x[2] for x in xs):.2f}")

# exits joined to boss outcomes
print("\n## R arm: scored exits (rao_log) in the boss's own ante, joined to that boss's outcome (antes 4-6)")
print("exit = blinds_done mod 3: 0 after the previous Boss (next Small), 1 after Small, 2 after Big (next = this Boss)")
J = collections.defaultdict(collections.Counter)
games = collections.defaultdict(lambda: collections.Counter())
for k, D in R.items():
    boss = {(b["seed"], int(b["ante"])): b for b in D["blinds"] if b["slot"] == "Boss"}
    ex = collections.defaultdict(list)
    for r in D["rao"]:
        bd = int(r["blinds_done"]); a = bd // 3 + 1
        ex[(r["seed"], a)].append(r)
    for (seed, a), b in boss.items():
        if a not in (4, 5, 6): continue
        g = grp(b["blind_key"]); won = b["outcome"] == "beaten"
        es = ex.get((seed, a), [])
        tag = (g, "beaten" if won else "lost")
        J[tag]["encounters"] += 1
        for r in es:
            pos = int(r["blinds_done"]) % 3
            J[tag][f"exits_pos{pos}"] += 1
            J[tag][f"out_{r['outcome']}"] += 1
            el = int(r["preflight_attempts"])
            if el > 0: J[tag]["exits_with_eligible_pair"] += 1
        J[tag]["enc_any_eligible"] += any(int(r["preflight_attempts"]) > 0 for r in es)
        J[tag]["enc_eligible_at_pos2"] += any(int(r["preflight_attempts"]) > 0 and int(r["blinds_done"]) % 3 == 2 for r in es)
        J[tag]["enc_full_board_offer_pos2"] += any(r["outcome"] in ("no_pass", "swap") and int(r["blinds_done"]) % 3 == 2 for r in es)
        J[tag]["enc_free_slot_any"] += any(r["outcome"] == "free_slot" for r in es)
        J[tag]["enc_any_swap"] += any(r["outcome"] == "swap" for r in es)
        J[tag]["enc_no_exit_logged"] += not es
for tag in sorted(J):
    c = J[tag]; n = c["encounters"]
    print(tag, dict(sorted(c.items())))
# eligible pairs per eligible exit
el = [int(r["preflight_attempts"]) for D in R.values() for r in D["rao"] if int(r["preflight_attempts"]) > 0]
print("eligible pairs per exit with any:", len(el), "exits; mean", round(st.mean(el), 2), "q", q(el))
ineligible = collections.Counter()
for D in R.values():
    for r in D["rao"]:
        if r["outcome"] in ("no_pass", "swap"):
            for c in ("inel_class", "inel_neg_capacity", "inel_unaffordable", "inel_reserve", "inel_stone"):
                ineligible[c] += int(r[c])
            ineligible["pairs_legal"] += int(r["pairs_legal"]); ineligible["eligible"] += int(r["preflight_attempts"])
print("pair counts over scored exits:", dict(ineligible))

# survive first
print("\n## R arm: from a shop exit, how often the game reaches the ante's Boss (antes 4-6)")
for k, D in R.items():
    pass
reach = collections.Counter(); start = collections.Counter()
for k, D in R.items():
    bl = {(b["seed"], int(b["blind_no"])): b for b in D["blinds"]}
    for (seed, n), b in bl.items():
        a = int(b["ante"])
        if a not in (4, 5, 6): continue
        if b["slot"] in ("Small", "Big"):
            pos = 0 if b["slot"] == "Small" else 1
            start[(a, pos)] += 1
            bossb = bl.get((seed, 3 * a))
            reach[(a, pos)] += bossb is not None
for a in (4, 5, 6):
    for pos in (0, 1):
        print(f"ante {a}: entered {'Small' if pos == 0 else 'Big'} {start[(a,pos)]}, reached Boss {reach[(a,pos)]} "
              f"({100*reach[(a,pos)]/start[(a,pos)]:.1f}%)")

# LH calibration: first LH decision of each blind, best_value vs outcome
print("\n## LH (hand player) first-decision clear estimate vs outcome, R arm, antes 4-8")
cal = collections.defaultdict(list); skipped = collections.Counter()
for k, D in R.items():
    out = {}
    for b in D["blinds"]:
        out[(b["seed"], int(b["ante"]), b["blind_key"])] = b["outcome"] == "beaten"
    first = {}
    for r in D["lh"]:
        if r.get("best_value", "") in ("", "nan"): continue
        key = (r["seed"], int(r["ante"]), r["blind_key"])
        if key not in first or int(r["k"]) < int(first[key]["k"]):
            first[key] = r
    for key in list(first):
        r = first[key]
        if float(r["best_value"]) < 0:  # -1.0 = LH did not search (the best play clears now, or no discard is left)
            if float(r["best_score"]) >= float(r["need"]):
                first[key] = dict(r, best_value="1.0")
            else:
                skipped[key[2] if key[2] in RES else "non_resource"] += 1
                del first[key]
    for key, r in first.items():
        if key in out and int(r["hands_left"]) >= 1:
            g = "small_big" if key[2] in ("bl_small", "bl_big") else grp(key[2])
            cal[g].append((float(r["best_value"]), out[key]))
            cal["all"].append((float(r["best_value"]), out[key]))
def auc(xs):
    pos = [v for v, y in xs if y]; neg = [v for v, y in xs if not y]
    if not pos or not neg: return float("nan")
    s = 0.0
    for p in pos:
        for n in neg: s += 1 if p > n else 0.5 if p == n else 0
    return s / (len(pos) * len(neg))
print("group | n | clear rate | mean estimate | Brier | AUC | bins (est range: n, observed clear rate)")
for g, xs in sorted(cal.items()):
    br = st.mean((v - y) ** 2 for v, y in xs)
    bins = []
    for lo, hi in ((0, .25), (.25, .5), (.5, .75), (.75, .999), (.999, 1.01)):
        sel = [y for v, y in xs if lo <= v < hi]
        bins.append(f"[{lo},{hi}): {len(sel)}, {st.mean(sel) if sel else float('nan'):.2f}")
    print(f"{g} | {len(xs)} | {st.mean(y for _, y in xs):.3f} | {st.mean(v for v, _ in xs):.3f} | {br:.3f} | {auc(xs):.3f} | {'; '.join(bins)}")
print("first decisions with no search and no clear (excluded; True = resource boss):", dict(skipped))
secs = [float(r["seconds"]) for D in R.values() for r in D["lh"]]
print("LH seconds per decision: n", len(secs), "mean", round(st.mean(secs), 3), "q", q(secs))
rs = [float(r["seconds"]) for D in R.values() for r in D["rao"] if r["seconds"] not in ("",)]
print("R seconds per firing: n", len(rs), "mean", round(st.mean(rs), 3), "q", q(rs))

# can one swap close the gap? best logged pair's one-hand gain r (R's metric) at the ante's exits vs the gain the boss loss needed
print("\n## R arm, antes 5-6 boss losses: needed gain (target/chips - 1) vs the best one-hand gain r among the ante's scored exits")
print("r = mean(new)/mean(old) - 1 of the best pair by mean(new) at each exit with an eligible pair (R's own log, Small-blind one-hand score)")
print("group | losses | with an eligible exit | needed gain q10..q90 | best r q10..q90 | best r >= needed | best r >= 0.5*needed")
G = collections.defaultdict(lambda: [0, [], [], 0, 0, 0])
for k, D in R.items():
    best = collections.defaultdict(lambda: None)
    for r in D["rao"]:
        if int(r["preflight_ok"]) > 0 and r["r"] not in ("", "nan"):
            key = (r["seed"], int(r["blinds_done"]) // 3 + 1)
            v = float(r["r"])
            if best[key] is None or v > best[key]: best[key] = v
    for b in D["blinds"]:
        if b["slot"] == "Boss" and int(b["ante"]) in (5, 6) and b["outcome"] != "beaten":
            g = grp(b["blind_key"]); x = G[g]; x[0] += 1
            need = int(b["target"]) / max(1, int(b["chips"])) - 1
            bb = best[(b["seed"], int(b["ante"]))]
            x[1].append(need)
            if bb is not None:
                x[3] += 1; x[2].append(bb); x[4] += bb >= need; x[5] += bb >= 0.5 * need
for g, x in G.items():
    print(f"{g} | {x[0]} | {x[3]} | {q(x[1])} | {q(x[2])} | {x[4]} | {x[5]}")
sw = [float(r["r"]) for D in R.values() for r in D["rao"] if r["outcome"] == "swap"]
print("executed swaps: n", len(sw), "r q10..q90", q(sw))

print("\n## R arm: where games end (last blind lost), by ante and slot; boss group for Boss losses")
E = collections.Counter(); wins = 0; n = 0
for D in R.values():
    for r in D["runs"]:
        n += 1; wins += r["won"] in ("1", "True")
    for b in D["blinds"]:
        if b["outcome"] != "beaten":
            E[(int(b["ante"]), b["slot"] if b["slot"] != "Boss" else "Boss:" + grp(b["blind_key"]))] += 1
print("games", n, "wins", wins)
for a in range(1, 9):
    row = {s: v for (aa, s), v in E.items() if aa == a}
    print(a, sum(row.values()), dict(sorted(row.items())))

# F2 by boss, excluding antes where R swapped (the losing board already holds the swap)
print("\n## F2 by boss: antes 5-6 boss losses, antes where R swapped excluded")
print("boss | losses (no swap in ante) | with eligible pair | needed gain q25 q50 q75 | best r q50 q75 q90 | best r >= needed | >= half")
G2 = collections.defaultdict(lambda: [0, [], [], 0, 0, 0])
for k, D in R.items():
    best = collections.defaultdict(lambda: None); swapped = set()
    for r in D["rao"]:
        key = (r["seed"], int(r["blinds_done"]) // 3 + 1)
        if r["outcome"] == "swap": swapped.add(key)
        if int(r["preflight_ok"]) > 0 and r["r"] not in ("", "nan"):
            v = float(r["r"])
            if best[key] is None or v > best[key]: best[key] = v
    for b in D["blinds"]:
        key = (b["seed"], int(b["ante"]))
        if b["slot"] == "Boss" and int(b["ante"]) in (5, 6) and b["outcome"] != "beaten" and key not in swapped:
            g = b["blind_key"] if b["blind_key"] in RES else grp(b["blind_key"]); x = G2[g]; x[0] += 1
            need = int(b["target"]) / max(1, int(b["chips"])) - 1; x[1].append(need); bb = best[key]
            if bb is not None:
                x[3] += 1; x[2].append(bb); x[4] += bb >= need; x[5] += bb >= 0.5 * need
for g, x in sorted(G2.items()):
    print(f"{g} | {x[0]} | {x[3]} | {q(x[1], (.25,.5,.75))} | {q(x[2], (.5,.75,.9))} | {x[4]} | {x[5]}")

# shop-time prediction of the boss outcome from what is public at the exit before the boss (antes 4-6)
import numpy as np
print("\n## Shop-time prediction of the boss clear from the ante's own record (public at the exit before the boss), antes 4-6")
print("features: m = log(best single hand in this ante's Small+Big / boss target), h = hands played at Big, c = log(Big chips / boss target)")
recs = []
for k, D in R.items():
    hmax = collections.defaultdict(int)
    for h in D["hands"]:
        if h["slot"] in ("Small", "Big"):
            hmax[(h["seed"], int(h["ante"]))] = max(hmax[(h["seed"], int(h["ante"]))], int(float(h["total"])))
    big = {(b["seed"], int(b["ante"])): b for b in D["blinds"] if b["slot"] == "Big"}
    for b in D["blinds"]:
        kk = (b["seed"], int(b["ante"]))
        if b["slot"] == "Boss" and int(b["ante"]) in (4, 5, 6) and kk in big and hmax[kk] > 0:
            t = int(b["target"]); bg = big[kk]
            recs.append(dict(copy=k, fold=int(b["seed"]) % 3, boss=b["blind_key"], g=b["blind_key"] if b["blind_key"] in RES else grp(b["blind_key"]),
                             m=math.log(hmax[kk] / t), h=int(bg["hands_played"]), c=math.log(max(1, int(bg["chips"])) / t),
                             y=b["outcome"] == "beaten"))
def fit(X, y, l2=1e-2, it=500):
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1])
    for _ in range(it):  # Newton steps on L2-penalised logistic loss
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
        w -= np.linalg.solve(H, g)
    return w
def pred(w, X): return 1 / (1 + np.exp(-(np.c_[np.ones(len(X)), X] @ w)))
print("group | n | clear rate | AUC m alone | AUC h alone (fewer hands = better) | held-out logistic (m,h,c; 3 folds by deal = seed mod 3, all copies of a deal in one fold): AUC, Brier, Brier of the base rate")
for g in sorted({r["g"] for r in recs}):
    rs = [r for r in recs if r["g"] == g]; ys = [r["y"] for r in rs]
    a_m = auc([(r["m"], r["y"]) for r in rs]); a_h = auc([(-r["h"], r["y"]) for r in rs])
    oof = []
    for k in (1, 2, 3):
        tr = [r for r in rs if r["fold"] != k - 1]; te = [r for r in rs if r["fold"] == k - 1]
        w = fit(np.array([[r["m"], r["h"], r["c"]] for r in tr]), np.array([r["y"] for r in tr], float))
        p = pred(w, np.array([[r["m"], r["h"], r["c"]] for r in te])); base = np.mean([r["y"] for r in tr])
        oof += [(float(pi), r["y"], base) for pi, r in zip(p, te)]
    br = np.mean([(p - y) ** 2 for p, y, _ in oof]); b0 = np.mean([(b - y) ** 2 for _, y, b in oof])
    print(f"{g} | {len(rs)} | {np.mean(ys):.3f} | {a_m:.3f} | {a_h:.3f} | {auc([(p, y) for p, y, _ in oof]):.3f}, {br:.3f}, {b0:.3f}")
