"""Stage 0 (vi) PROTOTYPE, Rust side of the native lockstep (py-rust023, prototype CompatGymEnv).

reset(seed=s) on the prototype (game seed str(s), table generator default_rng(s)); per recorded step: compare the
table entry for entry with 42404f6's, compare the state (conv(S_t) vs the native Rust state, sort ids by rank, the
walk_rs.py IGNORE list and its blind-select counters), then play 42404f6's chosen index. Stops at the first table
difference (past it the tape's index names a different action). Reports per run: first state difference, whether
the table was still equal there, first table difference and its cause.
Usage: native_rs.py NATIVE.jsonl.gz OUT.json"""
import collections, copy, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); S0 = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(S0, "upstream_0ca1802")]
import canon
import compat_env as ce

CFGS = {"b218_a500": (True, 500), "b218_a640": (True, 640), "b200_a500": (False, 500), "b200_a640": (False, 640)}
IGNORE = [r"\$\.areas\.(deck|hand|discard|play)\[\*\]\.costs\.(cost|sell_cost)", r"\$\.game\.orbital_choices.*",
          r"\$\.rng\.streams\.orbital"]                       # walk_rs.py: A6, A4 (field_audit.md)
BS_IGNORE = {"$.current_round.hands_left", "$.current_round.discards_left"}  # walk_rs.py: A7

def norm_ids(d):
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    cards = [c for area in d["areas"].values() for c in area] + list(d.get("sim", {}).get("pending_deck_bottom", []))
    order = {sid: i for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards: c["sort_id"] = order[c["sort_id"]]
    d.get("sim", {}).pop("next_sort_id", None)
    return d

def state_diff(py_snap, rs_dict):
    a, b = norm_ids(py_snap), norm_ids(rs_dict)
    g = collections.OrderedDict()
    for ln in canon.diff(a, b, limit=100000):
        path, _, vals = ln.partition(": ")
        k = re.sub(r"\[\d+\]", "[*]", path)
        if any(re.fullmatch(p, k) for p in IGNORE): continue
        if a.get("phase") == "blind_select" and b.get("phase") == "blind_select" and k in BS_IGNORE: continue
        g.setdefault(k, []).append(vals)
    return g

def fa(a):
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]

runs = []; agg = collections.Counter()
for line in gzip.open(sys.argv[1], "rt"):
    run = json.loads(line)
    full, slots = CFGS[run["cfg"]]
    env = ce.make_base_env(max_steps=10_000, full_combos=full, actions=slots)
    env.reset(seed=run["seed"])
    first_state = None; first_table = None; compared = 0; entries = 0; compared_before_state_diff = 0; end_rs = None
    for st in run["steps"]:
        tab = [fa(a) for a in env._action_table]
        game = env.live_game
        if "snap" in st and first_state is None:
            d = state_diff(st["snap"], game.to_dict())
            if d:
                first_state = {"t": st["t"], "phase": st["snap"]["phase"], "table_equal_here": tab == st["table"],
                               "diff": "; ".join(f"{k} x{len(v)} ({v[0]})" for k, v in list(d.items())[:6])}
        compared += 1; entries += len(st["table"])
        if first_state is None: compared_before_state_diff += 1
        if tab != st["table"]:
            i = next((j for j, (x, y) in enumerate(zip(tab, st["table"])) if x != y), min(len(tab), len(st["table"])))
            only_py = collections.Counter(e[0] for e in st["table"] if e not in tab)
            only_rs = collections.Counter(e[0] for e in tab if e not in st["table"])
            first_table = {"t": st["t"], "phase": ce._phase_str(game), "len_py": len(st["table"]), "len_rs": len(tab),
                           "first_index": i, "only_py_types": dict(only_py), "only_rs_types": dict(only_rs),
                           "state_diff_before": first_state is not None and first_state["t"] <= st["t"]}
            break
        if "action" not in st: break
        try:
            _o, _r, term, trunc, _i = env.step(st["action"])
        except Exception as e:
            end_rs = f"step_error: {type(e).__name__}: {str(e)[:150]}"; break
    runs.append({"seed": run["seed"], "cfg": run["cfg"], "py_end": run["end"], "py_steps": len(run["steps"]),
                 "compared_steps": compared, "entries": entries, "compared_before_state_diff": compared_before_state_diff,
                 "first_state_diff": first_state, "first_table_diff": first_table, "rs_error": end_rs})
    agg["runs"] += 1; agg["steps"] += compared; agg["entries"] += entries
    agg["table_diff_runs"] += first_table is not None; agg["runs_full_tape_equal"] += first_table is None and end_rs is None
json.dump({"agg": dict(agg), "runs": runs}, open(sys.argv[2], "w"), indent=1)
print("AGG", dict(agg))
for r in runs:
    print(r["seed"], r["cfg"], r["py_end"], r["compared_steps"], "/", r["py_steps"],
          "state@", (r["first_state_diff"] or {}).get("t"), "tbl_eq_there", (r["first_state_diff"] or {}).get("table_equal_here"),
          "table@", (r["first_table_diff"] or {}).get("t"), (r["first_table_diff"] or {}).get("phase"),
          (r["first_table_diff"] or {}).get("only_rs_types"), (r["first_table_diff"] or {}).get("only_py_types"), r["rs_error"] or "")
