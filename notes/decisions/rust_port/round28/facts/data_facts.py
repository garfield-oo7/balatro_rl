"""Round 28 (B1: $0 floor at the last shop before the Ante 8 Boss) data and cost facts (read-only, one core, no games).

Usage: nice -n 19 ~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round28/facts/data_facts.py
Writes data_facts.out and floor_stops.tsv beside this script (stdout gets the same text as data_facts.out).

Inputs (read only):
- data/round27_rr78_966000/ (Round 27 Stage B, deals 966000-966599): shop_baseline/shop13c_s{1,2,3}+ov2+shop{LH2RRAOa4,
  LH2RR78AOa4}/ runs.csv, rr_log.csv, blinds.csv.gz, events.csv, ao_firings.csv, fill.csv; per_seed.csv.
- ~/personal_projects/balatro_rl/archive/round27/ (raw Round 27 outs, Linux copy): from_mac/B??_{control,treatment}/ckpt,
  from_mac/panel_{LH2RRAOa4,LH2RR78AOa4}/ckpt, out/identity_linux/ckpt (per-game `seconds`, raw rr_log).
- ~/personal_projects/balatro_rl/archive/shop25/out/B2?_linux*/ckpt and logs/runner_linux_B*.log (Linux W=8 timing).
- git refs (git grep, read only) for the deal-block scan.

Definitions:
- An exit-23 firing: rr_log rows of the treatment world LH2RR78AOa4 at blinds_done 23, grouped by (copy, deal, visit);
  its summary is the LAST kind == eval row (the firing_* columns repeat on every row of a firing).
- A floor stop: firing_stop == floor on that row. Cash at stop: `dollars` of that row (after any RR rerolls).
- Next reroll price at the stop: last RR reroll `price` + 1 when the firing rerolled (a $0 reroll is followed by 5 + paid
  agent rerolls); otherwise derived from events.csv as in Round 27's facts: 5 + paid agent rerolls in that shop visit, $0 if
  Chaos the Clown is held and its free reroll is unused. Validated against the first logged RR price below.
- Looks under B1: extra rerolls while total rerolls in the firing <= 5 and cash >= price (price +1 per paid reroll); $0 floor.
- Win = blinds == 24 (runs.csv `won`, asserted equal).
"""
import collections
import csv
import glob
import gzip
import io
import json
import os
import re
import statistics as st
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
DATA = os.path.join(ROOT, "data/round27_rr78_966000")
HOME = os.path.expanduser("~/personal_projects/balatro_rl")
A27 = os.path.join(HOME, "archive/round27")
A25 = os.path.join(HOME, "archive/shop25")
DEALS = range(966000, 966600)
COPIES = (1, 2, 3)
CTRL, TRT = "LH2RRAOa4", "LH2RR78AOa4"
CAP = 5
csv.field_size_limit(sys.maxsize)

_out = io.StringIO()


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    _out.write(s + "\n")


def rd(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return list(csv.DictReader(f))


def adir(copy, arm):
    return os.path.join(DATA, "shop_baseline", f"shop13c_s{copy}+ov2+shop{arm}")


def q(v, p):
    return float(np.percentile(v, p)) if len(v) else float("nan")


def mean(v):
    return sum(v) / len(v) if v else float("nan")


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def looks(cash, price, used, cap=CAP, floor=0):
    """Extra rerolls B1 could afford: total rerolls in the firing stay <= cap, cash - price >= floor; returns (k, cash left)."""
    k = 0
    while used + k < cap and cash - price >= floor:
        cash -= price
        price = price + 1 if price > 0 else 5
        k += 1
    return k, cash


def ckpt_files(d):
    return sorted(glob.glob(os.path.join(d, "ckpt", "*.jsonl")) + glob.glob(os.path.join(d, "ckpt", "*.jsonl.gz")))


def iter_ckpt(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def file_meta(path):
    b = os.path.basename(path)
    c = int(re.search(r"_s(\d)\+", b).group(1))
    arm = re.search(r"\+ov2_([A-Za-z0-9]+?)(?:_part|\.jsonl)", b).group(1)
    return c, arm


# ---------------------------------------------------------------------------------------------------------------------
def load_world():
    W = {}
    for c in COPIES:
        for arm in (CTRL, TRT):
            d = adir(c, arm)
            runs = {int(r["seed"]): r for r in rd(os.path.join(d, "runs.csv"))}
            assert sorted(runs) == list(DEALS), (c, arm)
            boss = {}
            for b in rd(os.path.join(d, "blinds.csv.gz")):
                if b["blind_no"] == "24":
                    boss[int(b["seed"])] = b
            W[(c, arm)] = {"runs": runs, "boss": boss, "rr": rd(os.path.join(d, "rr_log.csv"))}
            if arm == TRT:
                W[(c, arm)]["fill"] = {int(r["seed"]): r for r in rd(os.path.join(d, "fill.csv"))}
                W[(c, arm)]["events"] = rd(os.path.join(d, "events.csv"))
                W[(c, arm)]["ao"] = {(int(a["seed"]), int(a["visit"])): a for a in rd(os.path.join(d, "ao_firings.csv"))}
    return W


def agent_price_at_exit(events, seed, n):
    """Price of the next reroll at the n-th agent shop exit, before RR acts: (price, paid agent rerolls, free agent rerolls)."""
    paid = free = 0
    k = 0
    for e in events:
        if int(e["seed"]) != seed:
            continue
        if e["phase"] == "shop" and e["action"] == "Reroll" and e["rule"] == "":
            if int(e["cost"] or 0) > 0:
                paid += 1
            else:
                free += 1
        if e["phase"] == "shop" and e["action"] == "NextRound" and e["rule"] == "":
            k += 1
            if k == n:
                return paid, free
            paid = free = 0
    return None


def main():
    W = load_world()
    by_seed_events = {}
    for c in COPIES:
        g = collections.defaultdict(list)
        for e in W[(c, TRT)]["events"]:
            g[int(e["seed"])].append(e)
        by_seed_events[c] = g

    # ======================================================================================== 0
    P("== 0. Checks")
    for c in COPIES:
        for arm in (CTRL, TRT):
            runs = W[(c, arm)]["runs"]
            bad = sum((int(r["blinds"]) == 24) != (r["won"] == "1") for r in runs.values())
            P(f"copy {c} {arm}: games {len(runs)}, wins {sum(r['won'] == '1' for r in runs.values())}, won != (blinds == 24): {bad}")
            assert bad == 0
        vou = sum(1 for e in W[(c, TRT)]["events"] if e["set"] == "Voucher" or "Voucher" in e["action"])
        P(f"copy {c} {TRT}: voucher events {vou}; fill sources {dict(collections.Counter(r['source'] for r in W[(c, TRT)]['fill'].values()))}")
        caps = collections.Counter((r["interest_cap"], r["floor"]) for r in W[(c, TRT)]["rr"] if r["kind"] == "reroll")
        P(f"   RR reroll rows (interest_cap, floor): {dict(caps)}")
    wins = {arm: sum(r["won"] == "1" for c in COPIES for r in W[(c, arm)]["runs"].values()) for arm in (CTRL, TRT)}
    P(f"wins pooled: control {wins[CTRL]}, treatment world {wins[TRT]}")
    assert wins == {CTRL: 51, TRT: 66}, wins

    # ======================================================================================== Q1
    P("\n== Q1. Exit-23 firings in the treatment world (last eval row per (copy, deal, visit) at blinds_done 23)")
    fir = {}                    # (c, s) -> dict
    for c in COPIES:
        rows = collections.defaultdict(list)
        for r in W[(c, TRT)]["rr"]:
            if r["blinds_done"] == "23":
                rows[(int(r["seed"]), int(r["visit"]))].append(r)
        for (s, v), L in rows.items():
            assert v == 23
            ev = [r for r in L if r["kind"] == "eval"]
            rr = [r for r in L if r["kind"] == "reroll"]
            last = ev[-1]
            assert int(last["k"]) == max(int(r["k"]) for r in ev)
            assert all(r["firing_stop"] == last["firing_stop"] and r["firing_rerolls"] == last["firing_rerolls"] for r in L)
            assert len(rr) == int(last["firing_rerolls"]), (c, s)
            assert (c, s) not in fir
            fir[(c, s)] = {"c": c, "s": s, "last": last, "first": ev[0], "ev": ev, "rr": rr}
    stops = collections.Counter((f["last"]["firing_stop"], f["c"]) for f in fir.values())
    reasons = sorted({k[0] for k in stops})
    P("stop reason: " + "; ".join(f"{k} " + "/".join(str(stops[(k, c)]) for c in COPIES) +
                                  f" = {sum(stops[(k, c)] for c in COPIES)}" for k in reasons))
    per_copy = collections.Counter(f["c"] for f in fir.values())
    P(f"firings by copy {[per_copy[c] for c in COPIES]} = {len(fir)}")
    assert [per_copy[c] for c in COPIES] == [60, 52, 86]
    tot_stop = collections.Counter(f["last"]["firing_stop"] for f in fir.values())
    assert tot_stop == {"floor": 113, "cash_joker": 73, "swap": 6, "cap5": 3, "outcome": 3}, tot_stop
    P(f"RR reroll rows at exit 23 (all firings): {sum(len(f['rr']) for f in fir.values())}")
    floor = {k: f for k, f in fir.items() if f["last"]["firing_stop"] == "floor"}
    assert [sum(1 for f in floor.values() if f["c"] == c) for c in COPIES] == [40, 28, 45]

    # games reaching exit 23 vs firings
    reach = {(c, s) for c in COPIES for s, r in W[(c, TRT)]["runs"].items() if int(r["blinds"]) >= 23}
    P(f"treatment-world games with blinds >= 23 (reach exit 23): {len(reach)}; with an exit-23 firing: {len(reach & set(fir))}; "
      f"firings in games not reaching 23: {len(set(fir) - reach)}")
    gap = sorted(reach - set(fir))
    if gap:
        why = collections.Counter()
        for (c, s) in gap:
            src = W[(c, TRT)]["fill"][s]["source"]
            ao = W[(c, TRT)]["ao"].get((s, 23))
            nj = int(ao["n_jokers"]) if ao else None
            why[(src, "ao_row" if ao else "no_ao_row", nj)] += 1
        P(f"   reach-23 games without an exit-23 firing, by (fill source, AO row at visit 23, n_jokers): {dict(why)}")
        P(f"   e.g. {gap[:8]}")
        # how do they end and what does the rr_log say at visit 23
        for (c, s) in gap[:4]:
            r23 = [r for r in W[(c, TRT)]["rr"] if r["seed"] == str(s) and r["visit"] == "23"]
            P(f"   copy {c} deal {s}: fill {W[(c, TRT)]['fill'][s]['source']}, blinds {W[(c, TRT)]['runs'][s]['blinds']}, "
              f"won {W[(c, TRT)]['runs'][s]['won']}, rr rows at visit 23: {len(r23)}")

    # played or control fill
    src = collections.Counter(W[(f["c"], TRT)]["fill"][f["s"]]["source"] for f in fir.values())
    P(f"fill source of the {len(fir)} firing games: {dict(src)}")
    srcf = collections.Counter(W[(f["c"], TRT)]["fill"][f["s"]]["source"] for f in floor.values())
    P(f"fill source of the {len(floor)} floor-stop games: {dict(srcf)}")
    assert srcf == {"played": 113}

    # raw outs: map each played treatment game to its ckpt file; compare raw rr_log exit-23 rows with the data rows
    P("\nraw-out mapping (archive/round27/from_mac/B??_treatment/ckpt), and raw exit-23 rr_log rows vs data/")
    raw = {}
    sec = {}
    for d in sorted(glob.glob(os.path.join(A27, "from_mac", "B??_treatment"))):
        for f in ckpt_files(d):
            c, arm = file_meta(f)
            assert arm == TRT
            for g in iter_ckpt(f):
                s = int(g["row"]["seed"])
                assert (c, s) not in raw, (c, s)
                raw[(c, s)] = os.path.relpath(f, HOME)
                sec[(c, s)] = (g["seconds"], int(g["row"]["blinds"]), int(g["row"]["won"]))
                if (c, s) in fir:
                    r23 = [r for r in g["rr_log"] if int(r["blinds_done"]) == 23]
                    lastraw = [r for r in r23 if r["kind"] == "eval"][-1]
                    lastdat = fir[(c, s)]["last"]
                    keys = ("k", "dollars", "n_jokers", "slots", "outcome", "inel_reserve", "held_bull", "held_bootstraps",
                            "firing_rerolls", "firing_spend", "firing_stop")
                    fir[(c, s)]["raw_match"] = all(str(lastraw[k]) == str(lastdat[k]) for k in keys) and len(r23) == len(fir[(c, s)]["ev"]) + len(fir[(c, s)]["rr"])
                    fir[(c, s)]["raw_file"] = raw[(c, s)]
    played = {(c, s) for c in COPIES for s, r in W[(c, TRT)]["fill"].items() if r["source"] == "played"}
    P(f"treatment games in raw ckpt files: {len(raw)}; played per fill.csv: {len(played)}; equal sets: {set(raw) == played}")
    nm = sum(1 for f in fir.values() if f.get("raw_match"))
    P(f"exit-23 firings whose raw last-eval row equals data/ (11 fields + row count): {nm} of {len(fir)}")
    assert nm == len(fir)
    rawok = sum(1 for k, (t, b, w) in sec.items() if b == int(W[(k[0], TRT)]["runs"][k[1]]["blinds"]))
    P(f"raw blinds == runs.csv blinds on played games: {rawok} of {len(sec)}")

    # per floor stop
    deals = {f["s"] for f in floor.values()}
    won = sum(W[(f["c"], TRT)]["runs"][f["s"]]["won"] == "1" for f in floor.values())
    P(f"\nfloor stops {len(floor)} on {len(deals)} deals; won {won}, lost {len(floor) - won}")
    assert len(deals) == 81 and won == 28
    deal_n = collections.Counter(collections.Counter(f["s"] for f in floor.values()).values())
    P(f"deals by number of copies with a floor stop: {dict(sorted(deal_n.items()))}")

    price_chk = collections.Counter()
    for k, f in fir.items():
        c, s = k
        last = f["last"]
        pa = agent_price_at_exit(by_seed_events[c][s], s, 23)
        ao = W[(c, TRT)]["ao"].get((s, 23))
        keys = [x.split("/")[0] for x in ao["board_before"].split()] if ao else []
        chaos = "j_chaos" in keys
        paid, free = pa
        p0 = 0 if (chaos and free == 0) else 5 + paid
        f["p0"], f["paid"], f["chaos"] = p0, paid, chaos
        if f["rr"]:
            price_chk["n"] += 1
            price_chk["eq"] += int(f["rr"][0]["price"]) == p0
            lp = int(f["rr"][-1]["price"])
            f["last_price"] = lp
            f["next_price"] = lp + 1 if lp > 0 else 5 + paid
            f["dollars_after_eq"] = int(f["rr"][-1]["dollars_after"]) == int(last["dollars"])
            f["icap"] = int(f["rr"][-1]["interest_cap"])
            f["floor_v"] = int(f["rr"][-1]["floor"])
        else:
            f["last_price"] = None
            f["next_price"] = p0
            f["dollars_after_eq"] = True
            f["icap"] = None
            f["floor_v"] = 25
    P(f"price derivation check (the exit-23 firings with at least one RR reroll): derived pre-firing price == first logged RR price: "
      f"{price_chk['eq']} of {price_chk['n']}")
    P(f"last RR reroll dollars_after == last-eval dollars: {sum(f['dollars_after_eq'] for f in fir.values())} of {len(fir)}")
    fl = list(floor.values())
    cond = sum(int(f["last"]["dollars"]) - f["next_price"] < f["floor_v"] for f in fl)
    P(f"floor-stop condition dollars - next_price < floor holds on {cond} of {len(fl)} floor stops")
    P(f"floor stops with Chaos held: {sum(f['chaos'] for f in fl)}; next price != 5 + RR rerolls (agent rerolled first): "
      f"{sum(f['next_price'] != 5 + int(f['last']['firing_rerolls']) for f in fl)}")
    P(f"floor stops holding Bull or Bootstraps at the last eval: {sum(int(f['last']['held_bull']) + int(f['last']['held_bootstraps']) > 0 for f in fl)}; "
      f"at the first eval: {sum(int(f['first']['held_bull']) + int(f['first']['held_bootstraps']) > 0 for f in fl)}")
    P(f"floor stops' interest_cap on their reroll rows: {dict(collections.Counter(f['icap'] for f in fl))}")
    P(f"floor stops by joker count / slots (last eval): {dict(sorted(collections.Counter((int(f['last']['n_jokers']), int(f['last']['slots'])) for f in fl).items()))}; "
      f"free slot (n_jokers < slots): {sum(int(f['last']['n_jokers']) < int(f['last']['slots']) for f in fl)}")
    P(f"floor stops by last-eval outcome: {dict(collections.Counter(f['last']['outcome'] for f in fl))}")

    # TSV
    cols = ["copy", "deal", "chunk", "fill_source", "raw_file", "final_blinds", "won", "ctrl_won", "boss_key", "boss_outcome",
            "boss_chips", "boss_target", "chips_over_target", "k0_dollars", "cash_at_stop", "firing_evaluations",
            "firing_rerolls", "headroom_to_5", "last_rr_price", "next_price", "agent_paid_rerolls_this_visit", "floor",
            "inel_reserve_last", "inel_reserve_any_eval", "last_outcome", "held_bull", "held_bootstraps", "n_jokers", "slots",
            "free_slot", "b1_looks_0floor", "b1_cash_after_looks", "game_seconds_mac", "raw_row_match"]
    tsv = []
    for (c, s) in sorted(floor, key=lambda k: (k[0], k[1])):
        f = floor[(c, s)]
        last = f["last"]
        b = W[(c, TRT)]["boss"][s]
        ratio = int(b["chips"]) / int(b["target"])
        k_, left = looks(int(last["dollars"]), f["next_price"], int(last["firing_rerolls"]))
        f.update(boss=b["blind_key"], ratio=ratio, won=int(W[(c, TRT)]["runs"][s]["won"]), looks=k_, left=left,
                 ctrl_won=int(W[(c, CTRL)]["runs"][s]["won"]))
        assert (b["outcome"] == "beaten") == (f["won"] == 1)
        tsv.append([c, s, W[(c, TRT)]["fill"][s]["chunk"], W[(c, TRT)]["fill"][s]["source"], f["raw_file"],
                    W[(c, TRT)]["runs"][s]["blinds"], f["won"], f["ctrl_won"], b["blind_key"], b["outcome"], b["chips"],
                    b["target"], f"{ratio:.4f}", f["first"]["dollars"], last["dollars"], last["firing_evaluations"],
                    last["firing_rerolls"], CAP - int(last["firing_rerolls"]), f["last_price"] if f["last_price"] is not None else "",
                    f["next_price"], f["paid"], f["floor_v"], last["inel_reserve"],
                    int(any(int(e["inel_reserve"]) > 0 for e in f["ev"])), last["outcome"], last["held_bull"],
                    last["held_bootstraps"], last["n_jokers"], last["slots"], int(int(last["n_jokers"]) < int(last["slots"])),
                    k_, left, f"{sec[(c, s)][0]:.1f}", int(f["raw_match"])])
    with open(os.path.join(HERE, "floor_stops.tsv"), "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in tsv:
            fh.write("\t".join(map(str, r)) + "\n")
    P(f"wrote floor_stops.tsv ({len(tsv)} rows)")
    P(f"floor-stop games by chunk: {dict(sorted(collections.Counter(r[2] for r in tsv).items()))}")
    P(f"floor-stop pairs where the control (LH2RRAOa4) game won: {sum(f['ctrl_won'] for f in fl)}; "
      f"treatment won & control lost {sum(f['won'] and not f['ctrl_won'] for f in fl)}, "
      f"treatment lost & control won {sum(f['ctrl_won'] and not f['won'] for f in fl)}")

    for (c, s) in sorted((f["c"], f["s"]) for f in fl if f["won"] != f["ctrl_won"]):
        before = sorted({int(r["blinds_done"]) for r in W[(c, TRT)]["rr"] if r["seed"] == str(s) and int(r["ante"]) >= 7
                         and int(r["blinds_done"]) < 23 and (r["kind"] == "reroll" or r["outcome"] == "swap")})
        f = floor[(c, s)]
        P(f"   T != C on copy {c} deal {s}: T won {f['won']}, C won {f['ctrl_won']}, C blinds {W[(c, CTRL)]['runs'][s]['blinds']}; "
          f"T RR78 reroll/swap before exit 23 at blinds_done {before or 'none'}; exit-23 rerolls {f['last']['firing_rerolls']}")

    # ======================================================================================== Q2
    P("\n== Q2. Headroom at the 113 floor stops")
    cash = sorted(int(f["last"]["dollars"]) for f in fl)
    P(f"cash at stop: min {cash[0]}, q25 {q(cash, 25):.0f}, median {q(cash, 50):.0f}, q75 {q(cash, 75):.0f}, max {cash[-1]}, mean {mean(cash):.1f}")
    P(f"   histogram: {dict(sorted(collections.Counter(cash).items()))}")
    k0 = sorted(int(f["first"]["dollars"]) for f in fl)
    P(f"cash at firing start (k=0 eval): q25 {q(k0, 25):.0f}, median {q(k0, 50):.0f}, q75 {q(k0, 75):.0f}")
    P(f"RR rerolls already used in the firing: {dict(sorted(collections.Counter(int(f['last']['firing_rerolls']) for f in fl).items()))}")
    P(f"next reroll price at the stop: {dict(sorted(collections.Counter(f['next_price'] for f in fl).items()))}")
    lk = [f["looks"] for f in fl]
    P(f"B1 extra looks ($0 floor, total <= 5 per exit): {dict(sorted(collections.Counter(lk).items()))}; mean {mean(lk):.2f}; "
      f"total {sum(lk)}")
    left = sorted(f["left"] for f in fl)
    P(f"   cash left after all those looks: median {q(left, 50):.0f}, q25 {q(left, 25):.0f}, q75 {q(left, 75):.0f}")
    # Opus r2's method: next price = last RR price + 1, or $5 when the firing had no reroll
    lk_o = [looks(int(f["last"]["dollars"]), (f["last_price"] + 1) if f["last_price"] is not None else 5,
                  int(f["last"]["firing_rerolls"]))[0] for f in fl]
    P(f"   Opus r2 method ($5 for no-reroll firings): {dict(sorted(collections.Counter(lk_o).items()))}; mean {mean(lk_o):.2f}")
    nr = [f for f in fl if not f["rr"]]
    P(f"   no-reroll floor stops {len(nr)}: their next price {dict(sorted(collections.Counter(f['next_price'] for f in nr).items()))}")
    # looks that still leave the price of a cheap trade: count looks while cash after the look >= m
    for m in (4, 6, 8):
        lm = [looks(int(f["last"]["dollars"]), f["next_price"], int(f["last"]["firing_rerolls"]), floor=m)[0] for f in fl]
        P(f"   looks keeping >= ${m} for a buy after the look: mean {mean(lm):.2f}, dist {dict(sorted(collections.Counter(lm).items()))}")
    ir = sum(int(f["last"]["inel_reserve"]) > 0 for f in fl)
    ira = sum(any(int(e["inel_reserve"]) > 0 for e in f["ev"]) for f in fl)
    P(f"floor stops whose LAST eval excluded >= 1 pair on the reserve (inel_reserve > 0): {ir}; any eval in the firing: {ira}")
    P(f"   inel_reserve on the last eval (count of pairs): {dict(sorted(collections.Counter(int(f['last']['inel_reserve']) for f in fl).items()))}")
    P(f"   of those {ir}: won {sum(f['won'] for f in fl if int(f['last']['inel_reserve']) > 0)}, "
      f"last outcome {dict(collections.Counter(f['last']['outcome'] for f in fl if int(f['last']['inel_reserve']) > 0))}")
    other = [f for f in fir.values() if f["last"]["firing_stop"] != "floor"]
    P(f"non-floor exit-23 firings: {len(other)}")
    for r in sorted({f['last']['firing_stop'] for f in other}):
        L = [f for f in other if f["last"]["firing_stop"] == r]
        cashj = sum(int(f["last"]["held_bull"]) + int(f["last"]["held_bootstraps"]) > 0 for f in L)
        P(f"   {r}: {len(L)} (by copy {[sum(f['c'] == c for f in L) for c in COPIES]}); last outcome "
          f"{dict(collections.Counter(f['last']['outcome'] for f in L))}; holding Bull/Bootstraps {cashj}; "
          f"rerolls {dict(sorted(collections.Counter(int(f['last']['firing_rerolls']) for f in L).items()))}; "
          f"swap_k {dict(collections.Counter(f['last']['firing_swap_k'] for f in L))}; won "
          f"{sum(W[(f['c'], TRT)]['runs'][f['s']]['won'] == '1' for f in L)}; cash median {q([int(f['last']['dollars']) for f in L], 50):.0f}")
    cj = [f for f in other if f["last"]["firing_stop"] == "cash_joker"]
    P(f"   cash_joker detail: Bull {sum(int(f['last']['held_bull']) > 0 for f in cj)}, Bootstraps {sum(int(f['last']['held_bootstraps']) > 0 for f in cj)}")

    # ======================================================================================== Q3
    P("\n== Q3. Boss mix of the floor stops (Ante 8 Boss = blind 24 of blinds.csv.gz)")
    P("boss | floor stops | lost | won | losses' chips/target q25 / median / q75 | losses >= 0.5 | >= 0.75 | >= 0.9")
    bosses = sorted({f["boss"] for f in fl}, key=lambda b: -sum(f["boss"] == b for f in fl))
    for b in bosses + ["ALL"]:
        L = [f for f in fl if b == "ALL" or f["boss"] == b]
        lo = sorted(f["ratio"] for f in L if not f["won"])
        P(f"{b} | {len(L)} | {len(lo)} | {len(L) - len(lo)} | {q(lo, 25):.2f} / {q(lo, 50):.2f} / {q(lo, 75):.2f} | "
          f"{sum(r >= 0.5 for r in lo)} | {sum(r >= 0.75 for r in lo)} | {sum(r >= 0.9 for r in lo)}")
    # all exit-23 firings by boss (for context)
    P("all 198 exit-23 firings by boss (games, won): " + ", ".join(
        f"{b} {sum(W[(f['c'], TRT)]['boss'][f['s']]['blind_key'] == b for f in fir.values())} "
        f"({sum(W[(f['c'], TRT)]['boss'][f['s']]['blind_key'] == b and W[(f['c'], TRT)]['runs'][f['s']]['won'] == '1' for f in fir.values())})"
        for b in sorted({W[(f['c'], TRT)]['boss'][f['s']]['blind_key'] for f in fir.values()})))
    # losses with an excluded-reserve pair, by boss
    P("floor-stop losses with inel_reserve > 0 on the last eval, by boss: " +
      str(dict(collections.Counter(f["boss"] for f in fl if not f["won"] and int(f["last"]["inel_reserve"]) > 0))))

    # ======================================================================================== Q4
    P("\n== Q4. Variance of the paired per-deal WIN difference (Round 27 Stage B, zero-filled world, per_seed.csv)")
    ps = collections.defaultdict(dict)
    for r in rd(os.path.join(DATA, "per_seed.csv")):
        c = int(r["agent"].split("_s")[1][0])
        arm = r["agent"].split("+shop")[1]
        ps[(c, arm)][int(r["seed"])] = int(r["blinds"])
    for c in COPIES:
        for arm in (CTRL, TRT):
            assert all(ps[(c, arm)][s] == int(W[(c, arm)]["runs"][s]["blinds"]) for s in DEALS)
    gain = loss = 0
    dd = []
    blind_d = []
    for s in DEALS:
        x = 0
        for c in COPIES:
            wt, wc = ps[(c, TRT)][s] == 24, ps[(c, CTRL)][s] == 24
            gain += wt and not wc
            loss += wc and not wt
            x += int(wt) - int(wc)
        dd.append(x / 3)
        blind_d.append(mean([ps[(c, TRT)][s] - ps[(c, CTRL)][s] for c in COPIES]))
    dd = np.array(dd)
    disc = gain + loss
    sd = float(np.std(dd, ddof=1))
    P(f"discordant (copy, deal) pairs: {disc} of 1800 ({pct(disc, 1800)}): gains {gain}, losses {loss}, net {gain - loss}")
    P(f"deals with a non-zero mean-of-3 win difference: {int((dd != 0).sum())}; values {dict(sorted(collections.Counter(np.round(dd, 4)).items()))}")
    P(f"per-deal mean {dd.mean():+.5f} ({100 * dd.mean():+.3f} pp), sd {sd:.5f} (ddof 1), sd^2 {sd ** 2:.6f}, "
      f"95% CI {100 * (dd.mean() - 1.96 * sd / 600 ** 0.5):+.3f} to {100 * (dd.mean() + 1.96 * sd / 600 ** 0.5):+.3f} pp")
    dfr = disc / 1800
    P(f"discordance per pair d27 = {dfr:.5f}; d27/3 = {dfr / 3:.6f}; observed sd^2 / (d27/3) = {sd ** 2 / (dfr / 3):.3f} (clustering factor)")
    P(f"blinds difference for reference: mean {np.mean(blind_d):+.4f}, sd {np.std(blind_d, ddof=1):.4f} (README: +0.0494, sd 0.2983)")
    # analog: pairs whose treatment game equals the control up to exit 23 (no RR78 reroll or swap before visit 23) and where
    # RR78 rerolled or swapped at exit 23
    P("analog (descriptive): Round 27 pairs whose first RR78 reroll or swap at Antes 7-8 is at exit 23")
    an = collections.Counter()
    for c in COPIES:
        act = collections.defaultdict(set)
        for r in W[(c, TRT)]["rr"]:
            if int(r["ante"]) >= 7 and (r["kind"] == "reroll" or r["outcome"] == "swap"):
                act[int(r["seed"])].add(int(r["blinds_done"]))
        for s, v in act.items():
            if min(v) != 23:
                continue
            wt, wc = ps[(c, TRT)][s] == 24, ps[(c, CTRL)][s] == 24
            # control reaches exit 23 too?
            an["pairs"] += 1
            an["ctrl_reach23"] += ps[(c, CTRL)][s] >= 23
            an["gain"] += wt and not wc
            an["loss"] += wc and not wt
            an["both_won"] += wt and wc
            an["swap"] += any(r["outcome"] == "swap" for r in W[(c, TRT)]["rr"] if r["seed"] == str(s) and r["blinds_done"] == "23")
    P(f"   pairs {an['pairs']} (control also reached exit 23: {an['ctrl_reach23']}; with a swap at 23: {an['swap']}); "
      f"win gains {an['gain']}, losses {an['loss']}, both won {an['both_won']}; flip rate {pct(an['gain'] + an['loss'], an['pairs'])}")
    P(f"   if B1 changes all 113 floor-stop pairs at that flip rate: discordance "
      f"{(an['gain'] + an['loss']) / max(1, an['pairs']) * 113 / 1800:.5f} per pair (an analog, not a measurement of B1)")

    P("Round 27 flip rate per ACTED pair (treatment rr_log has a reroll or a swap at Antes 7-8; played games only):")
    acted = {(c, int(r["seed"])) for c in COPIES for r in W[(c, TRT)]["rr"]
             if int(r["ante"]) >= 7 and (r["kind"] == "reroll" or r["outcome"] == "swap")}
    ag = sum(ps[(c, TRT)][s] == 24 and ps[(c, CTRL)][s] != 24 for c, s in acted)
    al = sum(ps[(c, CTRL)][s] == 24 and ps[(c, TRT)][s] != 24 for c, s in acted)
    nonact_disc = disc - ag - al
    fr = (ag + al) / len(acted)
    P(f"   acted pairs {len(acted)}; discordant among them {ag + al} (gains {ag}, losses {al}); flip rate {fr:.4f}; "
      f"discordant pairs outside the acted set {nonact_disc}")
    d_b1 = fr * 113 / 1800
    P(f"   B1 implied discordance if all 113 floor-stop pairs act and flip at that rate: {fr:.4f} x 113 / 1800 = {d_b1:.5f}")
    P(f"   bound: every floor-stop pair flips -> 113 / 1800 = {113 / 1800:.5f}; only the 85 losses can gain, only the 28 wins can lose")

    P("\nN80 = 7.85 sd^2 / effect^2 (deals; 3 copies per deal). 'x' = effect exceeds discordance (impossible).")
    effs = (0.0015, 0.0020, 0.0025, 0.0050)
    grid = [0.0025, 0.0030, 0.0040, d_b1, 0.0050, 113 / 1800 * 0.20]
    lbl = {d_b1: "R27 acted-pair flip rate x 113/1800", 113 / 1800 * 0.20: "20% of 113/1800, hypothetical"}
    P(f"(a) sd^2 = sd27^2 x d/d27 (sd27^2 {sd ** 2:.6f}, d27 {dfr:.5f}); (b) sd^2 = d/3")
    P("d | (a) sd | (a) N80 at +0.15 / +0.20 / +0.25 / +0.50 pp | (b) sd | (b) N80 at +0.15 / +0.20 / +0.25 / +0.50 pp")
    for d in grid:
        sa2 = sd ** 2 * d / dfr
        sb2 = d / 3
        fa = " / ".join("x" if e > d else f"{7.85 * sa2 / e ** 2:,.0f}" for e in effs)
        fb = " / ".join("x" if e > d else f"{7.85 * sb2 / e ** 2:,.0f}" for e in effs)
        P(f"{d:.5f}{' (' + lbl[d] + ')' if d in lbl else ''} | {sa2 ** 0.5:.4f} | {fa} | {sb2 ** 0.5:.4f} | {fb}")
    P("unit checks: Opus r2 (+0.15 pp, d 0.25%, sd^2 = d/3) "
      f"{7.85 * 0.0025 / 3 / 0.0015 ** 2:,.0f}; (+0.25 pp, d 0.4%) {7.85 * 0.004 / 3 / 0.0025 ** 2:,.0f}; "
      f"Sol r2 (+0.20 pp, d 0.30%) independent {7.85 * 0.003 / 3 / 0.002 ** 2:,.0f}, perfect within-deal correlation "
      f"{7.85 * 0.003 / 0.002 ** 2:,.0f}")

    # ======================================================================================== Q5
    P("\n== Q5. Cost (per-game `seconds` from ckpt records = worker-seconds per game)")
    T = []                     # (machine, source, arm, copy, seed, blinds, won, seconds)
    def take(d, label):
        for f in ckpt_files(d):
            c, arm = file_meta(f)
            for g in iter_ckpt(f):
                plat = "mac" if "macosx" in g["identity"]["engine"]["wheel"] else "linux"
                T.append((plat, label, arm, c, int(g["row"]["seed"]), int(g["row"]["blinds"]), int(g["row"]["won"]), g["seconds"]))
    for d in sorted(glob.glob(os.path.join(A27, "from_mac", "B??_control"))):
        take(d, "r27B_" + os.path.basename(d)[:3])
    for d in sorted(glob.glob(os.path.join(A27, "from_mac", "B??_treatment"))):
        take(d, "r27B_" + os.path.basename(d)[:3])
    take(os.path.join(A27, "from_mac", "panel_LH2RR78AOa4"), "r27panel")
    take(os.path.join(A27, "from_mac", "panel_LH2RRAOa4"), "r27panel")
    take(os.path.join(A27, "out", "identity_linux"), "r27id_linux")
    for d in ("B23_linux_965050", "B24_linux_965100", "B25_linux2_965150", "B26_linux_965200"):
        take(os.path.join(A25, "out", d), "s25_" + d[:3])

    def stat(sel, name):
        v = [t[7] for t in T if sel(t)]
        if not v:
            P(f"   {name}: n 0")
            return float("nan")
        P(f"   {name}: n {len(v)}, mean {mean(v):.1f}, median {st.median(v):.1f}, p90 {q(v, 90):.1f}, sum {sum(v):,.0f}")
        return mean(v)
    groups = [("all", lambda b: True), (">=18", lambda b: b >= 18), (">=21", lambda b: b >= 21), (">=23", lambda b: b >= 23),
              ("<18", lambda b: b < 18)]
    M = {}
    P("Mac, Round 27 Stage B (W=12, chunks 4: 12 processes on 15 cores, full load), by arm and final blinds:")
    for arm in (CTRL, TRT):
        for g, cond in groups:
            M[("macB", arm, g)] = stat(lambda t: t[0] == "mac" and t[1].startswith("r27B") and t[2] == arm and cond(t[5]),
                                       f"{arm} {g}")
    P("Mac, Round 27 panel 100000-100299 (W=12, chunks 12, full games of every deal):")
    for arm in (CTRL, TRT):
        for g, cond in groups:
            M[("macP", arm, g)] = stat(lambda t: t[0] == "mac" and t[1] == "r27panel" and t[2] == arm and cond(t[5]),
                                       f"{arm} {g}")
    P("Mac per-chunk mean s/game (control, treatment):")
    ch = collections.defaultdict(list)
    for t in T:
        if t[1].startswith("r27B"):
            ch[(t[1], t[2])].append(t[7])
    P("   " + "; ".join(f"{k[0][-3:]} {mean(ch[(k[0], CTRL)]):.0f} / {mean(ch[(k[0], TRT)]):.0f}"
                        for k in sorted(ch) if k[1] == CTRL))
    P("Linux, shop25 Stage B chunks B23-B26 (W=8, 6 cells x 10 chunks: 8 processes on 8 cores, full load):")
    for arm in ("LH2RRAOa4", "LH2RAOa4"):
        for g, cond in groups:
            M[("lin25", arm, g)] = stat(lambda t: t[0] == "linux" and t[1].startswith("s25") and t[2] == arm and cond(t[5]),
                                        f"{arm} {g}")
    lc = collections.defaultdict(list)
    for t in T:
        if t[1].startswith("s25"):
            lc[t[1]].append(t[7])
    P("   per-chunk Linux mean s/game (both arms): " + ", ".join(f"{k[4:]} {mean(v):.0f} (n {len(v)})" for k, v in sorted(lc.items())))
    P("Linux, Round 27 identity 968000-968019 copy s1 (W=8 but chunks 1 x 2 arms = 2 processes: LOW load):")
    for arm in (CTRL, TRT):
        for g, cond in groups[:3]:
            M[("linI", arm, g)] = stat(lambda t: t[0] == "linux" and t[1] == "r27id_linux" and t[2] == arm and cond(t[5]),
                                       f"{arm} {g}")
    s_id = sum(t[7] for t in T if t[1] == "r27id_linux")
    P(f"   identity_linux game-seconds {s_id:,.0f}: / 8 = {s_id / 8 / 60:.0f} min, / 2 = {s_id / 2 / 60:.0f} min; "
      f"observed wall 61 min (campaign log 2026-11-20T03:41Z row: 02:37-03:38Z; manifest 10:37:31 -> results 11:38:44 SGT)")
    # wall-time cross-checks
    P("wall-time cross-checks:")
    for name, lab, arm, wall_min, w in (("Mac B01 control", "r27B_B01", CTRL, 21, 12), ("Mac B01 treatment", "r27B_B01", TRT, 12, 12),
                                        ("Mac panel LH2RR78AOa4", "r27panel", TRT, 137, 12),
                                        ("Mac panel LH2RRAOa4", "r27panel", CTRL, 137, 12)):
        s = sum(t[7] for t in T if t[1] == lab and t[2] == arm)
        P(f"   {name}: game-seconds {s:,.0f} / {w} = {s / w / 60:.0f} min vs wall {wall_min} min (campaign log) -> "
          f"factor {wall_min * 60 / (s / w):.2f}")
    for lg in sorted(glob.glob(os.path.join(A25, "logs", "runner_linux_B*.log"))):
        txt = open(lg).read()
        m1 = re.search(r"(\S+)Z chunk (B\d+) start", txt)
        m2 = re.search(r"(\S+)Z chunk B\d+ ended: DONE", txt)
        if not (m1 and m2):
            continue
        import datetime as dt
        t1 = dt.datetime.fromisoformat(m1.group(1))
        t2 = dt.datetime.fromisoformat(m2.group(1))
        o = re.search(r"out (out/\S+)", txt).group(1)
        lab = "s25_" + os.path.basename(o)[:3]
        s = sum(t[7] for t in T if t[1] == lab)
        P(f"   Linux shop25 {os.path.basename(o)}: wall {(t2 - t1).total_seconds() / 60:.0f} min; game-seconds {s:,.0f} / 8 = "
          f"{s / 8 / 60:.0f} min -> factor {(t2 - t1).total_seconds() / (s / 8):.2f}")

    # the exact 113 floor-stop games
    s113 = [sec[(f["c"], f["s"])][0] for f in fl]
    P(f"\nthe 113 floor-stop games as recorded (Mac, treatment): mean {mean(s113):.1f} s, median {st.median(s113):.1f}, "
      f"p90 {q(s113, 90):.1f}, max {max(s113):.1f}, sum {sum(s113):,.0f} s")
    ratio_late = M[("lin25", "LH2RRAOa4", ">=23")] / M[("macB", CTRL, ">=23")]
    ratio_all = M[("lin25", "LH2RRAOa4", "all")] / M[("macB", CTRL, "all")]
    P(f"Linux(W=8, shop25 LH2RRAOa4) / Mac(W=12, R27 control LH2RRAOa4) s/game: games >= 23 blinds {ratio_late:.2f}, all games {ratio_all:.2f}")
    lin_late = M[("lin25", "LH2RRAOa4", ">=23")]
    est_a = sum(s113) * ratio_late
    for name, per_pair in (("scaled from the 113 Mac seconds x ratio", est_a / 113),
                           ("Linux shop25 LH2RRAOa4 games >= 23 blinds mean", lin_late)):
        g = 226 * per_pair
        P(f"(i) Linux replay, 113 B1 + 113 unchanged-RR78 reruns = 226 whole games at {per_pair:.0f} s ({name}): "
          f"{g:,.0f} game-s / 8 workers = {g / 8 / 3600:.2f} h, x 1.05 overhead = {g / 8 / 3600 * 1.05:.2f} h")
    P(f"   longest single game (tail): Mac max {max(s113):.0f} s x {ratio_late:.2f} = {max(s113) * ratio_late / 60:.0f} min on Linux")
    P(f"   Mac alternative (W=12, x1.10): {226 * mean(s113) / 12 / 3600 * 1.10:.2f} h")

    sB = sum(t[7] for t in T if t[1].startswith("r27B"))
    P(f"   Round 27 Stage B pipeline factor: games 07:10-15:20Z = 490 min wall (campaign log 15:30:49Z row) vs game-seconds "
      f"{sB:,.0f} / 12 = {sB / 12 / 60:.0f} min -> factor {490 * 60 / (sB / 12):.2f} (includes list commits and pulls between halves)")
    # task granularity: pool.map hands tasks to free workers in order; durations = recorded Mac seconds x Linux ratio
    P("   chunk granularity, simulated (226 games = 113 pairs x 2 arms; 6 jobs = 3 copies x 2 arms; durations = recorded Mac s x "
      f"{ratio_late:.2f}; 8 workers; tasks taken in order):")
    import heapq
    for chunks in (1, 2, 4, 6, 8, 12):
        tasks = []
        for c in COPIES:
            durs = [sec[(f["c"], f["s"])][0] * ratio_late for f in sorted(fl, key=lambda f: f["s"]) if f["c"] == c]
            for _arm in range(2):
                n = len(durs)
                k = max(1, min(chunks, n))
                start = 0
                for j in range(k):
                    size = n // k + (1 if j < n % k else 0)
                    tasks.append(sum(durs[start:start + size]))
                    start += size
        h = [0.0] * 8
        for d in tasks:
            t0 = heapq.heappop(h)
            heapq.heappush(h, t0 + d)
        P(f"      --chunks {chunks}: {len(tasks)} tasks, makespan {max(h) / 3600:.2f} h (ideal {sum(tasks) / 8 / 3600:.2f} h)")

    # (ii) fresh stage per 100 deals
    P("\n(ii) Fresh stage per 100 deals: control = LH2RR78AOa4 on every (copy, deal); treatment B1 only on pairs whose control "
      "floor-stops at exit 23, plus a skip sample")
    trig = len(fl) / 600 * 100
    P(f"   trigger rate: {len(fl)} floor-stop pairs / 600 deals = {trig:.1f} pairs per 100 deals ({pct(len(fl), 1800)} of pairs)")
    skip = 48 / 600 * 100
    P(f"   skip sample: Round 27 used 48 sampled pairs per 600 deals = {skip:.0f} pairs per 100 deals (assumed same rate)")
    mac_all = M[("macP", TRT, "all")]
    mac_late = M[("macB", TRT, ">=23")]
    lin_all = M[("lin25", "LH2RRAOa4", "all")]
    for mach, s_all, s_late, w, ovh in (("Mac", mac_all, mac_late, 12, 1.10), ("Linux", lin_all, lin_late, 8, 1.05)):
        ctrl = 300 * s_all
        trt = trig * s_late + skip * s_all
        P(f"   {mach} (W={w}, x{ovh}): control 300 x {s_all:.0f} = {ctrl:,.0f} s; treatment {trig:.1f} x {s_late:.0f} + {skip:.0f} x {s_all:.0f} "
          f"= {trt:,.0f} s; total {ctrl + trt:,.0f} game-s -> {(ctrl + trt) / w / 3600 * ovh:.2f} h wall per 100 deals")
        for n in (100, 600, 1700, 1960, 2900, 3000):
            P(f"      {n} deals: {(ctrl + trt) / w / 3600 * ovh * n / 100:.1f} h"
              + (f" (at the Round 27 pipeline factor {490 * 60 / (sB / 12):.2f}: {(ctrl + trt) / w / 3600 * (490 * 60 / (sB / 12)) * n / 100:.1f} h)" if mach == "Mac" else ""))
    P(f"   (Mac s/game: control = panel LH2RR78AOa4 all-games mean; treatment = Stage B LH2RR78AOa4 played games >= 23 blinds. "
      f"Linux: shop25 LH2RRAOa4 W=8 means, all games and >= 23 blinds.)")
    P(f"   Round 27 Stage B overall: 2,425 games (1,800 control + 625 treatment) in 8 h 10 min = {2425 / (8 + 10 / 60):.0f} games/h on the Mac")

    # ======================================================================================== Q6
    P("\n== Q6. Deal numbers >= 950000 in committed text (git grep over refs; csv/jsonl/json/gz/html data files excluded)")
    refs = ["HEAD", "main", "jackdaw-rust-upgrade", "origin/jackdaw-rust-upgrade", "round27", "shop26-run", "shop26-build",
            "joker-order-training-plan"]
    hits = collections.defaultdict(set)    # block (1000) -> {(ref, file)}
    nums = collections.defaultdict(set)
    for ref in refs:
        subprocess.run(["git", "-C", ROOT, "rev-parse", "--verify", ref], capture_output=True, check=True)
        res = subprocess.run(["git", "-C", ROOT, "grep", "-I", "-ohE", r"\b9[5-9][0-9]{4}\b", ref, "--",
                              "notes", "scripts", "tests", "README.md", "AGENTS.md", "data/*/README.md",
                              ":(exclude)*.csv", ":(exclude)*.jsonl", ":(exclude)*.json", ":(exclude)*.gz",
                              ":(exclude)*.html", ":(exclude)*.tsv.gz"], capture_output=True, text=True)
        assert res.returncode in (0, 1) and not res.stderr.strip(), (ref, res.returncode, res.stderr[:300])
        outp = res.stdout
        P(f"   ref {ref}: {len(outp.split())} matches")
        for x in outp.split():
            n = int(x.split(":")[-1])
            nums[n // 1000].add(n)
            hits[n // 1000].add(ref)
    P("1000-block: distinct numbers seen (refs)")
    for b in sorted(hits):
        v = sorted(nums[b])
        show = ", ".join(map(str, v[:6])) + (f", ... ({len(v)} distinct)" if len(v) > 6 else "")
        P(f"   {b * 1000}-{b * 1000 + 999}: {show}")
    P("recorded games in data/*/per_seed.csv with seed >= 950000, by 1000-block (distinct seeds):")
    seen = collections.defaultdict(set)
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "*", "per_seed.csv"))):
        for r in rd(f):
            n = int(r["seed"])
            if n >= 950000:
                seen[(os.path.basename(os.path.dirname(f)), n // 1000)].add(n)
    for (ds, b), v in sorted(seen.items(), key=lambda x: (x[0][1], x[0][0])):
        P(f"   {ds}: {min(v)}-{max(v)} ({len(v)} seeds)")
    guards = {"SHOP20_RESERVED": [(951000, 951799)], "SHOP21_BLOCKS": [(933150, 933299), (952000, 952999)],
              "SHOP22_BLOCKS": [(961100, 961249), (962000, 962999)], "SHOP25_BLOCKS": [(963100, 963249), (964000, 965249)],
              "ROUND27_BLOCKS": [(964000, 965249), (966000, 967999), (968000, 968059)],
              "voucher_rule.RESERVED": [(950000, 950999), (970000, 971999)], "round24_replay.ALLOW": [(952000, 952449)],
              "shop26_stage_b.STAGE_B_DEALS": [(922000, 929999), (972000, 972029)]}
    # confirm the guard tuples from the code
    src = open(os.path.join(ROOT, "scripts/rust_scripted_shop.py")).read()
    for name in ("SHOP20_RESERVED", "SHOP21_BLOCKS", "SHOP22_BLOCKS", "SHOP25_BLOCKS", "ROUND27_BLOCKS"):
        m = re.search(rf"^{name} = (.*)$", src, re.M)
        P(f"   code {name} = {m.group(1).split('#')[0].strip() if m else 'NOT FOUND'}")
    for mod, name in (("voucher_rule.py", "RESERVED"), ("round24_replay.py", "ALLOW"), ("shop26_stage_b.py", "STAGE_B_DEALS")):
        p = os.path.join(ROOT, "scripts", mod)
        m = re.search(rf"^{name}\s*=\s*(.*)$", open(p).read(), re.M) if os.path.exists(p) else None
        P(f"   code {mod} {name} = {m.group(1).strip() if m else 'NOT FOUND'}")
    for lo, hi, what in ((977000, 979999, "proposed fresh block"), (976200, 976219, "proposed smoke block"),
                         (980000, 982999, "alternative block")):
        inside = sorted(n for b in range(lo // 1000, hi // 1000 + 1) for n in nums.get(b, ()) if lo <= n <= hi)
        g = [k for k, L in guards.items() for (a, z) in L if not (z < lo or a > hi)]
        P(f"   {what} {lo}-{hi}: committed-text numbers inside {inside or 'none'}; guard overlaps {g or 'none'}")

    P("unfiltered check (every file type, whole tree, every ref) for the proposed blocks:")
    pat = r"\b(97[7-9][0-9]{3}|9762[01][0-9]|98[0-2][0-9]{3})\b"
    for ref in refs:
        res = subprocess.run(["git", "-C", ROOT, "grep", "-I", "-lE", pat, ref], capture_output=True, text=True)
        assert res.returncode in (0, 1), (ref, res.stderr[:300])
        files = [x.split(":", 1)[1] for x in res.stdout.split()]
        P(f"   {ref}: {len(files)} files: {', '.join(files[:12])}{' ...' if len(files) > 12 else ''}")
    addendum(W, raw, sec)
    with open(os.path.join(HERE, "data_facts.out"), "w") as fh:
        fh.write(_out.getvalue())


# =====================================================================================================================
# Addendum (21 Nov 2026): Round 27 Stage A pool (LH2RR78AOa4 on spent deals 964000-965249, Mac, build 2342c2b9f),
# its control = shop25's recorded LH2RRAOa4 games (data/shop25_rr_964000), and the combined 353-fork pool.
# =====================================================================================================================
SA_DIR = os.path.join(A27, "from_mac", "stageA_treatment")
SA_LIST = os.path.join(ROOT, "notes/decisions/rust_port/round27/stageA/stageA_treatment.txt")
S25 = os.path.join(ROOT, "data/shop25_rr_964000/shop_baseline")
SA_DEALS = range(964000, 965250)
TSV_COLS = ["copy", "deal", "chunk", "fill_source", "raw_file", "final_blinds", "won", "ctrl_won", "boss_key", "boss_outcome",
            "boss_chips", "boss_target", "chips_over_target", "k0_dollars", "cash_at_stop", "firing_evaluations",
            "firing_rerolls", "headroom_to_5", "last_rr_price", "next_price", "agent_paid_rerolls_this_visit", "floor",
            "inel_reserve_last", "inel_reserve_any_eval", "last_outcome", "held_bull", "held_bootstraps", "n_jokers", "slots",
            "free_slot", "b1_looks_0floor", "b1_cash_after_looks", "game_seconds_mac", "raw_row_match"]


def _i(x):
    return int(x) if x not in ("", None) else 0


def pool_report(name, pool, deals):
    """pool[c]: runs {seed: (blinds, won)} for the treatment WORLD, ctrl {seed: (blinds, won)}, boss {seed: blind-24 row},
    rr [rows], events {seed: [rows]}, ao {(seed, visit): row}, played set, raw_file {seed}, secs {seed}, chunk {seed},
    match {seed: bool or None}. Returns the floor-stop records and the per-firing summaries."""
    P(f"\n--- {name}: exit-23 firings (last eval row per (copy, deal, visit) at blinds_done 23)")
    fir = {}
    for c in COPIES:
        g = collections.defaultdict(list)
        for r in pool[c]["rr"]:
            if _i(r["blinds_done"]) == 23:
                g[_i(r["seed"])].append(r)
        for s_, L in g.items():
            ev = [r for r in L if r["kind"] == "eval"]
            rr = [r for r in L if r["kind"] == "reroll"]
            assert {_i(r["visit"]) for r in L} == {23}
            last = ev[-1]
            assert len(rr) == _i(last["firing_rerolls"]) and all(str(r["firing_stop"]) == str(last["firing_stop"]) for r in L)
            fir[(c, s_)] = {"c": c, "s": s_, "last": last, "first": ev[0], "ev": ev, "rr": rr}
    reach = {(c, s_) for c in COPIES for s_, (b, w) in pool[c]["runs"].items() if b >= 23}
    P(f"games reaching exit 23 {len(reach)}; with an exit-23 firing {len(reach & set(fir))}; firings outside {len(set(fir) - reach)}; "
      f"firing games played {sum(fir_k[1] in pool[fir_k[0]]['played'] for fir_k in fir)} of {len(fir)}")
    stops = collections.Counter((str(f["last"]["firing_stop"]), f["c"]) for f in fir.values())
    for r_ in sorted({k[0] for k in stops}):
        L = [f for f in fir.values() if str(f["last"]["firing_stop"]) == r_]
        P(f"   {r_}: " + "/".join(str(stops[(r_, c)]) for c in COPIES) + f" = {len(L)}; won "
          f"{sum(pool[f['c']]['runs'][f['s']][1] for f in L)}; last outcome {dict(collections.Counter(str(f['last']['outcome']) for f in L))}; "
          f"k of last eval {dict(collections.Counter(_i(f['last']['k']) for f in L))}; Bull/Bootstraps held "
          f"{sum(_i(f['last']['held_bull']) + _i(f['last']['held_bootstraps']) > 0 for f in L)}; cash median "
          f"{q([_i(f['last']['dollars']) for f in L], 50):.0f}")
    P(f"   firings by copy {[sum(f['c'] == c for f in fir.values()) for c in COPIES]} = {len(fir)}; exit-23 RR reroll rows "
      f"{sum(len(f['rr']) for f in fir.values())}")
    # prices and floor condition
    pchk = collections.Counter()
    for (c, s_), f in fir.items():
        evs = pool[c]["events"][s_]
        paid = free = k = 0
        for e in evs:
            if e["phase"] == "shop" and e["action"] == "Reroll" and e["rule"] == "":
                if _i(e["cost"]) > 0:
                    paid += 1
                else:
                    free += 1
            if e["phase"] == "shop" and e["action"] == "NextRound" and e["rule"] == "":
                k += 1
                if k == 23:
                    break
                paid = free = 0
        ao = pool[c]["ao"].get((s_, 23))
        keys = [x.split("/")[0] for x in ao["board_before"].split()] if ao else []
        chaos = "j_chaos" in keys
        f["credit"] = "j_credit_card" in keys
        p0 = 0 if (chaos and free == 0) else 5 + paid
        f.update(p0=p0, paid=paid, chaos=chaos)
        if f["rr"]:
            pchk["n"] += 1
            pchk["eq"] += _i(f["rr"][0]["price"]) == p0
            lp = _i(f["rr"][-1]["price"])
            f["last_price"], f["next_price"] = lp, (lp + 1 if lp > 0 else 5 + paid)
            f["floor_v"], f["icap"] = _i(f["rr"][-1]["floor"]), _i(f["rr"][-1]["interest_cap"])
        else:
            f["last_price"], f["next_price"], f["floor_v"], f["icap"] = None, p0, 25, None
    fl = sorted((f for f in fir.values() if str(f["last"]["firing_stop"]) == "floor"), key=lambda f: (f["c"], f["s"]))
    P(f"price check: derived pre-firing price == first RR price on {pchk['eq']} of {pchk['n']} firings with a reroll; "
      f"floor condition cash - next price < floor on {sum(_i(f['last']['dollars']) - f['next_price'] < f['floor_v'] for f in fl)} of {len(fl)}; "
      f"interest_cap on floor stops' reroll rows {dict(collections.Counter(f['icap'] for f in fl))}; Chaos {sum(f['chaos'] for f in fl)}; "
      f"Credit Card held at exit 23: floor stops {sum(f['credit'] for f in fl)}, all firings {sum(f['credit'] for f in fir.values())}")
    deals_ = {f["s"] for f in fl}
    won = sum(pool[f["c"]]["runs"][f["s"]][1] for f in fl)
    P(f"floor stops {len(fl)} (by copy {[sum(f['c'] == c for f in fl) for c in COPIES]}) on {len(deals_)} deals "
      f"({dict(sorted(collections.Counter(collections.Counter(f['s'] for f in fl).values()).items()))} copies per deal); "
      f"won {won}, lost {len(fl) - won}; played {sum(f['s'] in pool[f['c']]['played'] for f in fl)}; raw rows match "
      f"{sum(bool(pool[f['c']]['match'].get(f['s'])) for f in fl)}")
    cw = sum(pool[f["c"]]["ctrl"][f["s"]][1] for f in fl)
    P(f"   control won {cw}; T won & C lost {sum(pool[f['c']]['runs'][f['s']][1] and not pool[f['c']]['ctrl'][f['s']][1] for f in fl)}, "
      f"T lost & C won {sum(pool[f['c']]['ctrl'][f['s']][1] and not pool[f['c']]['runs'][f['s']][1] for f in fl)}")
    P(f"   Bull/Bootstraps held (first or last eval): {sum(_i(f['last']['held_bull']) + _i(f['last']['held_bootstraps']) + _i(f['first']['held_bull']) + _i(f['first']['held_bootstraps']) > 0 for f in fl)}; "
      f"jokers/slots {dict(sorted(collections.Counter((_i(f['last']['n_jokers']), _i(f['last']['slots'])) for f in fl).items()))}; "
      f"free slot {sum(_i(f['last']['n_jokers']) < _i(f['last']['slots']) for f in fl)}; last outcome "
      f"{dict(collections.Counter(str(f['last']['outcome']) for f in fl))}")
    cash = sorted(_i(f["last"]["dollars"]) for f in fl)
    P(f"   cash at stop: min {cash[0]}, q25 {q(cash, 25):.0f}, median {q(cash, 50):.0f}, q75 {q(cash, 75):.0f}, max {cash[-1]}, "
      f"mean {mean(cash):.1f}; below $25: {sum(x < 25 for x in cash)}; at firing start median {q([_i(f['first']['dollars']) for f in fl], 50):.0f}")
    P(f"   RR rerolls used {dict(sorted(collections.Counter(_i(f['last']['firing_rerolls']) for f in fl).items()))}; next price "
      f"{dict(sorted(collections.Counter(f['next_price'] for f in fl).items()))}")
    for f in fl:
        f["looks"], f["left"] = looks(_i(f["last"]["dollars"]), f["next_price"], _i(f["last"]["firing_rerolls"]))
        b = pool[f["c"]]["boss"][f["s"]]
        f["boss"], f["ratio"] = b["blind_key"], _i(b["chips"]) / _i(b["target"])
        f["won"], f["ctrl_won"] = pool[f["c"]]["runs"][f["s"]][1], pool[f["c"]]["ctrl"][f["s"]][1]
        assert (b["outcome"] == "beaten") == bool(f["won"]), (f["c"], f["s"])
    lk = [f["looks"] for f in fl]
    P(f"   B1 looks ($0 floor, cap 5): {dict(sorted(collections.Counter(lk).items()))}, mean {mean(lk):.2f}; cash left median "
      f"{q([f['left'] for f in fl], 50):.0f}; keeping >= $6: mean "
      f"{mean([looks(_i(f['last']['dollars']), f['next_price'], _i(f['last']['firing_rerolls']), floor=6)[0] for f in fl]):.2f}")
    ir = [f for f in fl if _i(f["last"]["inel_reserve"]) > 0]
    P(f"   inel_reserve > 0 on the last eval {len(ir)} (any eval {sum(any(_i(e['inel_reserve']) > 0 for e in f['ev']) for f in fl)}); "
      f"won {sum(f['won'] for f in ir)}")
    P("   boss | stops | lost | won | losses' ratio q25/med/q75 | losses >= 0.5 | >= 0.75")
    for b in sorted({f["boss"] for f in fl}, key=lambda b: -sum(f["boss"] == b for f in fl)) + ["ALL"]:
        L = [f for f in fl if b == "ALL" or f["boss"] == b]
        lo = sorted(f["ratio"] for f in L if not f["won"])
        P(f"   {b} | {len(L)} | {len(lo)} | {len(L) - len(lo)} | {q(lo, 25):.2f}/{q(lo, 50):.2f}/{q(lo, 75):.2f} | "
          f"{sum(r >= 0.5 for r in lo)} | {sum(r >= 0.75 for r in lo)}")
    return fl, fir


def write_tsv(path, fl, pool, raw_source):
    with open(path, "w") as fh:
        fh.write("\t".join(TSV_COLS + ["raw_source"]) + "\n")
        for f in fl:
            c, s_ = f["c"], f["s"]
            last = f["last"]
            b = pool[c]["boss"][s_]
            row = [c, s_, pool[c]["chunk"].get(s_, ""), "played" if s_ in pool[c]["played"] else "control_fill",
                   pool[c]["raw_file"].get(s_, ""), pool[c]["runs"][s_][0], int(f["won"]), int(f["ctrl_won"]), b["blind_key"],
                   b["outcome"], b["chips"], b["target"], f"{f['ratio']:.4f}", f["first"]["dollars"], last["dollars"],
                   last["firing_evaluations"], last["firing_rerolls"], CAP - _i(last["firing_rerolls"]),
                   "" if f["last_price"] is None else f["last_price"], f["next_price"], f["paid"], f["floor_v"],
                   last["inel_reserve"], int(any(_i(e["inel_reserve"]) > 0 for e in f["ev"])), last["outcome"],
                   last["held_bull"], last["held_bootstraps"], last["n_jokers"], last["slots"],
                   int(_i(last["n_jokers"]) < _i(last["slots"])), f["looks"], f["left"],
                   f"{pool[c]['secs'].get(s_, float('nan')):.1f}", int(bool(pool[c]["match"].get(s_))), raw_source]
            fh.write("\t".join(map(str, row)) + "\n")


def addendum(W, raw, sec):
    P("\n\n== Addendum (21 Nov 2026): Round 27 Stage A pool (deals 964000-965249) and the combined pool")
    # ---- Stage B as a pool (validates pool_report against the main sections)
    poolB = {}
    for c in COPIES:
        T_ = W[(c, TRT)]
        ev = collections.defaultdict(list)
        for e in T_["events"]:
            ev[int(e["seed"])].append(e)
        poolB[c] = {"runs": {s_: (int(r["blinds"]), int(r["won"])) for s_, r in T_["runs"].items()},
                    "ctrl": {s_: (int(r["blinds"]), int(r["won"])) for s_, r in W[(c, CTRL)]["runs"].items()},
                    "boss": T_["boss"], "rr": T_["rr"], "events": ev, "ao": T_["ao"],
                    "played": {s_ for s_, r in T_["fill"].items() if r["source"] == "played"},
                    "raw_file": {s_: raw[(cc, s_)] for (cc, s_) in raw if cc == c},
                    "secs": {s_: sec[(cc, s_)][0] for (cc, s_) in sec if cc == c},
                    "chunk": {s_: r["chunk"] for s_, r in T_["fill"].items()},
                    "match": {s_: True for s_, r in T_["fill"].items() if r["source"] == "played"}}   # checked in Q1 (198 of 198)
    flB, firB = pool_report("Stage B (check: must equal sections Q1-Q3)", poolB, DEALS)
    assert len(flB) == 113 and len(firB) == 198

    # ---- Stage A raw
    P("\nStage A inputs: results.json (primary) and ckpt/ (file mapping, seconds, row check)")
    lst = collections.defaultdict(set)
    for line in open(SA_LIST):
        if line.strip():
            a, d = line.split()
            lst[int(a.split("_s")[1][0])].add(int(d))
    P(f"list {SA_LIST.split(ROOT + '/')[1]}: {[len(lst[c]) for c in COPIES]} pairs")
    with open(os.path.join(SA_DIR, "results.json")) as fh:
        R = json.load(fh)
    P(f"results.json: seed_offset {R.get('seed_offset')}, deal_list_sha256 {str(R.get('deal_list_sha256'))[:16]}..., cells "
      f"{[(x['agent'], x['arm'], len(x['rows'])) for x in R['results']]}")
    ck = {}
    for f in ckpt_files(SA_DIR):
        c, arm = file_meta(f)
        for g in iter_ckpt(f):
            s_ = int(g["row"]["seed"])
            assert (c, s_) not in ck
            r23 = [r for r in g["rr_log"] if int(r["blinds_done"]) == 23]
            ck[(c, s_)] = (os.path.relpath(f, HOME), g["seconds"], int(g["row"]["blinds"]), int(g["row"]["won"]), r23,
                           "macosx" in g["identity"]["engine"]["wheel"])
    P(f"ckpt games {len(ck)}; all Mac wheel: {all(v[5] for v in ck.values())}")
    poolA = {}
    for x in R["results"]:
        c = int(x["agent"].split("_s")[1][0])
        assert x["arm"] == TRT
        rows = {int(r["seed"]): r for r in x["rows"]}
        assert set(rows) == lst[c], c
        ctrl = {int(r["seed"]): (int(r["blinds"]), int(r["won"])) for r in rd(os.path.join(S25, f"shop13c_s{c}+ov2+shopLH2RRAOa4", "runs.csv"))}
        assert sorted(ctrl) == list(SA_DEALS)
        world = dict(ctrl)
        for s_, r in rows.items():
            world[s_] = (int(r["blinds"]), int(r["won"]))
            assert (int(r["blinds"]) == 24) == (int(r["won"]) == 1)
        boss = {}
        for b in x["blinds"]:
            if int(b["blind_no"]) == 24:
                boss[int(b["seed"])] = b
        ev = collections.defaultdict(list)
        for e in x["events"]:
            ev[int(e["seed"])].append(e)
        ao = {(int(a["seed"]), int(a["visit"])): a for a in x["ao_log"]}
        rr = x["rr_log"]
        # raw row check: results.json exit-23 rows == ckpt exit-23 rows
        by = collections.defaultdict(list)
        for r in rr:
            if int(r["blinds_done"]) == 23:
                by[int(r["seed"])].append(r)
        match = {s_: by[s_] == ck[(c, s_)][4] for s_ in rows}
        poolA[c] = {"runs": world, "ctrl": ctrl, "boss": boss, "rr": rr, "events": ev, "ao": ao, "played": set(rows),
                    "raw_file": {s_: ck[(c, s_)][0] for s_ in rows}, "secs": {s_: ck[(c, s_)][1] for s_ in rows},
                    "chunk": {s_: "stageA" for s_ in rows}, "match": match}
        assert all(ck[(c, s_)][2] == world[s_][0] and ck[(c, s_)][3] == world[s_][1] for s_ in rows)
        vou = sum(1 for e in x["events"] if e["set"] == "Voucher" or "Voucher" in e["action"])
        el = {s_ for s_, (b, w) in ctrl.items() if b >= 18}
        skip = lst[c] - el
        P(f"copy {c}: played {len(rows)} = eligible (control blinds >= 18) {len(el & lst[c])} of {len(el)} + skip {len(skip)} "
          f"(skip control blinds {dict(sorted(collections.Counter(ctrl[s_][0] for s_ in skip).items()))}); eligible not played "
          f"{len(el - lst[c])}; control games reaching exit 23 not played {sum(1 for s_, (b, w) in ctrl.items() if b >= 23 and s_ not in lst[c])}; "
          f"skip games equal to control (blinds, won) {sum(world[s_] == ctrl[s_] for s_ in skip)} of {len(skip)}; voucher events {vou}")
    P("   (an unplayed pair has control blinds < 18, so RR78 never reaches an Ante 7-8 exit there and the game equals the control)")
    wA = {arm: 0 for arm in ("C", "T")}
    for c in COPIES:
        wA["C"] += sum(w for b, w in poolA[c]["ctrl"].values())
        wA["T"] += sum(w for b, w in poolA[c]["runs"].values())
    P(f"Stage A wins over 3,750 (copy, deal) pairs: control {wA['C']}, treatment world {wA['T']}")
    flA, firA = pool_report("Stage A (964000-965249)", poolA, SA_DEALS)
    write_tsv(os.path.join(HERE, "floor_stops_stageA.tsv"), flA, poolA,
              os.path.relpath(os.path.join(SA_DIR, "results.json"), HOME))
    P(f"wrote floor_stops_stageA.tsv ({len(flA)} rows)")
    sA = [poolA[f["c"]]["secs"][f["s"]] for f in flA]
    P(f"Stage A floor-stop games' Mac seconds: mean {mean(sA):.1f}, median {st.median(sA):.1f} (the Mac also ran another owner "
      f"job during Stage A: campaign log 2026-11-20T06:33Z row, 126.5-147.4 s per game by copy)")

    # ---- combined
    fl = flA + flB
    P(f"\n--- Combined pool: {len(fl)} floor-stop forks (Stage A {len(flA)} + Stage B {len(flB)}) on "
      f"{len({('A', f['s']) for f in flA}) + len({('B', f['s']) for f in flB})} deals; won {sum(f['won'] for f in fl)}, "
      f"lost {sum(not f['won'] for f in fl)}")
    cash = sorted(_i(f["last"]["dollars"]) for f in fl)
    P(f"   cash at stop median {q(cash, 50):.0f} (q25 {q(cash, 25):.0f}, q75 {q(cash, 75):.0f}); looks "
      f"{dict(sorted(collections.Counter(f['looks'] for f in fl).items()))}, mean {mean([f['looks'] for f in fl]):.2f}; "
      f"inel_reserve > 0 {sum(_i(f['last']['inel_reserve']) > 0 for f in fl)}; Bull/Bootstraps 0: "
      f"{all(_i(f['last']['held_bull']) + _i(f['last']['held_bootstraps']) == 0 for f in fl)}; free slots "
      f"{sum(_i(f['last']['n_jokers']) < _i(f['last']['slots']) for f in fl)}")
    P("   boss | stops | lost | won | losses' median ratio | losses >= 0.5 | >= 0.75")
    for b in sorted({f["boss"] for f in fl}, key=lambda b: -sum(f["boss"] == b for f in fl)) + ["ALL"]:
        L = [f for f in fl if b == "ALL" or f["boss"] == b]
        lo = sorted(f["ratio"] for f in L if not f["won"])
        P(f"   {b} | {len(L)} | {len(lo)} | {len(L) - len(lo)} | {q(lo, 50):.2f} | {sum(r >= 0.5 for r in lo)} | "
          f"{sum(r >= 0.75 for r in lo)}")
    allfir = list(firA.values()) + list(firB.values())
    P(f"   all exit-23 firings {len(allfir)}: stops {dict(collections.Counter(str(f['last']['firing_stop']) for f in allfir))}")

    # ---- sizing analog
    P("\n--- Per-deal win-difference analog (treatment world - control, mean of 3 copies)")
    tot = {}
    for name, pool, deals in (("Stage A", poolA, SA_DEALS), ("Stage B", poolB, DEALS)):
        dd, gain, loss = [], 0, 0
        acted = {(c, _i(r["seed"])) for c in COPIES for r in pool[c]["rr"]
                 if _i(r["ante"]) >= 7 and (r["kind"] == "reroll" or str(r["outcome"]) == "swap")}
        ag = al = 0
        for s_ in deals:
            x = 0
            for c in COPIES:
                wt, wc = pool[c]["runs"][s_][1], pool[c]["ctrl"][s_][1]
                gain += wt and not wc
                loss += wc and not wt
                x += wt - wc
                if (c, s_) in acted:
                    ag += wt and not wc
                    al += wc and not wt
            dd.append(x / 3)
        dd = np.array(dd)
        n = len(deals)
        d = (gain + loss) / (3 * n)
        sd = float(np.std(dd, ddof=1))
        tot[name] = (dd, gain, loss, len(acted), ag, al)
        P(f"   {name}: deals {n}; discordant {gain + loss} (gains {gain}, losses {loss}); d {d:.5f}; mean {100 * dd.mean():+.3f} pp; "
          f"sd {sd:.5f}; clustering sd^2/(d/3) {sd ** 2 / (d / 3):.2f}; acted pairs {len(acted)}, discordant among them "
          f"{ag + al} (flip rate {(ag + al) / len(acted):.4f})")
    dd = np.concatenate([tot["Stage A"][0], tot["Stage B"][0]])
    disc = sum(tot[k][1] + tot[k][2] for k in tot)
    nact = sum(tot[k][3] for k in tot)
    dact = sum(tot[k][4] + tot[k][5] for k in tot)
    n = len(dd)
    d = disc / (3 * n)
    sd = float(np.std(dd, ddof=1))
    clus = sd ** 2 / (d / 3)
    fr = dact / nact
    trig = len(fl) / (3 * n)
    dB1 = fr * trig
    P(f"   combined: deals {n}; discordant {disc}; d {d:.5f}; sd {sd:.5f}; clustering {clus:.2f}; acted {nact}, discordant among "
      f"them {dact}, flip rate {fr:.4f}; trigger rate (floor stops per pair) {len(fl)}/{3 * n} = {trig:.4f}")
    P(f"   B1 implied discordance = flip rate x trigger rate = {dB1:.5f}")
    effs = (0.0015, 0.0020, 0.0025, 0.0050)
    for lbl_, s2 in (("(a) sd^2 = clustering x d/3", clus * dB1 / 3), ("(b) sd^2 = d/3", dB1 / 3)):
        P(f"   {lbl_}: N80 at +0.15 / +0.20 / +0.25 / +0.50 pp = " +
          " / ".join("x" if e > dB1 else f"{7.85 * s2 / e ** 2:,.0f}" for e in effs))

    # ---- deal blocks against every ref after a fetch
    P("\n--- Proposed blocks against every local branch and origin ref (whole tree, every file type)")
    refs = subprocess.run(["git", "-C", ROOT, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes/origin"],
                          capture_output=True, text=True, check=True).stdout.split()
    pat = r"\b(97[7-9][0-9]{3}|9762[01][0-9])\b"
    files = collections.Counter()
    tsvhits = []
    for ref in refs:
        if ref == "origin":
            continue
        res = subprocess.run(["git", "-C", ROOT, "grep", "-I", "-lE", pat, ref], capture_output=True, text=True)
        assert res.returncode in (0, 1), (ref, res.stderr[:300])
        for x in res.stdout.split():
            files[x.split(":", 1)[1]] += 1
        t = subprocess.run(["git", "-C", ROOT, "grep", "-hoE", r".{0,60}\b(97[7-9][0-9]{3}|9762[01][0-9])\b.{0,30}", ref, "--",
                            "notes/decisions/jackdaw_rust_upgrade_campaign.tsv", "notes/decisions/handoff.md"],
                           capture_output=True, text=True)
        tsvhits += [(ref, h) for h in t.stdout.splitlines()]
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "origin/jackdaw-rust-upgrade"], capture_output=True, text=True).stdout.strip()
    P(f"   refs searched {len(refs)} (origin/jackdaw-rust-upgrade at {head}); files with a number in 977000-979999 or 976200-976219:")
    for f_, k in sorted(files.items()):
        P(f"      {f_} ({k} refs)")
    P(f"   matches in the campaign log or handoff on any ref: {len(tsvhits)}" + "".join(f"\n      {r}: {h}" for r, h in tsvhits[:10]))


if __name__ == "__main__":
    main()
