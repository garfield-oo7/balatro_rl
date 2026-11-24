"""Round 32 reprice from an identity output's paired timings (plan section 9: "the identity batch reprices it").

Usage: python reprice_identity.py IDENTITY_OUT HOST_LEDGER WORKERS
Reads OUT/manifest.json identity.seconds (per pair, off and on, worker seconds on this host) and the archive's
per-game `seconds` for the same 30 games (Round 29 world, the files `lists/identity30.tsv` binds, sha256-checked).
Prints: the on/archive worker-time ratio, the capture overhead (on/off), the elapsed factor (active wall x W / summed
game seconds, from the host ledger's stop rows for this OUT, so terminated games and idle tails count), and the
Phase 1 forecast = 172,118 archive worker-s (phase0_joins.out D7.sample.sum_seconds) x ratio x factor / W / 3600,
also after the 341 arrivals (41,540 worker-s)."""
import csv, gzip, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = Path.home() / "personal_projects/balatro_rl/archive/round29/out"
out, ledger, W = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
man = json.loads((out / "manifest.json").read_text())
secs = {(r["copy"], r["deal"]): r for r in man["identity"]["seconds"]}
rows = list(csv.DictReader(open(HERE.parent / "lists/identity30.tsv"), delimiter="\t"))
arch = {}
for r in rows:
    f = ARCH / r["archive_file"]
    assert hashlib.sha256(f.read_bytes()).hexdigest() == r["archive_sha256"], f
    with gzip.open(f, "rt") as h:
        for line in h:
            j = json.loads(line)
            if "row" in j and int(j["row"]["seed"]) == int(r["deal"]):
                arch[(int(r["copy"]), int(r["deal"]))] = float(j["seconds"])
keys = sorted(secs)
assert len(keys) == 30 and set(keys) == set(arch), (len(keys), len(arch))
s_off = sum(secs[k]["off"] for k in keys); s_on = sum(secs[k]["on"] for k in keys); s_ar = sum(arch[k] for k in keys)
active = 0.0
for line in ledger.read_text().splitlines():
    j = json.loads(line)
    if j.get("event") in ("stop", "settle") and str(j.get("out", "")).rstrip("/").endswith(str(out.name)) \
            and j.get("mode") == "identity" and "round32_phase1" in str(j.get("out", "")):
        active += float(j.get("active_seconds", 0))
ratio = s_on / s_ar
factor = active * W / (s_off + s_on)
print(f"games 30 pairs; archive worker-s {s_ar:.0f}; off {s_off:.0f}; on {s_on:.0f}")
print(f"ratio_on_vs_archive {ratio:.3f}; capture_overhead_on_vs_off {s_on / s_off:.4f}")
print(f"active_seconds {active:.0f} (W={W}); elapsed_factor {factor:.3f}")
for lab, ws in (("phase1_all_1655", 172118.0), ("after_341_arrivals", 41540.0)):
    print(f"forecast_{lab}_hours {ws * ratio * factor / W / 3600:.2f}")
