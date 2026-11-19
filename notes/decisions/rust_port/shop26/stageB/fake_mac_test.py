"""Make a fake 'Mac' copy of a Linux fixture out: the four allowed identity fields set to the Mac pins, the manifest
identities recomputed. Optional mutation: row (change a row field), side (drop a side file), ckpt (drop a line), none.
Usage: fake_mac.py SRC DST [mutation]"""
import gzip, hashlib, json, shutil, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2]); mut = sys.argv[3] if len(sys.argv) > 3 else "none"
mac = json.load(open("notes/decisions/rust_port/shop26/expected_identity_mac.json"))
if dst.exists(): shutil.rmtree(dst)
shutil.copytree(src, dst)
def fix(i):
    i["engine"]["wheel"] = mac["engine"]["wheel"]; i["engine"]["wheel_sha256"] = mac["engine"]["wheel_sha256"]
    i["s26"]["deps"]["python"] = mac["deps"]["python"]; i["s26"]["deps"]["torch"] = mac["deps"]["torch"]
    return i
sha = lambda i: hashlib.sha256(json.dumps(i, sort_keys=True).encode()).hexdigest()
d = json.load(open(dst / "results.json"))
ids = {}
for c in d["results"]:
    fix(c["identity"]); ids[f"{c['agent']}|{c['arm']}"] = sha(c["identity"])
if mut == "row": d["results"][0]["rows"][3]["steps"] += 1
json.dump(d, open(dst / "results.json", "w"))
for p in (dst / "ckpt").glob("*.jsonl"):
    lines = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    for r in lines: fix(r["identity"])
    if mut == "ckpt" and p.name.endswith("part0of4.jsonl"): lines = lines[1:]
    p.write_text("".join(json.dumps(r) + "\n" for r in lines))
m = json.load(open(dst / "manifest.json")); m["identities"] = ids; json.dump(m, open(dst / "manifest.json", "w"), indent=1)
if mut == "side":
    f = sorted((dst / "side").rglob("*.json.gz"))[0]; f.unlink()
print("mac digests match the committed Mac expectation:", all(mac["identities"].get(k) == v for k, v in ids.items()))
