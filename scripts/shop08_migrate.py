"""shop08 model migration: shop04c_sK/final.zip -> shop08r_init_sK.zip (notes/decisions/shop08_plan.md 3.5, gate A2 M0,
as amended by AM1: notes/decisions/advisor/rust_port/shop08_a3_escalation_sol_r1.md findings 2 and 5).

    .balatro/bin/python scripts/shop08_migrate.py SRC.zip OUT.zip [--swap-bias B] [--no-verify]

The treatment starts from its parent with one new input, the SWAP column (observation column 62) of obs["shop_actions"],
and (AM1) one new parameter, `shop_swap_bias`: a learnable scalar the head adds to the logit of every row whose SWAP
column is 1 (`shop_head.shop_logits`). Its starting value B comes from `scripts/shop08_calibrate.py`; this script only
writes it (default 0.0). `ShopHeadPolicy.shop_row` reads `[cols 0-57, cols 59-61, key_emb(8)]` = 69 inputs at 62
columns and `[cols 0-57, cols 59-62, key_emb(8)]` = 70 at 63 (`shop_head.shop_logits` drops the KEY column 58). The new
weight is

    W'[:, 0:61] = W[:, 0:61];  W'[:, 61] = 0;  W'[:, 62:70] = W[:, 61:69]

(input index 61 = observation column 62 = SWAP). With swaps masked the migrated model then acts exactly as its parent
(no legal row has SWAP = 1, so the scalar changes no legal logit).

What the migration does, at the zip-member level (never through `model.save`, so every other saved field is the
parent's byte for byte):
- `data`: only the `observation_space` entry changes (`shop_actions` (32, 62) -> (32, 63); every other subspace and the
  key order kept); the JSON is re-dumped with SB3's `indent=4`, which reproduces the parent's text exactly.
- `policy.pth`: `shop_row.weight` gets the column map and `shop_swap_bias` (float32, shape ()) is inserted at the
  position the new policy's state dict gives it; every other tensor is the parent's, in the parent's order. The new
  policy (built on the 63-wide space) must have exactly the parent's keys plus `shop_swap_bias`: any other missing or
  extra key, any other shape difference, or a different order of the inherited keys is refused (no `strict=False`).
- `policy.optimizer.pth` (Adam): saved indices are positions in the optimizer's parameter list, and `shop_swap_bias`
  (a root-level parameter) takes position 1, so every later index moves by one. Each state entry is therefore matched
  to its parameter by name, through the optimizer's own parameter list and identity in both models (old model loaded
  from SRC, new policy built on the new space), and written at the new policy's index of that name. Every inherited
  state is kept (moments, per-parameter step counts); `exp_avg` / `exp_avg_sq` of `shop_row.weight` get the column
  map with the new column zero. `shop_swap_bias` gets an explicit fresh state `{step: 0.0 (float32, as torch's lazy
  init), exp_avg: 0, exp_avg_sq: 0}`, the exact state Adam would create lazily at its first update (a test checks one
  update from either is bitwise equal); no inherited step count is copied into it. Each new param group lists the new
  indices of its parameters: the group holding `shop_swap_bias` (the policy's one ordinary group) grows by exactly that
  one parameter; every group's hyperparameters are unchanged.
- `pytorch_variables.pth`, `_stable_baselines3_version`, `system_info.txt`: copied byte for byte; member order, dates
  and compression as the parent's. `num_timesteps` is therefore unchanged (= START).

`verify` (run by default) then loads OUT with `MaskablePPO.load(out, env=<flag-on env>)`, checks every tensor and every
optimizer state by parameter name against the parent, the scalar's value (when given) and fresh state and its single
group membership, checks that a flag-off env is refused, runs `shop02_checks.untrunk(src, out)`, and runs the whole-zip
diff (`zip_diff`) with the index-to-name maps of the two loaded policies. The diff's allowlist: the observation space's
`shop_actions`, `shop_row.weight` and its two Adam moments (the column map), the inserted `shop_swap_bias` key, its fresh
Adam state, the param group that gained it, and the index remap (contents equal by name). Anything else fails. The
script prints a JSON summary with both sha256s.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import io
import json
import math
import struct
import sys
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shop_head import EMB, HIDDEN  # noqa: E402
from shop_view import KEY, N_FEATURES, N_FEATURES_SWAPS, SWAP  # noqa: E402

ROW = "shop_row.weight"
BIAS = "shop_swap_bias"             # AM1: the swap-logit scalar (scripts/shop_head.py), the one new parameter
MOMENTS = ("exp_avg", "exp_avg_sq")
ADAM_FIELDS = ("step",) + MOMENTS   # torch Adam's per-parameter state (amsgrad off), in its lazy-init order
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
    """The source does not map onto the 63-wide model exactly as plan 3.5 / AM1 say."""


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def f32_hex(x: float) -> str:
    """The float32 bit pattern of x (big-endian hex), for exact provenance of the scalar."""
    return struct.pack(">f", float(x)).hex()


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


def bias_tensor(b: float):
    """The scalar as saved: float32, shape (). Refuses a nonfinite value."""
    import torch as th
    t = th.tensor(float(b), dtype=th.float32)
    if not bool(th.isfinite(t)):
        raise MigrationError(f"{BIAS} = {b!r} is not finite in float32")
    return t


def fresh_adam_state(step_like=None) -> dict:
    """The state torch Adam creates lazily for a scalar parameter at its first update (amsgrad off): step 0 (a float32
    scalar tensor unless the inherited steps use another dtype), zero moments of shape ()."""
    import torch as th
    step_dtype = step_like.dtype if isinstance(step_like, th.Tensor) else th.float32
    return {"step": th.zeros((), dtype=step_dtype), "exp_avg": th.zeros((), dtype=th.float32),
            "exp_avg_sq": th.zeros((), dtype=th.float32)}


def is_fresh_state(st: dict) -> bool:
    import torch as th
    return (list(st) == list(ADAM_FIELDS) and all(isinstance(st[f], th.Tensor) and st[f].shape == () for f in ADAM_FIELDS)
            and float(st["step"]) == 0.0 and all(float(st[f]) == 0.0 for f in MOMENTS))


def migrate_state_dict(old_sd: dict, new_shapes: dict[str, tuple], swap_bias: float = 0.0) -> OrderedDict:
    """The new policy state dict, in the new policy's key order (`new_shapes` order). The new model must hold exactly
    the old keys plus `shop_swap_bias` (shape ()), the inherited keys in the old order; only `shop_row.weight` may
    change shape, (H, 69) -> (H, 70). The scalar is written as float32(swap_bias)."""
    if BIAS in old_sd:
        raise MigrationError(f"the source already has {BIAS}")
    if BIAS not in new_shapes or tuple(new_shapes[BIAS]) != ():
        raise MigrationError(f"the new model must have the scalar {BIAS} (shape ()), got {new_shapes.get(BIAS)}")
    inherited = [k for k in new_shapes if k != BIAS]
    missing = [k for k in inherited if k not in old_sd]
    unexpected = [k for k in old_sd if k not in new_shapes]
    if missing or unexpected:
        raise MigrationError(f"state dict keys differ beyond {BIAS}: missing {missing}, unexpected {unexpected}")
    if inherited != list(old_sd):
        raise MigrationError("the inherited state dict keys are in a different order")
    out = OrderedDict()
    for k in new_shapes:
        if k == BIAS:
            out[k] = bias_tensor(swap_bias)
            continue
        v = old_sd[k]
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
                      new_groups: list[list[str]] | None = None) -> dict:
    """The new Adam state dict. `old_names[i]` / `new_names[i]` name the parameter at optimizer index i in each model
    (from the optimizer's parameter list and identity); `new_groups` the names in each new param group, in order
    (default: one group of `new_names`). The new optimizer holds exactly the old names plus `shop_swap_bias`. State is
    moved by name to the new index; `shop_row.weight`'s moments get the column map (new column zero); inherited step
    counts kept; `shop_swap_bias` gets a fresh state. Each group keeps its hyperparameters and lists its new indices;
    exactly one group gains `shop_swap_bias`, and every group holds the same inherited names as before."""
    if len(set(old_names)) != len(old_names) or len(set(new_names)) != len(new_names):
        raise MigrationError("a parameter appears twice in an optimizer")
    if BIAS in old_names or sorted(old_names + [BIAS]) != sorted(new_names):
        raise MigrationError(f"optimizer parameters must be the old ones plus {BIAS}: "
                             f"{sorted(set(old_names + [BIAS]) ^ set(new_names))}")
    new_index = {n: i for i, n in enumerate(new_names)}
    state = {}
    step_like = None
    for i, st in old_opt["state"].items():
        name = old_names[int(i)]
        if list(st) != list(ADAM_FIELDS):
            raise MigrationError(f"{name}: Adam state fields {list(st)}, expected {list(ADAM_FIELDS)}")
        new_st = {}
        for f, v in st.items():
            if name == ROW and f in MOMENTS:
                v = map_columns(v)
                if tuple(v.shape) != tuple(new_shapes[name]):
                    raise MigrationError(f"{name}.{f}: {tuple(v.shape)} != {tuple(new_shapes[name])}")
            elif hasattr(v, "shape") and v.dim() > 0 and tuple(v.shape) != tuple(new_shapes[name]):
                raise MigrationError(f"{name}.{f}: shape {tuple(v.shape)} vs parameter {tuple(new_shapes[name])}")
            new_st[f] = v
        step_like = step_like if step_like is not None else st["step"]
        state[new_index[name]] = new_st
    state[new_index[BIAS]] = fresh_adam_state(step_like)
    # torch's load_state_dict pairs each group's saved "params" positionally with the live optimizer's parameters, so
    # each group lists the new optimizer's own indices in its own order
    groups = copy.deepcopy(old_opt["param_groups"])
    new_groups = new_groups or [list(new_names)]
    if [n for g in new_groups for n in g] != list(new_names):
        raise MigrationError("the new groups do not list the new optimizer's parameters in order")
    if len(new_groups) != len(groups):
        raise MigrationError(f"optimizer group layout differs: {len(groups)} -> {len(new_groups)} groups")
    if sum(BIAS in g for g in new_groups) != 1:
        raise MigrationError(f"{BIAS} must be in exactly one param group")
    if any(g.get("amsgrad") for g in groups):
        raise MigrationError("amsgrad groups are not supported (the fresh state has no max_exp_avg_sq)")
    start = 0
    for g, ng in zip(groups, new_groups):
        if sorted(old_names[int(i)] for i in g["params"]) != sorted(n for n in ng if n != BIAS):
            raise MigrationError("an optimizer group holds different inherited parameters in the two models")
        g["params"] = list(range(start, start + len(ng)))
        start += len(ng)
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


def optimizer_groups(policy) -> list[list[str]]:
    """The parameter names of each optimizer param group, in order."""
    names = {id(p): n for n, p in policy.named_parameters()}
    return [[names[id(p)] for p in g["params"]] for g in policy.optimizer.param_groups]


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


def migrate(src, out, swap_bias: float = 0.0, verify_env: bool = True) -> dict:
    """Write OUT from SRC (plan 3.5, AM1) with `shop_swap_bias` = float32(swap_bias) and return the summary;
    `verify_env` also runs `verify` (needs jackdaw)."""
    import torch as th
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
    if getattr(new_policy, BIAS, None) is None or getattr(new_policy, BIAS).dtype != th.float32:
        raise MigrationError(f"the new policy has no float32 {BIAS}")
    new_shapes = {k: tuple(v.shape) for k, v in new_policy.state_dict().items()}
    old_sd = torch_load(blobs["policy.pth"])
    new_sd = migrate_state_dict(old_sd, new_shapes, swap_bias)
    new_policy.load_state_dict(new_sd, strict=True)          # every key, every shape
    old_opt = torch_load(blobs["policy.optimizer.pth"])
    old_names, new_names = optimizer_names(old_model.policy), optimizer_names(new_policy)
    param_shapes = {n: tuple(p.shape) for n, p in new_policy.named_parameters()}
    new_opt = migrate_optimizer(old_opt, old_names, new_names, param_shapes, optimizer_groups(new_policy))
    new_policy.optimizer.load_state_dict(new_opt)            # same group layout and sizes, or torch raises
    out_blobs = dict(blobs)
    out_blobs["data"] = json.dumps(data, indent=4).encode()
    out_blobs["policy.pth"] = torch_bytes(new_sd)
    out_blobs["policy.optimizer.pth"] = torch_bytes(new_opt)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_zip(out, infos, out_blobs)
    b32 = float(new_sd[BIAS])
    summary = {"src": str(src), "src_sha256": sha256(src), "out": str(out), "out_sha256": sha256(out),
               "num_timesteps": int(data["num_timesteps"]), "shop_actions": [list(old_space[OBS_KEY].shape), list(new_space[OBS_KEY].shape)],
               ROW: [list(old_sd[ROW].shape), list(new_sd[ROW].shape)], "new_input_index": NEW_COL,
               BIAS: {"requested": float(swap_bias), "float32": b32, "float32_hex": f32_hex(b32)},
               "optimizer_index_of": {ROW: [old_names.index(ROW), new_names.index(ROW)], BIAS: [None, new_names.index(BIAS)]},
               "inherited_indices_moved": sum(old_names.index(n) != new_names.index(n) for n in old_names)}
    if verify_env:
        summary["verify"] = verify(src, out, swap_bias=b32)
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


def _scalar_ok(v, swap_bias: float | None) -> bool:
    import torch as th
    return (isinstance(v, th.Tensor) and v.dtype == th.float32 and v.shape == () and bool(th.isfinite(v))
            and (swap_bias is None or f32_hex(float(v)) == f32_hex(swap_bias)))


def zip_diff(src, out, old_names: list[str], new_names: list[str], swap_bias: float | None = None) -> dict:
    """Every difference between two SB3 zips, member by member and field by field. `old_names[i]` / `new_names[i]`
    name the parameter at optimizer index i in each zip (from the loaded policies, by identity), so optimizer state and
    groups are compared by name. Expected (plan 3.5, AM1): `data` field `observation_space` (only its `shop_actions`
    subspace); `policy.pth` `shop_row.weight` (column map) and the inserted key `shop_swap_bias` (float32 scalar, equal
    to `swap_bias` when given); in `policy.optimizer.pth` the two Adam moments of `shop_row.weight` (column map), the
    fresh state of `shop_swap_bias`, the one param group that gained it (hyperparameters equal), and the index remap.
    Returns {"members", "identical_members", "differences": [...], "unexpected": [...]}."""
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
                ok = BIAS not in pa and BIAS in pb and [k for k in pb if k != BIAS] == list(pa)
                diff(name, "<keys>", (f"{BIAS} inserted at position {list(pb).index(BIAS)}" if ok
                                      else f"keys differ: -{sorted(set(pa) - set(pb))} +{sorted(set(pb) - set(pa))}"), ok)
            for k in pa:
                if k in pb and not _equal(pa[k], pb[k]):
                    ok = k == ROW and _equal(map_columns(pa[k]), pb[k])
                    diff(name, k, f"{tuple(pa[k].shape)} -> {tuple(pb[k].shape)}" + ("" if ok else " (not the column map)"), ok)
            if BIAS in pb and BIAS not in pa:
                v = pb[BIAS]
                ok = _scalar_ok(v, swap_bias)
                diff(name, BIAS, f"new scalar {float(v)!r} (float32 {f32_hex(float(v))})" + ("" if ok else " (wrong type/value)"), ok)
        elif name == "policy.optimizer.pth":
            oa, ob_ = torch_load(a), torch_load(b)
            if list(oa) != list(ob_):
                diff(name, "<keys>", f"{list(oa)} -> {list(ob_)}", False)
            ga, gb = oa.get("param_groups", []), ob_.get("param_groups", [])
            if len(ga) != len(gb):
                diff(name, "param_groups", f"{len(ga)} -> {len(gb)} groups", False)
            if [i for g in gb for i in g["params"]] != list(range(len(new_names))):
                diff(name, "param_groups", "the new groups do not list indices 0..n-1 in order", False)
            for j, (x, y) in enumerate(zip(ga, gb)):
                hx, hy = ({k: v for k, v in g.items() if k != "params"} for g in (x, y))
                if not _equal(hx, hy):
                    diff(name, f"param_groups[{j}]", "hyperparameters differ", False)
                na = [old_names[int(i)] for i in x["params"]]
                nb = [new_names[int(i)] for i in y["params"]]
                if sorted(na) != sorted(nb):
                    ok = sorted(na + [BIAS]) == sorted(nb)
                    diff(name, f"param_groups[{j}].params", f"{len(na)} -> {len(nb)} parameters" +
                         (f", + {BIAS}" if ok else f", names differ: {sorted(set(na) ^ set(nb))}"), ok)
            moved = [n for n in old_names if n in new_names and old_names.index(n) != new_names.index(n)]
            if moved:
                diff(name, "state indices", f"{len(moved)} of {len(old_names)} inherited indices moved (compared by name)", True)
            sa = {old_names[int(i)]: st for i, st in oa.get("state", {}).items()}
            sb2 = {new_names[int(i)]: st for i, st in ob_.get("state", {}).items()}
            if set(sa) - set(sb2) or set(sb2) - set(sa) - {BIAS}:
                diff(name, "state names", f"-{sorted(set(sa) - set(sb2))} +{sorted(set(sb2) - set(sa) - {BIAS})}", False)
            for n in sa:
                if n not in sb2:
                    continue
                if list(sa[n]) != list(sb2[n]):
                    diff(name, f"state[{n}]", "fields differ", False)
                for f in sa[n]:
                    if f in sb2[n] and not _equal(sa[n][f], sb2[n][f]):
                        ok = n == ROW and f in MOMENTS and _equal(map_columns(sa[n][f]), sb2[n][f])
                        diff(name, f"state[{n}].{f}", f"{tuple(sa[n][f].shape)} -> {tuple(sb2[n][f].shape)}", ok)
            if BIAS in sb2 and BIAS not in sa:
                ok = is_fresh_state(sb2[BIAS])
                diff(name, f"state[{BIAS}]", "fresh Adam state (step 0, zero moments)" if ok else f"not fresh: {sb2[BIAS]}", ok)
        else:
            diff(name, "<bytes>", "member bytes differ", False)
    return rep


# ------------------------------------------------------------------------------------------------ verification
def flag_env(swaps: bool):
    from evaluate import make_env
    return make_env(seed_prefix="EVAL", shop_swaps=swaps, **ENV_FLAGS)


def verify(src, out, swap_bias: float | None = None) -> dict:
    """A2 M0 on the written file: load OUT with a flag-on env, compare by parameter name with SRC, check the scalar
    (value when `swap_bias` is given, fresh Adam state, one group), refuse flag-off, untrunk, and the whole-zip diff.
    Raises MigrationError on any failure; returns the evidence."""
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
    if BIAS in po or BIAS not in pn or [n for n in pn if n != BIAS] != list(po):
        raise MigrationError(f"named parameters are not the parent's plus {BIAS}")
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
    bias = pn[BIAS]
    if not _scalar_ok(bias.data, swap_bias):
        bad.append(f"{BIAS} = {float(bias.data)!r}, expected float32 {swap_bias!r}")
    if not bias.requires_grad:
        bad.append(f"{BIAS} is not trainable")
    sb_state = new.policy.optimizer.state.get(bias, {})
    if not is_fresh_state(sb_state):
        bad.append(f"{BIAS} optimizer state is not fresh: {dict(sb_state)}")
    if sum(sum(p is bias for p in g["params"]) for g in new.policy.optimizer.param_groups) != 1:
        bad.append(f"{BIAS} is not in exactly one param group exactly once")
    if not any(p is bias for p in new.policy.head_parameters()):
        bad.append(f"{BIAS} is not in head_parameters")
    bo, bn = {n: dict(b.named_buffers()) for n, b in (("o", old.policy), ("n", new.policy))}.values()
    if list(bo) != list(bn) or any(not _equal(bo[k], bn[k]) for k in bo):
        bad.append("buffers differ")
    if len(old.policy.optimizer.param_groups) != len(new.policy.optimizer.param_groups):
        bad.append("optimizer param_group count differs")
    old_groups, new_groups = optimizer_groups(old.policy), optimizer_groups(new.policy)
    for g_old, g_new, n_old, n_new in zip(old.policy.optimizer.param_groups, new.policy.optimizer.param_groups, old_groups, new_groups):
        if {k: v for k, v in g_old.items() if k != "params"} != {k: v for k, v in g_new.items() if k != "params"}:
            bad.append("optimizer param_group hyperparameters differ")
        if sorted(n_old) != sorted(n for n in n_new if n != BIAS):
            bad.append("optimizer param_group membership differs beyond the scalar")
    if new.num_timesteps != old.num_timesteps:
        bad.append(f"num_timesteps {old.num_timesteps} -> {new.num_timesteps}")
    old_names, new_names = optimizer_names(old.policy), optimizer_names(new.policy)
    ev.update({"num_timesteps": int(new.num_timesteps), "n_params": [len(po), len(pn)],
               "optimizer_states": [sum(1 for p in po.values() if old.policy.optimizer.state.get(p)),
                                    sum(1 for p in pn.values() if new.policy.optimizer.state.get(p))],
               "optimizer_index_of_shop_row": [old_names.index(ROW), new_names.index(ROW)],
               "optimizer_index_of_swap_bias": new_names.index(BIAS),
               "group_sizes": [[len(g) for g in old_groups], [len(g) for g in new_groups]],
               BIAS: {"value": float(bias.data), "float32_hex": f32_hex(float(bias.data)), "adam_state": {k: float(v) for k, v in sb_state.items()}},
               "adam_step_shop_row": float(new.policy.optimizer.state[pn[ROW]]["step"]) if new.policy.optimizer.state.get(pn[ROW]) else None})
    _, ut = shop02_checks.untrunk(str(src), str(out))
    ev["untrunk"] = {"trunk_tensors": ut["trunk_tensors"], "moved_trunk": ut["moved_trunk"]}
    if ut["moved_trunk"]:
        bad.append(f"untrunk reports moved trunk tensors {ut['moved_trunk']}")
    zd = zip_diff(src, out, old_names, new_names, swap_bias=swap_bias)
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
    ap.add_argument("--swap-bias", type=float, default=0.0, help="initial shop_swap_bias (from shop08_calibrate.py)")
    ap.add_argument("--no-verify", action="store_true", help="skip the env-based verification (needs jackdaw)")
    a = ap.parse_args(argv)
    if Path(a.out).exists():
        raise SystemExit(f"{a.out} exists; refusing to overwrite")
    if not math.isfinite(a.swap_bias):
        raise SystemExit("--swap-bias must be finite")
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):           # SB3's "Wrapping the env ..." lines stay off the JSON
        summary = migrate(a.src, a.out, swap_bias=a.swap_bias, verify_env=not a.no_verify)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
