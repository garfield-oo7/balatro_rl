"""The readout of the copier-facts test (prereg.md): python3 readout.py JOB_DIR. Needs no project code.

Each copy against its own low-rate-tail run: the same 200M parent, the same 50M more steps, the same 1,000 deals.
`python3 readout.py --dry-run` reads the finished tail against its own 200M parents, to check the arithmetic.
"""
import json
import pathlib
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "low_rate_tail"))
from readout import HOME, T5, games  # noqa: E402

COPIERS = {"j_blueprint", "j_brainstorm"}
CENTERS = json.loads((HOME / ".venvs/py-j130-fast/lib/python3.13/site-packages/jackdaw/engine/data/centers.json").read_text())
A = HOME / "archive"
TAIL = {**{k: (A / "v3_low_rate_tail/eval/v3_tail250_s1-3_dev", f"v3_tail250_s{k}") for k in (1, 2, 3)},
        **{k: (A / "v3_low_rate_tail/eval/v3_tail250_s7-9_dev", f"v3_tail250_s{k}") for k in (7, 8, 9)}}


def target(board, i, seen=()):
    """The slot that slot i ends up copying, or None. Debuffs are not in the stored boards, so they are ignored on both sides."""
    if i in seen: return None
    key = board[i]["key"]
    if key == "j_blueprint": return target(board, i + 1, (*seen, i)) if i + 1 < len(board) else None
    if key == "j_brainstorm": return target(board, 0, (*seen, i)) if i else None
    return i


def measure(folder, copy):
    c = dict(games=0, won=0, seen=0, taken=0, held=0, idle=0, sold=0, skips=0, moves=0)
    for name, g in games(folder):
        if name != copy: continue
        c["games"] += 1; c["won"] += g["row"]["won"]
        m = g["mech"][0]
        c["skips"] += m["actions"].get("SkipBlind", 0); c["moves"] += m["move_moves"]
        c["sold"] += sum(e["key"] in COPIERS and e["action"] == "SellJoker" for e in g["events"])
        for o in g["offers"]:
            if o["ante"] > 5 or not 1 <= o["jokers"] < o["joker_slots"]: continue
            for card in o["cards"]:
                if card["key"] in COPIERS and card["affordable"]: c["seen"] += 1; c["taken"] += card["taken"]
        for b in g["blinds"]:
            if not b["boss"]: continue
            board = json.loads(b["entry_board"])
            for i, j in enumerate(board):
                if j["key"] not in COPIERS: continue
                t = target(board, i)
                c["held"] += 1; c["idle"] += t is None or not CENTERS[board[t]["key"]].get("blueprint_compat")
    return c


def interval(v):
    m, half = st.mean(v), T5 * st.stdev(v) / len(v) ** .5
    return tuple(round(x, 9) for x in (m, m - half, m + half))     # a change of exactly 2 points must read as 2, not 1.9999999


def compare(new, old):
    rows = {k: (measure(*new[k]), measure(*old[k])) for k in old}
    assert all(c["games"] == 1000 for pair in rows.values() for c in pair), "every copy plays 1,000 deals"
    pct = {"taken": lambda c: 100 * c["taken"] / c["seen"], "idle": lambda c: 100 * c["idle"] / c["held"], "won": lambda c: c["won"] / 10}
    print("copy | copiers taken: before, now | held copiers copying nothing: before, now | win rate: before, now")
    for k, (n, o) in rows.items():
        print(f"s{k} | {o['taken']}/{o['seen']} {pct['taken'](o):.0f}%, {n['taken']}/{n['seen']} {pct['taken'](n):.0f}% | {o['idle']}/{o['held']} "
              f"{pct['idle'](o):.0f}%, {n['idle']}/{n['held']} {pct['idle'](n):.0f}% | {pct['won'](o):.1f}, {pct['won'](n):.1f}")
    d = {m: interval([f(n) - f(o) for n, o in rows.values()]) for m, f in pct.items()}
    for m, (mean, lo, hi) in d.items(): print(f"{m}: mean change {mean:+.1f} points, 95% t interval {lo:+.1f} to {hi:+.1f}")
    takes, places = d["taken"][0] >= 15 and d["taken"][1] > 0, d["idle"][2] < 0
    print("takes more copiers:", takes, "| fewer held copiers idle:", places, "| win rate guardrail holds:", d["won"][0] > -2)
    print("VERDICT:", "harmful" if d["won"][0] <= -2 else "the facts are used" if takes and places else
          "partly used" if takes or places else "not learned from these copies")
    for m in ("sold", "skips", "moves"):
        print(f"{m} per game, before and now:", *(f"s{k} {o[m] / o['games']:.2f} {n[m] / n['games']:.2f};" for k, (n, o) in rows.items()))


if __name__ == "__main__":
    if sys.argv[1] == "--dry-run":
        parents = {**{k: (A / "v3_low_rate_tail/eval/champion_offers_dev", f"v3_synergy_compact_s{k}") for k in (1, 2, 3)}}
        compare({k: TAIL[k] for k in parents}, parents)
    else:
        e = pathlib.Path(sys.argv[1]) / "eval"
        new = {}
        for k in TAIL:                               # a copy stopped by rule has its own panel, and is in no other
            at = [d for d in (e / f"v3_cf250_{'s1-3' if k < 7 else 's7-9'}_dev", e / f"v3_cf250_s{k}_stopped")
                  if any((d / "ckpt").glob(f"v3_cf250_s{k}_V3*"))]
            assert len(at) == 1, f"s{k} is scored in {len(at)} panels"
            new[k] = (at[0], f"v3_cf250_s{k}")
            if at[0].name.endswith("_stopped"): print(f"s{k}: FAILED COPY, stopped by rule; scored at its newest checkpoint")
        compare(new, TAIL)
