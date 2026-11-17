"""Stage 0 (iii)/(iv) PROTOTYPE, Rust side: rebuild every sampled hand of shopboard_py's dump as a pad-route board and
compare every structural combo's total. Usage: shopboard_rs.py DUMP.jsonl"""
import collections, json, os, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
lines = open(sys.argv[1]).read().splitlines()
base = canon.from_json_compatible(json.loads(lines[0])["base"])
res = collections.OrderedDict(); t0 = time.perf_counter(); nprev = 0; order_bad = 0
for ln in lines[1:]:
    spec = canon.from_json_compatible(json.loads(ln)); ok = tot = 0; ex = None
    for k, s in enumerate(spec["samples"]):
        g = board.shop_board(base, spec, s["ids"], k)
        if [c.sort_id for c in g.hand] != [0] * 0 and len(g.hand) != len(s["ids"]): order_bad += 1
        got_ids = [c["sort_id"] for c in g.to_dict()["areas"]["hand"]]
        for combo, py_total in zip(s["combos"], s["totals"]):
            rs_total = g.clone().preview_play(tuple(combo)).total; nprev += 1; tot += 1
            if rs_total == py_total: ok += 1
            elif ex is None: ex = (k, combo, py_total, rs_total)
    res[spec["name"]] = (ok, tot, ex)
dt = time.perf_counter() - t0
for name, (ok, tot, ex) in res.items(): print(f"{name:40s} {ok:5d}/{tot:<5d} {'EXACT' if ok == tot else 'MISMATCH e.g. sample,combo,py,rs=' + str(ex)}")
print(f"previews {nprev}  {dt:.1f}s  {dt / max(1, nprev) * 1e3:.2f} ms/preview (incl. one from_dict per sample)")
