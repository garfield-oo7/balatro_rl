"""shop02 checks (notes/decisions/shop02_preregistration.md), run by scripts/shop02_lanes.sh. Exit 0 passes, 3 fires,
anything else is a broken check. One line of JSON on stdout either way.

    trunk A.zip B.zip                     hand play identical: every tensor outside the shop head and the value branch
                                          torch.equal between A (shop01b_sK) and B (a shop02 checkpoint); fires otherwise
    stop RUN_DIR[,RUN_DIR_2M] STEP        the pre-registered stop rules at a checkpoint, from RUN_DIR/tb (SB3 rollout logs):
                                          S1 training blinds collapse, S2 episode-length runaway, S3 truncations
    extend RUN_DIR [RUN_DIR ...]          the 2M extension rule from the training curves only (before any 1M panel)

shop03 (first Rust campaign, warm start from shop02_sK at 1,001,472 steps; shop03_plan.md "Stop rules"):
    stop RUN_DIR STEP START               as above with the reference window START + (20k, 50k]
    health RUN_DIR STEP START ROLLOUT     ft01's update-health rule: mean approx_kl of the last 12 updates finished by
                                          STEP above 0.02, or mean clip fraction above 0.15, while STEP - START <= 500k.
                                          SB3 logs an update's train/ metrics at the NEXT rollout's end, so the updates
                                          finished by STEP are the records stamped at or before STEP + ROLLOUT (n_envs x
                                          n_steps); exit 4 = not logged yet (TensorBoard flushes late), try again
    untrunk A.zip B.zip                   inverse trunk gate: fires if every hand-play tensor of B still equals A's
                                          (a silent freeze; B is a shop03 checkpoint, A its shop02 start)
    first RUN_DIR                         the run's first logged step (prints it; START for the checks above)

Training-curve numbers are SB3's rollout-end records: balatro/mean_rounds_beaten is the mean over the last 200 finished
episodes (sampled policy, training deals), run/agent_steps the same window's mean agent steps per episode,
balatro/truncations a cumulative count, balatro/episodes the cumulative episode count.

Usage: .balatro/bin/python scripts/shop02_checks.py stop runs/shop02_s1 250000
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

FROZEN = ("menu_weights", "mlp_extractor.policy_net.", "action_net.", "slot_head.")
TRAINABLE = ("mlp_extractor.value_net.", "value_net.", "key_emb.", "shop_row.", "shop_ctx.", "shop_mid.", "shop_out.", "shop_offer.")
BASE = (20_000, 50_000)          # S1/S2 reference window: logged records with BASE[0] < step <= BASE[1]
S1_DROP = 1.5                    # blinds below the seed's own reference
S2_RATIO = 1.5                   # agent steps per episode above the reference
S3_SHARE = 0.01                  # truncated episodes per episode since the previous check
WINDOW = 50_000                  # S1/S2 read the records with STEP - WINDOW < step <= STEP
EXTEND_RISE = 0.2                # blinds: mean over (750k, 1M] minus mean over (500k, 750k]
EXTEND_SEEDS = 2                 # seeds that must rise by EXTEND_RISE
HEALTH_KL = 0.02                 # ft01_preregistration.md gate (a): mean approx_kl of the last HEALTH_N rollouts
HEALTH_CLIP = 0.15               # ... or mean clip fraction
HEALTH_N = 12
HEALTH_SPAN = 500_000            # the rule applies in the first 500k steps after the start


def scalars(run_dir: str) -> dict[str, list[tuple[int, float]]]:
    """Every scalar under RUN_DIR/tb; RUN_DIR may be "A,B" (the 2M extension's folder after the 1M run's). Each resume
    writes a new event file (files in name order = time order within a folder, folders in the order given); an earlier
    file's records at or past the next file's first step belong to an abandoned stretch (a crash recovery resumes from
    an older checkpoint) and are dropped (freeze review suggestion 4)."""
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    files = []
    for ev in [e for d in run_dir.split(",") for e in sorted(Path(d, "tb").rglob("events.out.tfevents.*"))]:
        acc = EventAccumulator(str(ev), size_guidance={"scalars": 0})
        acc.Reload()
        recs = {tag: [(e.step, e.value) for e in acc.Scalars(tag)] for tag in acc.Tags()["scalars"]}
        first = min((st for r in recs.values() for st, _ in r), default=None)
        if first is not None:
            files.append((first, recs))
    out: dict[str, list[tuple[int, float]]] = {}
    for i, (first, recs) in enumerate(files):
        cut = min((f for f, _ in files[i + 1:]), default=None)
        for tag, r in recs.items():
            out.setdefault(tag, []).extend((st, v) for st, v in r if cut is None or st < cut)
    for tag in out:
        out[tag] = sorted(dict(out[tag]).items())
    return out


def increase(series: list[tuple[int, float]], lo: int, hi: int) -> float:
    """Growth of a per-process cumulative counter (balatro/episodes, balatro/truncations) over (lo, hi]: the sum of its
    increments between consecutive records, where a drop is a new process counting from 0 (freeze review change 2)."""
    prev, total = None, 0.0
    for st, v in series:
        if st > hi:
            break
        if prev is not None and st > lo:
            total += v - prev if v >= prev else v
        prev = v
    return total


def window_mean(series: list[tuple[int, float]], lo: int, hi: int) -> float | None:
    v = [x for s, x in series if lo < s <= hi]
    return float(np.mean(v)) if v else None


def trunk(a: str, b: str) -> tuple[bool, dict]:
    from sb3_contrib import MaskablePPO
    pa, pb = (MaskablePPO.load(x, device="cpu").policy.state_dict() for x in (a, b))
    assert pa.keys() == pb.keys(), "different architectures"
    frozen = [k for k in pa if not k.startswith(TRAINABLE)]
    assert all(k.startswith(FROZEN) for k in frozen), [k for k in frozen if not k.startswith(FROZEN)]
    differ = [k for k in frozen if not th_equal(pa[k], pb[k])]
    moved = sorted({k.split(".")[0] for k in pa if k.startswith(TRAINABLE) and not th_equal(pa[k], pb[k])})
    return not differ, {"check": "trunk", "a": a, "b": b, "frozen_tensors": len(frozen), "differ": differ, "moved": moved}


def th_equal(x, y) -> bool:
    import torch
    return bool(torch.equal(x, y))


def first_step(run_dir: str) -> int:
    """The first logged step of a run (a warm start from shop02 logs from 1,001,472 + one rollout)."""
    steps = [st for series in scalars(run_dir).values() for st, _ in series]
    if not steps:
        raise SystemExit(f"first: no records in {run_dir}")
    return min(steps)


def stop(run_dir: str, step: int, prev: int | None = None, start: int = 0) -> tuple[bool, dict]:
    """The shop02 stop rules; `start` shifts the reference window to START + BASE (shop03 starts at 1,001,472). With
    start 0 on a warm-started run the window is empty and the check exits as broken, never as a pass."""
    s = scalars(run_dir)
    blinds, length = s.get("balatro/mean_rounds_beaten", []), s.get("run/agent_steps", [])
    base = (start + BASE[0], start + BASE[1])
    b0, l0 = window_mean(blinds, *base), window_mean(length, *base)
    b, ln = window_mean(blinds, step - WINDOW, step), window_mean(length, step - WINDOW, step)
    if None in (b0, l0, b, ln):
        raise SystemExit(f"stop check: missing records in {run_dir} (base {b0}, {l0}; window {b}, {ln})")
    prev = max(start, step - 250_000) if prev is None else prev
    tr = s.get("balatro/truncations", [])
    ep = s.get("balatro/episodes", [])
    d_tr, d_ep = increase(tr, prev, step), increase(ep, prev, step)
    fired = []
    if b < b0 - S1_DROP:
        fired.append(f"S1 training blinds {b:.2f} < reference {b0:.2f} - {S1_DROP}")
    if ln > S2_RATIO * l0:
        fired.append(f"S2 agent steps per episode {ln:.1f} > {S2_RATIO} x reference {l0:.1f}")
    if d_ep > 0 and d_tr / d_ep > S3_SHARE:
        fired.append(f"S3 truncations {d_tr:.0f} of {d_ep:.0f} episodes > {S3_SHARE:.0%}")
    shares = {k.split("/")[1]: round(window_mean(v, step - WINDOW, step) or 0, 4) for k, v in s.items() if k.startswith("actions/")}
    kl = window_mean(s.get("train/approx_kl", []), step - WINDOW, step)
    return not fired, {"check": "stop", "run": run_dir, "step": step, "start": start, "blinds_ref": round(b0, 3), "blinds": round(b, 3),
                       "steps_ref": round(l0, 2), "steps": round(ln, 2), "truncated": d_tr, "episodes": d_ep,
                       "approx_kl_all_samples": kl, "action_shares": shares, "fired": fired}


class NotReady(Exception):
    """The records a check needs are not in the TensorBoard files yet (exit 4: the caller waits and retries)."""


def health(run_dir: str, step: int, start: int, rollout: int) -> tuple[bool, dict]:
    """ft01's update-health rule, for shop03 now that hand play trains: the means of the last HEALTH_N updates' approx_kl
    and clip_fraction against HEALTH_KL and HEALTH_CLIP, in the first HEALTH_SPAN steps after START; outside that span it
    reports and passes. SB3's learn() dumps the logs at a rollout's end before train(), so an update's train/ metrics
    carry the step of the rollout after it: the updates finished by STEP are the records at or before STEP + ROLLOUT
    (Sol code review r1 finding 6). Until a train/ record past STEP exists, the latest one is not flushed: NotReady."""
    s = scalars(run_dir)
    kl_all, clip_all = s.get("train/approx_kl", []), s.get("train/clip_fraction", [])
    if not kl_all or max(st for st, _ in kl_all) <= step:
        raise NotReady(f"no train/approx_kl record past {step} in {run_dir} yet")
    kl = [v for st, v in kl_all if st <= step + rollout][-HEALTH_N:]
    clip = [v for st, v in clip_all if st <= step + rollout][-HEALTH_N:]
    if len(kl) < HEALTH_N or len(clip) < HEALTH_N:
        raise SystemExit(f"health check: {len(kl)} approx_kl / {len(clip)} clip_fraction records before {step} in {run_dir}")
    m_kl, m_clip = round(float(np.mean(kl)), 6), round(float(np.mean(clip)), 6)
    applies = step - start <= HEALTH_SPAN
    fired = []
    if applies and m_kl > HEALTH_KL:
        fired.append(f"update health: approx_kl {m_kl} > {HEALTH_KL} (mean of the last {HEALTH_N} rollouts)")
    if applies and m_clip > HEALTH_CLIP:
        fired.append(f"update health: clip fraction {m_clip} > {HEALTH_CLIP} (mean of the last {HEALTH_N} rollouts)")
    return not fired, {"check": "health", "run": run_dir, "step": step, "start": start, "rollout": rollout, "applies": applies,
                       "n_rollouts": len(kl), "approx_kl": m_kl, "clip_fraction": m_clip, "fired": fired}


def untrunk_dicts(a: dict, b: dict) -> tuple[bool, dict]:
    """Inverse trunk gate on two state dicts: passes if at least one hand-play tensor (outside TRAINABLE) differs."""
    assert a.keys() == b.keys(), "different architectures"
    trunk_keys = [k for k in a if not k.startswith(TRAINABLE)]
    moved = [k for k in trunk_keys if not th_equal(a[k], b[k])]
    return bool(moved), {"check": "untrunk", "trunk_tensors": len(trunk_keys), "moved_trunk": moved}


def untrunk(a: str, b: str) -> tuple[bool, dict]:
    from sb3_contrib import MaskablePPO
    pa, pb = (MaskablePPO.load(x, device="cpu").policy.state_dict() for x in (a, b))
    ok, info = untrunk_dicts(pa, pb)
    return ok, {**info, "a": a, "b": b}


def extend(run_dirs: list[str]) -> tuple[bool, dict]:
    rises = {}
    for d in run_dirs:
        bl = scalars(d).get("balatro/mean_rounds_beaten", [])
        late, early = window_mean(bl, 750_000, 1_000_000), window_mean(bl, 500_000, 750_000)
        rises[d] = None if late is None or early is None else round(late - early, 3)
    n = sum(r is not None and r >= EXTEND_RISE for r in rises.values())
    return n >= EXTEND_SEEDS, {"check": "extend", "rise_750k_1M_over_500k_750k": rises, "seeds_rising": n,
                               "rule": f">= {EXTEND_SEEDS} seeds with rise >= {EXTEND_RISE}", "extend": n >= EXTEND_SEEDS}


def main() -> None:
    cmd, *rest = sys.argv[1:]
    if cmd == "trunk":
        ok, info = trunk(*rest)
    elif cmd == "stop":
        ok, info = stop(rest[0], int(rest[1]), start=int(rest[2]) if len(rest) > 2 else 0)
    elif cmd == "health":
        try:
            ok, info = health(rest[0], int(rest[1]), int(rest[2]), int(rest[3]))
        except NotReady as e:
            print(json.dumps({"check": "health", "not_ready": str(e)}))
            sys.exit(4)
    elif cmd == "untrunk":
        ok, info = untrunk(*rest)
    elif cmd == "first":
        print(first_step(rest[0]))
        sys.exit(0)
    elif cmd == "extend":
        ok, info = extend(rest)
        print(json.dumps(info))
        sys.exit(0)                  # extend reports a decision, it never fires
    else:
        raise SystemExit(__doc__)
    print(json.dumps(info))
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main()
