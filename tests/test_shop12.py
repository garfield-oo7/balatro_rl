"""shop12 (notes/decisions/rust_port/shop12_plan.md): LH v2 teacher labels (scripts/lh_teacher.py) and the trainer flags.
Synthetic data, except the sink identity test, which plays one label deal twice with shop10v_s1 (skipped where the model
is absent): the recording hook must not change a single step."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lh_teacher as lt  # noqa: E402


def _r(a_lh=3, options=(), a_net=3):
    return {"a_lh": a_lh, "a_net": a_net, "options": list(options)}


def test_label_kinds():
    assert lt.label_kind(_r(a_lh=-1)) == "aside"
    assert lt.label_kind(_r()) == "forced"
    assert lt.label_kind(_r(options=[("play", [0], 0.0), ("discard", [1], 0.0)])) == "hopeless"
    assert lt.label_kind(_r(options=[("play", [0], 0.5), ("discard", [1], 0.5)])) == "tie"
    assert lt.label_kind(_r(options=[("play", [0], 0.5), ("discard", [1], 0.25), ("discard", [2], 0.5)])) == "tie"
    assert lt.label_kind(_r(options=[("play", [0], 0.25), ("discard", [1], 0.5), ("discard", [2], 0.5)])) == "searched"
    assert lt.label_kind(_r(options=[("play", [0], 0.75), ("discard", [1], 0.5)])) == "searched"
    assert set(lt.USED) == {"forced", "searched"}


def _write_game(out: Path, deal: int, kinds: list[str]):
    n = len(kinds)
    recs = []
    for i, k in enumerate(kinds):
        opts = {"forced": [], "searched": [("play", [0], 0.9), ("discard", [1], 0.1)], "tie": [("play", [0], 0.5), ("discard", [1], 0.5)],
                "hopeless": [("play", [0], 0.0)], "aside": []}[k]
        recs.append({"obs": {"global": np.full(4, deal + i, np.float32)}, "mask": np.ones(6, bool), "types": np.zeros(6, np.int8), "a_lh": -1 if k == "aside" else i % 6,
                     "a_net": 0, "net_type": 0, "lh_type": 0, "reason": "gate_f" if k == "aside" else "", "options": opts,
                     "best": [[0], 1.0], "seed": deal, "step": i, "k": i, "ante": 5 + i % 3, "blind_key": "", "need": 1,
                     "hands_left": 1, "discards_left": 1})
    rj = out / "recording.json"
    if not rj.exists():                              # the folder's declared range (the loaders check it)
        rj.write_text(json.dumps({"first": 311000, "games": 100}))
        (out / "complete.json").write_text(json.dumps({"games": 100, "first": 311000}))
    lt.save_game(out, deal, recs, {"blinds": 15}, 1.0)
    return n


def test_save_load_split_and_kinds(tmp_path):
    kinds = ["forced", "searched", "tie", "hopeless", "aside"]
    for deal in (311000, 311001, 311009, 311019):
        _write_game(tmp_path, deal, kinds)
    tr = lt.load_labels([str(tmp_path)], heldout=False)
    ho = lt.load_labels([str(tmp_path)], heldout=True)
    assert set(tr["deal"]) == {311000, 311001} and set(ho["deal"]) == {311009, 311019}
    assert tr["n"] == 4 and ho["n"] == 4                       # forced + searched per game
    assert set(tr["kind"]) == {"forced", "searched"}
    assert tr["obs"]["global"].shape == (4, 4) and tr["mask"].shape == (4, 6)
    assert list(tr["label"]) == [0, 1, 0, 1]
    assert tr["obs"]["global"][0][0] == 311000 and tr["obs"]["global"][1][0] == 311001
    d1 = lt.labels_digest([str(tmp_path)])
    _write_game(tmp_path, 311002, kinds)
    assert lt.labels_digest([str(tmp_path)]) != d1


def test_loaders_skip_markers_and_refuse_out_of_range(tmp_path):
    _write_game(tmp_path, 311000, ["forced"])
    assert [p.name for p in lt.game_files(str(tmp_path))] == ["311000.json"]   # recording.json / complete.json skipped
    assert lt.load_labels([str(tmp_path)], heldout=False)["n"] == 1
    _write_game(tmp_path, 311200, ["forced"])                                   # outside 311000-311099
    with pytest.raises(SystemExit, match="outside"):
        lt.load_labels([str(tmp_path)], heldout=False)


def test_resume_teacher_settings(tmp_path):
    import train_ppo_baseline as tp
    _write_game(tmp_path, 311000, ["forced"])
    p = tp.build_parser()
    a = p.parse_args(["--resume", "c.zip", "--teacher-labels", str(tmp_path), "--teacher-coef", "1.0", "--teacher-steps", "1",
                      "--teacher-batch", "256"])
    first = {"digest": lt.labels_digest([str(tmp_path)]), "coef": 1.0, "steps": 1, "batch": 256}
    tp.check_resume_teacher(p, a, {"teacher": [first]})                         # the same: accepted
    with pytest.raises(SystemExit):
        tp.check_resume_teacher(p, a, {"teacher": [{**first, "coef": 0.5}]})    # other settings
    with pytest.raises(SystemExit):
        tp.check_resume_teacher(p, a, {})                                       # teacher on a plain run
    with pytest.raises(SystemExit):
        tp.check_resume_teacher(p, p.parse_args(["--resume", "c.zip"]), {"teacher": [first]})   # teacher dropped
    tp.check_resume_teacher(p, p.parse_args(["--resume", "c.zip"]), {})        # plain on plain


def test_record_refuses_panel_deals(tmp_path):
    args = SimpleNamespace(agent="shop10v_s1+ov2", first=100290, games=20, workers=1, chunk=5, out=str(tmp_path))
    with pytest.raises(SystemExit, match="panel"):
        lt.record(args)


def test_summary_counts(tmp_path, capsys):
    _write_game(tmp_path, 311000, ["forced", "searched", "tie", "aside"])
    s = lt.summary(SimpleNamespace(dirs=[str(tmp_path)], out=None))
    assert s["decisions"] == 4 and s["label_kinds"] == {"forced": 1, "searched": 1, "tie": 1, "aside": 1}
    assert s["used_labels"] == 2


def test_trainer_flags():
    import train_ppo_baseline as tp
    p = tp.build_parser()
    a = p.parse_args(["--native"])
    assert not hasattr(a, "teacher_labels") and not hasattr(a, "teacher_coef")   # plain manifests unchanged
    with pytest.raises(SystemExit):
        tp.check_args(p, p.parse_args(["--teacher-labels", "x"]))               # needs --init-from / --resume
    with pytest.raises(SystemExit):
        tp.check_args(p, p.parse_args(["--teacher-coef", "1", "--init-from", "m.zip"]))
    a = p.parse_args(["--teacher-labels", "x", "y", "--init-from", "m.zip"])
    tp.check_args(p, a)
    assert a.teacher_labels == ["x", "y"]


def _untimed(x):
    """x without wall-clock fields (seconds), which differ between two plays of the same game."""
    if isinstance(x, dict):
        return {k: _untimed(v) for k, v in x.items() if k != "seconds"}
    if isinstance(x, list):
        return [_untimed(v) for v in x]
    return x


MODEL = ROOT / "runs/jackdaw_0.2.3+scoreapi.597d581/shop10v_s1/final.zip"


@pytest.mark.skipif(not MODEL.exists(), reason="shop10v_s1 final not present")
def test_sink_does_not_change_the_game():
    """One LH2AO game on a label deal with and without the sink: the same trace, row and LH log."""
    import rust_scripted_shop as rss
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    path, flags = agent_row("shop10v_s1+ov2")
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    out = []
    for sink in (None, []):
        env = make_env(**flags)
        ctrl = rss.ShopController("LH2AO")
        trace = []
        row = rss.play_seed(env, model, ctrl, 311902, trace=trace, lh_sink=sink)
        out.append((trace, _untimed(row), _untimed(list(ctrl.lh_player.log)), sink))
    assert out[0][0] == out[1][0]                     # every step and state hash
    assert out[0][1] == out[1][1] and out[0][2] == out[1][2]
    sink = out[1][3]
    assert sink and len([r for r in sink if r["a_lh"] >= 0]) == len(out[1][2])
    assert all(r["ante"] >= 5 for r in sink)


def test_teacher_nll_play_exact_discard_kind():
    import torch as th
    logp = th.log_softmax(th.tensor([[1.0, 2.0, 0.5, 0.3, -1e8], [1.0, 2.0, 0.5, 0.3, -1e8]]), -1)
    types = th.tensor([[0, 0, 1, 1, -1], [0, 0, 1, 1, -1]], dtype=th.int8)
    nll = lt.teacher_nll(logp, types, th.tensor([1, 3]))
    assert th.isclose(nll[0], -logp[0, 1])                                    # play: the exact slot
    assert th.isclose(nll[1], -th.logsumexp(logp[1, 2:4], 0))                 # discard: any discard
    assert float(nll[1]) < float(-logp[1, 3])


def test_hits():
    types = np.array([[0, 0, 1, 1]] * 4, dtype=np.int8)
    h = lt._hits(np.array([1, 0, 2, 0]), types, np.array([1, 1, 3, 3]))
    assert list(h["target"]) == [True, False, True, False]
    assert list(h["kind"]) == [True, True, True, False]
    assert list(h["exact"]) == [True, False, False, False]
    assert list(h["is_play"]) == [True, True, False, False]


def test_teacher_nll_finite_gradient_without_discard_slots():
    """A play label in a state with no discard slot (no discards left): the loss and its gradient stay finite."""
    import torch as th
    raw = th.tensor([[1.0, 2.0, 0.5, -1e8]], requires_grad=True)
    logp = th.log_softmax(raw, -1)
    types = th.tensor([[0, 0, 0, -1]], dtype=th.int8)
    nll = lt.teacher_nll(logp, types, th.tensor([1]))
    nll.sum().backward()
    assert th.isfinite(nll).all() and th.isfinite(raw.grad).all()
