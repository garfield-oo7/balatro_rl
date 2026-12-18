"""Check 3/5 detail: how far each parameter tensor moved from its step-0 value (||final - init|| / ||init||, or the
final norm for zero-initialised tensors). The step-0 model is rebuilt as the trainer builds it (same seed); the share
of embedding rows that are bit-identical at the final (keys never seen in training) confirms the rebuilt init is the
run's own.

usage: python probe_drift.py  -> data/drift.json
"""
import json

import torch as th

import common

out = {}
for kind in ("v31", "v3"):
    init, env = common.fresh(kind, 1)
    env.close()
    fin = common.load(kind, 1)
    a, b = dict(init.policy.named_parameters()), dict(fin.policy.named_parameters())
    row = {}
    for n, p0 in a.items():
        p1 = b[n].detach()
        p0 = p0.detach()
        d = float((p1 - p0).norm())
        row[n] = {"init_norm": round(float(p0.norm()), 4), "final_norm": round(float(p1.norm()), 4),
                  "rel_move": round(d / float(p0.norm()), 4) if float(p0.norm()) > 0 else None}
        if p0.dim() == 2 and "emb" in n:
            same = (p1 == p0).all(1)
            row[n]["rows_unchanged"] = int(same.sum())
            row[n]["rows"] = int(p0.shape[0])
            moved = ~same
            row[n]["rel_move_moved_rows"] = round(float((p1[moved] - p0[moved]).norm() / p0[moved].norm()), 4) if moved.any() else None
    out[kind] = row
    for n, r in row.items():
        print(kind, n, r)
(common.DATA / "drift.json").write_text(json.dumps(out, indent=1))
