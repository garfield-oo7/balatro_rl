"""shop26 Stage C data facts, step 1: one compact per-game cache per Stage B out (read-only on the raw outs).

    python extract.py --out-root ~/personal_projects/balatro_rl/jobs/shop26/run/out --cache DIR [NAME...]

NAME is an out folder (scan_initial, ao2_initial, KkAO2_tranche, KkAO2_rest, KfAO2_tranche, KfAO2_rest; default all).
Each out's results.json is loaded once (the scan peaks near 4 GB), and its side files are opened only where needed:
K outs for traded games (snapshots after K's step; Kk labels), base outs for games with a recorded copier offer.
Writes DIR/<NAME>.json.gz: a list of per-game dicts. Nothing is written next to the raw outs.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / "scripts"))
import joker_order_rule as jor  # noqa: E402

COPIERS = set(jor.COPIERS)
ROW_KEYS = ("seed", "blinds", "won", "ante", "steps", "shop_visits", "s26_copier_held_any", "s26_first_eligible_step",
            "s26_stratum", "s26_exits_n", "s26_final_hash", "k_labels", "k_fired", "k_traded", "k_unsupported",
            "k_steps", "kk_masked_steps", "kk_lifts", "k_copier_removed", "k_bought_key", "k_bought_sid",
            "k_removed_phase", "k_removed_step", "k_removed_sold", "k_removed_final", "masked_taken", "dead_end")
EXIT_KEYS = ("step", "visit", "ante", "blinds_done", "dollars", "n_jokers", "slots", "free_slots", "held_copiers",
             "offered", "offer_keys", "offer_sids", "offer_costs", "offer_paths", "offer_reasons", "offer_sales", "gate",
             "k_eligible", "eligible_keys", "first_eligible", "n_copiers", "ao2_status", "ao2_unsupported")
EV_ACTIONS = {"BuyCard", "PickPackCard", "SellJoker", "NextRound", "UseConsumable", "OpenBooster"}


def keys_of(board_json: str) -> list[str]:
    return [c["key"] for c in json.loads(board_json or "[]")]


def snap_board(d: dict) -> list[dict]:
    return [{"key": c["center"], "sid": int(c["sort_id"]),
             "eternal": bool((c.get("stickers") or {}).get("eternal") or c.get("eternal")),
             "edition": c.get("edition") or ""} for c in d["areas"]["jokers"]]


def side_path(out: Path, agent: str, arm: str, deal: int) -> Path:
    return out / "side" / f"{agent}_{arm}" / f"{deal}.json.gz"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out-root", required=True)
    p.add_argument("--cache", required=True)
    p.add_argument("names", nargs="*", default=["KkAO2_tranche", "KkAO2_rest", "KfAO2_tranche", "KfAO2_rest",
                                                "ao2_initial", "scan_initial"])
    a = p.parse_args()
    Path(a.cache).mkdir(parents=True, exist_ok=True)
    for name in a.names:
        out = Path(a.out_root).expanduser() / name
        data = json.loads((out / "results.json").read_text())
        games = []
        for r in data["results"]:
            agent, arm = r["agent"], r["arm"]
            by: dict[str, dict] = defaultdict(lambda: defaultdict(list))
            for s in ("events", "blinds", "s26_exits", "k_log", "game_end", "ao2_log"):
                for x in r.get(s, []):
                    by[s][int(x["seed"])].append(x)
            for row in r["rows"]:
                deal = int(row["seed"])
                g = {"agent": agent, "arm": arm, "deal": deal, "row": {k: row.get(k) for k in ROW_KEYS}}
                g["events"] = [[e["action"], e["key"], e["phase"], e["rule"], e["ante"]]
                               for e in by["events"][deal] if e["action"] in EV_ACTIONS]
                g["blinds"] = [[int(b["blind_no"]), int(b["entry_step"]), int(b["end_step"]), b["outcome"],
                                keys_of(b["entry_board"]), keys_of(b["end_board"])] for b in by["blinds"][deal]]
                g["exits"] = [{k: x.get(k) for k in EXIT_KEYS} for x in by["s26_exits"][deal]]
                g["k_log"] = by["k_log"][deal][0] if by["k_log"][deal] else None
                g["ao2_log"] = [{k: x.get(k) for k in ("step", "status", "unsupported", "keys_live", "targets_chosen",
                                                        "idle_chosen")} for x in by["ao2_log"][deal]]
                ge = by["game_end"][deal]
                g["end"] = {"outcome": ge[0]["outcome"], "keys": ge[0]["keys"]} if ge else None
                k = g["k_log"]
                need_side = (k is not None and k.get("outcome") == "trade") or any(int(x["offered"] or 0) for x in g["exits"])
                if need_side:
                    side = json.loads(gzip.open(side_path(out, agent, arm, deal), "rt").read())
                    assert side["deal"] == deal and side["arm"] == arm and len(side["snapshots"]) == len(g["exits"])
                    g["snaps"] = [{"step": int(s["step"]), "board": snap_board(s["d"]),
                                   "ante": int(s["d"]["round_resets"]["ante"]),
                                   "slots": int(s["d"]["game"].get("joker_slots", 5))} for s in side["snapshots"]]
                    g["labels"] = [{kk: lab.get(kk) for kk in ("step", "k_step", "kind", "row", "pair_valid", "copier_key",
                                                               "copier_sid", "sold_key", "sold_sid", "direct")}
                                   | {"n_legal": len(lab["mask_true"]), "n_alt_sales": len(lab["alt_sales"])}
                                   for lab in side["labels"]]
                games.append(g)
        with gzip.open(Path(a.cache) / f"{name}.json.gz", "wt") as f:
            json.dump(games, f)
        print(name, len(games), "games", sum(1 for g in games if "snaps" in g), "side files read", flush=True)
        del data


if __name__ == "__main__":
    main()
