"""Stage 0 (x) PROTOTYPE, Rust side: run RustBoardSequence on every sample of seq_py.py's dump and compare it with
Python's log at every checkpoint. The Rust side reads from the dump only the inputs (base, board spec, the draws as
sort ids, the caller's combo list per hand); Python's results are read only for the comparison.
Usage: seq_rs.py DUMP.jsonl [--diffs]"""
import collections, copy, json, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802"), os.path.dirname(os.path.abspath(__file__))]
import canon
from rust_board_sequence import RustBoardSequence
from jackdaw.core import Game

SHOW = "--diffs" in sys.argv
#: control py_raw_jokers: compare with Python's bare joker export (round 3 dumps; no per-frame values)
JK = "jokers_after_raw" if os.environ.get("S0X_CONTROL") == "py_raw_jokers" else "jokers_after"
lines = open(sys.argv[1]).read().splitlines()
head = json.loads(lines[0]); base = canon.from_json_compatible(head["base"])
#: fields compared per card / joker (the converter's snapshot form on both sides)
CARD_KEYS = ("center", "front", "base", "ability", "edition", "seal", "stickers", "costs")


def diff(p, r, path=""):
    """Leaf differences between Python's exported dict and Rust's (keys missing on one side reported as such)."""
    out = []
    if isinstance(p, dict) and isinstance(r, dict):
        for k in sorted(set(p) | set(r), key=str):
            if k not in r: out.append(f"{path}.{k}: py={p[k]!r} rs=<missing>")
            elif k not in p: out.append(f"{path}.{k}: py=<missing> rs={r[k]!r}")
            else: out += diff(p[k], r[k], f"{path}.{k}")
    elif p != r and not (isinstance(p, (int, float)) and isinstance(r, (int, float)) and float(p) == float(r)):
        out.append(f"{path}: py={p!r} rs={r!r}")
    return out


def card_diff(p, r):
    return [d for k in CARD_KEYS for d in diff(p.get(k), r.get(k), k)]


def jokers_diff(pj, rj):
    if [i for i, _ in pj] != [i for i, _ in rj]:
        return [f"joker set py={[i for i, _ in pj]} rs={[i for i, _ in rj]}"]
    return [f"j{i}:{d}" for (i, p), (_, r) in zip(pj, rj) for d in card_diff(p, r)]


def rng_diff(p, r):
    """Python's SEQ streams vs Rust's, on the keys Python drew; plus Rust-only keys (listed, not a mismatch)."""
    bad = [f"{k}: py={v} rs={r.get(k)}" for k, v in p.items() if r.get(k) != v]
    return bad, sorted(k for k in r if k not in p)


T = collections.defaultdict(collections.Counter)    # board -> counters
EX = collections.defaultdict(list)                  # board -> example differences
t_all = time.perf_counter(); n_samples = 0
for ln in lines[1:]:
    spec = canon.from_json_compatible(json.loads(ln)); name = spec["name"]; c = T[name]
    for s in spec["samples"]:
        n_samples += 1
        seq = RustBoardSequence(base, spec, s["k"], head["hands"], head["discards"], head["seq_hands"])
        total = 0.0; ok_sample = True
        for i, ph in enumerate(s["hands"]):
            r, h = divmod(i, head["seq_hands"])
            size = max(1, min(seq.hand_size, head["max_size"]))
            ids = s["draws"][i][:size]
            c["hands"] += 1
            if ids != ph["ids"]:
                c["hand ids differ"] += 1; EX[name].append((s["k"], i, "ids", size, ph["size"])); ok_sample = False; break
            ro = seq.play(ids, ph["combos"])
            total += ro["total"]
            c["winner eq"] += ro["winner"] == ph["winner"]
            sc_eq = all(ro[f] == ph[f] or float(ro[f]) == float(ph[f]) for f in ("total", "chips", "mult")) and ro["hand_type"] == ph["hand_type"]
            c["score eq"] += sc_eq
            c["dollars_earned eq"] += ro["dollars_earned"] == ph["dollars_earned"]
            c["jokers_removed eq"] += sorted(ro["jokers_removed"]) == sorted(i_ for i_ in ph["jokers_removed"] if i_ is not None)
            bad, extra = rng_diff(ph["rng_after"], ro["rng_after"])
            c["rng eq"] += not bad
            for k in extra: c[f"rust-only stream after play: {k}"] += 1
            cd = [f"{sid}:{d}" for sid in ph["cards_after"] for d in card_diff(ph["cards_after"][sid], ro["cards_after"][int(sid)])]
            jd = jokers_diff(ph[JK if JK in ph else "jokers_after"], ro["jokers_after"])
            ld = diff(ph["levels_after"], ro["levels_after"])
            md = cd + jd + ld + diff([x["sort_id"] for x in ph["consumables_after"]], [x["sort_id"] for x in ro["consumables_after"]])
            c["mutations eq"] += not md
            st = diff(ph["state_after"], ro["state_after"])
            c["state eq"] += not st
            c["destroyed (py keeps)"] += len(ro["destroyed"])
            probs = [("winner", ro["winner"], ph["winner"])] if ro["winner"] != ph["winner"] else []
            if not sc_eq:   # rule-fix gate (plan section 1, difference 1): the same play with the in-hand dollar sources off
                jn = {j["center"] for j in seq.last_board["areas"]["jokers"]}
                gd = copy.deepcopy(seq.last_board); stripped = []
                for cd_ in gd["areas"]["hand"]:
                    if cd_["seal"] == "Gold": cd_["seal"] = None; stripped.append(cd_["sort_id"])
                gt = Game.from_dict(gd).preview_play(tuple(ro["winner"])).total if stripped and jn & {"j_bull", "j_bootstraps"} else None
                c["score diff, Bull/Bootstraps board"] += bool(jn & {"j_bull", "j_bootstraps"})
                c["dollar_buffer gate eq (Gold seals off)"] += gt == ph["total"]
                probs.append(("gate", {"gold_seals_stripped": stripped, "rs_total_gate": gt, "py_total": ph["total"]}))
            if not sc_eq: probs.append(("score", {f: ro[f] for f in ("total", "chips", "mult", "hand_type")}, {f: ph[f] for f in ("total", "chips", "mult", "hand_type")}))
            if ro["dollars_earned"] != ph["dollars_earned"]: probs.append(("dollars_earned", ro["dollars_earned"], ph["dollars_earned"]))
            if bad: probs.append(("rng", bad))
            if md: probs.append(("mutations", md[:8]))
            if st: probs.append(("state", st))
            if probs: EX[name].append((s["k"], i, probs))
            if h == head["seq_hands"] - 1:
                pr, rr_ = s["rounds"][r], ro["round"]
                c["rounds"] += 1
                c["paid eq"] += rr_["paid"] == pr["paid"]
                bad, extra = rng_diff(pr["rng_after"], rr_["rng_after"])
                c["round rng eq"] += not bad
                for k in extra: c[f"rust-only stream after round: {k}"] += 1
                jd = jokers_diff(pr[JK if JK in pr else "jokers_after"], rr_["jokers_after"])
                jd += diff([x["sort_id"] for x in pr["consumables_after"]], [x["sort_id"] for x in rr_["consumables_after"]])
                c["round jokers eq"] += not jd
                st = diff(pr["state_after"], rr_["state_after"])
                c["round state eq"] += not st
                c["pool_flags eq"] += pr["pool_flags"] == rr_["pool_flags"]
                probs = []
                if rr_["paid"] != pr["paid"]: probs.append(("paid", rr_["paid"], pr["paid"], {k: rr_[k] for k in ("cashout", "eor_delta", "gold_held")}))
                if bad: probs.append(("round rng", bad))
                if jd: probs.append(("round jokers", jd[:8]))
                if st: probs.append(("round state", st))
                if pr["pool_flags"] != rr_["pool_flags"]: probs.append(("pool_flags", pr["pool_flags"], rr_["pool_flags"]))
                if probs: EX[name].append((s["k"], i, "ROUND", probs))
        if ok_sample:
            mean = total / len(s["hands"])
            c["samples"] += 1
            c["mean eq"] += mean == s["mean"]
            c["dollars eq"] += seq.dollars == s["dollars"]
            if mean != s["mean"] or seq.dollars != s["dollars"]:
                EX[name].append((s["k"], "SAMPLE", ("mean", mean, s["mean"]), ("dollars", seq.dollars, s["dollars"])))
        for k, v in seq.undone.items(): c[f"undone: {k}"] += v
dt = time.perf_counter() - t_all
print(f"# dump {os.path.basename(sys.argv[1])} seed {head['seed']} variant {head['variant']}")
for name, c in T.items():
    keys = ["hands", "winner eq", "score eq", "dollars_earned eq", "jokers_removed eq", "rng eq", "mutations eq", "state eq",
            "rounds", "paid eq", "round rng eq", "round jokers eq", "round state eq", "pool_flags eq", "samples", "mean eq", "dollars eq"]
    print(name, json.dumps({k: c[k] for k in keys}))
    print("   other:", json.dumps({k: v for k, v in sorted(c.items()) if k not in keys}))
    for e in EX[name][: (50 if SHOW else 4)]:
        print("   ", e)
print(f"samples {n_samples}  {dt:.1f}s  {dt / max(1, n_samples):.2f} s/sample")
