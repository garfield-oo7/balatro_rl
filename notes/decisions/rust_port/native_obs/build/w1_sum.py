import glob, json, os, sys
d = sys.argv[1]
rows = []
for f in sorted(glob.glob(os.path.join(d, "*.json"))):
    n = os.path.basename(f)[:-5]
    r = json.load(open(f))
    seq = r.get("sequences")
    rows.append([n, r["PASS"], r["steps_compared"], r["games"][0], r["route_a"], r["route_b"],
                 None if not seq else f'{seq["rng_consumed"]}/{seq["sequences"]} at {seq["consumed_at"]}',
                 r["classes"].get("seeded_resets"), r["classes"].get("unseeded_resets"), r["classes"].get("subsample"),
                 r["classes"].get("shop_phase"), r["classes"].get("over_cap_nonzero_steps"), r["classes"].get("exceptions"),
                 sorted(r["diff_fields"]), r["skip"], r["corrupt"], r.get("inject_exc")])
for x in rows:
    print(" | ".join(str(v) for v in x))
