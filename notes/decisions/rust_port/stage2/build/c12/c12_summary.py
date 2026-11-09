"""Stage 2 step 12 tables from c12_run.py's records (any Python). Per (env, driver): games, ends, refusals, dead ends,
not_ported, the score check totals and reasons, Ante and blinds reached, wins, the class counters (sum and games with
at least one). With a Linux directory, compares its 30-game files with the first 30 Mac games line for line (the
decompressed JSON text, which carries every number and the action-sequence hash).
Usage: c12_summary.py MAC_DIR [LINUX_DIR] > c12_tables.json"""
import collections
import gzip
import json
import os
import sys

CFGS = ["lf_B", "lm_B", "ho_B", "dm_B", "ho_D", "dm_D"]


def read(path):
    with gzip.open(path, "rt") as f:
        return f.read().splitlines()


def summary(lines):
    recs = [json.loads(x) for x in lines]
    sc, reasons, cls, cls_games = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    ends = collections.Counter()
    for r in recs:
        sc.update(r["score_check"])
        reasons.update(r["reasons"])
        cls.update(r["classes"])
        cls_games.update({k for k, v in r["classes"].items() if v})
        ends[r["end"] if not str(r["end"]).startswith("refusal") else "refusal"] += 1
    antes = [r["ante"] for r in recs]
    blinds = [r["blinds"] for r in recs]
    return {"games": len(recs), "seeds": [recs[0]["seed"], recs[-1]["seed"]] if recs else None, "ends": dict(ends),
            "refusals": [r["end"] for r in recs if str(r["end"]).startswith("refusal")][:5],
            "dead_ends": sum(r["dead_end"] for r in recs), "not_ported": sum(r["not_ported"] for r in recs),
            "wins": sum(r["won"] for r in recs), "steps": sum(r["steps"] for r in recs),
            "score_check": dict(sc), "reasons": dict(reasons),
            "ante_hist": dict(sorted(collections.Counter(antes).items())), "max_ante": max(antes) if antes else None,
            "blinds_mean": round(sum(blinds) / len(blinds), 3) if blinds else None, "blinds_max": max(blinds) if blinds else None,
            "blinds_hist": dict(sorted(collections.Counter(blinds).items())),
            "classes": dict(sorted(cls.items())), "class_games": dict(sorted(cls_games.items()))}


def main():
    mac = sys.argv[1]
    lin = sys.argv[2] if len(sys.argv) > 2 else None
    out = {}
    for c in CFGS:
        p = os.path.join(mac, f"{c}.jsonl.gz")
        if not os.path.exists(p):
            continue
        lines = read(p)
        out[c] = summary(lines)
        if lin and os.path.exists(os.path.join(lin, f"{c}.jsonl.gz")):
            ll = read(os.path.join(lin, f"{c}.jsonl.gz"))
            same = [a == b for a, b in zip(lines[:len(ll)], ll)]
            diff = [json.loads(ll[i])["seed"] for i, ok in enumerate(same) if not ok]
            out[c]["linux_vs_mac"] = {"linux_games": len(ll), "identical_lines": sum(same), "differing_seeds": diff}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
