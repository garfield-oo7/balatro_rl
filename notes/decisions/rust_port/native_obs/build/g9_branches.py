"""G9 (plan.md 10.4): named branches exercised by passing Python-vs-native comparisons.

Reads pairs (python reference, native) of record_steps.py recordings plus their compare_steps.py JSON results, and
counts, per named branch, the steps of the reference where the branch holds, split by whether that game passed.
Branches the recorder cannot flag are listed as "not flaggable here" (their evidence is a piece's injected test).
Usage: g9_branches.py OUT.json REF1.jsonl.gz:CMP1.json [REF2:CMP2 ...]"""
from __future__ import annotations

import collections
import gzip
import json
import sys

CHANCE_JOKERS = {"j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"}


def branches(r: dict) -> list[str]:
    f = r.get("flags") or {}
    info = r["info"]
    out = []
    if f.get("facedown"):
        out.append("facedown_in_play")
    if f.get("all_facedown"):
        out.append("all_facedown_in_play")
    if f.get("n_hand", 0) > 8:
        out.append("hand_over_8_rows_dropped")
    for n, b in (f.get("subsample") or []):
        out.append("subsample_per_type" if b == 218 else f"subsample_whole_table_{b}")
    if f.get("det") is False:
        out.append("nondeterministic_board")
    for j in f.get("jokers") or []:
        if j in CHANCE_JOKERS:
            out.append(f"chance_{j}")
    if len(f.get("jokers") or []) > 5:
        out.append("jokers_over_5_rows_dropped")
    for e in f.get("hand_enh") or []:
        out.append(f"chance_{e}")
    bl = f.get("blind")
    if bl in ("bl_hook", "bl_final_bell", "bl_tooth", "bl_wheel", "bl_house", "bl_mark", "bl_fish"):
        out.append(bl)
    if f.get("discard_drawn"):
        out.append("discard_menu_drawn")
    if r["t"] and r["term"] or r["trunc"]:
        won = info.get("run/won")
        if r["term"] and r["trunc"]:
            out.append("term_and_trunc")
        if "run/dead_end" in info:
            out.append("dead_end")
        elif r["term"]:
            out.append("win" if won is True else "loss")
        elif r["trunc"]:
            out.append("not_ported" if "not_ported" in info else "step_cap")
    if "score/last" in info:
        out.append("score_check_recorded")
    return out


def main() -> None:
    out_path, pairs = sys.argv[1], sys.argv[2:]
    tot = collections.Counter()
    bad = collections.Counter()
    games_per = collections.defaultdict(set)
    for pair in pairs:
        ref, cmp_path = pair.split(":")
        res = json.load(open(cmp_path))
        failed = {int(k) for k in res["first_diff"]}
        if not res["PASS"] and len(res["first_diff"]) >= 50:
            raise SystemExit(f"{cmp_path}: too many differing games to attribute; fix them first")
        for line in gzip.open(ref, "rt"):
            r = json.loads(line)
            if "obs" not in r:
                continue
            for b in branches(r):
                (bad if r["k"] in failed else tot)[b] += 1
                games_per[b].add((ref, r["k"]))
    rep = {"passing_steps": dict(sorted(tot.items())), "failing_steps": dict(sorted(bad.items())),
           "games": {b: len(v) for b, v in sorted(games_per.items())},
           "not_flaggable_here": ["aura", "idle_only_fallback", "bell_filter_after_fallback", "facedown_debuffed_ratio_232",
                                  "facedown_outside_play", "discard_gates_other_than_drawn", "short_or_empty_deck",
                                  "vetoed (unreachable: no LiveAdapter)", "obs_compat transitions (see piece O)"]}
    json.dump(rep, open(out_path, "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
