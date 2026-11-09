"""Builder A diagnostic (step 6 rows): play one 2.1 game natively on 0.2.3 (as play_rows.py) and diff each shop
decision's snapshot with 42404f6's recorded one (converted, 42404f6's sort_ids restored), printing the first decisions
whose state differs and the differing paths (rng / sim / schema left out). Usage: diag_native.py TAG SEED [N_SHOW]"""
import copy, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import s3_records as R  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
from evaluate import make_env  # noqa: E402

SKIP = {"rng", "sim", "schema"}


def diff(a, b, path="", out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if not path and k in SKIP:
                continue
            if k not in a or k not in b:
                out.append(f"{path}/{k}: {'missing py' if k not in a else 'missing rs'}")
            else:
                diff(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: len py={len(a)} rs={len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out)
    elif a != b and not (isinstance(a, float) and isinstance(b, float) and a != a and b != b):
        out.append(f"{path}: py={str(a)[:80]} rs={str(b)[:80]}")
    return out


def main():
    tag, seed = sys.argv[1], int(sys.argv[2])
    show = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    g = R.GameRecords(R.VISITS / tag / f"s{seed}.jsonl.gz")
    rec = [r for r in g.recs if r["kind"] in ("decision", "cashout")]
    env = make_env()
    model = rss.HandModel("greedy")
    model.bind(env)
    ctrl = rss.ShopController(g.end()["arm"])
    snaps = []
    orig_act, orig_obs = ctrl.act, ctrl.observe

    def act(snap, phase, mask, table):
        snaps.append(("decision", copy.deepcopy(snap.d)))
        return orig_act(snap, phase, mask, table)

    def observe(snap, phase, game=None):
        if phase == "round_eval" and snap is not None:
            snaps.append(("cashout", copy.deepcopy(snap.d)))
        return orig_obs(snap, phase, game=game)
    ctrl.act, ctrl.observe = act, observe
    import pickle
    cache = Path(f"/tmp/jru/native_{tag}_{seed}.pkl")
    if cache.exists():
        snaps = pickle.loads(cache.read_bytes())
    else:
        model.start(seed)
        rss.play_seed(env, model, ctrl, seed, events=[], decisions=[])
        cache.write_bytes(pickle.dumps(snaps))
    rec = [r for r in rec if r["kind"] == "decision"]
    snaps = [x for x in snaps if x[0] == "decision"]
    shown = 0
    for i, (r, (kind, d)) in enumerate(zip(rec, snaps)):
        py = R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])
        dd = diff(py, d)
        if r["kind"] != kind:
            print(i, "kind py", r["kind"], "rs", kind)
        if dd:
            print(f"#{i} {r['kind']} step {r['step']}: {len(dd)} paths differ")
            for x in dd[:25]:
                print("   ", x)
            shown += 1
            if shown >= show:
                break
    print("records", len(rec), "native snaps", len(snaps))


if __name__ == "__main__":
    main()
