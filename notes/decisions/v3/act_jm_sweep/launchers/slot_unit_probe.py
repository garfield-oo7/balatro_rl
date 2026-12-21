"""Slot-head hidden-unit health of the sweep's 100M No-AO models (and Run B `tanh`) on their own hand-play states.

usage: PYTHONPATH=native/python .venvs/py-j130-fast/bin/python PROBE OUT.json [steps_per_copy]
Each copy's final.zip plays greedy (deterministic) from deals 1098950.. (outside every V3_* block) for `steps` env
steps; on every hand-play decision the slot head's 64 pre-activations of each valid slot are recorded (the CPU eval
path of slot_head.SlotHeadPolicy.slot_term). Per batch:
- pinned share: share of unit-samples where the activation's derivative is 0 (hardtanh |x| >= 1; leaky ReLU never);
- dead units: units whose derivative is below 0.01 on at least 99% of their samples (no gradient in practice);
- gradient flow: mean |f'(x)| over all unit-samples, and its ratio to Run B's `tanh`.
Read-only: loads models, plays the CPU simulator, writes OUT.json."""
import json
import sys
from pathlib import Path

import numpy as np
import torch as th
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
import native_env  # noqa: E402
import slot_head as sh  # noqa: E402
from scored_menu import ScoredMenuPolicy  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

J = Path.home() / "personal_projects/balatro_rl/jobs"
RUNS = J / "v3_act_jm_sweep/run/runs/jackdaw_1.3.0"
BATCHES = {"tanh (Run B)": [J / f"v3noao100m_na_b1b2/run/runs/jackdaw_1.3.0/v3_noao100m_na_b1b2_s{k}/final.zip" for k in (1, 2, 3)]}
for a in ("silu", "softsign", "leaky_relu", "hardtanh"):
    BATCHES[a] = [RUNS / f"v3_actjm_noao_{a}_s{k}/final.zip" for k in (1, 2, 3)]
V3_BASE = dict(obs_version="v3", actions=2304, honest_menu=True, discard_menu=True, shop_actions=True, max_steps=1000,
               reward_mode="v3", shop_visit_cap=30)


def deriv(name: str, x: th.Tensor) -> th.Tensor:
    if name == "tanh":
        return 1 - th.tanh(x) ** 2
    if name == "silu":
        s = th.sigmoid(x)
        return s * (1 + x * (1 - s))
    if name == "softsign":
        return 1 / (1 + x.abs()) ** 2
    if name == "leaky_relu":
        return th.where(x > 0, th.ones_like(x), th.full_like(x, sh.LEAKY_RELU_SLOPE))
    if name == "hardtanh":
        return (x.abs() < 1).float()
    raise ValueError(name)


def preacts(pol, obs: dict) -> th.Tensor | None:
    """(valid slots, 64) pre-activations, the same inputs slot_term builds on the eval path."""
    lay, on = sh._slot_layout_idx(obs)
    idx = th.nonzero(on).squeeze(1)
    if len(idx) == 0:
        return None
    latent = pol.extract_latent(obs)
    menu = ScoredMenuPolicy._bias_inputs(pol, obs)
    lay_i = lay[idx]
    sel_t, kind_t = sh.layout_tables()
    _, _, kind_oh_t = sh._fast_layout_tables()
    kind, sel = kind_t[lay_i], sel_t[lay_i]
    in_hand = (th.arange(sh.N_CARDS) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
    sf = sh._slot_features_fast(obs["hand_card"][idx].float(), sel, in_hand, lay_i)
    x = th.cat([sf, kind_oh_t[lay_i], menu[idx, :sh.N_SLOTS], latent[idx].unsqueeze(1).expand(-1, sh.N_SLOTS, -1)], -1)
    return pol.slot_head[0](x)[kind > 0]


def probe(path: Path, steps: int) -> tuple[str, th.Tensor]:
    model = MaskablePPO.load(str(path), device="cpu")
    pol = model.policy
    pol.set_training_mode(False)
    name = sh.slot_act_name(pol)
    env = native_env.NativeEnv(**V3_BASE)
    deal = 1098950
    obs, _ = env.reset(seed=deal)
    rows = []
    with th.no_grad():
        for _ in range(steps):
            mask = env.action_masks()
            ot, _ = pol.obs_to_tensor(obs)
            pre = preacts(pol, ot)
            if pre is not None:
                rows.append(pre)
            act, _ = model.predict(obs, action_masks=mask, deterministic=True)
            obs, _, term, trunc, _ = env.step(int(act))
            if term or trunc:
                deal += 1
                obs, _ = env.reset(seed=deal)
    env.close()
    return name, th.cat(rows)


def main() -> None:
    out, steps = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    th.set_num_threads(2)
    res = {}
    for batch, paths in BATCHES.items():
        per = []
        for p in paths:
            name, x = probe(p, steps)
            d = deriv(name, x)
            per.append({"copy": p.parent.name, "act": name, "samples": int(x.shape[0]),
                        "pinned_share": float((d == 0).float().mean()),
                        "dead_units": int(((d < 0.01).float().mean(0) >= 0.99).sum()),
                        "mean_abs_deriv": float(d.abs().mean()),
                        "preact_abs_mean": float(x.abs().mean())})
            print(batch, per[-1], flush=True)
        res[batch] = {"copies": per, **{k: float(np.mean([c[k] for c in per])) for k in
                                        ("pinned_share", "dead_units", "mean_abs_deriv", "preact_abs_mean")}}
    ref = res["tanh (Run B)"]["mean_abs_deriv"]
    for b in res.values():
        b["grad_flow_vs_tanh"] = b["mean_abs_deriv"] / ref
    out.write_text(json.dumps({"steps_per_copy": steps, "first_deal": 1098950, "batches": res}, indent=1))
    for b, r in res.items():
        print(f"{b:14s} pinned {100 * r['pinned_share']:.1f}%  dead {r['dead_units']:.1f}/64  "
              f"mean|f'| {r['mean_abs_deriv']:.3f}  x{r['grad_flow_vs_tanh']:.2f} vs tanh")


if __name__ == "__main__":
    main()
