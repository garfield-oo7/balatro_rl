"""Rust (0.2.3) side of the lockstep converter walk (Stage 0 PROTOTYPE). Usage: walk_rs.py WALK.jsonl [--quiet]
Per step t (Python state S_t, action a_t, Python state S_{t+1}):
  LOAD   : Game.from_dict(conv(S_t)) succeeds; re-export equals conv(S_t) (else: fields Rust rewrites on import).
  XFER   : from_dict(conv(S_t)).step(a_t).to_dict() vs conv(S_{t+1})  -> engine x converter per step.
  NATIVE : Rust game from the same seed, same tape, vs conv(S_t) until the first difference.
Diffs are grouped by path pattern; a fixed IGNORE list holds the differences already in field_audit.md."""
import collections, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "upstream_0ca1802"))
import canon
from jackdaw.core import Game, GameBuilder

IGNORE = [r"\$\.areas\.(deck|hand|discard|play)\[\*\]\.costs\.(cost|sell_cost)",  # A6
          r"\$\.game\.orbital_choices.*", r"\$\.rng\.streams\.orbital"]           # A4 (G40)

def norm_ids(d):
    """Replace every sort_id by its rank among the state's sort_ids (only order carries meaning)."""
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    cards = [c for area in d["areas"].values() for c in area] + list(d.get("sim", {}).get("pending_deck_bottom", []))
    order = {sid: i for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards: c["sort_id"] = order[c["sort_id"]]
    d.get("sim", {}).pop("next_sort_id", None)
    return canon.from_json_compatible(d)

AGG = collections.Counter(); EX = {}

BS_IGNORE = {"$.current_round.hands_left", "$.current_round.discards_left"}  # A7: before the blind is set

def grouped(a, b, tag=None):
    a, b = norm_ids(a), norm_ids(b)
    g = collections.OrderedDict()
    for ln in canon.diff(a, b, limit=100000):
        path, _, vals = ln.partition(": ")
        k = re.sub(r"\[\d+\]", "[*]", path)
        if any(re.fullmatch(p, k) for p in IGNORE): continue
        if a.get("phase") == "blind_select" and b.get("phase") == "blind_select" and k in BS_IGNORE: continue
        g.setdefault(k, []).append(vals)
    if tag:
        for k, v in g.items():
            AGG[(tag, k)] += 1; EX.setdefault((tag, k), f"{seed} {v[0]}")
    return g

def fmt(g, n=8):
    return "; ".join(f"{k} x{len(v)} ({v[0]})" for k, v in list(g.items())[:n])

rows = [json.loads(l) for l in open(sys.argv[1])]
seed = rows[0]["snap"]["run"]["seed"]
native = GameBuilder(seed=seed).build(); native_live = True
summary = collections.Counter(); first_native = None; xfer_fail = []
for i, r in enumerate(rows):
    conv = canon.from_json_compatible(r["snap"])
    try:
        g = Game.from_dict(conv)
    except Exception as e:
        print(f"t={r['t']} LOAD FAIL {r['snap']['phase']}: {str(e)[:300]}"); summary["load_fail"] += 1; continue
    re_d = grouped(conv, g.to_dict())
    if re_d: summary["reexport_diff"] += 1
    if re_d and "--quiet" not in sys.argv: print(f"t={r['t']} RE-EXPORT {fmt(re_d)}")
    if native_live:
        nd = grouped(native.to_dict(), conv)
        if nd:
            first_native = (r["t"], conv["phase"], fmt(nd)); native_live = False
    if r["action"] is None: break
    nxt = canon.from_json_compatible(rows[i + 1]["snap"])
    try:
        g.step(r["action"]); xd = grouped(g.to_dict(), nxt, tag=(conv['phase'], r['action'][0]))
    except Exception as e:
        xd = {"STEP-ERROR": [str(e)[:200]]}
    summary["xfer_steps"] += 1
    if xd:
        summary["xfer_diff"] += 1; xfer_fail.append(r["t"])
        if "--quiet" not in sys.argv: print(f"t={r['t']} XFER {conv['phase']} {r['action']}: {fmt(xd)}")
    if native_live:
        try: native.step(r["action"])
        except Exception as e: first_native = (r["t"], "step-error", str(e)[:200]); native_live = False
json.dump([[list(k[0]), k[1], v, EX[k]] for k, v in AGG.items()], open(sys.argv[1] + ".agg.json", "w"))
print("SUMMARY", seed, dict(summary), "native first diff:", first_native[:2] if first_native else None)
if first_native: print("  native diff at", first_native)
