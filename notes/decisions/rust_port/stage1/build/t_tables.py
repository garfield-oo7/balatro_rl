"""Stage 1 step 7 finish: T tables from test_rs_p1_replay.py summaries (JRU_OUT/p1_replay.json) and the tapes' own
summary rows (42404f6: final ante, blinds beaten, steps). Usage: python3 t_tables.py NAME:RUN_JSON:TAPE_DIR ..."""
import collections
import gzip
import json
import os
import statistics
import sys


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else "-"


def dist(c):
    return ", ".join(f"{k}:{v}" for k, v in sorted(c.items()))


sets = []
for arg in sys.argv[1:]:
    name, rj, td = arg.split(":")
    d = json.load(open(rj))
    a, runs = d["agg"], d["runs"]
    summ = {}
    for f in os.listdir(td):
        if f.startswith("p1_"):
            with gzip.open(os.path.join(td, f), "rt") as fh:
                last = json.loads(fh.readlines()[-1])
            summ[f.removesuffix(".jsonl.gz")] = last
    sets.append((name, a, runs, summ))

print("| | " + " | ".join(n for n, *_ in sets) + " |")
print("|---|" + "---:|" * len(sets))
rows = [
    ("tapes / 42404f6 steps", lambda a, r, s: f"{a['tapes']} / {sum(x['steps'] for x in s.values())}"),
    ("steps replayed / gated", lambda a, r, s: f"{a['steps']} / {a['gated_steps']}"),
    ("tapes with a divergence / events", lambda a, r, s: f"{a['tapes_with_divergence']} / {a['events']}"),
    ("gated mismatches (mask, generator, reward, flags, run/*)", lambda a, r, s: str(sum(a['mismatch'].values()))),
    ("mismatches on ungated steps (reported)", lambda a, r, s: dist(a['after_divergence']) or "0"),
    ("obs: gated steps with an unexplained column", lambda a, r, s: str(a['obs_steps_differ'])),
    ("obs: gated steps with excused columns", lambda a, r, s: str(a['obs_excused'])),
    ("obs: ungated steps differing (reported)", lambda a, r, s: str(a['obs_after_divergence'])),
    ("table differences (all on ungated steps)", lambda a, r, s: f"{len(a['first_table_diffs'])} ({sum(d['gated'] for d in a['first_table_diffs'])} gated)"),
    ("Aura steps mapped / Aura stops", lambda a, r, s: f"{a.get('aura_steps', 0)} / {len(a.get('aura_stops', []))}"),
    ("not_ported", lambda a, r, s: str(a['not_ported'])),
    ("strict problems", lambda a, r, s: str(len(a['strict_problems']))),
]
for label, fn in rows:
    print(f"| {label} | " + " | ".join(fn(a, r, s) for _, a, r, s in sets) + " |")

print()
print("Depth (42404f6 tape summaries; first divergence from the replay):")
print()
print("| | " + " | ".join(n for n, *_ in sets) + " |")
print("|---|" + "---:|" * len(sets))
def depth_rows():
    out = []
    out.append(("final ante (ante:tapes)", [dist(collections.Counter(x["ante"] for x in s.values())) for *_, s in sets]))
    out.append(("blinds beaten (value:tapes)", [dist(collections.Counter(x["run_info"].get("run/blinds_beaten", 0)
                                                                      for x in s.values())) for *_, s in sets]))
    out.append(("blinds beaten median / max", [f"{statistics.median([x['run_info'].get('run/blinds_beaten', 0) for x in s.values()])} / "
                                               f"{max(x['run_info'].get('run/blinds_beaten', 0) for x in s.values())}" for *_, s in sets]))
    out.append(("tape length median / max", [f"{statistics.median([x['steps'] for x in s.values()])} / {max(x['steps'] for x in s.values())}" for *_, s in sets]))
    out.append(("first divergence by ante (ante:tapes)", [dist(collections.Counter(x['first_state_divergence']['ante'] for x in r if x['first_state_divergence'])) for _, a, r, s in sets]))
    fd = [[x['first_state_divergence']['t'] for x in r if x['first_state_divergence']] for _, a, r, s in sets]
    out.append(("first divergence step min / median / 90% / max", [f"{min(v)} / {statistics.median(v)} / {pct(v, .9)} / {max(v)}" for v in fd]))
    out.append(("events by ante (ante:events)", [dist(collections.Counter(e['ante'] for x in r for e in x['events'])) for _, a, r, s in sets]))
    out.append(("tapes without a divergence", [str(sum(1 for x in r if not x['first_state_divergence'])) for _, a, r, s in sets]))
    return out
for label, vals in depth_rows():
    print(f"| {label} | " + " | ".join(vals) + " |")
