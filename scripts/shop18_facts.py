"""shop18 facts: why shop12's LH teacher (+0.097 +/- 0.310 blinds, shop12 readout) did not carry LH v2's test-time gain
(+0.38 on shop13c, shop17). Analysis only; plays nothing, trains nothing, never calls git. Run on the Mac.

    shop18_facts.py labels-split  --dirs runs/shop12_labels/s1 s2 s3 --out-json J [--max-games N]
    shop18_facts.py shadow-split  --dirs SHADOW/<model> ... --lh-results ARMS/results.json --lh-labels L/s1 L/s2 L/s3
                                  --out-json J [--lh-arm LH2AO]
    shop18_facts.py arms          --results ARMS/results.json --out-json J [--copies 1 2 3]
    shop18_facts.py smoke-identity --new R.json --old SMOKE17/results.json --arms LH2AO AO
    shop18_facts.py smoke-arms    --results R.json [--labels DIR] [--max-games N]

**labels-split.** For each label folder (copy K, recorded with shop10v_sK + LH2AO, deals 31K000-31K599; held out =
deal % 10 == 9), the greedy prediction (masked argmax of the policy's own distribution, as `lh_teacher.agreement`) of
shop12t_sK, shop12c_sK and shop10v_sK at every used label (forced, searched), and agreement with LH split by: label kind,
ante, boss, hands_left, discards_left (0 / >0), LH's slot menu-scored (play: obs menu > 0; discard: menu_discard > 0;
the variants menu_high > 0 and menu_discard_ratio > 0 beside), LH kind, the model's kind; held-out and training labels
apart. Agreement as `lh_teacher._hits`: target (play label: the exact slot; discard label: any discard), kind, play
exact. Play-play disagreements: the model's slot against LH's on obs `menu` (honest lower bound / chips needed, clipped
at 3): equal (|diff| < 1e-6), both clipped at 3, lower, higher; and clears (menu >= 1) on each side. Gates before any
split: every model's sha256 against its pin; shop10v_sK's greedy equals the recorded `a_net` (the recording's network);
on full folders the labels digest equals shop12t_sK's manifest and the held-out `agreement` reproduces shop12's
agree.jsonl.

**shadow-split.** Shadow folders (`lh_teacher.py record --arm AOS`): the student plays arm AO, LH labels its states.
The student's choice is the recorded `a_net`. The same splits, plus how the visited states differ from LH-visited
ones: LH2AO's lh_log of the same model (arms results) and the shop12 labels (shop10v + LH).

**arms.** Deal-paired copies-mean differences with 95% intervals (1.96 x sd / sqrt(n deals), s15.contrast) for
LH2AO - AO, LHK - AO, LH2AO - LHK; per copy blinds from Ante 5, wins, LH and LHK counters; the Obelisk line
(shop16_check's code); checks: basic, accounting, Antes 1-4 equal to AO, LH scope, LHK counter sums.

Refused deals: the panel 100000-100299 and the reserved blocks 900000-900499, 910000-910299, 920000-921999 (extended
in the shop18 build).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

FORBIDDEN = (range(100_000, 100_300), range(900_000, 900_500), range(910_000, 910_300), range(920_000, 922_000))
PLAY, DISCARD = 0, 1
USED = ("forced", "searched")
COPIES = (1, 2, 3)
FAMILIES = ("shop12t", "shop12c", "shop10v")
RUNS = "runs/jackdaw_0.2.3+scoreapi.597d581"
NOTES = ROOT / "notes" / "decisions" / "rust_port"
PIN_FILES = (NOTES / "shop10" / "results" / "training" / "finals_shop10v.sha256",
             NOTES / "shop12" / "results" / "training" / "finals.sha256",
             NOTES / "shop13" / "results" / "out" / "finals.sha256")
SHOP12_AGREE = NOTES / "shop12" / "results" / "training" / "agree.jsonl"
SHOP12_MANIFEST = NOTES / "shop12" / "results" / "training" / "manifest_shop12t_s{k}.json"
EQ = 1e-6
CLIP = 3.0


class Refused(Exception):
    pass


def check_deals(deals, where: str) -> None:
    bad = sorted({int(s) for s in deals if any(int(s) in r for r in FORBIDDEN)})
    if bad:
        raise Refused(f"{where}: deals in the panel or a reserved block {bad[:5]} (refused)")


def pins() -> dict[str, str]:
    out = {}
    for p in PIN_FILES:
        for line in p.read_text().splitlines():
            if line.strip():
                h, path = line.split()
                out[path] = h
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def boss_class(key: str) -> str:
    if key in ("bl_needle", "bl_wall"):
        return key
    if key in ("bl_small", "bl_big"):
        return "small/big"
    return "other boss"


def ante_class(a: int) -> str:
    return str(a) if a < 8 else "8+"


def kind_name(t: int) -> str:
    return {PLAY: "play", DISCARD: "discard"}.get(int(t), "other")


# ------------------------------------------------------------------------------------------------ loading
def load_folder(d: str, kinds=USED, max_games: int | None = None, obs_keys=None) -> dict:
    """The labels of one folder, decisions of `kinds` only: obs (all keys, or `obs_keys`), mask, types, label (a_lh),
    a_net, and the per-decision context. Deals checked against the forbidden blocks."""
    import lh_teacher as lt
    files = lt.game_files(d)
    if max_games:
        files = files[:max_games]
    check_deals([int(p.stem) for p in files], d)
    obs: dict[str, list] = collections.defaultdict(list)
    arr: dict[str, list] = collections.defaultdict(list)
    meta: dict[str, list] = collections.defaultdict(list)
    games = 0
    for p in files:
        g = json.loads(p.read_text())
        games += 1
        keep = [i for i, m in enumerate(g["decisions"]) if m["label_kind"] in kinds]
        if not keep:
            continue
        z = np.load(p.with_suffix(".npz"))
        for key in z.files:
            if key.startswith("obs_") and (obs_keys is None or key[4:] in obs_keys):
                obs[key[4:]].append(z[key][keep])
        for key in ("mask", "types", "a_lh", "a_net"):
            arr[key].append(z[key][keep])
        for i in keep:
            m = g["decisions"][i]
            assert int(m["a_lh"]) == int(z["a_lh"][i]) and int(m["a_net"]) == int(z["a_net"][i]), f"{p}: npz/json differ"
            meta["deal"].append(int(g["deal"]))
            meta["kind"].append(m["label_kind"])
            meta["ante"].append(int(m["ante"]))
            meta["blind_key"].append(m["blind_key"])
            meta["hands_left"].append(int(m["hands_left"]))
            meta["discards_left"].append(int(m["discards_left"]))
            meta["need"].append(float(m["need"]))
            meta["best"].append(float(m["best"][1]))
    if not arr:
        return {"n": 0, "games": games}
    out = {"obs": {k: np.concatenate(v) for k, v in obs.items()}, "games": games}
    for k, v in arr.items():
        out[k] = np.concatenate(v)
    out["label"] = out.pop("a_lh")
    for k, v in meta.items():
        out[k] = np.array(v)
    out["n"] = len(out["label"])
    out["heldout"] = np.array([lt.is_heldout(s) for s in out["deal"]])
    return out


def load_meta_all(dirs: list[str]) -> list[dict]:
    """Every decision's json meta (all kinds) of the folders, with the deal; deals checked."""
    import lh_teacher as lt
    out = []
    for d in dirs:
        files = lt.game_files(d)
        check_deals([int(p.stem) for p in files], d)
        for p in files:
            g = json.loads(p.read_text())
            out += [{**m, "deal": int(g["deal"])} for m in g["decisions"]]
    return out


def predict(model_path: str, data: dict, size: int = 512) -> np.ndarray:
    """Greedy (masked argmax) of the model's policy at every label (lh_teacher.agreement's pass)."""
    import torch as th
    import lh_teacher as lt
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
    pol = model.policy
    pol.set_training_mode(False)
    g = np.zeros(data["n"], dtype=np.int64)
    with th.no_grad():
        for s in range(0, data["n"], size):
            idx = np.arange(s, min(s + size, data["n"]))
            obs, mask = lt._tensors(pol.device, data, idx)  # noqa: SLF001
            g[idx] = pol.get_distribution(obs, action_masks=mask).distribution.probs.argmax(-1).cpu().numpy()
    return g


# ------------------------------------------------------------------------------------------------ splits
def derived(data: dict) -> dict:
    """Per label: LH's kind, the menu readings at LH's slot, the scored flags and the split keys."""
    rows = np.arange(data["n"])
    lab = data["label"]
    lh_t = data["types"][rows, lab]
    o = data["obs"]
    at = lambda key: o[key][rows, lab] if key in o else np.zeros(data["n"])  # noqa: E731
    m, mh, md, mdr = at("menu"), at("menu_high"), at("menu_discard"), at("menu_discard_ratio")
    play = lh_t == PLAY
    return {"lh_t": lh_t, "menu_lh": m, "menu_high_lh": mh,
            "scored": np.where(play, m > 0, md > 0),
            "scored_alt": np.where(play, (m > 0) | (mh > 0), (md > 0) | (mdr > 0)),
            "keys": {"kind": data["kind"], "ante": np.array([ante_class(a) for a in data["ante"]]),
                     "boss": np.array([boss_class(k) for k in data["blind_key"]]),
                     "hands_left": data["hands_left"].astype(str),
                     "discards_left": np.where(data["discards_left"] > 0, ">0", "0"),
                     "lh_kind": np.array([kind_name(t) for t in lh_t])}}


def hits(data: dict, lh_t: np.ndarray, g: np.ndarray) -> dict:
    rows = np.arange(data["n"])
    got = data["types"][rows, g]
    return {"target": np.where(lh_t == DISCARD, got == DISCARD, g == data["label"]), "kind": got == lh_t,
            "exact": g == data["label"], "is_play": lh_t == PLAY, "got": got}


def stats(h: dict, sel: np.ndarray) -> dict:
    n = int(sel.sum())
    p = sel & h["is_play"]
    r = lambda x: round(float(x), 4)  # noqa: E731
    return {"n": n, "target": r(h["target"][sel].mean()) if n else None, "kind": r(h["kind"][sel].mean()) if n else None,
            "n_play": int(p.sum()), "play_exact": r(h["exact"][p].mean()) if p.any() else None}


def split_table(data: dict, der: dict, g: np.ndarray, sel: np.ndarray) -> dict:
    h = hits(data, der["lh_t"], g)
    keys = dict(der["keys"])
    keys["scored"] = np.array([f"{k} {'scored' if s else 'unscored'}" for k, s in zip(keys["lh_kind"], der["scored"])])
    keys["scored_alt"] = np.array([f"{k} {'scored' if s else 'unscored'}" for k, s in zip(keys["lh_kind"], der["scored_alt"])])
    keys["net_kind"] = np.array([kind_name(t) for t in h["got"]])
    keys["lh_x_net"] = np.array([f"{a}->{b}" for a, b in zip(keys["lh_kind"], keys["net_kind"])])
    keys["kind_x_lh"] = np.array([f"{a} {b}" for a, b in zip(keys["kind"], keys["lh_kind"])])
    out = {"all": stats(h, sel)}
    for dim, v in keys.items():
        out[dim] = {str(u): stats(h, sel & (v == u)) for u in sorted(set(v[sel].tolist()))}
    out["play_alternates"] = alternates(data, der, g, sel)
    return out


def alternates(data: dict, der: dict, g: np.ndarray, sel: np.ndarray) -> dict:
    """Play labels where the model chose a different slot: what it chose; for a play, its obs `menu` (honest lower
    bound / need, clipped at 3) against LH's: equal, both clipped, lower, higher; clears (>= 1) on each side. Per label
    kind. Cross-check: LH clears by obs menu vs by the label's own `best` >= `need`."""
    rows = np.arange(data["n"])
    got = data["types"][rows, g]
    m_net = data["obs"]["menu"][rows, g] if "menu" in data["obs"] else np.zeros(data["n"])
    m_lh = der["menu_lh"]
    out = {}
    for kind in USED:
        base = sel & (data["kind"] == kind) & (der["lh_t"] == PLAY)
        diff = base & (g != data["label"])
        pp = diff & (got == PLAY)
        both_clip = pp & (m_net >= CLIP - EQ) & (m_lh >= CLIP - EQ)
        eq = pp & ~both_clip & (np.abs(m_net - m_lh) < EQ)
        lo = pp & ~both_clip & ~eq & (m_net < m_lh)
        hi = pp & ~both_clip & ~eq & (m_net > m_lh)
        lc, nc = m_lh >= 1.0 - EQ, m_net >= 1.0 - EQ
        lbest = data["best"] >= data["need"]
        out[kind] = {"play_labels": int(base.sum()), "model_differs": int(diff.sum()),
                     "model_discards": int((diff & (got == DISCARD)).sum()), "model_other": int((diff & (got > DISCARD)).sum()
                                                                                       + (diff & (got < 0)).sum()),
                     "model_other_play": int(pp.sum()), "menu_equal": int(eq.sum()), "both_clipped_3": int(both_clip.sum()),
                     "menu_lower": int(lo.sum()), "menu_higher": int(hi.sum()),
                     "lh_clears_model_not": int((pp & lc & ~nc).sum()), "both_clear": int((pp & lc & nc).sum()),
                     "neither_clears": int((pp & ~lc & ~nc).sum()), "model_clears_lh_not": int((pp & ~lc & nc).sum()),
                     "lh_scored_play_labels": int((base & (m_lh > 0)).sum()),
                     "clear_crosscheck_agree": int((base & (lc == lbest)).sum()),
                     "clear_by_best": int((base & lbest).sum()), "clear_by_menu": int((base & lc).sum())}
    return out


def pool_counts(tables: list[dict]) -> dict:
    """Pool split tables (counts weighted) across copies: n-weighted means."""
    def merge(xs):
        n = sum(x["n"] for x in xs)
        npl = sum(x["n_play"] for x in xs)
        w = lambda k, nn, key: round(sum((x[k] or 0) * x[key] for x in xs) / nn, 4) if nn else None  # noqa: E731
        return {"n": n, "target": w("target", n, "n"), "kind": w("kind", n, "n"), "n_play": npl,
                "play_exact": w("play_exact", npl, "n_play")}
    out = {"all": merge([t["all"] for t in tables])}
    for dim in tables[0]:
        if dim in ("all", "play_alternates"):
            continue
        vals = sorted({v for t in tables for v in t[dim]})
        out[dim] = {v: merge([t[dim][v] for t in tables if v in t[dim]]) for v in vals}
    out["play_alternates"] = {k: {f: sum(t["play_alternates"][k][f] for t in tables) for f in tables[0]["play_alternates"][k]}
                              for k in USED}
    return out


# ------------------------------------------------------------------------------------------------ labels-split
def model_path(family: str, k: int) -> str:
    from rust_shop_panel import agent_row
    return agent_row(f"{family}_s{k}+ov2")[0]


def copy_of(d: str) -> int:
    rec = json.loads((Path(d) / "recording.json").read_text())
    a = rec["agent"]
    if not a.startswith("shop10v_s"):
        raise Refused(f"{d}: recorded by {a}, not shop10v (labels-split reads shop12's label folders)")
    return int(a.split("_s")[1].split("+")[0])


def cmd_labels_split(a) -> int:
    import lh_teacher as lt
    P = pins()
    R: dict = {"gates": {}, "copies": {}, "pooled": {}}
    lines = ["shop18 labels-split: shop12's label folders (shop10v + LH2AO games), greedy predictions of shop12t, shop12c "
             "and shop10v of the same copy; agreement as lh_teacher._hits; held out = deal % 10 == 9"]
    gate_bad = []
    agree_rec = [json.loads(x) for x in SHOP12_AGREE.read_text().splitlines() if x.strip()]
    tabs: dict[tuple[str, str], list] = collections.defaultdict(list)
    for d in a.dirs:
        k = copy_of(d)
        data = load_folder(d, max_games=a.max_games)
        der = derived(data)
        full = a.max_games is None
        G: dict = {"games": data["games"], "n_used": data["n"], "n_heldout": int(data["heldout"].sum())}
        if full:
            man = json.loads(Path(str(SHOP12_MANIFEST).format(k=k)).read_text())["teacher"][0]
            G["digest"] = lt.labels_digest([d])
            G["digest_ok"] = G["digest"] == man["digest"]
            G["n_train_ok"] = int((~data["heldout"]).sum()) == man["n_train"] and G["n_heldout"] == man["n_heldout"]
            if not (G["digest_ok"] and G["n_train_ok"]):
                gate_bad.append(f"copy {k}: labels digest or counts differ from shop12t_s{k}'s manifest")
        C: dict = {}
        for fam in FAMILIES:
            mp = model_path(fam, k)
            sha = sha256_file(ROOT / mp)
            ok = P.get(mp) == sha
            G[f"{fam}_sha256"] = sha
            G[f"{fam}_pin_ok"] = ok
            if not ok:
                gate_bad.append(f"{mp}: sha256 {sha[:16]} != pin {str(P.get(mp))[:16]}")
            g = predict(mp, data)
            if fam == "shop10v":
                G["shop10v_equals_a_net"] = round(float((g == data["a_net"]).mean()), 6)
                if G["shop10v_equals_a_net"] < 0.999:
                    gate_bad.append(f"copy {k}: shop10v greedy equals the recorded a_net on {G['shop10v_equals_a_net']}")
            if full:
                held = data["heldout"]
                h = hits(data, der["lh_t"], g)
                mine = round(float(h["target"][held].mean()), 4)
                rec = next((r for r in agree_rec if r["model"] == mp), None)
                G[f"{fam}_agree_heldout"] = {"mine": mine, "shop12": rec and rec["target_all"], "n": int(held.sum()),
                                             "n_shop12": rec and rec["n"]}
                if rec is None or abs(mine - rec["target_all"]) > 5e-4 or int(held.sum()) != rec["n"]:
                    gate_bad.append(f"copy {k} {fam}: held-out target {mine} (n {int(held.sum())}) does not reproduce "
                                    f"shop12's {rec and rec['target_all']} (n {rec and rec['n']})")
            C[fam] = {}
            for part, sel in (("heldout", data["heldout"]), ("train", ~data["heldout"])):
                t = split_table(data, der, g, sel)
                C[fam][part] = t
                tabs[(fam, part)].append(t)
        R["gates"][str(k)] = G
        R["copies"][str(k)] = C
    for (fam, part), ts in tabs.items():
        R["pooled"].setdefault(fam, {})[part] = pool_counts(ts)
    R["gate_failures"] = gate_bad
    lines.append("gates: " + ("PASS" if not gate_bad else "FAIL"))
    lines += [f"   FAIL {b}" for b in gate_bad]
    for k, G in R["gates"].items():
        lines.append(f"   copy {k}: {json.dumps({x: v for x, v in G.items() if not x.endswith('sha256') or x == 'digest'}, sort_keys=True)}")
    lines += split_text(R["pooled"], ("heldout", "train"))
    out = Path(a.out_json)
    out.write_text(json.dumps(R, indent=1, sort_keys=True, default=str) + "\n")
    Path(str(out).replace(".json", ".txt")).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if gate_bad else 0


DIMS = ("kind", "ante", "boss", "hands_left", "discards_left", "scored", "scored_alt", "lh_kind", "net_kind", "lh_x_net",
        "kind_x_lh")


def fmt_stats(s: dict) -> str:
    f = lambda x: "  -  " if x is None else f"{x:.3f}"  # noqa: E731
    return f"n {s['n']:5d} target {f(s['target'])} kind {f(s['kind'])} play_exact {f(s['play_exact'])} (n_play {s['n_play']})"


def split_text(pooled: dict, parts) -> list[str]:
    lines = []
    for fam, by in pooled.items():
        for part in parts:
            if part not in by:
                continue
            t = by[part]
            lines.append(f"== {fam} {part} (pooled over copies): {fmt_stats(t['all'])}")
            for dim in DIMS:
                for v, s in t.get(dim, {}).items():
                    lines.append(f"   {dim:13s} {v:22s} {fmt_stats(s)}")
            for kind, c in t["play_alternates"].items():
                lines.append(f"   play labels ({kind}) where the model's slot differs: {json.dumps(c, sort_keys=True)}")
    return lines


# ------------------------------------------------------------------------------------------------ shadow-split
def dist(rows: list[dict], key, per_game_deals: int | None = None) -> dict:
    c = collections.Counter(key(r) for r in rows)
    n = sum(c.values())
    return {"n": n, "share": {str(k): round(v / n, 4) for k, v in sorted(c.items(), key=lambda x: str(x[0]))} if n else {}}


def visited(rows: list[dict], games: int) -> dict:
    """Distributions of decision context (LH not stepped aside) and decisions per game."""
    return {"decisions": len(rows), "games": games, "per_game": round(len(rows) / games, 3) if games else None,
            "ante": dist(rows, lambda r: ante_class(int(r["ante"]))),
            "boss": dist(rows, lambda r: boss_class(r["blind_key"])),
            "hands_left": dist(rows, lambda r: int(r["hands_left"])),
            "discards_left": dist(rows, lambda r: int(r["discards_left"])),
            "discards_left_0": dist(rows, lambda r: "0" if int(r["discards_left"]) == 0 else ">0"),
            "need_ratio_best": dist([r for r in rows if "best" in r and r.get("need")],
                                    lambda r: "clears" if float(r["best"][1]) >= float(r["need"]) else "short")}


def cmd_shadow_split(a) -> int:
    R: dict = {"shadow": {}, "lh_visited": {}}
    lines = ["shop18 shadow-split: shadow labels (the student plays AO, LH labels its states, never acts); the student's "
             "choice is the recorded a_net"]
    tabs: dict[str, list] = collections.defaultdict(list)
    for d in a.dirs:
        rec = json.loads((Path(d) / "recording.json").read_text())
        if rec.get("arm") != "AOS":
            raise Refused(f"{d}: recorded with arm {rec.get('arm')}, not AOS")
        fam = rec["agent"].split("_s")[0]
        meta = load_meta_all([d])
        games = len(list(Path(d).glob("[0-9]*.json")))
        data = load_folder(d, obs_keys=("menu", "menu_high", "menu_discard", "menu_discard_ratio"))
        der = derived(data)
        t = split_table(data, der, data["a_net"], np.ones(data["n"], bool))
        tabs[fam].append(t)
        lab = [m for m in meta if m["a_lh"] >= 0]
        kinds = collections.Counter(m["label_kind"] for m in meta)
        R["shadow"][rec["agent"]] = {"games": games, "routed": len(meta), "labels": len(lab),
                                     "label_kinds": dict(kinds), "disagree": sum(m["a_lh"] != m["a_net"] for m in lab),
                                     "kind_flips": sum(m["lh_type"] != m["net_type"] for m in lab),
                                     "visited": visited(lab, games), "split": t}
    for fam, ts in tabs.items():
        R.setdefault("pooled", {})[fam] = {"shadow": pool_counts(ts)}
    # LH-visited: the LH2AO games' lh_log (same models) and the shop12 labels (shop10v + LH)
    if a.lh_results:
        data = json.loads(Path(a.lh_results).read_text())
        for j in data["results"]:
            if j["arm"] != a.lh_arm:
                continue
            check_deals([r["seed"] for r in j["rows"]], a.lh_results)
            lg = j.get("lh_log", [])
            R["lh_visited"][f"{j['agent']} {a.lh_arm}"] = {
                "visited": visited(lg, len(j["rows"])), "changed": sum(int(e["changed"]) for e in lg),
                "kind_flips": sum(int(e["lh_type"]) != int(e["net_type"]) for e in lg)}
    if a.lh_labels:
        meta = load_meta_all(a.lh_labels)
        lab = [m for m in meta if m["a_lh"] >= 0]
        games = sum(len(list(Path(d).glob("[0-9]*.json"))) for d in a.lh_labels)
        R["lh_visited"]["shop12 labels (shop10v + LH2AO)"] = {
            "visited": visited(lab, games), "label_kinds": dict(collections.Counter(m["label_kind"] for m in meta)),
            "changed": sum(m["a_lh"] != m["a_net"] for m in lab), "kind_flips": sum(m["lh_type"] != m["net_type"] for m in lab)}
    for name, s in R["shadow"].items():
        v = s["visited"]
        lines.append(f"shadow {name}: games {s['games']}, routed {s['routed']}, labels {s['labels']} ({v['per_game']}/game), "
                     f"LH disagrees {s['disagree']} ({s['disagree'] / max(1, s['labels']):.3f}), kind flips {s['kind_flips']}; "
                     f"kinds {json.dumps(s['label_kinds'], sort_keys=True)}")
    for name, s in R["lh_visited"].items():
        v = s["visited"]
        lines.append(f"LH-visited {name}: decisions {v['decisions']} over {v['games']} games ({v['per_game']}/game), "
                     f"changed {s['changed']} ({s['changed'] / max(1, v['decisions']):.3f}), kind flips {s['kind_flips']}")
    lines.append("visited-state shares (LH not stepped aside):")
    for dim in ("ante", "boss", "hands_left", "discards_left_0", "need_ratio_best"):
        for name, s in [*((f"shadow {n}", x) for n, x in R["shadow"].items()), *((f"LH {n}", x) for n, x in R["lh_visited"].items())]:
            lines.append(f"   {dim:16s} {name:44s} {json.dumps(s['visited'][dim]['share'], sort_keys=True)}")
    lines += split_text({f: p for f, p in R.get("pooled", {}).items()}, ("shadow",))
    out = Path(a.out_json)
    out.write_text(json.dumps(R, indent=1, sort_keys=True, default=str) + "\n")
    Path(str(out).replace(".json", ".txt")).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


# ------------------------------------------------------------------------------------------------ arms
def cells_of(jobs: list[dict], copies, arms) -> dict[tuple[int, str], dict]:
    out = {}
    for j in jobs:
        a = j["agent"]
        if j["arm"] not in arms:
            continue                                  # other arms in the same results (the smoke's AOS) are not read
        if not a.startswith("shop13c_s"):
            raise Refused(f"unexpected job {a} {j['arm']}")
        k = int(a.split("_s")[1].split("+")[0])
        if (k, j["arm"]) in out:
            raise Refused(f"duplicate job {a} {j['arm']}")
        out[(k, j["arm"])] = j
    missing = [(k, arm) for k in copies for arm in arms if (k, arm) not in out]
    if missing:
        raise Refused(f"missing jobs {missing}")
    return out


def lhk_failures(name: str, job: dict) -> list[str]:
    import rust_scripted_shop as rss
    bad = []
    for r in job["rows"]:
        c = {k: int(r[f"lhk_{k}"]) for k in rss.LHK_COUNTERS}
        if c["decisions"] != int(r["lh_decisions"]):
            bad.append(f"{name} deal {r['seed']}: lhk_decisions {c['decisions']} != lh_decisions {r['lh_decisions']}")
        if c["play"] + c["disc_net_kept"] + c["disc_net_greedy"] != c["decisions"]:
            bad.append(f"{name} deal {r['seed']}: LHK cases do not sum to its decisions {c}")
        if c["changed"] > c["decisions"] or c["disc_replaced"] > c["disc_net_kept"] + c["disc_net_greedy"]:
            bad.append(f"{name} deal {r['seed']}: LHK counters out of range {c}")
    return bad


def cmd_arms(a) -> int:
    import rust_scripted_shop as rss
    import shop11_check as s11
    import shop14_check as s14
    import shop15_check as s15
    import shop16_check as s16
    import shop17_check as s17
    data = json.loads(Path(a.results).read_text())
    copies = tuple(a.copies)
    arms = ("LH2AO", "AO", "LHK")
    cells = cells_of(data["results"], copies, arms)
    deals = list(range(int(data["seed_offset"]), int(data["seed_offset"]) + int(data["n"])))
    check_deals(deals, a.results)
    bad = []
    for (k, arm), j in cells.items():
        n = f"shop13c_s{k} {arm}"
        bad += s14.basic_failures(n, j, deals) + s11.accounting_failures(n, j, deals)
        if arm != "AO":
            bad += s17.early_all_failures(n, j, cells[(k, "AO")], deals) + s17.lh_scope_failures(n, j)
        if arm == "LHK":
            bad += lhk_failures(n, j)
    vec = lambda j: np.array([float({int(r["seed"]): r["blinds"] for r in j["rows"]}[s]) for s in deals])  # noqa: E731
    early = lambda j: s14.early_blinds(j, deals)  # noqa: E731
    R: dict = {"deals": [deals[0], deals[-1]], "n_deals": len(deals), "copies": list(copies), "z": 1.96,
               "failures": bad, "contrasts": {}, "per_copy": {}}
    lines = [f"shop18 arms: shop13c_s{'/'.join(map(str, copies))}+ov2, arms {' '.join(arms)}, deals {deals[0]}-{deals[-1]} "
             f"({len(deals)} per copy), greedy; intervals 1.96 x sd / sqrt({len(deals)}) over deals of the per-deal "
             f"copies-mean (deal uncertainty, conditional on these copies)",
             f"checks (basic, accounting, Antes 1-4 equal to AO, LH scope, LHK sums): {'PASS' if not bad else 'FAIL'}"]
    lines += [f"   FAIL {b}" for b in bad[:40]]
    for x, y in (("LH2AO", "AO"), ("LHK", "AO"), ("LH2AO", "LHK")):
        X, Y = [vec(cells[(k, x)]) for k in copies], [vec(cells[(k, y)]) for k in copies]
        c = s15.contrast(X, Y, deals, 1.96) if len(copies) == 3 else None
        D = np.mean(np.asarray([u - v for u, v in zip(X, Y)]), 0)
        m, sd, h = s15.half(D, 1.96)
        f5 = s15.half(np.mean(np.asarray([(u - early(cells[(k, x)])) - (v - early(cells[(k, y)]))
                                          for k, u, v in zip(copies, X, Y)]), 0), 1.96)
        R["contrasts"][f"{x}-{y}"] = {"D": m, "sd": sd, "h95": h, "lower": m - h, "upper": m + h,
                                      "from_ante_5": {"D": f5[0], "h95": f5[2]},
                                      "per_copy": [{"copy": k, "d": float((u - v).mean()), "h95": s15.half(u - v, 1.96)[2],
                                                    "better": int(((u - v) > 0).sum()), "worse": int(((u - v) < 0).sum())}
                                                   for k, u, v in zip(copies, X, Y)],
                                      "s15": c}
        lines.append(f"{x} - {y}: D {m:+.3f} +/- {h:.3f} (95%: {m - h:+.3f} to {m + h:+.3f}); from Ante 5 {f5[0]:+.3f} "
                     f"+/- {f5[2]:.3f}; per copy " + ", ".join(f"s{p['copy']} {p['d']:+.3f} +/- {p['h95']:.3f} "
                                                              f"(better {p['better']} / worse {p['worse']})"
                                                              for p in R["contrasts"][f'{x}-{y}']['per_copy']))
    for k in copies:
        P = {}
        for arm in arms:
            j = cells[(k, arm)]
            b, e = vec(j), early(j)
            P[arm] = {"mean_blinds": float(b.mean()), "from_ante_5": float((b - e).mean()), "antes_1_4": float(e.mean()),
                      "wins": int(sum(int(r["won"]) for r in j["rows"])),
                      "seconds_per_game": float(j["seconds"]) / max(1, len(j["rows"]))}
            if arm != "AO":
                P[arm]["lh"] = s17.lh_counts(j)
            if arm == "LHK":
                P[arm]["lhk"] = {c: sum(int(r[f"lhk_{c}"]) for r in j["rows"]) for c in rss.LHK_COUNTERS}
        R["per_copy"][str(k)] = P
        lines.append(f"copy {k}: " + "; ".join(f"{arm} blinds {P[arm]['mean_blinds']:.3f} (from Ante 5 "
                                               f"{P[arm]['from_ante_5']:.3f}, Antes 1-4 {P[arm]['antes_1_4']:.3f}) wins "
                                               f"{P[arm]['wins']} s/game {P[arm]['seconds_per_game']:.1f}" for arm in arms))
        for arm in ("LH2AO", "LHK"):
            lines.append(f"   {arm} LH {json.dumps(P[arm]['lh'], sort_keys=True)}")
        lines.append(f"   LHK {json.dumps(P['LHK']['lhk'], sort_keys=True)}")
    lines.append("Obelisk tracking line (descriptive; shop16_check's code):")
    R["obelisk"] = {}
    for arm in arms:
        per = {k: s16.obelisk_stats(cells[(k, arm)].get("blinds", []), cells[(k, arm)].get("hands", [])) for k in copies}
        p, r = s16.obelisk_lines(arm, per, label=lambda k, arm=arm: f"shop13c_s{k}+ov2+shop{arm}")
        R["obelisk"][arm] = {"pooled": p, "per_copy": r}
        lines += [f"   {x}" for x in p + r]
    out = Path(a.out_json)
    out.write_text(json.dumps(s11.to_json(R), indent=1, sort_keys=True, default=str) + "\n")
    Path(str(out).replace(".json", ".txt")).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ smoke
def strip_seconds(x):
    if isinstance(x, dict):
        return {k: strip_seconds(v) for k, v in x.items() if k != "seconds"}
    if isinstance(x, list):
        return [strip_seconds(v) for v in x]
    return x


def canon(x) -> str:
    return json.dumps(strip_seconds(x), sort_keys=True, separators=(",", ":"))


def cmd_smoke_identity(a) -> int:
    """The refactor check: the new code's jobs of `arms` equal smoke17's (identity, rows and every stream; `seconds`
    dropped everywhere)."""
    new, old = json.loads(Path(a.new).read_text()), json.loads(Path(a.old).read_text())
    key = lambda j: (j["agent"], j["arm"])  # noqa: E731
    N, O = {key(j): j for j in new["results"]}, {key(j): j for j in old["results"]}
    bad, lines = [], []
    for k in sorted(O):
        if k[1] not in a.arms:
            continue
        if k not in N:
            bad.append(f"{k}: missing in the new results")
            continue
        n, o = N[k], O[k]
        fields = sorted((set(n) | set(o)) - {"seconds"})     # the job's wall time
        diff = [f for f in fields if canon(n.get(f)) != canon(o.get(f))]
        lines.append(f"{k}: {len(n['rows'])} rows; fields differing {diff or 'none'}; identity "
                     f"{'equal' if canon(n['identity']) == canon(o['identity']) else 'DIFFERS'}")
        bad += [f"{k}: {f} differs" for f in diff]
    lines.append(f"refactor identity check: {'PASS' if not bad else 'FAIL'}")
    print("\n".join(lines + [f"FAIL {b}" for b in bad]))
    return 1 if bad else 0


AOS_ADDED = {"lh_decisions", "lh_replaced", "lh_changed", "lh_face_down", "lh_stepped_aside", "lh_log",
             *(f"lhs_{k}" for k in ("labels", "aside", "disagree", "kind_flips"))}


def cmd_smoke_arms(a) -> int:
    """AOS equals AO on every deal (rows bar the added counters, every stream; LH log empty), routed decisions counted;
    LHK counters sane (`lhk_failures`, checks as `arms`); optional shadow label folder against the AOS rows."""
    import shop11_check as s11
    import shop14_check as s14
    import shop17_check as s17
    data = json.loads(Path(a.results).read_text())
    deals = list(range(int(data["seed_offset"]), int(data["seed_offset"]) + int(data["n"])))
    check_deals(deals, a.results)
    J = {(j["agent"], j["arm"]): j for j in data["results"]}
    bad, lines = [], []
    for (agent, arm), j in sorted(J.items()):
        bad += s14.basic_failures(f"{agent} {arm}", j, deals) + s11.accounting_failures(f"{agent} {arm}", j, deals)
        if arm == "AOS":
            ao = J[(agent, "AO")]
            rows_ao = {r["seed"]: r for r in ao["rows"]}
            routed = 0
            for r in j["rows"]:
                b = rows_ao[r["seed"]]
                extra = set(r) - set(b)
                if extra - AOS_ADDED:
                    bad.append(f"AOS deal {r['seed']}: unexpected added fields {sorted(extra - AOS_ADDED)}")
                d = [k for k in b if canon(b[k]) != canon(r.get(k))]
                if d:
                    bad.append(f"AOS deal {r['seed']}: row fields differ from AO {d}")
                if any(int(r[k]) for k in ("lh_decisions", "lh_replaced", "lh_changed")):
                    bad.append(f"AOS deal {r['seed']}: LH acted (lh counters {r['lh_decisions']}/{r['lh_changed']})")
                routed += int(r["lhs_labels"]) + int(r["lhs_aside"])
                lines.append(f"AOS deal {r['seed']}: blinds {r['blinds']} (AO {b['blinds']}), routed {int(r['lhs_labels']) + int(r['lhs_aside'])}, "
                             f"labels {r['lhs_labels']}, LH would change {r['lhs_disagree']}")
            for s in sorted(set(j) | set(ao)):
                if s in ("rows", "identity", "arm", "seconds", "lh_log"):
                    continue
                if canon(j.get(s)) != canon(ao.get(s)):
                    bad.append(f"AOS {agent}: stream/field {s} differs from AO")
            if j.get("lh_log"):
                bad.append(f"AOS {agent}: LH log rows {len(j['lh_log'])} (LH acted)")
            if routed == 0:
                bad.append(f"AOS {agent}: no routed decision on these deals (the check is vacuous)")
            lines.append(f"AOS {agent}: routed decisions over the deals {routed}")
        if arm == "LHK":
            bad += lhk_failures(f"{agent} LHK", j) + s17.lh_scope_failures(f"{agent} LHK", j)
            if (agent, "AO") in J:
                bad += s17.early_all_failures(f"{agent} LHK", j, J[(agent, "AO")], deals)
            import rust_scripted_shop as rss
            tot = {c: sum(int(r[f"lhk_{c}"]) for r in j["rows"]) for c in rss.LHK_COUNTERS}
            lines.append(f"LHK {agent}: {json.dumps(tot, sort_keys=True)}; lh {json.dumps(s17.lh_counts(j), sort_keys=True)}; "
                         f"blinds {[r['blinds'] for r in j['rows']]}")
    if a.labels:
        aos = next(j for (ag, arm), j in J.items() if arm == "AOS")
        rows = {r["seed"]: r for r in aos["rows"]}
        import lh_teacher as lt
        for p in lt.game_files(a.labels)[: a.max_games]:
            g = json.loads(p.read_text())
            r = rows.get(g["deal"])
            if r is None:
                continue
            n_lab = sum(1 for m in g["decisions"] if m["a_lh"] >= 0)
            ok = g["blinds"] == r["blinds"] and g["n"] == int(r["lhs_labels"]) + int(r["lhs_aside"]) and n_lab == int(r["lhs_labels"])
            lines.append(f"shadow labels deal {g['deal']}: n {g['n']} labels {n_lab} blinds {g['blinds']} vs AOS row: "
                         f"{'equal' if ok else 'DIFFERS'}")
            if not ok:
                bad.append(f"shadow labels deal {g['deal']} differ from the AOS row")
    lines.append(f"smoke arms check: {'PASS' if not bad else 'FAIL'}")
    print("\n".join(lines + [f"FAIL {b}" for b in bad[:60]]))
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("labels-split")
    s.add_argument("--dirs", nargs="+", required=True)
    s.add_argument("--out-json", required=True)
    s.add_argument("--max-games", type=int, default=None, help="smoke only: the first N games per folder (gates "
                   "that need the full folder are skipped)")
    s = sub.add_parser("shadow-split")
    s.add_argument("--dirs", nargs="+", required=True)
    s.add_argument("--lh-results", default=None)
    s.add_argument("--lh-arm", default="LH2AO")
    s.add_argument("--lh-labels", nargs="*", default=[])
    s.add_argument("--out-json", required=True)
    s = sub.add_parser("arms")
    s.add_argument("--results", required=True)
    s.add_argument("--copies", nargs="+", type=int, default=list(COPIES))
    s.add_argument("--out-json", required=True)
    s = sub.add_parser("smoke-identity")
    s.add_argument("--new", required=True)
    s.add_argument("--old", required=True)
    s.add_argument("--arms", nargs="+", required=True)
    s = sub.add_parser("smoke-arms")
    s.add_argument("--results", required=True)
    s.add_argument("--labels", default=None)
    s.add_argument("--max-games", type=int, default=None)
    a = p.parse_args(argv)
    try:
        return {"labels-split": cmd_labels_split, "shadow-split": cmd_shadow_split, "arms": cmd_arms,
                "smoke-identity": cmd_smoke_identity, "smoke-arms": cmd_smoke_arms}[a.cmd](a)
    except Refused as e:
        print(f"REFUSED {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
