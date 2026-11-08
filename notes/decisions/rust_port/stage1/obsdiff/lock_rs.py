"""Stage 1 Q2 obsdiff PROTOTYPE, Rust side of the native lockstep (py-rust023, prototype CompatGymEnv).

reset(seed) on the prototype, then 42404f6's recorded indices; at every recorded step compare the base observation the
env returned (reset / step) with 42404f6's element by element, the table entry for entry, and the state (conv(S_t) vs
the native Rust state, native_rs.py's state_diff). Stops at the first table difference.
Usage: lock_rs.py LOCK.jsonl.gz OUT.json"""
import collections, copy, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); S0 = os.path.join(os.path.dirname(os.path.dirname(HERE)), "stage0")
sys.path[:0] = [HERE, os.path.join(S0, "vi"), S0, os.path.join(S0, "upstream_0ca1802")]
import canon
import compat_env as ce
from obs_rs import compare

src = open(os.path.join(S0, "vi", "native_rs.py")).read()
exec(src[src.index("IGNORE = "):src.index("def fa(")])  # IGNORE, BS_IGNORE, norm_ids, state_diff, as native_rs.py

CFGS = {"b218_a500": (True, 500), "b218_a640": (True, 640), "b200_a500": (False, 500), "b200_a640": (False, 640)}


def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]


runs = []; by_col = collections.defaultdict(lambda: {"steps": 0, "examples": []}); agg = collections.Counter()
for line in gzip.open(sys.argv[1], "rt"):
    run = json.loads(line)
    full, slots = CFGS[run["cfg"]]
    env = ce.make_base_env(max_steps=10_000, full_combos=full, actions=slots)
    obs, _ = env.reset(seed=run["seed"])
    per_step = []
    for st in run["steps"]:
        game = env.live_game
        d, meta = compare(st["obs"], st["shape"], st["dtype"], obs)
        sd = state_diff(st["snap"], game.to_dict()) if "snap" in st else {}
        tab = [fa(a) for a in env._action_table]
        tab_eq = tab == st["table"] or st.get("terminal", False)
        cols = sorted({f"{k}[{c}]" for k, r, c, a, b in d})
        per_step.append({"t": st["t"], "phase": ce._phase_str(game), "obs_equal": not d and not meta, "meta": meta,
                         "cols": cols, "state_diff_keys": list(sd)[:12], "table_equal": tab_eq})
        agg["steps"] += 1; agg["obs_equal"] += (not d and not meta); agg["state_equal"] += (not sd)
        agg["obs_diff_state_equal"] += bool(d) and not sd
        for col in cols:
            e = by_col[col]; e["steps"] += 1
            if len(e["examples"]) < 6:
                ex = next(x for x in d if f"{x[0]}[{x[2]}]" == col)
                e["examples"].append({"seed": run["seed"], "t": st["t"], "phase": ce._phase_str(game), "row": ex[1],
                                      "py": ex[3], "rs": ex[4], "state_diff": {k: v[:2] for k, v in list(sd.items())[:8]}})
        if not tab_eq or "action" not in st:
            break
        obs, _r, term, trunc, _i = env.step(st["action"])
    runs.append({"seed": run["seed"], "cfg": run["cfg"], "py_end": run["end"], "steps": per_step})
json.dump({"agg": dict(agg), "by_column": dict(by_col), "runs": runs}, open(sys.argv[2], "w"), indent=1)
print("AGG", dict(agg))
for k, v in sorted(by_col.items(), key=lambda kv: -kv[1]["steps"]):
    ex = v["examples"][0]
    print(f"  {k:22s} steps {v['steps']:4d} ex {ex['seed']} t={ex['t']} {ex['phase']} row={ex['row']} py={ex['py']:.6g} rs={ex['rs']:.6g} sd={list(ex['state_diff'])[:4]}")
for r in runs:
    print(r["seed"], r["cfg"], r["py_end"], len(r["steps"]),
          [(s["t"], s["phase"], s["cols"][:4], s["state_diff_keys"][:3]) for s in r["steps"] if not s["obs_equal"]][:6])
