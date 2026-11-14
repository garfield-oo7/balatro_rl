"""shop12: LH v2 as a hand-play teacher (notes/decisions/rust_port/shop12_plan.md). Never a reward term: LH's choices are
labels for an auxiliary imitation loss; the reward is untouched.

Recording (`record`): copy K's network plays fresh label deals (never the panel 100000-100299) with arm LH2AO, exactly
the shop11 primary controller (`rust_scripted_shop.play_seed`); at every LH-routed decision (Ante 5+, the network chose
PlayHand or Discard) the `lh_sink` hook stores, before anything acts: the network's observation (copied), its mask, the
network's choice, LH's choice (-1 when LH stepped aside), LH's options and values, and the decision's context. LH's
gates, independent RNG, legal mapping and isolation assertions are the shop11 code, unchanged. One .npz + .json per game,
so a restarted recording skips finished deals (each game depends on its deal only).

    python scripts/lh_teacher.py record --agent shop10v_s1+ov2 --first 311000 --games 600 --workers 12 --out runs/shop12_labels/s1
    python scripts/lh_teacher.py summary --dirs runs/shop12_labels/s1 [--out summary.json]

shop18: `record --arm AOS` records shadow labels: the network plays arm AO and LH labels every routed decision without
acting (rust_scripted_shop arm AOS), so the labels sit on the student's own states. Default --arm LH2AO (shop12).
Deals 920000-921999 (the reserved evaluation block, extended in shop18) are refused as the panel is, when recording
and when loading.

shop18 teacher v2 (`--teacher-target v2`, notes/decisions/rust_port/shop18_plan.md section 2): per used label, the exact
slot when the network can see it (a play slot the menu scores; a discard slot with a nonzero discard ratio and no other
discard option at LH's best searched value), else the play-or-discard choice. v1 (the default) is shop12's loss.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
PANEL = range(100000, 100300)
RESERVED = range(920000, 922000)                     # shop18: the reserved evaluation block, never recorded or loaded
VERSION = 1
PLAY, DISCARD = 0, 1


def _types(table: list, n: int) -> np.ndarray:
    """The action type of every table slot (-1 past the table): the loss tells a play label from a discard label."""
    t = np.full(n, -1, dtype=np.int8)
    for j, fa in enumerate(table[:n]):
        t[j] = int(fa.action_type)
    return t


def label_record(obs: dict, mask, table: list, a_net: int, a_lh, lh, seed: int, step: int, k: int, d: dict) -> dict:
    """One routed decision. `lh` is the LookaheadHandV2 after `choose` (last_reason, last_options, last_best)."""
    cr = d["current_round"]
    opts = [(kind, list(map(int, t)), float(v)) for (kind, t), v in (lh.last_options or [])]
    return {"obs": {key: np.array(v, copy=True) for key, v in obs.items()},
            "mask": np.array(mask, dtype=bool, copy=True),
            "types": _types(table, len(mask)),
            "a_net": int(a_net), "a_lh": -1 if a_lh is None else int(a_lh),
            "net_type": int(table[a_net].action_type),
            "lh_type": -1 if a_lh is None else int(table[int(a_lh)].action_type),
            "reason": lh.last_reason, "options": opts,
            "best": [list(map(int, lh.last_best[0])), float(lh.last_best[1])],
            "seed": int(seed), "step": int(step), "k": int(k), "ante": int(d["round_resets"]["ante"]),
            "blind_key": (d.get("blind") or {}).get("key", ""),
            "need": int(d["blind"]["chips"]) - int(d["game"].get("chips", 0)),
            "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0))}


def label_kind(r: dict) -> str:
    """How the label is used: 'aside' (LH stepped aside: no label), 'forced' (LH's rule plays the best play: it clears or
    no discard is left; no search), 'tie' (the best searched value is shared by an option of the other kind),
    'hopeless' (every searched option has value 0), else 'searched' (a preference)."""
    if r["a_lh"] < 0:
        return "aside"
    if not r["options"]:
        return "forced"
    vmax = max(v for _, _, v in r["options"])
    if vmax <= 0.0:
        return "hopeless"
    kinds = {kind for kind, _, v in r["options"] if v == vmax}
    return "tie" if len(kinds) > 1 else "searched"


USED = ("forced", "searched")                       # the kinds that train (plan section 3)


def save_game(out: Path, deal: int, recs: list[dict], row: dict, seconds: float) -> None:
    keys = sorted(recs[0]["obs"]) if recs else []
    arrays = {f"obs_{key}": np.stack([r["obs"][key] for r in recs]) for key in keys}
    if recs:
        arrays["mask"] = np.stack([r["mask"] for r in recs])
        arrays["types"] = np.stack([r["types"] for r in recs])
        arrays["a_lh"] = np.array([r["a_lh"] for r in recs], dtype=np.int64)
        arrays["a_net"] = np.array([r["a_net"] for r in recs], dtype=np.int64)
    np.savez_compressed(out / f"{deal}.npz", **arrays)
    meta = [{k: v for k, v in r.items() if k not in ("obs", "mask", "types")} | {"label_kind": label_kind(r)} for r in recs]
    tmp = out / f"{deal}.json.tmp"
    tmp.write_text(json.dumps({"version": VERSION, "deal": deal, "n": len(recs), "decisions": meta,
                               "blinds": row.get("blinds_beaten", row.get("blinds")), "seconds": round(seconds, 2)}))
    tmp.rename(out / f"{deal}.json")                 # the .json marks the game done (written last)


def _record_chunk(job: tuple) -> dict:
    agent, deals, out, *rest = job
    arm = rest[0] if rest else "LH2AO"           # shop18: AOS (shadow labels); default the shop12 arm
    import rust_scripted_shop as rss
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    out = Path(out)
    todo = [s for s in deals if not (out / f"{s}.json").exists()]
    if not todo:
        return {"done": 0}
    path, flags = agent_row(agent)
    if flags.get("obs_version", "v1") != "v2":
        raise SystemExit(f"{agent}: LH v2 labels need an obs v2 agent")
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    env = make_env(**flags)
    ctrl = rss.ShopController(arm)
    space = model.observation_space.spaces
    for s in todo:
        t0, sink = time.perf_counter(), []
        row = rss.play_seed(env, model, ctrl, s, lh_sink=sink)
        for r in sink:                               # the recorded input is exactly what the network reads
            for key, sp in space.items():
                o = r["obs"][key]
                if tuple(o.shape) != tuple(sp.shape) or o.dtype != sp.dtype:
                    raise AssertionError(f"{agent} deal {s}: obs[{key}] {o.shape} {o.dtype} != space {sp.shape} {sp.dtype}")
            if r["a_lh"] >= 0 and not r["mask"][r["a_lh"]]:
                raise AssertionError(f"{agent} deal {s}: LH label outside the mask")
        save_game(out, s, sink, row, time.perf_counter() - t0)
    return {"done": len(todo)}


def source_identity(agent: str, first: int, games: int, arm: str = "LH2AO") -> dict:
    """What a label folder was recorded from: the agent, its model's bytes, the LH v2 configuration, the arm, the deals."""
    import hashlib

    import lookahead_hand_rule as lhr
    from rust_shop_panel import agent_row
    path, flags = agent_row(agent)
    return {"agent": agent, "model": path, "model_sha256": hashlib.sha256((ROOT / path).read_bytes()).hexdigest(),
            "flags": flags, "lh": lhr.config_v2(), "arm": arm, "first": int(first), "games": int(games),
            "version": VERSION}


def game_files(d: str) -> list[Path]:
    """The game files of a label folder (`<deal>.json`), each deal inside the folder's declared range and outside the
    panel and the reserved evaluation block; recording.json and complete.json are not games (Sol plan r1 finding 2)."""
    rec = json.loads((Path(d) / "recording.json").read_text())
    lo, hi = int(rec["first"]), int(rec["first"]) + int(rec["games"])
    out = []
    for p in sorted(Path(d).glob("*.json")):
        if not p.stem.isdigit():
            continue
        deal = int(p.stem)
        if not lo <= deal < hi or deal in PANEL or deal in RESERVED:
            raise SystemExit(f"{p}: deal {deal} outside the declared range {lo}-{hi - 1}, on the panel or in the reserved "
                             "block 920000-921999")
        out.append(p)
    return out


def record(args) -> None:
    from concurrent.futures import ProcessPoolExecutor

    from machine import cap_torch_threads, resolve_workers
    deals = list(range(args.first, args.first + args.games))
    bad = [s for s in deals if s in PANEL]
    if bad:
        raise SystemExit(f"label deals overlap the panel: {bad[:5]}")
    bad = [s for s in deals if s in RESERVED]
    if bad:
        raise SystemExit(f"label deals overlap the reserved evaluation block 920000-921999: {bad[:5]}")
    import rust_scripted_shop as rss
    arm = getattr(args, "arm", "LH2AO")
    if rss.ARMS.get(arm, {}).get("lh") != 2 or rss.ARMS[arm].get("lh_kind"):
        raise SystemExit(f"--arm {arm}: labels need LH2AO, or AOS for shadow labels")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ident = source_identity(args.agent, args.first, args.games, arm)
    rj = out / "recording.json"
    if rj.exists() and json.loads(rj.read_text()) != ident:          # Sol plan r1 finding 4
        raise SystemExit(f"{rj}: another recording (agent, model bytes, LH config or range) is in this folder; use a new --out")
    rj.write_text(json.dumps(ident, sort_keys=True))
    workers = resolve_workers(args.workers)
    chunks = [deals[i:i + args.chunk] for i in range(0, len(deals), args.chunk)]
    t0 = time.time()
    with ProcessPoolExecutor(workers, initializer=cap_torch_threads, initargs=(1,)) as pool:
        for n, r in enumerate(pool.map(_record_chunk, [(args.agent, c, str(out), arm) for c in chunks]), 1):
            print(f"[record] chunk {n}/{len(chunks)} +{r['done']} games, {time.time() - t0:.0f}s", flush=True)
    missing = [s for s in deals if not (out / f"{s}.json").exists()]
    if missing:
        raise SystemExit(f"recording incomplete: {len(missing)} deals missing")
    (out / "complete.json").write_text(json.dumps({"games": len(deals), "first": args.first}))   # the lanes need it


def load_meta(dirs: list[str]) -> list[dict]:
    games = []
    for d in dirs:
        for p in game_files(d):
            games.append(json.loads(p.read_text()))
    return games


def summary(args) -> dict:
    """Pilot / recording readout: coverage, step-asides, label kinds, changed-label rates, play-or-discard flips,
    menu coverage of LH's chosen slot, bytes per label."""
    games = load_meta(args.dirs)
    dec = [m for g in games for m in g["decisions"]]
    n = len(dec)
    kinds = {}
    for m in dec:
        kinds[m["label_kind"]] = kinds.get(m["label_kind"], 0) + 1
    lab = [m for m in dec if m["a_lh"] >= 0]
    changed = [m for m in lab if m["a_lh"] != m["a_net"]]
    flips = [m for m in changed if m["lh_type"] != m["net_type"]]
    by_ante: dict[int, list[int]] = {}
    for m in lab:
        a = by_ante.setdefault(m["ante"], [0, 0])
        a[0] += 1
        a[1] += int(m["a_lh"] != m["a_net"])
    cover = {"play_scored": 0, "play_total": 0, "discard_scored": 0, "discard_total": 0}
    nbytes = 0
    for d in args.dirs:
        for g in Path(d).glob("*.npz"):
            nbytes += g.stat().st_size
            z = np.load(g)
            if "a_lh" not in z:
                continue
            for i, a in enumerate(z["a_lh"]):
                if a < 0:
                    continue
                if "obs_menu" in z and z["obs_menu"][i][a] > 0:
                    cover["play_scored"] += 1
                if "obs_menu_discard" in z and z["obs_menu_discard"][i][a] > 0:
                    cover["discard_scored"] += 1
    for m in lab:
        cover["play_total" if m["lh_type"] == PLAY else "discard_total"] += 1
    used = [m for m in lab if m["label_kind"] in USED]
    s = {"games": len(games), "decisions": n, "per_game": round(n / max(1, len(games)), 2),
         "label_kinds": kinds, "used_labels": len(used),
         "changed": len(changed), "changed_rate": round(len(changed) / max(1, len(lab)), 4),
         "changed_rate_used": round(sum(m["a_lh"] != m["a_net"] for m in used) / max(1, len(used)), 4),
         "kind_flips": len(flips), "same_kind_target_changes": len(changed) - len(flips),
         "by_ante_labels_changed": {str(k): v for k, v in sorted(by_ante.items())},
         "menu_cover": cover, "mean_seconds_per_game": round(float(np.mean([g["seconds"] for g in games])), 1) if games else None,
         "bytes_npz": nbytes, "bytes_per_decision": round(nbytes / max(1, n))}
    print(json.dumps(s, indent=1))
    if args.out:
        Path(args.out).write_text(json.dumps(s, indent=1))
    return s


# ================================================================================================ training side
HELDOUT_MOD = 10                                     # deal % 10 == 9: held out (agreement only, never trained on)
TEACHER_TAG = 1212                                   # first entry of the BC batch generator's seed
DEFAULT_COEF, DEFAULT_STEPS, DEFAULT_BATCH = 1.0, 1, 256          # plan section 3 (the lanes pass them explicitly)


def is_heldout(deal: int) -> bool:
    return int(deal) % HELDOUT_MOD == HELDOUT_MOD - 1


def discard_tied(options: list) -> bool:
    """shop18: another discard option shares LH's best searched value (the label's `options[*][2]`, never `best`, which
    is the immediate best play's score): more than one discard option at the maximum value. Empty options: False."""
    if not options:
        return False
    vmax = max(float(v) for _, _, v in options)
    return sum(1 for kind, _, v in options if kind == "discard" and float(v) == vmax) > 1


def exact_flags(obs: dict, types: np.ndarray, label: np.ndarray, tied: np.ndarray) -> np.ndarray:
    """shop18 teacher v2: per label, may the loss ask for LH's exact slot? A play label: the network's play menu scores
    LH's slot (`obs menu` > 0). A discard label: its discard ratio input at LH's slot is nonzero (`obs
    menu_discard_ratio` > 0) and no other discard option ties LH's best value (`tied`). A missing input gives False."""
    rows = np.arange(len(label))
    want = types[rows, label]
    zero = np.zeros(len(label))
    menu = obs["menu"][rows, label] if "menu" in obs else zero
    ratio = obs["menu_discard_ratio"][rows, label] if "menu_discard_ratio" in obs else zero
    return np.where(want == PLAY, menu > 0, (want == DISCARD) & (ratio > 0) & ~tied)


def load_labels(dirs: list[str], heldout: bool, kinds: tuple = USED) -> dict:
    """The label set: obs (dict of stacked arrays), mask, label, kind ('forced'/'searched'), deal, ante; the decisions of
    the used kinds only, from the held-out deals (`heldout`) or the others. shop18: `tied` (a discard label whose best
    value another discard option shares) and `exact` (`exact_flags`), computed in memory; the files are unchanged."""
    obs: dict[str, list] = {}
    mask, types, label, kind, deal, ante, tied = [], [], [], [], [], [], []
    for d in dirs:
        for p in game_files(d):
            g = json.loads(p.read_text())
            if is_heldout(g["deal"]) != heldout or not g["n"]:
                continue
            keep = [i for i, m in enumerate(g["decisions"]) if m["label_kind"] in kinds]
            if not keep:
                continue
            z = np.load(p.with_suffix(".npz"))
            for key in z.files:
                if key.startswith("obs_"):
                    obs.setdefault(key[4:], []).append(z[key][keep])
            mask.append(z["mask"][keep])
            label.append(z["a_lh"][keep])
            types.append(z["types"][keep])
            kind += [g["decisions"][i]["label_kind"] for i in keep]
            deal += [g["deal"]] * len(keep)
            ante += [g["decisions"][i]["ante"] for i in keep]
            tied += [discard_tied(g["decisions"][i]["options"]) for i in keep]
    if not label:
        return {"n": 0}
    out = {"obs": {k: np.concatenate(v) for k, v in obs.items()}, "mask": np.concatenate(mask),
           "types": np.concatenate(types), "label": np.concatenate(label), "kind": np.array(kind), "deal": np.array(deal), "ante": np.array(ante),
           "n": int(sum(len(x) for x in label)), "tied": np.array(tied, dtype=bool)}
    out["exact"] = exact_flags(out["obs"], out["types"], out["label"], out["tied"])
    return out


def labels_digest(dirs: list[str]) -> str:
    """sha256 over (name, sha256) of every label file, sorted: binds a run to its exact labels."""
    import hashlib
    h = hashlib.sha256()
    for d in dirs:
        for p in sorted(Path(d).iterdir()):
            if p.suffix in (".json", ".npz"):
                h.update(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()


def _tensors(device, data: dict, idx) -> tuple[dict, np.ndarray]:
    import torch as th
    return ({k: th.as_tensor(v[idx], device=device) for k, v in data["obs"].items()}, data["mask"][idx])


def teacher_nll(logits, types, label):
    """Per decision, the imitation loss on SB3's masked, normalised log-probabilities `logits` (B, A): for a play label,
    -log pi(LH's exact play slot); for a discard label, -log pi(any legal discard), the play-or-discard choice only
    (the pilot found 94% of LH's discards on slots the network's discard menu does not score, so their exact targets
    are not learnable from its inputs: entries 34-35). `types` (B, A) are the slots' action types (-1 past the table)."""
    import torch as th
    t = types.long()
    want = t.gather(1, label.unsqueeze(1)).squeeze(1)
    exact = -logits.gather(1, label.unsqueeze(1)).squeeze(1)
    disc = th.where(t == DISCARD, logits, th.full_like(logits, -1e9))   # finite: a row with no discard slot would give
    # -inf, and its 0 x NaN gradient through the unselected branch would poison the whole step (advisor, 14 Nov)
    kind = -th.logsumexp(disc, dim=1)
    return th.where(want == DISCARD, kind, exact)


def teacher_nll_v2(logits, types, label, exact):
    """shop18 teacher v2 (plan section 2): -log pi(LH's exact slot) where `exact` (B,) is True (`exact_flags`), else
    -log pi(any legal slot of LH's kind): any PlayHand for a play label, any Discard for a discard label. The same
    finite fill as v1 keeps the gradient finite in a row without a slot of the kind."""
    import torch as th
    t = types.long()
    want = t.gather(1, label.unsqueeze(1)).squeeze(1)
    one = -logits.gather(1, label.unsqueeze(1)).squeeze(1)
    same = th.where(t == want.unsqueeze(1), logits, th.full_like(logits, -1e9))
    kind = -th.logsumexp(same, dim=1)
    return th.where(exact.bool(), one, kind)


TARGETS = ("v1", "v2")


def batch_nll(target: str, logits, data: dict, idx, device):
    """Per-decision loss of the chosen target on the labels `idx` of `data` (the one place the trainer and the probe
    choose between v1 and v2)."""
    import torch as th
    types = th.as_tensor(data["types"][idx], device=device)
    lab = th.as_tensor(data["label"][idx], device=device)
    if target == "v1":
        return teacher_nll(logits, types, lab)
    if target == "v2":
        return teacher_nll_v2(logits, types, lab, th.as_tensor(data["exact"][idx], device=device))
    raise ValueError(f"teacher target {target!r} not in {TARGETS}")


def _hits(greedy: np.ndarray, types: np.ndarray, label: np.ndarray, exact: np.ndarray | None = None) -> dict[str, np.ndarray]:
    rows = np.arange(len(label))
    want, got = types[rows, label], types[rows, greedy]
    h = {"target": np.where(want == DISCARD, got == DISCARD, greedy == label), "kind": got == want,
         "exact": greedy == label, "is_play": want == PLAY}
    if exact is not None:                            # shop18: what the v2 loss trains
        h["target_v2"] = np.where(exact, greedy == label, got == want)
    return h


def _rate(hit: np.ndarray, sel: np.ndarray):
    return round(float(hit[sel].mean()), 4) if sel.any() else None


def v2_components(h: dict, types: np.ndarray, label: np.ndarray, exact: np.ndarray) -> dict:
    """shop18 component agreements (plan section 2), each with its n: exact play slot on scored plays, exact discard slot
    on exact-eligible discards, play-or-discard on LH-play and on LH-discard labels, exact slot on all LH discards, and
    the v2 target overall."""
    rows = np.arange(len(label))
    play, disc = types[rows, label] == PLAY, types[rows, label] == DISCARD
    out = {}
    for name, hit, sel in (("play_exact_scored", h["exact"], play & exact), ("discard_exact_eligible", h["exact"], disc & exact),
                           ("kind_on_lh_play", h["kind"], play), ("kind_on_lh_discard", h["kind"], disc),
                           ("discard_exact_all", h["exact"], disc), ("target_v2", h["target_v2"], np.ones(len(label), bool))):
        out[name] = _rate(hit, sel)
        out[f"n_{name}"] = int(sel.sum())
    return out


def agreement(policy, data: dict, size: int = 512, components: bool = True) -> dict:
    """Greedy (masked argmax) agreement with LH: `target` (what the loss trains: the exact slot for a play label, a
    discard for a discard label), `kind` (play or discard as LH), `play_exact` (play labels only), each overall and for
    'searched' / 'forced' apart. shop18: the v2 components (`v2_components`) under `v2` when `components`, the v1
    fields unchanged (a v1 teacher log passes components=False and stays shop12's)."""
    greedy = greedy_actions(policy, data, size)
    h = _hits(greedy, data["types"], data["label"], data.get("exact"))
    out = {"n": int(data["n"])}
    for name, sel in (("all", np.ones(data["n"], bool)), *((k, data["kind"] == k) for k in USED)):
        out[f"n_{name}"] = int(sel.sum())
        for m in ("target", "kind"):
            out[f"{m}_{name}"] = round(float(h[m][sel].mean()), 4) if sel.any() else None
        p = sel & h["is_play"]
        out[f"play_exact_{name}"] = round(float(h["exact"][p].mean()), 4) if p.any() else None
    if components and "exact" in data:
        out["v2"] = v2_components(h, data["types"], data["label"], data["exact"])
    return out


def greedy_actions(policy, data: dict, size: int = 512) -> np.ndarray:
    """The masked argmax of `policy` at every label of `data`."""
    import torch as th
    greedy = np.zeros(data["n"], dtype=np.int64)
    with th.no_grad():
        for s in range(0, data["n"], size):
            idx = np.arange(s, min(s + size, data["n"]))
            obs, mask = _tensors(policy.device, data, idx)
            greedy[idx] = policy.get_distribution(obs, action_masks=mask).distribution.probs.argmax(-1).cpu().numpy()
    return greedy


_TEACHERS: dict[int, dict] = {}                      # id(model) -> teacher state; never an attribute of the model, so
                                                     # SB3's save (which pickles the instance dict) never sees it


def _flat(v: np.ndarray, n: int, shape: tuple) -> np.ndarray:
    """A rollout-buffer array as (n, *shape), whether PPO's `get` has already flattened it in place or not (Sol plan
    r1 finding 3: after train() the dict buffer is (buffer_size * n_envs, *shape))."""
    return v.reshape(n, *shape)


def teacher_step(model) -> dict:
    """The imitation step(s) after one PPO update of `model` (the state `attach` registered for it)."""
    import torch as th
    t = _TEACHERS[id(model)]
    train, held = t["train"], t["held"]
    pol = model.policy
    pol.set_training_mode(True)
    rng = np.random.default_rng([TEACHER_TAG, int(t["seed"]), int(model.num_timesteps)])
    rb = model.rollout_buffer
    n_rb = rb.buffer_size * rb.n_envs
    probe = rng.choice(n_rb, size=min(512, n_rb), replace=False)
    spaces = model.observation_space.spaces
    p_obs = {k: th.as_tensor(_flat(v, n_rb, spaces[k].shape)[probe], device=model.device) for k, v in rb.observations.items()}
    p_mask = rb.action_masks.reshape(n_rb, -1)[probe]
    with th.no_grad():
        before = th.log_softmax(pol.get_distribution(p_obs, action_masks=p_mask).distribution.logits, -1)
    ces, accs = [], []
    for _ in range(t["steps"]):
        idx = rng.choice(train["n"], size=t["batch"], replace=False)
        obs, mask = _tensors(model.device, train, idx)
        dist = pol.get_distribution(obs, action_masks=mask)
        ce = batch_nll(t["target"], dist.distribution.logits, train, idx, model.device).mean()
        pol.optimizer.zero_grad()
        (t["coef"] * ce).backward()
        th.nn.utils.clip_grad_norm_(pol.parameters(), model.max_grad_norm)
        pol.optimizer.step()
        ces.append(float(ce))
        g = dist.distribution.probs.argmax(-1).detach().cpu().numpy()
        h = _hits(g, train["types"][idx], train["label"][idx], train["exact"][idx])
        accs.append(float(h["target" if t["target"] == "v1" else "target_v2"].mean()))
    with th.no_grad():
        after = th.log_softmax(pol.get_distribution(p_obs, action_masks=p_mask).distribution.logits, -1)
        kl = float((before.exp() * (before - after)).sum(-1).mean())
    t["updates"] += 1
    rec = {"num_timesteps": int(model.num_timesteps), "steps": len(ces), "ce": round(float(np.mean(ces)), 5),
           "acc_batch": round(float(np.mean(accs)), 4), "kl_rollout": kl}
    if t["updates"] % 20 == 1 and held["n"]:
        pol.set_training_mode(False)
        rec["heldout"] = agreement(pol, held, components=t["target"] != "v1")
    for k in ("ce", "acc_batch", "kl_rollout"):
        model.logger.record(f"teacher/{k}", rec[k])
    with open(t["log"], "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def attach(model, dirs: list[str], coef: float, steps: int, batch: int, seed: int, log_path: Path,
           target: str | None = None) -> dict:
    """After every PPO update, `steps` imitation steps (`teacher_step`): each minimises coef x mean(`teacher_nll`) over
    `batch` training labels, through `policy.get_distribution` (the menu bias and the slot and shop heads included), on
    the PPO optimizer with PPO's gradient clip. Batches come from np.random.default_rng([TEACHER_TAG, seed,
    num_timesteps]), so a recovery from a milestone replays them; no global generator is touched. Logged per update:
    the loss, the batch agreement, and the KL(before || after) of the imitation steps on 512 states of the rollout just
    trained on; held-out agreement every 20 updates.

    The hook is a subclass of the model's own class whose `train` calls the class's PPO `train` and then
    `teacher_step`; the instance's class is switched to it, and the teacher state lives in `_TEACHERS`, outside the
    model. SB3's save pickles neither (the class is not saved; the instance dict holds nothing new), so checkpoints and
    the final are plain MaskablePPO zips, and a recovery loads a plain model and attaches afresh (Sol plan r1 finding
    1). Without --teacher-labels nothing is attached and the trainer is the plain one.

    shop18: `target` 'v1' or 'v2' (`batch_nll`); None (no --teacher-target) is v1 and leaves the returned manifest
    entry exactly shop12's (no `target` key); a given target is recorded in it."""
    if target is not None and target not in TARGETS:
        raise SystemExit(f"--teacher-target {target!r} not in {TARGETS}")
    if id(model) in _TEACHERS or getattr(type(model), "_teacher", False):
        raise RuntimeError("attach: this model already has a teacher")
    train, held = load_labels(dirs, heldout=False), load_labels(dirs, heldout=True)
    if train["n"] < batch:
        raise SystemExit(f"--teacher-labels: {train['n']} training labels, fewer than one batch ({batch})")
    base = type(model)

    def _train(self) -> None:
        base.train(self)
        teacher_step(self)

    model.__class__ = type(f"Teacher{base.__name__}", (base,), {"train": _train, "_teacher": True})
    _TEACHERS[id(model)] = {"train": train, "held": held, "coef": float(coef), "steps": int(steps), "batch": int(batch),
                            "seed": int(seed), "log": Path(log_path), "updates": 0, "target": target or "v1"}
    entry = {"dirs": list(dirs), "digest": labels_digest(dirs), "coef": coef, "steps": steps, "batch": batch,
             "n_train": train["n"], "n_heldout": held["n"], "heldout_rule": f"deal % {HELDOUT_MOD} == {HELDOUT_MOD - 1}",
             "kinds": list(USED), "version": VERSION}
    if target is not None:
        entry["target"] = target
        entry["n_train_exact"] = int(train["exact"].sum())
    return entry


def agree_cli(args) -> None:
    """Held-out agreement of a saved model (the manipulation check)."""
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    model.policy.set_training_mode(False)
    held = load_labels(args.dirs, heldout=True)
    out = {"model": args.model, **agreement(model.policy, held)}
    print(json.dumps(out))
    if args.out:
        with open(args.out, "a") as f:
            f.write(json.dumps(out) + "\n")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--agent", required=True)
    r.add_argument("--first", type=int, required=True)
    r.add_argument("--games", type=int, required=True)
    r.add_argument("--workers", type=int, default=None)
    r.add_argument("--chunk", type=int, default=5)
    r.add_argument("--out", required=True)
    r.add_argument("--arm", default="LH2AO", help="LH2AO (LH acts; shop12) or AOS (shadow: LH labels, the network "
                   "acts; shop18)")
    s = sub.add_parser("summary")
    s.add_argument("--dirs", nargs="+", required=True)
    s.add_argument("--out", default=None)
    a = sub.add_parser("agree")
    a.add_argument("--model", required=True)
    a.add_argument("--dirs", nargs="+", required=True)
    a.add_argument("--out", default=None)
    args = p.parse_args()
    {"record": record, "summary": summary, "agree": agree_cli}[args.cmd](args)


if __name__ == "__main__":
    main()
