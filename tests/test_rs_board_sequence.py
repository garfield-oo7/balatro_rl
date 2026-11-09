"""Stage 3 step 5 on jackdaw 0.2.3 (py-rust023): shop C stage 2's `BoardSequence` (`rust_score.BoardSequence`,
`rust_scripted_shop.Valuation._sequences`) against 42404f6's recorded sequences.

42404f6's answers come from the records (no 42404f6 import):
- 2.1 (`stage3_visits/<C2|C2s|D2|E2>`): every play's score fields, dollars earned, removed jokers, the dollars and hand
  size after it; every round end's payout, the sequence's dollars, the state and the jokers exported; per board the
  mean and dollars per sample.
- the deep rerun (`stage3_seqdeep/<arm>`, regen/seq_deep_py.py; the same games): the same, plus for the first K_DEEP
  samples of every board the winner, the SEQ streams, the changed cards, the jokers and levels after every play, and the
  streams, consumables and pool flags after every round end. When present it replaces 2.1 for the same file.
- the 2.4 fixtures (`stage3_fixtures/seqfix`, regen/seq_fixtures_py.py; O6, O8, O9): every sample deep.

Per sample: every play, then every round end, then the mean and dollars. A sample that differs anywhere is replayed
with the named classes switched off on that sample's own boards (stage3.md decision 6): `dollar_buffer` (Bull /
Bootstraps; every preview and the reported total on a board with the in-hand dollar sources off, the real step
unchanged) and G21 (Seeing Double read with 42404f6's suits). Equal everywhere then: the class; else unexplained.

JRU_S3_SEQ_EVERY=n (default 1): every n-th game file per arm; JRU_S3_SEQ_BOARDS=m: at most m boards per arm (the gate
default below keeps the gate run within minutes; the full set is the Mac batch, notes_4567.md).
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_records as R  # noqa: E402

import rust_score as rs  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_state as rs3  # noqa: E402

DEEP = R.DATA / "stage3_seqdeep"
SEQFIX = R.FIX / "seqfix"
EVERY = int(os.environ.get("JRU_S3_SEQ_EVERY", "1"))
MAX_BOARDS = int(os.environ.get("JRU_S3_SEQ_BOARDS", "40"))
need_visits = pytest.mark.skipif(not R.have_visits(R.STAGE2_TAGS), reason=f"step 2.1 stage-2 data missing in {R.VISITS}")
need_seqfix = pytest.mark.skipif(not (SEQFIX.is_dir() and any(SEQFIX.glob("s*.jsonl.gz"))),
                                 reason=f"{SEQFIX} missing (regen/seq_fixtures_py.py)")
PER_SAMPLE = R.STAGE2_SEQ = 12          # SEQ_ROUNDS x (SEQ_HANDS plays + 1 round end)
CARD_KEYS = ("center", "front", "base", "ability", "edition", "seal", "stickers", "costs")


def diff(p, r, path=""):
    """Leaf differences between 42404f6's exported dict and Rust's (numbers compared as floats)."""
    out = []
    if isinstance(p, dict) and isinstance(r, dict):
        for k in sorted(set(p) | set(r), key=str):
            if k not in r:
                out.append(f"{path}.{k}: py={p[k]!r} rs=<missing>")
            elif k not in p:
                out.append(f"{path}.{k}: py=<missing> rs={r[k]!r}")
            else:
                out += diff(p[k], r[k], f"{path}.{k}")
    elif isinstance(p, list) and isinstance(r, list) and len(p) == len(r):
        for i, (x, y) in enumerate(zip(p, r)):
            out += diff(x, y, f"{path}[{i}]")
    elif p != r and not (isinstance(p, (int, float)) and isinstance(r, (int, float)) and not isinstance(p, bool)
                         and float(p) == float(r)):
        out.append(f"{path}: py={p!r} rs={r!r}")
    return out


def card_diff(p, r):
    return [d for k in CARD_KEYS for d in diff(p.get(k), r.get(k), k)]


from rust_shop_view import PER_FRAME_FIELDS  # noqa: E402  (builder B's compat measure, notes_89.md section 5 row 1)

PER_FRAME = {k: next(iter(v.items())) for k, v in PER_FRAME_FIELDS.items()}   # center -> (field, set_ability value)
PER_FRAME_SEEN = Counter()


def jokers_diff(pj, rj):
    """Joker differences. The per-frame values (Stencil and Throwback x_mult, Swashbuckler mult) are written by 42404f6's
    Card:update each frame (card.lua:4176-4248) and by Rust after every event; 42404f6 never writes them outside scoring
    (engine/jokers.py:1110-1125, 1894-1900, 1985-1997), so its object keeps the value Card.set_ability gave them. That
    value on 42404f6's side is the compat measure `rust_shop_view.PER_FRAME_FIELDS` (counted in PER_FRAME_SEEN), not a
    difference: every play's total, chips and mult, which read them, are compared."""
    if [j["sort_id"] for j in pj] != [j["sort_id"] for j in rj]:
        return [f"joker set py={[j['center'] for j in pj]} rs={[j['center'] for j in rj]}"]
    out = []
    for p, r in zip(pj, rj):
        pf = PER_FRAME.get(p["center"])
        for d in card_diff(p, r):
            if pf and d.startswith(f"ability.{pf[0]}:") and float(p["ability"][pf[0]]) == pf[1]:
                PER_FRAME_SEEN[p["center"]] += 1
                continue
            out.append(f"{p['center']}:{d}")
    return out


G35_SEEN = Counter()


def levels_diff(pl, rl):
    """Hand-level differences. G35 (Stage 1 rule fix, stage1.md: a hand becomes `visible` when played; Rust
    scoring.rs, Lua state_events.lua:578; 42404f6 reveals only on a level-up): `visible` False on 42404f6 and True on
    Rust for a hand type played at least once is that class (counted in G35_SEEN), not a difference."""
    out = []
    for d in diff(pl, rl):
        ht = d.split(".")[1] if d.startswith(".") else None
        if ht and d.startswith(f".{ht}.visible: py=False rs=True") and pl[ht]["played"] > 0:
            G35_SEEN[ht] += 1
            continue
        out.append(d)
    return out


def compare_sample(recs: list[dict], log: list[dict], deep: bool) -> list[str]:
    """Every difference between 42404f6's 12 records of a sample and the port's log of it."""
    out = []
    for i, (p, r) in enumerate(zip(recs, log)):
        if p["op"] != r["op"]:
            return [f"#{i} op {p['op']} {r['op']}"]
        if p["op"] == "play":
            for f in ("total", "chips", "mult", "hand_type", "dollars_earned", "state_dollars", "hand_size"):
                if diff(p[f], r[f]):
                    out.append(f"#{i} {f}: py={p[f]} rs={r[f]}")
            if sorted(p["jokers_removed"]) != sorted(r["jokers_removed"]):
                out.append(f"#{i} jokers_removed py={p['jokers_removed']} rs={r['jokers_removed']}")
            if p["hand"] != r["hand"]:
                out.append(f"#{i} hand py={p['hand']} rs={r['hand']}")
            if deep and "winner" in p:
                if p["winner"] != r["winner"]:
                    out.append(f"#{i} winner py={p['winner']} rs={r['winner']}")
                out += [f"#{i} rng {k}: py={v} rs={r['rng_after'].get(k)}" for k, v in p["rng_after"].items()
                        if r["rng_after"].get(k) != v]
                out += [f"#{i} card {pi}: {d}" for pi, pc in p["cards"].items()
                        for d in card_diff(pc, r["cards"][int(pi)])]
                out += [f"#{i} {d}" for d in jokers_diff(p["jokers_after"], r["jokers_after"])]
                if "levels_after" in p:
                    out += [f"#{i} levels{d}" for d in levels_diff(p["levels_after"], r["levels_after"])]
                if p["consumables_after"] != r["consumables_after"]:
                    out.append(f"#{i} consumables py={p['consumables_after']} rs={r['consumables_after']}")
        else:
            if p["paid"] != r["paid"]:
                out.append(f"#{i} paid py={p['paid']} rs={r['paid']}")
            if p["dollars"] != r["dollars"]:
                out.append(f"#{i} dollars py={p['dollars']} rs={r['dollars']}")
            st = {"hand_size": r["hand_size"], "dollars": r["state_dollars"], "probabilities": {"normal": r["normal"]}}
            out += [f"#{i} state{d}" for d in diff(p["state"], st)]
            out += [f"#{i} round {d}" for d in jokers_diff(p["jokers"], r["jokers_after"])]
            if deep and "rng_after" in p:
                out += [f"#{i} round rng {k}: py={v} rs={r['rng_after'].get(k)}" for k, v in p["rng_after"].items()
                        if r["rng_after"].get(k) != v]
                if p["consumables_after"] != r["consumables_after"]:
                    out.append(f"#{i} round consumables py={p['consumables_after']} rs={r['consumables_after']}")
                if diff(p["pool_flags"], r["pool_flags"]):
                    out.append(f"#{i} pool_flags {diff(p['pool_flags'], r['pool_flags'])[:3]}")
    return out


def _routes(centers):
    out = []
    if centers & {"j_bull", "j_bootstraps"}:
        out.append("dollar_buffer")
    if {"j_seeing_double", "j_smeared"} <= centers:
        out.append("g21")
    if "j_satellite" in centers:
        out.append("g17")
    if "j_8_ball" in centers:
        out.append("g22")
    if centers & {"j_cavendish", "j_gros_michel"}:
        out.append("g23")
    if "j_todo_list" in centers:
        out.append("g182")
    return tuple(out)


def check_board(val, b, hands, seq_recs, deep: bool, n: Counter, bad: list, where, control: str = "") -> None:
    """One recorded stage-2 board: every sample compared; a differing sample replayed with its classes switched off."""
    jokers = [rs3.card(d) for d in b["joker_cards"]]
    lv = rs3.HandLevels(hands)
    val.record_seq, val.seq_control = True, control
    before = val.n_boards
    best, dollars = val._eval(jokers, lv, b["hand_size"], b["probs"])
    if val.n_boards != before + 1:
        bad.append((*where, "port cache hit where 42404f6 missed"))
        return
    n["boards"] += 1
    logs = val.last_seqs
    centers = {j["center"] for j in b["joker_cards"]}
    for k in range(len(logs)):
        recs = seq_recs[k * PER_SAMPLE:(k + 1) * PER_SAMPLE]
        d = compare_sample(recs, logs[k], deep)
        if float(best[k]) != b["best"][k]:
            d.append(f"mean py={b['best'][k]} rs={float(best[k])}")
        if float(dollars[k]) != b["dollars"][k]:
            d.append(f"dollars py={b['dollars'][k]} rs={float(dollars[k])}")
        n["samples"] += 1
        n["plays"] += 9
        n["round ends"] += 3
        n["deep samples"] += deep and "winner" in recs[0]
        if not d:
            n["samples equal"] += 1
            continue
        routes = _routes(centers)
        if routes:
            sw = val.fresh_copy()
            sw.record_seq, sw.switched = True, routes
            sw._eval(jokers, lv, b["hand_size"], b["probs"])
            d2 = compare_sample(recs, sw.last_seqs[k], deep)
            m2 = sw._boards[next(iter(sw._boards))]
            if float(m2[0][k]) != b["best"][k] or float(m2[1][k]) != b["dollars"][k]:
                d2.append("mean/dollars")
            if not d2:
                n[f"samples {'+'.join(routes)} (switched off: equal)"] += 1
                continue
            d = d2
        bad.append((*where, k, d[:6]))


def files(tag):
    deep = DEEP / tag
    out = []
    for p in sorted((R.VISITS / tag).glob("s*.jsonl.gz"))[::EVERY]:
        q = deep / p.name
        out.append((q, True) if q.exists() else (p, False))
    return out


def check_arm(tag, max_boards=MAX_BOARDS, control="", seed=None, steps=None) -> tuple[Counter, list]:
    n, bad = Counter(), []
    for path, deep in files(tag):
        if seed is not None and path.name != f"s{seed}.jsonl.gz":
            continue
        g = R.GameRecords(path)
        vals = {}
        for r in g.decisions():
            snap = rs3.ShopSnapshot(r["nsnap"])
            for v in r.get("valuations") or []:
                val = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=v["stage"])
                ok = [[d.tolist() for d in s] for s in val.draws] == v["draws"]
                n["valuation draws equal"] += ok
                n["valuations"] += 1
                if not ok:
                    bad.append((g.name, r["step"], "draws"))
                vals[v["token"]] = val
            for i, b in enumerate(r.get("boards") or []):
                if steps is not None and r["step"] not in steps:
                    continue
                if max_boards and n["boards"] >= max_boards:
                    return n, bad
                val = vals[b["token"]]
                val.snap = snap
                hands, why = R.hands_for_levels(r["nsnap"]["hands"], b["levels"], rs3.level_up)
                if hands is None:
                    bad.append((g.name, r["step"], "levels", why))
                    continue
                seq = r["seq"][i * len(b["best"]) * PER_SAMPLE:(i + 1) * len(b["best"]) * PER_SAMPLE]
                check_board(val, b, hands, seq, deep, n, bad, (g.name, r["step"], i), control)
    return n, bad


@need_visits
@pytest.mark.parametrize("tag", R.STAGE2_TAGS)
def test_recorded_stage2_sequences(tag):
    n, bad = check_arm(tag)
    print(tag, dict(n))
    for e in bad[:10]:
        print("  UNEXPLAINED", e)
    assert n["boards"] > 0 and n["valuations"] == n["valuation draws equal"]
    assert not bad, f"{len(bad)} unexplained, e.g. {bad[:2]}"


# ---------------------------------------------------------------------------------------------- the 2.4 fixtures
def fixture_records():
    for p in sorted(SEQFIX.glob("s*.jsonl.gz")):
        for r in R.lines(p):
            if r["kind"] == "fixture":
                r["nsnap"] = R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])
                r["_file"] = p.name
                yield r


def check_fixtures(control="", names=None) -> tuple[Counter, list, Counter]:
    n, bad, undone = Counter(), [], Counter()
    for r in fixture_records():
        if names and r["name"] not in names:
            continue
        snap = rs3.ShopSnapshot(r["nsnap"])
        v = r["valuations"][0]
        val = rss.Valuation(snap, seed=v["seed"], n_hands=v["n_hands"], stage=2)
        b = r["boards"][0]
        hands = R.canon.from_json_compatible(r["board_levels"])
        m = Counter()
        check_board(val, b, hands, r["seq"], True, m, bad, (r["_file"], r["variant"], r["name"]), control)
        n.update(m)
        n[f"fixture {r['name']}"] += m["samples equal"] + sum(v for k, v in m.items() if "switched off" in k)
    return n, bad, undone


@need_seqfix
def test_board_sequence_fixtures():
    """O6, O8, O9 and the plan's step 5 list, every sample deep (winner, streams, cards, jokers, levels, payouts)."""
    n, bad, _ = check_fixtures()
    print(dict(n))
    for e in bad[:10]:
        print("  UNEXPLAINED", e)
    assert n["boards"] >= 15
    assert not bad


SEQ_CONTROLS = {                       # control -> the fixture boards whose route it removes
    "no_sixth_route": ("sixth_glass",),
    "no_glass_restore": ("sixth_glass",),
    "no_card_reset": ("pareidolia_midas", "dna"),
    "no_loyalty_reset": ("loyalty_early",),
    "live_cashout": ("delayed_grat", "interest_cap_moon"),
    "no_shatterproof": ("glass_hiker",),
    "no_gold": ("bull_rich",),
}


@need_seqfix
@pytest.mark.parametrize("control", sorted(SEQ_CONTROLS))
def test_board_sequence_controls_fail(control):
    """Each route switched off fails on the fixtures it serves (rust_score.SEQ_CONTROLS)."""
    n, bad, _ = check_fixtures(control, SEQ_CONTROLS[control])
    assert n["boards"] > 0
    assert bad, f"control {control} passed: the check cannot see it"


@need_visits
def test_three_hand_round_with_to_do_list():
    """C2/s790619 step 60 (Troubadour: 3 hands per round = the sequence's 3 plays; To Do List held). The last play's
    checkpoint holds one hand more (a game-over checkpoint runs the end-of-round re-roll), and the round-end pick is
    G182 (admitted rule fix: Rust's `pairs` order vs 42404f6's `_ORBITAL_HANDS`): every sample differs plain and is
    equal with the g182 route. Control `gameover_checkpoint` (the old checkpoint) fails on the deep samples."""
    n, bad = check_arm("C2", max_boards=0, seed=790619, steps={60})
    assert n["boards"] == 1 and n["samples g182 (switched off: equal)"] == n["samples"] == 32 and not bad, (n, bad)
    n, bad = check_arm("C2", max_boards=0, seed=790619, steps={60}, control="gameover_checkpoint")
    assert bad and all("to_do" in " ".join(e[-1]) for e in bad), bad
