"""shop03 facts: what shop02_sK/final.zip carries for an unfrozen resume (read-only)."""
import sys; sys.path.insert(0, "scripts")
import torch as th
th.set_num_threads(1)
from sb3_contrib import MaskablePPO
for s in (1, 2, 3):
    m = MaskablePPO.load(f"runs/shop02_s{s}/final.zip", device="cpu")
    pol, opt = m.policy, m.policy.optimizer
    params = [q for g in opt.param_groups for q in g["params"]]
    names = {id(q): n for n, q in pol.named_parameters()}
    with_state = [names[id(q)] for q in params if q in opt.state and len(opt.state[q])]
    without = [names[id(q)] for q in params if not (q in opt.state and len(opt.state[q]))]
    steps = sorted({float(opt.state[q]["step"]) for q in params if q in opt.state and "step" in opt.state[q]})
    print(f"shop02_s{s}: num_timesteps={m.num_timesteps} lr_sched={m.lr_schedule(1.0)} ent={m.ent_coef} seed={m.seed} n_envs={m.n_envs} "
          f"requires_grad_all={all(q.requires_grad for q in pol.parameters())} opt_params={len(params)}/{len(list(pol.parameters()))} "
          f"adam_state={len(with_state)} no_state={len(without)} adam_steps={steps} lr_in_opt={opt.param_groups[0]['lr']}")
    print("   no Adam state:", sorted({n.rsplit('.',1)[0] for n in without}))
