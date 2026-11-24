"""Phase 2 follow-up probe 10: the games of the accepted Phase 1 capture whose public part ever holds a tag. For each:
the tag keys, whether a Diet Cola sale or a SkipBlind action appears in the checkpoint's executed-action stream, the
hidden game.skips, and whether hidden game.round equals the no-skip formula (the next blind's 0-based ordinal) in
every record. Also the no-skip round formula's hit rate over all records. No rule, exposure or outcome.

    python tags_probe.py WORKTREE PHASE1_OUT
"""
import glob, gzip, json, sys
from collections import Counter
sys.path.insert(0, sys.argv[1] + "/scripts")
import round32_capture as rc
out = sys.argv[2]
tot = Counter()
for f in sorted(glob.glob(f"{out}/capture/public/*.json.gz")):
    pub = json.load(gzip.open(f))
    hid = json.load(gzip.open(f.replace("/public/", "/hidden/")))
    tags, skips, round_ok, n = set(), set(), 0, 0
    for i in range(len(pub["records"])):
        p, h = rc.record_state(pub, hid, i)
        t = h["tree"]
        tags |= {x.get("key") for x in p.get("tags") or []}
        skips.add(t["game"]["skips"])
        nb, _ = rc.next_blind_of({"round_resets": {"ante": p.get("round_resets/ante"),
                                                   "blind_states": p.get("round_resets/blind_states")}})
        n += 1
        tot[f"round_minus_ordinal={None if nb is None else int(t['game']['round']) - nb}"] += 1
        ok = nb is not None and int(t["game"]["round"]) == nb - 1
        round_ok += ok
        tot["records"] += 1
        tot["round_eq_ordinal"] += ok
    if tags:
        name = f.split("/")[-1].replace(".json.gz", "")
        prefix, deal = name.rsplit("_", 1)
        ck = f"{out}/ckpt/{prefix}_LHF2RR78AOa4_{deal}.jsonl"
        g = json.loads(open(ck).readline())
        ev = g.get("events") or []
        kinds = Counter()
        for e in ev:
            s = json.dumps(e)
            if "SkipBlind" in s:
                kinds["skip_blind_event"] += 1
            if "j_diet_cola" in s and ("SellJoker" in s or "SellCard" in s or '"type": 9' in s):
                kinds["diet_cola_sale_event"] += 1
        print(name, "tags", sorted(tags), "game.skips values", sorted(skips), "events:", dict(kinds),
              "round == ordinal:", round_ok, "of", n)
print("all records: round == next-blind ordinal - 1:", tot["round_eq_ordinal"], "of", tot["records"])
print("round minus next-blind ordinal (1-24), all records:", {k: v for k, v in sorted(tot.items()) if k.startswith("round_minus")})
