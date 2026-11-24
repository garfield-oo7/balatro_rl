"""Stage C freeze receipt: derive the OT fit and probe manifests from the committed AO1 K re-rank listing.

A firing is in the bank when it is AO1-consistent (prereg 4.1): the recorded trade is in K's rebuilt set, AO1-ranked K
makes it, the bought copier is live under AO1, its AO1 target equals the recorded AO2 target, and the pair is valid.
The teacher fits every label of a kept firing (sale and buy together). The probe manifest lists the kept probe-deal
firings; (took)/(stayed) read its Blueprint full-board sale paths.
Usage: python3 bank_manifest.py <ao1_k_rerank_list.json> <out dir>
"""
import collections, hashlib, json, os, sys

L = json.load(open(sys.argv[1]))
out = sys.argv[2]
keep = [x for x in L if x["pair_valid"] and x["recorded_in"] and x["ao1_same"] and x["live"] and x["same_target"]]
cnt = collections.Counter()
for x in keep:
    c = "bp" if x["copier"] == "j_blueprint" else "bs"
    cnt[(c, x["lineage"], x["split"], "all")] += 1
    cnt[(c, x["lineage"], x["split"], x["type"])] += 1
for split in ("fit", "probe"):
    rows = sorted(({"file": x["file"], "label_index": x["label_index"], "lineage": x["lineage"], "deal": x["deal"],
                    "copier": x["copier"], "type": x["type"]} for x in keep if x["split"] == split),
                  key=lambda r: (r["lineage"], r["deal"], r["file"], r["label_index"]))
    path = os.path.join(out, f"bank_{split}_manifest.json")
    with open(path, "w") as f:
        json.dump(rows, f, indent=0, sort_keys=True)
    print(split, len(rows), hashlib.sha256(open(path, "rb").read()).hexdigest())
for k in sorted(cnt):
    print(k, cnt[k])
want = {"s1": (77, 58, 21), "s2": (95, 79, 24), "s3": (94, 83, 28)}
for lin, (fit, pairs, probe) in want.items():
    assert cnt[("bp", lin, "fit", "all")] == fit, lin
    assert cnt[("bp", lin, "fit", "sale_full")] == pairs, lin
    assert cnt[("bp", lin, "probe", "sale_full")] == probe, lin
print("FROZEN COUNTS REPRODUCED")
