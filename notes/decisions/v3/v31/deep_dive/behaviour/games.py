"""Load a v3_eval results.json into one record per game, for the v3.1 vs A2 behaviour deep dive.

Plain python3, read-only. Each game is a dict:
    recipe, copy ("s1".."s3"), seed, won, bosses (antes whose Boss was beaten), top_boss (0 if none),
    blinds (played blinds, by blind_no), death (the lost blind or None), skips (mech stream: ante, slot, tag),
    visits (row visits: one per shop, with ante, dollars_in), interest (per shop, parsed from the row),
    events (shop and pack events, each with ante), hand_events (selling or using during hand play),
    hands (one per hand played), mech (the MechanicsWrapper row), end (game_end row).
"""
import json
from collections import defaultdict
from pathlib import Path

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
FINALS = {"v3.1": JOBS / "v31/run/eval/v3_1_30M_dev", "A2": JOBS / "v3a2/run/eval/v3_0_short_30M_dev"}
CURVES = {"v3.1": (JOBS / "v31/run/eval/curves", "v3_1_"), "A2": (JOBS / "v3a2/run/eval/curves", "v3_0_short_")}
STEPS = ("5013504", "10027008", "15040512", "20004864", "25018368", "final")
RARITY = {k: v for k, v in json.loads((Path(__file__).parent / "joker_rarity.json").read_text())["rarity"].items()}
RARITY_NAME = {1: "common", 2: "uncommon", 3: "rare", 4: "legendary"}


def copy_of(agent: str) -> str:
    return agent.rsplit("_", 1)[1]          # v3_1_s2 -> s2, v3_0_short_s3 -> s3


def load(folder: Path, recipe: str) -> list[dict]:
    data = json.loads((Path(folder) / "results.json").read_text())
    out = []
    for res in data["results"]:
        k = copy_of(res["agent"])
        by = defaultdict(lambda: defaultdict(list))
        for stream in ("blinds", "events", "hand_events", "hands"):
            for x in res[stream]:
                by[x["seed"]][stream].append(x)
        mech = {m["seed"]: m for m in res["mech"]}
        end = {g["seed"]: g for g in res["game_end"]}
        for row in res["rows"]:
            s = row["seed"]
            blinds = sorted(by[s]["blinds"], key=lambda b: b["blind_no"])
            bosses = {int(b["ante"]) for b in blinds if b["outcome"] == "beaten" and b["slot"] == "Boss"}
            lost = [b for b in blinds if b["outcome"] == "lost"]
            out.append({
                "recipe": recipe, "copy": k, "seed": s, "won": int(row["won"]), "row": row,
                "bosses": bosses, "top_boss": max(bosses, default=0),
                "blinds": blinds, "death": lost[-1] if lost else None,
                "skips": mech[s]["skips"], "mech": mech[s], "end": end[s],
                "visits": row["visits"], "interest": [int(x) for x in str(row.get("interest", "")).split()],
                "events": by[s]["events"], "hand_events": by[s]["hand_events"], "hands": by[s]["hands"],
            })
    return out


def board(b: dict, field: str = "entry_board") -> list[dict]:
    return json.loads(b.get(field) or "[]")
