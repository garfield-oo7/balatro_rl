"""Round 27 (RR78) data facts from the recorded shop25 games (read-only, one core, no games played).

Usage: ~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round27/facts/data_facts.py > notes/decisions/rust_port/round27/facts/data_facts.out

Inputs: data/shop25_rr_964000/shop_baseline/shop13c_s{1,2,3}+ov2+shop{LH2RAOa4,LH2RRAOa4}/ (runs, events, rr_log, ao_firings,
blinds.csv.gz), data/shop25_rr_964000/per_seed.csv, and the per-game ckpt records of the 26 chunks readoutB.txt lists, under
~/personal_projects/balatro_rl/archive/shop25/ (timing). Writes stageA_pairs.tsv beside this script.

Definitions (checked below, not assumed):
- An agent shop exit is an events row with phase shop, action NextRound, rule ''. The n-th such row of a game is exit n;
  it follows the n-th beaten blind, so exit n is at blinds_done n, and its shop ante is n // 3 + 1 (Ante k = exits 3k-3..3k-1).
- Dollars at exit n: the entry_dollars of blind n + 1 (blinds stream), validated against rr_log k = 0 dollars at Antes 4-6.
- Jokers held at exit n: ao_firings at visit n (AO runs at every exit from Ante 3, after R/RR); editions from blind n + 1's
  entry_board. Slots = 5 + negatives held (no voucher is ever redeemed in these records), validated against rr_log slots.
"""
import collections
import csv
import glob
import gzip
import json
import os
import statistics as st
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 5))
DATA = os.path.join(ROOT, "data/shop25_rr_964000")
ARCH = os.path.expanduser("~/personal_projects/balatro_rl/archive/shop25")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DEALS = range(964000, 965250)
COPIES = (1, 2, 3)
ARMS = ("LH2RAOa4", "LH2RRAOa4")
CASH = ("j_bull", "j_bootstraps")
FLOOR = 25
csv.field_size_limit(sys.maxsize)


def adir(copy, arm):
    return os.path.join(DATA, "shop_baseline", f"shop13c_s{copy}+ov2+shop{arm}")


def rd(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return list(csv.DictReader(f))


def shop_ante(n):
    return n // 3 + 1


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def affordable(dollars, price, floor=FLOOR, cap=5):
    """Rerolls RR could make at this exit if R never found a swap: dollars - price >= floor, price +1 after a paid reroll,
    a free reroll ($0) is followed by the base $5."""
    k = 0
    while k < cap and dollars - price >= floor:
        dollars -= price
        price = price + 1 if price > 0 else 5
        k += 1
    return k


def load(copy, arm):
    d = adir(copy, arm)
    runs = {int(r["seed"]): r for r in rd(os.path.join(d, "runs.csv"))}
    ev = rd(os.path.join(d, "events.csv"))
    blinds = collections.defaultdict(dict)
    for b in rd(os.path.join(d, "blinds.csv.gz")):
        blinds[int(b["seed"])][int(b["blind_no"])] = b
    ao = collections.defaultdict(dict)
    for a in rd(os.path.join(d, "ao_firings.csv")):
        ao[int(a["seed"])][int(a["visit"])] = a
    # per-exit table from events
    exits = collections.defaultdict(list)       # seed -> list of exits (dict), index n-1
    cur = collections.defaultdict(lambda: {"agent_rerolls": 0, "agent_paid": 0, "agent_free": 0, "rr_rerolls": 0})
    for e in ev:
        s = int(e["seed"])
        if e["phase"] == "shop" and e["action"] == "Reroll":
            if e["rule"] == "":
                cur[s]["agent_rerolls"] += 1
                cur[s]["agent_paid" if int(e["cost"] or 0) > 0 else "agent_free"] += 1
            elif e["rule"] == "RR":
                cur[s]["rr_rerolls"] += 1
        if e["phase"] == "shop" and e["action"] == "NextRound" and e["rule"] == "":
            x = dict(cur[s])
            x["n"] = len(exits[s]) + 1
            x["ante_ev"] = int(e["ante"])
            x["dollars_ev"] = int(e["dollars"])
            exits[s].append(x)
            cur[s] = {"agent_rerolls": 0, "agent_paid": 0, "agent_free": 0, "rr_rerolls": 0}
    for s, L in exits.items():
        for x in L:
            n = x["n"]
            nb = blinds[s].get(n + 1)
            a = ao[s].get(n)
            x["dollars"] = int(nb["entry_dollars"]) if nb else None
            board = json.loads(nb["entry_board"]) if nb else None
            x["neg"] = sum(1 for j in board if j.get("edition") == "negative") if board is not None else None
            x["entry_keys"] = sorted(j["key"] for j in board) if board is not None else None
            x["ao_keys"] = sorted(k.split("/")[0] for k in a["board_after"].split()) if a else None
            x["n_jokers"] = int(a["n_jokers"]) if a else (len(board) if board is not None else None)
            keys = [k.split("/")[0] for k in a["board_before"].split()] if a else (x["entry_keys"] or [])
            x["cash"] = any(k in CASH for k in keys)
            x["chaos"] = "j_chaos" in keys
            x["slots"] = 5 + (x["neg"] or 0)
            x["step"] = int(a["step"]) if a else None
            # next reroll price: base 5, +1 per paid agent reroll this visit; Chaos gives one free reroll per shop
            x["price"] = 0 if (x["chaos"] and x["agent_free"] == 0) else 5 + x["agent_paid"]
    return {"runs": runs, "exits": exits, "blinds": blinds, "ao": ao,
            "rr": rd(os.path.join(d, "rr_log.csv")) if arm == "LH2RRAOa4" else [], "events": ev}


def main():
    P = lambda *a: print(*a)
    data = {(c, a): load(c, a) for c in COPIES for a in ARMS}
    RR = "LH2RRAOa4"

    P("== 0. Definition checks")
    for (c, a), D in sorted(data.items()):
        runs, exits = D["runs"], D["exits"]
        assert sorted(runs) == list(DEALS), (c, a)
        bad_n = sum(1 for s, r in runs.items() if len(exits.get(s, [])) != int(r["blinds"]) - (1 if int(r["blinds"]) == 24 else 0))
        bad_ante = sum(1 for L in exits.values() for x in L if x["ante_ev"] != shop_ante(x["n"]))
        miss_ao = sum(1 for L in exits.values() for x in L if x["n"] >= 6 and x["step"] is None)
        won_ante = collections.Counter(r["ante"] for r in runs.values() if int(r["won"]))
        won_bl = collections.Counter(r["blinds"] for r in runs.values() if int(r["won"]))
        P(f"copy {c} {a}: games {len(runs)}; games whose NextRound count != blinds (24 -> 23): {bad_n}; exits whose events "
          f"ante != n//3+1: {bad_ante}; exits n>=6 without an AO row: {miss_ao}; won games ante {dict(won_ante)} blinds {dict(won_bl)}")
        vou = sum(1 for e in D["events"] if e["set"] == "Voucher" or "Voucher" in e["action"])
        P(f"   voucher events (set Voucher or *Voucher action): {vou}")
    # interest cap on every RR reroll row
    for c in COPIES:
        rr = data[(c, RR)]["rr"]
        caps = collections.Counter(r["interest_cap"] for r in rr if r["kind"] == "reroll")
        fl = collections.Counter(r["floor"] for r in rr if r["kind"] == "reroll")
        P(f"copy {c} RR reroll rows: interest_cap {dict(caps)}, floor {dict(fl)}")
    # C1: blinds_done of k=0 rows by ante
    m = collections.defaultdict(collections.Counter)
    for c in COPIES:
        for r in data[(c, RR)]["rr"]:
            if r["kind"] == "eval" and r["k"] == "0":
                m[r["ante"]][int(r["blinds_done"])] += 1
                assert int(r["visit"]) == int(r["blinds_done"]), r
    P("C1 check, rr_log k=0 blinds_done by ante (visit == blinds_done asserted):", {k: dict(v) for k, v in sorted(m.items())})

    # proxy validation on Antes 4-6 (RR arm): rr_log k=0 is the truth at the exit
    P("\n== 0b. Proxy validation at Antes 4-6 (RR arm, rr_log k=0 rows joined on seed and visit)")
    tot = collections.Counter()
    for c in COPIES:
        D = data[(c, RR)]
        firing = {}
        for r in D["rr"]:
            if r["kind"] == "eval" and r["k"] == "0":
                firing[(int(r["seed"]), int(r["visit"]))] = r
        reroll1 = {}
        for r in D["rr"]:
            if r["kind"] == "reroll" and (int(r["seed"]), int(r["visit"])) not in reroll1:
                reroll1[(int(r["seed"]), int(r["visit"]))] = r
        for (s, v), r in firing.items():
            x = D["exits"][s][v - 1]
            tot["firings"] += 1
            spent = int(r["firing_spend"] or 0)
            swapped = r["firing_swap_k"] not in ("", "-1")
            tot["dollars_eq"] += x["dollars"] == int(r["dollars"])
            tot["dollars_eq_minus_spend"] += (x["dollars"] == int(r["dollars"]) - spent) if not swapped else 0
            tot["noswap"] += not swapped
            tot["ev_dollars_eq_k0"] += x["dollars_ev"] == int(r["dollars"])
            tot["ev_dollars_eq_after_spend"] += (x["dollars_ev"] == int(r["dollars"]) - spent)
            tot["njok_eq"] += x["n_jokers"] == int(r["n_jokers"])
            tot["slots_eq"] += x["slots"] == int(r["slots"])
            tot["free_proxy"] += x["n_jokers"] < x["slots"]
            tot["free_true"] += r["outcome"] == "free_slot"
            tot["free_agree"] += (x["n_jokers"] < x["slots"]) == (r["outcome"] == "free_slot")
            truec = int(r["held_bull"] or 0) + int(r["held_bootstraps"] or 0) > 0
            tot["cash_true"] += truec
            tot["cash_agree"] += truec == x["cash"]
            tot["cash_agree_noswap"] += (truec == x["cash"]) if not swapped else 0
            if (s, v) in reroll1:
                tot["price_n"] += 1
                tot["price_eq"] += x["price"] == int(reroll1[(s, v)]["price"])
            if r["firing_stop"] in ("floor", "cap5") and r["firing_swap_k"] in ("", "-1"):
                pred = affordable(int(r["dollars"]), x["price"])
                tot["aff_n"] += 1
                tot["aff_eq"] += pred == int(r["firing_rerolls"] or 0)
        # entry board vs AO board_after (keys) at Ante 4-8 exits
        for s, L in D["exits"].items():
            for x in L:
                if x["n"] >= 9 and x["ao_keys"] is not None and x["entry_keys"] is not None:
                    tot["board_n"] += 1
                    tot["board_eq"] += x["ao_keys"] == x["entry_keys"]
    F = tot["firings"]
    P(f"firings {F}")
    P(f"dollars proxy (blind n+1 entry_dollars) == rr_log k0 dollars: {tot['dollars_eq']} ({pct(tot['dollars_eq'], F)}); "
      f"== k0 dollars - RR spend on no-swap firings: {tot['dollars_eq_minus_spend']} of {tot['noswap']} ({pct(tot['dollars_eq_minus_spend'], tot['noswap'])})")
    P(f"events NextRound dollars == k0 dollars: {pct(tot['ev_dollars_eq_k0'], F)}; == k0 dollars - RR spend: {pct(tot['ev_dollars_eq_after_spend'], F)}")
    P(f"n_jokers (AO row) == rr_log n_jokers: {pct(tot['njok_eq'], F)}; slots (5 + negatives) == rr_log slots: {pct(tot['slots_eq'], F)}")
    P(f"free slot: proxy {tot['free_proxy']} vs rr_log outcome free_slot {tot['free_true']}; agree {pct(tot['free_agree'], F)}")
    P(f"Bull/Bootstraps held: rr_log k0 held_bull+held_bootstraps>0 {tot['cash_true']} ({pct(tot['cash_true'], F)}); proxy agrees "
      f"{pct(tot['cash_agree'], F)} (no-swap firings {pct(tot['cash_agree_noswap'], tot['noswap'])})")
    P(f"predicted first RR reroll price == logged price: {tot['price_eq']} of {tot['price_n']} ({pct(tot['price_eq'], tot['price_n'])})")
    P(f"predicted affordable rerolls == actual rerolls on no-swap firings stopped by floor/cap5: {tot['aff_eq']} of {tot['aff_n']} ({pct(tot['aff_eq'], tot['aff_n'])})")
    P(f"AO board_after keys == blind n+1 entry_board keys (exits n>=9): {pct(tot['board_eq'], tot['board_n'])} of {tot['board_n']}")

    # Q1 Stage A pairs
    P("\n== Q1. Stage A pairs (LH2RRAOa4 games with at least one Ante 7 exit, i.e. blinds >= 18)")
    rows = []
    for c in COPIES:
        D = data[(c, RR)]
        n7 = n8 = 0
        for s in DEALS:
            L = D["exits"].get(s, [])
            e7 = [x for x in L if shop_ante(x["n"]) == 7]
            e8 = [x for x in L if shop_ante(x["n"]) == 8]
            b = int(D["runs"][s]["blinds"])
            assert bool(e7) == (b >= 18) and bool(e8) == (b >= 21), (c, s)
            if e7:
                n7 += 1
                n8 += bool(e8)
                rows.append((c, s, e7[0]["n"], e7[0]["step"], e7[0]["dollars"], int(bool(e8)), len(e7), len(e8), b,
                             int(D["runs"][s]["won"])))
        P(f"copy {c}: Ante 7 exit {n7}, Ante 8 exit {n8}")
    P(f"pooled: Ante 7 exit {len(rows)}, Ante 8 exit {sum(r[5] for r in rows)}; deals with >=1 copy {len({r[1] for r in rows})}")
    cnt = collections.Counter(collections.Counter(r[1] for r in rows).values())
    P(f"deals by number of copies reaching an Ante 7 exit: 0 {1250 - len({r[1] for r in rows})}, " +
      ", ".join(f"{k} {cnt[k]}" for k in (1, 2, 3)))
    with open(os.path.join(OUT_DIR, "stageA_pairs.tsv"), "w") as f:
        f.write("copy\tdeal\tfirst_ante7_exit_blinds_done\tfirst_ante7_exit_ao_step\tdollars_at_first_ante7_exit\t"
                "reached_ante8_exit\tante7_exits\tante8_exits\tfinal_blinds\twon\n")
        for r in rows:
            f.write("\t".join(map(str, r)) + "\n")
    P(f"wrote stageA_pairs.tsv ({len(rows)} rows)")

    # Q2: per exit index, RR arm, Antes 4-8; plus RAO arm comparator
    P("\n== Q2. Exits by index (n = blinds_done), RR arm pooled over 3 copies")
    P("(Antes 4-6: dollars and Bull/Bootstraps from rr_log k=0, i.e. before RR spends; Antes 7-8: blind n+1 entry_dollars and the AO board)")
    for c in COPIES:
        D = data[(c, RR)]
        for r in D["rr"]:
            if r["kind"] == "eval" and r["k"] == "0":
                x = D["exits"][int(r["seed"])][int(r["visit"]) - 1]
                x["dollars"] = int(r["dollars"])
                x["cash"] = int(r["held_bull"] or 0) + int(r["held_bootstraps"] or 0) > 0
    P("n ante exits | $exit mean med | $-25 mean | free_slot | cash_joker | full&no-cash | aff rerolls (full&no-cash) mean, share>=1, share=5 | agent rerolls/exit | price!=5")
    agg = collections.defaultdict(list)
    for c in COPIES:
        for s, L in data[(c, RR)]["exits"].items():
            for x in L:
                if x["n"] >= 9:
                    agg[x["n"]].append(x)
    by_ante = collections.defaultdict(list)
    for n in sorted(agg):
        X = agg[n]
        by_ante[shop_ante(n)] += X
    def line(lbl, X):
        d = [x["dollars"] for x in X]
        free = [x for x in X if x["n_jokers"] < x["slots"]]
        cash = [x for x in X if x["cash"]]
        elig = [x for x in X if x["n_jokers"] >= x["slots"] and not x["cash"]]
        aff = [affordable(x["dollars"], x["price"]) for x in elig]
        P(f"{lbl} {len(X):5d} | {mean(d):6.1f} {st.median(d):5.0f} | {mean([v - 25 for v in d]):6.1f} | {pct(len(free), len(X)):>6} | "
          f"{pct(len(cash), len(X)):>6} | {pct(len(elig), len(X)):>6} | {mean(aff):4.2f} {pct(sum(a >= 1 for a in aff), len(aff)):>6} "
          f"{pct(sum(a == 5 for a in aff), len(aff)):>6} | {mean([x['agent_rerolls'] for x in X]):4.2f} | {pct(sum(x['price'] != 5 for x in X), len(X))}")
    for n in sorted(agg):
        line(f"{n:2d} {shop_ante(n)}", agg[n])
    P("-- by ante")
    for a in sorted(by_ante):
        line(f"   {a}", by_ante[a])
    P("-- control arm LH2RAOa4 (no RR spend at Antes 4-6), same proxies, by ante")
    agg2 = collections.defaultdict(list)
    for c in COPIES:
        for s, L in data[(c, "LH2RAOa4")]["exits"].items():
            for x in L:
                if x["n"] >= 9:
                    agg2[shop_ante(x["n"])].append(x)
    for a in sorted(agg2):
        line(f"   {a}", agg2[a])
    P("-- RR arm, dollars at exit 18 vs exit 9 (first in-scope exit of RR78 vs of RR); quartiles")
    for n in (9, 18, 21):
        d = sorted(x["dollars"] for x in agg[n])
        P(f"   exit {n}: n {len(d)} q25 {np.percentile(d, 25):.0f} q50 {np.percentile(d, 50):.0f} q75 {np.percentile(d, 75):.0f} "
          f"share $-5 < 25 (no reroll affordable) {pct(sum(v - 5 < 25 for v in d), len(d))}")
    # jokers held: count distribution at Ante 7-8 exits
    for a in (7, 8):
        X = by_ante[a]
        P(f"   ante {a}: n_jokers {dict(sorted(collections.Counter(x['n_jokers'] for x in X).items()))}; "
          f"slots {dict(sorted(collections.Counter(x['slots'] for x in X).items()))}; Bull {sum('j_bull' in (x['ao_keys'] or []) for x in X)}, "
          f"Bootstraps {sum('j_bootstraps' in (x['ao_keys'] or []) for x in X)}")

    P("\n== Q2b. Antes 4-6 from rr_log (RR arm, truth), pooled over copies")
    P("ante firings | k0 outcomes | k0 swap | rerolls | RR-only swaps (per firing / per reroll) | stops | $k0 mean | held cash (k0)")
    for a in ("4", "5", "6"):
        ev = [r for c in COPIES for r in data[(c, RR)]["rr"] if r["ante"] == a]
        k0 = [r for r in ev if r["kind"] == "eval" and r["k"] == "0"]
        rer = [r for r in ev if r["kind"] == "reroll"]
        outc = collections.Counter(r["outcome"] for r in k0)
        sw0 = sum(1 for r in k0 if r["firing_swap_k"] == "0")
        swr = sum(1 for r in k0 if r["firing_swap_k"] not in ("", "-1", "0"))
        stops = collections.Counter(r["firing_stop"] for r in k0)
        cash = sum(1 for r in k0 if int(r["held_bull"] or 0) + int(r["held_bootstraps"] or 0) > 0)
        P(f"{a} {len(k0)} | {', '.join(f'{k} {pct(v, len(k0))}' for k, v in outc.most_common())} | {sw0} ({pct(sw0, len(k0))}) | "
          f"{len(rer)} | {swr} ({pct(swr, len(k0))} / {pct(swr, len(rer))}) | {', '.join(f'{k} {pct(v, len(k0))}' for k, v in stops.most_common())} | "
          f"{mean([int(r['dollars']) for r in k0]):.1f} | {pct(cash, len(k0))}")
        # stop shares among firings that went past k0 eval with a reroll-eligible outcome
        el = [r for r in k0 if r["outcome"] in ("no_pass", "no_offer") and r["firing_swap_k"] != "0"]
        st_el = collections.Counter(r["firing_stop"] for r in el)
        P(f"   reroll-eligible k0 outcome (no_pass/no_offer, no k0 swap): {len(el)} ({pct(len(el), len(k0))}); their stops "
          f"{', '.join(f'{k} {pct(v, len(el))}' for k, v in st_el.most_common())}; rerolls/eligible firing {len(rer) / max(1, len(el)):.2f}")

    # Q2c exposure bounds (an estimate): per Stage A game, looks at its Ante 7-8 exits at the recorded money
    P("\n== Q2c. Exposure bounds (ESTIMATE): games with >= 1 RR78 trade if every look hits with probability p")
    P("looks at an exit: 0 with a free slot; else 1 (k=0) + affordable rerolls (0 when Bull/Bootstraps held)")
    P("floor: exit 18 only (the one clean exit); ceiling: all Ante 7-8 exits at recorded money (later exits are upper bounds)")
    for p in (0.04, 0.025):
        tot_f = tot_c = trades_c = 0.0
        per = []
        for c in COPIES:
            D = data[(c, RR)]
            gf = gc = 0.0
            for s in DEALS:
                L = [x for x in D["exits"].get(s, []) if x["n"] >= 18]
                if not L:
                    continue
                looks = [0 if x["n_jokers"] < x["slots"] else 1 + (0 if x["cash"] else affordable(x["dollars"], x["price"]))
                         for x in L]
                gf += 1 - (1 - p) ** looks[0]
                gc += 1 - (1 - p) ** sum(looks)
                trades_c += sum(1 - (1 - p) ** k for k in looks)
            per.append((c, gf, gc))
            tot_f += gf
            tot_c += gc
        P(f"p {p}: " + "; ".join(f"copy {c} floor {f:.0f} ceiling {g:.0f}" for c, f, g in per) +
          f"; pooled floor {tot_f:.0f} ({pct(tot_f, 3750)} of all games), ceiling {tot_c:.0f} ({pct(tot_c, 3750)}); "
          f"expected trades (ceiling) {trades_c:.0f}")
    lk = [0 if x["n_jokers"] < x["slots"] else 1 + (0 if x["cash"] else affordable(x["dollars"], x["price"]))
          for c in COPIES for L in data[(c, RR)]["exits"].values() for x in L if x["n"] >= 18]
    P(f"looks per Ante 7-8 exit (ceiling): mean {mean(lk):.2f} over {len(lk)} exits; per Stage A game {sum(lk) / 1148:.2f}")

    # Q3
    P("\n== Q3. Reach, losses by ante, wins (RR arm), and the slot of Ante 7/8 losses")
    pooled = collections.Counter()
    for c in COPIES:
        D = data[(c, RR)]
        reach = {k: sum(int(r["blinds"]) >= 3 * (k - 1) for r in D["runs"].values()) for k in range(1, 9)}
        loss = collections.Counter()
        slot = collections.Counter()
        mismatch = 0
        for s, r in D["runs"].items():
            b = int(r["blinds"])
            if b == 24:
                continue
            a = b // 3 + 1
            loss[a] += 1
            mismatch += int(r["ante"]) != a
            last = D["blinds"][s][max(D["blinds"][s])]
            assert last["outcome"] == "lost" and int(last["blind_no"]) == b + 1, (c, s)
            slot[(a, last["slot"])] += 1
        wins = sum(int(r["won"]) for r in D["runs"].values())
        P(f"copy {c}: reach {reach}; losses {dict(sorted(loss.items()))}; wins {wins}; runs.ante != blinds//3+1 on losses: {mismatch}")
        P(f"   Ante 7 losses by slot {[(k[1], v) for k, v in sorted(slot.items()) if k[0] == 7]}; Ante 8 {[(k[1], v) for k, v in sorted(slot.items()) if k[0] == 8]}")
        for k, v in reach.items():
            pooled[("reach", k)] += v
        for k, v in loss.items():
            pooled[("loss", k)] += v
        for k, v in slot.items():
            pooled[("slot",) + k] += v
        pooled["wins"] += wins
    P(f"pooled reach {[pooled[('reach', k)] for k in range(1, 9)]} (Ante 1..8); losses {[pooled[('loss', k)] for k in range(1, 9)]}; wins {pooled['wins']}")
    for a in (7, 8):
        tot_a = pooled[("loss", a)]
        P(f"   Ante {a} losses {tot_a}: " + ", ".join(f"{sl} {pooled[('slot', a, sl)]} ({pct(pooled[('slot', a, sl)], tot_a)})"
                                              for sl in ("Small", "Big", "Boss")) +
          f"; loss share among games reaching Ante {a}: {pct(tot_a, pooled[('reach', a)])}")

    # Q4 variance
    P("\n== Q4. Variance (per_seed.csv)")
    ps = collections.defaultdict(dict)
    for r in rd(os.path.join(DATA, "per_seed.csv")):
        ag = r["agent"]
        c = int(ag.split("_s")[1][0])
        arm = ag.split("+shop")[1]
        ps[(c, arm)][int(r["seed"])] = float(r["blinds"])
    for c in COPIES:                     # per_seed.csv agrees with runs.csv
        for arm in ARMS:
            assert all(ps[(c, arm)][s] == float(data[(c, arm)]["runs"][s]["blinds"]) for s in DEALS), (c, arm)
    Pd = np.array([np.mean([ps[(c, RR)][s] - ps[(c, "LH2RAOa4")][s] for c in COPIES]) for s in DEALS])
    Bd = np.array([np.mean([ps[(c, RR)][s] for c in COPIES]) for s in DEALS])
    reach7_rr = {s for s in DEALS if any(ps[(c, RR)][s] >= 18 for c in COPIES)}
    reach7_any = {s for s in DEALS if any(ps[(c, a)][s] >= 18 for c in COPIES for a in ARMS)}
    idx = {s: i for i, s in enumerate(DEALS)}
    def sd(v):
        return float(np.std(v, ddof=1))
    P(f"all deals: n 1250, mean P {Pd.mean():+.4f}, sd(P) {sd(Pd):.4f}; half-width 1.96 sd/sqrt(n) {1.96 * sd(Pd) / np.sqrt(1250):.4f}")
    for lbl, S in (("deals with >=1 RR-arm copy reaching Ante 7", reach7_rr), ("deals with >=1 copy of either arm reaching Ante 7", reach7_any)):
        v = Pd[[idx[s] for s in sorted(S)]]
        P(f"{lbl}: n {len(S)}, mean P {v.mean():+.4f}, sd(P) {sd(v):.4f}")
    v = Pd[[idx[s] for s in DEALS if s not in reach7_rr]]
    P(f"deals with no RR-arm copy reaching Ante 7: n {len(v)}, mean P {v.mean():+.4f}, sd(P) {sd(v):.4f}")
    P(f"LH2RRAOa4 deal-mean blinds over all deals: mean {Bd.mean():.4f}, sd {sd(Bd):.4f}")
    g7 = [ps[(c, RR)][s] for c in COPIES for s in DEALS if ps[(c, RR)][s] >= 18]
    P(f"RR-arm games reaching Ante 7 (n {len(g7)}): blinds mean {mean(g7):.3f}, sd {sd(g7):.4f}; blinds - 18 range 0..6")
    # per-pair control-vs-control spread at Ante 7+ where both shop25 arms reached Ante 7 on the same (copy, deal): a scale only
    both = [(ps[(c, RR)][s], ps[(c, "LH2RAOa4")][s]) for c in COPIES for s in DEALS
            if ps[(c, RR)][s] >= 18 and ps[(c, "LH2RAOa4")][s] >= 18]
    dd = [a - b for a, b in both]
    P(f"(copy, deal) pairs where both shop25 arms reached Ante 7: n {len(both)}, mean RR - RAO {mean(dd):+.3f}, sd {sd(dd):.4f}, "
      f"share identical blinds {pct(sum(d == 0 for d in dd), len(dd))}")
    # rough analog of an RR78 deal-mean difference: per copy, RR - RAO where both reached Ante 7, else 0 (a scale, not a forecast)
    an = np.array([np.mean([(ps[(c, RR)][s] - ps[(c, "LH2RAOa4")][s]) if (ps[(c, RR)][s] >= 18 and ps[(c, "LH2RAOa4")][s] >= 18)
                            else 0.0 for c in COPIES]) for s in DEALS])
    P(f"analog deal-mean (both-reached-Ante-7 differences, else 0) over 1250 deals: sd {sd(an):.4f}; half-width at N=1250 "
      f"{1.96 * sd(an) / np.sqrt(1250):.4f}, N=1000 {1.96 * sd(an) / np.sqrt(1000):.4f}, N=2000 {1.96 * sd(an) / np.sqrt(2000):.4f}")
    k = np.sqrt(1148 / len(both))
    P(f"rescaled to RR78's 1148 exposed pairs (x sqrt(1148/{len(both)}) = x{k:.3f}, ESTIMATE): sd {k * sd(an):.4f}; half-width "
      f"N=1000 {1.96 * k * sd(an) / np.sqrt(1000):.4f}, N=1250 {1.96 * k * sd(an) / np.sqrt(1250):.4f}, N=2000 {1.96 * k * sd(an) / np.sqrt(2000):.4f}")

    # Q5 timing
    P("\n== Q5. Timing from per-game ckpt records (field `seconds` = wall time of play_seed for that game in its worker)")
    inputs = (sorted(glob.glob(os.path.join(ARCH, "from_mac", "B[0-9][0-9]_mac_*"))) +
              [os.path.join(ARCH, "out", x) for x in ("B23_linux_965050", "B24_linux_965100", "B25_linux2_965150", "B26_linux_965200")])
    assert len(inputs) == 26, len(inputs)
    secs = collections.defaultdict(list)
    seen = set()
    per_chunk = collections.defaultdict(float)
    per_chunk_n = collections.Counter()
    chunk_of = {}
    for d in inputs:
        for f in sorted(glob.glob(os.path.join(d, "ckpt", "*.jsonl.gz"))):
            base = os.path.basename(f)
            arm = base.split("_")[2]
            c = int(base.split("_s")[1][0])
            with gzip.open(f, "rt") as fh:
                for line_ in fh:
                    g = json.loads(line_)
                    plat = "mac" if "macosx" in g["identity"]["engine"]["wheel"] else "linux"
                    s = int(g["row"]["seed"])
                    key = (c, arm, s)
                    assert key not in seen, key
                    seen.add(key)
                    b = int(g["row"]["blinds"])
                    secs[(plat, arm, "all")].append(g["seconds"])
                    secs[(plat, arm, "a7")].append(g["seconds"]) if b >= 18 else None
                    secs[(plat, arm, "lt7")].append(g["seconds"]) if b < 18 else None
                    secs[(plat, arm, f"c{c}")].append(g["seconds"])
                    per_chunk[os.path.basename(d)] += g["seconds"]
                    per_chunk_n[os.path.basename(d)] += 1
                    chunk_of[key] = (os.path.basename(d), plat, arm, b, g["seconds"])
    P(f"unique games in ckpt records: {len(seen)} (expect 7500)")
    for k in sorted(secs):
        v = secs[k]
        P(f"   {k}: n {len(v)}, mean {mean(v):.1f} s, median {st.median(v):.1f}, p90 {np.percentile(v, 90):.1f}")
    P("   per-chunk sum of game seconds (s): " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(per_chunk.items())))
    P("   per-chunk games and mean s/game: " + ", ".join(f"{k} {per_chunk_n[k]} {per_chunk[k] / per_chunk_n[k]:.0f}" for k in sorted(per_chunk)))
    slow = {k for k in per_chunk if per_chunk[k] / per_chunk_n[k] > 200 and "mac" in k}
    P(f"   Mac chunks with mean > 200 s/game (excluded below as atypical): {sorted(slow)}")
    for arm in ARMS:
        for lbl, cond in (("all", lambda b: True), ("a7", lambda b: b >= 18), ("a8", lambda b: b >= 21), ("lt7", lambda b: b < 18)):
            v = [t for (ch, pl, a, b, t) in chunk_of.values() if pl == "mac" and a == arm and ch not in slow and cond(b)]
            P(f"   mac excl. slow chunks {arm} {lbl}: n {len(v)}, mean {mean(v):.1f}, median {st.median(v):.1f}, p90 {np.percentile(v, 90):.1f}")
    P(f"   total game-seconds: mac {sum(sum(v) for k, v in secs.items() if k[0] == 'mac' and k[2] == 'all'):.0f}, "
      f"linux {sum(sum(v) for k, v in secs.items() if k[0] == 'linux' and k[2] == 'all'):.0f}")


if __name__ == "__main__":
    main()
