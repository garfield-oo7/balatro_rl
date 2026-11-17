"""Reference outputs for piece C's injected-branch test (tests/c_injected.rs): branches the fx1 fixtures never reach
(The Tooth, Cerulean Bell, a face-down card on a non-deterministic board, the discard view with a hand of sort ids,
the dict route's swap), made by editing the snapshot of a recorded hand-play state and computed by the Python stack
(`honest_view.score_bounds`, `rust_score.Scorer(..., view="discard").low`) on the wheel in the venv (default route:
the API route on the score-API wheel, the dict route for a face-down hand).

Only (file, k, t, variant) and the Python results are stored; the Rust test re-reads the snapshot from the fixture
files and applies the same edits (`VARIANTS` here and `edit` there must match).

Usage (Mac, through the queue): q.sh C <venv>/bin/python gen_c_injected.py <repo>/scripts <fx dir> OUT.json
"""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from jackdaw.core import Game  # noqa: E402

import honest_view  # noqa: E402
import rust_score as rs  # noqa: E402
from hand_combos import structural_combos  # noqa: E402

rs.set_rng_mode("copy")
EVERY = 8
STREAM = {"calls": 0, "by_variant": {}}            # proof that the dict route's stream search ran
_sswrl = rs.stream_state_with_rolls_at_least


def _counted_search(*a, **k):
    STREAM["calls"] += 1
    STREAM["by_variant"][CUR["v"]] = STREAM["by_variant"].get(CUR["v"], 0) + 1
    return _sswrl(*a, **k)


rs.stream_state_with_rolls_at_least = _counted_search
CUR = {"v": None}


def face_down(d):
    h = d["areas"]["hand"]
    h[min(1, len(h) - 1)]["facing"] = "back"


ENHANCE = {"m_lucky": {"mult": 20, "p_dollars": 20}, "m_glass": {"x_mult": 2, "extra": 4}}   # the centers' config


def center(i, key):
    def f(d):
        c = d["areas"]["hand"][i]
        c["center"] = key
        c["ability"].update(ENHANCE[key])
    return f


def blind(key):
    def f(d):
        d["blind"]["key"] = key
        d["blind"]["disabled"] = False
    return f


def bell(d):
    blind("bl_final_bell")(d)
    d["areas"]["hand"][-1]["ability"]["forced_selection"] = True


def joker_misprint(d):
    js = d["areas"]["jokers"]
    if js:
        js[0]["center"] = "j_misprint"
        js[0]["ability"]["extra"] = {"min": 0, "max": 23}


def oops(n):
    """probabilities_normal = n (Oops! All 6s doubles it): at >= 4 a Lucky/Glass odds becomes certain, so the dict
    route's _LowPlan has N >= 4 and runs the stream search (stream_state_with_rolls_at_least) and _check_rolls."""
    def f(d):
        d["game"]["probabilities_normal"] = n
    return f


VARIANTS = {
    "plain": [],
    "tooth": [blind("bl_tooth")],
    "hook": [blind("bl_hook")],
    "bell": [bell],
    "lucky": [center(0, "m_lucky")],
    "glass": [center(0, "m_glass")],
    "fd": [face_down],
    "fd_lucky": [center(0, "m_lucky"), face_down],
    "fd_glass": [center(0, "m_glass"), face_down],
    "fd_tooth": [blind("bl_tooth"), face_down],
    "fd_bell": [bell, face_down],
    "misprint": [joker_misprint],
    "fd_misprint": [joker_misprint, face_down],
    "oops5_lucky": [oops(5), center(0, "m_lucky")],
    "fd_oops5_lucky": [oops(5), center(0, "m_lucky"), face_down],
    "oops4_lucky_glass": [oops(4), center(0, "m_lucky"), center(2, "m_glass")],
    "fd_oops4_lucky_glass": [oops(4), center(0, "m_lucky"), center(2, "m_glass"), face_down],
}


def run(fn):
    try:
        return {"ok": fn()}
    except Exception as e:  # noqa: BLE001 (recorded: the native port must raise too)
        return {"err": [type(e).__name__, str(e)[:300]]}


def bounds_out(g):
    b = honest_view.score_bounds(g, "selecting_hand")
    return None if b is None else [b[0], [[list(c), lo, hi, t] for c, lo, hi, t in b[1]]]


def discard_out(g, ids):
    sc = rs.Scorer(g, hand=ids, view="discard")
    out = []
    for combo in structural_combos(sc.hand):
        s = sc.low(combo)
        out.append([list(combo), int(s.total), str(s.hand_type)])
    return [sc.route, bool(sc.deterministic), out]


cases = []
n_seen = 0
for f in sorted(Path(sys.argv[2]).glob("*.jsonl.gz")):
    for line in gzip.open(f, "rt"):
        r = json.loads(line)
        fx = r.get("fx")
        if not fx or not fx.get("bounds") or not fx["bounds"][1] or "snap" not in fx:
            continue
        n_seen += 1
        if n_seen % EVERY:
            continue
        base = json.loads(fx["snap"])
        if len(base["areas"]["hand"]) < 3 or len(base["areas"]["deck"]) < 2:
            continue
        for name, edits in VARIANTS.items():
            CUR["v"] = name
            d = json.loads(fx["snap"])
            for e in edits:
                e(d)
            try:
                g = Game.from_dict(d)
            except Exception as e:  # noqa: BLE001 (the Rust import must refuse it too)
                cases.append({"file": f.name, "k": r["k"], "t": r["t"], "variant": name, "load_err": repr(e)[:300]})
                continue
            hand_ids = [c["sort_id"] for c in d["areas"]["hand"]]
            deck_ids = [c["sort_id"] for c in d["areas"]["deck"]]
            ids = hand_ids[:3] + deck_ids[-2:]          # kept cards first, then "drawn" ones
            cases.append({"file": f.name, "k": r["k"], "t": r["t"], "variant": name, "ids": ids,
                          "bounds": run(lambda: bounds_out(g)), "discard": run(lambda: discard_out(g, ids))})
json.dump({"generator": "gen_c_injected.py", "every": EVERY, "variants": list(VARIANTS), "stream_search": STREAM,
           "cases": cases}, open(sys.argv[3], "w"), separators=(",", ":"))
print(len(cases), "cases; stream search calls", STREAM)
