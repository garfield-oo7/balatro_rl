"""shop18 teacher v2 (notes/decisions/rust_port/shop18_plan.md section 2; scripts/lh_teacher.py): v1 unchanged, v2's
exact-or-kind targets on hand-made labels, the --teacher-target flag and its manifest/resume pinning. Synthetic data."""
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

P, D, X = lt.PLAY, lt.DISCARD, -1
TYPES = np.array([P, P, D, D, X], dtype=np.int8)        # two play slots, two discard slots, one past the table


def _logp():
    import torch as th
    raw = th.tensor([[1.0, 2.0, 0.5, 0.3, -1e8]] * 4)
    return th.log_softmax(raw, -1)


def test_v1_loss_unchanged_on_fixture():
    """shop12's loss, pinned numerically: play -> -log pi(slot); discard -> -log sum pi(discards). batch_nll('v1') is it."""
    import torch as th
    logp = _logp()[:2]
    types = th.tensor(np.stack([TYPES, TYPES]))
    lab = th.tensor([1, 3])
    nll = lt.teacher_nll(logp, types, lab)
    p = np.exp(np.array([1.0, 2.0, 0.5, 0.3]) - np.log(np.exp([1.0, 2.0, 0.5, 0.3]).sum()))
    assert np.allclose(nll.numpy(), [-np.log(p[1]), -np.log(p[2] + p[3])], atol=1e-5)
    data = {"types": np.stack([TYPES, TYPES]), "label": np.array([1, 3]), "exact": np.array([False, True])}
    assert th.equal(lt.batch_nll("v1", logp, data, np.arange(2), "cpu"), nll)     # v1 ignores `exact`


def test_discard_tied_uses_search_values():
    assert not lt.discard_tied([])
    assert not lt.discard_tied([["play", [0], 0.2], ["discard", [1], 0.5], ["discard", [2], 0.4]])
    assert lt.discard_tied([["play", [0], 0.2], ["discard", [1], 0.5], ["discard", [2], 0.5]])
    assert not lt.discard_tied([["play", [0], 0.5], ["discard", [1], 0.5]])           # one discard at the max


def test_exact_flags_scored_unscored_ratio_tied():
    # rows: scored play, unscored play, discard ratio>0 untied, discard ratio 0, discard ratio>0 tied
    types = np.tile(TYPES, (5, 1))
    label = np.array([0, 1, 2, 3, 2])
    menu = np.tile(np.array([1.5, 0.0, 0, 0, 0], np.float32), (5, 1))
    ratio = np.tile(np.array([0, 0, 0.7, 0.0, 0], np.float32), (5, 1))
    tied = np.array([False, False, False, False, True])
    ex = lt.exact_flags({"menu": menu, "menu_discard_ratio": ratio}, types, label, tied)
    assert list(ex) == [True, False, True, False, False]
    assert not lt.exact_flags({}, types, label, tied).any()                            # inputs missing: never exact


def test_v2_loss_exact_or_kind():
    import torch as th
    logp = _logp()
    types = np.tile(TYPES, (4, 1))
    data = {"types": types, "label": np.array([0, 1, 2, 3]), "exact": np.array([True, False, True, False])}
    nll = lt.batch_nll("v2", logp, data, np.arange(4), "cpu")
    assert th.isclose(nll[0], -logp[0, 0])                                   # scored play: exact slot
    assert th.isclose(nll[1], -th.logsumexp(logp[1, 0:2], 0))                # unscored play: any PlayHand
    assert th.isclose(nll[2], -logp[2, 2])                                   # eligible discard: exact slot
    assert th.isclose(nll[3], -th.logsumexp(logp[3, 2:4], 0))                # ratio 0 or tied discard: any Discard
    with pytest.raises(ValueError):
        lt.batch_nll("v3", logp, data, np.arange(4), "cpu")


def test_v2_finite_gradient_without_slots_of_the_kind():
    import torch as th
    raw = th.tensor([[1.0, 2.0, 0.5, -1e8]], requires_grad=True)
    logp = th.log_softmax(raw, -1)
    data = {"types": np.array([[P, P, P, X]], np.int8), "label": np.array([1]), "exact": np.array([False])}
    nll = lt.batch_nll("v2", logp, data, np.arange(1), "cpu")
    nll.sum().backward()
    assert th.isfinite(nll).all() and th.isfinite(raw.grad).all()


def test_hits_and_components():
    types = np.tile(TYPES, (4, 1))
    label, exact = np.array([0, 1, 2, 3]), np.array([True, False, True, False])
    greedy = np.array([0, 0, 3, 2])
    h = lt._hits(greedy, types, label, exact)                                # noqa: SLF001
    assert list(h["target_v2"]) == [True, True, False, True]
    c = lt.v2_components(h, types, label, exact)
    assert c["play_exact_scored"] == 1.0 and c["n_play_exact_scored"] == 1
    assert c["discard_exact_eligible"] == 0.0 and c["n_discard_exact_eligible"] == 1
    assert c["kind_on_lh_play"] == 1.0 and c["kind_on_lh_discard"] == 1.0 and c["discard_exact_all"] == 0.0


def _write_game(out: Path, deal: int):
    recs = []
    for i, (lab, opts) in enumerate(((0, []), (2, [["play", [0], 0.2], ["discard", [1], 0.5]]),
                                     (3, [["play", [0], 0.2], ["discard", [1], 0.5], ["discard", [2], 0.5]]))):
        recs.append({"obs": {"menu": np.array([1.0, 0, 0, 0, 0], np.float32), "menu_discard_ratio": np.array([0, 0, 0.5, 0.5, 0], np.float32)},
                     "mask": np.ones(5, bool), "types": TYPES.copy(), "a_lh": lab, "a_net": 0, "net_type": 0,
                     "lh_type": int(TYPES[lab]), "reason": "", "options": opts, "best": [[0], 999.0], "seed": deal, "step": i,
                     "k": i, "ante": 5, "blind_key": "", "need": 1, "hands_left": 1, "discards_left": 1})
    rj = out / "recording.json"
    if not rj.exists():
        rj.write_text(json.dumps({"first": 311000, "games": 100}))
    lt.save_game(out, deal, recs, {"blinds": 15}, 1.0)


def test_load_labels_flags(tmp_path):
    _write_game(tmp_path, 311000)
    tr = lt.load_labels([str(tmp_path)], heldout=False)
    assert list(tr["kind"]) == ["forced", "searched", "searched"]
    assert list(tr["tied"]) == [False, False, True]
    assert list(tr["exact"]) == [True, True, False]


def test_loading_refuses_reserved_block(tmp_path):
    (tmp_path / "recording.json").write_text(json.dumps({"first": 921990, "games": 10}))
    (tmp_path / "921995.json").write_text("{}")
    with pytest.raises(SystemExit, match="reserved"):
        lt.game_files(str(tmp_path))
    args = SimpleNamespace(agent="shop13c_s1+ov2", first=921990, games=20, workers=1, chunk=5, out=str(tmp_path / "o"))
    with pytest.raises(SystemExit, match="reserved"):
        lt.record(args)


class _M:
    """Stands in for a model in attach (only its class and id are used before the labels load)."""


def test_attach_manifest_entry_without_and_with_target(tmp_path):
    for deal in range(311000, 311003):
        _write_game(tmp_path, deal)
    keys = {"dirs", "digest", "coef", "steps", "batch", "n_train", "n_heldout", "heldout_rule", "kinds", "version"}
    m = _M()
    e = lt.attach(m, [str(tmp_path)], 1.0, 1, 2, 1, tmp_path / "t.jsonl")
    assert set(e) == keys and lt._TEACHERS[id(m)]["target"] == "v1"           # noqa: SLF001  shop12's entry exactly
    m2 = _M()
    e2 = lt.attach(m2, [str(tmp_path)], 1.0, 1, 2, 1, tmp_path / "t.jsonl", target="v2")
    assert e2["target"] == "v2" and set(e2) == keys | {"target", "n_train_exact"}
    with pytest.raises(SystemExit):
        lt.attach(_M(), [str(tmp_path)], 1.0, 1, 2, 1, tmp_path / "t.jsonl", target="v9")


def test_trainer_flag_absent_and_resume_pins_target(tmp_path):
    import train_ppo_baseline as tp
    p = tp.build_parser()
    a = p.parse_args(["--teacher-labels", "x", "--init-from", "m.zip"])
    assert not hasattr(a, "teacher_target")                                    # absent: the manifest's args unchanged
    with pytest.raises(SystemExit):
        tp.check_args(p, p.parse_args(["--teacher-target", "v2", "--init-from", "m.zip"]))   # needs --teacher-labels
    _write_game(tmp_path, 311000)
    first = {"digest": lt.labels_digest([str(tmp_path)]), "coef": 1.0, "steps": 1, "batch": 256}
    base = ["--resume", "c.zip", "--teacher-labels", str(tmp_path)]
    tp.check_resume_teacher(p, p.parse_args(base), {"teacher": [first]})                         # v1 by absence both
    tp.check_resume_teacher(p, p.parse_args(base + ["--teacher-target", "v1"]), {"teacher": [first]})
    with pytest.raises(SystemExit):
        tp.check_resume_teacher(p, p.parse_args(base + ["--teacher-target", "v2"]), {"teacher": [first]})
    v2 = {**first, "target": "v2"}
    tp.check_resume_teacher(p, p.parse_args(base + ["--teacher-target", "v2"]), {"teacher": [v2]})
    with pytest.raises(SystemExit):
        tp.check_resume_teacher(p, p.parse_args(base), {"teacher": [v2]})                        # target dropped
