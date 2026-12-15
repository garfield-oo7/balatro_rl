"""Why are v3.1's PPO updates smaller than A2's? Measurements on checkpoints and on one controlled update.

Usage (one process at a time, one core; scratch paths only, read-only on jobs/):

    probe.py pair  --old ZIP --new ZIP [--new ZIP ...] --out JSON [--steps 512 --envs 8 --prefix KLAN]
        Plays `steps x envs` decisions with the OLD model (sampled, masked, AO1 layer, prefix KLAN<seed>x<i>), then per
        phase: exact KL(old || new), entropy, the KL carried by each additive logit term (swap one term new-for-old),
        and the size of each term on hand-play slots (std across legal play/discard slots).
    probe.py update --zip ZIP | --fresh {v3,v31} --seed K --out JSON [--variants asrun,base,...] [--reps 3]
        One PPO update exactly as the run does it: the bundle's games replayed on the run's own TRAIN<K>x deals
        (scripts/v3_train.restore) or, with --fresh, a new model built as train_ppo_baseline builds it. SB3's own
        collect_rollouts and train(); per variant, from the same rollout and the same minibatch order: the logged
        approx_kl / clip_fraction, the pre-clip gradient norm per minibatch, the per-group RMS parameter step, and the
        exact KL by phase and by term.
        Variants: asrun (the run's own minibatch order; put it first), base (minibatch seed 1234 + rep),
        freeze_<group>[+<group>] (the group's parameters restored after every optimizer step; groups: trunk,
        action_net, head, menu, shop, critic), headlr<k> (the head's every step multiplied by k), add_an_hand (v3.1:
        play/discard slots also get action_net), detach_an_hand (A2: action_net gets no gradient through play/discard
        slots; same logits).

Terms (the policies' own code, recombined): A2 (V3Policy) logits = action_net + menu bias + slot head on play and
discard slots, the shop head alone in shop / pack phases. v3.1 (V31Policy) = action_net + menu bias, except play and
discard slots in hand play = menu bias + hand head, and the shop head alone in shop / pack phases.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
th.set_num_threads(1)

import torch.nn.functional as F  # noqa: E402
from stable_baselines3.common.preprocessing import preprocess_obs  # noqa: E402

PHASES = {0: "blind_select", 1: "hand", 2: "round_eval", 3: "shop", 4: "pack", 5: "game_over"}   # obs global[0:6]
N_SLOTS = 436
RECIPE = ["--native", "--discard-menu", "--shop-actions", "--obs-version", "v3", "--actions", "2304", "--max-steps", "1000",
          "--shop-visit-cap", "30", "--reward", "v3", "--n-envs", "8", "--n-steps", "1024", "--batch-size", "2048",
          "--n-epochs", "5", "--gamma", "0.99", "--gae-lambda", "0.95", "--lr", "3e-4", "--lr-schedule", "linear",
          "--lr-final", "3e-5", "--ent-coef", "0.03", "--ent-schedule", "linear", "--ent-final", "0.005",
          "--schedule-steps", "30000000", "--timesteps", "30000000", "--norm-reward", "--joker-layer", "ao1",
          "--seed-in-prefix", "--native-threads", "1"]


def recipe(kind: str, seed: int, n_envs: int = 8) -> list[str]:
    a = ["--policy", kind] + RECIPE + ["--seed", str(seed)] + (["--hand-cap", "32"] if kind == "v31" else [])
    a[a.index("--n-envs") + 1] = str(n_envs)
    return a


def kind_of(model) -> str:
    return "v31" if type(model.policy).__name__ == "V31Policy" else "v3"


def make_env(kind: str, prefix: str | None, seed: int, n_envs: int, scratch: Path, norm: bool, recording: bool = False):
    """The run's env stack: NativeVecEnv (one thread) -> AO1 JokerOrderLayer -> VecNormalize(reward) when norm."""
    import joker_order_layer as jol
    import train_ppo_baseline as tpb
    import v3_train as v3t
    args = tpb.build_parser().parse_args(recipe(kind, seed, n_envs))
    pre = prefix if prefix is not None else tpb.deal_prefix(args)
    env = tpb.native_vec_env(args, pre, cls=v3t.RecordingNativeVecEnv if recording else None)
    env = jol.JokerOrderLayer(env, "ao1", scratch / f"jl_{os.getpid()}.jsonl", exposure=False)
    if norm:
        from stable_baselines3.common.vec_env import VecNormalize
        env = VecNormalize(env, norm_obs=False, norm_reward=True, clip_reward=tpb.V3_CLIP_REWARD, gamma=args.gamma)
    return env, args


def load(zip_path: str, env=None):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.logger import Logger
    m = MaskablePPO.load(zip_path, env=env, device="cpu", tensorboard_log=None, verbose=0)
    m.set_logger(Logger(folder=None, output_formats=[]))
    return m


# --------------------------------------------------------------------------- the additive logit terms

def terms(pol, obs: dict) -> dict:
    """Each additive term of the policy's logits as a full (B, A) tensor, plus where each applies."""
    from v3_policy import shop_phase, shop_rows
    B = obs["global"].shape[0]
    pre = preprocess_obs(obs, pol.observation_space, normalize_images=False)
    latent = pol.mlp_extractor.forward_actor(pol.pi_features_extractor(pre))
    menu = th.stack([obs[k] for k in pol.menu_keys], -1)
    bias = menu @ pol.menu_weights
    an = pol.action_net(latent)
    A = an.shape[1]
    head = th.zeros(B, A)
    headmask = th.zeros(B, A, dtype=th.bool)
    shopz = th.full((B, A), -1e8)
    shop = shop_phase(obs)
    if type(pol).__name__ == "V31Policy":
        from v31_policy import _score
        from v3_policy import key_inputs
        b, a, z = pol.hand_logits(obs, latent, menu)
        head[b, a] = z
        headmask[b, a] = True
        if shop.any():
            b, a, rows = shop_rows(obs)
            shopz[b, a] = _score(pol.shop_head, key_inputs(rows, pol.pi_features_extractor.key_emb), latent, b)
    else:
        from slot_head import slot_layout
        head = pol.slot_term(obs, latent, menu)
        kind, _sel, on = slot_layout(obs)
        headmask[:, :N_SLOTS] = (kind > 0) & on.unsqueeze(1)
        if shop.any():
            b, a, rows = shop_rows(obs)
            shopz[b, a] = pol.score_rows(rows, pol.shop_context(obs, latent)[b])
    return {"latent": latent, "bias": bias, "an": an, "head": head, "shopz": shopz, "headmask": headmask, "shop": shop,
            "v31": type(pol).__name__ == "V31Policy"}


def combine(t: dict) -> th.Tensor:
    if t["v31"]:
        L = th.where(t["headmask"], t["bias"] + t["head"], t["an"] + t["bias"])
    else:
        L = t["an"] + t["bias"] + t["head"]
    return th.where(t["shop"].unsqueeze(1), t["shopz"], L)


def logp(L: th.Tensor, mask: th.Tensor) -> th.Tensor:
    return th.log_softmax(L.masked_fill(~mask, -1e8), -1)


def kl(lo: th.Tensor, ln: th.Tensor, mask: th.Tensor) -> th.Tensor:
    p = lo.exp()
    return th.where(mask, p * (lo - ln), 0.0).sum(-1)


def entropy(lp: th.Tensor, mask: th.Tensor) -> th.Tensor:
    return -th.where(mask, lp.exp() * lp, 0.0).sum(-1)


def slot_kind(obs: dict) -> th.Tensor:
    """(B, A) long: 1 play slot, 2 discard slot, 0 any other index (from hand_refs, or slot_head's layout table)."""
    B, A = obs["menu"].shape
    k = th.zeros(B, A, dtype=th.long)
    if "hand_refs" in obs:
        k[:, :N_SLOTS] = th.round(obs["hand_refs"][..., 0]).long()
    else:
        from slot_head import slot_layout
        kind, _sel, _on = slot_layout(obs)
        k[:, :N_SLOTS] = kind
    return k


def phase_of(obs: dict) -> np.ndarray:
    return obs["global"][:, :6].argmax(1).numpy()


SWAPS = ("bias", "an", "head", "shopz")


def compare(pol_old, pol_new, obs: dict, mask: th.Tensor) -> dict:
    """Per-decision numbers for one chunk: exact KL, entropies, KL with one term swapped new-for-old, coarse-kind KL,
    latent movement, and per-term spread on legal hand slots."""
    with th.no_grad():
        to, tn = terms(pol_old, obs), terms(pol_new, obs)
        lo, ln = logp(combine(to), mask), logp(combine(tn), mask)
        out = {"kl": kl(lo, ln, mask), "ent_old": entropy(lo, mask), "ent_new": entropy(ln, mask),
               "dlat": (tn["latent"] - to["latent"]).norm(dim=1), "lat": to["latent"].norm(dim=1)}
        for k in SWAPS:
            mix = dict(to)
            mix[k] = tn[k]
            out[f"kl_swap_{k}"] = kl(lo, logp(combine(mix), mask), mask)
        # coarse KL over {play slots, discard slots, other}: KL = coarse + within (chain rule)
        sk = slot_kind(obs)
        po, pn = lo.exp(), ln.exp()
        co = th.stack([(po * (sk == j) * mask).sum(1) for j in (1, 2, 0)], 1)
        cn = th.stack([(pn * (sk == j) * mask).sum(1) for j in (1, 2, 0)], 1)
        out["kl_coarse"] = th.where(co > 0, co * (th.log(co.clamp_min(1e-30)) - th.log(cn.clamp_min(1e-30))), 0.0).sum(1)
        out["p_play"], out["p_discard"] = co[:, 0], co[:, 1]
        # spread of each term across legal hand slots (play or discard) in hand play, old model
        hs = mask & (sk > 0) & to["headmask"]
        n = hs.sum(1).clamp_min(1)
        for name, x in (("bias", to["bias"]), ("an", to["an"]), ("head", to["head"]), ("logit", combine(to))):
            m = (x * hs).sum(1) / n
            out[f"sd_{name}"] = th.sqrt((((x - m.unsqueeze(1)) ** 2) * hs).sum(1) / n)
        out["n_hand_slots"] = hs.sum(1).float()
        # A2's action_net on hand slots counts in its logits; v3.1's does not (shown for reference only)
        out["phase"] = th.as_tensor(phase_of(obs))
    return out


def summarise(rows: dict) -> dict:
    """Per phase: decisions, mean exact KL, share of the total KL, entropies, swap KLs, latent movement, term spreads."""
    ph = rows["phase"].numpy()
    total = float(rows["kl"].sum())
    res = {"n": int(len(ph)), "mean_kl": float(rows["kl"].mean()), "phases": {}}
    for code, name in PHASES.items():
        sel = ph == code
        if not sel.any():
            continue
        d = {"n": int(sel.sum()), "share_decisions": float(sel.mean()), "mean_kl": float(rows["kl"][sel].mean()),
             "share_kl": float(rows["kl"][sel].sum() / total) if total > 0 else 0.0,
             "ent_old": float(rows["ent_old"][sel].mean()), "ent_new": float(rows["ent_new"][sel].mean()),
             "dlatent_rel": float((rows["dlat"][sel] / rows["lat"][sel].clamp_min(1e-9)).mean())}
        for k in SWAPS:
            d[f"kl_swap_{k}"] = float(rows[f"kl_swap_{k}"][sel].mean())
        if name == "hand":
            d["kl_coarse_play_discard_other"] = float(rows["kl_coarse"][sel].mean())
            d["kl_within_kinds"] = d["mean_kl"] - d["kl_coarse_play_discard_other"]
            d["p_play"], d["p_discard"] = float(rows["p_play"][sel].mean()), float(rows["p_discard"][sel].mean())
            hs = sel & (rows["n_hand_slots"].numpy() > 1)
            for k in ("bias", "an", "head", "logit"):
                d[f"sd_{k}_hand_slots"] = float(rows[f"sd_{k}"][hs].mean())
            d["n_with_slots"] = int(hs.sum())
        res["phases"][name] = d
    return res


def run_compare(pol_old, pol_new, obs: dict, masks: np.ndarray, chunk: int = 256) -> dict:
    n = len(masks)
    parts = []
    for s in range(0, n, chunk):
        o = {k: th.as_tensor(v[s:s + chunk]) for k, v in obs.items()}
        parts.append(compare(pol_old, pol_new, o, th.as_tensor(masks[s:s + chunk])))
    return {k: th.cat([p[k] for p in parts]) for k in parts[0]}


def check_combine(pol, obs: dict, masks: np.ndarray) -> float:
    """Max |our recombined log-probs - the policy's own distribution| on legal actions over 64 decisions."""
    o = {k: th.as_tensor(v[:64]) for k, v in obs.items()}
    m = th.as_tensor(masks[:64])
    with th.no_grad():
        ours = logp(combine(terms(pol, o)), m)
        theirs = pol.get_distribution(o, action_masks=m.numpy()).distribution.logits
    return float((ours - theirs).abs().masked_fill(~m, 0).max())


# --------------------------------------------------------------------------- pair: checkpoint drift

def collect(model, env, steps: int, seed: int):
    from sb3_contrib.common.maskable.utils import get_action_masks
    th.manual_seed(seed)
    np.random.seed(seed)
    base = env.venv
    obs = env.reset()
    n = env.num_envs
    store = {k: np.empty((steps * n, *v.shape[1:]), np.float32) for k, v in obs.items()}
    masks = np.empty((steps * n, model.action_space.n), bool)
    names = []
    for t in range(steps):
        m = get_action_masks(env)
        names += [base.phase_of(i) for i in range(n)]
        for k, v in obs.items():
            store[k][t * n:(t + 1) * n] = v
        masks[t * n:(t + 1) * n] = m
        act, _ = model.predict(obs, action_masks=m, deterministic=False)
        obs, _r, _d, _i = env.step(act)
    return store, masks, names


def cmd_pair(a) -> None:
    scratch = Path(a.out).parent
    old = load(a.old)
    kind = kind_of(old)
    env, _ = make_env(kind, f"{a.prefix}{a.seed}x", a.seed, a.envs, scratch, norm=False)
    t0 = time.time()
    obs, masks, names = collect(old, env, a.steps, a.seed)
    env.close()
    ph = phase_of({"global": th.as_tensor(obs["global"])})
    mapping = {}
    for c, s in zip(ph, names):
        mapping.setdefault(PHASES[int(c)], {}).setdefault(s, 0)
        mapping[PHASES[int(c)]][s] += 1
    out = {"old": a.old, "kind": kind, "decisions": len(masks), "prefix": a.prefix, "seed": a.seed,
           "collect_s": round(time.time() - t0, 1), "phase_map": mapping,
           "combine_check_old": check_combine(old.policy, obs, masks), "old_params": param_report(old.policy),
           "pairs": {}}
    for z in a.new:
        new = load(z)
        t0 = time.time()
        rows = run_compare(old.policy, new.policy, obs, masks)
        out["pairs"][z] = {"summary": summarise(rows), "compare_s": round(time.time() - t0, 1),
                           "combine_check_new": check_combine(new.policy, obs, masks), "new_params": param_report(new.policy)}
        print(z, json.dumps(out["pairs"][z]["summary"]["phases"].get("hand", {}))[:400], flush=True)
    # the old model's own term sizes and entropy by phase (old vs itself: KL 0)
    rows = run_compare(old.policy, old.policy, obs, masks)
    out["self"] = summarise(rows)
    Path(a.out).write_text(json.dumps(out, indent=1))


def param_report(pol) -> dict:
    """Norms of the parameters H1 is about, and the menu weights."""
    r = {"menu_weights": [round(float(x), 4) for x in pol.menu_weights.data]}
    if hasattr(pol, "hand_head"):
        r["hand_out_w_norm"] = float(pol.hand_head["out"].weight.detach().norm())
        r["hand_out_b"] = float(pol.hand_head["out"].bias)
        r["shop_out_w_norm"] = float(pol.shop_head["out"].weight.norm())
    else:
        r["slot_out_w_norm"] = float(pol.slot_head[-1].weight.norm())
        r["shop_out_w_norm"] = float(pol.shop_out.weight.norm())
    W = pol.action_net.weight.data
    r["action_net_row_norm_hand_slots"] = float(W[:N_SLOTS].norm(dim=1).mean())
    r["action_net_row_norm_other"] = float(W[N_SLOTS:].norm(dim=1).mean())
    return r


# --------------------------------------------------------------------------- update: one controlled PPO update

GROUPS = {
    "v31": {"trunk": ("features_extractor", "pi_features_extractor", "mlp_extractor.policy_net"),
            "critic": ("vf_features_extractor", "mlp_extractor.value_net", "value_net"),
            "action_net": ("action_net",), "menu": ("menu_weights",), "head": ("hand_head",), "shop": ("shop_head",)},
    "v3": {"trunk": ("features_extractor", "pi_features_extractor", "mlp_extractor.policy_net"),
           "critic": ("vf_features_extractor", "mlp_extractor.value_net", "value_net"),
           "action_net": ("action_net",), "menu": ("menu_weights",), "head": ("slot_head",),
           "shop": ("key_emb", "shop_row", "shop_ctx", "shop_mid", "shop_out", "shop_offer")},
}


def group_of(kind: str, name: str) -> str:
    for g, prefixes in GROUPS[kind].items():
        if any(name == p or name.startswith(p + ".") for p in prefixes):
            return g
    return "other"


def named_unique(pol):
    """named_parameters once per tensor (pi_features_extractor and features_extractor are the same module)."""
    return list(pol.named_parameters())


class Instrument:
    """Records, per minibatch, the total pre-clip gradient norm and the per-group gradient norms; applies a variant's
    parameter restores (freeze) and step scaling around each optimizer step."""

    def __init__(self, model, kind: str, freeze: list[str], scale: dict[str, float]):
        self.model, self.kind = model, kind
        self.params = named_unique(model.policy)
        self.norms, self.groups = [], []
        self.freeze, self.scale = freeze, scale
        self.saved = {}
        self._orig = th.nn.utils.clip_grad_norm_

    def clip(self, parameters, max_norm, *args, **kw):
        g = {}
        for n, p in self.params:
            if p.grad is not None:
                k = group_of(self.kind, n)
                g[k] = g.get(k, 0.0) + float(p.grad.detach().pow(2).sum())
        self.groups.append({k: v ** 0.5 for k, v in g.items()})
        total = self._orig(parameters, max_norm, *args, **kw)
        self.norms.append(float(total))
        return total

    def pre(self, opt, *_a, **_k):
        self.saved = {n: p.detach().clone() for n, p in self.params
                      if group_of(self.kind, n) in self.freeze or group_of(self.kind, n) in self.scale}

    def post(self, opt, *_a, **_k):
        with th.no_grad():
            for n, p in self.params:
                if n not in self.saved:
                    continue
                g = group_of(self.kind, n)
                if g in self.freeze:
                    p.copy_(self.saved[n])
                elif g in self.scale:
                    p.copy_(self.saved[n] + self.scale[g] * (p - self.saved[n]))

    def __enter__(self):
        th.nn.utils.clip_grad_norm_ = self.clip
        opt = self.model.policy.optimizer
        self.h1 = opt.register_step_pre_hook(self.pre)
        self.h2 = opt.register_step_post_hook(self.post)
        return self

    def __exit__(self, *exc):
        th.nn.utils.clip_grad_norm_ = self._orig
        self.h1.remove()
        self.h2.remove()


def add_action_net_on_hand(pol) -> None:
    """H2 transplant on v3.1: play/discard slots get action_net(latent) as well (as A2's do). Instance-level patch."""
    import types

    from v31_policy import V31Policy

    def _logits(self, latent_pi):
        an = self.action_net(latent_pi)
        obs = self._obs
        L = V31Policy._logits_from_latent(self, latent_pi)
        from v31_policy import HAND_REFS
        from slot_head import G_PHASE_HAND
        on = (obs[HAND_REFS][..., 0] > 0.5) & (obs["global"][:, G_PHASE_HAND] > 0.5).unsqueeze(1)
        b, a = th.nonzero(on, as_tuple=True)
        return L.index_put((b, a), L[b, a] + an[b, a])

    pol._logits_from_latent = types.MethodType(_logits, pol)


def detach_action_net_on_hand(pol) -> None:
    """H2 in reverse on A2: the same logits, but action_net gets no gradient through play/discard slots in hand play
    (its value there is detached), so those slots move only through the menu weights and the slot head."""
    import types

    from slot_head import slot_layout
    from v3_policy import V3Policy

    def _logits(self, latent_pi):
        obs = self._shop_obs
        L = V3Policy._logits_from_latent(self, latent_pi)
        kind, _sel, on = slot_layout(obs)
        m = th.zeros_like(L, dtype=th.bool)
        m[:, :N_SLOTS] = (kind > 0) & on.unsqueeze(1)
        an = self.action_net(latent_pi)
        return th.where(m, L - an + an.detach(), L)

    pol._logits_from_latent = types.MethodType(_logits, pol)


def group_rms_step(before: dict, pol, kind: str) -> dict:
    s, n = {}, {}
    for name, p in named_unique(pol):
        g = group_of(kind, name)
        s[g] = s.get(g, 0.0) + float((p.detach() - before[name]).pow(2).sum())
        n[g] = n.get(g, 0) + p.numel()
    return {g: (s[g] / n[g]) ** 0.5 for g in s}


def adam_state_report(model, kind: str) -> dict:
    """Per group: median sqrt(v_hat) (the Adam denominator before eps) and the share of entries where it is below eps,
    i.e. where eps, not the gradient, sets the step size."""
    opt = model.policy.optimizer
    eps = opt.defaults["eps"]
    b2 = opt.defaults["betas"][1]
    by = {}
    name_of = {id(p): n for n, p in named_unique(model.policy)}
    for p in opt.param_groups[0]["params"]:
        st = opt.state.get(p)
        if not st:
            continue
        step = float(st["step"])
        v = (st["exp_avg_sq"] / (1 - b2 ** step)).sqrt().flatten()
        g = group_of(kind, name_of.get(id(p), "?"))
        by.setdefault(g, []).append(v)
    out = {}
    for g, vs in by.items():
        v = th.cat(vs)
        out[g] = {"n": int(v.numel()), "median_sqrt_v": float(v.median()), "share_below_eps": float((v < eps).float().mean())}
    return out


def build_fresh(kind: str, env, seed: int):
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.logger import Logger

    import train_ppo_baseline as tpb
    args = tpb.build_parser().parse_args(recipe(kind, seed))
    m = MaskablePPO(tpb.v3_policy_class(args), env, n_steps=1024, batch_size=2048, learning_rate=3e-4, ent_coef=0.03,
                    gamma=0.99, n_epochs=5, seed=seed, verbose=0, device="cpu", gae_lambda=0.95)
    m.set_logger(Logger(folder=None, output_formats=[]))
    return m


def cmd_update(a) -> None:
    import v3_train as v3t
    scratch = Path(a.out).parent
    kind = a.fresh or kind_of(load(a.zip))
    env, args = make_env(kind, None, a.seed, 8, scratch, norm=True, recording=True)
    if a.fresh:
        model = build_fresh(kind, env, a.seed)
        v3t.base_of(env)._reset_seeds()          # the first deal of env i is <prefix>i_0 (as the trainer)
        sched = v3t.schedules_of(args)
        model._setup_learn(total_timesteps=8192, callback=None, reset_num_timesteps=True)
        src = {"fresh": kind, "seed": a.seed}
    else:                                        # the trainer's --resume order: load, restore, seeds, schedules, RNG
        model = load(a.zip, env)
        bundle = v3t.load_bundle(a.zip)
        sched = v3t.Schedules(**bundle["schedules"])
        v3t.restore(model, bundle)
        v3t.base_of(env)._reset_seeds()
        v3t.apply_schedules(model, sched)
        v3t.restore_rng(model, bundle)
        model._setup_learn(total_timesteps=8192, callback=None, reset_num_timesteps=False)
        src = {"zip": a.zip, "num_timesteps": bundle["num_timesteps"]}
    callback = model._init_callback(None)
    t0 = time.time()
    v3t.apply_schedules(model, sched)
    model.collect_rollouts(model.env, callback, model.rollout_buffer, n_rollout_steps=model.n_steps)
    v3t.apply_schedules(model, sched)            # the trainer's _on_rollout_end
    collect_s = time.time() - t0
    buf = model.rollout_buffer
    adv = buf.advantages.flatten()
    out = {"source": src, "kind": kind, "num_timesteps_after_rollout": int(model.num_timesteps),
           "lr": float(model.lr_schedule(1.0)), "ent_coef": float(model.ent_coef), "collect_s": round(collect_s, 1),
           "advantages": {"mean": float(adv.mean()), "std": float(adv.std()), "abs_mean": float(np.abs(adv).mean())},
           "returns_std": float(buf.returns.std()), "rewards_std": float(buf.rewards.std()),
           "adam_state": adam_state_report(model, kind), "variants": {}}
    rng = np.random.get_state()                  # get() draws a permutation; keep the run's own RNG for asrun
    next(buf.get(model.batch_size))              # SB3 flattens the buffer in place on its first get(); do it once now
    np.random.set_state(rng)
    obs = buf.observations                       # (8192, ...) per key, SB3's own order
    masks = buf.action_masks.astype(bool)
    sd0 = copy.deepcopy(model.policy.state_dict())
    opt0 = copy.deepcopy(model.policy.optimizer.state_dict())
    lp0 = buf.log_probs.copy()
    old = copy.deepcopy(model.policy)
    out["combine_check"] = check_combine(old, obs, masks)
    runs = [(v, r) for v in a.variants.split(",") for r in range(1 if v == "asrun" else a.reps)]
    for v, r in runs:
        model.policy.load_state_dict(sd0)
        # a fresh copy each time: Optimizer.load_state_dict keeps the given state tensors and Adam updates them in place
        model.policy.optimizer.load_state_dict(copy.deepcopy(opt0))
        buf.log_probs[:] = lp0
        freeze, scale = [], {}
        ref = old
        if v.startswith("freeze_"):
            freeze = v.removeprefix("freeze_").split("+")
        elif v.startswith("headlr"):             # H1: the head's every step multiplied (a head-only lr multiplier)
            scale = {"head": float(v.removeprefix("headlr"))}
        if v in ("add_an_hand", "detach_an_hand"):
            if (v == "add_an_hand") != (kind == "v31"):
                continue
            patch = add_action_net_on_hand if v == "add_an_hand" else detach_action_net_on_hand
            patch(model.policy)
            ref = copy.deepcopy(old)                     # the starting policy, patched the same way
            patch(ref)
            with th.no_grad():                           # the rollout's log-probs under the patched start
                lp = []
                for s in range(0, len(masks), 256):
                    o = {k: th.as_tensor(x[s:s + 256]) for k, x in obs.items()}
                    acts = th.as_tensor(buf.actions.reshape(-1)[s:s + 256])
                    d = model.policy.get_distribution(o, action_masks=masks[s:s + 256])
                    lp.append(d.log_prob(acts))
                buf.log_probs[:] = th.cat(lp).numpy().reshape(buf.log_probs.shape)
        before = {n: p.detach().clone() for n, p in named_unique(model.policy)}
        if v != "asrun":                         # asrun: the run's own restored RNG, so its own minibatch order
            np.random.seed(1234 + r)
            th.manual_seed(1234 + r)
        t0 = time.time()
        with Instrument(model, kind, freeze, scale) as ins:
            model.train()
        logged = {k.split("/")[1]: float(x) for k, x in model.logger.name_to_value.items() if k.startswith("train/")}
        res = {"train_s": round(time.time() - t0, 1), "logged": logged,
               "grad_norm_preclip": {"mean": float(np.mean(ins.norms)), "min": float(np.min(ins.norms)),
                                     "max": float(np.max(ins.norms)), "n": len(ins.norms),
                                     "share_clipped": float(np.mean(np.array(ins.norms) > model.max_grad_norm))},
               "grad_norm_by_group_mean": {g: float(np.mean([d.get(g, 0.0) for d in ins.groups])) for g in ins.groups[0]},
               "rms_step_by_group": group_rms_step(before, model.policy, kind)}
        if v in ("add_an_hand", "detach_an_hand"):
            res["kl_vs_patched_start"] = run_compare_patched(ref, model.policy, obs, masks)
        else:
            res["kl"] = summarise(run_compare(ref, model.policy, obs, masks))
        out["variants"][f"{v}#{r}"] = res
        if "_logits_from_latent" in model.policy.__dict__:
            del model.policy._logits_from_latent     # undo the add_an_hand patch
        print(v, r, json.dumps({"logged_kl": logged.get("approx_kl"), "clip": logged.get("clip_fraction"),
                             "exact_kl": (res.get("kl") or res.get("kl_vs_patched_start"))["mean_kl"],
                             "gn": res["grad_norm_preclip"]["mean"], "s": res["train_s"]}), flush=True)
        Path(a.out).write_text(json.dumps(out, indent=1))
    env.close()


def run_compare_patched(p_old, p_new, obs, masks, chunk: int = 256) -> dict:
    """Exact KL and entropy by phase for patched policies (their own get_distribution; no term split)."""
    rows = {"kl": [], "ent_old": [], "ent_new": [], "phase": []}
    with th.no_grad():
        for s in range(0, len(masks), chunk):
            o = {k: th.as_tensor(v[s:s + chunk]) for k, v in obs.items()}
            m = th.as_tensor(masks[s:s + chunk])
            lo = p_old.get_distribution(o, action_masks=m.numpy()).distribution.logits
            ln = p_new.get_distribution(o, action_masks=m.numpy()).distribution.logits
            rows["kl"].append(kl(lo, ln, m))
            rows["ent_old"].append(entropy(lo, m))
            rows["ent_new"].append(entropy(ln, m))
            rows["phase"].append(th.as_tensor(phase_of(o)))
    rows = {k: th.cat(v) for k, v in rows.items()}
    ph = rows["phase"].numpy()
    total = float(rows["kl"].sum())
    res = {"n": len(ph), "mean_kl": float(rows["kl"].mean()), "phases": {}}
    for code, name in PHASES.items():
        sel = ph == code
        if sel.any():
            res["phases"][name] = {"n": int(sel.sum()), "mean_kl": float(rows["kl"][sel].mean()),
                                   "share_kl": float(rows["kl"][sel].sum() / total) if total else 0.0,
                                   "ent_old": float(rows["ent_old"][sel].mean())}
    return res


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("pair")
    q.add_argument("--old", required=True)
    q.add_argument("--new", nargs="+", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--steps", type=int, default=512)
    q.add_argument("--envs", type=int, default=8)
    q.add_argument("--seed", type=int, default=1)
    q.add_argument("--prefix", default="KLAN")
    u = sub.add_parser("update")
    u.add_argument("--zip")
    u.add_argument("--fresh", choices=["v3", "v31"])
    u.add_argument("--seed", type=int, default=1)
    u.add_argument("--out", required=True)
    u.add_argument("--variants", default="base")
    u.add_argument("--reps", type=int, default=3, help="minibatch orders per variant (seeds 1234 + r)")
    a = p.parse_args()
    {"pair": cmd_pair, "update": cmd_update}[a.cmd](a)


if __name__ == "__main__":
    main()
