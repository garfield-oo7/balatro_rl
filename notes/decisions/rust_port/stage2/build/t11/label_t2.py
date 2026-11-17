"""Stage 2 step 11: label the T events of t11_rs.py with Stage 1's labeller (stage1/build/label_events.py, imported
unchanged) plus four Stage 2 rules for what Stage 1's tapes never reached. Each rule names its class and evidence:
  * couponed_owned_unread: t11_rs.py's unread class (Rust v0.2.3 card.rs:871 and Lua card.lua:383 read `couponed`
    only in a shop area; 42404f6 pops it at a Gift Card / Egg set_cost, py:engine/game.py:2025, 2042);
  * G182_todo_payout_42404f6: the mirror of Stage 1's G182 payout rule. The To Do List hands differ (G182) and the
    played hand is 42404f6's To Do hand, so 42404f6 pays $4 and Rust does not (paths `$.game.dollars` py - rs = 4 and
    `$.sim.last_score.dollars` 4 != 0);
  * G26_edition_reprice: a joker's costs move after Ectoplasm, Wheel of Fortune, Hex or Aura is picked or used
    (Rust set_edition -> set_cost, card.rs; 42404f6 sets the bare edition; notes_9_10.md G26 row);
  * G27_ecto_minus: `$.game.ecto_minus` after an Ectoplasm (Rust consumables/run.rs:183-185 grows it, as Lua
    card.lua:1494-1497; 42404f6 keeps 1; notes_9_10.md G27 row).
Anything else left UNEXPLAINED by Stage 1's rules stays UNEXPLAINED.
Usage: python3 label_t2.py OUT_PREFIX RUN_JSON TAPE_DIR"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "stage1" / "build"))
import label_events as LE  # noqa: E402

EDITIONERS = {"c_ectoplasm", "c_wheel_of_fortune", "c_hex", "c_aura"}
COST = {"$.areas.jokers[*].costs.cost", "$.areas.jokers[*].costs.extra_cost", "$.areas.jokers[*].costs.sell_cost"}


def fix(lab: str, ev: dict, ctx: dict) -> str:
    parts = lab.split("+")
    out = []
    paths = ev["paths"]
    act = (ctx.get("action") or [None])[0]
    dol = paths.get("$.game.dollars", ["0 != 0"])[0].split(" != ")
    todo = paths.get("$.areas.jokers[*].ability.to_do_poker_hand", [])
    py_todo = todo[0].split(": ", 1)[-1].split(" != ")[0].strip('"') if todo else None
    used = ctx.get("picked") or ctx.get("used")
    for p in parts:
        k = p.removeprefix("UNEXPLAINED:")
        if p.startswith("UNEXPLAINED:"):
            if k == "couponed_owned_unread":
                p = k
            elif k in ("$.game.dollars", "$.sim.last_score.dollars") and "G182_todo_hand" in ev["sig"] \
                    and act == "PlayHand" and ctx.get("played") == py_todo and int(dol[0]) - int(dol[1]) == 4:
                p = "G182_todo_payout_42404f6"
            elif k in COST and used in EDITIONERS:
                p = "G26_edition_reprice"
            elif k == "$.game.ecto_minus" and used == "c_ectoplasm":
                p = "G27_ecto_minus"
        out.append(p)
    return "+".join(dict.fromkeys(out))


def main():
    prefix, run_json, tape_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    rows = []
    for r in json.load(open(run_json))["runs"]:
        if not r["events"]:
            continue
        walk = LE.walk_of(tape_dir, r["tape"])
        prior = False
        todo_before = None
        for ev in r["events"]:
            ctx = LE.context(walk.get(ev["t"] - 1))
            ctx["played"] = LE.played_hand(walk.get(ev["t"] - 1), walk.get(ev["t"]))
            ctx["todo_before"] = todo_before
            for k, v in ev["paths"].items():
                if k.endswith("to_do_poker_hand") and v:
                    todo_before = v[0].split(" != ")[-1].strip('"')
            lab = fix(LE.label(ev, ctx, prior and ev["kind"] == "first"), ev, ctx)
            rows.append({"tape": r["tape"], **{k: ev[k] for k in ("t", "kind", "phase", "ante", "sig", "gated")},
                         "label": lab, "ctx": {k: v for k, v in ctx.items() if k != "jokers"}, "paths": ev["paths"]})
    json.dump(rows, open(prefix + ".json", "w"), indent=1)
    with open(prefix + ".md", "w") as f:
        f.write("| tape | t | kind | phase | ante | label | context (42404f6 before the action) | paths (42404f6 != Rust) |\n")
        f.write("|---|---:|---|---|---:|---|---|---|\n")
        for x in rows:
            c = x["ctx"]
            cs = " ".join(str(v) for v in (c.get("action"), c.get("blind"), c.get("pack"), c.get("picked") or c.get("used")
                                           or c.get("sold")) if v)
            ps = "; ".join(f"`{k}` {v[:2]}" for k, v in list(x["paths"].items())[:3])
            f.write(f"| {x['tape'][3:]} | {x['t']} | {x['kind']} | {x['phase']} | {x['ante']} | {x['label']} | {cs} | "
                    f"{ps[:300]} |\n")
    bad = [x for x in rows if "UNEXPLAINED" in x["label"]]
    by = {}
    for x in rows:
        for p in x["label"].split("+"):
            by[p] = by.get(p, 0) + 1
    print(json.dumps({"events": len(rows), "unexplained": len(bad), "labels": dict(sorted(by.items()))}))
    for x in bad:
        print("  ", x["tape"], x["t"], x["label"], x["ctx"], json.dumps(x["paths"])[:400])


if __name__ == "__main__":
    main()
