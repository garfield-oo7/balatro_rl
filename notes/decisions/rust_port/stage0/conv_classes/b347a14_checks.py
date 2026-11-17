"""PROTOTYPE: the three b347a14 oracle changes against 42404f6 states (1 core, writes nothing).
  ~/.cache/jdvenvs/py-rust023/bin/python -I b347a14_checks.py    # hashed_seed, sort_id bounds, chips import
  ~/.cache/jdvenvs/py-42404f6/bin/python -I b347a14_checks.py    # 42404f6 pseudohash on the same strings
Walk tapes: /tmp/jru/wb/w<seed>.jsonl (non-panel seeds 700101-700143)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = range(700101, 700144)
STRINGS = ["700101", "TRAIN3x2_17", "cashout1", "Tag2", "café", "日本"]   # last two: non-ASCII

try:
    import jackdaw.core as _  # noqa: F401
    RUST = True
except ImportError:
    RUST = False

if not RUST:
    from jackdaw.engine.rng import pseudohash
    for s in STRINGS:
        print(f"[py 42404f6] pseudohash({s!r}) = {pseudohash(s)!r}")
    sys.exit()

sys.path.insert(0, os.path.join(HERE, "..", "upstream_0ca1802"))
import canon
from jackdaw.core import Game, GameBuilder

# 1. hashed_seed: converted state (42404f6's value) vs a fresh Rust run from the same seed string.
bad = 0; max_sid = 0; max_next = 0
for seed in SEEDS:
    rows = [json.loads(l) for l in open(f"/tmp/jru/wb/w{seed}.jsonl")]
    conv = rows[0]["snap"]["rng"]["hashed_seed"]
    rs = GameBuilder(seed=str(seed)).build().to_dict()["rng"]["hashed_seed"]
    if conv != rs: bad += 1; print("hashed_seed differs", seed, conv, rs)
    for r in rows:
        s = r["snap"]
        ids = [c["sort_id"] for a in s["areas"].values() for c in a]
        max_sid = max(max_sid, max(ids)); max_next = max(max_next, s["sim"]["next_sort_id"])
print(f"[rust 0.2.3] hashed_seed equal on {len(SEEDS) - bad}/{len(SEEDS)} walk seeds")
print(f"[rust 0.2.3] largest sort_id in the walks {max_sid}, largest next_sort_id {max_next} (import limit 2^24 = {1 << 24})")

# Rust's hash of the probe strings, through a run seed (hashed_seed = pseudohash(seed)).
for s in STRINGS:
    try:
        print(f"[rust 0.2.3] pseudohash({s!r}) = {GameBuilder(seed=s).build().to_dict()['rng']['hashed_seed']!r}")
    except Exception as e:
        print(f"[rust 0.2.3] seed {s!r} refused: {str(e)[:100]}")

# 2. sort_id: renumber the sort_ids of converted states (shift by a large offset, or replace them by their
#    ranks, which changes their gaps); Rust must play the same game (only their order is read) until the
#    import bound refuses the ids. Same seeded random legal policy on each copy, 300 steps, digests compared
#    with sort_ids replaced by ranks.
import random
def renum(snap, f):
    d = json.loads(json.dumps(snap))
    cards = [c for a in d["areas"].values() for c in a] + list(d["sim"]["pending_deck_bottom"])
    m = {x: f(x, i) for i, x in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards: c["sort_id"] = m[c["sort_id"]]
    if d.get("pack"): d["pack"]["dealt"] = [m[x] for x in d["pack"]["dealt"]]
    d["sim"]["next_sort_id"] = max(m.values()) + 1
    return d
def ranked(d):
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    return renum(d, lambda x, i: i)
def play(snap, n=300):
    g = Game.from_dict(canon.from_json_compatible(snap)); rnd = random.Random(7); out = []
    for _ in range(n):
        la = g.legal_actions()
        if not la: break
        a = rnd.choice(la)
        if type(a).__name__ in ("PlayHand", "Discard") and not a.card_indices:
            n = len(g.to_dict()["areas"]["hand"])
            a = type(a)(card_indices=tuple(sorted(rnd.sample(range(n), rnd.randint(1, min(5, n))))))
        try:
            g.step(a)
        except Exception:
            continue                      # an illegal fill (forced card etc.): same in every copy
        out.append(ranked(g.to_dict()))
    return out
for seed, t in ((700103, 0), (700105, 20), (700113, 6)):
    snap = json.loads(open(f"/tmp/jru/wb/w{seed}.jsonl").readlines()[t])["snap"]
    base = play(snap)
    for name, f in (("+10^6", lambda x, i: x + 10**6), ("+2^24-200", lambda x, i: x + (1 << 24) - 200),
                    ("ranks", lambda x, i: i), ("ranks*997", lambda x, i: i * 997), ("+2^24", lambda x, i: x + (1 << 24))):
        try:
            print(f"[rust 0.2.3] seed {seed} t={t} sort_ids {name}: {len(base)} random legal steps play the same: {play(renum(snap, f)) == base}")
        except Exception as e:
            print(f"[rust 0.2.3] seed {seed} t={t} sort_ids {name}: refused: {str(e)[:110]}")

# 3. chips: 42404f6 keeps an exact int up to the largest double; Rust holds a double.
snap = json.loads(open("/tmp/jru/wb/w700103.jsonl").readlines()[1])["snap"]   # a selecting_hand state
for v in (2**53 + 1, 10**20 + 1, {"$f": "inf"}):
    snap["game"]["chips"] = v
    try:
        got = Game.from_dict(canon.from_json_compatible(snap)).to_dict()["game"]["chips"]
        print(f"[rust 0.2.3] chips {v} imports as {got!r}")
    except Exception as e:
        print(f"[rust 0.2.3] chips {v} refused: {str(e)[:100]}")
