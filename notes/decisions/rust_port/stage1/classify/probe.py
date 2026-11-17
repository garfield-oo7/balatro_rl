"""Stage 1 step 7 PROTOTYPE: look at one tape state on both engines (py-rust023, 1 core, writes nothing).

  python -I probe.py TAPE_DIR TAPE T [area ...] [--path a.b.c ...]

Replays TAPE (p1_<seed>_<cfg>) on RunWrapper(CompatGymEnv) to walk state T and prints: the engine actions from T-3 to
T, the matched difference (scan.matched_diff), and for each named card area the cards of both engines (front:center
by sort_id rank), bottom first, with the positions that differ. --path prints a snapshot path on both sides.
"""
import difflib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JRU_TAPES", sys.argv[1])
import scan  # noqa: E402
S, bw = scan.S, scan.bw


def get(d, path):
    for k in path.split("."):
        if isinstance(d, list):
            d = [x.get(k, "<missing>") if isinstance(x, dict) else x for x in d]
        elif isinstance(d, dict):
            d = d.get(k, "<missing>")
    return d


def main():
    tape, T = sys.argv[2], int(sys.argv[3])
    args = sys.argv[4:]
    paths = [args[i + 1] for i, a in enumerate(args) if a == "--path"]
    areas = [a for i, a in enumerate(args) if a != "--path" and (i == 0 or args[i - 1] != "--path")]
    p = os.path.join(S.TAPES, f"{tape}.jsonl.gz")
    rows = list(S.lines(p))
    head, steps = rows[0], [r for r in rows if "t" in r]
    walk = {w["t"]: w for w in S.lines(os.path.join(S.TAPES, f"w{head['seed']}_{head['cfg']}.jsonl.gz"))}
    env = bw.RunWrapper(bw.make_base_env(full_combos=head["full_combos"], actions=head["actions"]))
    env.reset(seed=head["seed"])
    for r in steps:
        if r["t"] == T:
            break
        env.step(r["action"])
    py = walk[T]["snap"]
    rs = env.unwrapped.live_game.to_dict()
    print(tape, "t", T, "phase py", py["phase"], "ante", py["round_resets"]["ante"])
    for t in range(max(0, T - 3), T + 1):
        if t in walk:
            print("  action t", t, json.dumps(walk[t]["action"]))
    for k, v in scan.matched_diff(py, rs).items():
        print("  DIFF", k, v[:6])
    a, b = S.norm_ids(py), S.norm_ids(rs)
    for d in (a, b):
        d["areas"]["deck"] = list(d.get("sim", {}).get("pending_deck_bottom") or []) + d["areas"]["deck"]
    for ar in areas:
        fa = [f"{c['sort_id']}:{c.get('front')}:{c.get('center')}" for c in a["areas"][ar]]
        fb = [f"{c['sort_id']}:{c.get('front')}:{c.get('center')}" for c in b["areas"][ar]]
        print(f"  {ar}: py {len(fa)} rs {len(fb)} (bottom first)")
        for op in difflib.SequenceMatcher(None, fa, fb).get_opcodes():
            if op[0] != "equal":
                print("    ", op[0], "py", op[1], op[2], fa[op[1]:op[2]], "rs", op[3], op[4], fb[op[3]:op[4]])
    for pth in paths:
        print("  PATH", pth, "py", json.dumps(get(a, pth))[:400])
        print("  PATH", pth, "rs", json.dumps(get(b, pth))[:400])


if __name__ == "__main__":
    main()
