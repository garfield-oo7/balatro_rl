"""Does a copy converted by scripts/v3_add_copier_facts.py play exactly as its parent before any training?

    python notes/decisions/v3/copier_facts/step_zero.py PARENT_RUN CHILD_RUN [N_DEALS]

Plays the first N V3_SMOKE deals greedily and asks both networks at every decision. All must be identical: the evaluator's
action (fast and exact), PyTorch's logits and values, and the training actor's action, value and log-probability (same random draw).
Also counts the decisions that had copier facts, and how many the child would change with the tables set to random numbers, so
"identical" cannot mean "the facts never appeared" or "the tables are not connected".
"""
import sys
import time
from pathlib import Path

import numpy as np
import torch as th

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "native/python")]
import json  # noqa: E402

import v3_amx  # noqa: E402
import v3_copier as vc  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx as ea  # noqa: E402
import v3_policy  # noqa: E402

E = 8


def tensors(obs):
    return {k: th.as_tensor(v) for k, v in obs.items()}


def raw(policy, obs, masks):
    with th.no_grad():
        return policy.get_distribution(tensors(obs), action_masks=masks).distribution.logits, policy.predict_values(tensors(obs))


def acted(actor, obs, masks):
    th.manual_seed(1)
    return [x.numpy().tobytes() for x in actor.forward_rollout(obs, masks)]


def main(parent_dir, child_dir, n):
    from v3_buffer import V3MaskablePPO
    t0 = time.time()
    parent, child, loud = (V3MaskablePPO.load(d / "final.zip", device="cpu") for d in (parent_dir, child_dir, child_dir))
    with th.no_grad():
        for m in (loud.policy.vf_features_extractor.vf_copy, loud.policy.copy_shop, loud.policy.copy_move):
            th.nn.init.normal_(m.weight, std=1.0)
    for m in (parent, child, loud):
        m.policy.set_training_mode(False)
    evals = [(ea.AMXEvalActor(parent, fast_amx=f), ea.AMXEvalActor(child, fast_amx=f)) for f in (True, False)]
    rollout = v3_amx.AMXRolloutActor(parent.policy), v3_amx.AMXRolloutActor(child.policy)
    env = ea.make_fast_env(**v3_eval.env_flags(json.loads((child_dir / "manifest.json").read_text())["args"]))
    n_keys = child.policy.n_keys
    decisions = facts = changed = wins = 0
    batch = []

    def check():
        nonlocal facts, changed
        obs = {k: np.stack([o[k] for o, _ in batch]) for k in batch[0][0]}
        masks = np.stack([m for _, m in batch])
        (l0, v0), (l1, v1), (l2, _) = (raw(m.policy, obs, masks) for m in (parent, child, loud))
        assert th.equal(l0, l1) and th.equal(v0, v1), "PyTorch differs"
        assert acted(rollout[0], obs, masks) == acted(rollout[1], obs, masks), "training actor differs"
        ot = tensors(obs)
        b, _a, rows = v3_policy.shop_rows(ot)
        bm = th.nonzero(ot["move_refs"][..., 0] > 0.5, as_tuple=True)[0]
        has = set(b[vc.shop_facts(ot, b, rows, n_keys)[0].any(1)].tolist()) | set(bm[vc.move_facts(ot, n_keys)[0].any(1)].tolist())
        facts += len(has)
        changed += sum(not th.equal(l0[i], l2[i]) for i in has)
        assert all(th.equal(l0[i], l2[i]) for i in range(len(batch)) if i not in has), "a decision without facts changed"
        batch.clear()

    for deal in range(v3_eval.BLOCKS["V3_SMOKE"], v3_eval.BLOCKS["V3_SMOKE"] + n):
        obs, _ = env.reset(seed=deal)
        done = False
        while not done:
            mask = np.array(env.action_masks(), dtype=bool)
            obs = {k: np.array(v) for k, v in obs.items()}
            picks = {a.predict_one(obs, mask) for pair in evals for a in pair}
            assert len(picks) == 1, f"deal {deal}, decision {decisions}: evaluator picks {picks}"
            batch.append((obs, mask))
            if len(batch) == E:
                check()
            decisions += 1
            obs, _r, term, trunc, info = env.step(picks.pop())
            done = term or trunc
    if batch:
        check()
    print(f"{child_dir.name}: {n} games, {decisions} decisions, 0 differ. {facts} had copier facts; "
          f"random tables change {changed} of them. {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4)
