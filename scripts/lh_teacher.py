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
VERSION = 1
PLAY, DISCARD = 0, 1


def label_record(obs: dict, mask, table: list, a_net: int, a_lh, lh, seed: int, step: int, k: int, d: dict) -> dict:
    """One routed decision. `lh` is the LookaheadHandV2 after `choose` (last_reason, last_options, last_best)."""
    cr = d["current_round"]
    opts = [(kind, list(map(int, t)), float(v)) for (kind, t), v in (lh.last_options or [])]
    return {"obs": {key: np.array(v, copy=True) for key, v in obs.items()},
            "mask": np.array(mask, dtype=bool, copy=True),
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
        arrays["a_lh"] = np.array([r["a_lh"] for r in recs], dtype=np.int64)
        arrays["a_net"] = np.array([r["a_net"] for r in recs], dtype=np.int64)
    np.savez_compressed(out / f"{deal}.npz", **arrays)
    meta = [{k: v for k, v in r.items() if k not in ("obs", "mask")} | {"label_kind": label_kind(r)} for r in recs]
    tmp = out / f"{deal}.json.tmp"
    tmp.write_text(json.dumps({"version": VERSION, "deal": deal, "n": len(recs), "decisions": meta,
                               "blinds": row.get("blinds_beaten", row.get("blinds")), "seconds": round(seconds, 2)}))
    tmp.rename(out / f"{deal}.json")                 # the .json marks the game done (written last)


def _record_chunk(job: tuple) -> dict:
    agent, deals, out = job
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
    ctrl = rss.ShopController("LH2AO")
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


def record(args) -> None:
    from concurrent.futures import ProcessPoolExecutor

    from machine import cap_torch_threads, resolve_workers
    deals = list(range(args.first, args.first + args.games))
    bad = [s for s in deals if s in PANEL]
    if bad:
        raise SystemExit(f"label deals overlap the panel: {bad[:5]}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "recording.json").write_text(json.dumps({"agent": args.agent, "first": args.first, "games": args.games,
                                                    "arm": "LH2AO", "version": VERSION}))
    workers = resolve_workers(args.workers)
    chunks = [deals[i:i + args.chunk] for i in range(0, len(deals), args.chunk)]
    t0 = time.time()
    with ProcessPoolExecutor(workers, initializer=cap_torch_threads, initargs=(1,)) as pool:
        for n, r in enumerate(pool.map(_record_chunk, [(args.agent, c, str(out)) for c in chunks]), 1):
            print(f"[record] chunk {n}/{len(chunks)} +{r['done']} games, {time.time() - t0:.0f}s", flush=True)


def load_meta(dirs: list[str]) -> list[dict]:
    games = []
    for d in dirs:
        for p in sorted(Path(d).glob("*.json")):
            if p.name != "recording.json":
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
    s = sub.add_parser("summary")
    s.add_argument("--dirs", nargs="+", required=True)
    s.add_argument("--out", default=None)
    args = p.parse_args()
    record(args) if args.cmd == "record" else summary(args)


if __name__ == "__main__":
    main()
