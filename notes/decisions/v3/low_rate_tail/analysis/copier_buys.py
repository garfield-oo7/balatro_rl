"""Every paid copier purchase in the champion replay, from the purchase log, with the cash before and after. Run from the project home."""
import collections, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from readout import games  # noqa: E402

C = collections.Counter()
for copy, g in games("archive/v3_low_rate_tail/eval/champion_offers_dev"):
    for e in g["events"]:
        if e["key"] in ("j_blueprint", "j_brainstorm") and e["action"] in ("BuyCard", "PickPackCard"):
            k = e["key"][2:]
            paid = e["action"] == "BuyCard" and (e["cost"] or 0) > 0
            C[k, e["action"] if paid or e["action"] != "BuyCard" else "BuyCard, free of charge"] += 1
            if paid:
                before, after = e["dollars"], e["dollars"] - e["cost"]
                C["paid, all"] += 1
                C["paid, had 25 or more" if before >= 25 else "paid, had under 25"] += 1
                C["paid, dropped from 25 or more to under 25"] += before >= 25 > after
                C["paid, Antes 1-5" if e["ante"] <= 5 else "paid, Antes 6-8"] += 1
for k, v in sorted(C.items(), key=str): print(k, v)
