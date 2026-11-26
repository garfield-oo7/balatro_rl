"""shop26 Stage C close-out: failure analysis facts (descriptive, post hoc; never a verdict).

Reads only committed files and prints `failure_facts.txt` and `failure_facts.json` next to this script:
- A. The OT copier teacher (C1): greedy agreement on every fitting label after each teacher step, by decision type and
  copier, from `c1/teacher/shop26cot_s{1,2,3}_shop_teacher.jsonl` (byte copies of the Mac lane logs, SHA256SUMS).
- B. The (took) and (stayed) probes split into their two factors: P(K's sale) and P(Blueprint buy | after the sale),
  medians over each lineage's frozen full-board probe paths, plus the direct-buy probe, from `c1/probes/*.json`.
- C. How the 60,000 C2-O games end (30 copies x 2,000 deals, the agent's own shop and hand play with AO1 at every shop
  exit, arm AO1C), per arm P and O, from the recorded rows `data/jackdaw_0.2.3/shop26c/C2O/shop_baseline/*/`:
  the losing blind, how close the losing blind came (chips / target), money and interest at shops, shop actions per
  visit (with joker sales, shop Tarot buys, and visits that entered with $50 or more and bought no joker or planet and
  opened no pack; `visits.csv` has no Tarot column, so Tarot buys are counted from the event stream per ante, not per
  visit), RedeemVoucher actions, jokers held at the end, and the Blueprint opportunity fates (first eligible offer
  per copy-deal).

    python3 notes/decisions/rust_port/shop26/stageC/closeout/failure_facts.py
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGEC = HERE.parent
ROOT = STAGEC.parents[4]
ROWS = ROOT / "data/jackdaw_0.2.3/shop26c/C2O/shop_baseline"
csv.field_size_limit(sys.maxsize)
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402  (data_csv_gz: a cell CSV is plain or .csv.gz)
LINEAGES = (1, 2, 3)
SNAPSHOTS = (1, 50, 100, 150, 195)
RICH = 50                                                   # "rich_no_purchase": a visit entered with $50 or more


def rows(path: Path):
    with rf.open_text(path, newline="") as f:
        yield from csv.DictReader(f)


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def teacher() -> dict:
    out = {}
    for k in LINEAGES:
        log = [json.loads(line) for line in open(STAGEC / f"c1/teacher/shop26cot_s{k}_shop_teacher.jsonl")]
        steps = {r["update"]: r for r in log if "agree" in r}
        last = max(steps)
        out[f"s{k}"] = {
            "teacher_steps": len(steps), "last_update": last,
            "off_row": [r for r in log if r.get("teacher") == "off"],
            "snapshots": {u: {"ce": steps[u]["ce"], "all": steps[u]["agree"]["all"],
                              "blueprint": steps[u]["agree"]["copier"]["blueprint"],
                              "brainstorm": steps[u]["agree"]["copier"]["brainstorm"],
                              **{f"dtype_{d}": v for d, v in steps[u]["agree"]["dtype"].items()}}
                          for u in SNAPSHOTS if u in steps},
            "ce_change_last_20": round(steps[last]["ce"] - steps[last - 20]["ce"], 4),
        }
    return out


def probes() -> dict:
    out = {}
    for kind in ("took", "stayed"):
        for k in LINEAGES:
            r = json.load(open(STAGEC / f"c1/probes/{kind}_s{k}.json"))["readout"]
            full = [p for p in r["paths"] if p["group"] == "blueprint_sale_full"]
            direct = [p["p"] for p in r["paths"] if p["group"] == "blueprint_direct"]
            out[f"{kind}_s{k}"] = {
                "model_updates": r["bound"]["completed_updates"] if "bound" in r else None,
                "n_sale_paths": len(full),
                "median_p_sale": st.median(p["steps"][0] for p in full),
                "median_p_buy_after_sale": st.median(p["steps"][1] for p in full),
                "median_joint": st.median(p["p"] for p in full),
                "n_direct": len(direct), "median_direct_buy": st.median(direct) if direct else None}
    return out


def arm_of(copy_dir: str) -> str:
    return "P" if copy_dir.startswith("shop26c2p") else "O"


def games() -> dict:
    lose_at = {a: Counter() for a in "PO"}
    lose_frac = {a: defaultdict(list) for a in "PO"}           # chips / target at the losing blind, by ante
    entry_dollars = {a: defaultdict(list) for a in "PO"}       # dollars entering a shop visit, by ante
    visit_acts = {a: defaultdict(lambda: Counter()) for a in "PO"}
    jokers_end = {a: [] for a in "PO"}
    interest_total = {a: [] for a in "PO"}
    n_games, wins = Counter(), Counter()
    opp_fate = {a: Counter() for a in "PO"}
    acq = {a: Counter() for a in "PO"}
    vouchers = {a: Counter() for a in "PO"}                      # RedeemVoucher actions by key
    max_interest = {a: Counter() for a in "PO"}                 # games by their largest single-round interest
    copies = sorted(d.name for d in ROWS.iterdir() if d.is_dir())
    for name in copies:
        a, d = arm_of(name), ROWS / name
        for g in rows(d / "runs.csv"):
            n_games[a] += 1
            wins[a] += int(g["won"])
            jokers_end[a].append(int(g["n_jokers_at_end"]))
            interest_total[a].append(sum(int(x) for x in g["interest"].split()) if g["interest"] else 0)
        for b in rows(d / "blinds.csv.gz"):
            if b["outcome"] != "beaten":
                lose_at[a][(int(b["ante"]), b["slot"])] += 1
                t = float(b["target"])
                if t > 0:
                    lose_frac[a][int(b["ante"])].append(float(b["chips"]) / t)
        for v in rows(d / "visits.csv.gz"):
            an = int(v["ante"])
            entry_dollars[a][an].append(int(v["dollars_in"]))
            c = visit_acts[a][an]
            c["visits"] += 1
            for k in ("joker_buys", "planet_buys", "pack_picks", "packs_opened", "rerolls", "reroll_spend"):
                c[k] += int(v[k])
            idle = int(v["joker_buys"]) + int(v["planet_buys"]) + int(v["packs_opened"]) == 0
            c["no_joker_planet_or_pack"] += int(idle)
            c["rich_no_joker_planet_or_pack"] += int(idle and int(v["dollars_in"]) >= RICH)
        for e in rows(d / "events.csv.gz"):
            if e["phase"] == "shop" and e["action"] == "SellJoker":
                visit_acts[a][int(e["ante"])]["joker_sales"] += 1
            if e["phase"] == "shop" and e["action"] == "BuyCard" and e["set"] == "Tarot":
                visit_acts[a][int(e["ante"])]["tarot_buys"] += 1
            if e["action"] == "RedeemVoucher":
                vouchers[a][e["key"]] += 1
        for g in rows(d / "runs.csv"):
            if g["interest"]:
                max_interest[a][max(int(x) for x in g["interest"].split())] += 1
        for o in rows(d / "c_opp.csv"):
            opp_fate[a][o["fate"]] += 1
        for r in rows(d / "c_acq.csv"):
            acq[a][(r["key"], r["how"])] += 1
    out = {"copies": len(copies), "games": dict(n_games), "wins": dict(wins), "arms": {}}
    for a in "PO":
        n = n_games[a]
        losses = sum(lose_at[a].values())
        by_ante = Counter()
        for (an, _slot), c in lose_at[a].items():
            by_ante[an] += c
        out["arms"][a] = {
            "losses": losses,
            "loss_share_by_ante": {an: round(c / losses, 4) for an, c in sorted(by_ante.items())},
            "top_losing_blinds": [(f"Ante {an} {slot}", c, round(c / n, 4)) for (an, slot), c in lose_at[a].most_common(8)],
            "losing_blind_score_share_median_by_ante": {an: round(st.median(v), 3) for an, v in sorted(lose_frac[a].items())},
            "losing_blind_under_half": round(sum(x < 0.5 for v in lose_frac[a].values() for x in v) / max(1, losses), 4),
            "shop_dollars_in_median_by_ante": {an: st.median(v) for an, v in sorted(entry_dollars[a].items())},
            "shop_dollars_in_p90_by_ante": {an: q(v, 0.9) for an, v in sorted(entry_dollars[a].items())},
            "per_visit_by_ante": {an: {k: round(c[k] / c["visits"], 3) for k in
                                       ("joker_buys", "joker_sales", "planet_buys", "tarot_buys", "pack_picks",
                                        "packs_opened", "rerolls", "reroll_spend", "no_joker_planet_or_pack",
                                        "rich_no_joker_planet_or_pack")} | {"visits": c["visits"]}
                                  for an, c in sorted(visit_acts[a].items())},
            "interest_per_game_mean": round(st.mean(interest_total[a]), 3),
            "games_by_largest_round_interest": dict(sorted(max_interest[a].items())),
            "voucher_redemptions_per_1k": {k: round(1000 * c / n, 2) for k, c in vouchers[a].most_common(8)},
            "jokers_at_end": dict(sorted(Counter(jokers_end[a]).items())),
            "blueprint_opportunity_fates": dict(opp_fate[a]),
            "copier_acquisitions_per_1k": {f"{k} {h}": round(1000 * c / n, 2) for (k, h), c in sorted(acq[a].items())},
        }
    return out


def text(f: dict) -> str:
    L = ["shop26 Stage C close-out failure facts (descriptive, post hoc; never a verdict). Script failure_facts.py.", ""]
    L.append("A. OT copier teacher: greedy agreement on all fitting labels, measured after each teacher step")
    for k, t in f["teacher"].items():
        L.append(f"  {k}: {t['teacher_steps']} teacher steps (one per PPO update, updates 1-{t['last_update']}); "
                 f"cross-entropy change over the last 20 steps {t['ce_change_last_20']:+}")
        for u, s in t["snapshots"].items():
            L.append(f"    update {u:>3}: ce {s['ce']:.3f} all {s['all']:.3f} | Blueprint {s['blueprint']:.3f} "
                     f"Brainstorm {s['brainstorm']:.3f} | direct {s['dtype_direct']:.3f} sale {s['dtype_sale']:.3f} "
                     f"buy {s['dtype_buy']:.3f}")
    L += ["", "B. Probe factors on the frozen full-board Blueprint probe paths (held out from fitting)"]
    for k, p in f["probes"].items():
        L.append(f"  {k:<10} updates {p['model_updates']}: n {p['n_sale_paths']}, median P(sale) {p['median_p_sale']:.4f}, "
                 f"median P(buy | after sale) {p['median_p_buy_after_sale']:.4f}, median joint {p['median_joint']:.5f}; "
                 f"direct buy n {p['n_direct']} median {p['median_direct_buy']:.4f}")
    g = f["games"]
    L += ["", f"C. C2-O games: {g['copies']} copies, games {g['games']}, wins {g['wins']}"]
    for a, s in g["arms"].items():
        L.append(f"  arm {a}: losses {s['losses']}")
        L.append(f"    loss share by ante: {s['loss_share_by_ante']}")
        L.append(f"    top losing blinds (count, share of games): {s['top_losing_blinds']}")
        L.append(f"    losing blind, median chips / target by ante: {s['losing_blind_score_share_median_by_ante']}")
        L.append(f"    losing blinds scoring under half the target: {s['losing_blind_under_half']}")
        L.append(f"    shop entry dollars, median by ante: {s['shop_dollars_in_median_by_ante']}")
        L.append(f"    shop entry dollars, 90th percentile by ante: {s['shop_dollars_in_p90_by_ante']}")
        L.append("    per shop visit by ante:")
        for an, v in s["per_visit_by_ante"].items():
            L.append(f"      ante {an}: {v}")
        L.append(f"    interest per game, mean $: {s['interest_per_game_mean']}; games by largest one-round interest "
                 f"(base interest is at most $5 a round, reached at $25): {s['games_by_largest_round_interest']}")
        L.append(f"    RedeemVoucher actions per 1,000 games (top 8): {s['voucher_redemptions_per_1k']}")
        L.append(f"    jokers held at the end (count: games): {s['jokers_at_end']}")
        L.append(f"    Blueprint opportunity fates: {s['blueprint_opportunity_fates']}")
        L.append(f"    copier acquisitions per 1,000 games: {s['copier_acquisitions_per_1k']}")
    return "\n".join(L) + "\n"


def main() -> None:
    f = {"teacher": teacher(), "probes": probes(), "games": games()}
    (HERE / "failure_facts.json").write_text(json.dumps(f, indent=1, default=str) + "\n")
    (HERE / "failure_facts.txt").write_text(text(f))
    print(text(f))


if __name__ == "__main__":
    main()
