"""Stage 0 (x) round 3 PROTOTYPE: sum seq_rs.py logs' per-board counters and list every counter below its total
(hands, rounds or samples). Usage: tally_r3.py RS_LOG... (plain text, no engine)"""
import collections, json, re, sys

HAND = ("winner eq", "score eq", "dollars_earned eq", "jokers_removed eq", "rng eq", "mutations eq", "state eq")
ROUND = ("paid eq", "round rng eq", "round jokers eq", "round state eq", "pool_flags eq")
tot = collections.Counter(); bad = []; boards = 0; undone = collections.Counter()
for p in sys.argv[1:]:
    for line in open(p):
        m = re.match(r"^(\w+) (\{.*\})$", line.rstrip())
        o = re.match(r"^   other: (\{.*\})$", line.rstrip())
        if o:
            undone.update({k: v for k, v in json.loads(o.group(1)).items()})
        if not m: continue
        d = json.loads(m.group(2)); boards += 1; tot.update(d)
        for k, v in d.items():
            ref = d["hands"] if k in HAND else d["rounds"] if k in ROUND else d["samples"] if k in ("mean eq", "dollars eq") else v
            if v != ref: bad.append((p.split("/")[-1], m.group(1), k, v, ref))
print(f"{boards} boards: {tot['hands']} hands, {tot['rounds']} round ends, {tot['samples']} samples")
print("all equal" if not bad else f"{len(bad)} counters below total:")
for b in bad: print("  ", b)
for k, v in sorted(undone.items()): print(f"   {k}: {v}")
