"""shop26 Stage C data facts, step 2: every number in ../data_facts.md from the caches `extract.py` wrote.

    python analyze.py --cache DIR > ../out/analyze.json

Reads only the caches (no raw outs, no games). The family baseline is built as the frozen readout builds it
(`shop26_readout.family_rows`): the AO2 game on the union and controls, the AO26 scan game elsewhere. Statistics use the
frozen `shop26_readout.cr1` (mean, CR1 SE clustered by deal). Prints one JSON object; section keys follow the note.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / "scripts"))
import joker_order_rule as jor  # noqa: E402
import replacement_rule as rr  # noqa: E402
import shop26_readout as r26  # noqa: E402

BP, BS = "j_blueprint", "j_brainstorm"
COPIERS = (BP, BS)
COMPAT = set(jor.COMPAT)
FIT_HI, PROBE = 925499, (925500, 926999)
LIN = ("s1", "s2", "s3")


def lin(agent: str) -> str:
    return agent.split("+")[0].split("_")[-1]


def part(deal: int) -> str:
    return "fit" if deal <= FIT_HI else "probe"


def load(cache: Path, name: str) -> dict:
    return {(g["agent"], g["deal"]): g for g in json.load(gzip.open(cache / f"{name}.json.gz", "rt"))}


def cr1(d, cl):
    c = r26.cr1(d, cl)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in c.items()}


def sd(x):
    return round(st.stdev(x), 4) if len(x) > 1 else None


def blinds_done_at(g: dict, step: int) -> int:
    """Completed blind rows before agent-loop step `step` (the recorder's clock; checked equal to `blinds_done`)."""
    return sum(1 for b in g["blinds"] if b[2] <= step)


def icc_oneway(groups: list[list[float]]) -> dict:
    """One-way random-effects ANOVA ICC(1) by deal, unbalanced (n0 form), over groups of size >= 2."""
    groups = [x for x in groups if len(x) >= 2]
    if len(groups) < 3:
        return {"groups": len(groups), "icc": None}
    n = sum(len(x) for x in groups)
    k = len(groups)
    grand = sum(sum(x) for x in groups) / n
    ssb = sum(len(x) * (sum(x) / len(x) - grand) ** 2 for x in groups)
    ssw = sum(sum((v - sum(x) / len(x)) ** 2 for v in x) for x in groups)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - sum(len(x) ** 2 for x in groups) / n) / (k - 1)
    icc = (msb - msw) / (msb + (n0 - 1) * msw) if (msb + (n0 - 1) * msw) else None
    return {"groups": k, "games": n, "n0": round(n0, 3), "msb": round(msb, 3), "msw": round(msw, 3),
            "icc": None if icc is None else round(icc, 4)}


# ------------------------------------------------------------------------------------------------ copier timelines
def acquisitions(g: dict) -> list[dict]:
    """The agent's copier acquisitions from the shop event stream (shop and pack phases only; no step field, so the
    clock is the shop visit: v = NextRound events before the action, blinds done = v + 1 with no skipped blinds),
    each matched FIFO to a later shop-phase sale of the same key, else followed on the blind boards (entry and end)."""
    v = 0
    open_: dict[str, list[dict]] = defaultdict(list)
    acq: list[dict] = []
    unmatched_sales = Counter()
    for action, key, phase, rule, _ante in g["events"]:
        if action == "NextRound":
            v += 1
            continue
        if key not in COPIERS:
            continue
        if action in ("BuyCard", "PickPackCard"):
            a = {"key": key, "source": "shop_buy" if action == "BuyCard" else "pack_pick", "rule": rule, "v": v,
                 "fate": None, "delta": None}
            acq.append(a)
            open_[key].append(a)
        elif action == "SellJoker":
            if open_[key]:
                a = open_[key].pop(0)
                a["fate"], a["delta"], a["sale_phase"] = "agent_sale_shop", v - a["v"], phase
            else:
                unmatched_sales[key] += 1
    blinds = {b[0]: b for b in g["blinds"]}
    for key, lst in open_.items():
        for a in lst:
            gone = None
            for bno in sorted(blinds):
                if bno < a["v"] + 2:
                    continue
                entry, end = blinds[bno][4], blinds[bno][5]
                need = sum(1 for x in lst if x["v"] <= a["v"])
                if entry.count(key) < need or end.count(key) < need:
                    gone = bno
                    break
            if gone is not None:
                a["fate"], a["delta"] = "removed_off_events", gone - 2 - a["v"]
            else:
                a["fate"] = "held_to_end"
            a["blinds_after"] = int(g["row"]["blinds"]) - (a["v"] + 1)
    for a in acq:
        a.setdefault("blinds_after", int(g["row"]["blinds"]) - (a["v"] + 1))
    g["_unmatched_sales"] = unmatched_sales
    return acq


def entry_targets(keys: list[str]) -> list[tuple[str, bool]]:
    """(copier key, live target) for each copier on a blind-entry board: `jor.assignment` on the board order and the
    target key in `jor.COMPAT` (the engine's blueprint_compat)."""
    sids = list(range(len(keys)))
    out = []
    for c, t in jor.assignment(keys, sids).items():
        out.append((keys[c], t is not None and keys[t] in COMPAT))
    return out


# ------------------------------------------------------------------------------------------------ main
def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cache", required=True)
    a = p.parse_args()
    cache = Path(a.cache)
    kk = {**load(cache, "KkAO2_tranche"), **load(cache, "KkAO2_rest")}
    kf = {**load(cache, "KfAO2_tranche"), **load(cache, "KfAO2_rest")}
    ao2 = load(cache, "ao2_initial")
    scan = load(cache, "scan_initial")
    kk = {(k[0], k[1]): g for k, g in kk.items()}
    kf = {(k[0], k[1]): g for k, g in kf.items()}
    fam = {k: ao2.get(k, g) for k, g in scan.items()}
    el = {k: g["row"]["s26_stratum"] for k, g in fam.items() if int(g["row"]["s26_first_eligible_step"]) >= 0}
    R: dict = {"inputs": {"scan_games": len(scan), "ao2_games": len(ao2), "kk_games": len(kk), "kf_games": len(kf),
                          "eligible": len(el), "strata": dict(Counter(el.values()))}}
    assert set(kk) == set(el) == set(kf), "K outs hold exactly the AO2 family's eligible games"

    # ---------------------------------------------------------------- 0. reconcile with the committed records
    rec: dict = {}
    for s in ("blueprint", "brainstorm"):
        keys = sorted(k for k, v in el.items() if v == s)
        for cname, (x, y) in (("V Kk-base", (kk, fam)), ("Kf-base", (kf, fam)), ("Kk-Kf", (kk, kf))):
            d = [float(x[k]["row"]["blinds"]) - float(y[k]["row"]["blinds"]) for k in keys]
            rec[f"{s} {cname}"] = cr1(d, [k[1] for k in keys])
    cov = {ln: {"purchases": 0, "pairs": 0, "probe_paths_tried": 0} for ln in LIN}
    for k, g in kk.items():
        kl = g["k_log"]
        if kl["outcome"] != "trade" or kl["buy_key"] != BP or el[k] != "blueprint":
            continue
        valid = bool(g["labels"]) and all(int(x["pair_valid"]) == 1 for x in g["labels"])
        if not valid:
            continue
        c = cov[lin(k[0])]
        if part(k[1]) == "fit":
            c["purchases"] += 1
            c["pairs"] += int(kl["path"] == "sale" and int(kl["pre_full"]) == 1)
        elif kl["path"] == "sale" and int(kl["pre_full"]) == 1:
            c["probe_paths_tried"] += 1
    rec["coverage"] = cov
    rec["bp_trades_no_exit_target"] = sum(1 for g in kk.values() if g["k_log"]["outcome"] == "trade"
                                          and g["k_log"]["buy_key"] == BP and g["k_log"]["exit_target_key"] in ("-", ""))
    rec["ao_games_held_copier"] = sum(1 for g in scan.values() if int(g["row"]["s26_copier_held_any"]))
    rec["bp_only_probe_games"] = sum(1 for k, v in el.items() if v == "blueprint" and part(k[1]) == "probe")
    rec["outcomes"] = dict(Counter(g["k_log"]["outcome"] for g in kk.values()))
    # the recorder clock: blinds_done in every exit row equals the blind rows closed before its step
    clk = Counter()
    for src in (kk, kf):
        for g in src.values():
            for x in g["exits"]:
                clk[blinds_done_at(g, int(x["step"])) == int(x["blinds_done"])] += 1
    rec["clock_exit_rows_agree"] = dict(clk)
    R["0_reconcile"] = rec

    # ---------------------------------------------------------------- 1. bank composition
    def dtype(kl):
        return ("sale" if kl["path"] == "sale" else "direct") + ("_full" if int(kl["pre_full"]) else "_free")
    bank = Counter()
    bank_lin = Counter()
    probe_labels = Counter()
    trades = Counter()
    for k, g in kk.items():
        kl = g["k_log"]
        if kl["outcome"] != "trade":
            continue
        trades[(kl["buy_key"], dtype(kl), el[k], part(k[1]))] += 1
        valid = bool(g["labels"]) and all(int(x["pair_valid"]) == 1 for x in g["labels"])
        if not valid:
            continue
        for lab in g["labels"]:
            key = (kl["buy_key"], lab["kind"], dtype(kl), el[k])
            if part(k[1]) == "fit":
                bank[key] += 1
                bank_lin[(lin(k[0]), kl["buy_key"], lab["kind"])] += 1
            else:
                probe_labels[key] += 1
    R["1_bank"] = {
        "fit_labels_total": sum(bank.values()),
        "fit_labels": {"|".join(k): v for k, v in sorted(bank.items())},
        "fit_labels_by_lineage": {"|".join(k): v for k, v in sorted(bank_lin.items())},
        "probe_labels_total": sum(probe_labels.values()),
        "probe_labels": {"|".join(k): v for k, v in sorted(probe_labels.items())},
        "trades": {"|".join(k): v for k, v in sorted(trades.items())},
        "invalid_label_groups": sum(1 for g in kk.values() if g["k_log"]["outcome"] == "trade" and not (
            g["labels"] and all(int(x["pair_valid"]) == 1 for x in g["labels"]))),
        "labels_illegal_rows": sum(int(g["row"].get("k_labels") or 0) - len(g["labels"]) for g in kk.values()),
    }
    # sold jokers and exit targets
    sold = Counter()
    tgt = Counter()
    for k, g in kk.items():
        kl = g["k_log"]
        if kl["outcome"] != "trade":
            continue
        if kl["path"] == "sale":
            sold[(kl["buy_key"], kl["sell_class"], kl["sell_key"])] += 1
        t = kl["exit_target_key"] or "-"
        kind = "none" if t == "-" else ("compat" if t in COMPAT else "not_compat")
        tgt[(kl["buy_key"], el[k], part(k[1]), kind)] += 1
    R["1_bank"]["sold_by_K"] = {"|".join(k): v for k, v in sorted(sold.items(), key=lambda t: (t[0][0], -t[1]))}
    R["1_bank"]["sold_class"] = {"|".join(k): v for k, v in sorted(Counter((a, b) for (a, b, _), n in sold.items()
                                                                           for _ in range(n)).items())}
    R["1_bank"]["exit_target"] = {"|".join(k): v for k, v in sorted(tgt.items())}
    no_tgt = Counter()
    for k, g in kk.items():
        kl = g["k_log"]
        if kl["outcome"] == "trade" and (kl["exit_target_key"] or "-") == "-":
            valid = bool(g["labels"]) and all(int(x["pair_valid"]) == 1 for x in g["labels"])
            no_tgt[(kl["buy_key"], el[k], part(k[1]), dtype(kl), "in_bank" if valid and part(k[1]) == "fit" else
                    "not_in_bank", f"labels {len(g['labels']) if valid and part(k[1]) == 'fit' else 0}")] += 1
    R["1_bank"]["no_exit_target_trades"] = {"|".join(k): v for k, v in sorted(no_tgt.items())}
    alts = [lab["n_alt_sales"] for g in kk.values() for lab in g["labels"] if lab["kind"] == "sale"]
    R["1_bank"]["sale_labels_alt_sales"] = {"n": len(alts), "median": st.median(alts) if alts else None,
                                           "min": min(alts) if alts else None, "max": max(alts) if alts else None}

    # ---------------------------------------------------------------- 2. keeping under Kf and Kk
    def k_fate(g: dict) -> dict:
        kl, row = g["k_log"], g["row"]
        b0 = next(int(x["blinds_done"]) for x in g["exits"] if int(x["step"]) == int(kl["step"]))
        out = {"b_buy": b0, "blinds_after": int(row["blinds"]) - b0, "won": int(row["won"])}
        if int(row["k_copier_removed"] or 0):
            s = int(row["k_removed_step"])
            out.update(removed=1, sold=int(row["k_removed_sold"]), final=int(row["k_removed_final"]),
                       phase=row["k_removed_phase"], delta=blinds_done_at(g, s) - b0)
        else:
            out.update(removed=0)
        return out

    def fate_table(src: dict, copier: str, stratum: str) -> dict:
        keys = sorted(k for k, v in el.items() if v == stratum and src[k]["k_log"]["outcome"] == "trade"
                      and src[k]["k_log"]["buy_key"] == copier)
        rows = {k: k_fate(src[k]) for k in keys}
        t: dict = {"trades": len(keys)}
        t["removed"] = Counter()
        for f in rows.values():
            if f["removed"]:
                lab = ("voluntary_sale" if f["sold"] else ("final_transition" if f["final"] else "forced_removal"))
                t["removed"][f"{lab}|{f['phase']}|delta {f['delta']}"] += 1
        t["removed"] = dict(sorted(t["removed"].items()))
        t["kept_to_end"] = Counter()
        for f in rows.values():
            if not f["removed"]:
                t["kept_to_end"]["won" if f["won"] else f"lost, blinds after buy {min(f['blinds_after'], 6)}"
                                 + ("+" if f["blinds_after"] >= 6 and not f["won"] else "")] += 1
        t["kept_to_end"] = dict(sorted(t["kept_to_end"].items()))
        sales = [f for f in rows.values() if f["removed"] and f["sold"]]
        t["voluntary_sales"] = len(sales)
        t["sold_within_one_blind"] = sum(1 for f in sales if f["delta"] <= 1)
        reached_next_shop = [f for f in rows.values() if f["blinds_after"] >= 1 or (f["removed"] and f["delta"] <= 1)]
        t["reached_next_shop"] = len(reached_next_shop)
        t["delta_hist"] = dict(sorted(Counter(f["delta"] for f in sales).items()))
        t["by_lineage"] = {ln: {"trades": sum(1 for k in keys if lin(k[0]) == ln),
                                "sold": sum(1 for k in keys if lin(k[0]) == ln and rows[k]["removed"] and rows[k]["sold"]),
                                "sold_le1": sum(1 for k in keys if lin(k[0]) == ln and rows[k]["removed"]
                                                and rows[k]["sold"] and rows[k]["delta"] <= 1)} for ln in LIN}
        t["by_part"] = {pt: {"trades": sum(1 for k in keys if part(k[1]) == pt),
                             "sold": sum(1 for k in keys if part(k[1]) == pt and rows[k]["removed"] and rows[k]["sold"])}
                        for pt in ("fit", "probe")}
        return t, rows

    sec2: dict = {}
    kf_rows: dict = {}
    for copier, stratum in ((BP, "blueprint"), (BS, "brainstorm")):
        t, rows = fate_table(kf, copier, stratum)
        sec2[f"Kf {copier} ({stratum}-only)"] = t
        kf_rows.update(rows)
        t2, _ = fate_table(kk, copier, stratum)
        sec2[f"Kk {copier} ({stratum}-only)"] = t2
    sec2["Kk counters"] = {
        "kk_lifts_total": sum(int(g["row"]["kk_lifts"] or 0) for g in kk.values()),
        "k_copier_removed_total": sum(int(g["row"]["k_copier_removed"] or 0) for g in kk.values()),
        "kk_masked_steps_games_gt0": sum(1 for g in kk.values() if int(g["row"]["kk_masked_steps"] or 0) > 0),
        "kk_masked_steps_median": st.median(int(g["row"]["kk_masked_steps"] or 0) for g in kk.values()),
        "kk_masked_steps_total": sum(int(g["row"]["kk_masked_steps"] or 0) for g in kk.values()),
        "kf_k_copier_removed_total": sum(int(g["row"]["k_copier_removed"] or 0) for g in kf.values()),
        "kf_kk_masked_steps_total": sum(int(g["row"]["kk_masked_steps"] or 0) for g in kf.values()),
    }
    # do the kept Kf games equal their Kk games? and where Kk - Kf sits
    split: dict = {}
    for stratum, copier in (("blueprint", BP), ("brainstorm", BS)):
        keys = sorted(k for k, v in el.items() if v == stratum)
        kept = [k for k in keys if not kf_rows[k]["removed"]]
        soldk = [k for k in keys if kf_rows[k]["removed"]]
        same = sum(1 for k in kept if kf[k]["row"]["s26_final_hash"] == kk[k]["row"]["s26_final_hash"])
        same_b = sum(1 for k in kept if kf[k]["row"]["blinds"] == kk[k]["row"]["blinds"])
        d_sold = [float(kk[k]["row"]["blinds"]) - float(kf[k]["row"]["blinds"]) for k in soldk]
        d_kept = [float(kk[k]["row"]["blinds"]) - float(kf[k]["row"]["blinds"]) for k in kept]
        split[stratum] = {"games": len(keys), "kf_kept": len(kept), "kept_same_final_hash": same,
                          "kept_same_blinds": same_b, "kf_removed": len(soldk),
                          "Kk-Kf on removed games": cr1(d_sold, [k[1] for k in soldk]),
                          "Kk-Kf on kept games": cr1(d_kept, [k[1] for k in kept]),
                          "Kk-Kf sum over removed / all games": round(sum(d_sold) / len(keys), 4),
                          "wins kk/kf/base": [sum(int(kk[k]["row"]["won"]) for k in keys),
                                              sum(int(kf[k]["row"]["won"]) for k in keys),
                                              sum(int(fam[k]["row"]["won"]) for k in keys)]}
    sec2["Kk_vs_Kf_split"] = split
    R["2_keeping"] = sec2

    # ---------------------------------------------------------------- 3. keep states on disk
    def keep_snaps(src: dict, arm: str) -> dict:
        tab = Counter()
        games_with = Counter()
        eternal = 0
        before_sale = Counter()
        sold_no_prior = Counter()
        for k, g in src.items():
            kl = g["k_log"]
            if kl["outcome"] != "trade":
                continue
            sid, ks = int(kl["buy_sid"]), int(kl["step"])
            assert [s["step"] for s in g["snaps"]] == [int(x["step"]) for x in g["exits"]]
            held = [s for s in g["snaps"] if s["step"] > ks and any(j["sid"] == sid for j in s["board"])]
            eternal += sum(1 for s in held for j in s["board"] if j["sid"] == sid and j["eternal"])
            key = (kl["buy_key"], el[k], lin(k[0]), part(k[1]))
            tab[key] += len(held)
            games_with[key] += int(bool(held))
            if arm == "Kf" and int(g["row"]["k_copier_removed"] or 0) and int(g["row"]["k_removed_sold"] or 0):
                rs_ = int(g["row"]["k_removed_step"])
                n_before = sum(1 for s in held if s["step"] < rs_)
                before_sale[(kl["buy_key"], el[k])] += n_before
                sold_no_prior[(kl["buy_key"], el[k], "has prior keep snapshot" if n_before else "none")] += 1
        agg = defaultdict(lambda: Counter())
        for (c, s, ln, pt), n in tab.items():
            agg[f"{c}|{s}"][f"{ln}|{pt}"] += n
        gw = defaultdict(lambda: Counter())
        for (c, s, ln, pt), n in games_with.items():
            gw[f"{c}|{s}"][f"{ln}|{pt}"] += n
        out = {"snapshots_copier_held": {k: dict(sorted(v.items())) | {"total": sum(v.values())} for k, v in agg.items()},
               "games_with_one_or_more": {k: dict(sorted(v.items())) | {"total": sum(v.values())} for k, v in gw.items()},
               "copier_eternal_in_snapshots": eternal}
        if arm == "Kf":
            out["snapshots_before_voluntary_sale"] = {"|".join(k): v for k, v in before_sale.items()}
            out["sold_games_prior_keep_snapshot"] = {"|".join(k): v for k, v in sorted(sold_no_prior.items())}
        return out

    R["3_keep_states"] = {"Kk": keep_snaps(kk, "Kk"), "Kf": keep_snaps(kf, "Kf")}

    # ---------------------------------------------------------------- 4. own copier behaviour without K
    sec4: dict = {}
    for fname, rows in (("AO (scan AO26)", scan), ("AO2 family", fam)):
        n_games = Counter(lin(k[0]) for k in rows)
        acq = Counter()
        fates = Counter()
        within = Counter()
        sold_tot = Counter()
        reach = Counter()
        off_events = Counter()
        unmatched = Counter()
        entries = Counter()
        no_event_board = Counter()
        rules = Counter()
        for k, g in rows.items():
            ln = lin(k[0])
            acqs = acquisitions(g)
            for key, n in g["_unmatched_sales"].items():
                unmatched[key] += n
            for x in acqs:
                acq[(x["key"], x["source"], ln)] += 1
                rules[x["rule"] or "agent"] += 1
                fates[(x["key"], x["fate"] if x["fate"] != "agent_sale_shop" else f"agent_sale_shop delta {x['delta']}")] += 1
                if x["fate"] == "agent_sale_shop":
                    sold_tot[x["key"]] += 1
                    within[x["key"]] += int(x["delta"] <= 1)
                if x["blinds_after"] >= 1 or (x["fate"] == "agent_sale_shop" and x["delta"] <= 1):
                    reach[x["key"]] += 1
                if x["fate"] == "removed_off_events":
                    off_events[(x["key"], x["delta"])] += 1
            first_board = {}
            for b in g["blinds"]:
                for c, live in entry_targets(b[4]):
                    entries[(c, "held", ln)] += 1
                    entries[(c, "live", ln)] += int(live)
                    first_board.setdefault(c, b[0])
            have = {x["key"] for x in acqs}
            for c in first_board:
                if c not in have:
                    no_event_board[c] += 1
        tot = sum(n_games.values())
        per_k = lambda n, d: round(1000 * n / d, 2)  # noqa: E731
        sec4[fname] = {
            "games": dict(n_games),
            "acquisitions": {f"{c}|{s}": {ln: acq[(c, s, ln)] for ln in LIN} | {"total": sum(acq[(c, s, ln)] for ln in LIN),
                             "per_1000": per_k(sum(acq[(c, s, ln)] for ln in LIN), tot)}
                             for c in COPIERS for s in ("shop_buy", "pack_pick")},
            "acquisition_rule_field": dict(rules),
            "fates": {"|".join(map(str, k)): v for k, v in sorted(fates.items(), key=str)},
            "agent_shop_sales": dict(sold_tot), "sold_within_one_blind": dict(within),
            "reached_next_shop_or_sold_by_then": dict(reach),
            "removed_off_events_delta": {"|".join(map(str, k)): v for k, v in sorted(off_events.items(), key=str)},
            "shop_sales_without_acquisition_event": dict(unmatched),
            "games_copier_on_board_without_acquisition_event": dict(no_event_board),
            "blind_entries": {f"{c}|{w}": {ln: entries[(c, w, ln)] for ln in LIN} | {
                "total": sum(entries[(c, w, ln)] for ln in LIN),
                "per_1000_games": per_k(sum(entries[(c, w, ln)] for ln in LIN), tot)} for c in COPIERS
                for w in ("held", "live")},
        }
    # offered exits: K's eligibility test on the agent's own exits, by reason, before / after the first eligible exit
    for fname, rows in (("AO (scan AO26)", scan), ("AO2 family", fam)):
        reasons = Counter()
        decl = Counter()
        held_off = Counter()
        exits_offered = 0
        for k, g in rows.items():
            fe = int(g["row"]["s26_first_eligible_step"])
            snaps = {s["step"]: s for s in g.get("snaps", [])}
            for x in g["exits"]:
                if not int(x["offered"] or 0):
                    continue
                exits_offered += 1
                when = "no eligible exit in game" if fe < 0 else ("first eligible exit" if int(x["step"]) == fe else
                                                                  ("before first eligible" if int(x["step"]) < fe
                                                                   else "after first eligible"))
                keys = x["offer_keys"].split()
                paths = x["offer_paths"].split()
                why = x["offer_reasons"].split()
                for c, pth, w in zip(keys, paths, why):
                    status = (f"eligible {pth}" if pth != "-" and not x["gate"] else f"ineligible {w}")
                    reasons[(c, when, status)] += 1
                s = snaps[int(x["step"])]
                others = [j["key"] for j in s["board"] if j["key"] not in COPIERS]
                held = any(j["key"] in COPIERS for j in s["board"])
                held_off[held] += 1
                for c in set(keys):
                    decl[(c, "no COMPAT joker held" if not any(o in COMPAT for o in others) else "COMPAT joker held",
                          "eligible exit" if int(x["k_eligible"]) else "ineligible exit")] += 1
        sec4[fname]["offered_exits"] = exits_offered
        sec4[fname]["offers_by_reason"] = {"|".join(k): v for k, v in sorted(reasons.items())}
        sec4[fname]["offered_exit_board_targets"] = {"|".join(k): v for k, v in sorted(decl.items())}
        sec4[fname]["offered_exits_copier_already_held"] = dict(held_off)
    st_counts = Counter()
    for g in scan.values():
        for x in g["exits"]:
            if x["held_copiers"]:
                st_counts[(x["ao2_status"], "unsupported" if x["ao2_unsupported"] else "-")] += 1
    sec4["scan held-copier exits: AO2 shadow status"] = {"|".join(k): v for k, v in sorted(st_counts.items())}
    R["4_own_behaviour"] = sec4

    # ---------------------------------------------------------------- 5. C2 power inputs
    sec5: dict = {}
    for stratum in ("blueprint", "brainstorm"):
        keys = sorted(k for k, v in el.items() if v == stratum)
        base = [float(fam[k]["row"]["blinds"]) for k in keys]
        dkk = [float(kk[k]["row"]["blinds"]) - float(fam[k]["row"]["blinds"]) for k in keys]
        dkf = [float(kf[k]["row"]["blinds"]) - float(fam[k]["row"]["blinds"]) for k in keys]
        dkkf = [float(kk[k]["row"]["blinds"]) - float(kf[k]["row"]["blinds"]) for k in keys]
        t = {"N": len(keys), "G": len({k[1] for k in keys}), "sd base": sd(base), "mean base": round(st.mean(base), 4),
             "sd Kk-base": sd(dkk), "sd Kf-base": sd(dkf), "sd Kk-Kf": sd(dkkf),
             "by_lineage": {}, "by_part": {}}
        for ln in LIN:
            idx = [i for i, k in enumerate(keys) if lin(k[0]) == ln]
            t["by_lineage"][ln] = {"N": len(idx), "mean base": round(st.mean(base[i] for i in idx), 4),
                                   "sd base": sd([base[i] for i in idx]), "sd Kk-base": sd([dkk[i] for i in idx]),
                                   "sd Kf-base": sd([dkf[i] for i in idx]), "sd Kk-Kf": sd([dkkf[i] for i in idx])}
        for pt in ("fit", "probe"):
            idx = [i for i, k in enumerate(keys) if part(k[1]) == pt]
            t["by_part"][pt] = {"N": len(idx), "mean base": round(st.mean(base[i] for i in idx), 4),
                                "sd base": sd([base[i] for i in idx]), "sd Kk-base": sd([dkk[i] for i in idx])}
        by_deal = defaultdict(list)
        for i, k in enumerate(keys):
            by_deal[k[1]].append(i)
        t["deals_by_lineages"] = dict(sorted(Counter(len(v) for v in by_deal.values()).items()))
        t["icc_base"] = icc_oneway([[base[i] for i in v] for v in by_deal.values()])
        t["icc_Kk-base"] = icc_oneway([[dkk[i] for i in v] for v in by_deal.values()])
        t["icc_Kf-base"] = icc_oneway([[dkf[i] for i in v] for v in by_deal.values()])
        # counts per lineage, block and per 1,000 deals
        t["counts"] = {}
        for ln in LIN:
            n_fit = sum(1 for k in keys if lin(k[0]) == ln and part(k[1]) == "fit")
            n_pr = sum(1 for k in keys if lin(k[0]) == ln and part(k[1]) == "probe")
            t["counts"][ln] = {"fit 922000-925499": n_fit, "probe 925500-926999": n_pr, "all 5000": n_fit + n_pr,
                               "per_1000 deals (all)": round((n_fit + n_pr) / 5, 2),
                               "per_1000 deals (probe)": round(n_pr / 1.5, 2)}
        # the AO family's own strata (the scan's first eligible exits) for comparison
        t["counts_AO_scan"] = {ln: sum(1 for k, g in scan.items() if lin(k[0]) == ln and
                                       int(g["row"]["s26_first_eligible_step"]) >= 0 and
                                       g["row"]["s26_stratum"] == stratum) for ln in LIN}
        sec5[stratum] = t
    # the 1,000-deal tranche figures for comparison with the committed sizing (sd 2.71 Kk, 2.27 Kf)
    keys = sorted(k for k, v in el.items() if v == "blueprint" and k[1] <= 922999)
    sec5["tranche blueprint"] = {"N": len(keys),
                                 "sd Kk-base": sd([float(kk[k]["row"]["blinds"]) - float(fam[k]["row"]["blinds"]) for k in keys]),
                                 "sd Kf-base": sd([float(kf[k]["row"]["blinds"]) - float(fam[k]["row"]["blinds"]) for k in keys])}
    R["5_power_inputs"] = sec5

    # ---------------------------------------------------------------- 6. per-lineage contrasts
    sec6: dict = {}
    for stratum in ("blueprint", "brainstorm"):
        for ln in LIN:
            keys = sorted(k for k, v in el.items() if v == stratum and lin(k[0]) == ln)
            row = {}
            for cname, (x, y) in (("V Kk-base", (kk, fam)), ("Kf-base", (kf, fam)), ("Kk-Kf", (kk, kf))):
                d = [float(x[k]["row"]["blinds"]) - float(y[k]["row"]["blinds"]) for k in keys]
                row[cname] = cr1(d, [k[1] for k in keys])
            sec6[f"{stratum} {ln}"] = row
    R["6_per_lineage"] = sec6
    print(json.dumps(R, indent=1, default=str))


if __name__ == "__main__":
    main()
