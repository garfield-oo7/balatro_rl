"""Round 27 Stage B stream-presence check (campaign log row 'advisor' after Sol's Stage A review, should-fix 5), run
before stage-b: for every counted chunk out in chunks.tsv, every job and every per-game checkpoint record carries every
declared stream of its arm (rust_shop_panel.arm_streams plus events and hand_events), the per-game stream lengths in
results.json equal the checkpoint's, and each game has exactly one game_end row and at least one blind and one hand row.
Counts only; reads no blinds, wins or arm difference.
    python streams_check.py CHUNKS_TSV   (run from the build-head job copy, scripts/ on sys.path)"""
import collections, csv, glob, gzip, json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import rust_shop_panel as rsp

def load(p):
    p = Path(p)
    return json.load(gzip.open(p.with_suffix(".json.gz"))) if not p.exists() else json.load(open(p))

fails, games, jobs = [], 0, 0
rows = [r for r in csv.DictReader(open(sys.argv[1]), delimiter="\t") if r["status"] in ("done", "counted")]
for r in rows:
    for out in (r["control_out"], r["treatment_out"]):
        if out == "-":
            continue
        doc = load(Path(out) / "results.json")
        ck = collections.defaultdict(dict)
        for f in sorted(glob.glob(f"{out}/ckpt/*.jsonl")):
            for line in open(f):
                rec = json.loads(line)
                ck[(rec["identity"]["model_sha256"] if "model_sha256" in rec["identity"] else f.split("/")[-1].split("_LH")[0],
                    Path(f).name.split("_part")[0])][int(rec["row"]["seed"])] = rec
        for job in doc["results"]:
            jobs += 1
            want = ("events", "hand_events", *rsp.arm_streams(job["arm"]))
            tag = f"{r['chunk']} {job['agent']} {job['arm']}"
            for s in want:
                if not isinstance(job.get(s), list):
                    fails.append(f"{tag}: results stream {s} missing")
            recs = {}
            for (_, name), v in ck.items():
                if name == f"{job['agent']}_{job['arm']}":
                    recs.update(v)
            seeds = [int(x["seed"]) for x in job["rows"]]
            if sorted(seeds) != sorted(recs):
                fails.append(f"{tag}: checkpoint games {len(recs)} != results games {len(seeds)}")
            per = {s: collections.Counter(int(x["seed"]) for x in job.get(s) or []) for s in want}
            for sd in seeds:
                games += 1
                rec = recs.get(sd, {})
                for s in want:
                    if not isinstance(rec.get(s), list):
                        fails.append(f"{tag} deal {sd}: checkpoint stream {s} missing")
                    elif len(rec[s]) != per[s][sd]:
                        fails.append(f"{tag} deal {sd}: {s} {per[s][sd]} rows in results, {len(rec[s])} in the checkpoint")
                if per["game_end"][sd] != 1 or per["blinds"][sd] < 1 or per["hands"][sd] < 1:
                    fails.append(f"{tag} deal {sd}: game_end {per['game_end'][sd]}, blinds {per['blinds'][sd]}, hands {per['hands'][sd]}")
print(f"chunks {len(rows)}, jobs {jobs}, games {games}, failures {len(fails)}")
print("\n".join(fails[:50]))
print("streams: PASS" if not fails and games else "streams: FAIL")
sys.exit(0 if not fails and games else 1)
