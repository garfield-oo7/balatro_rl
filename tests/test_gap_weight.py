"""gapw01 (notes/decisions/gapw01_preregistration.md, "Tooling"): the gap-weighted kind term of train_bc.py.
--gap-weight 0 must train exactly as slot01's frozen code did; the term must be zero off the eligible decisions
(searched, non-tie, hand play with the slot head on) and pay -log P(teacher's kind), the masked probability summed
over the play block or the discard block."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
PY = sys.executable
FIX = ROOT / "tests/fixtures/gapw01_games"


def _policy_sha(zip_path: Path) -> str:
    from sb3_contrib import MaskablePPO
    m = MaskablePPO.load(str(zip_path), device="cpu")
    h = hashlib.sha256()
    for k, v in sorted(m.policy.state_dict().items()):
        h.update(k.encode())
        h.update(v.cpu().numpy().tobytes())
    return h.hexdigest()


def _train(out: Path, *extra: str) -> dict:
    golden = json.loads((FIX / "golden.json").read_text())
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), *golden["args"], "--out", str(out), *extra],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads((out / "bc_log.json").read_text())


def test_gap_weight_zero_trains_exactly_as_slot01s_frozen_code(tmp_path):
    golden = json.loads((FIX / "golden.json").read_text())["policy_sha256"]
    log = _train(tmp_path / "w0", "--gap-weight", "0")
    assert log["args"]["gap_weight"] == 0
    assert _policy_sha(tmp_path / "w0/final.zip") == golden


def test_positive_gap_weight_changes_training_and_logs_the_term(tmp_path):
    golden = json.loads((FIX / "golden.json").read_text())["policy_sha256"]
    log = _train(tmp_path / "w5", "--gap-weight", "5")
    assert _policy_sha(tmp_path / "w5/final.zip") != golden
    assert all(e["kind_term"] > 0 for e in log["epochs"])
    assert log["kind_eligible"]["train"] > 0


def _hand_data(n: int, h: int = 8, discards: float = 0.3, hand_size: int = 8) -> dict:
    g = np.zeros((n, 235), np.float32)
    g[:, 1], g[:, 13], g[:, 14], g[:, 15] = 1, 0.4, discards, hand_size / 15
    return {"phase": np.array(["selecting_hand"] * n), "obs_global": g,
            "obs_entity_counts": np.tile([h, 0, 0, 0, 0], (n, 1)).astype(np.float32)}


def test_kind_weights_are_the_gap_on_searched_non_tie_head_on_hand_decisions_only():
    import train_bc
    nan = float("nan")
    d = _hand_data(6)
    d["phase"][5] = "blind_select"
    d["obs_global"][4, 15] = 10 / 15                                         # hand-size setting 10: head off
    d["v_play"] = np.array([0.25, 0.5, nan, 0.75, 0.0, 0.0], np.float32)
    d["v_discard"] = np.array([0.75, 0.5, 0.5, 0.25, 1.0, 1.0], np.float32)
    assert train_bc.kind_weights(d).tolist() == [0.5, 0.0, 0.0, 0.5, 0.0, 0.0]


def test_kind_nll_sums_the_masked_probability_over_the_teachers_block():
    import train_bc
    from slot_head import slot_layout
    d = _hand_data(2)
    d["obs_global"][1, 14] = 0                                               # decision 1: no discard left, no discard block
    kind, _, _ = slot_layout({k: th.as_tensor(d["obs_" + k]) for k in ("global", "entity_counts")})
    logits = th.full((2, 640), -1e8)
    logits[0, [0, 1]] = th.log(th.tensor([0.1, 0.2]))                        # plays 0.3
    logits[0, [218, 300]] = th.log(th.tensor([0.4, 0.2]))                    # discards 0.6
    logits[0, 500] = np.log(0.1)                                             # a swap or sort 0.1
    logits[1, [0, 217]] = th.log(th.tensor([0.5, 0.25]))                     # plays 0.75
    logits[1, 218] = np.log(0.25)                                            # slot 218 is not a discard without discards
    label = th.tensor([300, 217])
    nll = train_bc.kind_nll(logits, kind, label)
    assert th.allclose(nll, -th.log(th.tensor([0.6, 0.75])), atol=1e-6)


def test_the_term_raises_the_teachers_kind_probability():
    import train_bc
    from slot_head import slot_layout
    games = train_bc.load_games([str(FIX)])
    data = train_bc.stack([g for _, g in games])
    w = train_bc.kind_weights(data)
    idx = np.flatnonzero(w > 0)
    model = train_bc.build_model(1, policy="slot")
    keys = sorted(model.observation_space.spaces)
    obs = {k: th.as_tensor(data["obs_" + k][idx]) for k in keys}
    mask, label = data["mask"][idx], th.as_tensor(data["label"][idx])
    kind, _, _ = slot_layout(obs)

    def p_kind():
        logits = model.policy.get_distribution(obs, action_masks=mask).distribution.logits
        return th.exp(-train_bc.kind_nll(logits, kind, label))

    before = p_kind().detach()
    opt = th.optim.Adam(model.policy.parameters(), lr=1e-2)
    for _ in range(3):
        loss = (th.as_tensor(w[idx]) * -th.log(p_kind())).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert float((th.as_tensor(w[idx]) * (p_kind().detach() - before)).sum()) > 0


def test_agreement_readout_reports_kind_error_by_gap_bin():
    """gapw01 readout 1: kind error on searched non-tie decisions by recorded gap (0-0.1, 0.1-0.2, 0.2-0.4, 0.4+), overall
    and split by the teacher's kind, with each bin's share of the gap lost."""
    import agreement_readout as ar
    nan = float("nan")
    d = _hand_data(5)
    d["label"] = np.array([218, 218, 0, 0, 218])                             # teacher: discard, discard, play, play, discard
    d["v_play"] = np.array([0.0, 0.5, 0.75, 0.5, nan], np.float32)
    d["v_discard"] = np.array([0.5, 0.625, 0.0, 0.5, 1.0], np.float32)       # gaps 0.5, 0.125, 0.75, tie, unsearched
    for k in ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"):
        d["obs_" + k] = np.zeros((5, 640), np.float32)
    pred = np.array([0, 218, 218, 0, 0])                                     # wrong kind, right, wrong kind, right, wrong (unsearched)
    bins = {b["bin"]: b for b in ar.agreement_metrics(d, pred)["kind_error_by_gap"]}
    assert bins["0.4+"]["n"] == 2 and bins["0.4+"]["kind_error"] == 1.0
    assert bins["0.4+"]["teacher_discards"] == {"n": 1, "kind_error": 1.0} and bins["0.4+"]["teacher_plays"] == {"n": 1, "kind_error": 1.0}
    assert bins["0.1-0.2"]["n"] == 1 and bins["0.1-0.2"]["kind_error"] == 0.0
    assert abs(bins["0.4+"]["share_of_gap_lost"] - 1.25 / 1.375) < 1e-6
    assert bins["0-0.1"]["n"] == 0 and bins["0-0.1"]["kind_error"] is None


def test_gapw01_is_registered_with_the_run10_encoding():
    import reevaluate
    import scripted_shop as ss
    for k in (1, 2, 3):
        assert ss.recipe_flags(f"gapw01_s{k}") == {"discard_menu": True, "actions": 640}
    rows = {(r[0], r[1], r[2]) for r in reevaluate.ROWS}
    assert {(f"gapw01_s{k}", f"runs/gapw01_s{k}/final.zip", m) for k in (1, 2, 3) for m in ("greedy", "sampled")} <= rows


def test_agreement_readout_splits_the_gap_lost_by_head_on_and_off():
    """Draft review change 2: the term trains head-on decisions only, so the share of gap lost is also reported split
    (each part a share of the same total gap)."""
    import agreement_readout as ar
    d = _hand_data(3)
    d["obs_global"][2, 15] = 10 / 15                                         # head off on decision 2
    d["label"] = np.array([218, 0, 218])
    d["v_play"] = np.array([0.0, 0.5, 0.0], np.float32)
    d["v_discard"] = np.array([0.5, 0.25, 0.25], np.float32)                  # gaps 0.5, 0.25, 0.25; total 1.0
    for k in ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"):
        d["obs_" + k] = np.zeros((3, 640), np.float32)
    vw = ar.agreement_metrics(d, np.array([0, 0, 0]))["value_weighted_kind_error"]   # wrong on 0 and 2
    assert abs(vw["share_of_gap"] - 0.75) < 1e-6
    assert abs(vw["share_of_gap_head_on"] - 0.5) < 1e-6 and abs(vw["share_of_gap_head_off"] - 0.25) < 1e-6


def test_agreement_readout_evaluates_a_run_on_a_named_folder_and_refuses_its_training_games(tmp_path):
    """Draft review change 1: --eval-data scores every game of a folder the run never trained on (batch 2); a folder
    holding any of the run's training seeds is refused."""
    golden = json.loads((FIX / "golden.json").read_text())
    run = tmp_path / "bc"
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(FIX), *golden["args"], "--out", str(run)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    other = tmp_path / "other"
    other.mkdir()
    for s, new in ((205, 9205), (406, 9406)):
        (other / f"game_{new}.npz").write_bytes((FIX / f"game_{s}.npz").read_bytes())
    out = tmp_path / "r.json"
    subprocess.run([PY, str(ROOT / "scripts/agreement_readout.py"), "--run", str(run), "--eval-data", str(other), "--out", str(out)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    r = json.loads(out.read_text())
    assert r["eval_games"] == 2 and r["exact"]["n"] > 0
    bad = subprocess.run([PY, str(ROOT / "scripts/agreement_readout.py"), "--run", str(run), "--eval-data", str(FIX)],
                         capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode != 0 and "trained on" in bad.stderr
