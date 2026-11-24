"""Phase 2 facts probe 1 (read-only, schema and counts only): the private replay fixtures of the Phase 1 Mac capture,
their join to lists/rr78_replay20.tsv, the records fields a replay checker needs, and the hidden-part path list.
Prints no rule count, exposure, stop reason or outcome value.

    python fixtures_schema.py WORKTREE PHASE1_OUT
"""
import csv, glob, gzip, json, os, sys
from collections import Counter

wt, out = sys.argv[1], sys.argv[2]
cap = os.path.join(out, "capture")
anchors = [r for r in csv.DictReader(open(f"{wt}/notes/decisions/rust_port/round32/lists/rr78_replay20.tsv"),
                                     delimiter="\t")]
want = {(int(a["copy"]), int(a["deal"]), int(a["visit"])) for a in anchors}
files = sorted(glob.glob(f"{cap}/fixtures/*.json.gz"))
print("fixture files", len(files))
got, keys, hkeys, skeys = set(), Counter(), Counter(), Counter()
for f in files:
    doc = json.load(gzip.open(f))
    fx = doc if isinstance(doc, list) else doc.get("fixtures", doc)
    if isinstance(doc, dict):
        print(" file top-level keys", sorted(doc)[:12])
    for x in fx:
        got.add((int(x["copy"]), int(x["deal"]), int(x["visit"])))
        keys.update(x.keys())
        for h in x.get("helper_trace") or []:
            hkeys.update(h.keys())
        skeys.update((x.get("snapshot") or {}).keys())
print("fixtures", len(got), "anchors", len(want), "anchors with a fixture", len(want & got), "extra", len(got - want))
print("fixture keys", sorted(keys))
print("helper_trace entry keys", sorted(hkeys))
print("snapshot top-level keys", sorted(skeys))

# records needed by the checker, for the anchor games only (counts the plan already states: 49 / 29 / 5)
ev = attempt = trade = 0
efields, ffields = Counter(), Counter()
for (c, d, v) in sorted(want):
    rec = json.load(gzip.open(f"{cap}/records/shop13c_s{c}+ov2_{d}.json.gz"))
    for fr in rec["rr_firings"]:
        if int(fr["visit"]) != v:
            continue
        ffields.update(fr.keys())
        for e in fr["evals"]:
            ev += 1
            efields.update(e.keys())
            attempt += int(bool((e.get("eval") or {}).get("current_attempt")))
            trade += e.get("next") == "trade"
print("anchor evaluations", ev, "reaching the estimator", attempt, "trades", trade, "(plan: 49, 29, 5)",
      ev == 49 and attempt == 29 and trade == 5)
print("rr_firings keys", sorted(ffields))
print("evals[k] keys", sorted(efields))
rec_keys = sorted(rec.keys())
print("records keys", rec_keys)
print("r_pairs keys", sorted(rec["r_pairs"][0].keys()) if rec["r_pairs"] else None)
print("decision row keys", sorted(rec["decisions"][0].keys()))

# the hidden tree paths (union over every record of one game) and the public paths
hid = json.load(gzip.open(sorted(glob.glob(f"{cap}/hidden/*.json.gz"))[0]))
paths = set()
for r in hid["records"]:
    for k, h in r["parts"]["tree"].items():
        v = hid["blobs"][h]
        paths.add(k)
print("hidden tree top-level keys", sorted(paths))
pub = json.load(gzip.open(sorted(glob.glob(f"{cap}/public/*.json.gz"))[0]))
pp = set()
for r in pub["records"]:
    pp |= set(r["parts"])
print("public paths seen in one game", sorted(pp))

# Check 2's inputs: every anchor evaluation k names its decision row (kind a at k = 0, kind b at k >= 1), and that
# row carries a public artifact reference
ok = bad = 0
for (c, d, v) in sorted(want):
    rec = json.load(gzip.open(f"{cap}/records/shop13c_s{c}+ov2_{d}.json.gz"))
    rows = rec["decisions"]
    for fr in rec["rr_firings"]:
        if int(fr["visit"]) != v:
            continue
        for e in fr["evals"]:
            r = None if e["decision_row"] is None else rows[e["decision_row"]]
            good = r is not None and r["kind"] == ("a" if e["k"] == 0 else "b") and r.get("public_ref") is not None
            ok += good
            bad += not good
print("anchor evaluations with a kind a (k=0) / kind b (k>=1) decision row and a public_ref:", ok, "without:", bad)
