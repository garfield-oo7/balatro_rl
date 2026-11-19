"""shop26 build facts (plan section 3.2, last bullet): copier boards holding a protected joker, copier boards whose only
useful target is a money joker, and where copiers point before and after AO, by rule R's key class. Records only (no
games). Run from the repository root:
    PYTHONDONTWRITEBYTECODE=1 python count_protected.py > count_protected.out

Resolver: the engine's rule (jackdaw-core joker/mod.rs calculate_joker_card, lines 299-322 at a9604a6): Blueprint
copies the joker to its right, Brainstorm the leftmost; a copier never copies itself; a chain through copiers is
followed; a loop copies nothing (depth guard). Board keys come from the AO firing logs (`board_before` = the live
order at the exit, `board_after` = AO's order). Compat: jackdaw-data generated.rs `blueprint_compat: true`.
"""
import collections
import csv
import glob
import re
import sys

sys.path.insert(0, "scripts")
import replacement_rule as rr  # noqa: E402

COPIERS = ("j_blueprint", "j_brainstorm")
SRC = "/home/lostcase/.cache/jdrust/src/crates/jackdaw-data/src/generated.rs"
src = open(SRC).read()
COMPAT = set(m.group(1) for m in re.finditer(r'key: "(j_[a-z0-9_]+)",(?:(?!key: ").){0,700}?blueprint_compat: true',
                                              src, re.S))
PROTECT = ("R", "E", "U", "G")          # plan 3.2 wording: round-position, money, utility, growth


def resolve(keys, pos):
    """Position the copier at `pos` copies under the engine's rule; None for no target or a loop."""
    n, cur, seen = len(keys), pos, {pos}
    while True:
        nxt = cur + 1 if keys[cur] == "j_blueprint" else 0
        if nxt >= n or nxt == cur:
            return None
        if keys[nxt] not in COPIERS:
            return nxt
        if nxt in seen:
            return None
        seen.add(nxt)
        cur = nxt


def targets(keys):
    return [(p, resolve(keys, p)) for p, k in enumerate(keys) if k in COPIERS]


def cls(k):
    return rr.CLASS_OF.get(k, "?")


SETS = (("shop13c finals, AO, 970000-970999", "data/shop19_aov970000/shop_baseline/shop13c_s?+ov2+shopAO/ao_firings.csv"),
        ("9 shop19 F copies, AO, 950000-950999", "data/shop19_fresh950000/shop_baseline/shop19f?_s?+ov2+shopAO/ao_firings.csv"))
print(f"compat jokers {len(COMPAT)}; protected classes {PROTECT}")
for c in "SKCGNDERU":
    ks = sorted(k for k in rr.CLASSES[c] if k in COMPAT)
    print(f"  class {c}: {len(rr.CLASSES[c])} keys, {len(ks)} compat")
for label, pat in SETS:
    files = sorted(glob.glob(pat))
    n = cop = prot_board = money_only = 0
    games = set()
    live_cls, ao_cls = collections.Counter(), collections.Counter()
    moved_off_prot, moved_off_prot_by = 0, collections.Counter()
    live_prot_keys = collections.Counter()
    for f in files:
        for r in csv.DictReader(open(f)):
            n += 1
            before = [k.split("/")[0] for k in r["board_before"].split()]
            after = [k.split("/")[0] for k in r["board_after"].split()]
            if not any(k in COPIERS for k in before):
                continue
            cop += 1
            games.add((f, r["seed"]))
            others = [k for k in before if k not in COPIERS and k in COMPAT]
            if any(cls(k) in PROTECT for k in others):
                prot_board += 1
            useful = [k for k in others if cls(k) not in ("E", "R", "U")]
            if not useful and any(cls(k) == "E" for k in others):
                money_only += 1
            sid_b = r["sids_before"].split()
            sid_a = r["sids_after"].split()
            tb = {sid_b[p]: (before[t] if t is not None else None) for p, t in targets(before)}
            ta = {sid_a[p]: (after[t] if t is not None else None) for p, t in targets(after)}
            for sid, k in tb.items():
                live_cls[cls(k) if k else "-"] += 1
                if k and cls(k) in PROTECT:
                    live_prot_keys[k] += 1
                    if ta.get(sid) != k:
                        moved_off_prot += 1
                        moved_off_prot_by[cls(k)] += 1
            for sid, k in ta.items():
                ao_cls[cls(k) if k else "-"] += 1
    print(f"\n{label} ({len(files)} files): firings {n}; copier firings {cop} in {len(games)} games")
    print(f"  copier boards holding a compat joker of a protected class {PROTECT}: {prot_board} ({prot_board / max(1, cop):.0%})")
    print(f"  copier boards whose only compat targets outside classes E/R/U are none and a money (E) joker is held: {money_only}")
    print(f"  live copier targets by class ('-' = none): {dict(sorted(live_cls.items()))}")
    print(f"  AO copier targets by class: {dict(sorted(ao_cls.items()))}")
    print(f"  copiers AO moves off a protected live target: {moved_off_prot} {dict(moved_off_prot_by)}")
    print(f"  protected live targets by key: {live_prot_keys.most_common(15)}")
