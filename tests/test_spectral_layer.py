"""shop04 Spectral layer (plan sections 2, 9 R1/R4, 10 items 1 and 4): the pure pack-rule selector, the nudge stream,
the recovery sidecar, the rollout contract against MaskablePPO's real buffer (a deterministic fake native vector), and
on the Mac the real module: the disabled layer is the plain vector, a scripted reset is the vector's own autoreset, and
both routes' selectors agree on a shared state. Game seeds 796901+ and prefixes SPLY* only."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import spectral_layer as sl  # noqa: E402

OPEN, PICK, SKIP, NEXT, PLAY, LOSE, SELL = 13, 14, 7, 6, 0, 2, 9


# --------------------------------------------------------------------------- fixtures for the pure selector

def pack_state(kind: str, cards: list[str], legal_picks: list[int] | None = None, choices: int = 1):
    """(snapshot dict, table, mask) of an open pack: one untargeted PickPackCard per card, legal unless excluded."""
    legal = set(range(len(cards)) if legal_picks is None else legal_picks)
    d = {"phase": "pack_opening", "pack": {"kind": kind, "choices_remaining": choices, "return_phase": "shop"},
         "areas": {"pack_cards": [{"center": c} for c in cards], "shop_booster": []},
         "game": {"dollars": 10, "bankrupt_at": 0}}
    table = [(SKIP, None, None), (SELL, 0, None)] + [(PICK, k, None) for k in range(len(cards))]
    mask = np.array([True, True] + [k in legal for k in range(len(cards))])
    return d, table, mask


def shop_state(boosters: list[tuple[str, int]], dollars: int, legal_opens: list[int] | None = None):
    legal = set(range(len(boosters)) if legal_opens is None else legal_opens)
    d = {"phase": "shop", "pack": None, "game": {"dollars": dollars, "bankrupt_at": 0},
         "areas": {"shop_booster": [{"center": k, "costs": {"cost": c}} for k, c in boosters], "pack_cards": []}}
    table = [(NEXT, None, None)] + [(OPEN, k, None) for k in range(len(boosters))]
    mask = np.array([True] + [k in legal for k in range(len(boosters))])
    return d, table, mask


def test_soul_is_taken_from_any_pack_when_legal():
    for kind in ("Spectral", "Arcana", "Celestial"):
        d, t, m = pack_state(kind, ["c_ankh", "c_soul"])
        assert sl.pack_rule(d, t, m) == (t.index((PICK, 1, None)), "soul")


def test_soul_illegal_falls_back_to_the_agent_and_is_reported():
    d, t, m = pack_state("Spectral", ["c_soul", "c_immolate"], legal_picks=[1])
    assert sl.pack_rule(d, t, m) == (None, "soul_illegal")


def test_black_hole_is_taken_from_a_celestial_pack_only():
    d, t, m = pack_state("Celestial", ["c_mars", "c_black_hole", "c_pluto"])
    assert sl.pack_rule(d, t, m) == (t.index((PICK, 1, None)), "black_hole")
    d, t, m = pack_state("Spectral", ["c_black_hole", "c_immolate"])
    assert sl.pack_rule(d, t, m) == (None, "")                    # Black Hole in a Spectral pack: the agent's


def test_black_hole_illegal_in_a_celestial_pack_is_reported():
    d, t, m = pack_state("Celestial", ["c_black_hole", "c_mars"], legal_picks=[1])
    assert sl.pack_rule(d, t, m) == (None, "black_hole_illegal")


def test_soul_and_black_hole_together_take_the_soul():
    d, t, m = pack_state("Spectral", ["c_black_hole", "c_soul"], choices=2)
    assert sl.pack_rule(d, t, m) == (t.index((PICK, 1, None)), "soul")
    d2 = copy.deepcopy(d)                                          # second choice of a mega pack: Soul gone
    d2["areas"]["pack_cards"] = [{"center": "c_black_hole"}]
    t2, m2 = [(SKIP, None, None), (PICK, 0, None)], np.array([True, True])
    assert sl.pack_rule(d2, t2, m2) == (None, "")


def test_no_rule_card_means_no_rule_and_unknown_kinds_fail_loudly():
    d, t, m = pack_state("Buffoon", ["j_joker", "j_jolly"])
    assert sl.pack_rule(d, t, m) == (None, "")
    d, t, m = pack_state("Mystery", ["c_soul"])
    with pytest.raises(ValueError):
        sl.pack_rule(d, t, m)


def test_pack_rule_needs_the_pack_phase():
    d, t, m = shop_state([("p_spectral_normal_1", 4)], 10)
    assert sl.pack_rule(d, t, m) == (None, "")


def test_nudge_opens_the_leftmost_affordable_spectral_pack():
    d, t, m = shop_state([("p_buffoon_normal_1", 4), ("p_spectral_jumbo_1", 6), ("p_spectral_normal_1", 4)], 10)
    assert sl.nudge_choice(d, t, m) == t.index((OPEN, 1, None))
    d, t, m = shop_state([("p_spectral_jumbo_1", 6), ("p_spectral_normal_1", 4)], 5)    # leftmost too dear
    assert sl.nudge_choice(d, t, m) == t.index((OPEN, 1, None))
    d, t, m = shop_state([("p_spectral_normal_1", 4)], 10, legal_opens=[])              # the mask refuses it
    assert sl.nudge_choice(d, t, m) is None
    d, t, m = shop_state([("p_celestial_normal_1", 4)], 10)
    assert sl.nudge_choice(d, t, m) is None


def test_table_entries_from_both_routes_normalise_alike():
    class FA:
        def __init__(self, t, e, c):
            self.action_type, self.entity_target, self.card_target = t, e, c
    assert sl.table_tuples([FA(14, 0, None), FA(14, 1, ()), FA(0, None, (1, 2))]) == [(14, 0, None), (14, 1, None), (0, None, (1, 2))]
    assert sl.table_tuples([[14, 0, None], [0, None, [1, 2]]]) == [(14, 0, None), (0, None, (1, 2))]


# --------------------------------------------------------------------------- nudge stream and sidecar

def test_nudge_draws_are_a_function_of_seed_env_and_episode_only():
    a = [sl.nudge_draw(1, 0, n, 0.25) for n in range(400)]
    assert a == [sl.nudge_draw(1, 0, n, 0.25) for n in range(400)]
    assert a != [sl.nudge_draw(2, 0, n, 0.25) for n in range(400)] and a != [sl.nudge_draw(1, 1, n, 0.25) for n in range(400)]
    assert 0.18 < np.mean(a) < 0.32
    state = np.random.get_state()
    sl.nudge_draw(1, 0, 5, 0.25)
    assert np.random.get_state()[1].tolist() == state[1].tolist()     # no global generator touched
    assert not any(sl.nudge_draw(1, 0, n, 0.0) for n in range(100)) and all(sl.nudge_draw(1, 0, n, 1.0) for n in range(100))


# --------------------------------------------------------------------------- a deterministic fake native vector

class FakeGame:
    """play x3 -> shop (one Spectral booster, $10) -> [nudge opens: pack with The Soul] -> pick -> shop (no booster) ->
    next round -> play ... Only one legal policy action in each phase, so every trajectory is fixed. Rewards:
    play -0.02, open -0.03, pick +0.5, next round 0.0. `term_on_pick`: the pick ends the game (terminated);
    `cap`: the engine's step cap (truncated)."""

    R = {"play": -0.02, "open": -0.03, "pick": 0.5, "next": 0.0, "skip": 0.0}

    def __init__(self, cap=1000, term_on_pick=False):
        self.cap, self.term_on_pick, self.ep = cap, term_on_pick, -1
        self.log = []                                              # (episode, step, kind, action, reward)
        self.reset()

    def reset(self):
        self.ep += 1
        self.phase, self.steps, self.plays, self.booster = "blind_select", 0, 0, True
        self.phase = "play"

    def obs(self):
        pid = {"play": 0, "shop": 1, "pack_opening": 2}[self.phase]
        return {"x": np.array([self.steps / 100, pid / 3, self.ep / 10], dtype=np.float32)}

    def table(self):
        return {"play": [(PLAY, None, None)], "shop": [(NEXT, None, None)] + ([(OPEN, 0, None)] if self.booster else []),
                "pack_opening": [(SKIP, None, None), (PICK, 0, None)]}[self.phase]

    def mask(self, n=4):
        m = np.zeros(n, dtype=bool)
        if self.phase == "pack_opening":
            m[0] = m[1] = True
        else:
            m[0] = True                                           # play, or next round in the shop
            m[1] = self.phase == "shop" and self.booster          # open: legal when on sale (the nudge opens it first)
        return m

    def snapshot(self):
        return {"phase": self.phase, "pack": {"kind": "Spectral"} if self.phase == "pack_opening" else None,
                "game": {"dollars": 10, "bankrupt_at": 0},
                "areas": {"shop_booster": [{"center": "p_spectral_normal_1", "costs": {"cost": 4}}] if self.booster else [],
                          "pack_cards": [{"center": "c_soul"}] if self.phase == "pack_opening" else []}}

    def step(self, a, kind):
        t, e, _ = self.table()[a]
        term = False
        if t == PLAY:
            name = "play"
            self.plays += 1
            if self.plays % 3 == 0:
                self.phase = "shop"
        elif t == NEXT:
            name, self.phase, self.booster = "next", "play", True
        elif t == OPEN:
            name, self.phase, self.booster = "open", "pack_opening", False
        elif t == PICK:
            name, self.phase = "pick", "shop"
            term = self.term_on_pick
        else:
            name, self.phase = "skip", "shop"
        self.steps += 1
        r = self.R[name]
        trunc = self.steps >= self.cap and not term
        self.log.append((self.ep, self.steps, kind, name, r))
        return self.obs(), r, term, trunc, {"run/blinds_beaten": self.plays} if (term or trunc) else {}


class FakeNativeVec(sb3_vec := __import__("stable_baselines3.common.vec_env.base_vec_env", fromlist=["VecEnv"]).VecEnv):
    """The layer's view of a NativeVecEnv: the VecEnv protocol with same-step autoreset, plus phase_of / snapshot_of /
    table_of / mask_of / game_seed_of / step_one_arrays / reset_one_arrays."""

    def __init__(self, games):
        self.games = games
        space = gym.spaces.Dict({"x": gym.spaces.Box(0, 10, (3,), np.float32)})
        super().__init__(len(games), space, gym.spaces.Discrete(4))
        self.policy_actions = []

    def reset(self):
        for g in self.games:
            g.reset()
        return self._stack([g.obs() for g in self.games])

    def _stack(self, rows):
        return {"x": np.stack([r["x"] for r in rows])}

    def step_async(self, actions):
        self.actions = actions

    def step_wait(self):
        rows, rews, dones, infos = [], [], [], []
        self.policy_actions.append([int(a) for a in self.actions])
        for i, g in enumerate(self.games):
            o, r, term, trunc, info = g.step(int(self.actions[i]), "policy")
            info["TimeLimit.truncated"] = trunc and not term
            if term or trunc:
                info["terminal_observation"] = o
                g.reset()
                o = g.obs()
            rows.append(o); rews.append(r); dones.append(term or trunc); infos.append(info)
        return self._stack(rows), np.array(rews, dtype=np.float32), np.array(dones), infos

    def action_masks(self):
        return np.stack([g.mask() for g in self.games])

    def env_method(self, name, *a, indices=None, **k):
        assert name == "action_masks"
        return list(self.action_masks())

    def phase_of(self, i):
        return self.games[i].phase

    def snapshot_of(self, i):
        return self.games[i].snapshot()

    def table_of(self, i):
        return self.games[i].table()

    def mask_of(self, i):
        return self.games[i].mask()

    def game_seed_of(self, i):
        return f"FAKE{i}_{self.games[i].ep}"

    def step_one_arrays(self, i, a, context=None):
        return self.games[i].step(int(a), "script")

    def reset_one_arrays(self, i):
        self.games[i].reset()
        return self.games[i].obs(), {"reset": True}

    def close(self):
        pass

    def get_attr(self, *a, **k):
        return [None] * self.num_envs

    def set_attr(self, *a, **k):
        pass

    def env_is_wrapped(self, *a, **k):
        return [False] * self.num_envs

    def has_attr(self, name):
        return name == "action_masks"


def test_disabled_layer_is_the_plain_vector_on_the_fake():
    a = FakeNativeVec([FakeGame(), FakeGame(cap=5)])
    b = sl.SpectralLayer(FakeNativeVec([FakeGame(), FakeGame(cap=5)]), nudge_p=0.0, pack_rules=False, train_seed=1)
    assert (a.reset()["x"] == b.reset()["x"]).all()
    for _ in range(30):
        acts = np.zeros(2, dtype=int)
        ra = a.step(acts)
        rb = b.step(acts)
        assert (ra[0]["x"] == rb[0]["x"]).all() and (ra[1] == rb[1]).all() and (ra[2] == rb[2]).all()
        assert [sorted(k for k in i if not k.startswith("spectral/")) for i in rb[3]] == [sorted(i) for i in ra[3]]
    assert b.venv.games[0].log == a.games[0].log and b.venv.games[1].log == a.games[1].log


def _rollout(games, n_steps=8, gamma=0.9):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env.base_vec_env import VecEnvWrapper

    class Record(VecEnvWrapper):
        def __init__(self, venv):
            super().__init__(venv)
            self.steps = []

        def reset(self):
            return self.venv.reset()

        def step_wait(self):
            o, r, d, i = self.venv.step_wait()
            self.steps.append(({k: v.copy() for k, v in o.items()}, r.copy(), d.copy(), copy.deepcopy(i)))
            return o, r, d, i
    fake = FakeNativeVec(games)
    layer = sl.SpectralLayer(fake, nudge_p=1.0, pack_rules=True, train_seed=7)
    rec = Record(layer)
    model = MaskablePPO("MultiInputPolicy", rec, n_steps=n_steps, batch_size=n_steps * len(games), gamma=gamma,
                        gae_lambda=0.95, seed=0, device="cpu")
    _, cb = model._setup_learn(n_steps * len(games), None)
    cb.on_training_start(locals(), globals())
    model.collect_rollouts(model.env, cb, model.rollout_buffer, n_rollout_steps=n_steps, use_masking=True)
    return model, fake, layer, rec


def test_rollout_stores_only_policy_actions_and_sums_script_rewards_into_their_transition():
    model, fake, layer, rec = _rollout([FakeGame(), FakeGame(term_on_pick=True), FakeGame(cap=4)])
    buf = model.rollout_buffer
    # stored actions are the policy's (the fake saw them as policy actions) and legal under the stored mask
    assert (buf.actions[:, :, 0].astype(int) == np.array(fake.policy_actions)).all()
    assert all(buf.action_masks[t, i, int(buf.actions[t, i, 0])] for t in range(8) for i in range(3))
    # stored log-probabilities are those of the stored actions under the stored masks
    import torch
    for t in range(8):
        obs = {"x": torch.as_tensor(buf.observations["x"][t])}
        _, lp, _ = model.policy.evaluate_actions(obs, torch.as_tensor(buf.actions[t, :, 0]), action_masks=buf.action_masks[t])
        assert np.allclose(lp.detach().numpy(), buf.log_probs[t], atol=1e-6)
    # every macro transition's reward = its policy step + the scripts that followed it (fake logs, by env)
    for i, g in enumerate(fake.games):
        macro, cur = [], None
        for ep, step, kind, name, r in g.log:
            if kind == "policy":
                cur = [r]
                macro.append(cur)
            else:
                cur.append(r)
        sums = [np.float32(sum(m)) for m in macro]
        assert [rec.steps[t][1][i] for t in range(8)] == pytest.approx(sums, abs=1e-6)
    # env 0, a normal script: the 3rd policy step lands in the shop; the nudge opens, the rule takes The Soul
    assert [n for _, _, k, n, _ in fake.games[0].log[:5]] == ["play", "play", "play", "open", "pick"]
    assert [k for _, _, k, _, _ in fake.games[0].log[:5]] == ["policy", "policy", "policy", "script", "script"]
    assert rec.steps[2][1][0] == pytest.approx(-0.02 - 0.03 + 0.5)
    assert not rec.steps[2][2][0] and rec.steps[2][0]["x"][0][1] == pytest.approx(1 / 3)    # back in the shop


def test_rollout_true_termination_by_a_script_does_not_bootstrap():
    model, fake, layer, rec = _rollout([FakeGame(), FakeGame(term_on_pick=True), FakeGame(cap=4)], gamma=0.9)
    buf = model.rollout_buffer
    o, r, d, info = rec.steps[2]
    assert d[1] and not info[1]["TimeLimit.truncated"] and "terminal_observation" in info[1]
    assert info[1]["spectral/policy_steps"] == 3 and info[1]["spectral/sim_steps"] == 5 and info[1]["spectral/soul"] == 1
    assert buf.rewards[2, 1] == pytest.approx(r[1])                     # no bootstrap added
    prev_ep = rec.steps[1][0]["x"][1][2]
    assert o["x"][1][2] == pytest.approx(prev_ep + 0.1) and o["x"][1][0] == 0   # the next episode's first observation
    assert buf.episode_starts[3, 1] == 1


def test_rollout_cap_truncation_by_a_script_bootstraps_once_from_the_final_scripted_state():
    import torch
    model, fake, layer, rec = _rollout([FakeGame(), FakeGame(term_on_pick=True), FakeGame(cap=4)], gamma=0.9)
    buf = model.rollout_buffer
    o, r, d, info = rec.steps[2]
    assert d[2] and info[2]["TimeLimit.truncated"]
    term = info[2]["terminal_observation"]
    assert term["x"][1] == pytest.approx(2 / 3) and term["x"][0] == pytest.approx(0.04)   # the pack the open made
    v = model.policy.predict_values(model.policy.obs_to_tensor(term)[0])[0].item()
    assert buf.rewards[2, 2] == pytest.approx(r[2] + 0.9 * v, abs=1e-5)
    assert sum(1 for t in range(8) for i in range(3) if rec.steps[t][2][i] and rec.steps[t][3][i]["TimeLimit.truncated"]) >= 1


def test_rollout_returns_follow_gae_per_policy_decision():
    model, fake, layer, rec = _rollout([FakeGame(), FakeGame(term_on_pick=True), FakeGame(cap=4)], gamma=0.9)
    buf, g, lam = model.rollout_buffer, 0.9, 0.95
    import torch
    last = model.policy.predict_values(model.policy.obs_to_tensor(rec.steps[-1][0])[0]).detach().numpy().ravel()
    adv = np.zeros_like(buf.rewards)
    gae = 0.0
    for t in reversed(range(8)):
        nonterm = 1.0 - (rec.steps[-1][2].astype(float) if t == 7 else buf.episode_starts[t + 1])
        nv = last if t == 7 else buf.values[t + 1]
        delta = buf.rewards[t] + g * nv * nonterm - buf.values[t]
        gae = delta + g * lam * nonterm * gae
        adv[t] = gae
    assert np.allclose(buf.returns, adv + buf.values, atol=1e-5)


def test_episode_stats_and_the_layer_log(tmp_path):
    fake = FakeNativeVec([FakeGame(term_on_pick=True)])
    layer = sl.SpectralLayer(fake, nudge_p=1.0, pack_rules=True, train_seed=3, log_path=tmp_path / "layer.jsonl")
    layer.reset()
    for _ in range(3):
        _, _, d, info = layer.step(np.zeros(1, dtype=int))
    assert d[0] and info[0]["spectral/nudged"] == 1 and info[0]["spectral/nudge_opens"] == 1
    rows = [json.loads(x) for x in (tmp_path / "layer.jsonl").read_text().splitlines()]
    ends = [r for r in rows if r.get("event") == "episode_end"]
    assert len(ends) == 1 and ends[0]["episode"] == 0 and ends[0]["env"] == 0 and ends[0]["nudged"] is True
    assert ends[0]["policy_steps"] == 3 and ends[0]["sim_steps"] == 5 and ends[0]["soul"] == 1


def test_sidecar_round_trip_refusal_and_no_replay(tmp_path):
    def run(layer, n):
        layer.reset()
        for _ in range(n):
            layer.step(np.zeros(layer.num_envs, dtype=int))
    a = sl.SpectralLayer(FakeNativeVec([FakeGame(cap=4), FakeGame(cap=6)]), nudge_p=0.25, pack_rules=True, train_seed=5)
    run(a, 40)
    zip_path = tmp_path / "ppo_100_steps.zip"
    zip_path.write_bytes(b"model")
    sl.write_sidecar(a, zip_path)
    saved = list(a.counters)
    assert saved[0] > 5 and saved[1] > 3
    b = sl.SpectralLayer(FakeNativeVec([FakeGame(cap=4), FakeGame(cap=6)]), nudge_p=0.25, pack_rules=True, train_seed=5)
    sl.load_sidecar(b, zip_path)
    b.reset()
    assert b.counters == [c + 1 for c in saved]                     # the first resumed episode is draw `saved`
    assert b.episode_ids() == saved                                  # not 0: the initial sequence is not replayed
    for bad in (dict(nudge_p=0.5), dict(train_seed=6), dict(pack_rules=False)):
        kw = dict(nudge_p=0.25, pack_rules=True, train_seed=5) | bad
        c = sl.SpectralLayer(FakeNativeVec([FakeGame(), FakeGame()]), **kw)
        with pytest.raises(SystemExit):
            sl.load_sidecar(c, zip_path)
    with pytest.raises(SystemExit):
        sl.load_sidecar(b, tmp_path / "ppo_50_steps.zip")           # missing sidecar
    with pytest.raises(SystemExit):
        sl.load_sidecar(sl.SpectralLayer(FakeNativeVec([FakeGame()]), nudge_p=0.25, pack_rules=True, train_seed=5), zip_path)


def test_start_of_episode_in_a_shop_phase_fails_loudly():
    g = FakeGame()
    fake = FakeNativeVec([g])
    layer = sl.SpectralLayer(fake, nudge_p=1.0, pack_rules=True, train_seed=1)
    orig = g.reset

    def reset_into_shop():
        orig()
        g.phase = "shop"
    g.reset = reset_into_shop
    with pytest.raises(AssertionError, match="starts in"):
        layer.reset()


# --------------------------------------------------------------------------- the real module (Mac)

def _native(prefix, n=3, **kw):
    pytest.importorskip("balatro_native", reason="needs the native module (Mac campaign venv)")
    from native_vec_env import NativeVecEnv
    v = NativeVecEnv([f"{prefix}{i}" for i in range(n)], honest_menu=True, discard_menu=True, actions=640, threads=1,
                     shop_actions=True)
    v.seed(796901)
    return v


def test_native_disabled_layer_is_bit_identical_to_the_plain_vector():
    a = _native("SPLYA")
    b = sl.SpectralLayer(_native("SPLYA"), nudge_p=0.0, pack_rules=False, train_seed=1)
    oa, ob = a.reset(), b.reset()
    assert all((oa[k] == ob[k]).all() for k in oa)
    rng = np.random.default_rng(11)
    for _ in range(400):
        ma, mb = a.action_masks(), b.env_method("action_masks")
        assert (ma == np.stack(mb)).all()
        acts = np.array([int(rng.choice(np.flatnonzero(row))) for row in ma])
        ra, rb = a.step(acts), b.step(acts)
        assert all((ra[0][k] == rb[0][k]).all() for k in ra[0])
        assert (ra[1] == rb[1]).all() and (ra[2] == rb[2]).all()
        for ia, ib in zip(ra[3], rb[3]):
            assert set(ia) == {k for k in ib if not k.startswith("spectral/")}
        assert [a._vec.step_count(i) for i in range(3)] == [b.venv._vec.step_count(i) for i in range(3)]


def test_native_step_one_and_reset_one_equal_the_vector_step_and_autoreset():
    a, b = _native("SPLYB", n=2), _native("SPLYB", n=2)
    a.reset(), b.reset()
    rng = np.random.default_rng(12)
    ended = 0
    for _ in range(3000):
        m = a.action_masks()
        acts = np.array([int(rng.choice(np.flatnonzero(row))) for row in m])
        oa, ra, da, ia = a.step(acts)
        rows = []
        for i in range(2):
            o, r, term, trunc, info = b.step_one_arrays(i, int(acts[i]))
            assert np.float32(r) == ra[i] and (term or trunc) == da[i]
            if term or trunc:
                assert all((o[k] == ia[i]["terminal_observation"][k]).all() for k in o)
                o, _ = b.reset_one_arrays(i)
                ended += 1
            rows.append(o)
        assert all((oa[k][i] == rows[i][k]).all() for k in oa for i in range(2))
        if ended >= 2:
            break
    assert ended >= 2


def test_native_methods_match_the_fake_contract():
    v = _native("SPLYC", n=1)
    v.reset()
    assert v.phase_of(0) == "blind_select" and isinstance(v.snapshot_of(0), dict)
    assert all(isinstance(t, tuple) and len(t) == 3 for t in v.table_of(0))
    assert v.mask_of(0).dtype == bool and v.mask_of(0).shape == (640,)
    o, r, term, trunc, info = v.step_one_arrays(0, int(np.flatnonzero(v.mask_of(0))[0]))
    assert set(o) == set(v.observation_space.spaces) and isinstance(r, float) and isinstance(info, dict)
    o, info = v.reset_one_arrays(0)
    assert set(o) == set(v.observation_space.spaces)


def _pack_states():
    """Open-pack states built on the wheel: a played-to-shop game, a booster added, opened, its cards set."""
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    from jackdaw.core import Game
    env = make_env(seed_prefix="SPLYD", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
    env.reset(seed=796910)
    rw = run_wrapper_of(env)
    rng = np.random.default_rng(13)
    seed = 796910
    for _ in range(3000):
        if rw._phase() == "shop":                                   # noqa: SLF001
            break
        _, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
        if term or trunc:
            seed += 1
            env.reset(seed=seed)
    assert rw._phase() == "shop"                                    # noqa: SLF001
    base = rw.cache.game.clone()
    base.debug_set(money=60)
    out = []
    for booster, cards, full, want in (("p_spectral_normal_1", ["c_soul", "c_black_hole"], False, "soul"),
                                       ("p_celestial_normal_1", ["c_mars", "c_black_hole"], False, "black_hole"),
                                       ("p_spectral_normal_1", ["c_black_hole", "c_immolate"], False, ""),
                                       ("p_spectral_normal_1", ["c_immolate", "c_soul"], True, "soul_illegal")):
        g = base.clone()
        if full:
            for k in ("j_joker", "j_jolly", "j_zany", "j_mad", "j_crazy"):
                g.debug_add(k)
        g.debug_add(booster)
        k = len(g.shop_boosters) - 1
        shop = g.to_dict()
        g.step([x for x in g.legal_actions() if str(x) == f"OpenBooster(card_index={k})"][0])
        held = len(g.consumables)
        for key in cards:                                       # real cards of these keys, then moved into the pack
            g.debug_add(key)
        s = g.to_dict()
        made = s["areas"]["consumables"][held:]
        assert [c["center"] for c in made] == cards
        s["areas"]["consumables"] = s["areas"]["consumables"][:held]
        s["areas"]["pack_cards"] = made + s["areas"]["pack_cards"][len(made):]
        g = Game.from_dict(s)                                   # the engine accepts the state
        out.append((shop, k, g.to_dict(), want, env))
    return out


def test_both_routes_choose_alike_on_shared_pack_states():
    """The shared selector on each route's own snapshot, table and mask of the same open-pack state: the evaluation
    route's table from CompatGymEnv (compat_env.table_for_game), the native route's after inject_snapshot."""
    pytest.importorskip("balatro_native", reason="needs the native module (Mac campaign venv)")
    pytest.importorskip("jackdaw.env.action_space")
    from compat_env import table_for_game
    from jackdaw.core import Game
    from native_env import make_native_env
    for shop, k, s, want, env in _pack_states():
        g = Game.from_dict(s)
        table, _ = table_for_game(env.unwrapped, g, np.random.default_rng(0))
        tt = sl.table_tuples(table)
        eval_choice = sl.pack_rule(g.to_dict(), tt, np.ones(len(tt), dtype=bool))
        ne = make_native_env(seed_prefix="SPLYE", honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
        seed, rng = 796911, np.random.default_rng(14)
        ne.reset(seed=seed)
        while ne.native.phase != "shop":                       # any shop: the injection needs the same phase
            _, _, term, trunc, _ = ne.step(int(rng.choice(np.flatnonzero(ne.action_masks()))))
            if term or trunc:
                seed += 1
                ne.reset(seed=seed)
        ne.inject_snapshot(json.dumps(shop))
        ne.step(sl.table_tuples(ne.table_tuples()).index((sl.OPEN, k, None)))
        assert ne.native.phase == "pack_opening"
        ne.inject_snapshot(json.dumps(s))
        nat_choice = sl.pack_rule(json.loads(ne.native.snapshot()), sl.table_tuples(ne.table_tuples()), ne.action_masks())
        assert eval_choice == nat_choice and eval_choice[1] == want, (want, eval_choice, nat_choice)


# --------------------------------------------------------------------------- evaluation arm AS (official wheel)

def _eval_setup():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    model_path = ROOT / "runs" / "shop02_s1" / "final.zip"
    if not model_path.exists():
        pytest.skip("runs/shop02_s1/final.zip not in this checkout")
    import rust_scripted_shop as rss
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    return rss, make_env(**agent_row("shop02_s1")[1]), MaskablePPO.load(str(model_path), device="cpu")


def test_arm_as_is_arm_a_when_no_rule_fires():
    rss, env, model = _eval_setup()
    checked = 0
    for seed in (796920, 796921, 796922, 796923):
        ta, ts = [], []
        ra = rss.play_seed(env, model, rss.ShopController("A"), seed, trace=ta)
        rs = rss.play_seed(env, model, rss.ShopController("AS"), seed, trace=ts)
        if rs["pack_rule_soul"] or rs["pack_rule_black_hole"]:
            continue                                               # a rule fired: the games may differ
        assert ta == ts and ra == {k: v for k, v in rs.items() if not k.startswith("pack_rule_")}
        checked += 1
    assert checked >= 1


def test_arm_as_executes_a_rule_and_logs_it(monkeypatch):
    """Control: a pack_rule that fires on every pack (first legal pick, named "soul") is executed and logged."""
    rss, env, model = _eval_setup()

    def every_pack(d, table, mask):
        for i, t in enumerate(table):
            if t[0] == PICK and mask[i]:
                return i, "soul"
        return None, ""
    monkeypatch.setattr(sl, "pack_rule", every_pack)
    for seed in range(796930, 796940):
        ev = []
        row = rss.play_seed(env, model, rss.ShopController("AS"), seed, ev)
        fired = [e for e in ev if e["rule"] == "soul"]
        if fired:
            assert all(e["phase"] == "pack_opening" and e["action"] == "PickPackCard" for e in fired)
            assert row["pack_rule_soul"] == len(fired)
            return
    pytest.fail("no pack opened in 10 games")


def test_cache_identity_names_the_rules_only_for_rule_arms():
    pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")
    if not (ROOT / "runs" / "shop02_s1" / "final.zip").exists():
        pytest.skip("model not in this checkout")
    from rust_shop_panel import agent_row, identity
    path, flags = agent_row("shop02_s1")
    a, s = identity(path, flags, "A"), identity(path, flags, "AS")
    assert "pack_rules" not in a and s["pack_rules"] == sl.RULES_CONFIG and {k: v for k, v in s.items() if k != "pack_rules"} == a


def test_a_continuing_macro_transition_returns_the_last_scripted_steps_info():
    """Sol code r1 finding 2: the returned info describes the returned state (the last scripted step's keys win)."""
    games = [FakeGame()]
    orig = games[0].step

    def step(a, kind):
        o, r, term, trunc, info = orig(a, kind)
        return o, r, term, trunc, {**info, "action_mask": f"{kind}:{games[0].steps}"}
    games[0].step = step
    layer = sl.SpectralLayer(FakeNativeVec(games), nudge_p=1.0, pack_rules=True, train_seed=1)
    layer.reset()
    for _ in range(3):
        _, _, d, info = layer.step(np.zeros(1, dtype=int))
    assert not d[0] and info[0]["action_mask"] == "script:5"      # play x3 (policy), open + pick (scripts): step 5
