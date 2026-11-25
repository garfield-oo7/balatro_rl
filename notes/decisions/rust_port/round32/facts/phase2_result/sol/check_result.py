"""Run from the frozen export with --raw and --estimate pointing at the audited artifacts."""

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd() / "scripts"))
import round32_p2_alloc as alloc
import round32_p2_campaign as campaign_driver
import round32_p2_dispatch as dispatch
import round32_p2_load as loader


parser = argparse.ArgumentParser()
parser.add_argument("--raw", type=Path, required=True)
parser.add_argument("--estimate", type=Path, required=True)
args = parser.parse_args()
raw = args.raw
repo_data = Path("notes/decisions/rust_port/round32")
read = loader._json
result = read(repo_data / "results/phase1_result_v2.json.gz")
frames = alloc.frames(result, loader.sample_rows(result, repo_data / "lists/sample.tsv"))
allocation = alloc.allocate(frames)
work = dispatch.work_units(allocation)
manifest = read(raw / "units.json")
dlog = read(raw / "dlog.json")
receipt = read(raw / "timing_1/timing_receipt.json")
exit_marker = read(raw / "run/exit.json")
binding = read(raw / "run/binding.json")
campaign = read(raw / "campaign.json")
index = read(raw / "capture_index.json")
assert len(index["games"]) == campaign["accepted_games"] == 1655
assert campaign_driver.index_content_sha(index) == campaign["capture_index_content_sha256"]
for key, path in (
    ("phase1_result", repo_data / "results/phase1_result_v2.json.gz"),
    ("sample", repo_data / "lists/sample.tsv"),
    ("gate", repo_data / "facts/phase2_gate/gate_pin.json"),
    ("capture_index", raw / "capture_index.json"),
):
    content = path.read_bytes()
    assert (len(content), hashlib.sha256(content).hexdigest()) == (
        campaign[key]["bytes"], campaign[key]["sha256"]
    )
gate = read(repo_data / "facts/phase2_gate/gate_pin.json")
verdict_path = repo_data / "facts/phase2_gate/replay_gate_verdict.json"
assert hashlib.sha256(verdict_path.read_bytes()).hexdigest() == gate["source_sha256"]
assert gate["verdict"] == "pass" and read(verdict_path)["pass"]
assert receipt == dlog["receipt"]
assert dispatch.implementation() == receipt["implementation"]
assert (raw / "units.json").read_bytes() == (raw / "scoring_units.json").read_bytes()
prefix = (raw / "ledger_prefix.bin").read_bytes()
ledger = (raw / "ledger.jsonl").read_bytes()
assert ledger.startswith(prefix)
charges = [json.loads(line) for line in ledger.splitlines()]
assert [row["mode"] for row in charges] == ["timing", "run"]
assert all(row["host"] == receipt["host"] and row["status"] == "complete" for row in charges)

workers = [json.loads(line) for line in (raw / "run/workers.jsonl").read_text().splitlines()]
assert {row["unit"] for row in workers} == set(exit_marker["finished"])
assert len(workers) == len(exit_marker["finished"])
assert all(row["status"] == "ok" and row["host"] == receipt["host"]
           and row["mode"] == "run" for row in workers)
assert charges[1]["active_sha256"] == dispatch.rc.sha({row["unit"]: row["active_seconds"] for row in workers})
assert charges[1]["todo_sha256"] == dispatch.rc.sha([row["unit"] for row in manifest if row["ok"]])
inventory = read(raw / "run/inventory.json")["outputs"]
assert inventory == [charges[0]["out"], *campaign["outputs"]]
assert len(work) == len(manifest) == 1080
seconds = [row["wall_seconds"] for row in charges]
forecast = seconds[0] * len(work) / len(receipt["units"]) * dlog["D"] / receipt["D"]
assert abs(forecast - dlog["forecast_seconds"]) < 1e-10
assert forecast <= 0.8 * (dlog["cap_seconds"] - seconds[0]) < 2 * forecast
assert sum(seconds) < dlog["cap_seconds"] and seconds[1] < 1.5 * forecast
print("capture part bytes", sum(part["bytes"] for game in index["games"] for part in game["parts"].values()))
print("roster and selected slots", {
    r: (allocation.loss_quota[r], allocation.clear_quota[r], allocation.reserve[r]) for r in frames
})
print("loss slots by cell", dict(sorted(Counter(u.target for key, st in allocation.strata.items()
                                               if key[1] == "loss" for u in st.selected).items())))
frame_of = {u.key: key[1] for key, st in allocation.strata.items() for u in st.selected}
print("prepared refusals by frame", [
    (row["rule"], frame_of[key], row["reason"]) for row in manifest if not row["ok"] for key in row["units"]
])
print("D log entries", {key: val for key, val in dlog.items() if isinstance(val, (int, float, str, bool))})
print("charges", [row["wall_seconds"] for row in charges])
print("prepare refusals", Counter((row["rule"], row["reason"]) for row in manifest if not row["ok"]))
print("copy files/bytes", sum(p.is_file() for p in raw.rglob("*")), dispatch._out_size(raw))
print("run/timing bytes", dispatch._out_size(raw / "run"), dispatch._out_size(raw / "timing_1"))
print("launch impl hashes", len(receipt["implementation"]))
print("settings", read(raw / "settings.json"))
print("disk cap in binding", binding["disk_cap_bytes"])
print("refusals", exit_marker["refused"])

# Read each stored draw once. A scored AUC draw needs known outcomes in both arms.
scores = {}
boss_reasons = defaultdict(Counter)
shares = defaultdict(Counter)
for path in sorted((raw / "run/units").glob("*.json.gz")):
    with gzip.open(path, "rt") as stream:
        doc = json.load(stream)
    rule = doc["rule"]
    for bank, draws in doc["pairs"].items():
        for pair in draws:
            stats = shares[rule]
            control = pair["control"]["results"]
            treatment = pair["treatment"]["results"]
            stats["pairs"] += 1
            stats["different_records"] += control != treatment
            both_known = False
            different_known = False
            for target, ctl in control.items():
                trt = treatment[target]
                observed = pair["status"] == "ok" and all(
                    arm["outcome"] in ("cleared", "not_cleared") for arm in (ctl, trt)
                )
                if observed:
                    both_known = True
                    different_known |= ctl["outcome"] != trt["outcome"]
                    if bank == "A":
                        counts = scores.setdefault((rule, doc["copy"], int(doc["deal"]), target), Counter())
                        counts["scored"] += 1
                        counts["cleared"] += ctl["outcome"] == "cleared"
                if target == "A8-Boss" and bank == "A":
                    boss_reasons[rule]["all"] += 1
                    if not observed:
                        boss_reasons[rule][f"control:{ctl['reason']}"] += 1
                        boss_reasons[rule][f"treatment:{trt['reason']}"] += 1
                        boss_reasons[rule]["missing"] += 1
            stats["any_known_cell"] += both_known
            stats["different_known_outcomes"] += different_known
            flags = pair["treatment"]["flags"]
            stats["rr78_refused"] += flags["refused_rr78"]
            stats["first_refused"] += flags["refused_first_action"]
print("shares", {k: dict(v) for k, v in sorted(shares.items(), key=lambda x: alloc.rule_order(x[0]))})
print("Boss reasons", {k: dict(v) for k, v in sorted(boss_reasons.items(), key=lambda x: alloc.rule_order(x[0]))})
print("Boss reasons pooled raw count", dict(sum(boss_reasons.values(), Counter())))

# Reconstruct the pooled masses from the pre-run frames and compare score ends independently.
frame_units = [(rule, frame, u) for rule, group in frames.items()
               for frame in ("clear", "loss", "winner") for u in getattr(group, frame)]
membership = Counter((u.copy, u.deal, u.target, u.label) for _, _, u in frame_units)
by_cell = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
for rule, frame, u in frame_units:
    stratum = allocation.strata[(rule, frame, None if frame == "winner" else u.stratum)]
    if stratum.n and u not in stratum.selected:
        continue
    counts = scores.get((rule, u.copy, u.deal, u.target), {})
    n = counts.get("scored", 0)
    k = counts.get("cleared", 0)
    w = u.design_weight / membership[u.copy, u.deal, u.target, u.label] / (stratum.p or 1)
    by_cell[u.target][rule][frame if frame == "loss" else "clear"].append(
        (w, stratum.n > 0, (u.copy, u.deal), n, k)
    )

estimate = read(args.estimate)
D = estimate["D"]

def concordance(clear, loss):
    return 1 if clear > loss else 0.5 if clear == loss else 0

for cell, rules in sorted(by_cell.items(), key=lambda item: alloc.cell_order(item[0])):
    mass = Counter()
    support = defaultdict(set)
    for labels in rules.values():
        clear, loss = labels["clear"], labels["loss"]
        if not clear or not loss:
            continue
        for name, units, other in (("clear", clear, loss), ("loss", loss, clear)):
            for _, allocated, deal, n, _ in units:
                support["possible", name].add(deal)
                if n and any(entry[1] for entry in other):
                    support["observed", name].add(deal)
        for cw, ca, _, cn, ck in clear:
            for lw, la, _, ln, lk in loss:
                w = cw * lw
                mass["all"] += w
                if ca and la:
                    mass["allocation ceiling"] += w
                if cn and ln:
                    mass["observed ceiling"] += w
                    mass["lower"] += w * concordance(ck, lk + D - ln)
                    mass["upper"] += w * concordance(ck + D - cn, lk)
                    mass["fixed-denominator point"] += w * concordance(ck * ln, lk * cn)
                else:
                    mass["upper"] += w
    total = mass.pop("all")
    ratios = {key: value / total for key, value in mass.items()}
    ratios["point"] = mass["fixed-denominator point"] / mass["observed ceiling"]
    print(cell, {k: round(v, 9) for k, v in ratios.items()},
          {k: len(v) for k, v in sorted(support.items())})
    for rule in rules:
        row = estimate["rules"][rule]["cells"][cell]
        for field in ("lower", "upper", "point"):
            published = row["auc_pooled"]["estimate" if field == "point" else field]
            assert abs(ratios[field] - published) < 1e-10

for rule, row in sorted(estimate["rules"].items(), key=lambda item: alloc.rule_order(item[0])):
    assert all(not cell["validated"] for cell in row["cells"].values())
    assert row["status"] == "unresolved" and row["reason"].startswith("unvalidated horizon")
    assert row["emax_all"]["upper"] >= estimate["floor"] and row["emax_validated"] == 0
    assert all(value is None for value in row["E"]["main"].values())
    assert not row["direct_pilot_eligible"]
    boss = row["cells"]["A8-Boss"]
    change = boss["change_A"]
    scaled = [change[key] * boss["N"] / 30 for key in ("lower", "estimate", "upper")]
    own = boss["auc_rule"]
    print(rule, boss["support"]["rule_allocated"], own["lower"], own["upper"],
          round(boss["N"] / 30, 7), [round(n, 7) for n in scaled], row["W"]["bound"],
          row["status"], row["reason"])

artifact = (args.estimate).read_bytes()
print("estimate sha256", hashlib.sha256(artifact).hexdigest())
