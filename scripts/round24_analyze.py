"""Round 24 facts pass 2 analysis (notes/decisions/rust_port/round24/facts2_plan.md sections 4-7).

Usage:
    python scripts/round24_analyze.py score  --replay OUT --res RES [--workers 8] [--deals 952000-952449] [--sample-mod 1]
    python scripts/round24_analyze.py summary --replay OUT --res RES

`score` writes one JSON line per captured exit to RES/exits.jsonl (resumable: done (deal, step) pairs are skipped):
the sanitized exit's moves, the selection-bank clear rates, each set's selected move, and the confirmation-bank flags of
the observed board, the no-trade board and the selected moves (bank B as well at pre-boss exits before a resource boss).
`summary` joins every exit to its replayed next blind, checks the entry, and prints M1-M4 and the section 7 reading.
"""
from __future__ import annotations

import argparse
import gzip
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


def exits_of(replay: Path):
    for p in sorted((replay / "exits").glob("*.json.gz")):
        yield from json.load(gzip.open(p, "rt"))["exits"]


def observed_move(x: dict) -> dict | None:
    if x["r_outcome"] != "swap":
        return None
    c = x["r_choice"]
    return {"kind": "sell_buy", "i": c["i"], "slot": c["slot"], "buy_sid": c["buy_sid"], "a": c["a"],
            "sell_key": c["sell_key"], "buy_key": c["buy_key"]}


def _key(m: dict | None) -> str:
    return "none" if m is None else f"{m['kind']}:{m['i']}:{m['buy_sid']}"


def onehand(snap: dict, s: dict, deal: int, visit: int, moves: list[dict]) -> dict[str, float]:
    """R's one-hand mean(new) of each move's post-trade board (R's Estimator on the raw snapshot, pre-flight on the
    sanitized dict); the criterion compared with the clear rate on the same wide set."""
    import replacement_rule as rao
    import round24_clear as rc
    est = rao.Estimator(snap, deal, visit)
    out = {"none": float(est.scores(snap).mean())}
    for m in moves:
        try:
            out[_key(m)] = float(est.scores(rc.apply(s, m)).mean())
        except Exception:  # noqa: BLE001
            out[_key(m)] = float("nan")
    return out


def pick(moves: list[dict], rate: dict[str, float], crit: dict[str, float] | None = None) -> dict | None:
    """The selected move: the highest selection-bank clear rate (or `crit`); ties to the lower held index (buy-only
    first), then the lower offer slot."""
    if not moves:
        return None
    score = crit if crit is not None else rate
    return max(moves, key=lambda m: (score.get(_key(m), -1.0), -(m["i"] if m["i"] is not None else -1), -m["slot"]))


def score_exit(x: dict) -> dict:
    import round24_clear as rc
    t0 = time.perf_counter()
    snap, deal = x["snapshot"], x["deal"]
    out = {"deal": deal, "step": x["step"], "visit": x["visit"], "blinds_done": x["blinds_done"],
           "r_outcome": x["r_outcome"], "boss": snap["round_resets"]["blind_choices"]["Boss"],
           "ante": int(snap["round_resets"]["ante"]), "errors": {}}
    try:
        s = rc.sanitize(snap)
    except Exception as ex:  # noqa: BLE001
        out["errors"]["sanitize"] = repr(ex)[:200]
        out["seconds"] = time.perf_counter() - t0
        return out
    moves = [m for m in rc.candidates(s, x["sellable"], x["hidden"], x["owns_stone"])]
    out["n_moves"] = len(moves)
    out["move_errors"] = sum("error" in m for m in moves)
    ok = [m for m in moves if "error" not in m]
    seen, uniq = {}, []
    for m in ok:                                   # identical boards scored once
        bk = json.dumps(m["board_key"])
        if bk not in seen:
            seen[bk] = _key(m)
            uniq.append(m)
        m["dup_of"] = seen[bk]
    rate, flags_sel = {}, {}
    for m in [None, *uniq]:
        try:
            f, recs = rc.clear_rate(s, m, SEL)
            rate[_key(m)] = float(f.mean())
            flags_sel[_key(m)] = f.astype(int).tolist()
            if m is None:
                out["entry"] = {k: recs[0][k] for k in ("blind", "chips_target", "hands", "discards", "hand_size")}
        except Exception as ex:  # noqa: BLE001
            out["errors"][f"sel:{_key(m)}"] = repr(ex)[:200]
    for m in ok:
        rate.setdefault(_key(m), rate.get(m["dup_of"], -1.0))
    sets = {"r": [m for m in ok if m["in_r"] and m["kind"] == "sell_buy"],
            "wide25": [m for m in ok if m["reserve_ok"]], "wide0": ok}
    oh = onehand(snap, s, deal, x["visit"], sets["wide25"]) if sets["wide25"] else {}
    chosen = {k: pick(v, rate) for k, v in sets.items()}
    chosen["wide25_onehand"] = pick(sets["wide25"], rate, oh) if sets["wide25"] else None
    obs = observed_move(x)
    out.update(sets={k: len(v) for k, v in sets.items()}, rate_sel=rate,
               chosen={k: (None if m is None else {kk: m[kk] for kk in ("kind", "i", "slot", "buy_sid", "sell_key",
                                                                        "buy_key", "a", "in_r", "reserve_ok")})
                       for k, m in chosen.items()},
               onehand=oh, observed=_key(obs),
               r_best=[x["r_row"].get("sell_index"), x["r_row"].get("buy_slot")] if x["r_row"].get("sell_key") else None,
               r_passing=int(x["r_row"].get("passing") or 0))
    nxt = out.get("entry", {}).get("blind")
    banks = {"A": CONF_A}
    if nxt in RESOURCE:
        banks["B"] = CONF_B
    conf = {}
    for b, seeds in banks.items():
        conf[b] = {}
        for m in {_key(m): m for m in [None, obs, *chosen.values()]}.values():
            try:
                f, recs = rc.clear_rate(s, m, seeds)
                conf[b][_key(m)] = {"flags": "".join(str(int(v)) for v in f),
                                    "refused": sum(bool(r["refused"]) for r in recs),
                                    "saved": sum(bool(r["saved"]) for r in recs)}
            except Exception as ex:  # noqa: BLE001
                out["errors"][f"conf{b}:{_key(m)}"] = repr(ex)[:200]
    out["conf"] = conf
    out["seconds"] = time.perf_counter() - t0
    return out


def _work(x: dict) -> dict:
    try:
        return score_exit(x)
    except Exception as ex:  # noqa: BLE001 (an exit-level failure is a counted unknown)
        return {"deal": x["deal"], "step": x["step"], "fatal": repr(ex)[:300]}


def cmd_score(a) -> None:
    res = Path(a.res)
    res.mkdir(parents=True, exist_ok=True)
    path = res / "exits.jsonl"
    done = set()
    if path.exists():
        for line in open(path):
            d = json.loads(line)
            done.add((d["deal"], d["step"]))
    lo, hi = (int(v) for v in a.deals.split("-"))
    todo = [x for x in exits_of(Path(a.replay)) if lo <= x["deal"] <= hi and (x["deal"], x["step"]) not in done
            and (a.sample_mod == 1 or x["deal"] % a.sample_mod == 0 or nxt_is_resource_boss(x))]
    print(f"{len(todo)} exits to score ({len(done)} done)", flush=True)
    with ProcessPoolExecutor(a.workers) as pool, open(path, "a") as f:
        for k, r in enumerate(pool.map(_work, todo, chunksize=1)):
            f.write(json.dumps(r) + "\n")
            f.flush()
            if k % 50 == 0:
                print(f"{k + 1}/{len(todo)} {time.strftime('%H:%M:%S')}", flush=True)


def nxt_is_resource_boss(x: dict) -> bool:
    """A pre-boss exit (Big beaten, Boss upcoming) whose boss is a resource boss: always scored (plan section 8)."""
    rr = x["snapshot"]["round_resets"]
    st = rr.get("blind_states") or {}
    return st.get("Big") in ("Defeated", "Skipped") and st.get("Boss") != "Defeated" and rr["blind_choices"]["Boss"] in RESOURCE


# ------------------------------------------------------------------------------------------------ summary
def auc(scores, ys) -> float:
    pos = [s for s, y in zip(scores, ys) if y]
    neg = [s for s, y in zip(scores, ys) if not y]
    if not pos or not neg:
        return float("nan")
    tot = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return tot / (len(pos) * len(neg))


def paired(fa: str, fb: str, idx=None) -> tuple[float, float]:
    a = np.frombuffer(fa.encode(), dtype=np.uint8) - 48
    b = np.frombuffer(fb.encode(), dtype=np.uint8) - 48
    if idx is not None:
        a, b = a[idx], b[idx]
    d = a.astype(float) - b
    n, g, q = len(d), d.mean(), (d != 0).mean()
    se = math.sqrt(max(q - g * g, 0.0) / (n - 1)) if n > 1 else float("inf")
    return g, se


def load_replay(replay: Path) -> tuple[dict, list[dict]]:
    from raw_files import read_bytes
    p = replay / "results.json"
    data = json.loads(read_bytes(str(p if p.exists() else replay / "results.json.gz")))
    blinds = {}
    for r in data["results"]:
        for b in r["blinds"]:
            blinds[(int(b["seed"]), int(b["blind_no"]))] = b
    return blinds, data["results"]


def cmd_summary(a) -> None:
    blinds, _ = load_replay(Path(a.replay))
    rows = [json.loads(line) for line in open(Path(a.res) / "exits.jsonl")]
    fatal = [r for r in rows if "fatal" in r]
    rows = [r for r in rows if "fatal" not in r]
    matched, unmatched = [], []
    for r in rows:
        b = blinds.get((r["deal"], r["blinds_done"] + 1))
        e = r.get("entry")
        ok = (b is not None and e is not None and b["blind_key"] == e["blind"] and int(b["target"]) == int(e["chips_target"])
              and int(b["entry_hands_left"]) == e["hands"] and int(b["entry_discards_left"]) == e["discards"])
        (matched if ok else unmatched).append(r)
        if ok:
            r["y"] = b["outcome"] == "beaten"
            r["slot"] = b["slot"]
            r["next"] = b["blind_key"]
    print(f"exits {len(rows) + len(fatal)}: fatal {len(fatal)}, unmatched entry {len(unmatched)}, matched {len(matched)}")
    for r in unmatched[:10]:
        b = blinds.get((r["deal"], r["blinds_done"] + 1))
        print("  unmatched", r["deal"], r["step"], r.get("entry"), None if b is None else
              {k: b[k] for k in ("blind_key", "target", "entry_hands_left", "entry_discards_left", "slot")})
    # M1
    def p_obs(r):
        c = r.get("conf", {}).get("A", {}).get(r["observed"])
        return None if c is None else c["flags"].count("1") / len(c["flags"])
    print("\n## M1: p(observed board, next blind), bank A, vs the replayed outcome")
    print("group | n | cleared | mean p | AUC | Brier | base-rate Brier")
    groups = {"Small": lambda r: r["slot"] == "Small", "Big": lambda r: r["slot"] == "Big",
              "Boss: resource (pooled)": lambda r: r["next"] in RESOURCE,
              **{f"Boss: {k}": (lambda k: lambda r: r["next"] == k)(k) for k in RESOURCE},
              "Boss: other": lambda r: r["slot"] == "Boss" and r["next"] not in RESOURCE}
    m1 = {}
    for g, f in groups.items():
        sel = [(p_obs(r), r["y"]) for r in matched if f(r) and p_obs(r) is not None]
        if not sel:
            continue
        ps, ys = [p for p, _ in sel], [y for _, y in sel]
        br = float(np.mean([(p - y) ** 2 for p, y in sel]))
        base = float(np.mean(ys))
        m1[g] = auc(ps, ys)
        print(f"{g} | {len(sel)} | {base:.3f} | {np.mean(ps):.3f} | {m1[g]:.3f} | {br:.3f} | {np.mean([(base - y) ** 2 for y in ys]):.3f}")
    # cohort and opportunity
    cohort = [r for r in matched if r["next"] in RESOURCE]
    print(f"\n## Section 7: resource cohort {len(cohort)} pre-boss exits")
    for st in SETS:
        res = opportunity(cohort, st, "A")
        print(f"set {st}: confirmed >=0.10 over observed {res['point']:.3f} (CI {res['lo']:.3f}-{res['hi']:.3f}); "
              f"unresolved {res['unresolved']}, unknown {res['unknown']}, no move {res['none']}; vs no-trade {res['point_nt']:.3f}")
        if st == "wide25":
            gov = res
    resB = opportunity(cohort, "wide25", "B")
    print(f"bank B sensitivity (wide25): {resB['point']:.3f} (CI {resB['lo']:.3f}-{resB['hi']:.3f})")
    a_res = m1.get("Boss: resource (pooled)", float("nan"))
    if a_res >= 0.70 and gov["point"] >= 0.15 and gov["lo"] >= 0.08:
        reading = "1 CANDIDATE"
    elif a_res >= 0.70 and gov["hi"] < 0.15:
        reading = "2 LITTLE TO ACT ON"
    else:
        reading = "3 INCONCLUSIVE"
    print(f"\nREADING (section 7): {reading} (resource AUC {a_res:.3f}, share {gov['point']:.3f} [{gov['lo']:.3f}, {gov['hi']:.3f}])")
    # M2, M3 (all exits), M4
    print("\n## M2: R set, best by clear rate vs R's logged best pair (exits with 2+ distinct selection rates)")
    diff = tot = 0
    for r in matched:
        c = (r.get("chosen") or {}).get("r")
        if c is None or r.get("r_best") is None:
            continue
        rates = {v for k, v in r["rate_sel"].items() if k != "none"}
        if len(rates) < 2:
            continue
        tot += 1
        diff += [c["i"], c["slot"]] != [int(v) for v in r["r_best"]]
    print(f"exits with 2+ distinct R-set rates: {tot}; best by clear rate differs from R's best by mean(new): {diff}")
    print("\n## M3: confirmed gains over the observed board, all matched exits, by next blind")
    for g, f in (("Small", groups["Small"]), ("Big", groups["Big"]), ("Boss other", groups["Boss: other"]),
                 ("Boss resource", groups["Boss: resource (pooled)"])):
        sub = [r for r in matched if f(r)]
        for st in ("r", "wide25"):
            res = opportunity(sub, st, "A", boot=200)
            print(f"{g} {st}: n {len(sub)} share {res['point']:.3f} [{res['lo']:.3f}, {res['hi']:.3f}]")
    secs = [r["seconds"] for r in rows if "seconds" in r]
    if secs:
        print(f"\n## M4: seconds per exit (one core): mean {np.mean(secs):.1f}, q90 {np.quantile(secs, .9):.1f}, max {max(secs):.1f}")


def opportunity(rows: list[dict], st: str, bank: str, boot: int = 2000, g: float = 0.10) -> dict:
    """Share of rows with a confirmed gain >= g of set `st`'s selected move over the observed board (plan section 4)."""
    def status(r, idx=None, ref="observed"):
        ch = r.get("chosen", {}).get(st)
        if ch is None:
            return "none"
        k = f"{ch['kind']}:{ch['i']}:{ch['buy_sid']}"
        cf = r.get("conf", {}).get(bank, {})
        refk = r["observed"] if ref == "observed" else "none"
        if k not in cf or refk not in cf:
            return "unknown"
        gain, se = paired(cf[k]["flags"], cf[refk]["flags"], idx)
        if gain >= g and gain - 1.645 * se > 0:
            return "yes"
        if abs(gain - g) <= 2 * se:
            return "unresolved"
        return "no"
    st0 = [status(r) for r in rows]
    n = max(1, len(rows))
    point = sum(s == "yes" for s in st0) / n
    point_nt = sum(status(r, ref="none") == "yes" for r in rows) / n
    rng = np.random.default_rng(24)
    deals = sorted({r["deal"] for r in rows})
    by = {d: [r for r in rows if r["deal"] == d] for d in deals}
    nseed = len(CONF_A)
    lo_s, hi_s = [], []
    for _ in range(boot if rows else 0):
        dd = rng.choice(len(deals), len(deals))
        idx = rng.integers(0, nseed, nseed)
        rr = [r for i in dd for r in by[deals[i]]]
        ss = [status(r, idx) for r in rr]
        m = max(1, len(rr))
        lo_s.append(sum(s == "yes" for s in ss) / m)
        hi_s.append(sum(s in ("yes", "unresolved", "unknown") for s in ss) / m)
    lo = float(np.quantile(lo_s, 0.025)) if lo_s else float("nan")
    hi = float(np.quantile(hi_s, 0.975)) if hi_s else float("nan")
    return {"point": point, "lo": lo, "hi": hi, "point_nt": point_nt, "unresolved": st0.count("unresolved"),
            "unknown": st0.count("unknown"), "none": st0.count("none")}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("cmd", choices=("score", "summary"))
    p.add_argument("--replay", required=True)
    p.add_argument("--res", required=True)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--deals", default="952000-952449")
    p.add_argument("--sample-mod", type=int, default=1)
    a = p.parse_args()
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    {"score": cmd_score, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    main()
