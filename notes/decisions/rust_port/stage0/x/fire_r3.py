"""Stage 0 (x) round 3 PROTOTYPE: does each reader change Python's sequence? (a board that never fires proves nothing).
Per seq_py r3 dump, for pairs (board, control) that differ only by the reader: hands whose Python total differs / hands
compared (same draws; a hand counts only while both sequences dealt the same cards). Loyalty's early and late boards are
negative controls: they must equal `r3_empty` on every hand. Also prints, per Loyalty and Card Sharp board, on which
sequence positions (round, hand) the reader fired, and Swashbuckler's carried mult per round (Python's export form).
Usage: fire_r3.py DUMP.jsonl... (plain JSON, no engine)"""
import collections, json, sys

PAIRS = [("stencil", "r3_empty"), ("swash_egg", "swash_ctrl"), ("swash_gift", "gift_ctrl"), ("abstract", "abstract_ctrl"),
         ("stencil_gros", "stencil_gros_ctrl"), ("throwback", "r3_empty"), ("fortune", "r3_empty"),
         ("loyalty_fires", "r3_empty"), ("loyalty_early", "r3_empty"), ("loyalty_late", "r3_empty"),
         ("card_sharp", "r3_empty"), ("combined", "r3_empty"), ("bp_bs", "bp_bs_ctrl"), ("bp_stencil", "bp_stencil_ctrl")]
for p in sys.argv[1:]:
    b = {d["name"]: d for d in map(json.loads, open(p).read().splitlines()[1:])}
    out = []
    for n, c in PAIRS:
        diff = tot = 0
        for sb, sc in zip(b[n]["samples"], b[c]["samples"]):
            for hb, hc in zip(sb["hands"], sc["hands"]):
                if hb["ids"] != hc["ids"]: continue
                tot += 1; diff += hb["total"] != hc["total"]
        out.append(f"{n}~{c}={diff}/{tot}")
    print(p.split("/")[-1], " ".join(out))
    for n, c in (("loyalty_fires", "r3_empty"), ("card_sharp", "r3_empty")):
        pos = collections.Counter()
        for sb, sc in zip(b[n]["samples"], b[c]["samples"]):
            for hb, hc in zip(sb["hands"], sc["hands"]):
                if hb["total"] != hc["total"]: pos[(hb["r"], hb["h"])] += 1
        print(f"   {n} fired at (round, hand): {dict(sorted(pos.items()))}")
    for n in ("swash_egg", "swash_gift"):
        s0 = b[n]["samples"][0]
        print(f"   {n} k=0 Swashbuckler mult after each round:", [r["jokers_after"][0][1]["ability"]["mult"] for r in s0["rounds"]],
              "first hand of each round:", [s0["hands"][3 * r]["jokers_after"][0][1]["ability"]["mult"] for r in range(3)])
