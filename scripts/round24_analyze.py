"""Round 24 facts pass 2 analysis (notes/decisions/rust_port/round24/facts2_plan.md sections 4-7, with the Sol r3
fixes listed in the plan's section 11).

Usage:
    python scripts/round24_analyze.py score   --replay OUT --res RES [--workers 8] [--sample-mod 1]
    python scripts/round24_analyze.py summary --replay OUT --res RES

`score` runs only on a replay that passes `round24_replay.py --verify`; RES/manifest.json binds the results to the
sidecars' sha256 and this script's sha256 (a resume with other inputs is refused). One worker per deal file; one JSON
line per exit in RES/exits.jsonl. `summary` builds the resource cohort from the replay's own recorder rows (fixed
denominator), joins each to its pre-boss exit, validates the observed board's entry, and prints M1-M4 and the
section 7 reading.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

SEL = [f"R24SEL{k}" for k in range(32)]
CONF_A = [f"R24CONFA{k}" for k in range(256)]
CONF_B = [f"R24CONFB{k}" for k in range(256)]
RESOURCE = ("bl_water", "bl_needle", "bl_wall")
SETS = ("r", "wide25", "wide0", "wide25_onehand")
GATE = 0.10


def _key(m: dict | None) -> str:
    return "none" if m is None else f"{m['kind']}:{m['i']}:{m['buy_sid']}"


def is_pre_boss(snap: dict) -> bool:
    st = snap["round_resets"].get("blind_states") or {}
    return st.get("Big") in ("Defeated", "Skipped") and st.get("Boss") not in ("Defeated", "Skipped")


# ------------------------------------------------------------------------------------------------ scoring one exit
def select(moves: list[dict], rate: dict, oh: dict, failed: set, use_onehand: bool = False) -> tuple[str, dict | None]:
    """(status, move): the highest selection-bank clear rate (or one-hand mean when `use_onehand`); ties to the higher
    one-hand mean (raw, R's Estimator), then the lower held index (buy-only first), then the lower slot (plan section 4,
    Sol r3 finding 4). 'empty' = no feasible move; 'unknown' = a move of the set has an unexpected error or a failed
    selection bank, or the winner's one-hand mean is needed and missing."""
    if any("error" in m for m in moves) or any(_key(m) in failed for m in moves if m.get("feasible")):
        return "unknown", None
    feas = [m for m in moves if m.get("feasible")]
    if not feas:
        return "empty", None
    prim = {_key(m): (oh if use_onehand else rate).get(_key(m), float("nan")) for m in feas}
    if any(math.isnan(v) for v in prim.values()):
        return "unknown", None
    top = max(prim.values())
    tied = [m for m in feas if prim[_key(m)] == top]
    if len(tied) > 1 and any(math.isnan(oh.get(_key(m), float("nan"))) for m in tied):
        return "unknown", None
    return "ok", max(tied, key=lambda m: (oh.get(_key(m), 0.0), -(m["i"] if m["i"] is not None else -1), -m["slot"]))


def score_exit(x: dict) -> dict:
    import replacement_rule as rao
    import round24_clear as rc
    t0 = time.perf_counter()
    snap, deal = x["snapshot"], x["deal"]
    out = {"deal": deal, "step": x["step"], "visit": x["visit"], "blinds_done": x["blinds_done"],
           "r_outcome": x["r_outcome"], "boss": snap["round_resets"]["blind_choices"]["Boss"],
           "ante": int(snap["round_resets"]["ante"]), "pre_boss": is_pre_boss(snap), "errors": {}}
    s = rc.sanitize(snap)
    obs_state = rc.sanitize(x["post_snapshot"]) if x.get("post_snapshot") is not None else s
    moves = rc.candidates(s, x["sellable"], x["hidden"], x["owns_stone"])
    out["moves"] = [{k: m.get(k) for k in ("kind", "i", "slot", "sell_key", "buy_key", "buy_sid", "cost", "a", "in_r",
                                           "r_reason", "reserve_ok", "feasible", "refused", "error")} for m in moves]
    est = rao.Estimator(snap, deal, x["visit"])
    oh = {}
    for m in [None, *[m for m in moves if m.get("feasible")]]:
        try:
            oh[_key(m)] = float(est.scores(snap if m is None else rc.apply(s, m)).mean())
        except Exception:  # noqa: BLE001
            oh[_key(m)] = float("nan")
    rate, failed = {}, set()
    for m in [None, *[m for m in moves if m.get("feasible")]]:
        try:
            f, _ = rc.clear_rate(s, m, SEL)
            rate[_key(m)] = float(f.mean())
        except Exception as ex:  # noqa: BLE001
            failed.add(_key(m))
            out["errors"][f"sel:{_key(m)}"] = repr(ex)[:200]
    sets = {"r": [m for m in moves if m["in_r"] and m["kind"] == "sell_buy"],
            "wide25": [m for m in moves if m["reserve_ok"]], "wide0": moves}
    chosen = {k: select(v, rate, oh, failed) for k, v in sets.items()}
    chosen["wide25_onehand"] = select(sets["wide25"], rate, oh, failed, use_onehand=True)
    out.update(oh=oh, rate_sel=rate,
               chosen={k: {"status": st, "move": None if m is None else _key(m)} for k, (st, m) in chosen.items()},
               r_logged_best=[x["r_row"].get("sell_index"), x["r_row"].get("buy_slot")] if x["r_row"].get("sell_key") != "" else None,
               r_passing=int(x["r_row"].get("passing") or 0))
    banks = {"A": CONF_A}
    if out["pre_boss"] and out["boss"] in RESOURCE:
        banks["B"] = CONF_B
    conf = {}
    by_key = {_key(m): m for m in moves}
    for b, seeds in banks.items():
        conf[b] = {}
        try:                                       # the observed board: the saved post-R state, no move
            f, recs = rc.clear_rate(obs_state, None, seeds)
            conf[b]["observed"] = {"flags": "".join(str(int(v)) for v in f), "saved": sum(r["saved"] for r in recs),
                                   "entry": recs[0] if b == "A" else None}
        except Exception as ex:  # noqa: BLE001
            out["errors"][f"conf{b}:observed"] = repr(ex)[:200]
        for k in {"none", *[c["move"] for c in out["chosen"].values() if c["move"]]}:
            try:
                f, recs = rc.clear_rate(s, None if k == "none" else by_key[k], seeds)
                conf[b][k] = {"flags": "".join(str(int(v)) for v in f), "refused": sum(bool(r["refused"]) for r in recs),
                              "saved": sum(r["saved"] for r in recs)}
            except Exception as ex:  # noqa: BLE001
                out["errors"][f"conf{b}:{k}"] = repr(ex)[:200]
    out["conf"] = conf
    out["seconds"] = time.perf_counter() - t0
    return out


def _work_deal(args: tuple) -> list[dict]:
    path, sample_mod = args
    sc = json.load(gzip.open(path, "rt"))
    rows = []
    for x in sc["exits"]:
        if sample_mod > 1 and x["deal"] % sample_mod != 0 and not (is_pre_boss(x["snapshot"]) and
                                                                  x["snapshot"]["round_resets"]["blind_choices"]["Boss"] in RESOURCE):
            continue
        try:
            rows.append(score_exit(x))
        except Exception as ex:  # noqa: BLE001 (an exit-level failure is a counted unknown)
            rows.append({"deal": x["deal"], "step": x["step"], "blinds_done": x["blinds_done"], "fatal": repr(ex)[:300]})
    return rows


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cmd_score(a) -> None:
    import round24_replay as rr
    rr.AGENT = os.environ["R24_AGENT"] = f"shop13c_s{a.copy}+ov2"
    replay, res = Path(a.replay), Path(a.res)
    first, last = (int(v) for v in a.deals.split("-"))
    if rr.verify(replay, first, last):
        raise SystemExit("the replay does not verify; nothing scored")
    files = sorted((replay / "exits").glob("*.json.gz"))
    man = {"replay": str(replay.resolve()), "sidecars": {p.name: _sha(p) for p in files},
           "analysis_sha256": _sha(Path(__file__)), "clear_sha256": _sha(Path(__file__).with_name("round24_clear.py")),
           "sample_mod": a.sample_mod, "copy": a.copy}
    res.mkdir(parents=True, exist_ok=True)
    mp = res / "manifest.json"
    if mp.exists() and json.load(open(mp)) != man:
        raise SystemExit(f"{mp}: inputs or code changed; use a new --res")
    json.dump(man, open(mp, "w"), indent=1)
    path = res / "exits.jsonl"
    done = {json.loads(line)["deal"] for line in open(path)} if path.exists() else set()
    todo = [(str(p), a.sample_mod) for p in files if int(p.name.split(".")[0]) not in done]
    print(f"{len(todo)} deals to score ({len(done)} done)", flush=True)
    with ProcessPoolExecutor(a.workers) as pool, open(path, "a") as f:
        for k, rows in enumerate(pool.map(_work_deal, todo, chunksize=1)):
            for r in rows:                         # a deal's rows are written together (resume is per deal)
                f.write(json.dumps(r) + "\n")
            f.flush()
            print(f"{k + 1}/{len(todo)} deals {time.strftime('%H:%M:%S')}", flush=True)


# ------------------------------------------------------------------------------------------------ summary
def auc(scores, ys) -> float:
    pos = [s for s, y in zip(scores, ys) if y]
    neg = [s for s, y in zip(scores, ys) if not y]
    if not pos or not neg:
        return float("nan")
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))


def flags(s: str, idx=None) -> np.ndarray:
    a = (np.frombuffer(s.encode(), dtype=np.uint8) - 48).astype(float)
    return a if idx is None else a[idx]


def gain_status(fa: str, fb: str, idx=None, g: float = GATE) -> str:
    """Plan section 4 with Sol r3 finding 2: 'unresolved' when |gain - g| <= 2 SE (checked first), else 'yes' when
    gain >= g and gain - 1.645 SE > 0, else 'no'."""
    d = flags(fa, idx) - flags(fb, idx)
    n, gain, q = len(d), float(d.mean()), float((d != 0).mean())
    se = math.sqrt(max(q - gain * gain, 0.0) / (n - 1))
    if abs(gain - g) <= 2 * se:
        return "unresolved"
    return "yes" if gain >= g and gain - 1.645 * se > 0 else "no"


def entry_ok(r: dict, b: dict) -> tuple[bool, str]:
    e = (r.get("conf", {}).get("A", {}).get("observed") or {}).get("entry")
    if e is None:
        return False, "no observed entry"
    board = [j["key"] for j in json.loads(b["entry_board"])] if b.get("entry_board") else []
    checks = {"key": (e["blind"], b["blind_key"]), "target": (int(e["chips_target"]), int(b["target"])),
              "hands": (e["hands"], int(b["entry_hands_left"])), "discards": (e["discards"], int(b["entry_discards_left"])),
              "dollars": (e["dollars"], int(b["entry_dollars"])), "jokers": (e["jokers"], board)}
    bad = [k for k, (x, y) in checks.items() if x != y]
    return not bad, ",".join(bad)


def cmd_summary(a) -> None:
    from raw_files import read_bytes
    triples = [(a.replay, a.res, a.copy)] + [(t.split(":")[0], t.split(":")[1], int(t.split(":")[2])) for t in a.pool]
    blinds, rows = {}, []
    for rp, rs_, c in triples:
        replay = Path(rp)
        p = replay / "results.json"
        data = json.loads(read_bytes(str(p if p.exists() else replay / "results.json.gz")))
        blinds.update({(c, int(b["seed"]), int(b["blind_no"])): dict(b, copy=c) for x in data["results"] for b in x["blinds"]})
        rows += [dict(json.loads(line), copy=c) for line in open(Path(rs_) / "exits.jsonl")]
    print(f"pooled copies {[c for _, _, c in triples]}")
    by_exit = {(r["copy"], r["deal"], r["blinds_done"] + 1): r for r in rows}
    print(f"exits scored {len(rows)}, fatal {sum('fatal' in r for r in rows)}")
    # every exit joined to the next blind it leads to; status per exit: ok / unknown (fatal, no row, entry drift)
    joined = []
    for (c, deal, bn), b in sorted(blinds.items()):
        if not 4 <= int(b["ante"]) <= 6:
            continue
        r = by_exit.get((c, deal, bn))
        if r is None or "fatal" in r:
            joined.append({"b": b, "r": r, "status": "unknown", "why": "no row" if r is None else "fatal"})
            continue
        ok, why = entry_ok(r, b)
        joined.append({"b": b, "r": r, "status": "ok" if ok else "unknown", "why": why})
    drift = [j for j in joined if j["status"] == "unknown"]
    print(f"Antes 4-6 blinds with an exit before them: {len(joined)}; unknown {len(drift)}")
    for j in drift[:8]:
        print("  unknown", j["b"]["seed"], j["b"]["blind_no"], j["b"]["blind_key"], j["why"])

    def p_obs(j):
        c = (j["r"] or {}).get("conf", {}).get("A", {}).get("observed") if j["status"] == "ok" else None
        return None if c is None else float(flags(c["flags"]).mean())
    groups = {"Small": lambda b: b["slot"] == "Small", "Big": lambda b: b["slot"] == "Big",
              "Boss: resource (pooled)": lambda b: b["slot"] == "Boss" and b["blind_key"] in RESOURCE,
              **{f"Boss: {k}": (lambda k: lambda b: b["blind_key"] == k)(k) for k in RESOURCE},
              "Boss: other": lambda b: b["slot"] == "Boss" and b["blind_key"] not in RESOURCE}
    print("\n## M1: p(observed board, next blind), bank A (complete cases; worst case with missing scores)")
    print("group | n | missing | cleared | mean p | AUC | AUC worst case | Brier | base-rate Brier")
    m1 = {}
    for g, f in groups.items():
        js = [j for j in joined if f(j["b"])]
        cc = [(p_obs(j), j["b"]["outcome"] == "beaten") for j in js if p_obs(j) is not None]
        miss = [j["b"]["outcome"] == "beaten" for j in js if p_obs(j) is None]
        if not cc:
            continue
        ps, ys = [p for p, _ in cc], [y for _, y in cc]
        a_cc = auc(ps, ys)
        a_wc = auc(ps + [0.0 if y else 1.0 for y in miss], ys + miss)       # missing cleared scored 0, lost scored 1
        base = float(np.mean(ys))
        m1[g] = (a_cc, a_wc)
        print(f"{g} | {len(js)} | {len(miss)} | {base:.3f} | {np.mean(ps):.3f} | {a_cc:.3f} | {a_wc:.3f} | "
              f"{np.mean([(p - y) ** 2 for p, y in cc]):.3f} | {np.mean([(base - y) ** 2 for y in ys]):.3f}")
    cohort = [j for j in joined if groups["Boss: resource (pooled)"](j["b"])]
    print(f"\n## Section 7: resource cohort {len(cohort)} (fixed denominator from the replay's recorder rows)")
    gov = None
    for st in SETS:
        res = opportunity(cohort, st, "A")
        print(f"set {st}: confirmed >= {GATE} over observed {res['point']:.3f} [{res['lo']:.3f}, {res['hi']:.3f}]; "
              f"counts {res['counts']}; over no-trade {res['point_nt']:.3f}")
        if st == "wide25":
            gov = res
    rb = opportunity(cohort, "wide25", "B")
    print(f"bank B (descriptive), wide25: {rb['point']:.3f} [{rb['lo']:.3f}, {rb['hi']:.3f}]")
    a_cc, a_wc = m1.get("Boss: resource (pooled)", (float("nan"), float("nan")))
    if a_wc >= 0.70 and gov["point"] >= 0.15 and gov["lo"] >= 0.08:
        reading = "1 CANDIDATE"
    elif a_wc >= 0.70 and gov["hi"] < 0.15:
        reading = "2 LITTLE TO ACT ON"
    else:
        reading = "3 INCONCLUSIVE"
    print(f"\nREADING (section 7): {reading} (resource AUC {a_cc:.3f}, worst case {a_wc:.3f}; share {gov['point']:.3f} "
          f"[{gov['lo']:.3f}, {gov['hi']:.3f}])")
    print("\n## M2: R set, best by clear rate vs best by R's raw one-hand mean (exits with 2+ distinct R-set rates)")
    tot = diff = 0
    for r in rows:
        if "fatal" in r:
            continue
        rk = [m for m in r["moves"] if m["in_r"] and m["kind"] == "sell_buy" and m.get("feasible")]
        keys = [_key(m) for m in rk]
        rates = {r["rate_sel"].get(k) for k in keys}
        if len(rk) < 2 or len(rates) < 2 or None in rates:
            continue
        tot += 1
        by_oh = max(keys, key=lambda k: r["oh"].get(k, -1e18))
        diff += by_oh != r["chosen"]["r"]["move"]
    print(f"exits {tot}; the two criteria pick different trades at {diff}")
    print("\n## M3: share of exits with a confirmed gain >= 0.10 over the observed board, by next blind")
    for g in ("Small", "Big", "Boss: other", "Boss: resource (pooled)"):
        sub = [j for j in joined if groups[g](j["b"])]
        for st in ("r", "wide25", "wide25_onehand"):
            res = opportunity(sub, st, "A", boot=300)
            print(f"{g} {st}: n {len(sub)} share {res['point']:.3f} [{res['lo']:.3f}, {res['hi']:.3f}] {res['counts']}")
    secs = [r["seconds"] for r in rows if "seconds" in r]
    if secs:
        print(f"\n## M4: seconds per exit (one core): mean {np.mean(secs):.1f}, q90 {np.quantile(secs, .9):.1f}, max {max(secs):.1f}")


def opportunity(js: list[dict], st: str, bank: str, boot: int = 2000) -> dict:
    """Section 7 share over the fixed denominator `js`: 'yes' counts in every bound; 'unresolved' and 'unknown' count
    as no in the lower and as yes in the upper bound; 'empty' (no feasible move) is zero in both (Sol r3 findings 1-2).
    Bootstrap: deals resampled, and confirmation seed indices resampled jointly across exits and contrasts."""
    def status(j, idx=None, ref="observed"):
        r = j["r"]
        if j["status"] != "ok":
            return "unknown"
        c = r["chosen"][st]
        if c["status"] != "ok":
            return c["status"]
        cf = r["conf"].get(bank, {})
        if c["move"] not in cf or ref not in cf:
            return "unknown"
        return gain_status(cf[c["move"]]["flags"], cf[ref]["flags"], idx)
    st0 = [status(j) for j in js]
    n = max(1, len(js))
    counts = {k: st0.count(k) for k in ("yes", "no", "unresolved", "unknown", "empty")}
    point = counts["yes"] / n
    point_nt = sum(status(j, ref="none") == "yes" for j in js) / n
    rng = np.random.default_rng(24)
    deals = sorted({int(j["b"]["seed"]) for j in js})
    by = {d: [j for j in js if int(j["b"]["seed"]) == d] for d in deals}
    lo_s, hi_s = [], []
    for _ in range(boot if js else 0):
        dd = rng.choice(len(deals), len(deals))
        idx = rng.integers(0, 256, 256)
        rr = [j for i in dd for j in by[deals[i]]]
        ss = [status(j, idx) for j in rr]
        m = max(1, len(rr))
        lo_s.append(sum(s == "yes" for s in ss) / m)
        hi_s.append(sum(s in ("yes", "unresolved", "unknown") for s in ss) / m)
    return {"point": point, "point_nt": point_nt, "counts": counts,
            "lo": float(np.quantile(lo_s, 0.025)) if lo_s else float("nan"),
            "hi": float(np.quantile(hi_s, 0.975)) if hi_s else float("nan")}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("cmd", choices=("score", "summary"))
    p.add_argument("--replay", required=True)
    p.add_argument("--res", required=True)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--sample-mod", type=int, default=1)
    p.add_argument("--deals", default="952000-952449", help="the replay's deal range (verify checks it exactly)")
    p.add_argument("--copy", type=int, choices=(1, 2, 3), default=1)
    p.add_argument("--pool", nargs="*", default=[], help="summary: more REPLAY:RES:COPY triples pooled with --replay/--res/--copy")
    a = p.parse_args()
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    {"score": cmd_score, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    main()
