"""readers/ PROTOTYPE: did each added reader change Python's totals? (a board that never fires proves nothing).
Per sb dump, for pairs (board, control) that differ only by the reader: combos whose total differs / combos compared
(same sampled cards and combos). Loyalty's one-early / one-late boards are negative controls: they must equal `empty`.
Usage: fire_check.py DUMP.jsonl... (plain JSON, no engine)"""
import json, sys
PAIRS = [("rd_stencil", "empty"), ("rd_swash_abstract", "empty"), ("rx_swash_sell", "rx_swash_ctrl"),
         ("rd_throwback_ft", "rx_throwback_ctrl"), ("rx_fortune_teller", "empty"), ("rx_loyalty_fires", "empty"),
         ("rx_loyalty_next", "empty"), ("rx_loyalty_prev", "empty"), ("rx_idol_ancient", "empty"),
         ("rx_blueprint_stencil", "empty"), ("rx_levels_supernova_sharp_obelisk", "rx_levels_sharp_ctrl"),
         ("rd_full_slots", "empty"), ("rx_combo_ctx", "empty")]
for p in sys.argv[1:]:
    b = {d["name"]: d for d in map(json.loads, open(p).read().splitlines()[1:])}
    out = []
    for n, c in PAIRS:
        diff = tot = 0
        for se, sb in zip(b[c]["samples"], b[n]["samples"]):
            if se["ids"] != sb["ids"] or se["combos"] != sb["combos"]: continue
            for a, x in zip(se["totals"], sb["totals"]): tot += 1; diff += a != x
        out.append(f"{n}~{c}={diff}/{tot}")
    print(p.split("/")[-1], " ".join(out))
