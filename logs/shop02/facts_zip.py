"""shop02 facts: what a shop01b zip carries and what --resume would train (read-only)."""
import sys; sys.path.insert(0, "scripts")
from sb3_contrib import MaskablePPO
import torch as th
for s in (1, 2, 3):
    m = MaskablePPO.load(f"runs/shop01b_s{s}/final.zip", device="cpu")
    print(f"shop01b_s{s}: num_timesteps={m.num_timesteps} lr={m.learning_rate} lr_sched0={m.lr_schedule(1.0)} n_steps={m.n_steps} batch={m.batch_size} "
          f"ent={m.ent_coef} vf={m.vf_coef} gamma={m.gamma} gae={m.gae_lambda} clip={m.clip_range(1.0)} epochs={m.n_epochs} target_kl={m.target_kl} "
          f"max_grad={m.max_grad_norm} seed={m.seed} n_envs={m.n_envs} policy_kwargs={m.policy_kwargs} share_fe={m.policy.share_features_extractor}")
    if s == 1:
        pol = m.policy
        head = {id(p) for p in pol.head_parameters()}
        tot = {}
        for n, p in pol.named_parameters():
            top = n.split(".")[0] + ("." + n.split(".")[1] if n.startswith("mlp_extractor") else "")
            tot.setdefault(top, [0, id(p) in head]); tot[top][0] += p.numel()
        for k, (n, h) in tot.items(): print(f"   {k:32s} {n:8d} head={h}")
        opt = pol.optimizer
        print("   optimizer:", type(opt).__name__, "groups", len(opt.param_groups), "params in opt", sum(len(g['params']) for g in opt.param_groups),
              "of", len(list(pol.parameters())), "lr", opt.param_groups[0]["lr"], "state entries", len(opt.state))
        print("   features_extractor params:", sum(p.numel() for p in pol.features_extractor.parameters()))
        print("   mlp_extractor:", pol.mlp_extractor)
