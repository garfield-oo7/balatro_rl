"""shop26 Stage C data facts, step 3: three follow-ups on the same caches as analyze.py.

    python extra.py --cache DIR > ../out/extra.json

1. Kf: at the shop where the agent sold K's copier, what it bought next in that visit (BuyCard events after the sale,
   up to NextRound), and which joker K had sold for the copier.
2. Kk: AO2's firing at K's exit (the `ao2_log` row at K's step plus K's steps): status and `unsupported`, by copier.
3. The Blueprint trades with no copy target at exit: path, fullness, exit order keys.
4. The shop-visit clock on every base game (scan and AO2): NextRound events equal `shop_visits`.
"""
from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

BP, BS = "j_blueprint", "j_brainstorm"


def load(cache: Path, name: str) -> dict:
    return {(g["agent"], g["deal"]): g for g in json.load(gzip.open(cache / f"{name}.json.gz", "rt"))}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cache", required=True)
    a = p.parse_args()
    c = Path(a.cache)
    kk = {**load(c, "KkAO2_tranche"), **load(c, "KkAO2_rest")}
    kf = {**load(c, "KfAO2_tranche"), **load(c, "KfAO2_rest")}
    out: dict = {}
    # 1. what replaced the copier in Kf
    bought_after = Counter()
    n_sales = Counter()
    nothing = Counter()
    for k, g in kf.items():
        kl = g["k_log"]
        if not int(g["row"]["k_copier_removed"] or 0) or not int(g["row"]["k_removed_sold"] or 0):
            continue
        ev = g["events"]
        i_k = max(i for i, e in enumerate(ev) if e[3] == "K")
        i_s = next((i for i, e in enumerate(ev) if i > i_k and e[0] == "SellJoker" and e[1] == kl["buy_key"]), None)
        n_sales[kl["buy_key"]] += 1
        if i_s is None:                          # sold in a blind phase: no shop event
            nothing[(kl["buy_key"] + " sold in a blind")] += 1
            continue
        buys = []
        for e in ev[i_s + 1:]:
            if e[0] == "NextRound":
                break
            if e[0] in ("BuyCard", "PickPackCard") and e[1].startswith("j_"):
                buys.append(e[1])
        if not buys:
            nothing[kl["buy_key"]] += 1
        for b in buys:
            bought_after[(kl["buy_key"], b, "rebought K's sold joker" if b == kl["sell_key"] else "other")] += 1
    out["kf_sale_visit_joker_buys"] = {"sales": dict(n_sales), "no_joker_bought_that_visit": dict(nothing),
                                       "buys": {"|".join(k): v for k, v in bought_after.most_common()}}
    # 2. AO2 at K's exit (Kk)
    st = Counter()
    for k, g in kk.items():
        kl = g["k_log"]
        at = int(kl["step"]) + int(g["row"]["k_steps"])          # AO2 fires after K's steps at the same exit
        r = next((x for x in g["ao2_log"] if int(x["step"]) == at), None)
        st[(kl["buy_key"], r["status"] if r else "no AO2 row", "unsupported" if r and r["unsupported"] else "-")] += 1
    out["kk_ao2_at_k_exit"] = {"|".join(k): v for k, v in sorted(st.items())}
    # 3. Blueprint trades with no exit target
    rows = []
    for k, g in kk.items():
        kl = g["k_log"]
        if kl["buy_key"] == BP and (kl["exit_target_key"] or "-") == "-":
            at = int(kl["step"]) + int(g["row"]["k_steps"])
            r = next((x for x in g["ao2_log"] if int(x["step"]) == at), None)
            rows.append({"agent": k[0], "deal": k[1], "path": kl["path"], "pre_full": kl["pre_full"],
                         "sell_key": kl["sell_key"], "exit_order": kl["exit_order"],
                         "ao2_status": r and r["status"], "keys_live": r and r["keys_live"],
                         "targets_chosen": r and r["targets_chosen"]})
    out["bp_no_target_trades"] = rows
    # 4. the event clock on every base game: NextRound events == shop visits
    clk = Counter()
    for name in ("scan_initial", "ao2_initial"):
        for g in load(c, name).values():
            clk[(name, sum(1 for e in g["events"] if e[0] == "NextRound") == int(g["row"]["shop_visits"]))] += 1
    out["event_clock_nextround_eq_shop_visits"] = {f"{n}|{ok}": v for (n, ok), v in clk.items()}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
