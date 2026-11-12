"""shop08 model migration: shop04c_sK/final.zip -> shop08r_init_sK.zip (notes/decisions/shop08_plan.md 3.5, gate A2 M0).

    .balatro/bin/python scripts/shop08_migrate.py SRC.zip OUT.zip [--no-verify]

The treatment starts from its parent with one new input: the SWAP column (observation column 62) of obs["shop_actions"].
`ShopHeadPolicy.shop_row` reads `[cols 0-57, cols 59-61, key_emb(8)]` = 69 inputs at 62 columns and
`[cols 0-57, cols 59-62, key_emb(8)]` = 70 at 63 (`shop_head.shop_logits` drops the KEY column 58). The new weight is

    W'[:, 0:61] = W[:, 0:61];  W'[:, 61] = 0;  W'[:, 62:70] = W[:, 61:69]

(input index 61 = observation column 62 = SWAP). With swaps masked the migrated model then acts exactly as its parent.

What the migration does, at the zip-member level (never through `model.save`, so every other saved field is the
parent's byte for byte):
- `data`: only the `observation_space` entry changes (`shop_actions` (32, 62) -> (32, 63); every other subspace and the
  key order kept); the JSON is re-dumped with SB3's `indent=4`, which reproduces the parent's text exactly.
- `policy.pth`: only `shop_row.weight` changes. Every other tensor is the parent's. A missing or unexpected key, or any
  other shape difference from the policy built on the 63-wide space, is refused (no `strict=False`).
- `policy.optimizer.pth` (Adam): each state entry is matched to its parameter by name, through the optimizer's own
  parameter list and identity in both models (old model loaded from SRC, new policy built on the new space). Every
  unchanged tensor keeps its state; `exp_avg` / `exp_avg_sq` of `shop_row.weight` get the column map with the new
  column zero; step counts kept; param_groups kept.
- `pytorch_variables.pth`, `_stable_baselines3_version`, `system_info.txt`: copied byte for byte; member order, dates
  and compression as the parent's. `num_timesteps` is therefore unchanged (= START).

`verify` (run by default) then loads OUT with `MaskablePPO.load(out, env=<flag-on env>)`, checks every tensor and every
optimizer state by parameter name against the parent, checks that a flag-off env is refused, runs
`shop02_checks.untrunk(src, out)`, and runs the whole-zip diff (`zip_diff`): every member and every `data` field other
than the observation space, `shop_row.weight` and its two Adam moments must equal the parent's; anything else fails.
The script prints a JSON summary with both sha256s.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import io
import json
import sys
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shop_head import EMB, HIDDEN  # noqa: E402
from shop_view import KEY, N_FEATURES, N_FEATURES_SWAPS, SWAP  # noqa: E402

ROW = "shop_row.weight"
MOMENTS = ("exp_avg", "exp_avg_sq")
OBS_KEY = "shop_actions"
MEMBERS = ("data", "pytorch_variables.pth", "policy.pth", "policy.optimizer.pth", "_stable_baselines3_version",
           "system_info.txt")
ENV_FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)   # reevaluate.ROWS shop04c / shop08r

# shop_row's input index of observation column c is c for c < KEY and c - 1 for c > KEY (KEY feeds the embedding)
assert KEY < SWAP == N_FEATURES_SWAPS - 1 == N_FEATURES, "shop08: SWAP must be the last column, after KEY"
OLD_IN = N_FEATURES - 1             # 61 row columns; + EMB (8) = 69
NEW_COL = SWAP - 1                  # 61: the SWAP input
OLD_SHAPE = (HIDDEN, OLD_IN + EMB)  # (64, 69)
NEW_SHAPE = (HIDDEN, OLD_IN + 1 + EMB)  # (64, 70)


class MigrationError(ValueError):
    """The source does not map onto the 63-wide model exactly as plan 3.5 says."""


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ pure tensor maps
def map_columns(w):
    """(H, 69) -> (H, 70): the old columns 0-60 in place, a zero column at input 61 (SWAP), old 61-68 at 62-69."""
    import torch as th
    if w.dim() != 2:
        raise MigrationError(f"{ROW} must be 2-D, got {tuple(w.shape)}")
    out = th.zeros((w.shape[0], w.shape[1] + 1), dtype=w.dtype, device=w.device)
    out[:, :NEW_COL] = w[:, :NEW_COL]
    out[:, NEW_COL + 1:] = w[:, NEW_COL:]
    return out


def migrate_state_dict(old_sd: dict, new_shapes: dict[str, tuple]) -> OrderedDict:
    """The new policy state dict, in the old dict's key order. Refuses missing / unexpected keys and any shape
    difference other than `shop_row.weight` (H, 69) -> (H, 70)."""
    missing = [k for k in new_shapes if k not in old_sd]
    unexpected = [k for k in old_sd if k not in new_shapes]
    if missing or unexpected:
        raise MigrationError(f"state dict keys differ: missing {missing}, unexpected {unexpected}")
    out = OrderedDict()
    for k, v in old_sd.items():
        old, new = tuple(v.shape), tuple(new_shapes[k])
        if k == ROW:
            if old != OLD_SHAPE or new != NEW_SHAPE:
                raise MigrationError(f"{ROW}: {old} -> {new} is not {OLD_SHAPE} -> {NEW_SHAPE}")
            out[k] = map_columns(v)
        elif old != new:
            raise MigrationError(f"{k}: shape {old} -> {new}; only {ROW} may change")
        else:
            out[k] = v
    return out


def migrate_optimizer(old_opt: dict, old_names: list[str], new_names: list[str], new_shapes: dict[str, tuple],
                      new_group_sizes: list[int] | None = None) -> dict:
    """The new Adam state dict. `old_names[i]` / `new_names[i]` name the parameter at optimizer index i in each model
    (from the optimizer's parameter list and identity). State is moved by name; `shop_row.weight`'s moments get the
    column map (new column zero); step counts and param_groups kept."""
    if sorted(old_names) != sorted(new_names) or len(set(old_names)) != len(old_names):
        raise MigrationError(f"optimizer parameter names differ: {sorted(set(old_names) ^ set(new_names))}")
    new_index = {n: i for i, n in enumerate(new_names)}
    state = {}
    for i, st in old_opt["state"].items():
        name = old_names[int(i)]
        new_st = {}
        for f, v in st.items():
            if name == ROW and f in MOMENTS:
                v = map_columns(v)
                if tuple(v.shape) != tuple(new_shapes[name]):
                    raise MigrationError(f"{name}.{f}: {tuple(v.shape)} != {tuple(new_shapes[name])}")
            elif hasattr(v, "shape") and v.dim() > 0 and tuple(v.shape) != tuple(new_shapes[name]):
                raise MigrationError(f"{name}.{f}: shape {tuple(v.shape)} vs parameter {tuple(new_shapes[name])}")
            new_st[f] = v
        state[new_index[name]] = new_st
    # torch's load_state_dict pairs each group's saved "params" positionally with the live optimizer's parameters, so
    # each group lists the new optimizer's own indices in its own order; a group must hold the same names in both
    groups = copy.deepcopy(old_opt["param_groups"])
    sizes = new_group_sizes or [len(new_names)]
    if len(sizes) != len(groups) or sum(sizes) != len(new_names):
        raise MigrationError(f"optimizer group layout differs: {[len(g['params']) for g in groups]} -> {sizes}")
    start = 0
    for g, n in zip(groups, sizes):
        idx = list(range(start, start + n))
        if sorted(old_names[int(i)] for i in g["params"]) != sorted(new_names[i] for i in idx):
            raise MigrationError("an optimizer group holds different parameters in the two models")
        g["params"] = idx
        start += n
    return {"state": state, "param_groups": groups}


def optimizer_names(policy) -> list[str]:
    """Name of the parameter at each optimizer index (state_dict order), by identity with named_parameters()."""
    names = {id(p): n for n, p in policy.named_parameters()}
    out = [names.get(id(p)) for g in policy.optimizer.param_groups for p in g["params"]]
    if None in out:
        raise MigrationError("an optimizer parameter has no name in the policy")
    if sorted(out) != sorted(names.values()):
        raise MigrationError("the optimizer does not hold every named parameter exactly once")
    return out


# ------------------------------------------------------------------------------------------------ spaces and zips
def space_of(entry: dict):
    import cloudpickle
    return cloudpickle.loads(base64.b64decode(entry[":serialized:"]))


def widen_space(old):
    """The parent's Dict with only shop_actions widened from 62 to 63 columns (same rows, bounds, dtype, key order)."""
    import gymnasium as gym
    import numpy as np
    box = old.spaces[OBS_KEY]
    if box.shape[1] != N_FEATURES:
        raise MigrationError(f"{OBS_KEY} space {box.shape} is not {N_FEATURES} wide")
    if not (np.all(np.isneginf(box.low)) and np.all(np.isposinf(box.high))):
        raise MigrationError(f"{OBS_KEY} bounds are not (-inf, inf)")
    new = gym.spaces.Dict({k: (gym.spaces.Box(low=-np.inf, high=np.inf, shape=(box.shape[0], N_FEATURES_SWAPS), dtype=box.dtype)
                               if k == OBS_KEY else v) for k, v in old.spaces.items()})
    if list(new.spaces) != list(old.spaces):
        raise MigrationError("the widened space changed the key order")
    return new


def space_entry(space) -> dict:
    from stable_baselines3.common.save_util import data_to_json
    return json.loads(data_to_json({"observation_space": space}))["observation_space"]


def read_zip(path) -> tuple[list[zipfile.ZipInfo], dict[str, bytes]]:
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        return infos, {i.filename: z.read(i.filename) for i in infos}


def torch_load(blob: bytes):
    import torch as th
    return th.load(io.BytesIO(blob), map_location="cpu", weights_only=False)


def torch_bytes(obj) -> bytes:
    import torch as th
    buf = io.BytesIO()
    th.save(obj, buf)
    return buf.getvalue()


def write_zip(path, infos: list[zipfile.ZipInfo], blobs: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as z:
        for i in infos:
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type, zi.external_attr, zi.create_system = i.compress_type, i.external_attr, i.create_system
            z.writestr(zi, blobs[i.filename])


def build_new_policy(old_model, new_space):
    """The policy MaskablePPO._setup_model would build on the new space (same class, kwargs, schedule), on the CPU."""
    return old_model.policy_class(new_space, old_model.action_space, old_model.lr_schedule, **old_model.policy_kwargs).to("cpu")


def migrate(src, out, verify_env: bool = True) -> dict:
    """Write OUT from SRC (plan 3.5) and return the summary; `verify_env` also runs `verify` (needs jackdaw)."""
    from sb3_contrib import MaskablePPO
    src, out = Path(src), Path(out)
    infos, blobs = read_zip(src)
    names = [i.filename for i in infos]
    if sorted(names) != sorted(MEMBERS):
        raise MigrationError(f"{src}: members {names}, expected {list(MEMBERS)}")
    raw = blobs["data"].decode()
    data = json.loads(raw, object_pairs_hook=OrderedDict)
    if json.dumps(data, indent=4) != raw:
        raise MigrationError(f"{src}: data does not re-dump byte for byte with indent=4")
    old_space = space_of(data["observation_space"])
    new_space = widen_space(old_space)
    data["observation_space"] = space_entry(new_space)
    old_model = MaskablePPO.load(str(src), device="cpu")
    new_policy = build_new_policy(old_model, new_space)
    new_shapes = {k: tuple(v.shape) for k, v in new_policy.state_dict().items()}
    old_sd = torch_load(blobs["policy.pth"])
    new_sd = migrate_state_dict(old_sd, new_shapes)
    new_policy.load_state_dict(new_sd, strict=True)          # every key, every shape
    old_opt = torch_load(blobs["policy.optimizer.pth"])
    old_names, new_names = optimizer_names(old_model.policy), optimizer_names(new_policy)
    param_shapes = {n: tuple(p.shape) for n, p in new_policy.named_parameters()}
    new_opt = migrate_optimizer(old_opt, old_names, new_names, param_shapes,
                                [len(g["params"]) for g in new_policy.optimizer.param_groups])
    new_policy.optimizer.load_state_dict(new_opt)            # same group layout and sizes, or torch raises
    out_blobs = dict(blobs)
    out_blobs["data"] = json.dumps(data, indent=4).encode()
    out_blobs["policy.pth"] = torch_bytes(new_sd)
    out_blobs["policy.optimizer.pth"] = torch_bytes(new_opt)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_zip(out, infos, out_blobs)
    summary = {"src": str(src), "src_sha256": sha256(src), "out": str(out), "out_sha256": sha256(out),
               "num_timesteps": int(data["num_timesteps"]), "shop_actions": [list(old_space[OBS_KEY].shape), list(new_space[OBS_KEY].shape)],
               ROW: [list(old_sd[ROW].shape), list(new_sd[ROW].shape)], "new_input_index": NEW_COL,
               "optimizer_index_of": {ROW: [old_names.index(ROW), new_names.index(ROW)]},
               "optimizer_order_same": old_names == new_names}
    if verify_env:
        summary["verify"] = verify(src, out)
    return summary


# ------------------------------------------------------------------------------------------------ whole-zip diff
def _equal(a, b) -> bool:
    import torch as th
    if isinstance(a, th.Tensor) or isinstance(b, th.Tensor):
        return isinstance(a, th.Tensor) and isinstance(b, th.Tensor) and a.dtype == b.dtype and a.shape == b.shape and th.equal(a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return type(a) is type(b) and len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def zip_diff(src, out, row_index: int | None = None) -> dict:
    """Every difference between two SB3 zips, member by member and field by field. Expected (plan 3.5): `data`
    field `observation_space` (only its `shop_actions` subspace), `policy.pth` `shop_row.weight`, and the two Adam
    moments of optimizer index `row_index` (inferred as the one entry whose moment shapes differ when None). Returns
    {"members", "identical_members", "differences": [...], "unexpected": [...]}."""
    si, sb = read_zip(src)
    oi, ob = read_zip(out)
    rep: dict[str, Any] = {"members": [i.filename for i in si], "identical_members": [], "differences": [], "unexpected": []}

    def diff(member: str, field: str, detail: str, expected: bool) -> None:
        rep["differences"].append({"member": member, "field": field, "detail": detail, "expected": expected})
        if not expected:
            rep["unexpected"].append(f"{member}:{field}: {detail}")

    if [i.filename for i in si] != [i.filename for i in oi]:
        diff("<zip>", "file list", f"{[i.filename for i in si]} -> {[i.filename for i in oi]}", False)
    for name in [i.filename for i in si]:
        if name not in ob:
            continue
        a, b = sb[name], ob[name]
        if a == b:
            rep["identical_members"].append(name)
            continue
        if name == "data":
            da, db = json.loads(a, object_pairs_hook=OrderedDict), json.loads(b, object_pairs_hook=OrderedDict)
            if list(da) != list(db):
                diff(name, "<keys>", f"{list(da)} -> {list(db)}", False)
            for k in da:
                if k in db and da[k] != db[k]:
                    if k != "observation_space":
                        diff(name, k, "value differs", False)
                        continue
                    sa, sb_ = space_of(da[k]), space_of(db[k])
                    if list(sa.spaces) != list(sb_.spaces):
                        diff(name, k, "subspace keys differ", False)
                    for sk in sa.spaces:
                        if sk in sb_.spaces and sa[sk] != sb_[sk]:
                            ok = sk == OBS_KEY and sa[sk].shape == (sa[sk].shape[0], N_FEATURES) and \
                                 sb_[sk].shape == (sa[sk].shape[0], N_FEATURES_SWAPS) and sa[sk].dtype == sb_[sk].dtype
                            diff(name, f"{k}.{sk}", f"{sa[sk]} -> {sb_[sk]}", ok)
        elif name == "policy.pth":
            pa, pb = torch_load(a), torch_load(b)
            if list(pa) != list(pb):
                diff(name, "<keys>", "state dict keys or order differ", False)
            for k in pa:
                if k in pb and not _equal(pa[k], pb[k]):
                    ok = k == ROW and _equal(map_columns(pa[k]), pb[k])
                    diff(name, k, f"{tuple(pa[k].shape)} -> {tuple(pb[k].shape)}" + ("" if ok else " (not the column map)"), ok)
        elif name == "policy.optimizer.pth":
            oa, ob_ = torch_load(a), torch_load(b)
            if list(oa) != list(ob_):
                diff(name, "<keys>", f"{list(oa)} -> {list(ob_)}", False)
            if not _equal(oa.get("param_groups"), ob_.get("param_groups")):
                diff(name, "param_groups", "differ", False)
            sa, sb_ = oa.get("state", {}), ob_.get("state", {})
            if list(sa) != list(sb_):
                diff(name, "state keys", f"{list(sa)} -> {list(sb_)}", False)
            idx = row_index
            if idx is None:
                cand = [i for i in sa if i in sb_ and any(f in sa[i] and f in sb_[i] and sa[i][f].shape != sb_[i][f].shape for f in MOMENTS)]
                idx = cand[0] if len(cand) == 1 else None
            for i in sa:
                if i not in sb_:
                    continue
                if list(sa[i]) != list(sb_[i]):
                    diff(name, f"state[{i}]", "fields differ", False)
                for f in sa[i]:
                    if f in sb_[i] and not _equal(sa[i][f], sb_[i][f]):
                        ok = i == idx and f in MOMENTS and _equal(map_columns(sa[i][f]), sb_[i][f])
                        diff(name, f"state[{i}].{f}", f"{tuple(sa[i][f].shape)} -> {tuple(sb_[i][f].shape)}", ok)
        else:
            diff(name, "<bytes>", "member bytes differ", False)
    return rep


# ------------------------------------------------------------------------------------------------ verification
def flag_env(swaps: bool):
    from evaluate import make_env
    return make_env(seed_prefix="EVAL", shop_swaps=swaps, **ENV_FLAGS)


def verify(src, out) -> dict:
    """A2 M0 on the written file: load OUT with a flag-on env, compare by parameter name with SRC, refuse flag-off,
    untrunk, and the whole-zip diff. Raises MigrationError on any failure; returns the evidence."""
    import torch as th
    from sb3_contrib import MaskablePPO
    import shop02_checks
    on, off = flag_env(True), flag_env(False)
    old = MaskablePPO.load(str(src), device="cpu")
    new = MaskablePPO.load(str(out), env=on, device="cpu")
    ev: dict[str, Any] = {"loads_flag_on": True, "last_obs_after_load": None if new._last_obs is None else "set"}  # noqa: SLF001
    if new.observation_space != on.observation_space:
        raise MigrationError("OUT's observation space is not the flag-on env's")
    try:
        MaskablePPO.load(str(out), env=off, device="cpu")
        raise MigrationError("OUT loaded with a flag-off (62-wide) env")
    except ValueError as e:
        ev["refuses_flag_off"] = str(e).splitlines()[0][:160]
    po, pn = dict(old.policy.named_parameters()), dict(new.policy.named_parameters())
    if list(po) != list(pn):
        raise MigrationError("named parameters differ")
    bad = []
    for n, p in po.items():
        q = pn[n]
        want = map_columns(p.data) if n == ROW else p.data
        if not _equal(want, q.data):
            bad.append(f"tensor {n}")
        if n == ROW and not (th.all(q.data[:, NEW_COL] == 0) and th.equal(q.data[:, :NEW_COL], p.data[:, :NEW_COL])
                            and th.equal(q.data[:, NEW_COL + 1:], p.data[:, NEW_COL:])):
            bad.append(f"{ROW} column map")
        so, sn = old.policy.optimizer.state.get(p, {}), new.policy.optimizer.state.get(q, {})
        if list(so) != list(sn):
            bad.append(f"optimizer fields {n}: {list(so)} vs {list(sn)}")
            continue
        for f in so:
            w = map_columns(so[f]) if (n == ROW and f in MOMENTS) else so[f]
            if not _equal(w, sn[f]):
                bad.append(f"optimizer {n}.{f}")
            if n == ROW and f in MOMENTS and not th.all(sn[f][:, NEW_COL] == 0):
                bad.append(f"optimizer {n}.{f} new column not zero")
    bo, bn = {n: dict(b.named_buffers()) for n, b in (("o", old.policy), ("n", new.policy))}.values()
    if list(bo) != list(bn) or any(not _equal(bo[k], bn[k]) for k in bo):
        bad.append("buffers differ")
    for g_old, g_new in zip(old.policy.optimizer.param_groups, new.policy.optimizer.param_groups):
        if {k: v for k, v in g_old.items() if k != "params"} != {k: v for k, v in g_new.items() if k != "params"}:
            bad.append("optimizer param_group hyperparameters differ")
    if new.num_timesteps != old.num_timesteps:
        bad.append(f"num_timesteps {old.num_timesteps} -> {new.num_timesteps}")
    row_old = optimizer_names(old.policy).index(ROW)
    row_new = optimizer_names(new.policy).index(ROW)
    ev.update({"num_timesteps": int(new.num_timesteps), "n_params": len(po),
               "optimizer_states": sum(1 for p in po.values() if old.policy.optimizer.state.get(p)),
               "optimizer_index_of_shop_row": [row_old, row_new],
               "adam_step_shop_row": float(new.policy.optimizer.state[pn[ROW]]["step"]) if new.policy.optimizer.state.get(pn[ROW]) else None})
    _, ut = shop02_checks.untrunk(str(src), str(out))
    ev["untrunk"] = {"trunk_tensors": ut["trunk_tensors"], "moved_trunk": ut["moved_trunk"]}
    zd = zip_diff(src, out, row_index=row_old if row_old == row_new else None)
    ev["zip_diff"] = zd
    if zd["unexpected"]:
        bad.append(f"whole-zip diff: {zd['unexpected']}")
    if bad:
        raise MigrationError(f"verification failed: {bad}")
    ev["ok"] = True
    return ev


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--no-verify", action="store_true", help="skip the env-based verification (needs jackdaw)")
    a = ap.parse_args(argv)
    if Path(a.out).exists():
        raise SystemExit(f"{a.out} exists; refusing to overwrite")
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):           # SB3's "Wrapping the env ..." lines stay off the JSON
        summary = migrate(a.src, a.out, verify_env=not a.no_verify)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
