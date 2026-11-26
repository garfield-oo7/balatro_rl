"""shop01 gates (notes/decisions/advisor/shop01_plan.md section C), computed by code so the lane script enforces them
(trail review ft01, flag 5: gates were never self-enforcing). Exit 0: the gate passes; exit 3: it fires; anything
else: an error (the lane stops either way). The thresholds are frozen with the pre-registration.

    g0 BC_DIR                 held-out hard-set agreement of the saved epoch (bc_log.json final_heldout) below G0_HARD fires
    g0b BC_DIR                shop01b, the offline gate on the saved epoch's held-out numbers: hard-set agreement below
                              G0_HARD, SellJoker agreement below G0B_SELL, or the full-slot sell AUC below G0B_AUC fires
    g1 RESULTS_JSON AGENT     the agent's own-shop mean blinds (scripted_shop arm A rows) below G1_BLINDS fires
    g2 RESULTS_JSON AGENT BASE  the agent + shop C rows differ from the recorded BASE + shop C rows (blinds, steps,
                              jokers at end) on any panel seed: fires (hand play must be the base's exactly)
    g2c RESULTS_JSON AGENT BASE_RESULTS_JSON BASE  shop01c, arm A (own shop) of AGENT vs arm A of BASE (shop01b_sK), game
                              by game: a game the rule never changed (sell_rule_changed 0) or whose shop events equal the
                              base's must give the base's row (blinds, steps, jokers at end); otherwise the first differing
                              event must be the agent's SellJoker in the shop phase. Any other game fires. (G2 compares arm C,
                              where shop C takes every shop decision, so it cannot see a shop-phase rule.)

Usage: .balatro/bin/python scripts/shop01_gates.py g2 runs/shop01_s1_panel/results.json shop01_s1 ft01_s1@1M
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402

G0_HARD = 0.40
G0B_SELL = 0.15                        # shop01b pre-registration (frozen there)
G0B_AUC = 0.85
G1_BLINDS = 8.0
FIELDS = ("blinds", "steps", "jokers_at_end")


def _rows(results: str, agent: str, arm: str) -> list[dict]:
    for r in json.loads(Path(results).read_text())["results"]:
        if r["agent"] == agent and r["arm"] == arm:
            return r["rows"]
    raise SystemExit(f"{results}: no {agent} arm {arm} rows")


def g0(bc_dir: str) -> tuple[bool, str]:
    last = json.loads((Path(bc_dir) / "bc_log.json").read_text())["final_heldout"]       # the saved epoch's held-out numbers
    acc = last["hard"]["accuracy"]
    return acc is not None and acc >= G0_HARD, f"G0 held-out hard-set agreement {acc} on {last['hard']['n']} decisions (bar {G0_HARD})"


def g0b(bc_dir: str) -> tuple[bool, str]:
    last = json.loads((Path(bc_dir) / "bc_log.json").read_text())["final_heldout"]
    hard, sell, auc = last["hard"]["accuracy"], last["by_type"].get("SellJoker", {}).get("accuracy"), last["full_slot"]["auc"]
    ok = all(x is not None for x in (hard, sell, auc)) and hard >= G0_HARD and sell >= G0B_SELL and auc >= G0B_AUC
    return ok, (f"G0b held-out hard-set agreement {hard} (bar {G0_HARD}), SellJoker {sell} on "
                f"{last['by_type'].get('SellJoker', {}).get('n')} (bar {G0B_SELL}), full-slot sell AUC {auc} on "
                f"{last['full_slot']['n']} states, {last['full_slot']['swap_sell']} swap_sell (bar {G0B_AUC})")


def g1(results: str, agent: str) -> tuple[bool, str]:
    rows = _rows(results, agent, "A")
    mean = sum(r["blinds"] for r in rows) / len(rows)
    return mean >= G1_BLINDS, f"G1 {agent} own-shop mean blinds {mean:.3f} over {len(rows)} games (bar {G1_BLINDS})"


def g2(results: str, agent: str, base: str, data: Path | None = None) -> tuple[bool, str]:
    if data is None:
        from reevaluate import data_dir
        data = data_dir()
    got = {r["seed"]: tuple(str(r[f]) for f in FIELDS) for r in _rows(results, agent, "C")}
    want = {int(r["seed"]): tuple(r[f] for f in FIELDS) for r in csv.DictReader(rf.open_text(data / "shop_baseline" / f"{base}+shopC" / "runs.csv"))}
    differ = sorted(s for s in want if got.get(s) != want[s])
    extra = sorted(set(got) - set(want))
    ok = not differ and not extra and len(got) == len(want)
    return ok, f"G2 {agent}+shopC vs {base}+shopC: {len(want) - len(differ)} of {len(want)} games identical; differ {differ[:10]}; unpaired {extra[:10]}"


def _events(results: str, agent: str) -> dict[int, list[tuple]]:
    for r in json.loads(Path(results).read_text())["results"]:
        if r["agent"] == agent and r["arm"] == "A":
            out: dict[int, list[tuple]] = {}
            for e in r["events"]:
                out.setdefault(int(e["seed"]), []).append((e["phase"], e["action"], e["key"], str(e["cost"]), e["dollars"]))
            return out
    raise SystemExit(f"{results}: no {agent} arm A events")


def g2c(results: str, agent: str, base_results: str, base: str) -> tuple[bool, str]:
    got = {r["seed"]: r for r in _rows(results, agent, "A")}
    want = {r["seed"]: r for r in _rows(base_results, base, "A")}
    ev, bev = _events(results, agent), _events(base_results, base)
    bad, changed = [], 0
    for s in sorted(want):
        g, w = got.get(s), want[s]
        if g is None:
            bad.append(s)
            continue
        same_row = all(str(g[f]) == str(w[f]) for f in FIELDS)
        a, b = ev.get(s, []), bev.get(s, [])
        if g.get("sell_rule_changed", 0) == 0 or a == b:
            bad += [] if same_row else [s]
            continue
        changed += 1
        i = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        if i >= len(a) or a[i][:2] != ("shop", "SellJoker"):
            bad.append(s)
    extra = sorted(set(got) - set(want))
    ok = not bad and not extra
    return ok, (f"G2c {agent} arm A vs {base} arm A: {len(want) - changed - len([s for s in bad if s in want])} games identical, "
                f"{changed} changed by the rule; bad {bad[:10]} ({len(bad)}); unpaired {extra[:10]}")


def main() -> None:
    gate, args = sys.argv[1], sys.argv[2:]
    ok, msg = {"g0": g0, "g0b": g0b, "g1": g1, "g2": g2, "g2c": g2c}[gate](*args)
    print(msg)
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main()
