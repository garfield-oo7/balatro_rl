"""Builder A, step 6: regenerate `play_seed` games on 0.2.3 (the 2.1 driver: greedy hand player on evaluate.make_env(),
or for run07_s1 + B / C the checkpoint on make_env(honest_menu=True), + the arm's controller) and compare each row, its events and its shop decisions with
42404f6's 2.1 records of the same seed. Writes one JSON per game to OUT and prints a line per game.
Usage: play_rows.py OUT TAG SEED [SEED ...]"""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import s3_records as R  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
from evaluate import make_env  # noqa: E402

SECONDS = ("valuation_seconds", "decision_seconds")


def first_divergence(recs, decisions, events):
    dec = [r for r in recs if r["kind"] == "decision"]
    py = [(r["step"], r["phase"], r["decision"], r.get("rule") or "", R.canon.from_json_compatible(r.get("event")))
          for r in dec]
    rs = [(s, ph, a, rule, ev) for (s, ph, a, rule), ev in zip(decisions, events)]
    if any(r["via"] == "restrict" for r in dec):       # arm B: the recorder wrote the shop-phase steps only
        rs = [x for x in rs if x[1] == "shop"]
    for i, (p, q) in enumerate(zip(py, rs)):
        if p != q:
            return {"index": i, "py": p, "rs": q}
    if len(py) != len(rs):
        return {"index": min(len(py), len(rs)), "py_len": len(py), "rs_len": len(rs)}
    return None


def row_diff(py, rs):
    out = []
    for k in py:
        if k == "visits":
            for i, (a, b) in enumerate(zip(py[k], rs.get(k, []))):
                a = R.canon.from_json_compatible(a)
                for f in a:
                    if f in SECONDS:
                        continue
                    x, y = a[f], b.get(f)
                    if not (x == y or (isinstance(x, float) and isinstance(y, float) and x != x and y != y)):
                        out.append(f"visit {i} {f}: py={x} rs={y}")
            if len(py[k]) != len(rs.get(k, [])):
                out.append(f"visits: py={len(py[k])} rs={len(rs.get(k, []))}")
        elif k not in rs:
            out.append(f"{k}: missing")
        elif py[k] != rs[k]:
            out.append(f"{k}: py={py[k]} rs={rs[k]}")
    return out


def main():
    out, tag, seeds = Path(sys.argv[1]), sys.argv[2], [int(s) for s in sys.argv[3:]]
    out.mkdir(parents=True, exist_ok=True)
    first = R.GameRecords(R.VISITS / tag / f"s{seeds[0]}.jsonl.gz").end()
    if first.get("model"):              # run07_s1 + B / C: the checkpoint on make_env(honest_menu=True) (ss.run_job)
        import os
        from sb3_contrib import MaskablePPO
        path = os.path.expanduser("~/" + first["model"].split("/", 3)[3])
        model = MaskablePPO.load(path, device="cpu")
        env = make_env(honest_menu=True)
    else:
        env = make_env()
        model = rss.HandModel("greedy")
        model.bind(env)
    for seed in seeds:
        g = R.GameRecords(R.VISITS / tag / f"s{seed}.jsonl.gz")
        end = g.end()
        ctrl = rss.ShopController(end["arm"])
        if hasattr(model, "start"):
            model.start(seed)
        events, decisions = [], []
        t0 = time.time()
        row = rss.play_seed(env, model, ctrl, seed, events=events, decisions=decisions)
        res = {"tag": tag, "seed": seed, "row": row, "row_diff": row_diff(end["row"], row),
               "first_divergence": first_divergence(g.recs, decisions, events), "seconds": time.time() - t0}
        json.dump(res, open(out / f"{tag}_s{seed}.json", "w"), default=str)
        print(tag, seed, "row equal" if not res["row_diff"] else f"row differs {res['row_diff'][:4]}",
              "| first divergence", res["first_divergence"], round(res["seconds"]), "s", flush=True)


if __name__ == "__main__":
    main()
