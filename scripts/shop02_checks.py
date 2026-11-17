"""shop02 checks (notes/decisions/shop02_preregistration.md), run by scripts/shop02_lanes.sh. Exit 0 passes, 3 fires,
anything else is a broken check. One line of JSON on stdout either way.

    trunk A.zip B.zip                     hand play identical: every tensor outside the shop head and the value branch
                                          torch.equal between A (shop01b_sK) and B (a shop02 checkpoint); fires otherwise
    stop RUN_DIR[,RUN_DIR_2M] STEP        the pre-registered stop rules at a checkpoint, from RUN_DIR/tb (SB3 rollout logs):
                                          S1 training blinds collapse, S2 episode-length runaway, S3 truncations
    extend RUN_DIR [RUN_DIR ...]          the 2M extension rule from the training curves only (before any 1M panel)

shop03 (first Rust campaign, warm start from shop02_sK at 1,001,472 steps; shop03_plan.md "Stop rules"):
    stop RUN_DIR STEP START               as above with the reference window START + (20k, 50k]
    health RUN_DIR STEP START             ft01's update-health rule: mean approx_kl of the last 12 updates finished
                                          before the checkpoint at STEP above 0.02, or mean clip fraction above 0.15,
                                          while STEP - START <= 500k (from the checkpoint's sidecar .json)
    untrunk A.zip B.zip                   inverse trunk gate: fires if every hand-play tensor of B still equals A's
                                          (a silent freeze; B is a shop03 checkpoint, A its shop02 start)
    first RUN_DIR                         the run's first logged step (prints it; START for the checks above)

shop08 (plan section 4 T, the S2 variant):
    stop RUN_DIR STEP START --s2-noswap control|treatment
                                          as shop03's stop, with S2 on agent steps without swaps (run/agent_steps_noswap);
                                          prints the swap readouts and the early-warning signs beside it (never a stop)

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
TRAINABLE = ("mlp_extractor.value_net.", "value_net.", "key_emb.", "shop_row.", "shop_ctx.", "shop_mid.", "shop_out.", "shop_offer.",
             "shop_swap_bias")
SWAP_BIAS_KEY = "shop_swap_bias"   # shop08 AM1: the swap-logit scalar (scripts/shop_head.py), head only
SWAP_STEP_COST = 0.02              # RunWrapper r_step: the reward cost of one agent step, so of one agent swap
# shop actions (jackdaw names, run/action_counts) for the swap-share early warning, swaps included in the denominator
SHOP_ACTION_NAMES = ("Reroll", "NextRound", "SkipPack", "BuyCard", "SellJoker", "SellConsumable", "UseConsumable",
                     "RedeemVoucher", "OpenBooster", "PickPackCard", "SwapJokersLeft", "SwapJokersRight")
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


def stop(run_dir: str, step: int, prev: int | None = None, start: int = 0, s2_noswap: str | None = None) -> tuple[bool, dict]:
    """The shop02 stop rules; `start` shifts the reference window to START + BASE (shop03 starts at 1,001,472). With
    start 0 on a warm-started run the window is empty and the check exits as broken, never as a pass.

    `s2_noswap` (shop08 plan section 4 T; "control" or "treatment"): S2 reads `run/agent_steps_noswap` (agent steps
    minus agent joker swaps per episode, averaged over the same completed-episode buffer as `run/agent_steps`) in both
    the reference and the check window, with the same 1.5x threshold. Every `run/agent_swaps` and
    `run/agent_steps_noswap` record from the reference window on must be nonnegative, and in the control every
    `run/agent_swaps` record must be 0; otherwise the check exits as broken. S2 then no longer detects swap churn: the
    swap readouts (agent swaps, total agent steps, cap-hit visits, undos, swap reward cost) are reported beside it."""
    s = scalars(run_dir)
    blinds = s.get("balatro/mean_rounds_beaten", [])
    length = s.get("run/agent_steps_noswap" if s2_noswap else "run/agent_steps", [])
    swap_readout = None
    if s2_noswap is not None:
        if s2_noswap not in ("control", "treatment"):
            raise SystemExit(f"stop check: --s2-noswap takes control or treatment, not {s2_noswap!r}")
        lo = start + BASE[0]
        sw = [(st, v) for st, v in s.get("run/agent_swaps", []) if lo < st <= step]
        ns = [(st, v) for st, v in length if lo < st <= step]
        if not sw or not ns:
            raise SystemExit(f"stop check: no run/agent_swaps or run/agent_steps_noswap records in {run_dir}")
        if any(v < 0 for _, v in sw + ns):
            raise SystemExit(f"stop check: negative swap or no-swap step records in {run_dir}")
        if s2_noswap == "control" and any(v != 0 for _, v in sw):
            raise SystemExit(f"stop check: control {run_dir} logged agent swaps (the check is broken)")
        swap_readout = {"arm": s2_noswap,
                        **{k: window_mean(s.get(k, []), step - WINDOW, step)
                           for k in ("run/agent_swaps", "run/agent_steps", "swap/visits_at_cap", "swap/undos",
                                     "swap/over_cap", "actions/SwapJokersLeft")}}
        a = swap_readout["run/agent_swaps"]
        swap_readout["swap_reward_cost"] = None if a is None else round(SWAP_STEP_COST * a, 4)
        swap_readout["swap/bias"] = window_mean(s.get("swap/bias", []), step - WINDOW, step)   # AM1 scalar (treatment)
        # plan 4 T early-warning signs (monitoring, not stop rules): swap share of shop actions > 20%, undos > half of swaps
        shares = {k.split("/")[1]: window_mean(v, step - WINDOW, step) or 0.0 for k, v in s.items() if k.startswith("actions/")}
        shop = sum(shares.get(t, 0.0) for t in SHOP_ACTION_NAMES)
        sw = shares.get("SwapJokersLeft", 0.0) + shares.get("SwapJokersRight", 0.0)
        u = swap_readout["swap/undos"]
        swap_readout["swap_share_of_shop_actions"] = round(sw / shop, 4) if shop > 0 else None
        swap_readout["undo_share_of_swaps"] = round(u / a, 4) if a and u is not None else None
        swap_readout["early_warning"] = [w for w, on in (
            ("swap share of shop actions above 20%", (swap_readout["swap_share_of_shop_actions"] or 0) > 0.20),
            ("undos above half of all swaps", (swap_readout["undo_share_of_swaps"] or 0) > 0.5)) if on]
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
        what = "agent steps without swaps" if s2_noswap else "agent steps"
        fired.append(f"S2 {what} per episode {ln:.1f} > {S2_RATIO} x reference {l0:.1f}")
    if d_ep > 0 and d_tr / d_ep > S3_SHARE:
        fired.append(f"S3 truncations {d_tr:.0f} of {d_ep:.0f} episodes > {S3_SHARE:.0%}")
    shares = {k.split("/")[1]: round(window_mean(v, step - WINDOW, step) or 0, 4) for k, v in s.items() if k.startswith("actions/")}
    kl = window_mean(s.get("train/approx_kl", []), step - WINDOW, step)
    return not fired, {"check": "stop", "run": run_dir, "step": step, "start": start, "blinds_ref": round(b0, 3), "blinds": round(b, 3),
                       "steps_ref": round(l0, 2), "steps": round(ln, 2), "truncated": d_tr, "episodes": d_ep,
                       "approx_kl_all_samples": kl, "action_shares": shares, "fired": fired,
                       **({"s2": "noswap", "swaps": swap_readout} if s2_noswap else {})}


def health(run_dir: str, step: int, start: int) -> tuple[bool, dict]:
    """ft01's update-health rule, for shop03 now that hand play trains: the means of the last HEALTH_N updates finished
    before the checkpoint at STEP (its sidecar RUN/ckpt/ppo_<STEP>_steps.json, written by the trainer's milestone
    callback from SB3's logger, recoveries included) against HEALTH_KL and HEALTH_CLIP, in the first HEALTH_SPAN steps
    after START; outside that span it reports and passes. Fewer than HEALTH_N updates is a broken check, never a pass
    (Sol code review r1 finding 6, r2 finding 2)."""
    side = Path(run_dir) / "ckpt" / f"ppo_{step}_steps.json"
    if not side.exists():
        raise SystemExit(f"health check: no sidecar {side}")
    ups = json.loads(side.read_text()).get("updates", [])[-HEALTH_N:]
    if len(ups) < HEALTH_N:
        raise SystemExit(f"health check: {len(ups)} updates in {side}, need {HEALTH_N}")
    m_kl = round(float(np.mean([u[2] for u in ups])), 6)
    m_clip = round(float(np.mean([u[3] for u in ups])), 6)
    applies = step - start <= HEALTH_SPAN
    fired = []
    if applies and m_kl > HEALTH_KL:
        fired.append(f"update health: approx_kl {m_kl} > {HEALTH_KL} (mean of the last {HEALTH_N} updates)")
    if applies and m_clip > HEALTH_CLIP:
        fired.append(f"update health: clip fraction {m_clip} > {HEALTH_CLIP} (mean of the last {HEALTH_N} updates)")
    return not fired, {"check": "health", "run": run_dir, "step": step, "start": start, "applies": applies,
                       "n_updates": len(ups), "last_update": ups[-1][:2], "approx_kl": m_kl, "clip_fraction": m_clip,
                       "fired": fired}


def untrunk_dicts(a: dict, b: dict) -> tuple[bool, dict]:
    """Inverse trunk gate on two state dicts: passes if at least one hand-play tensor (outside TRAINABLE) differs."""
    # shop08 AM1 (Sol A3 escalation r1 finding 6): a shop08r model may carry exactly one extra key, the shop head's
    # swap-logit scalar, beside a 62-column parent; every other key must match. The scalar is head (TRAINABLE), so
    # moving it (or the widened shop_row) never satisfies this gate.
    extra = (set(a) ^ set(b)) - {SWAP_BIAS_KEY}
    assert not extra, f"different architectures: {sorted(extra)}"
    trunk_keys = [k for k in a if not k.startswith(TRAINABLE)]
    assert all(k in b and a[k].shape == b[k].shape for k in trunk_keys), "a hand-play tensor is missing or reshaped"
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
        s2 = None
        if "--s2-noswap" in rest:                  # shop08: stop RUN STEP START --s2-noswap control|treatment
            i = rest.index("--s2-noswap")
            s2, rest = rest[i + 1], rest[:i] + rest[i + 2:]
        ok, info = stop(rest[0], int(rest[1]), start=int(rest[2]) if len(rest) > 2 else 0, s2_noswap=s2)
    elif cmd == "health":
        ok, info = health(rest[0], int(rest[1]), int(rest[2]))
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
