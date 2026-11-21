"""Round 29 (LHF: LH v2 plays the face-down-card boss blinds at Antes 4-7) data and cost facts.

Read-only, stdlib only, one process, no games.
Usage: nice -n 19 ~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round29/facts/data_facts.py
Writes data_facts.out beside this script (stdout gets the same text).

Baseline arm: LH2RR78AOa4 (shop13c_s1-s3 finals +ov2, greedy). Three baseline worlds, kept apart, pooled only in a last
column:
- "966": Round 27 Stage B, deals 966000-966599, the filled LH2RR78AOa4 folders of data/round27_rr78_966000 (625 played
  + 1,175 control-filled games; fill.csv; the fill rule is the README's).
- "964": deals 964000-965249. Round 27 Stage A played LH2RR78AOa4 on the 1,148 eligible pairs (control game had an
  agent shop exit at Ante 7 or 8; round27/facts/stageA_pairs.tsv) plus 30 skip-check pairs
  (archive/round27/from_mac/stageA_treatment/ckpt). Every other pair is shop25's recorded LH2RRAOa4 game
  (data/shop25_rr_964000), which equals LH2RR78AOa4 because the arms first differ at an Ante 7 shop.
- "panel": the 300-seed panel 100000-100299, data/jackdaw_0.2.3/shop_baseline/shop13c_s*+ov2+shopLH2RR78AOa4.

Definitions:
- F boss: bl_wheel, bl_house, bl_mark, bl_fish. Hard boss: bl_wall, bl_needle, bl_water. "Other" = boss rows that are
  neither F nor hard (Opus r1's comparison group). A boss fight = a blinds row with slot == Boss.
- A fight is lost when outcome != beaten. Plays and discards = hands_played + discards_used of that row.
- LH rows of a fight = lh_decisions rows (lh_log in ckpt) with the same seed, ante and blind_key.
- Pair = (copy, deal). F pair = a pair with at least one F fight at Ante >= 4. First F fight = its lowest-ante F fight at
  Ante >= 4.
- Worker-seconds per game = the ckpt record's `seconds` (one game on one worker process).
"""
import collections
import csv
import datetime as dt
import glob
import gzip
import io
import json
import math
import os
import re
import statistics as st
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
HOME = os.path.expanduser("~/personal_projects/balatro_rl")
A27 = os.path.join(HOME, "archive/round27")
A28 = os.path.join(HOME, "archive/round28")
A25 = os.path.join(HOME, "archive/shop25")
D966 = os.path.join(ROOT, "data/round27_rr78_966000")
D964 = os.path.join(ROOT, "data/shop25_rr_964000")
DPAN = os.path.join(ROOT, "data/jackdaw_0.2.3")
D951 = os.path.join(ROOT, "data/shop20_lh4_951000")
BASE, RR, R = "LH2RR78AOa4", "LH2RRAOa4", "LH2RAOa4"
F = ("bl_wheel", "bl_house", "bl_mark", "bl_fish")
HARD = ("bl_wall", "bl_needle", "bl_water")
ANTES = (4, 5, 6, 7)
COPIES = (1, 2, 3)
BLOCKS = ("966", "964", "panel")
DEALS = {"966": range(966000, 966600), "964": range(964000, 965250), "panel": range(100000, 100300)}
csv.field_size_limit(sys.maxsize)
_out = io.StringIO()


def P(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    _out.write(s + "\n")


def rd(path):
    if not os.path.exists(path) and os.path.exists(path + ".gz"):
        path += ".gz"
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        yield from csv.DictReader(f)


def mean(v):
    v = list(v)
    return sum(v) / len(v) if v else float("nan")


def sd(v):
    v = list(v)
    return st.stdev(v) if len(v) > 1 else float("nan")


def q(v, p):
    v = sorted(v)
    if not v:
        return float("nan")
    k = (len(v) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def pearson(x, y):
    if len(x) < 3:
        return float("nan")
    mx, my = mean(x), mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float("nan")


def cell(base, c, arm):
    return os.path.join(base, "shop_baseline", f"shop13c_s{c}+ov2+shop{arm}")


# --------------------------------------------------------------------------------------------- the game record
def new_game(seed, blinds, won, run_sig, seconds=None, src=""):
    return {"s": int(seed), "blinds": int(blinds), "won": int(won), "run_sig": run_sig, "sec": seconds, "src": src,
            "boss": {}, "rows": [], "lh": collections.Counter(), "lh_sec": 0.0, "lh_list": [],
            "vouchers": [], "tags": [], "actions": collections.Counter(), "outcomes": collections.Counter()}


def add_blind(g, b):
    bn, ante, slot = int(b["blind_no"]), int(b["ante"]), str(b["slot"])
    row = (bn, ante, slot, str(b["blind_key"]), str(b["outcome"]), int(b["hands_played"]), int(b["discards_used"]),
           int(float(b["chips"])), int(float(b["target"])))
    g["rows"].append(row)
    g["outcomes"][row[4]] += 1
    if slot == "Boss":
        assert ante not in g["boss"], ("two boss rows at one ante", g["s"], ante)
        g["boss"][ante] = {"key": row[3], "out": row[4], "hp": row[5], "du": row[6], "chips": row[7], "target": row[8]}


def add_lh(g, r):
    sec = float(r["seconds"])
    g["lh"][(int(r["ante"]), str(r["blind_key"]))] += 1
    g["lh_sec"] += sec
    g["lh_list"].append((int(r["ante"]), str(r["blind_key"]), sec, int(r["seeds"])))


def add_event(g, e):
    g["actions"][(str(e["phase"]), str(e["action"]))] += 1
    key = str(e.get("key") or "")
    if key.startswith("v_") or str(e.get("set")) == "Voucher" or e["action"] == "RedeemVoucher":
        g["vouchers"].append(key)
    if key.startswith("tag_"):
        g["tags"].append(key)


def finish(g):
    g["rows"].sort()
    g["sig"] = tuple(g["rows"])
    return g


def load_csv_cell(d):
    """{seed: game} from a recorded data/ cell (runs, blinds, lh_decisions, events)."""
    G = {}
    for r in rd(os.path.join(d, "runs.csv")):
        G[int(r["seed"])] = new_game(r["seed"], r["blinds"], r["won"], (int(r["blinds"]), int(r["steps"]),
                                                                       r["dollars_at_shops"]))
    for b in rd(os.path.join(d, "blinds.csv")):
        add_blind(G[int(b["seed"])], b)
    for r in rd(os.path.join(d, "lh_decisions.csv")):
        add_lh(G[int(r["seed"])], r)
    for e in rd(os.path.join(d, "events.csv")):
        add_event(G[int(e["seed"])], e)
    for g in G.values():
        finish(g)
    return G


def ckpt_files(d):
    return sorted(glob.glob(os.path.join(d, "ckpt", "*.jsonl")) + glob.glob(os.path.join(d, "ckpt", "*.jsonl.gz")))


def file_meta(path):
    b = os.path.basename(path)
    c = int(re.search(r"_s(\d)\+", b).group(1))
    arm = re.search(r"\+ov2_([A-Za-z0-9]+?)(?:_part|\.jsonl)", b).group(1)
    return c, arm


def iter_ckpt(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def load_ckpt(d, full=True):
    """{(copy, arm, seed): game} from a raw out's ckpt records (seconds always; streams when full)."""
    G = {}
    for p in ckpt_files(d):
        c, arm = file_meta(p)
        for rec in iter_ckpt(p):
            r = rec["row"]
            plat = "mac" if "macosx" in rec["identity"]["engine"]["wheel"] else "linux"
            g = new_game(r["seed"], r["blinds"], r["won"], (int(r["blinds"]), int(r["steps"]), str(r["dollars_at_shops"])),
                         rec["seconds"], plat)
            if full:
                for b in rec["blinds"]:
                    add_blind(g, b)
                for x in rec["lh_log"]:
                    add_lh(g, x)
                for e in rec["events"]:
                    add_event(g, e)
            key = (c, arm, int(r["seed"]))
            assert key not in G, ("duplicate game in", d, key)
            G[key] = finish(g)
    return G


def first_f(g):
    a = [an for an in sorted(g["boss"]) if an >= 4 and g["boss"][an]["key"] in F]
    return a[0] if a else None


# --------------------------------------------------------------------------------------------- loading
def load_all():
    L = {}
    P("Loading recorded cells (read-only) ...")
    # 966 block: both arms
    for c in COPIES:
        for arm in (BASE, RR):
            L[("966", c, arm)] = load_csv_cell(cell(D966, c, arm))
        fill = {int(r["seed"]): r["source"] for r in rd(os.path.join(cell(D966, c, BASE), "fill.csv"))}
        for s, g in L[("966", c, BASE)].items():
            g["src"] = fill[s]
    # 964 block: shop25 both arms
    for c in COPIES:
        for arm in (RR, R):
            L[("964s25", c, arm)] = load_csv_cell(cell(D964, c, arm))
    # panel: both arms
    for c in COPIES:
        for arm in (BASE, RR):
            L[("panel", c, arm)] = load_csv_cell(cell(DPAN, c, arm))
    # raw outs
    RAW = {}
    RAW["stageA"] = load_ckpt(os.path.join(A27, "from_mac", "stageA_treatment"))
    RAW["stageA_rerun"] = load_ckpt(os.path.join(A27, "from_mac", "stageA_rerun"))
    RAW["r28_1a"] = load_ckpt(os.path.join(A28, "out", "stage1a"))
    RAW["r28_1b"] = load_ckpt(os.path.join(A28, "out", "stage1b"))
    RAW["B_trt"], RAW["B_ctl"] = {}, {}
    for d in sorted(glob.glob(os.path.join(A27, "from_mac", "B??_treatment"))):
        RAW["B_trt"].update(load_ckpt(d, full=False))
    for d in sorted(glob.glob(os.path.join(A27, "from_mac", "B??_control"))):
        RAW["B_ctl"].update(load_ckpt(d, full=False))
    RAW["panel_base"] = load_ckpt(os.path.join(A27, "from_mac", "panel_LH2RR78AOa4"), full=False)
    RAW["panel_rr"] = load_ckpt(os.path.join(A27, "from_mac", "panel_LH2RRAOa4"), full=False)
    RAW["s25_linux"] = {}
    for d in ("B23_linux_965050", "B24_linux_965100", "B25_linux2_965150", "B26_linux_965200"):
        RAW["s25_linux"].update(load_ckpt(os.path.join(A25, "out", d), full=False))
    return L, RAW


def build_worlds(L, RAW):
    W = {b: {} for b in BLOCKS}
    # 966: filled folders; seconds: played -> treatment ckpt, control_fill -> the control game's ckpt (same game)
    for c in COPIES:
        for s, g in L[("966", c, BASE)].items():
            if g["src"] == "played":
                g["sec"] = RAW["B_trt"][(c, BASE, s)]["sec"]
                assert RAW["B_trt"][(c, BASE, s)]["run_sig"][:2] == g["run_sig"][:2]
            else:
                assert g["src"] == "control_fill", g["src"]
                g["sec"] = RAW["B_ctl"][(c, RR, s)]["sec"]
                assert L[("966", c, RR)][s]["sig"] == g["sig"], ("fill differs from control", c, s)
            W["966"][(c, s)] = g
    # 964: Stage A games for listed pairs, shop25 LH2RRAOa4 otherwise
    elig = set()
    with open(os.path.join(ROOT, "notes/decisions/rust_port/round27/facts/stageA_pairs.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            elig.add((int(r["copy"]), int(r["deal"])))
    played = {(c, s) for (c, arm, s) in RAW["stageA"]}
    chk = {"elig": len(elig), "played": len(played), "skip": 0, "skip_equal": 0, "pre7_equal": 0, "pre7_n": 0}
    assert elig <= played, "an eligible pair has no Stage A game"
    for c in COPIES:
        for s, g25 in L[("964s25", c, RR)].items():
            if (c, s) in played:
                ga = RAW["stageA"][(c, BASE, s)]
                if (c, s) in elig:
                    chk["pre7_n"] += 1
                    pre_a = [r for r in ga["sig"] if r[1] <= 6]
                    pre_b = [r for r in g25["sig"] if r[1] <= 6]
                    chk["pre7_equal"] += pre_a == pre_b
                else:
                    chk["skip"] += 1
                    chk["skip_equal"] += ga["sig"] == g25["sig"] and ga["run_sig"][:2] == g25["run_sig"][:2]
                ga["src"] = "stageA"
                W["964"][(c, s)] = ga
            else:
                g25["src"] = "shop25_fill"
                W["964"][(c, s)] = g25
    assert chk["pre7_equal"] == chk["pre7_n"], chk
    assert chk["skip_equal"] == chk["skip"], chk
    for c in COPIES:
        for s, g in L[("panel", c, BASE)].items():
            g["sec"] = RAW["panel_base"][(c, BASE, s)]["sec"]
            g["src"] = "panel"
            W["panel"][(c, s)] = g
    for b in BLOCKS:
        assert len(W[b]) == 3 * len(DEALS[b]), (b, len(W[b]))
        assert {s for (_, s) in W[b]} == set(DEALS[b]), b
    return W, chk


# --------------------------------------------------------------------------------------------- sections
def q1(W, L):
    P("\n== Q1. F fights reached (baseline LH2RR78AOa4 worlds)")
    P("Q1a. Boss fights at Antes 4-7 by group: fights, lost, loss share, plays+discards (hands, discards), LH rows")
    tot = collections.defaultdict(lambda: collections.Counter())
    for b in BLOCKS + ("pooled",):
        games = [g for bb in BLOCKS for g in W[bb].values()] if b == "pooled" else list(W[b].values())
        P(f"  [{b}] games {len(games)}")
        P(f"    {'ante':>4} {'grp':>5} {'fights':>6} {'lost':>5} {'loss%':>6} {'hands':>6} {'disc':>6} {'pl+d/fight':>10} "
          f"{'LHrows':>6} {'LH/(pl+d)':>9}")
        for ante in ANTES + ("4-7", "5-7"):
            ants = ANTES if ante == "4-7" else (5, 6, 7) if ante == "5-7" else (ante,)
            for grp, cond in (("F", lambda k: k in F), ("other", lambda k: k not in F and k not in HARD),
                              ("hard", lambda k: k in HARD)):
                n = lost = hp = du = lh = 0
                for g in games:
                    for a in ants:
                        x = g["boss"].get(a)
                        if x and cond(x["key"]):
                            n += 1
                            lost += x["out"] != "beaten"
                            hp += x["hp"]
                            du += x["du"]
                            lh += g["lh"][(a, x["key"])]
                if grp == "hard" and ante not in ("4-7",):
                    continue
                P(f"    {str(ante):>4} {grp:>5} {n:>6} {lost:>5} {pct(lost, n):>6} {hp:>6} {du:>6} "
                  f"{(hp + du) / n if n else float('nan'):>10.2f} {lh:>6} {lh / (hp + du) if hp + du else float('nan'):>9.3f}")
        allb = sum(1 for g in games for a in ANTES if a in g["boss"])
        P(f"    all boss fights at Antes 4-7: {allb}")
    P("Q1b. F fights at Antes 4-7 by boss (pooled worlds and per world): fights, lost, loss share, plays+discards per fight")
    for b in BLOCKS + ("pooled",):
        games = [g for bb in BLOCKS for g in W[bb].values()] if b == "pooled" else list(W[b].values())
        parts = []
        for k in F:
            n = lost = pd = 0
            for g in games:
                for a in ANTES:
                    x = g["boss"].get(a)
                    if x and x["key"] == k:
                        n += 1
                        lost += x["out"] != "beaten"
                        pd += x["hp"] + x["du"]
            parts.append(f"{k[3:]} {n} / {lost} ({pct(lost, n)}) {pd / n if n else 0:.2f}")
        P(f"  [{b}] " + "; ".join(parts))
    P("  by boss and ante (pooled): fights / loss share")
    games = [g for bb in BLOCKS for g in W[bb].values()]
    for k in F:
        parts = []
        for a in ANTES:
            v = [g["boss"][a]["out"] != "beaten" for g in games if a in g["boss"] and g["boss"][a]["key"] == k]
            parts.append(f"A{a} {len(v)} / {pct(sum(v), len(v))}")
        P(f"    {k}: " + "; ".join(parts))
    P("Q1c. F pairs (>= 1 F fight at Ante >= 4), deals with >= 1 F pair, first-F-fight ante per pair")
    for b in BLOCKS + ("pooled",):
        bl = BLOCKS if b == "pooled" else (b,)
        pairs = [(bb, k) for bb in bl for k, g in W[bb].items() if first_f(g)]
        deals = {(bb, k[1]) for bb, k in pairs}
        nd = sum(len(DEALS[bb]) for bb in bl)
        fa = collections.Counter(first_f(W[bb][k]) for bb, k in pairs)
        nf = sum(1 for bb in bl for g in W[bb].values() for a in ANTES if a in g["boss"] and g["boss"][a]["key"] in F)
        P(f"  [{b}] pairs {len(pairs)} of {3 * nd} ({pct(len(pairs), 3 * nd)}); deals {len(deals)} of {nd} "
          f"({pct(len(deals), nd)}); F pairs per deal {len(pairs) / nd:.3f}; F fights per pair {nf / len(pairs):.3f}; "
          f"first-F ante " + ", ".join(f"A{a} {fa[a]}" for a in ANTES))
        cnt = collections.Counter()
        for bb in bl:
            for s in DEALS[bb]:
                cnt[sum(1 for c in COPIES if first_f(W[bb][(c, s)]))] += 1
        P(f"      deals by number of F pairs (0-3 copies): " + ", ".join(f"{k}: {cnt[k]}" for k in range(4)))
    P("Q1d. Council cross-checks on the raw cells (not the filled worlds)")
    for c_lab, key in (("shop25 LH2RRAOa4 (data/shop25_rr_964000)", ("964s25", RR)),
                       ("shop25 LH2RAOa4", ("964s25", R))):
        games = [g for c in COPIES for g in L[(key[0], c, key[1])].values()]
        for ants, lab in (((4,), "A4"), ((5, 6, 7), "A5-7")):
            for grp, cond in (("F", lambda k: k in F), ("other", lambda k: k not in F and k not in HARD)):
                xs = [g["boss"][a] for g in games for a in ants if a in g["boss"] and cond(g["boss"][a]["key"])]
                P(f"  {c_lab} {lab} {grp}: {sum(x['out'] != 'beaten' for x in xs)}/{len(xs)}")
        xs = [(g, a) for g in games for a in ANTES if a in g["boss"] and g["boss"][a]["key"] in F]
        P(f"  {c_lab} F fights A4-7 plays+discards {sum(g['boss'][a]['hp'] + g['boss'][a]['du'] for g, a in xs)}, "
          f"LH rows {sum(g['lh'][(a, g['boss'][a]['key'])] for g, a in xs)}")
    # Opus r1 and Sol r2 numbers for the 966 world
    g966 = list(W["966"].values())
    byante = [sum(1 for g in g966 if a in g["boss"] and g["boss"][a]["key"] in F) for a in ANTES]
    P(f"  966 world F fights by ante {byante} (Opus r1: 305/279/169/42, total 795 of 4,360)")
    # LH rows at Acorn (gate J) for context
    for b in BLOCKS:
        xs = [(g, a) for g in W[b].values() for a in (8,) if a in g["boss"] and g["boss"][a]["key"] == "bl_final_acorn"]
        pdn = sum(g["boss"][a]["hp"] + g["boss"][a]["du"] for g, a in xs)
        lh = sum(g["lh"][(a, "bl_final_acorn")] for g, a in xs)
        P(f"  [{b}] Acorn fights {len(xs)}, plays+discards {pdn}, LH rows {lh}")


def q2(W, L, RAW):
    P("\n== Q2. Boss per deal and ante, over every recorded game of every arm and copy")
    obs = collections.defaultdict(lambda: collections.defaultdict(set))   # (blk, deal) -> ante -> {keys}
    src_n = collections.Counter()

    def add(blk, g, lab):
        src_n[(blk, lab)] += 1
        for a, x in g["boss"].items():
            obs[(blk, g["s"])][a].add(x["key"])

    for b in BLOCKS:
        for g in W[b].values():
            add(b, g, "world " + BASE)
    for c in COPIES:
        for g in L[("966", c, RR)].values():
            add("966", g, RR)
        for g in L[("964s25", c, RR)].values():
            add("964", g, "shop25 " + RR)
        for g in L[("964s25", c, R)].values():
            add("964", g, "shop25 " + R)
        for g in L[("panel", c, RR)].values():
            add("panel", g, RR)
    for lab in ("stageA", "stageA_rerun", "r28_1a", "r28_1b"):
        for (c, arm, s), g in RAW[lab].items():
            blk = "964" if s < 965250 else "966"
            add(blk, g, f"{lab} {arm}")
    P("Q2a. games scanned per block and source: " + "; ".join(f"{k[0]} {k[1]} {v}" for k, v in sorted(src_n.items())))
    conf = [(k, a, v) for k, d in obs.items() for a, v in d.items() if len(v) > 1]
    multi = collections.Counter()
    P(f"Q2b. conflicts (a (deal, ante) with more than one boss key): {len(conf)}")
    for k, a, v in conf[:10]:
        P(f"    {k} ante {a}: {sorted(v)}")
    P("Q2c. per block: deals; deals with all of Antes 4-7 observed; F share among those; unobserved antes")
    for b in BLOCKS + ("pooled",):
        bl = BLOCKS if b == "pooled" else (b,)
        keys = [(bb, s) for bb in bl for s in DEALS[bb]]
        full = [k for k in keys if all(a in obs[k] for a in ANTES)]
        withf = [k for k in full if any(next(iter(obs[k][a])) in F for a in ANTES)]
        nf = collections.Counter(sum(next(iter(obs[k][a])) in F for a in ANTES) for k in full)
        maxa = collections.Counter(max([a for a in obs[k] if a <= 8], default=0) for k in keys)
        unobs = collections.Counter(sum(a not in obs[k] for a in ANTES) for k in keys)
        P(f"  [{b}] deals {len(keys)}; all A4-7 observed {len(full)}; of those >= 1 F boss in A4-7 {len(withf)} "
          f"({pct(len(withf), len(full))}); F bosses per fully observed deal " + ", ".join(f"{i}: {nf[i]}" for i in range(5)))
        P(f"      deals by number of unobserved antes in 4-7: " + ", ".join(f"{i}: {unobs[i]}" for i in range(5)) +
          "; highest ante with a boss observed: " + ", ".join(f"A{a}: {maxa[a]}" for a in sorted(maxa)))
        # per-ante F share among observed (deal level)
        parts = []
        prod = 1.0
        for a in range(1, 9):
            ob = [k for k in keys if a in obs[k]]
            fa = sum(next(iter(obs[k][a])) in F for k in ob)
            parts.append(f"A{a} {fa}/{len(ob)} ({pct(fa, len(ob))})")
            if a in ANTES and ob:
                prod *= 1 - fa / len(ob)
        P(f"      F share of the observed boss, by ante: " + "; ".join(parts))
        P(f"      inferred P(>= 1 F in A4-7) if antes were independent: {100 * (1 - prod):.1f}%")
        # each deal: same boss at two antes?
        rep = sum(1 for k in keys if len([next(iter(v)) for v in obs[k].values()]) !=
                  len({next(iter(v)) for v in obs[k].values()}))
        P(f"      deals with one boss key at two different antes (any observed ante): {rep}")
    P("Q2d. F bosses observed at Antes 1-3 (context: LH v2 plays from Ante 4)")
    for b in BLOCKS:
        c = collections.Counter(next(iter(obs[(b, s)][a])) for s in DEALS[b] for a in (2, 3) if a in obs[(b, s)])
        P(f"  [{b}] A2-3: " + ", ".join(f"{k[3:]} {c[k]}" for k in F) + f" of {sum(c.values())}")
    return obs


def q3(W, L, RAW):
    P("\n== Q3. Boss rerolls, vouchers, tags and skipped blinds in the records")
    P("Recorded streams: events.csv / ckpt events hold shop and pack actions only; hand_events.csv is header-only here; "
      "runs.csv and ckpt rows carry no skip, tag or voucher field (checked by column name below).")
    cols = set()
    for c in COPIES:
        with open(os.path.join(cell(D966, c, BASE), "runs.csv")) as f:
            cols |= set(next(csv.reader(f)))
    P("  runs.csv columns matching skip|tag|voucher|boss|reroll: " +
      ", ".join(sorted(x for x in cols if re.search(r"skip|tag|voucher|boss|reroll", x))))
    sets = []
    for b in BLOCKS:
        sets.append((f"world {b} {BASE}", list(W[b].values())))
    sets.append(("966 " + RR, [g for c in COPIES for g in L[("966", c, RR)].values()]))
    sets.append(("shop25 " + RR, [g for c in COPIES for g in L[("964s25", c, RR)].values()]))
    sets.append(("shop25 " + R, [g for c in COPIES for g in L[("964s25", c, R)].values()]))
    sets.append(("panel " + RR, [g for c in COPIES for g in L[("panel", c, RR)].values()]))
    for lab in ("stageA", "stageA_rerun", "r28_1a", "r28_1b"):
        sets.append(("raw " + lab, list(RAW[lab].values())))
    P(f"  {'source':<28} {'games':>6} {'voucher':>7} {'tags':>5} {'non-contig':>10} {'beaten!=blinds':>14} "
      f"{'outcomes':<34} actions")
    for lab, games in sets:
        acts = collections.Counter()
        outs = collections.Counter()
        nonc = mism = 0
        vou = sum(len(g["vouchers"]) for g in games)
        tags = sum(len(g["tags"]) for g in games)
        for g in games:
            acts.update(g["actions"])
            outs.update(g["outcomes"])
            ok = all(r[0] == i + 1 and r[1] == i // 3 + 1 and r[2] == ("Small", "Big", "Boss")[i % 3]
                     for i, r in enumerate(g["rows"]))
            nonc += not ok
            mism += sum(r[4] == "beaten" for r in g["rows"]) != g["blinds"]
        P(f"  {lab:<28} {len(games):>6} {vou:>7} {tags:>5} {nonc:>10} {mism:>14} "
          f"{', '.join(f'{k} {v}' for k, v in sorted(outs.items())):<34} "
          f"{', '.join(f'{k[1]} {v}' for k, v in sorted(acts.items()))}")
    # every panel cell (184 cells, all policies): voucher / tag keys in events
    P("  all data/jackdaw_0.2.3 panel cells, events.csv scan for voucher or tag keys and RedeemVoucher:")
    hit = collections.Counter()
    ncell = 0
    for p in sorted(glob.glob(os.path.join(DPAN, "shop_baseline", "*", "events.csv"))):
        ncell += 1
        for e in rd(p):
            k = e.get("key") or ""
            if k.startswith("v_") or k.startswith("tag_") or e["action"] == "RedeemVoucher" or e.get("set") == "Voucher":
                hit[(os.path.basename(os.path.dirname(p)), k)] += 1
    P(f"    cells {ncell}; hits {sum(hit.values())}" + ("; " + ", ".join(f"{k} {v}" for k, v in hit.items()) if hit else ""))
    P("  every data/*/shop_baseline/*/events.csv (all recorded datasets): RedeemVoucher rows, Director's Cut / Retcon "
      "keys, tag keys")
    for ds in sorted(glob.glob(os.path.join(ROOT, "data", "*", "shop_baseline"))):
        cnt = collections.Counter()
        cells = sorted(glob.glob(os.path.join(ds, "*", "events.csv")))
        for p in cells:
            for e in rd(p):
                k = e.get("key") or ""
                cnt["RedeemVoucher"] += e["action"] == "RedeemVoucher"
                cnt["boss voucher"] += k in ("v_directors_cut", "v_retcon")
                cnt["tag"] += k.startswith("tag_")
        P(f"    {os.path.basename(os.path.dirname(ds)):<26} cells {len(cells):>3}: RedeemVoucher {cnt['RedeemVoucher']}, "
          f"Director's Cut / Retcon {cnt['boss voucher']}, tag keys {cnt['tag']}")
    return sets


def chicot():
    """F fights with Chicot or Luchador on the entry board (re-reads the boss rows' entry_board)."""
    P("  F fights with Chicot or Luchador on the entry board (boss effect disabled or disable-able):")
    res = collections.Counter()
    for b, base in (("966", D966), ("panel", DPAN)):
        for c in COPIES:
            for r in rd(os.path.join(cell(base, c, BASE), "blinds.csv")):
                if r["slot"] == "Boss" and r["blind_key"] in F and 4 <= int(r["ante"]) <= 7:
                    res[(b, "F fights")] += 1
                    res[(b, "chicot")] += "j_chicot" in r["entry_board"]
                    res[(b, "luchador")] += "j_luchador" in r["entry_board"]
    for c in COPIES:
        for r in rd(os.path.join(cell(D964, c, RR), "blinds.csv")):
            if r["slot"] == "Boss" and r["blind_key"] in F and 4 <= int(r["ante"]) <= 6:
                res[("964 shop25 A4-6", "F fights")] += 1
                res[("964 shop25 A4-6", "chicot")] += "j_chicot" in r["entry_board"]
                res[("964 shop25 A4-6", "luchador")] += "j_luchador" in r["entry_board"]
    for b in ("966", "panel", "964 shop25 A4-6"):
        P(f"    [{b}] F fights {res[(b, 'F fights')]}, with Chicot {res[(b, 'chicot')]}, with Luchador {res[(b, 'luchador')]}")


def q4(W):
    P("\n== Q4. After the first F fight (Ante >= 4): blinds beaten and wins, by fight outcome")
    games = [(b, g) for b in BLOCKS for g in W[b].values() if first_f(g)]
    bad = [(b, g["s"]) for b, g in games
           if g["boss"][first_f(g)]["out"] != "beaten" and g["blinds"] != 3 * first_f(g) - 1]
    P(f"Q4a. assert: a lost first F fight at Ante a ends at 3a-1 blinds: violations {len(bad)}")
    P(f"  {'ante':>4} {'outcome':>8} {'n':>5} {'mean bl':>8} {'sd':>5} {'q10':>4} {'q25':>4} {'q50':>4} {'q75':>4} {'q90':>4} "
      f"{'wins':>5} {'win%':>6} {'gain vs 3a-1':>12}")
    for blk in ("pooled",) + BLOCKS:
        P(f"  [{blk}]")
        for a in ANTES:
            for oc in ("beaten", "lost"):
                v = [g for b, g in games if (blk == "pooled" or b == blk) and first_f(g) == a and
                     ((g["boss"][a]["out"] == "beaten") == (oc == "beaten"))]
                if not v:
                    continue
                bl = [g["blinds"] for g in v]
                w = sum(g["won"] for g in v)
                P(f"  {a:>4} {oc:>8} {len(v):>5} {mean(bl):>8.2f} {sd(bl):>5.2f} {q(bl, 10):>4.0f} {q(bl, 25):>4.0f} "
                  f"{q(bl, 50):>4.0f} {q(bl, 75):>4.0f} {q(bl, 90):>4.0f} {w:>5} {pct(w, len(v)):>6} {mean(bl) - (3 * a - 1):>12.2f}")
    P("Q4b. Margin at the first F fight (pooled): chips/target. Narrow wins (< 1.25) and their continuation; "
      "losses within reach (>= 0.5, >= 0.75)")
    for a in ANTES:
        v = [g for b, g in games if first_f(g) == a]
        won = [g for g in v if g["boss"][a]["out"] == "beaten"]
        lost = [g for g in v if g["boss"][a]["out"] != "beaten"]
        ratio = lambda g: g["boss"][a]["chips"] / g["boss"][a]["target"]  # noqa: E731
        narrow = [g for g in won if ratio(g) < 1.25]
        P(f"  A{a}: won {len(won)} (narrow < 1.25: {len(narrow)}, their mean blinds {mean(g['blinds'] for g in narrow):.2f}, "
          f"wins {sum(g['won'] for g in narrow)}); lost {len(lost)} (>= 0.5: {sum(ratio(g) >= 0.5 for g in lost)}, "
          f">= 0.75: {sum(ratio(g) >= 0.75 for g in lost)}); median ratio won {q([ratio(g) for g in won], 50):.2f}, "
          f"lost {q([ratio(g) for g in lost], 50):.2f}")
    P("Q4c. Later F fights in games that won their first F fight (pooled): share with a second F fight at Antes 5-7")
    for a in (4, 5, 6):
        won = [g for b, g in games if first_f(g) == a and g["boss"][a]["out"] == "beaten"]
        sec = [g for g in won if any(b2 > a and b2 <= 7 and g["boss"][b2]["key"] in F for b2 in g["boss"])]
        P(f"  first F at A{a} won {len(won)}: with a later F fight {len(sec)} ({pct(len(sec), len(won))})")


def paired(lab, A, B, deals):
    """A, B: {(copy, deal): (blinds, run_sig)}; prints sd of deal-mean difference and copy-difference structure."""
    dm, dc, ch, chd = [], {c: [] for c in COPIES}, 0, []
    for s in deals:
        ds = []
        for c in COPIES:
            a, b = A[(c, s)], B[(c, s)]
            d = a[0] - b[0]
            ds.append(d)
            dc[c].append(d)
            if a[1] != b[1]:
                ch += 1
                chd.append(d)
        dm.append(mean(ds))
    n = len(deals)
    s_dm = sd(dm)
    allpair = [d for c in COPIES for d in dc[c]]
    r = [pearson(dc[i], dc[j]) for i, j in ((1, 2), (1, 3), (2, 3))]
    deff = s_dm ** 2 / (sd(allpair) ** 2 / 3) if sd(allpair) > 0 else float("nan")
    P(f"  {lab}: deals {n}; mean P {mean(dm):+.4f} (95% half-width {1.96 * s_dm / math.sqrt(n):.4f}); sd(deal mean) "
      f"{s_dm:.4f}; pairs changed {ch} of {3 * n} ({pct(ch, 3 * n)}); sd(pair diff) all {sd(allpair):.3f}, changed only "
      f"{sd(chd):.3f}; corr of copy differences {r[0]:+.3f} / {r[1]:+.3f} / {r[2]:+.3f} (mean {mean(r):+.3f}); "
      f"var ratio sd(deal mean)^2 / (sd(pair)^2/3) {deff:.2f}; deals with a nonzero mean {sum(x != 0 for x in dm)}")
    return s_dm


def runs_of(path_cell):
    return {int(r["seed"]): (int(r["blinds"]), (int(r["blinds"]), int(r["steps"]), r["dollars_at_shops"]))
            for r in rd(os.path.join(path_cell, "runs.csv"))}


def q5(W, L):
    P("\n== Q5. Variance for sizing")
    P("Q5a. Measured paired records (arm A minus arm B, blinds beaten; per deal the mean over 3 copies). 'Changed' = "
      "blinds, steps or dollars_at_shops differ (a lower bound on games that differ).")

    def tab(base, arm):
        return {(c, s): v for c in COPIES for s, v in runs_of(cell(base, c, arm)).items()}

    w = {k: (g["blinds"], g["run_sig"]) for k, g in W["966"].items()}
    out = {}
    out["966"] = paired("Round 27 Stage B, LH2RR78AOa4 - LH2RRAOa4 (diverges at the first Ante 7 shop)", w,
                        tab(D966, RR), DEALS["966"])
    wa = {k: (g["blinds"], (g["run_sig"][0], g["run_sig"][1], str(g["run_sig"][2]))) for k, g in W["964"].items()}
    ra = {k: (v[0], (v[1][0], v[1][1], str(v[1][2]))) for k, v in tab(D964, RR).items()}
    out["964"] = paired("Round 27 Stage A world, LH2RR78AOa4 - LH2RRAOa4 (964000-965249, same divergence)", wa, ra,
                        DEALS["964"])
    out["panel"] = paired("Panel, LH2RR78AOa4 - LH2RRAOa4", tab(DPAN, BASE), tab(DPAN, RR), DEALS["panel"])
    out["shop25"] = paired("shop25, LH2RRAOa4 - LH2RAOa4 (RR replaces R at Antes 4-6 shops)", tab(D964, RR), tab(D964, R),
                           DEALS["964"])
    out["shop20"] = paired("shop20, LH2AOa4 - LH2AO (LH extended to Ante 4: hand-play divergence at Ante 4)",
                           tab(D951, "LH2AOa4"), tab(D951, "LH2AO"), range(951000, 951800))
    P("Q5b. First-F-fight loss indicator (pairs with an F fight at Ante >= 4), by ante: n, p(lost), sd = sqrt(p(1-p)); "
      "cross-copy correlation of the indicator on the same deal when two copies' first F fight is the same ante (same boss)")
    games = {(b, c, g["s"]): g for b in BLOCKS for (c, _), g in W[b].items()}
    for a in ANTES + ("all",):
        v = [g["boss"][first_f(g)]["out"] != "beaten" for g in games.values() if first_f(g) and (a == "all" or first_f(g) == a)]
        p = mean(v)
        xs, ys = [], []
        for b in BLOCKS:
            for s in DEALS[b]:
                gs = [games[(b, c, s)] for c in COPIES]
                for i, j in ((0, 1), (0, 2), (1, 2)):
                    fi, fj = first_f(gs[i]), first_f(gs[j])
                    if fi and fi == fj and (a == "all" or fi == a):
                        xs.append(int(gs[i]["boss"][fi]["out"] != "beaten"))
                        ys.append(int(gs[j]["boss"][fj]["out"] != "beaten"))
        P(f"  first F at {a}: n {len(v)}, p(lost) {p:.3f}, sd {math.sqrt(p * (1 - p)):.3f}; same-deal copy pairs "
          f"{len(xs)}, phi {pearson(xs + ys, ys + xs):+.3f}")
    P("  deal level (mean of the indicator over the copies that have a first F fight):")
    for b in BLOCKS + ("pooled",):
        bl = BLOCKS if b == "pooled" else (b,)
        dm, k = [], []
        for bb in bl:
            for s in DEALS[bb]:
                v = [games[(bb, c, s)]["boss"][first_f(games[(bb, c, s)])]["out"] != "beaten"
                     for c in COPIES if first_f(games[(bb, c, s)])]
                if v:
                    dm.append(mean(v))
                    k.append(len(v))
        P(f"   [{b}] deals with >= 1 F pair {len(dm)}, copies per such deal {mean(k):.2f}, mean {mean(dm):.3f}, "
          f"sd(deal mean) {sd(dm):.3f}")
    P("Q5c. Inferred no-effect bound if an F fight fully decorrelates the rest of the game: each F pair's difference = "
      "two independent draws from blinds | first F at that ante (pooled worlds), copies independent; sd(deal mean) = "
      "sqrt(mean over deals of sum 2 var_a / 9). Not measured; a ceiling for a null LHF, not a forecast.")
    var_a = {}
    for a in ANTES:
        v = [g["blinds"] for g in games.values() if first_f(g) == a]
        var_a[a] = sd(v) ** 2
    P("  var(blinds | first F at a): " + ", ".join(f"A{a} {var_a[a]:.2f} (sd {math.sqrt(var_a[a]):.2f})" for a in ANTES))
    for b in BLOCKS + ("pooled",):
        bl = BLOCKS if b == "pooled" else (b,)
        vd = []
        for bb in bl:
            for s in DEALS[bb]:
                vd.append(sum(2 * var_a[first_f(games[(bb, c, s)])] for c in COPIES if first_f(games[(bb, c, s)])) / 9)
        P(f"   [{b}] bound sd(deal mean) {math.sqrt(mean(vd)):.3f} over {len(vd)} deals")
    P("Q5d. Inferred scenario: F pairs differ like the changed pairs of a measured record (sd of the changed-pair "
      "difference s_c), other pairs 0, copies independent: sd(deal mean) = sqrt(k s_c^2 / 9), k = F pairs per deal")
    sc = {"shop20": 2.096, "shop25": 2.984, "966 RR78": 1.025}
    sc_meas = {}
    for lab, (A, B, deals) in {"shop20": ((D951, "LH2AOa4"), (D951, "LH2AO"), range(951000, 951800)),
                               "shop25": ((D964, RR), (D964, R), DEALS["964"]),
                               "966 RR78": ((D966, BASE), (D966, RR), DEALS["966"])}.items():
        a = {(c, s): v for c in COPIES for s, v in runs_of(cell(A[0], c, A[1])).items()}
        b = {(c, s): v for c in COPIES for s, v in runs_of(cell(B[0], c, B[1])).items()}
        sc_meas[lab] = sd([a[(c, s)][0] - b[(c, s)][0] for s in deals for c in COPIES if a[(c, s)][1] != b[(c, s)][1]])
        assert abs(sc_meas[lab] - sc[lab]) < 0.001, (lab, sc_meas[lab])
    for b in BLOCKS + ("pooled",):
        bl = BLOCKS if b == "pooled" else (b,)
        k = mean(sum(1 for c in COPIES if first_f(games[(bb, c, s)])) for bb in bl for s in DEALS[bb])
        P(f"   [{b}] k {k:.3f}: " + ", ".join(f"s_c {lab} {v:.3f} -> sd {math.sqrt(k * v * v / 9):.3f}"
                                         for lab, v in sc_meas.items()))
    return out


def lh_rows_stats(games, label):
    by = collections.defaultdict(list)
    fast = collections.defaultdict(list)
    for g in games:
        for (a, k, s, nseeds) in g["lh_list"]:
            grp = "Small/Big" if k in ("bl_small", "bl_big") else ("F" if k in F else "Acorn" if k == "bl_final_acorn"
                                                                  else "hard" if k in HARD else "other boss")
            for key in ((a, grp), ("all", grp), ("all", "all")):
                by[key].append(s)
                fast[key].append(nseeds == 1)
    P(f"  {label}: LH seconds per decision row (n, mean, median, p90, max; 'seeds 1' = rows with seeds == 1, the "
      f"no-sampling path, share and their mean s)")
    for key in sorted(by, key=lambda x: (str(x[0]), x[1])):
        v = by[key]
        f1 = [x for x, f in zip(v, fast[key]) if f]
        P(f"    ante {key[0]} {key[1]:<10} n {len(v):>6} mean {mean(v):.4f} median {q(v, 50):.4f} p90 {q(v, 90):.4f} "
          f"max {max(v):.3f}; seeds 1: {pct(len(f1), len(v))}, mean {mean(f1):.4f}")
    return by


def bucket(b):
    return "<12" if b < 12 else "12-14" if b < 15 else "15-17" if b < 18 else "18-20" if b < 21 else "21-23" if b < 24 else "24"


BUCKETS = ("<12", "12-14", "15-17", "18-20", "21-23", "24")


def q6(W, L, RAW):
    P("\n== Q6. Cost: worker-seconds per game (ckpt `seconds`)")

    def show(lab, games):
        v = [g["sec"] for g in games]
        if not v:
            P(f"    {lab}: n 0")
            return
        P(f"    {lab:<34} n {len(v):>5} mean {mean(v):>6.1f} median {q(v, 50):>6.1f} p90 {q(v, 90):>6.1f} "
          f"max {max(v):>6.0f} sum {sum(v):>9,.0f}")

    def table(lab, games):
        P(f"  {lab}")
        show("all", games)
        show("reach an F fight at Ante >= 4", [g for g in games if first_f(g)])
        show("no F fight at Ante >= 4", [g for g in games if not first_f(g)])
        for bk in BUCKETS:
            show(f"final blinds {bk}", [g for g in games if bucket(g["blinds"]) == bk])
        for bk in BUCKETS[2:]:
            show(f"final blinds {bk}, F pair", [g for g in games if bucket(g["blinds"]) == bk and first_f(g)])

    P("Q6a. Mac (Round 27 build 2342c2b9f, W=12, full load)")
    table("panel 100000-100299 LH2RR78AOa4 (900 full games, chunks 12)", list(W["panel"].values()))
    table("966 world LH2RR78AOa4 (625 played + 1,175 fills timed by their control game, chunks 4)", list(W["966"].values()))
    sA = [g for g in W["964"].values() if g["src"] == "stageA"]
    table("Stage A LH2RR78AOa4 (1,178 late games; another owner job shared the Mac)", sA)
    P("Q6b. Linux (8 cores, W=8, full load)")
    lin = []
    for (c, arm, s), g in RAW["r28_1a"].items():
        blk = "964" if s < 965250 else "966"
        wg = W[blk][(c, s)]
        assert wg["sig"] == g["sig"], ("Round 28 rerun differs from the world game", c, s)
        lin.append((c, g, wg))
    table("Round 28 stage 1a LH2RR78AOa4 reruns (388 late games, build 550cda510, chunks 8)", [g for _, g, _ in lin])
    s25 = []
    for (c, arm, s), g in RAW["s25_linux"].items():
        if arm == RR:
            rec = L[("964s25", c, RR)][s]          # the same game's recorded streams (bosses)
            assert rec["run_sig"][:2] == g["run_sig"][:2]
            gg = dict(g)
            gg["boss"] = rec["boss"]
            s25.append(gg)
    table("shop25 B23-B26 LH2RRAOa4 on 965050-965249 (600 full games, Linux, arm equal to the baseline before Ante 7)",
          s25)
    P("Q6c. Linux / Mac ratio on the same 388 games (Round 28 rerun seconds / recorded Mac seconds)")
    mac_sec = {}
    for (c, s), g in W["966"].items():
        mac_sec[(c, s)] = g["sec"]
    for (c, arm, s), g in RAW["stageA"].items():
        mac_sec[(c, s)] = g["sec"]
    rat = collections.defaultdict(list)
    for c, g, wg in lin:
        m = mac_sec[(c, g["s"])]
        rat[bucket(g["blinds"])].append((g["sec"], m, wg["src"]))
        rat["all"].append((g["sec"], m, wg["src"]))
    for bk in ("all",) + BUCKETS:
        v = rat.get(bk, [])
        if v:
            P(f"    {bk:<6} n {len(v):>4}: Linux sum {sum(x[0] for x in v):>8,.0f} / Mac sum {sum(x[1] for x in v):>8,.0f} = "
              f"{sum(x[0] for x in v) / sum(x[1] for x in v):.2f}; median per-game ratio {q([x[0] / x[1] for x in v], 50):.2f}")
    for srcl in ("played", "control_fill", "stageA"):
        v = [x for x in rat["all"] if x[2] == srcl]
        if v:
            P(f"    Mac record source {srcl}: n {len(v)}, ratio {sum(x[0] for x in v) / sum(x[1] for x in v):.2f}")
    same = [(g["sec"], RAW["B_ctl"][(c, RR, s)]["sec"]) for (c, s), g in W["966"].items()
            if g["src"] == "played" and g["sig"] == L[("966", c, RR)][s]["sig"] and g["run_sig"] == L[("966", c, RR)][s]["run_sig"]]
    P(f"    Mac self-check, Stage B played games identical to their control (blind rows and run signature): n {len(same)}, "
      f"treatment-half s / control-half s = {sum(x[0] for x in same) / sum(x[1] for x in same):.3f}; median per-game "
      f"{q([x[0] / x[1] for x in same], 50):.3f}")
    P(f"    Stage A Mac seconds vs the 966 world by bucket (same arm; Stage A ran beside another owner job):")
    for bk in BUCKETS[2:]:
        a = [g["sec"] for g in RAW["stageA"].values() if bucket(g["blinds"]) == bk]
        b = [g["sec"] for g in W["966"].values() if bucket(g["blinds"]) == bk]
        if a and b:
            P(f"      {bk}: Stage A mean {mean(a):.1f} (n {len(a)}) / 966 world mean {mean(b):.1f} (n {len(b)}) = {mean(a) / mean(b):.2f}")
    P("Q6d. Wall clock (status files and campaign log) vs game-seconds / W")

    def stamp(s):
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

    stat28 = open(os.path.join(A28, "logs", "stage1_pipeline_status.txt")).read()
    t1 = stamp(re.search(r"stage1a start (\S+)", stat28).group(1))
    t2 = stamp(re.search(r"stage1a panel done (\S+)", stat28).group(1))
    statB = open(os.path.join(A27, "logs", "stageB_linux_status.txt")).read().splitlines()
    b1 = stamp(re.search(r"^(\S+) start", statB[0]).group(1))
    b2 = stamp(re.search(r"^(\S+) all chunks done", [x for x in statB if "all chunks done" in x][0]).group(1))
    tsv = open(os.path.join(ROOT, "notes/decisions/jackdaw_rust_upgrade_campaign.tsv")).read()
    m = re.search(r"LH2RR78AOa4 x shop13c finals on the 300-seed panel 100000-100299 \(Mac (\d\d):(\d\d)-(\d\d):(\d\d)Z", tsv)
    pan_min = (int(m.group(3)) * 60 + int(m.group(4))) - (int(m.group(1)) * 60 + int(m.group(2)))
    stA = open(os.path.join(A27, "from_mac", "stageA_status.txt")).read()
    a1 = stamp(re.search(r"(\S+) stageA_treatment start", stA).group(1))
    a2 = stamp(re.search(r"(\S+) stageA_treatment end", stA).group(1))
    secB = sum(g["sec"] for g in RAW["B_trt"].values()) + sum(g["sec"] for g in RAW["B_ctl"].values())
    nB = len(RAW["B_trt"]) + len(RAW["B_ctl"])
    rows = [("Mac panel LH2RR78AOa4 (W=12)", pan_min, sum(g["sec"] for g in W["panel"].values()), 900, 12),
            ("Mac Round 27 Stage B pipeline, both arms (W=12)", (b2 - b1).total_seconds() / 60, secB, nB, 12),
            ("Mac Round 27 Stage A treatment (W=12, shared Mac)", (a2 - a1).total_seconds() / 60,
             sum(g["sec"] for g in sA), len(sA), 12),
            ("Linux Round 28 stage 1a (W=8, late games)", (t2 - t1).total_seconds() / 60,
             sum(g["sec"] for _, g, _ in lin), len(lin), 8)]
    for lab, wall, secs, n, wk in rows:
        P(f"    {lab:<50} games {n:>5}, wall {wall:>6.0f} min, game-s {secs:>9,.0f}, game-s/W {secs / wk / 60:>6.0f} min, "
          f"wall factor {wall * 60 / (secs / wk):.2f}, wall per 100 games {wall / n * 100:.0f} min")
    P("    shop25 Linux B23-B26 wall (logs/runner_linux_B*.log; B26 has no per-chunk log):")
    for lg in sorted(glob.glob(os.path.join(A25, "logs", "runner_linux_B*.log"))):
        txt = open(lg).read()
        m1 = re.search(r"(\S+)Z chunk (B\d+) start", txt)
        m2 = re.search(r"(\S+)Z chunk B\d+ ended: DONE", txt)
        mo = re.search(r"out (out/\S+)", txt)
        if not (m1 and m2 and mo):
            continue
        o = os.path.basename(mo.group(1))
        if o not in ("B23_linux_965050", "B24_linux_965100", "B25_linux2_965150", "B26_linux_965200"):
            continue
        wall = (stamp(m2.group(1)) - stamp(m1.group(1))).total_seconds() / 60
        g2 = [g for (c, arm, s), g in RAW["s25_linux"].items() if 0 <= s - int(o[-6:]) < 50]
        secs = sum(g["sec"] for g in g2)
        P(f"      {o}: games {len(g2)} (both arms), wall {wall:.0f} min, game-s/8 {secs / 8 / 60:.0f} min, factor "
          f"{wall * 60 / (secs / 8):.2f}, wall per 100 games {wall / len(g2) * 100:.0f} min")
    P("Q6e. LH time per decision and per game")
    byM = lh_rows_stats(list(W["966"].values()), "Mac, 966 world LH2RR78AOa4 (fills: control game rows)")
    byL = lh_rows_stats([g for _, g, _ in lin], "Linux, Round 28 stage 1a reruns (late games only)")
    # same decision rows on both machines: Stage A games rerun in Round 28 (matched by seed and step)
    mrows = {(c, s): {(r[0], r[1], i): r[2] for i, r in enumerate(g["lh_list"])} for (c, arm, s), g in RAW["stageA"].items()}
    lm = [(r[2], mrows[(c, g["s"])][(r[0], r[1], i)]) for c, g, wg in lin if (c, g["s"]) in mrows
          for i, r in enumerate(g["lh_list"])]
    P(f"  same LH rows, Linux rerun vs Mac Stage A record (262 games, rows matched in order): n {len(lm)}, Linux sum / Mac "
      f"sum {sum(x[0] for x in lm) / sum(x[1] for x in lm):.2f}; medians {q([x[0] for x in lm], 50):.3f} / "
      f"{q([x[1] for x in lm], 50):.3f} s")
    for lab, games in (("Mac panel", list(W["panel"].values())), ("Mac 966 world", list(W["966"].values())),
                       ("Linux stage 1a", [g for _, g, _ in lin])):
        sh = [g["lh_sec"] / g["sec"] for g in games if g["sec"]]
        P(f"  {lab}: LH seconds per game mean {mean(g['lh_sec'] for g in games):.1f}, as share of game seconds: "
          f"mean {mean(sh):.3f}, median {q(sh, 50):.3f}")
    P("Q6f. Inferred LH cost of the F fights: plays+discards in F fights at Antes 4-7 x mean LH s/decision at 'other' "
      "bosses of the same ante (LH v2 cost; an honest hidden-card LH may cost more per decision)")
    clean = [x for x in rat["all"] if x[2] == "played"]
    ratio = sum(x[0] for x in clean) / sum(x[1] for x in clean)
    P(f"  per-decision means from the Mac 966 world (all games); Linux = Mac x {ratio:.2f} (Q6c ratio against the Stage B "
      f"records, the Mac timed without a second job; the Linux stage 1a rows are late games only, with a different mix "
      f"of fast rows)")
    for blk in BLOCKS:
        games = list(W[blk].values())
        for mlab, by, fac in (("Mac", byM, 1.0), ("Linux", byM, ratio)):
            add = 0.0
            for g in games:
                for a in ANTES:
                    x = g["boss"].get(a)
                    if x and x["key"] in F:
                        v = by.get((a, "other boss")) or by[("all", "other boss")]
                        add += (x["hp"] + x["du"]) * mean(v) * fac
            secs = [g["sec"] for g in games if g["sec"]]
            full = len(secs) == len(games)
            P(f"  [{blk}] {mlab}: added LH s per game {add / len(games):.2f} (per F pair "
              f"{add / max(1, sum(1 for g in games if first_f(g))):.2f})" +
              (f"; Mac mean game {mean(secs):.1f} s -> +{100 * add / len(games) / mean(secs):.2f}%" if mlab == "Mac" and full
               else "; no % (not every game timed on one machine)" if mlab == "Mac" else ""))


def q7():
    P("\n== Q7. Deal blocks at or above 950000")
    tsv = os.path.join(ROOT, "notes/decisions/jackdaw_rust_upgrade_campaign.tsv")
    ho = os.path.join(ROOT, "notes/decisions/handoff.md")
    for p in (tsv, ho):
        txt = open(p).read()
        rng = collections.Counter(re.findall(r"\b(9[5-9]\d{4})\s*(?:-|to|–)\s*(9[5-9]\d{4})\b", txt))
        single = collections.Counter(re.findall(r"\b(9[5-9]\d{4})\b", txt))
        P(f"Q7a. {os.path.relpath(p, ROOT)}: ranges named " +
          ", ".join(f"{a}-{b}({n})" for (a, b), n in sorted(rng.items())))
        P(f"      distinct numbers {len(single)}; per 1000-block: " +
          ", ".join(f"{k}xxx:{v}" for k, v in sorted(collections.Counter(x[:3] for x in single).items())))
    P("Q7b. code guards (scripts/*.py: *_BLOCKS, *_RESERVED, RESERVED, ALLOW, STAGE_B_DEALS, ROUND28_* ranges)")
    for p in sorted(glob.glob(os.path.join(ROOT, "scripts", "*.py"))):
        for ln, line in enumerate(open(p), 1):
            if re.match(r"^[A-Z0-9_]*(BLOCKS|RESERVED|ALLOW|STAGE_B_DEALS|ROUND28_SMOKE2|ROUND28_ROUTES)\b.*=", line) and \
                    re.search(r"9\d{5}", line):
                P(f"    {os.path.basename(p)}:{ln}: {line.strip()[:150]}")
    P("Q7c. recorded games in data/*/per_seed.csv and data/*/pairs.csv with seed >= 950000")
    seen = collections.defaultdict(set)
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "*", "per_seed.csv")) +
                    glob.glob(os.path.join(ROOT, "data", "*", "pairs.csv"))):
        for r in rd(f):
            n = int(r.get("seed") or r.get("deal"))
            if n >= 950000:
                seen[os.path.basename(os.path.dirname(f))].add(n)
    for ds, v in sorted(seen.items(), key=lambda x: min(x[1])):
        P(f"    {ds}: {min(v)}-{max(v)} ({len(v)} seeds)")
    P("Q7d. candidate blocks: numbers inside, in committed text of every local branch (git grep, all file types)")
    refs = subprocess.run(["git", "-C", ROOT, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes"],
                          capture_output=True, text=True, check=True).stdout.split()
    refs = [r for r in refs if not r.endswith("/HEAD") and r != "origin"]
    cands = [(976200, 976219), (977000, 979999), (953000, 959999), (980000, 986999), (965250, 965999),
             (968060, 969999), (974000, 974999), (951800, 951999), (961250, 961999)]
    pat = r"\b9[5-9][0-9]{4}\b"
    hits = collections.defaultdict(lambda: collections.defaultdict(set))   # cand -> number -> files
    for ref in refs:
        res = subprocess.run(["git", "-C", ROOT, "grep", "-I", "-ohE", pat, ref, "--", ".",
                              ":(exclude)*.csv", ":(exclude)*.jsonl", ":(exclude)*.json", ":(exclude)*.gz",
                              ":(exclude)*.html", ":(exclude)data/training_curves*", ":(exclude)logs/*", ":(exclude)*.log"],
                             capture_output=True, text=True)
        assert res.returncode in (0, 1), (ref, res.stderr[:200])
        for x in set(res.stdout.split()):
            n = int(x)
            for lo, hi in cands:
                if lo <= n <= hi:
                    hits[(lo, hi)][n].add(ref)
    P(f"    refs searched {len(refs)} (local heads and remote-tracking; csv, jsonl, json, gz, html, *.log, logs/ and "
      f"training curves excluded)")
    for lo, hi in cands:
        h = hits.get((lo, hi), {})
        P(f"    {lo}-{hi} ({hi - lo + 1} deals): numbers in text {sorted(h) if h else 'none'}")
        inner = sorted(n for n in h if n not in (lo, hi))
        if inner:
            files = collections.defaultdict(set)
            for ref in sorted({r for n in inner for r in h[n]}):
                res = subprocess.run(["git", "-C", ROOT, "grep", "-I", "-oE", r"\b(" + "|".join(map(str, inner)) + r")\b",
                                      ref, "--", ".", ":(exclude)*.csv", ":(exclude)*.jsonl", ":(exclude)*.json",
                                      ":(exclude)*.gz", ":(exclude)*.html", ":(exclude)data/training_curves*",
                                      ":(exclude)logs/*", ":(exclude)*.log"], capture_output=True, text=True)
                for line in res.stdout.splitlines():
                    parts = line.split(":")
                    files[parts[1]].add(parts[-1])
            for fpath, ns in sorted(files.items()):
                P(f"        {fpath}: {sorted(ns)}")
    try:
        ls = subprocess.run(["git", "-C", ROOT, "ls-remote", "--heads", "origin"], capture_output=True, text=True,
                            timeout=60)
        loc = {r: subprocess.run(["git", "-C", ROOT, "rev-parse", f"origin/{r}"], capture_output=True, text=True).stdout.strip()
               for r in ("jackdaw-rust-upgrade", "main", "round28", "round29")}
        rem = {line.split()[1].replace("refs/heads/", ""): line.split()[0] for line in ls.stdout.splitlines() if line.strip()}
        P("    remote heads vs local origin/* (read-only ls-remote): " +
          ", ".join(f"{k} {'same' if rem.get(k) == v else 'DIFFERENT' if k in rem else 'absent'}" for k, v in loc.items()))
    except Exception as e:  # network is optional for this check
        P(f"    ls-remote failed: {e}")


def main():
    L, RAW = load_all()
    W, chk = build_worlds(L, RAW)
    P(f"World checks: 964 eligible pairs {chk['elig']}, Stage A games {chk['played']}; Ante <= 6 blind rows equal to "
      f"shop25 on {chk['pre7_equal']} of {chk['pre7_n']} eligible pairs; skip pairs equal end to end {chk['skip_equal']} "
      f"of {chk['skip']}; 966 fills equal their control game (asserted); panel games 900")
    for b in BLOCKS:
        src = collections.Counter(g["src"] for g in W[b].values())
        wins = sum(g["won"] for g in W[b].values())
        P(f"  world {b}: games {len(W[b])}, sources {dict(src)}, mean blinds {mean(g['blinds'] for g in W[b].values()):.3f}, "
          f"wins {wins}")
    q1(W, L)
    q2(W, L, RAW)
    q3(W, L, RAW)
    chicot()
    q4(W)
    q5(W, L)
    q6(W, L, RAW)
    q7()
    with open(os.path.join(HERE, "data_facts.out"), "w") as fh:
        fh.write(_out.getvalue())


if __name__ == "__main__":
    main()
