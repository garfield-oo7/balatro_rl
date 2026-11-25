"""shop26 Stage C arm OT: the copier teacher (notes/decisions/rust_port/shop26/stageC_prereg.md 4.2; plan section 4).
A loss, never a reward term: after each PPO update, one imitation step on the lineage's AO1-consistent fitting labels
(`shop26_bank`), the masked cross-entropy of the labelled row over the label's saved full mask (NextRound, Reroll and
every other legal action compete), coefficient 1.0, on the PPO optimizer with PPO's gradient clip.

- Batch: min(256, n) labels without replacement, from np.random.default_rng([TAG, seed, update]): the first rows of
  that seeded order, repaired only where the batch rule is short (`batch_indices`): at least half Blueprint rows, at
  least one Blueprint sale row and one Blueprint buy row.
- Schedule: on for completed PPO updates 1-LAST_UPDATE (the `train()` calls of this run, counted from the attach), off
  from LAST_UPDATE + 1. A lane never resumes (the trainer refuses --resume), so the count starts at the parent.
- Logged per update (`shop_teacher.jsonl`): loss, batch agreement and composition, the KL(before || after) of the step
  on 512 rollout states, and the greedy agreement on every fitting label by copier, decision type (direct, sale, buy)
  and ante band (1-2, 3-8). One row marks the switch off.

The hook follows lh_teacher.attach: the model's class is switched to a subclass whose `train` runs PPO's `train` and
then `teacher_step`, and the teacher state lives outside the model, so checkpoints stay plain MaskablePPO zips.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

import shop26_bank as bank

VERSION = 1
TAG = 2626                                           # first entry of the batch generator's seed
COEF, BATCH, LAST_UPDATE = 1.0, 256, 195             # prereg 4.2: 195 updates = 499,200 steps at 2,560 per rollout
KL_STATES = 512
BATCH_RULE = ("min(256, n) without replacement: the first rows of default_rng([2626, seed, update]).permutation(n), "
              "repaired where short by swapping the latest non-Blueprint rows for the earliest missing rows of the "
              "rest of that order: >= 1 Blueprint sale, >= 1 Blueprint buy, >= ceil(b / 2) Blueprint rows")


def band(ante) -> np.ndarray:
    return np.where(np.asarray(ante) <= 2, "1-2", "3-8")


def batch_indices(copier: np.ndarray, kind: np.ndarray, seed: int, update: int, size: int = BATCH) -> np.ndarray:
    """The labels of one teacher step: a pure function of the labels' copier and kind, the seed and the update."""
    n = len(copier)
    b = min(size, n)
    order = np.random.default_rng([TAG, int(seed), int(update)]).permutation(n)
    chosen, rest = list(order[:b]), list(order[b:])
    bp = copier == bank.BLUEPRINT
    needs = (("sale", lambda c: (bp[c] & (kind[c] == "sale")).sum() >= 1, lambda i: bp[i] and kind[i] == "sale"),
             ("buy", lambda c: (bp[c] & (kind[c] == "buy")).sum() >= 1, lambda i: bp[i] and kind[i] == "buy"),
             ("half", lambda c: bp[c].sum() >= math.ceil(b / 2), lambda i: bp[i]))
    for name, ok, fits in needs:
        while not ok(np.array(chosen)):
            j = next((i for i in rest if fits(i)), None)
            out = next((i for i in reversed(chosen) if not bp[i]), None)
            if out is None and name != "half":   # an all-Blueprint batch: the latest row of the other kind
                other = [i for i in chosen if kind[i] != name]
                out = other[-1] if len(other) > 1 else None
            if j is None or out is None:
                raise SystemExit(f"shop teacher: the batch rule cannot hold ({name}; n {n}, Blueprint {int(bp.sum())})")
            chosen[chosen.index(out)] = j
            rest.remove(j)
    return np.sort(np.array(chosen))


def composition(copier: np.ndarray, kind: np.ndarray, idx: np.ndarray) -> dict:
    bp = copier[idx] == bank.BLUEPRINT
    return {"n": int(len(idx)), "blueprint": int(bp.sum()), "blueprint_sale": int((bp & (kind[idx] == "sale")).sum()),
            "blueprint_buy": int((bp & (kind[idx] == "buy")).sum())}


def shop_ce(log_probs, label):
    """Per label, -log pi(label row) on SB3's masked, normalised log-probabilities (B, A): the cross-entropy of the
    labelled row over the label's own mask."""
    return -log_probs.gather(1, label.unsqueeze(1)).squeeze(1)


def groups(data: dict) -> dict[str, dict[str, np.ndarray]]:
    """The agreement breakdowns: by copier, decision type and ante band."""
    out = {"copier": {c[2:]: data["copier"] == c for c in (bank.BLUEPRINT, bank.BRAINSTORM)},
           "dtype": {t: data["dtype"] == t for t in ("direct", "sale", "buy")},
           "ante": {b: band(data["ante"]) == b for b in ("1-2", "3-8")}}
    return out


def agreement(greedy: np.ndarray, data: dict) -> dict:
    hit = greedy == data["label"]
    out = {"all": round(float(hit.mean()), 4)}
    for name, sel in groups(data).items():
        out[name] = {k: (round(float(hit[s].mean()), 4) if s.any() else None) for k, s in sel.items()}
    return out


def greedy_actions(policy, data: dict, size: int = 512) -> np.ndarray:
    import torch as th
    g = np.zeros(data["n"], dtype=np.int64)
    with th.no_grad():
        for s in range(0, data["n"], size):
            idx = np.arange(s, min(s + size, data["n"]))
            obs, mask = tensors(policy.device, data, idx)
            g[idx] = policy.get_distribution(obs, action_masks=mask).distribution.probs.argmax(-1).cpu().numpy()
    return g


def tensors(device, data: dict, idx) -> tuple[dict, np.ndarray]:
    import torch as th
    return {k: th.as_tensor(v[idx], device=device) for k, v in data["obs"].items()}, data["mask"][idx]


_TEACHERS: dict[int, dict] = {}                      # id(model) -> state, never an attribute of the model


def _rollout_probe(model, rng):
    import torch as th
    rb = model.rollout_buffer
    n = rb.buffer_size * rb.n_envs
    pick = rng.choice(n, size=min(KL_STATES, n), replace=False)
    spaces = model.observation_space.spaces
    obs = {k: th.as_tensor(v.reshape(n, *spaces[k].shape)[pick], device=model.device) for k, v in rb.observations.items()}
    return obs, rb.action_masks.reshape(n, -1)[pick]


def teacher_step(model) -> dict | None:
    """After one PPO update: count it; while the count is at most LAST_UPDATE, one imitation step and its log row."""
    import torch as th
    t = _TEACHERS[id(model)]
    t["update"] += 1
    u = t["update"]
    if u > t["last"]:
        if not t["off_logged"]:
            t["off_logged"] = True
            with open(t["log"], "a") as f:
                f.write(json.dumps({"update": u, "num_timesteps": int(model.num_timesteps), "teacher": "off"}) + "\n")
        return None
    t0 = time.perf_counter()
    data, pol = t["data"], model.policy
    pol.set_training_mode(True)
    rng = np.random.default_rng([TAG, int(t["seed"]), u, 1])
    p_obs, p_mask = _rollout_probe(model, rng)
    with th.no_grad():
        before = th.log_softmax(pol.get_distribution(p_obs, action_masks=p_mask).distribution.logits, -1)
    idx = batch_indices(data["copier"], data["kind"], t["seed"], u, t["batch"])
    obs, mask = tensors(model.device, data, idx)
    dist = pol.get_distribution(obs, action_masks=mask)
    ce = shop_ce(dist.distribution.logits, th.as_tensor(data["label"][idx], device=model.device)).mean()
    pol.optimizer.zero_grad()
    (t["coef"] * ce).backward()
    th.nn.utils.clip_grad_norm_(pol.parameters(), model.max_grad_norm)
    pol.optimizer.step()
    acc_batch = float((dist.distribution.probs.argmax(-1).detach().cpu().numpy() == data["label"][idx]).mean())
    pol.set_training_mode(False)
    with th.no_grad():
        after = th.log_softmax(pol.get_distribution(p_obs, action_masks=p_mask).distribution.logits, -1)
        kl = float((before.exp() * (before - after)).sum(-1).mean())
    rec = {"update": u, "num_timesteps": int(model.num_timesteps), "ce": round(ce.item(), 5),
           "acc_batch": round(acc_batch, 4), "kl_rollout": kl, "batch": composition(data["copier"], data["kind"], idx),
           "agree": agreement(greedy_actions(pol, data), data), "seconds": round(time.perf_counter() - t0, 3)}
    for k in ("ce", "acc_batch", "kl_rollout"):
        model.logger.record(f"shop_teacher/{k}", rec[k])
    model.logger.record("shop_teacher/agree", rec["agree"]["all"])
    with open(t["log"], "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def check_spaces(model, data: dict) -> None:
    spaces = model.observation_space.spaces
    bad = {k: (spaces[k].shape if k in spaces else None, v.shape[1:]) for k, v in data["obs"].items()
           if k not in spaces or tuple(spaces[k].shape) != v.shape[1:]}
    if bad or set(spaces) != set(data["obs"]) or int(model.action_space.n) != bank.MASK_LEN:
        raise SystemExit(f"shop teacher: the labels do not fit the model (obs {bad}, actions {model.action_space.n})")


def hook(model, data: dict, seed: int, log_path: Path, last: int = LAST_UPDATE) -> None:
    """Hook the teacher on `data` (`shop26_bank.stack`) into `model.train`; `attach` is the pinned route to it."""
    if id(model) in _TEACHERS or getattr(type(model), "_teacher", False):
        raise RuntimeError("shop teacher: this model already has a teacher")
    check_spaces(model, data)
    batch_indices(data["copier"], data["kind"], seed, 1)          # the rule is satisfiable on these labels
    base = type(model)

    def _train(self) -> None:
        base.train(self)
        teacher_step(self)

    model.__class__ = type(f"ShopTeacher{base.__name__}", (base,), {"train": _train, "_teacher": True})
    _TEACHERS[id(model)] = {"data": data, "seed": int(seed), "coef": COEF, "batch": BATCH, "last": int(last),
                            "log": Path(log_path), "update": 0, "off_logged": False}


def attach(model, out_root, lineage: str, seed: int, log_path: Path, listing_path: Path = bank.LISTING,
           last: int = LAST_UPDATE) -> dict:
    """Load and check the bank (`shop26_bank.load`: pins, floors, every label) before the first update, then hook the
    teacher into `model.train`. Returns the manifest entry."""
    b = bank.load(out_root, lineage, "fit", listing_path)
    data = bank.stack(b["labels"])
    hook(model, data, seed, log_path, last)
    counts = {name: {k: int(s.sum()) for k, s in sel.items()} for name, sel in groups(data).items()}
    return {"version": VERSION, "out_root": str(out_root), "lineage": lineage, "listing": str(listing_path),
            "sha256": b["sha256"], "labels_digest": b["digest"], "firings": len(b["rows"]), "n_labels": data["n"],
            "counts": counts, "blueprint_kind": composition(data["copier"], data["kind"], np.arange(data["n"])),
            "coef": COEF, "batch": min(BATCH, data["n"]), "on_updates": [1, int(last)], "off_from_update": int(last) + 1,
            "seed": int(seed), "batch_rule": BATCH_RULE, "loss": "masked CE of the label row over its saved full mask",
            "module_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "bank_module_sha256": hashlib.sha256(Path(bank.__file__).read_bytes()).hexdigest()}
