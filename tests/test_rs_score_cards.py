"""Stage 2 step 5 on jackdaw 0.2.3 (py-rust023): the card adapter, the names, the shared hand helpers
(`structural_combos`, `draw_gaps`, `keep_sets`) and the copied Balatro PRNG, against 42404f6.

Data (42404f6 side, never panel seeds): the Stage 2 test data (JRU_S2DATA, default /tmp/jru/stage2_testdata; 2.1
golden walks, 2.2 discard walks) and this build's export (JRU_S54DATA, default /tmp/jru/stage2_54;
notes/decisions/rust_port/stage2/build/export54_py.py: names54.json, ranks54.jsonl.gz, fixtures54.jsonl.gz)."""
from __future__ import annotations

import ast
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402
import hand_combos as hc  # noqa: E402
import rust_rng as rr  # noqa: E402
import rust_view as rv  # noqa: E402
from jackdaw.core import Game, GameBuilder  # noqa: E402
from jackdaw.engine.actions import PlayHand, UseConsumable  # noqa: E402

S2 = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata"))
S54 = Path(os.environ.get("JRU_S54DATA", "/tmp/jru/stage2_54"))
need_s2 = pytest.mark.skipif(not (S2 / "golden" / "honest").is_dir(), reason=f"Stage 2 data missing in {S2} (notes_12.md)")
need_s54 = pytest.mark.skipif(not (S54 / "names54.json").exists(), reason=f"step 5/4 data missing in {S54} (notes_54.md)")


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def golden(mode):
    for p in sorted((S2 / "golden" / mode).glob("s*.jsonl.gz")):
        yield from lines(p)


def load(snap) -> Game:
    return Game.from_dict(canon.from_json_compatible(snap))


PLAYING_AREAS = ("hand", "deck", "discard")


# ------------------------------------------------------------------------------------------------- the card adapter
@need_s2
def test_adapter_equals_42404f6_base_on_every_21_card():
    """rank_id, suit and nominal per card, from the Rust game's views (derived from the rank) and from the snapshot
    dict (read from `base`), equal 42404f6's `base.id / base.suit / base.nominal` (the converter copies 42404f6's
    base verbatim) on every playing card of every 2.1 state; Stone and Wild cards included."""
    n = stone = wild = 0
    for mode in ("legacy", "honest"):
        for r in golden(mode):
            g = load(r["snap"])
            views = {"hand": g.hand, "deck": g.deck, "discard": g.discard_pile}
            for area in PLAYING_AREAS:
                dicts = r["snap"]["areas"][area]
                assert [c.sort_id for c in views[area]] == [d["sort_id"] for d in dicts]
                for v, d in zip(views[area], dicts):
                    want = (d["base"]["id"], d["base"]["suit"], d["base"]["nominal"])
                    for card in (rv.adapt(v), rv.adapt(d)):
                        assert (rv.rank_id(card), card.base.suit, card.base.nominal) == want, (r["seed"], r["step"], d)
                    n += 1
                    stone += d["center"] == "m_stone"
                    wild += d["center"] == "m_wild"
    assert n > 100_000 and stone > 0 and wild > 0, (n, stone, wild)


@need_s54
def test_adapter_after_strength_and_death_transferred_and_native():
    """Strength and Death used on 42404f6 (ranks54): the adapter on the transferred after-state equals 42404f6's base
    per hand card; and the same Tarot used natively on Rust from the transferred before-state gives the same cards
    (front, center), in the same hand order, and the same adapter values (Rust's own rank change)."""
    recs = list(lines(S54 / "ranks54.jsonl.gz"))
    assert {r["id"] for r in recs} >= {"rk_strength_king_ace", "rk_strength_ten", "rk_death", "rk_death_to_stone"}
    changed = 0
    for r in recs:
        want = [(b["id"], b["suit"], b["nominal"], b["front"], b["center"]) for b in r["base_after"]]
        after = load(r["snap"])
        got = [(rv.rank_id(c), c.base.suit, c.base.nominal, c.card_key, c.center_key) for c in map(rv.adapt, after.hand)]
        assert got == want, r["id"]
        native = load(r["pre"])
        k, targets = r["use"]
        native.step(UseConsumable(card_index=k, target_indices=tuple(targets)))
        got_native = [(rv.rank_id(c), c.base.suit, c.base.nominal, c.card_key, c.center_key) for c in map(rv.adapt, native.hand)]
        assert got_native == want, r["id"]                            # same cards, same hand order
        before = {b["sort_id"]: b for b in r["base_before"]}
        changed += sum(before[b["sort_id"]]["id"] != b["id"] for b in r["base_after"])
    assert changed >= 6, changed      # K->A, A->2, 10->J, two Death copies, ... (ranks really changed)


def test_adapter_derives_rank_values():
    """The derived table: 2..10 -> id = nominal = rank; Jack/Queen/King 11/12/13 with nominal 10; Ace 14 / 11."""
    assert [rv.RANK_ID[r] for r in ("2", "10", "Jack", "Queen", "King", "Ace")] == [2, 10, 11, 12, 13, 14]
    assert [rv.RANK_NOMINAL[r] for r in ("2", "10", "Jack", "Queen", "King", "Ace")] == [2, 10, 10, 10, 10, 11]
    g = GameBuilder(seed="755101").select_blind().build()
    for v in g.hand:
        a = rv.adapt(v)
        assert a.base.id == rv.RANK_ID[v.rank] and a.base.suit == v.suit and a.sort_id == v.sort_id
        assert a.facing == ("back" if v.face_down else "front") and a.center_key == v.key


# ------------------------------------------------------------------------------------------------- names
@need_s54
def test_names_equal_42404f6_ability_names_for_every_center():
    """center_name(key) (Rust's centers.json) equals the `ability["name"]` 42404f6's Card.set_ability writes, for every
    center in 42404f6's data; blind names (Rust's blinds.json) equal 42404f6's Blind.create(key).name."""
    ref = json.load(open(S54 / "names54.json"))
    errors = {k: v["error"] for k, v in ref["centers"].items() if "error" in v}
    assert not errors, errors
    diff = {k: (v["name"], rv.center_name(k)) for k, v in ref["centers"].items() if rv.center_name(k) != v["name"]}
    assert not diff, diff
    assert len(ref["centers"]) > 290
    bdiff = {k: (v, rv.blind_name(k)) for k, v in ref["blinds"].items() if rv.blind_name(k) != v}
    assert not bdiff, bdiff
    assert rv.blind_name("bl_hook") == "The Hook" and rv.blind_name("bl_tooth") == "The Tooth"
    assert rv.center_name("m_lucky") == "Lucky Card" and rv.center_name("c_base") == "Default Base"


def test_adapted_card_ability_carries_the_name():
    g = GameBuilder(seed="755102").joker("j_misprint").select_blind().build()
    assert rv.adapt(g.jokers[0]).ability["name"] == "Misprint"
    assert rv.adapt(g.hand[0]).ability["name"] in ("Default Base", "Lucky Card", "Stone Card", "Wild Card", "Glass Card",
                                                  "Bonus", "Mult", "Steel Card", "Gold Card")


# ------------------------------------------------------------------------------------------------- shared helpers
def _body(src: str, name: str) -> str:
    """A top-level function's source text from its def line to its end."""
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    lines_ = src.splitlines(keepends=True)
    return "".join(lines_[fn.lineno - 1:fn.end_lineno])


@pytest.mark.parametrize("name, home", [("structural_combos", "hand_features.py"), ("draw_gaps", "hand_features.py"),
                                        ("keep_sets", "baselines.py")])
def test_helper_bodies_byte_identical_to_42404f6(name, home):
    """The ported helpers' source, def line to end, is byte-identical to the 42404f6 versions in the frozen checkout
    (this worktree's hand_features.py is itself ported in step 6, so it is not the reference); only the card they read
    is the adapter. The frozen checkout is a required evidence dependency: absent, the test fails rather than skips."""
    frozen_ck = Path.home() / ".t3/worktrees/balatro_rl/pre-rust-port/scripts" / home
    assert frozen_ck.exists(), f"frozen 42404f6 checkout missing: {frozen_ck}"
    ported = (ROOT / "scripts" / "hand_combos.py").read_text()
    assert _body(ported, name) == _body(frozen_ck.read_text(), name)
    assert hc.MAX_DISCARD == 5


@need_s2
def test_structural_combos_and_draw_gaps_on_every_21_state():
    """structural_combos over the adapted Rust hand gives 42404f6's combo list in the same order (legacy: the whole
    hand; honest: the face-up view, `view_combo`); draw_gaps gives hand_summary[26:28] (x 1/5, float32)."""
    n = 0
    for mode in ("legacy", "honest"):
        for r in golden(mode):
            a = r["answers"]
            if not a:
                continue
            g = load(r["snap"])
            hand = [rv.adapt(c) for c in g.hand]
            if mode == "honest":
                hand = [hand[i] for i in a["visible"]]
                want = [c["view_combo"] for c in a["combos"]]
            else:
                want = [c["combo"] for c in a["combos"]]
            assert [list(c) for c in hc.structural_combos(hand)] == want, (mode, r["seed"], r["step"])
            gaps = np.float32(np.array(hc.draw_gaps(hand), dtype=np.float32) / 5)
            assert np.array(r["obs"]["hand_summary"][26:28], dtype=np.float32).tobytes() == gaps.tobytes()
            n += 1
    assert n > 2000, n


@need_s2
def test_keep_sets_and_drawn_hand_combos_on_every_22_state():
    """On every 2.2 discard-menu state: keep_sets(hand, best) equals the logged list; each drawn hand rebuilt from the
    Rust game (kept cards + deck[j] for the logged draw, deck in snapshot order) has 42404f6's fronts and centers, and
    structural_combos over it gives the logged combos in order."""
    states = draws = 0
    for p in sorted((S2 / "discard").glob("a*_s*.jsonl.gz")):
        for r in lines(p):
            log = r["menu_log"]
            ks = [e for e in log if e[0] == "keep_sets"]
            if not ks:
                continue
            g = load(r["snap"])
            hand = [rv.adapt(c) for c in g.hand]
            deck = [rv.adapt(c) for c in g.deck]
            keeps, best = ks[0][1], tuple(ks[0][2])
            assert [list(k) for k in hc.keep_sets(hand, best)] == keeps, (p.name, r["step"])
            # walk the log: per keep-set with a Discard slot, 6 draws, each followed by its hand and combos
            slots = {tuple(fa[2]) for fa in r["table"][:r["actions"]] if fa[0] == 1 and fa[2] is not None}
            i = log.index(ks[0]) + 1
            n = len(hand)
            for keep in keeps:
                disc = tuple(j for j in range(n) if j not in keep)
                if not disc or disc not in slots:
                    continue
                for _ in range(6):
                    assert log[i][0] == "choice", log[i]
                    idx = log[i][1]
                    assert log[i + 1][0] == "best_low_hand"
                    drawn = [hand[j] for j in keep] + [deck[j] for j in idx]
                    assert [[c.card_key, c.center_key] for c in drawn] == log[i + 1][1]
                    combos = []
                    k = i + 2
                    while log[k][0] == "combo_low":
                        combos.append(log[k][1])
                        k += 1
                    assert log[k][0] == "best_low"
                    assert [list(c) for c in hc.structural_combos(drawn)] == combos
                    draws += 1
                    i = k + 1
            assert i == len(log), (p.name, r["step"], log[i:i + 2])
            states += 1
    assert states > 100 and draws > 1000, (states, draws)


# ------------------------------------------------------------------------------------------------- the copied PRNG
def _lucky_board(seed, normal):
    b = GameBuilder(seed=seed).select_blind()
    g = b.build()
    d = g.to_dict()
    for c in d["areas"]["hand"]:
        c["center"] = "m_lucky"
        c["ability"].update({"mult": 20, "p_dollars": 20})
        c["seal"] = None
    d["game"]["probabilities_normal"] = normal
    d["blind"]["chips"] = 1e9
    return Game.from_dict(d)


def test_copied_prng_reproduces_rust_lucky_rolls():
    """rust_rng (copied from 42404f6 rng.py): a stream absent from the snapshot starts at pseudohash(key + seed), every
    roll advances it by Balatro's pseudoseed step, and the money paid by Lucky cards (20 per roll below normal/15)
    equals what the copied rolls predict, on 20 Rust games at normal 8; the post-play stream state is the predicted
    one after exactly as many advances as the predicted rolls."""
    fired_total = 0
    for k in range(20):
        g = _lucky_board(f"7551{k:02d}", 8)
        pre = g.to_dict()
        assert "lucky_money" not in pre["rng"]["streams"]
        hashed, seed = pre["rng"]["hashed_seed"], pre["rng"]["seed"]
        trial = g.clone()
        trial.step(PlayHand(card_indices=(0, 1, 2, 3, 4)))
        post = trial.to_dict()["rng"]["streams"]
        start = rr.stream_start("lucky_money", None, seed)
        n = rr.count_advances(start, post["lucky_money"], cap=50)
        assert n is not None and 1 <= n <= 5 * 4, n
        rolls = list(rr.rolls(start, hashed, n))
        fired = sum(x < 8 / 15 for x in rolls)
        assert trial.last_score.dollars == 20 * fired, (k, rolls, trial.last_score)
        fired_total += fired
    assert fired_total > 10


def test_count_advances_fails_closed():
    s = rr.stream_start("lucky_money", None, "755120")
    t = s
    for _ in range(7):
        t = rr.advance(t)
    assert rr.count_advances(s, t, cap=7) == 7
    assert rr.count_advances(s, t, cap=6) is None
    assert rr.count_advances(s, s, cap=3) == 0
