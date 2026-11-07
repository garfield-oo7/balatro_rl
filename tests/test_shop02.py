"""shop02 (notes/decisions/shop02_facts.md, advisor plan in the campaign log): PPO on the shop head with the hand-play
trunk frozen. train_ppo_baseline.freeze_trunk leaves only the shop head and the value branch trainable; the optimizer
is NOT rebuilt (Adam skips tensors whose grad is None), so every checkpoint keeps the 27-tensor optimizer state and
resumes like any other. load_for_resume passes --resume-lr / --resume-ent-coef into MaskablePPO.load, so they reach
the lr schedule (the zip's 3e-4 otherwise)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop_head as sh  # noqa: E402
import train_ppo_baseline as tpb  # noqa: E402
from test_shop_head import _base_model  # noqa: E402

SHOP01B_S1 = ROOT / "runs/shop01b_s1/final.zip"
FROZEN = ("menu_weights", "mlp_extractor.policy_net", "action_net", "slot_head")


def _env(n: int = 1):
    from stable_baselines3.common.vec_env import DummyVecEnv
    return DummyVecEnv([tpb.make_env(i, True, 600, wrapped=True, honest_menu=True, discard_menu=True, actions=640,
                                     seed_prefix="TESTSHOP02x", shop_actions=True) for i in range(n)])


def _snapshot(policy) -> dict:
    return {k: v.detach().clone() for k, v in policy.state_dict().items()}


def _zip(tmp_path) -> Path:
    model, _ = sh.build_from(str(_base_model(tmp_path)), seed=1, offers=True)
    path = tmp_path / "shop.zip"
    model.save(str(path))
    return path


def test_freeze_trunk_leaves_only_the_head_and_the_value_branch_trainable(tmp_path):
    m = tpb.load_for_resume(str(_zip(tmp_path)), _env(), freeze=True)
    trainable = {n for n, p in m.policy.named_parameters() if p.requires_grad}
    head = {n for n, p in m.policy.named_parameters() if any(p is q for q in m.policy.head_parameters())}
    value = {n for n in dict(m.policy.named_parameters()) if n.startswith(("mlp_extractor.value_net.", "value_net."))}
    assert head and value and trainable == head | value
    assert not any(n.startswith(FROZEN) for n in trainable)
    assert sum(len(g["params"]) for g in m.policy.optimizer.param_groups) == len(list(m.policy.parameters()))


def test_resume_overrides_reach_the_lr_schedule_and_ent_coef(tmp_path):
    path = _zip(tmp_path)
    plain = tpb.load_for_resume(str(path), _env())
    assert plain.lr_schedule(1.0) == pytest.approx(3e-4)
    m = tpb.load_for_resume(str(path), _env(), learning_rate=1e-4, ent_coef=0.02)
    assert m.lr_schedule(1.0) == pytest.approx(1e-4) and m.ent_coef == 0.02


def test_an_update_with_a_frozen_trunk_moves_the_value_branch_only_and_its_checkpoint_resumes(tmp_path):
    m = tpb.load_for_resume(str(_zip(tmp_path)), _env(), freeze=True, n_steps=64, batch_size=32, n_epochs=2)
    before = _snapshot(m.policy)
    m.learn(64)
    after = _snapshot(m.policy)
    for k in before:
        if k.startswith(FROZEN):
            assert th.equal(before[k], after[k]), k
    assert any(not th.equal(before[k], after[k]) for k in before if k.startswith("value_net."))
    ck = tmp_path / "ck.zip"
    m.save(str(ck))
    again = tpb.load_for_resume(str(ck), _env(), freeze=True, n_steps=64, batch_size=32, n_epochs=1)
    assert again.policy.optimizer.state_dict()["state"]          # Adam state carried over
    again.learn(64)


def test_a_trained_clone_moves_the_shop_head_and_keeps_hand_play_bit_for_bit(tmp_path):
    if not SHOP01B_S1.exists():
        pytest.skip("runs/shop01b_s1 not present (runs/ is git-ignored)")
    m = tpb.load_for_resume(str(SHOP01B_S1), _env(2), freeze=True, learning_rate=1e-4, n_steps=256, batch_size=128, n_epochs=2)
    before = _snapshot(m.policy)
    m.learn(512)
    after = _snapshot(m.policy)
    for k in before:
        if k.startswith(FROZEN):
            assert th.equal(before[k], after[k]), k
    assert any(not th.equal(before[k], after[k]) for k in before if k.split(".")[0] in sh.HEAD_MODULES)


def test_freeze_trunk_needs_resume_and_shop_actions():
    with pytest.raises(SystemExit):
        tpb.check_args(tpb.build_parser(), tpb.build_parser().parse_args(["--freeze-trunk"]))
    with pytest.raises(SystemExit):
        tpb.check_args(tpb.build_parser(), tpb.build_parser().parse_args(["--freeze-trunk", "--resume", "x.zip"]))
    tpb.check_args(tpb.build_parser(), tpb.build_parser().parse_args(["--freeze-trunk", "--resume", "x.zip", "--shop-actions"]))


# ---- scripts/shop02_checks.py: the stop rules and the extension rule read SB3's TensorBoard records ----
import shop02_checks as sc  # noqa: E402


def _tb(run_dir: Path, records: dict[str, list[tuple[int, float]]]) -> str:
    from torch.utils.tensorboard import SummaryWriter
    w = SummaryWriter(str(run_dir / "tb" / "ppo_0"))
    for tag, series in records.items():
        for step, v in series:
            w.add_scalar(tag, v, step)
    w.close()
    return str(run_dir)


def _curve(step_to_blinds, length=80.0, trunc_rate=0.0):
    steps = range(10_240, 1_000_001, 10_240)
    eps = [s / 80 for s in steps]
    return {"balatro/mean_rounds_beaten": [(s, step_to_blinds(s)) for s in steps],
            "run/agent_steps": [(s, length if s <= 50_000 else length * (1.6 if trunc_rate < 0 else 1.0)) for s in steps],
            "balatro/episodes": list(zip(steps, eps)),
            "balatro/truncations": [(s, max(trunc_rate, 0) * e) for s, e in zip(steps, eps)]}


def test_stop_rules_pass_a_healthy_curve_and_fire_on_collapse_runaway_and_truncations(tmp_path):
    ok, info = sc.stop(_tb(tmp_path / "a", _curve(lambda s: 9.5 + s / 1e6)), 250_000)
    assert ok and not info["fired"]
    ok, info = sc.stop(_tb(tmp_path / "b", _curve(lambda s: 9.5 if s <= 100_000 else 7.5)), 250_000)
    assert not ok and info["fired"][0].startswith("S1")
    ok, info = sc.stop(_tb(tmp_path / "c", _curve(lambda s: 9.5, trunc_rate=-1)), 250_000)
    assert not ok and info["fired"][0].startswith("S2")
    ok, info = sc.stop(_tb(tmp_path / "d", _curve(lambda s: 9.5, trunc_rate=0.05)), 250_000)
    assert not ok and info["fired"][0].startswith("S3")


def test_extension_rule_needs_two_rising_seeds(tmp_path):
    rising = _tb(tmp_path / "r1", _curve(lambda s: 9.5 + (0.6 if s > 750_000 else 0)))
    rising2 = _tb(tmp_path / "r2", _curve(lambda s: 9.5 + (0.3 if s > 750_000 else 0)))
    flat = _tb(tmp_path / "f", _curve(lambda s: 9.5))
    assert sc.extend([rising, flat, flat])[0] is False
    ok, info = sc.extend([rising, rising2, flat])
    assert ok and info["seeds_rising"] == 2


def test_trunk_gate_passes_a_frozen_update_and_fires_on_an_unfrozen_one(tmp_path):
    src = _zip(tmp_path)
    for freeze, expect in ((True, True), (False, False)):
        m = tpb.load_for_resume(str(src), _env(), freeze=freeze, n_steps=64, batch_size=32, n_epochs=2)
        m.learn(64)
        out = tmp_path / f"after_{freeze}.zip"
        m.save(str(out))
        ok, info = sc.trunk(str(src), str(out))
        assert ok is expect, info
        assert "value_net" in info["moved"]


def test_s3_sees_truncations_across_a_counter_reset_and_stale_records_are_dropped(tmp_path):
    """Freeze review changes 2 and suggestion 4: balatro/episodes and /truncations restart at 0 in a resumed process; an
    abandoned stretch's records past the resume step are dropped."""
    run = tmp_path / "r"
    first = _curve(lambda s: 9.5)
    first = {t: [(st, v) for st, v in r if st <= 800_000] for t, r in first.items()}
    _tb(run, first)
    # crash at 800k, recovery from the 700k checkpoint: the second file starts at 702,048 with counters from 0,
    # 5% of its episodes truncated, and blinds 2.0 lower (so a stale 9.5 stretch would mask S1 if it were kept)
    steps = range(702_048, 1_000_001, 10_240)
    from torch.utils.tensorboard import SummaryWriter
    import time
    time.sleep(1.1)                                     # a later event-file name
    w = SummaryWriter(str(run / "tb" / "ppo_0"))
    for st in steps:
        e = (st - 702_048) / 80 + 1
        w.add_scalar("balatro/mean_rounds_beaten", 7.5, st)
        w.add_scalar("run/agent_steps", 80.0, st)
        w.add_scalar("balatro/episodes", e, st)
        w.add_scalar("balatro/truncations", 0.05 * e, st)
    w.close()
    ok, info = sc.stop(str(run), 750_000, prev=700_000)
    assert not ok and any(f.startswith("S3") for f in info["fired"]) and any(f.startswith("S1") for f in info["fired"])
    assert info["blinds"] == 7.5                        # no stale 9.5 records from 702k-750k left in the window
    assert sc.increase([(1, 390.0), (2, 25.0), (3, 30.0)], 0, 3) == 30.0
