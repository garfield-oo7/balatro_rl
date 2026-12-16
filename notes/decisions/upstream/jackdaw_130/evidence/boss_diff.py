"""Diff two zz_boss_probe outputs (cb107f4 build vs v1.3.0 build) line by line.

usage: python3 boss_diff.py BASE.txt TRY.txt
Prints: the S (state) lines that differ, and for each K (key) line that differs, the slots and both values, plus a
summary per (boss, disabled, key, slot-range) with the state context of the step.
"""
import sys
import gzip
from collections import Counter, defaultdict


def parse_sparse(s):
    head, _, rest = s.partition(" ")
    d = {}
    if rest:
        for kv in rest.split(","):
            i, _, v = kv.partition(":")
            d[int(i)] = v
    return head, d


def slot_name(key, i):
    if key == "global":
        if 159 <= i < 211:
            return "global[159:211] discard histogram"
        if i in (227, 228):
            return "global[227:229] draw proximity"
        if i in (230, 231):
            return "global[230:232] draw outs"
        return f"global[{i}]"
    return f"{key}[{i}]"


VERBOSE = False


def main(a, b):
    fa, fb = gzip.open(a, "rt"), gzip.open(b, "rt")
    state = {}
    nlines = nk = nkdiff = nsdiff = 0
    by = Counter()
    ctx_examples = defaultdict(list)
    steps = set()
    diff_steps = defaultdict(set)
    keyslots = defaultdict(set)
    for la, lb in zip(fa, fb):
        nlines += 1
        pa, pb = la.rstrip("\n").split("\t"), lb.rstrip("\n").split("\t")
        if pa[:3] != pb[:3] and pa[0] == "K":
            print("MISALIGNED", pa[:3], pb[:3])
            return
        if pa[0] == "S":
            ctx = pa[1]
            state[ctx] = pa[-1]
            steps.add(ctx)
            if la != lb:
                nsdiff += 1
                print("SDIFF", ctx, "\n  base:", la.strip()[:600], "\n  try: ", lb.strip()[:600])
            continue
        nk += 1
        ctx, key = pa[1], pa[2]
        if pa[3] == pb[3]:
            continue
        nkdiff += 1
        if key in ("shop_refs", "mask_next"):
            by[(ctx.split("|")[0], ctx.split("|")[1], ctx.split("|")[2], key, "whole")] += 1
            print("KDIFF", ctx, key, "(whole)")
            continue
        _, da = parse_sparse(pa[3])
        _, db = parse_sparse(pb[3])
        idx = sorted(i for i in set(da) | set(db) if da.get(i) != db.get(i))
        names = sorted({slot_name(key, i) for i in idx})
        cfg, boss, dis = ctx.split("|")[:3]
        for n in names:
            by[(cfg, boss, dis, n)] += 1
        diff_steps[(cfg, boss, dis)].add(ctx)
        st = state.get(ctx, "?")
        detail = ", ".join(f"{i}:{da.get(i, '0')}->{db.get(i, '0')}" for i in idx[:12])
        if VERBOSE:
            print(f"KDIFF {ctx} {key} n={len(idx)} slots={idx[:60]}\n   {detail}\n   state: {st.split(' hash=')[0]}")
        keyslots[(cfg, boss, dis)].add((key, tuple(names)))
    print(f"\nlines {nlines}, K lines {nk}, K lines differing {nkdiff}, S lines differing {nsdiff}")
    tot = Counter(tuple(c.split("|")[:3]) for c in steps)
    print("\nper (cfg, boss, disabled): steps with any obs diff / steps")
    for k in sorted(tot):
        print(" ", k, len(diff_steps.get(k, ())), "/", tot[k])
    print("\nper (cfg, boss, variant, moment, mode): steps differing / steps")
    mom = Counter()
    momd = Counter()
    anyd = set().union(*diff_steps.values()) if diff_steps else set()
    for c in steps:
        st = dict(kv.split("=", 1) for kv in state[c].split(" ") if "=" in kv)
        if st.get("phase") != "SelectingHand":
            m = "not_in_hand:" + st.get("phase", "?")
        elif float(st["discards_used"]) > 0:
            m = "after_discard"
        elif float(st["hands_played"]) > 0:
            m = "after_play_no_discard"
        else:
            m = "before_any_play"
        k = tuple(c.split("|")[:3]) + (m, st.get("mode"))
        mom[k] += 1
        if c in anyd:
            momd[k] += 1
    for k in sorted(mom):
        print(" ", k, momd[k], "/", mom[k])
    print("\nkeys and slot groups seen differing per (cfg, boss, variant)")
    for k in sorted(keyslots):
        print(" ", k, sorted({x for ks in keyslots[k] for x in [ks[0]]}), sorted({n for ks in keyslots[k] for n in ks[1]}))
    print("\nper (cfg, boss, variant, slot group): K-line count")
    for k, v in sorted(by.items()):
        print(" ", k, v)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
