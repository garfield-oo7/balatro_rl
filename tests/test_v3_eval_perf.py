"""Exact-parity, crash-resume, near-tie guard, and lazy snapshot tests for eval-turbo (`v3_eval_amx`, `v3_play`, `v3_eval`).

Uses dedicated test deals `1098600..1098619` (outside V3_DEV, V3_CONF_1, V3_CONF_2, V3_SMOKE and the 300-deal panel).
"""
from __future__ import annotations

import copy
import ctypes
import json
import math
import multiprocessing as mp
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ao_check  # noqa: E402
import native_eval as ne  # noqa: E402
import unit6_support as u  # noqa: E402
import v3_eval as ve  # noqa: E402
import v3_eval_amx as eval_amx  # noqa: E402
import v3_play  # noqa: E402
from test_v3_eval import driver_copy  # noqa: E402

TEST_DEAL_OFFSET = 1_098_600


def _strip_seconds(data: dict) -> dict:
    return {**data, "results": [{k: v for k, v in r.items() if k != "seconds"} for r in data["results"]]}


def test_can_use_eval_amx_guards():
    model = u.driver()
    if eval_amx.amx_eval_available():
        assert eval_amx.can_use_eval_amx(model) is True
    # Monkeypatched predict must disable AMX actor so tests intercepting model.predict keep working
    proxy = SimpleNamespace(policy=model.policy, predict=lambda *a, **k: (0, None))
    assert eval_amx.can_use_eval_amx(proxy) is False
    # Wrong policy type or sell_rule must disable AMX actor
    assert eval_amx.can_use_eval_amx(SimpleNamespace(policy=SimpleNamespace(sell_rule=None))) is False


def test_amx_actor_near_tie_and_edge_case_fallbacks():
    if not eval_amx.amx_eval_available():
        pytest.skip("v3_eval_amx requires macOS arm64 + clang++")
    model = u.driver()
    env = eval_amx.make_fast_env(**u.scoring_flags())
    obs, _ = env.reset(seed=TEST_DEAL_OFFSET)
    mask = env.action_masks()
    ref_a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])

    # 1. Forced fallback via huge tie_margin
    actor_hi = eval_amx.AMXEvalActor(model, tie_margin=1e6)
    got_hi = actor_hi.predict_one(obs, mask)
    assert got_hi == ref_a and actor_hi.fallback_count == 1

    # 2. Nonzero menu[436:] tail triggers canonical fallback; -0.0f passes; NaN triggers fallback
    actor = eval_amx.AMXEvalActor(model)
    obs_neg0 = {k: v.copy() for k, v in obs.items()}
    obs_neg0["menu"][500] = np.float32(-0.0)
    assert actor.predict_one(obs_neg0, mask) == ref_a and actor.fallback_count == 0

    obs_tail = {k: v.copy() for k, v in obs.items()}
    obs_tail["menu"][500] = 0.25
    ref_tail = int(model.predict(obs_tail, action_masks=mask, deterministic=True)[0])
    got_tail = actor.predict_one(obs_tail, mask)
    assert got_tail == ref_tail and actor.fallback_count == 1

    obs_nan = {k: v.copy() for k, v in obs.items()}
    obs_nan["menu"][500] = np.float32(np.nan)
    with pytest.raises(ValueError, match="invalid values"):
        actor.predict_one(obs_nan, mask)
    assert actor.fallback_count == 2

    # 3. Zero legal actions triggers canonical fallback without crashing
    zero_mask = np.zeros_like(mask)
    actor_z = eval_amx.AMXEvalActor(model)
    got_z = actor_z.predict_one(obs, zero_mask)
    ref_z = int(model.predict(obs, action_masks=zero_mask, deterministic=True)[0])
    assert got_z == ref_z and actor_z.fallback_count == 1


def test_astra_adversarial_cancellation_and_batch_invariance():
    """Regression test for Astra review blocker 1: catastrophic cancellation in policy_net and slot_head
    must match canonical B=1 CPU model.predict identically at B=1 and B=2 (zero batch-size dependence)."""
    if not eval_amx.amx_eval_available():
        pytest.skip("v3_eval_amx requires macOS arm64 + clang++")
    import torch as th
    from sb3_contrib import MaskablePPO

    # Fresh copy of driver model so in-place weight edits never mutate u.driver() cache
    m = MaskablePPO.load(str(u.DRIVER), device="cpu")
    p = m.policy
    with th.no_grad():
        norm, first, _, second, _ = p.mlp_extractor.policy_net
        norm.weight.fill_(1)
        norm.bias.zero_()
        first.weight.fill_(0.125)
        first.bias.zero_()
        second.weight.copy_(th.eye(128))
        second.bias.zero_()
        p.menu_weights.zero_()
        p.action_net.weight.zero_()
        p.action_net.weight[1].fill_(0.05)
        p.action_net.bias.zero_()
        p.action_net.bias[1] = 0.004

    assert eval_amx.can_use_eval_amx(m)
    actor = eval_amx.AMXEvalActor(m)
    env = ne.make_env(**u.scoring_flags())
    obs, masks = [], []
    for seed in (TEST_DEAL_OFFSET, TEST_DEAL_OFFSET + 1):
        obs.append(env.reset(seed=seed)[0])
        masks.append(env.action_masks())
    ref = [int(m.predict(o, action_masks=k, deterministic=True)[0]) for o, k in zip(obs, masks)]
    one = [actor.predict_one(o, k) for o, k in zip(obs, masks)]
    bat = actor.predict_batch(obs, masks)
    assert one == ref and bat == ref

    # Also test adversarial slot_head weights in selecting_hand (Higham bound must catch huge weights -> exact match)
    obs_h, _, _, _, _ = env.step(0)  # SelectBlind -> selecting_hand
    mask_h = env.action_masks()
    with th.no_grad():
        p.slot_head[0].weight.fill_(50.0)
        p.slot_head[0].bias.zero_()
        p.slot_head[2].weight.fill_(10.0)
        p.slot_head[2].bias.zero_()
    actor2 = eval_amx.AMXEvalActor(m)
    ref_h = int(m.predict(obs_h, action_masks=mask_h, deterministic=True)[0])
    got_h = actor2.predict_one(obs_h, mask_h)
    assert got_h == ref_h and actor2.fallback_count == 1


def test_astra_round2_slot_bias_and_premask_normalization():
    """Regression test for Astra Round 2 findings:
    1. Large slot_head output bias absorbing tiny dot contributions;
    2. Large masked logit inflating SB3's pre-mask logsumexp normalization (turning distinct legal logits into a tie);
    3. Synthetic shop near-tie under SB3's double-normalization."""
    if not eval_amx.amx_eval_available():
        pytest.skip("v3_eval_amx requires macOS arm64 + clang++")
    import torch as th
    from sb3_contrib import MaskablePPO

    m = MaskablePPO.load(str(u.DRIVER), device="cpu")
    p = m.policy
    env = ne.make_env(**u.scoring_flags())

    def _assert_exact(o, k):
        a = eval_amx.AMXEvalActor(m)
        ref = int(m.predict(o, action_masks=k, deterministic=True)[0])
        assert a.predict_one(o, k) == ref
        assert a.predict_batch([o, o], [k, k]) == [ref, ref]

    # Case 1: Hand — large s_b2=16 with tiny w2=8e-7
    env.reset(seed=TEST_DEAL_OFFSET)
    o = env.step(0)[0]
    with th.no_grad():
        p.menu_weights.zero_()
        p.action_net.weight.zero_()
        p.action_net.bias.zero_()
        p.action_net.bias[0] = 2.5e-5
        p.slot_head[0].weight.zero_()
        p.slot_head[0].bias.zero_()
        p.slot_head[0].weight[:, 66] = 3
        p.slot_head[2].weight.fill_(8e-7)
        p.slot_head[2].bias.fill_(16)
    _assert_exact(o, env.action_masks())

    # Case 2: Reset — large masked action logit (512) tying legal actions 0 and 1 via pre-mask logsumexp
    o = env.reset(seed=TEST_DEAL_OFFSET)[0]
    with th.no_grad():
        p.menu_weights.zero_()
        p.action_net.weight.zero_()
        p.action_net.bias.zero_()
        p.action_net.bias[1] = 1.2e-5
        p.action_net.bias[2] = 512
    _assert_exact(o, env.action_masks())

    # Case 3: Synthetic shop — near-tie [0, 4.4941e-8, 0] under SB3's double normalization
    o["global"][:5] = [0, 0, 0, 1, 0]
    o["shop_refs"][:3, 0] = [1, 2, 3]
    o["shop_base"][:3, 61] = 1
    o["shop_base"][[0, 1, 2], [0, 1, 3]] = 1
    k = env.action_masks()
    k[:3] = True
    with th.no_grad():
        for layer in (p.shop_row, p.shop_mid, p.shop_ctx, p.shop_out):
            for param in layer.parameters():
                param.zero_()
        p.shop_row.weight[0, 1] = 1
        p.shop_mid.weight[0, 0] = 1
        p.shop_out.weight[0, 0] = 7e-8
    _assert_exact(o, k)


def test_fast_snapshot_stripper_and_lazy_expansion():
    env = eval_amx.make_fast_env(**u.scoring_flags())
    model = u.driver()
    obs, _ = env.reset(seed=TEST_DEAL_OFFSET)
    for _ in range(25):
        raw = env.native.snapshot()
        canonical = ne.from_json(json.loads(raw))
        fast = env.cache.game.to_dict()
        # Kept keys match without triggering full expansion
        assert fast["game"] == canonical["game"]
        assert fast["areas"]["jokers"] == canonical["areas"]["jokers"]
        if isinstance(fast, eval_amx._LazySnapDict):  # noqa: SLF001
            assert not fast._expanded  # noqa: SLF001
            # Accessing a stripped key expands seamlessly to exact canonical equality
            assert fast["areas"]["deck"] == canonical["areas"]["deck"]
            assert fast._expanded  # noqa: SLF001
            assert fast == canonical
        m = env.action_masks()
        obs, _, term, trunc, _ = env.step(int(model.predict(obs, action_masks=m, deterministic=True)[0]))
        if term or trunc:
            break


def test_strip_snapshot_json_handles_nonfinite_and_malformed():
    lib = eval_amx._load_eval_lib()  # noqa: SLF001
    if lib is None:
        pytest.skip("v3_eval_amx requires macOS arm64 + clang++")
    sample = json.dumps({
        "sim": {"last_score": {"total": {"$f": "inf"}, "mult": {"$f": "nan"}}},
        "game": {"dollars": 12},
        "areas": {"jokers": [], "deck": [{"big": 12345}]},
        "rng": {"state": 99},
    }).encode("utf-8")
    buf = ctypes.create_string_buffer(len(sample) + 64)
    has_f = ctypes.c_int32(0)
    out_len = lib.strip_snapshot_json(sample, len(sample), buf, len(buf), ctypes.byref(has_f))
    assert out_len > 0 and has_f.value == 1
    parsed = ne.from_json(json.loads(ctypes.string_at(buf, out_len)))
    assert math.isinf(parsed["sim"]["last_score"]["total"])
    assert math.isnan(parsed["sim"]["last_score"]["mult"])
    assert "rng" not in parsed and "deck" not in parsed["areas"]

    # Trailing garbage must be rejected (-1) so caller falls back to standard json.loads
    bad = b'{"game":{}} trailing'
    assert lib.strip_snapshot_json(bad, len(bad), buf, len(buf), ctypes.byref(has_f)) == -1


def test_dagger_watch_fast_obs_guard_and_fallback():
    """MechanicsWrapper._dagger_watch skips snapshots when obs proves no Ceremonial Dagger is in jokers[:-1],
    and falls back to snapshot when Dagger, face-down joker, or >=8 jokers are present."""
    from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id
    from native_eval import FactoredAction

    class FakeCache:
        def __init__(self, jokers):
            self.state = object()
            self.calls = 0
            self._jokers = jokers
            self.game = self

        def to_dict(self):
            self.calls += 1
            return {"areas": {"jokers": self._jokers}}

    class FakeRW:
        def __init__(self, jokers):
            self.action_table = [FactoredAction(ve.SELECT_BLIND, None, None)]
            self.cache = FakeCache(jokers)

    dagger_id = center_key_id(ve.DAGGER)
    other_id = 1 if dagger_id != 1 else 2

    import gymnasium as gym

    class _DummyEnv(gym.Env):
        pass

    # Case 1: 1 joker -> < 2 jokers, no right neighbour possible -> skips snapshot
    mech = ve.MechanicsWrapper(_DummyEnv())
    rw = FakeRW([{"center": ve.DAGGER, "sort_id": 1}])
    mech._obs = {"entity_counts": np.array([0, 1, 0, 0, 0], dtype=np.float32), "joker": np.zeros((8, 15), dtype=np.float32)}  # noqa: SLF001
    assert mech._dagger_watch(rw, 0) == {} and rw.cache.calls == 0  # noqa: SLF001

    # Case 2: 3 face-up non-dagger jokers -> skips snapshot
    rw2 = FakeRW([{"center": "j_joker", "sort_id": i} for i in range(3)])
    jk = np.zeros((8, 15), dtype=np.float32)
    jk[:3, 0] = other_id / NUM_CENTER_KEYS
    mech._obs = {"entity_counts": np.array([0, 3, 0, 0, 0], dtype=np.float32), "joker": jk}  # noqa: SLF001
    assert mech._dagger_watch(rw2, 0) == {} and rw2.cache.calls == 0  # noqa: SLF001

    # Case 3: Dagger in slot 0 with right neighbour in slot 1 -> falls back to snapshot and captures neighbour
    rw3 = FakeRW([{"center": ve.DAGGER, "sort_id": 10}, {"center": "j_joker", "sort_id": 20}])
    jk3 = np.zeros((8, 15), dtype=np.float32)
    jk3[0, 0] = dagger_id / NUM_CENTER_KEYS
    jk3[1, 0] = other_id / NUM_CENTER_KEYS
    mech._obs = {"entity_counts": np.array([0, 2, 0, 0, 0], dtype=np.float32), "joker": jk3}  # noqa: SLF001
    assert mech._dagger_watch(rw3, 0) == {20: "j_joker"} and rw3.cache.calls == 1  # noqa: SLF001

    # Case 4: Face-down joker (kid == 0) in slot 0 -> falls back to snapshot conservatively
    rw4 = FakeRW([{"center": ve.DAGGER, "sort_id": 10}, {"center": "j_blueprint", "sort_id": 21}])
    jk4 = np.zeros((8, 15), dtype=np.float32)
    jk4[0, 0] = 0.0
    jk4[1, 0] = other_id / NUM_CENTER_KEYS
    mech._obs = {"entity_counts": np.array([0, 2, 0, 0, 0], dtype=np.float32), "joker": jk4}  # noqa: SLF001
    assert mech._dagger_watch(rw4, 0) == {21: "j_blueprint"} and rw4.cache.calls == 1  # noqa: SLF001

    # Case 5: >= 8 jokers (entity_counts saturated at obs cap) -> falls back to snapshot conservatively
    jokers9 = [{"center": "j_joker", "sort_id": i} for i in range(7)] + [
        {"center": ve.DAGGER, "sort_id": 77}, {"center": "j_brainstorm", "sort_id": 88}
    ]
    rw5 = FakeRW(jokers9)
    jk5 = np.zeros((8, 15), dtype=np.float32)
    jk5[:, 0] = other_id / NUM_CENTER_KEYS
    mech._obs = {"entity_counts": np.array([0, 8, 0, 0, 0], dtype=np.float32), "joker": jk5}  # noqa: SLF001
    assert mech._dagger_watch(rw5, 0) == {88: "j_brainstorm"} and rw5.cache.calls == 1  # noqa: SLF001


def test_batched_eval_exact_parity_and_crash_resume(tmp_path, monkeypatch):
    """20 real deals: fast batched multi-worker eval matches canonical B=1 CPU model.predict byte-for-byte,
    and mid-panel crash-resume (including out-of-order cached seeds) produces an identical final results.json."""
    n = 20
    model_path = driver_copy(tmp_path / "runs", "perf_s1")
    specs = ve.copy_specs([model_path])
    monkeypatch.setitem(ve.BLOCKS, "PERF_TEST", TEST_DEAL_OFFSET)

    # 1. Canonical baseline reference (ne.make_env + model.predict, B=1)
    model = u.driver()
    flags = specs[0]["flags"]
    env, rec, mech, jo = v3_play.reader_stack(ne.make_env(**flags), "canon", joker_order=True)
    ident = v3_play.identity(str(model_path.resolve()), flags, "v3", True)
    ref_rows, ref_ev, ref_hev = [], [], []
    ref_extra = {k: [] for k in v3_play.GAME_STREAMS}
    for seed in range(TEST_DEAL_OFFSET, TEST_DEAL_OFFSET + n):
        ev = []
        env.events = []
        row = v3_play.play_game(env, model, seed, ev, actor=None)
        got = {**rec.streams(), "af_changes": [], "af_sales": [], "mech": [mech.game_row(seed)],
               "joker_order": list(jo.rows)}
        ref_rows.append(row)
        ref_ev += ev
        ref_hev += env.events
        for k in ref_extra:
            ref_extra[k] += got[k]
    ref_res = {"agent": "perf_s1", "arm": v3_play.ARM, "model": str(model_path.resolve()), "identity": ident,
               "rows": ref_rows, "events": ref_ev, "hand_events": ref_hev, "offers": [], "offer_log": False,
               "ao_log": [], "lh_log": [], **ref_extra, "seconds": 0.0}
    ref_data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": TEST_DEAL_OFFSET, "n": n, "block": "PERF_TEST",
                "results": v3_play.merge_chunks([ref_res])}

    # 2. Fast batched 2-worker run
    out_fast = tmp_path / "out_fast"
    fast_data = ve.play(specs, "PERF_TEST", n, out_fast, workers=2, worker_threads=1, chunks=2,
                        mp_context=mp.get_context("spawn"), joker_order=True, batch_size=8)
    assert json.dumps(_strip_seconds(fast_data), sort_keys=True) == json.dumps(_strip_seconds(ref_data), sort_keys=True)
    assert json.dumps(ve.summarize(fast_data), sort_keys=True) == json.dumps(ve.summarize(ref_data), sort_keys=True)
    assert ao_check.failures(fast_data) == []

    # 3. Crash-resume test: copy half the lines from part0 (deliberately out of deal order) and none from part1,
    # then resume into that directory and verify identical final results.json and no duplicate lines.
    out_resume = tmp_path / "out_resume"
    (out_resume / "ckpt").mkdir(parents=True)
    (out_resume / "v3_eval.json").write_text((out_fast / "v3_eval.json").read_text())
    p0_name = "perf_s1_V3_part0of2.jsonl"
    p0_lines = [ln for ln in (out_fast / "ckpt" / p0_name).read_text().splitlines() if ln.strip()]
    partial = [p0_lines[i] for i in (4, 1, 7, 0)]  # out-of-order subset mimicking mid-batch crash
    (out_resume / "ckpt" / p0_name).write_text("\n".join(partial) + "\n")

    resumed_data = ve.play(specs, "PERF_TEST", n, out_resume, workers=2, worker_threads=1, chunks=2,
                           mp_context=mp.get_context("spawn"), joker_order=True, batch_size=8)
    assert json.dumps(resumed_data and _strip_seconds(resumed_data), sort_keys=True) == json.dumps(_strip_seconds(ref_data), sort_keys=True)
    p0_after = [ln for ln in (out_resume / "ckpt" / p0_name).read_text().splitlines() if ln.strip()]
    assert len(p0_after) == len(p0_lines)
    assert sorted(json.loads(ln)["row"]["seed"] for ln in p0_after) == list(range(TEST_DEAL_OFFSET, TEST_DEAL_OFFSET + 10))

    # 4. Regression test for Astra review blocker 3: a fully cached restart of a batched run must NOT double-count
    # overlapping slot lifetimes in `seconds`.
    cached_again = ve.play(specs, "PERF_TEST", n, out_fast, workers=2, worker_threads=1, chunks=2,
                           mp_context=mp.get_context("spawn"), joker_order=True, batch_size=8)
    fresh_sec = fast_data["results"][0]["seconds"]
    cached_sec = cached_again["results"][0]["seconds"]
    # Non-overlapping checkpoint intervals sum to <= fresh worker elapsed time (with small tolerance for setup overhead)
    assert cached_sec <= fresh_sec * 1.15 + 0.5, f"double-counted seconds: fresh={fresh_sec:.3f}s cached={cached_sec:.3f}s"


def test_fast_amx_trunk_shop_and_batch_invariance():
    """Opt-in --fast-amx (C++ AMX policy_net + shop_head + non-shop head) matches canonical CPU model.predict
    across shop and non-shop decisions, is strictly batch-size invariant, and falls back on edge cases."""
    if not eval_amx.amx_eval_available():
        pytest.skip("AMX eval dylib not built on this host")
    model = u.driver()
    actor = eval_amx.AMXEvalActor(model, fast_amx=True)
    env = ne.make_env(**u.scoring_flags())

    samples = []
    saw_shop = False
    saw_nonshop = False
    for deal in range(TEST_DEAL_OFFSET, TEST_DEAL_OFFSET + 6):
        obs, _ = env.reset(seed=deal)
        done = False
        steps = 0
        while not done and steps < 60:
            mask = env.action_masks()
            a_ref = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            a_fast = actor.predict_one(obs, mask)
            assert a_fast == a_ref, f"fast-amx mismatch at deal={deal} step={steps}: {a_fast} != {a_ref}"
            if obs["global"][3] > 0.5 or obs["global"][4] > 0.5:
                saw_shop = True
            else:
                saw_nonshop = True
            if len(samples) < 8:
                samples.append(({k: v.copy() for k, v in obs.items()}, mask.copy(), a_ref))
            obs, _, term, trunc, _ = env.step(a_ref)
            done = term or trunc
            steps += 1
    assert saw_nonshop and saw_shop, f"expected both phases (shop={saw_shop}, nonshop={saw_nonshop})"

    # Batch-size invariance: predict_batch matches predict_one identically
    batch_acts = actor.predict_batch([s[0] for s in samples], [s[1] for s in samples])
    assert batch_acts == [s[2] for s in samples]

    # Nonzero menu tail triggers fallback cleanly
    obs0, mask0, a0 = samples[0]
    bad_tail = {k: v.copy() for k, v in obs0.items()}
    bad_tail[actor.menu_keys[0]][500] = 1.0
    fb_before = actor.fallback_count
    assert actor.predict_one(bad_tail, mask0) == int(model.predict(bad_tail, action_masks=mask0, deterministic=True)[0])
    assert actor.fallback_count == fb_before + 1

    # Unpopulated legal action in shop triggers fallback cleanly
    shop_obs = {k: v.copy() for k, v in obs0.items()}
    shop_obs["global"][:] = 0.0
    shop_obs["global"][3] = 1.0
    shop_obs["shop_refs"][:] = 0.0
    shop_obs["shop_refs"][0, 0] = 1.0
    shop_mask = np.zeros(2304, dtype=bool)
    shop_mask[0] = True
    shop_mask[5] = True  # legal but unpopulated -> must fall back
    fb_before = actor.fallback_count
    assert actor.predict_one(shop_obs, shop_mask) == int(model.predict(shop_obs, action_masks=shop_mask, deterministic=True)[0])
    assert actor.fallback_count == fb_before + 1


def test_fast_amx_end_to_end_play_parity(tmp_path, monkeypatch):
    """End-to-end v3_eval.play(..., fast_amx=True) produces byte-for-byte identical results.json & summary.json."""
    if not eval_amx.amx_eval_available():
        pytest.skip("AMX eval dylib not built on this host")
    n = 10
    model_path = driver_copy(tmp_path / "runs", "fastamx_s1")
    specs = ve.copy_specs([model_path])
    monkeypatch.setitem(ve.BLOCKS, "FAST_AMX_TEST", TEST_DEAL_OFFSET)

    ref = ve.play(specs, "FAST_AMX_TEST", n, tmp_path / "out_default", workers=2, worker_threads=1, chunks=2,
                  mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=False)
    fast = ve.play(specs, "FAST_AMX_TEST", n, tmp_path / "out_fast_amx", workers=2, worker_threads=1, chunks=2,
                   mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=True)
    assert json.dumps(_strip_seconds(fast), sort_keys=True) == json.dumps(_strip_seconds(ref), sort_keys=True)
    assert json.dumps(ve.summarize(fast), sort_keys=True) == json.dumps(ve.summarize(ref), sort_keys=True)
    assert ao_check.failures(fast) == []


def test_lazy_snap_dict_bool_avoids_expand():
    """bool(d['areas']) (used by blind_recorder.board) must not trigger full 47 KB JSON expansion when kept keys exist."""
    raw = json.dumps({"game": {"dollars": 4}, "areas": {"jokers": [], "deck": [1, 2, 3]}})
    d = eval_amx._LazySnapDict({"game": {"dollars": 4}, "areas": {"jokers": []}}, raw)  # noqa: SLF001
    assert bool(d) is True
    assert bool(d["areas"]) is True
    assert d._expanded is False  # noqa: SLF001
    # Empty kept areas dict must still expand to check for stripped area keys like deck
    raw_only_deck = json.dumps({"game": {"dollars": 4}, "areas": {"deck": [1]}})
    d2 = eval_amx._LazySnapDict({"game": {"dollars": 4}, "areas": {}}, raw_only_deck)  # noqa: SLF001
    assert bool(d2["areas"]) is True
    assert d2._expanded is True  # noqa: SLF001


def test_fast_amx_cross_mode_resume_refused_and_same_mode_resumes(tmp_path, monkeypatch):
    """Astra Round 4 regression: v3_eval.json and checkpoint JSONL lines pin fast_amx mode so cross-mode resumes
    are refused in both directions while same-mode restarts resume cleanly."""
    if not eval_amx.amx_eval_available():
        pytest.skip("AMX eval dylib not built on this host")
    model_path = driver_copy(tmp_path / "runs", "modepin_s1")
    specs = ve.copy_specs([model_path])
    monkeypatch.setitem(ve.BLOCKS, "MODEPIN_TEST", TEST_DEAL_OFFSET)

    # 1. Start with fast_amx=True (n=2): v3_eval.json and ckpt lines both mark fast_amx=True
    out_fast = tmp_path / "out_fast"
    ve.play(specs, "MODEPIN_TEST", 2, out_fast, workers=1, worker_threads=1, chunks=1,
            mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=True)
    assert json.loads((out_fast / "v3_eval.json").read_text()).get("fast_amx") is True
    ckpt_fast = out_fast / "ckpt" / "modepin_s1_V3.jsonl"
    lines_fast = [json.loads(ln) for ln in ckpt_fast.read_text().splitlines() if ln.strip()]
    assert len(lines_fast) == 2 and all(ln.get("fast_amx") is True for ln in lines_fast)

    # Cross-mode restart (fast_amx=True -> False) refused at v3_eval.play AND at v3_play.run_job directly
    with pytest.raises(SystemExit, match="pins another evaluation"):
        ve.play(specs, "MODEPIN_TEST", 2, out_fast, workers=1, worker_threads=1, chunks=1,
                mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=False)
    src_def = {**{k: specs[0][k] for k in ("model", "flags", "trained_obs_version")},
               "joker_order": True, "batch_size": 1, "fast_amx": False}
    with pytest.raises(SystemExit, match="another inference mode"):
        v3_play.run_job(("modepin_s1", 2, TEST_DEAL_OFFSET), str(out_fast / "ckpt"), "", src_def)

    # Same-mode restart (fast_amx=True -> True) resumes cleanly without duplicating lines
    res_same = ve.play(specs, "MODEPIN_TEST", 2, out_fast, workers=1, worker_threads=1, chunks=1,
                       mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=True)
    assert len(res_same["results"][0]["rows"]) == 2
    assert len([ln for ln in ckpt_fast.read_text().splitlines() if ln.strip()]) == 2

    # 2. Start with fast_amx=False (default): v3_eval.json and ckpt lines omit fast_amx
    out_def = tmp_path / "out_def"
    ve.play(specs, "MODEPIN_TEST", 2, out_def, workers=1, worker_threads=1, chunks=1,
            mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=False)
    assert "fast_amx" not in json.loads((out_def / "v3_eval.json").read_text())

    # Cross-mode restart (fast_amx=False -> True) refused at v3_eval.play AND at v3_play.run_job directly
    with pytest.raises(SystemExit, match="pins another evaluation"):
        ve.play(specs, "MODEPIN_TEST", 2, out_def, workers=1, worker_threads=1, chunks=1,
                mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=True)
    src_fast = {**{k: specs[0][k] for k in ("model", "flags", "trained_obs_version")},
                "joker_order": True, "batch_size": 1, "fast_amx": True}
    with pytest.raises(SystemExit, match="another inference mode"):
        v3_play.run_job(("modepin_s1", 2, TEST_DEAL_OFFSET), str(out_def / "ckpt"), "", src_fast)

    # Same-mode restart (fast_amx=False -> False) resumes cleanly
    res_def_same = ve.play(specs, "MODEPIN_TEST", 2, out_def, workers=1, worker_threads=1, chunks=1,
                           mp_context=mp.get_context("spawn"), joker_order=True, batch_size=1, fast_amx=False)
    assert len(res_def_same["results"][0]["rows"]) == 2
