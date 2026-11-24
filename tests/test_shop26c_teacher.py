"""shop26 Stage C W2 (notes/decisions/rust_port/shop26/stageC/build/design.md; stageC_prereg.md 4, 5.1, 6; plan 9):
the bank derivation and its pins, the label loader, the OT teacher's loss, batch rule and off switch, and the probe.
Fixtures: three Kk side files of lineage s1 under tests/fixtures/shop26c/out (probe 925554 sale_full, probe 925551
direct, fit 922025 sale_full) and the Kk cells' env flags. Tests on the real out root or the s1 parent skip when absent."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop26_bank as bank  # noqa: E402

FIX = ROOT / "tests/fixtures/shop26c"
OUT = FIX / "out"
FLAGS = json.loads((FIX / "flags.json").read_text())
REAL_OUT = bank.DEFAULT_OUT_ROOT
PARENT = ROOT / "runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip"


def _row(split: str, deal: int) -> dict:
    return next(r for r in bank.manifests()[split] if r["deal"] == deal and r["lineage"] == "s1")


# ------------------------------------------------------------------------------------------------ bank
def test_derivation_reproduces_the_pinned_manifests_byte_for_byte():
    m = bank.manifests()
    for split, name in (("fit", "bank_fit_manifest.json"), ("probe", "bank_probe_manifest.json")):
        frozen = (bank.LISTING.parent / name).read_bytes()
        assert bank.derive(json.loads(bank.LISTING.read_bytes()))[split] == frozen
        assert bank.sha256(frozen) == bank.MANIFEST_SHA256[split] == m["sha256"][split]
    assert (len(m["fit"]), len(m["probe"])) == (478, 153)
    assert bank.blueprint_counts(m["fit"], m["probe"]) == bank.FROZEN


def test_bank_refuses_a_tampered_listing(tmp_path, monkeypatch):
    listing = json.loads(bank.LISTING.read_bytes())
    flip = next(x for x in listing if x["split"] == "fit" and x["copier"] == bank.BLUEPRINT and not x["live"]
                and x["pair_valid"] and x["recorded_in"] and x["ao1_same"])
    flip["live"] = flip["same_target"] = True                     # one more firing would enter the fit manifest
    bad = tmp_path / "listing.json"
    bad.write_text(json.dumps(listing, indent=0))
    with pytest.raises(SystemExit, match="listing"):
        bank.manifests(bad)
    monkeypatch.setattr(bank, "LISTING_SHA256", bank.sha256(bad.read_bytes()))   # past the listing pin: the derived pin
    with pytest.raises(SystemExit, match="derived fit manifest"):
        bank.manifests(bad)


def test_bank_refuses_a_missed_floor(monkeypatch):
    monkeypatch.setattr(bank, "FLOORS", (40, 20, 22))             # s1 has 21 full-board probe paths
    with pytest.raises(SystemExit, match="s1 misses a floor"):
        bank.manifests()


def test_loader_checks_and_shapes_on_fixtures():
    sale, buy = bank.firing_labels(_row("probe", 925554), OUT, "probe", keep_state=True)
    assert (sale["kind"], buy["kind"], sale["dtype"], buy["dtype"]) == ("sale", "buy", "sale", "buy")
    assert sale["mask"].shape == (bank.MASK_LEN,) and sale["mask"][sale["row"]] and buy["mask"][buy["row"]]
    assert sale["obs"]["joker"].shape == (5, 15) and sale["obs"]["shop_actions"].shape == (32, 62)
    (direct,) = bank.firing_labels(_row("probe", 925551), OUT, "probe")
    assert direct["dtype"] == "direct" and direct["kind"] == "buy"
    fit = bank.firing_labels(_row("fit", 922025), OUT, "fit")
    assert [x["kind"] for x in fit] == ["sale", "buy"] and all(x["copier"] == bank.BLUEPRINT for x in fit)
    with pytest.raises(SystemExit, match="outside the fit block"):  # a probe deal never loads as a fitting label
        bank.firing_labels(_row("probe", 925554), OUT, "fit")
    with pytest.raises(SystemExit, match="does not match type"):
        bank.firing_labels({**_row("probe", 925554), "type": "direct"}, OUT, "probe")


def test_loader_refuses_a_changed_observation(tmp_path):
    import gzip
    row = _row("probe", 925554)
    x = json.loads(gzip.open(OUT / row["file"], "rt").read())
    x["labels"][1]["obs"]["joker"]["data"][0][0] += 0.5
    p = tmp_path / row["file"]
    p.parent.mkdir(parents=True)
    p.write_bytes(gzip.compress(json.dumps(x).encode()))
    with pytest.raises(SystemExit, match="observation sha256"):
        bank.firing_labels(row, tmp_path, "probe")


@pytest.mark.skipif(not REAL_OUT.exists(), reason="the Kk out root is not on this machine")
def test_real_bank_label_counts():
    want = {"s1": (276, 77, 62), "s2": (344, 95, 83), "s3": (278, 94, 86)}
    for lin, (n, bp_buy, bp_sale) in want.items():
        labels = bank.load(REAL_OUT, lin)["labels"]
        s = bank.summary(labels)
        assert (s["labels"], s["blueprint_buy"], s["blueprint_sale"]) == (n, bp_buy, bp_sale), lin
        assert all(bank.DEALS["fit"][0] <= x["deal"] <= bank.DEALS["fit"][1] for x in labels)


# ------------------------------------------------------------------------------------------------ teacher
import shop_teacher as st  # noqa: E402


def _fixture_labels() -> list[dict]:
    return (bank.firing_labels(_row("fit", 922025), OUT, "fit") + bank.firing_labels(_row("probe", 925554), OUT, "probe")
            + bank.firing_labels(_row("probe", 925551), OUT, "probe"))


def _manifest_labels(lineage: str) -> tuple[np.ndarray, np.ndarray]:
    """The fit manifest's labels in the loader's order (a direct firing is one buy row, a sale firing a sale and a
    buy row): copier and kind only, no side files."""
    copier, kind = [], []
    for r in bank.manifests()["fit"]:
        if r["lineage"] == lineage:
            for k in (["buy"] if r["type"] == "direct" else ["sale", "buy"]):
                copier.append(r["copier"])
                kind.append(k)
    return np.array(copier), np.array(kind)


@pytest.mark.parametrize("which", [0, 1])                     # the sale label, then the buy label
def test_masked_ce_and_its_gradient_on_saved_labels(which):
    import torch as th
    from sb3_contrib.common.maskable.distributions import MaskableCategorical
    lab = bank.firing_labels(_row("fit", 922025), OUT, "fit")[which]
    assert lab["kind"] == ("sale", "buy")[which]
    raw = th.randn(1, bank.MASK_LEN, generator=th.Generator().manual_seed(which), requires_grad=True)
    dist = MaskableCategorical(logits=raw)
    dist.apply_masking(lab["mask"][None])
    loss = st.shop_ce(dist.logits, th.tensor([lab["row"]])).sum()
    loss.backward()
    z = raw.detach().numpy()[0]
    legal = lab["mask"]
    p = np.where(legal, np.exp(z - z[legal].max()), 0.0)
    p /= p.sum()
    assert np.isclose(loss.item(), -np.log(p[lab["row"]]), atol=1e-4)
    want = p.copy()
    want[lab["row"]] -= 1.0                                   # d CE / d logit = softmax over the mask - one-hot
    assert np.allclose(raw.grad.numpy()[0], want, atol=1e-5)
    assert np.abs(raw.grad.numpy()[0][~legal]).max() < 1e-6   # masked rows: no gradient (float32 rounding only)
    assert legal.sum() > 2                                    # NextRound and other rows compete with the label


@pytest.mark.skipif(not PARENT.exists(), reason="shop13c_s1 final not copied into runs/")
def test_masked_ce_through_the_parent_policy():
    import torch as th
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(PARENT), device="cpu")
    data = bank.stack(bank.firing_labels(_row("fit", 922025), OUT, "fit"))
    st.check_spaces(model, data)
    pol = model.policy
    for i in range(2):                                        # sale, then buy
        pol.zero_grad()
        obs, mask = st.tensors(pol.device, data, np.array([i]))
        dist = pol.get_distribution(obs, action_masks=mask)
        ce = st.shop_ce(dist.distribution.logits, th.as_tensor(data["label"][[i]]))
        ce.sum().backward()
        assert np.isclose(ce.item(), -np.log(dist.distribution.probs[0, data["label"][i]].item()), rtol=1e-4)
        assert ce.item() > 0 and np.isfinite(ce.item())
        head = sum(float(q.grad.abs().sum()) for q in pol.head_parameters() if q.grad is not None)
        assert head > 0, data["kind"][i]                      # the shop head learns from a shop label


@pytest.mark.parametrize("lineage", ["s1", "s2", "s3"])
def test_batch_composition_on_the_fit_manifest(lineage):
    copier, kind = _manifest_labels(lineage)
    n = len(copier)
    assert n == {"s1": 276, "s2": 344, "s3": 278}[lineage]
    seed = 80 + int(lineage[1])                               # C1's PPO seed K + 80
    seen = set()
    for u in range(1, st.LAST_UPDATE + 1):
        idx = st.batch_indices(copier, kind, seed, u)
        c = st.composition(copier, kind, idx)
        assert len(set(idx.tolist())) == len(idx) == min(256, n)                  # without replacement
        assert c["blueprint"] * 2 >= c["n"] and c["blueprint_sale"] >= 1 and c["blueprint_buy"] >= 1
        assert np.array_equal(idx, st.batch_indices(copier, kind, seed, u))      # a fixed seeded order
        seen.update(idx.tolist())
    assert seen == set(range(n))                              # every label is fitted over the schedule
    assert not np.array_equal(st.batch_indices(copier, kind, seed, 1), st.batch_indices(copier, kind, seed, 2))


def test_batch_repair_is_minimal():
    """Only what is short changes: a batch the seeded order already satisfies is its first b rows."""
    copier = np.array([bank.BLUEPRINT] * 6 + [bank.BRAINSTORM] * 6)
    kind = np.array(["sale", "buy"] * 6)
    for u in range(1, 40):
        order = np.random.default_rng([st.TAG, 3, u]).permutation(12)
        idx = st.batch_indices(copier, kind, 3, u, size=6)
        first = np.sort(order[:6])
        c = st.composition(copier, kind, first)
        if c["blueprint"] >= 3 and c["blueprint_sale"] and c["blueprint_buy"]:
            assert np.array_equal(idx, first)
        else:
            assert len(set(idx) - set(first)) == len(set(first) - set(idx)) > 0
            assert st.composition(copier, kind, idx)["blueprint"] >= 3


def _label_env(obs: dict):
    """A tiny env with the labels' observation space and 640 actions (every row legal): enough for MaskablePPO.learn."""
    import gymnasium as gym

    class Env(gym.Env):
        observation_space = gym.spaces.Dict({k: gym.spaces.Box(-np.inf, np.inf, v.shape, np.float32)
                                             for k, v in obs.items()})
        action_space = gym.spaces.Discrete(bank.MASK_LEN)

        def reset(self, seed=None, options=None):
            super().reset(seed=seed)
            self.t = 0
            return obs, {}

        def step(self, a):
            self.t += 1
            return obs, 0.0, self.t >= 4, False, {}

        def action_masks(self):
            return np.ones(bank.MASK_LEN, dtype=bool)

    return Env()


def _tiny_model(labels):
    from sb3_contrib import MaskablePPO
    return MaskablePPO("MultiInputPolicy", _label_env(labels[0]["obs"]), n_steps=8, batch_size=8, n_epochs=1, seed=0,
                       device="cpu", policy_kwargs={"net_arch": [8]})


def _adam_steps(model) -> int:
    q = next(iter(model.policy.parameters()))
    return int(model.policy.optimizer.state[q]["step"])


def test_teacher_steps_through_update_195_and_never_after(tmp_path):
    labels = _fixture_labels()
    model = _tiny_model(labels)
    log = tmp_path / "shop_teacher.jsonl"
    st.hook(model, bank.stack(labels), seed=81, log_path=log)
    st._TEACHERS[id(model)]["update"] = st.LAST_UPDATE - 2    # as if 193 updates had run
    model.learn(4 * 8)                                        # updates 194, 195, 196, 197
    rows = [json.loads(x) for x in log.read_text().splitlines()]
    assert [r["update"] for r in rows] == [194, 195, 196]
    assert all("ce" in r for r in rows[:2]) and rows[2]["teacher"] == "off"
    assert rows[1]["batch"]["n"] == 5 and rows[1]["agree"]["copier"]["blueprint"] is not None
    assert set(rows[1]["agree"]["dtype"]) == {"direct", "sale", "buy"} and set(rows[1]["agree"]["ante"]) == {"1-2", "3-8"}
    assert _adam_steps(model) == 4 + 2                       # 4 PPO minibatch steps + teacher steps at 194 and 195 only
    assert st._TEACHERS[id(model)]["update"] == 197
    with pytest.raises(RuntimeError):
        st.hook(model, bank.stack(labels), seed=81, log_path=log)


def test_trainer_flags():
    import train_ppo_baseline as tp
    p = tp.build_parser()
    plain = p.parse_args(["--native", "--init-from", "m.zip"])
    assert not any(k.startswith("shop_teacher") for k in vars(plain))      # absent: args and manifests unchanged
    ok = ["--init-from", "m.zip", "--shop-teacher", "OUT", "--shop-teacher-lineage", "s2"]
    a = p.parse_args(ok)
    tp.check_args(p, a)
    assert (a.shop_teacher, a.shop_teacher_lineage) == ("OUT", "s2")
    for bad in (["--init-from", "m.zip", "--shop-teacher", "OUT"],                          # lineage missing
                ["--resume", "m.zip", "--shop-teacher", "OUT", "--shop-teacher-lineage", "s2"],   # never resumes
                ["--shop-teacher", "OUT", "--shop-teacher-lineage", "s2"],                    # needs a parent
                [*ok, "--teacher-labels", "x"]):                                              # one teacher only
        with pytest.raises(SystemExit):
            tp.check_args(p, p.parse_args(bad))


# ------------------------------------------------------------------------------------------------ probe
import shop26_probe as pr  # noqa: E402


def _fixture_paths() -> list:
    return [(r, bank.firing_labels(r, OUT, "probe", keep_state=True)) for r in (_row("probe", 925554), _row("probe", 925551))]


def test_saved_state_check_on_a_fixture_path():
    f = _fixture_paths()
    assert pr.saved_state_check(FLAGS, f) == {"labels": 3, "sale_paths": 1, "ok": True}


@pytest.mark.parametrize("what", ["table", "mask", "obs_sha", "buy_state"])
def test_saved_state_check_fails_on_any_mismatch(what):
    import copy
    f = copy.deepcopy(_fixture_paths()[:1])
    sale, buy = f[0][1]
    if what == "table":
        sale["table"][0], sale["table"][1] = sale["table"][1], sale["table"][0]
    elif what == "mask":
        sale["mask_true"] = sale["mask_true"][1:]
    elif what == "obs_sha":
        buy["obs_sha"] = "0" * 64
    else:                                                     # the sale step does not reach the saved buy counters
        buy["rebuild"] = {**buy["rebuild"], "agent_steps": buy["rebuild"]["agent_steps"] + 1}
    with pytest.raises(SystemExit, match="saved-state check" + (".*does not reach" if what == "buy_state" else "")):
        pr.saved_state_check(FLAGS, f)


def test_probe_path_probability_on_a_fixture_path():
    import torch as th
    f = _fixture_paths()
    model = _tiny_model([lab for _, labs in f for lab in labs])
    pol = model.policy
    pol.set_training_mode(False)
    rows = pr.path_probabilities(pol, f)
    assert [r["group"] for r in rows] == ["blueprint_sale_full", "blueprint_direct"]
    for (row, labs), r in zip(f, rows):
        want = []
        for lab in labs:                                      # P(row | saved obs, saved mask), one label at a time
            obs = {k: th.as_tensor(v[None]) for k, v in lab["obs"].items()}
            with th.no_grad():
                logit = pol.get_distribution(obs).distribution.logits[0].numpy()
            q = np.where(lab["mask"], np.exp(logit - logit[lab["mask"]].max()), 0.0)
            want.append(q[lab["row"]] / q.sum())
        assert np.allclose(r["steps"], want, rtol=1e-4) and np.isclose(r["p"], np.prod(want), rtol=1e-4)
    s = pr.summarise(rows)
    assert s["blueprint_sale_full"]["n"] == 1 and np.isclose(s["blueprint_sale_full"]["median"], rows[0]["p"])
    assert s["brainstorm"] == {"n": 0, "median": None, "median_log10": None}


def test_sol_r3_f2_the_trainer_records_each_artifact_at_its_save(tmp_path):
    """Sol code review r3 finding 2: the real milestone callback and final save write the artifact lines that the lane
    (its EVIDENCE_PY, run here from the lane script's own text) and the admission (shop26_stage_c.read_ledger) read;
    off the Stage C layer (no ledger) nothing is written."""
    import hashlib
    import re
    import subprocess
    import shop26_stage_c as sc
    import train_ppo_baseline as tp
    model = _tiny_model(_fixture_labels())                    # rollout 8 steps (n_steps 8, 1 env)
    run = tmp_path / "shop26cot_s1"
    (run / "ckpt").mkdir(parents=True)
    model.learn(32, callback=[tp.milestone_callback(run / "ckpt", 0, every=16, ledger=run.name)])
    (run / "shop_teacher.jsonl").write_text('{"update": 1}\n')
    tp.save_final(model, run, ledger=run.name)
    files = ["ckpt/ppo_16_steps.zip", "ckpt/ppo_16_steps.json", "ckpt/ppo_32_steps.zip", "ckpt/ppo_32_steps.json",
             "final.zip", "shop_teacher.jsonl"]
    assert sc.read_ledger(run, run.name) == {f: hashlib.sha256((run / f).read_bytes()).hexdigest() for f in files}
    assert sc.read_ledger(run, "shop26co_s1") is None
    code = re.search(r"^EVIDENCE_PY='(.*?)'$", (ROOT / "scripts/shop26c_mac_lanes.sh").read_text(), re.M | re.S).group(1)
    (tmp_path / "gates").mkdir()
    lane = [sys.executable, "-c", code, str(run), str(tmp_path / "gates")]
    assert subprocess.run([*lane, run.name, "1"], capture_output=True, text=True).returncode == 0
    (run / "final.zip").write_bytes((run / "final.zip").read_bytes() + b" ")        # replaced after its save
    r = subprocess.run([*lane, run.name, "1"], capture_output=True, text=True)
    assert r.returncode == 1 and "final.zip" in r.stdout
    plain = tmp_path / "plain"
    (plain / "ckpt").mkdir(parents=True)
    model.learn(16, callback=[tp.milestone_callback(plain / "ckpt", 0, every=16)])
    tp.save_final(model, plain)
    assert (plain / "final.zip").is_file() and not (plain / tp.ARTIFACT_LEDGER).exists()


def test_gate_lines():
    assert pr.took_line(0.05) and not pr.took_line(0.0499)
    assert pr.stayed_line(0.02, 0.002) and not pr.stayed_line(0.02, 0.0021) and not pr.stayed_line(0.009, 0.0)


def test_checkpoint_bound_to_its_sidecar(tmp_path):
    """A milestone file written by the trainer's own milestone_callback, and final.zip, bound to their update counts."""
    import train_ppo_baseline as tp
    model = _tiny_model(_fixture_labels())                    # rollout 8 steps (n_steps 8, 1 env)
    run = tmp_path / "run"
    (run / "ckpt").mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"milestone_anchor": 0, "args": {"n_steps": 8, "n_envs": 1}}))
    model.learn(32, callback=[tp.milestone_callback(run / "ckpt", 0, every=20),
                              tp.milestone_callback(run / "ckpt", 0, every=16)])
    model.save(str(run / "final"))
    b = pr.bound_updates(run / "ckpt/ppo_20_steps.zip")       # saved 4 steps into rollout 3: after update 2
    assert (b["completed_updates"], b["num_timesteps"], b["source"]) == (2, 20, "sidecar")
    b = pr.bound_updates(run / "ckpt/ppo_16_steps.zip")       # saved on rollout 2's last step: after update 1
    assert (b["completed_updates"], b["num_timesteps"]) == (1, 16)
    assert pr.bound_updates(run / "final.zip")["completed_updates"] == 4
    (run / "shop_teacher.jsonl").write_text(json.dumps({"update": 2, "num_timesteps": 24}) + "\n")
    with pytest.raises(SystemExit, match="shop_teacher.jsonl"):
        pr.bound_updates(run / "ckpt/ppo_20_steps.zip")
    side = run / "ckpt/ppo_20_steps.json"
    s = json.loads(side.read_text())
    s["updates"][-1][0] += 1                                  # a sidecar of other weights
    side.write_text(json.dumps(s))
    with pytest.raises(SystemExit, match="does not bind"):
        pr.bound_updates(run / "ckpt/ppo_20_steps.zip")
