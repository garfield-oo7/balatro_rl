"""shop08 AM1 calibration of the swap-logit scalar `shop_swap_bias` (frozen procedure; Sol A3 escalation r1 finding 3,
notes/decisions/advisor/rust_port/shop08_a3_escalation_sol_r1.md; campaign log row AM1).

    .balatro/bin/python scripts/shop08_calibrate.py K PARENT.zip OUT.zip RESULT.json

K is the copy (1, 2, 3), PARENT its shop04c_sK/final.zip, OUT the calibrated shop08r_init_sK.zip (refused if it exists),
RESULT the JSON record. The script never trains and never looks at rollouts, blinds, returns, cap hits or panel games;
the value of b comes from the rule below and nothing else.

**The frozen procedure, per copy K** (written before any value was computed):
1. States. The parent shop04c_sK's A3a set-2 states: shop04c_sK plays arm A greedily on a flag-off env on deals
   797500-797519, a flag-on env (63-wide observation, new mask, swap counter 0 because the parent never swaps, AO off)
   is stepped in lockstep, and set 2 is every shop decision state with at least one legal type-15 (Left) entry under the
   new mask (index < 32 by the mask rule). The selection is `shop08_acceptance.lockstep` itself (its capture hook), so
   these are exactly the states acceptance A3a uses. The counts must be 701 (s1), 706 (s2), 709 (s3); any other count
   stops. The states are hashed in order with `shop08_acceptance.records_sha256` (copy, deal, decision step, state
   hash, new-mask bytes); the lockstep must be complete (all games end, no hash mismatch, no invariant failure, no mask
   or observation break, no SWAP-column break, M1 holds) or the script stops.
2. Logits. The migrated model at b = 0 (`shop08_migrate.migrate(PARENT, tmp, swap_bias=0.0)`, verified), all weights
   frozen (no_grad, no optimizer), gives the raw logits z of every state on the `get_distribution` path `predict` uses.
   Per state, S = the represented legal Left rows (new mask & type 15), N = every other legal action of the new mask.
   At every state the legal rows with SWAP = 1 must be exactly S (the rows the scalar moves); an empty S or N, or a
   nonfinite legal logit, stops.
3. Target. In float64, d_s = logsumexp(z_S) - logsumexp(z_N) and m_s(b) = sigmoid(b + d_s), the total legal swap
   probability at state s when b is added to every S logit. Equal weight per state: M(b) = mean_s m_s(b). Target
   M(b) = 0.02 exactly; M is strictly increasing in b.
4. Solver. Upper endpoint hi = 0, lower lo = -1. M(0) must be > 0.02 (else no negative root: stop). While M(lo) is not
   < 0.02, double lo (lo = 2 lo), at most 20 doublings (else stop). Then exactly 60 bisections: mid = (lo + hi) / 2;
   if M(mid) < 0.02 then lo = mid else hi = mid. b64 = (lo + hi) / 2; b32 = float32(b64).
5. Write and check. `migrate(PARENT, .partial_OUT, swap_bias=b32)` (its `verify` runs: fresh Adam state for the scalar,
   every inherited tensor and state by name, untrunk, whole-zip allowlist). Reload the written zip with
   `MaskablePPO.load` and recompute, from the saved model's own forward pass on the same captured observations, the
   float64 softmax over the new mask and the mean S mass. Require |mean - 0.02| <= 1e-5; also recorded: the largest
   difference of the saved model's N logits from the cached ones and of its S logits from cached + b32. Only then is
   .partial_OUT renamed to OUT. On any stop no zip is left and RESULT records the reason ("status": "STOPPED").

RESULT records: b (float64 repr, float32 value and bits), target, tolerance, solver trace (lo after expansion, number of
expansions, 60 iterations, M at both ends), M(b64), M(b32) analytic, the saved model's mean, the state count and
records hash, parent and OUT sha256, code sha256s, packages, wall time, and the initial mass distribution at b = 0 and at
b32 (quantiles, counts below 1e-6 and 1e-12, exact zeros) with the margin max z_S - max z_N quantiles.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

TARGET = 0.02
TOL = 1e-5
LO0, HI0 = -1.0, 0.0
MAX_EXPANSIONS = 20
ITERATIONS = 60
EXPECTED_STATES = {1: 701, 2: 706, 3: 709}


class CalibrationStop(RuntimeError):
    """A frozen stop condition fired; no zip is written."""


# ------------------------------------------------------------------------------------------------ pure numerics
def logsumexp(z: np.ndarray) -> float:
    z = np.asarray(z, dtype=np.float64)
    m = float(z.max())
    return m + float(np.log(np.exp(z - m).sum()))


def sigmoid(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    out = np.empty_like(x)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    e = np.exp(x[~pos])
    out[~pos] = e / (1.0 + e)
    return out


def state_gap(raw: np.ndarray, mask: np.ndarray, rep: np.ndarray) -> tuple[float, float]:
    """(d, margin) of one state: d = lse(z_S) - lse(z_N), margin = max z_S - max z_N, with S = rep (legal swaps) and
    N = mask & ~rep. Stops on an empty S or N, a swap outside the mask, or a nonfinite legal logit."""
    raw, mask, rep = np.asarray(raw, dtype=np.float64), np.asarray(mask, dtype=bool), np.asarray(rep, dtype=bool)
    if (rep & ~mask).any():
        raise CalibrationStop("a swap row outside the legal mask")
    s, n = rep, mask & ~rep
    if not s.any() or not n.any():
        raise CalibrationStop(f"empty S ({int(s.sum())}) or N ({int(n.sum())})")
    if not np.isfinite(raw[mask]).all():
        raise CalibrationStop("nonfinite legal logit")
    return logsumexp(raw[s]) - logsumexp(raw[n]), float(raw[s].max() - raw[n].max())


def mean_mass(b: float, d: np.ndarray) -> float:
    return float(sigmoid(b + np.asarray(d, dtype=np.float64)).mean())


def solve(d: np.ndarray, target: float = TARGET) -> tuple[float, dict]:
    """The frozen solver (docstring step 4). Returns (b64, trace)."""
    d = np.asarray(d, dtype=np.float64)
    if not len(d) or not np.isfinite(d).all():
        raise CalibrationStop("no states or a nonfinite gap")
    hi, lo = HI0, LO0
    m_hi = mean_mass(hi, d)
    if not m_hi > target:
        raise CalibrationStop(f"mean mass at b = 0 is {m_hi!r}, not above {target}: no negative root")
    expansions = 0
    while not mean_mass(lo, d) < target:
        if expansions == MAX_EXPANSIONS:
            raise CalibrationStop(f"no bracket after {MAX_EXPANSIONS} doublings (lo = {lo})")
        lo *= 2.0
        expansions += 1
    trace = {"hi": hi, "lo_after_expansion": lo, "expansions": expansions, "mass_at_hi": m_hi,
             "mass_at_lo": mean_mass(lo, d), "iterations": ITERATIONS}
    for _ in range(ITERATIONS):
        mid = (lo + hi) / 2.0
        if mean_mass(mid, d) < target:
            lo = mid
        else:
            hi = mid
    b = (lo + hi) / 2.0
    trace.update({"final_lo": lo, "final_hi": hi})
    return b, trace


def distribution(mass: np.ndarray, margin: np.ndarray | None = None) -> dict:
    import shop08_acceptance as sa
    mass = np.asarray(mass, dtype=np.float64)
    out = {"n": int(len(mass)), "mean": float(mass.mean()), "quantiles": sa.quantiles(mass),
           "below_1e-6": int((mass < 1e-6).sum()), "below_1e-12": int((mass < 1e-12).sum()), "exact_zero": int((mass == 0).sum())}
    if margin is not None:
        out["margin_swap_vs_best_other_quantiles"] = sa.quantiles(margin)
    return out


# ------------------------------------------------------------------------------------------------ one copy
def capture_states(k: int, parent: str, b0_zip: str, deals: list[int]) -> tuple[list[dict], dict]:
    """Docstring step 1: the acceptance lockstep with the capture hook, parent vs the b = 0 migrated model."""
    import shop08_acceptance as sa
    from sb3_contrib import MaskablePPO
    with contextlib.redirect_stdout(sys.stderr):
        old = MaskablePPO.load(parent, device="cpu")
        new0 = MaskablePPO.load(b0_zip, device="cpu")
    if float(new0.policy.shop_swap_bias.detach()) != 0.0:
        raise CalibrationStop("the working model's scalar is not 0")
    acc = sa.new_acc(capture=True)
    for d in deals:
        sa.lockstep(old, new0, d, acc)
    games = acc["games"]
    problems = {"incomplete_games": sum(not (g["end"] in ("terminated", "truncated") and g["hash_mismatch"] is None) for g in games),
                "invariant_failures": len(acc["invariant_failures"]), "mask_relation_breaks": len(acc["mask_relation_breaks"]),
                "obs_breaks": len(acc["obs_breaks"]), "swap_col_breaks": len(acc["swap_col_breaks"]), "other": len(acc["fail"]),
                "m1_action_mismatch": len(acc["m1_action_mismatch"]),
                "m1_logit_diff_over_tol": int(acc["m1_max_legal_logit_diff"] > sa.M1_TOL)}
    info = {"games": len(games), "decision_states": acc["m1_states"], "shop_states": acc["shop_states"],
            "set1": acc["set1"], "set2": acc["set2"], "lockstep_problems": problems,
            "records_sha256": sa.records_sha256(k, acc["_set2_records"])}
    if any(problems.values()):
        raise CalibrationStop(f"lockstep not clean: {problems}")
    caps = acc["_capture"]
    if len(caps) != acc["set2"] or len(acc["_set2_records"]) != len(caps):
        raise CalibrationStop("capture does not match set 2")
    return caps, info


def saved_mass(zip_path: str, caps: list[dict], b32: float) -> dict:
    """Docstring step 5: the saved model's own forward pass on the captured observations."""
    import shop08_acceptance as sa
    from sb3_contrib import MaskablePPO
    with contextlib.redirect_stdout(sys.stderr):
        m = MaskablePPO.load(zip_path, device="cpu")
    got = float(m.policy.shop_swap_bias.detach())
    mass, dn, ds = [], 0.0, 0.0
    for c in caps:
        raw = sa.raw_logits(m.policy, c["obs"])
        p = sa.softmax_masked(raw, c["mask"])
        mass.append(float(p[c["rep"]].sum()))
        n = c["mask"] & ~c["rep"]
        dn = max(dn, float(np.abs(raw[n] - c["raw"][n]).max()))
        ds = max(ds, float(np.abs(raw[c["rep"]] - (c["raw"][c["rep"]] + b32)).max()))
    mass = np.asarray(mass, dtype=np.float64)
    return {"scalar_in_zip": got, "mass": mass, "mean": float(mass.mean()), "max_abs_N_logit_change": dn,
            "max_abs_S_logit_minus_cached_plus_b": ds}


def calibrate(k: int, parent: str, out: str, deals: list[int]) -> dict:
    import shop08_acceptance as sa
    import shop08_migrate as sm
    t0 = time.time()
    out_p = Path(out)
    if out_p.exists():
        raise SystemExit(f"{out} exists; refusing to overwrite")
    sa.check_deals(deals)
    parent_sha = sa.sha256(parent)
    if not parent_sha.startswith(sa.PARENT_SHA[k]):
        raise SystemExit(f"{parent} is not shop04c_s{k} (sha256 {parent_sha[:12]})")
    here = Path(__file__).resolve().parent
    res: dict[str, Any] = {"procedure": "scripts/shop08_calibrate.py docstring (AM1, Sol escalation r1 finding 3)", "copy": k,
                           "parent": {"path": parent, "sha256": parent_sha}, "deals": [deals[0], deals[-1]],
                           "target": TARGET, "tol": TOL, "status": "RUNNING",
                           "code_sha256": {f: sa.sha256(here / f) for f in sa.CODE}, "env": sa.env_record(),
                           "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    partial = out_p.with_name(".partial_" + out_p.name)          # ends in .zip, so SB3's loader opens it as is
    try:
        with tempfile.TemporaryDirectory() as tmp:
            b0 = str(Path(tmp) / f"shop08r_b0_s{k}.zip")
            with contextlib.redirect_stdout(sys.stderr):
                res["b0_migration"] = {kk: v for kk, v in sm.migrate(parent, b0, swap_bias=0.0).items() if kk != "verify"}
            caps, info = capture_states(k, parent, b0, deals)
        res.update(info)
        res["n_states"] = len(caps)
        if len(caps) != EXPECTED_STATES[k]:
            raise CalibrationStop(f"{len(caps)} set-2 states, expected {EXPECTED_STATES[k]}")
        gaps = [state_gap(c["raw"], c["mask"], c["rep"]) for c in caps]
        d = np.asarray([g[0] for g in gaps], dtype=np.float64)
        margin = np.asarray([g[1] for g in gaps], dtype=np.float64)
        res["n_S"] = sa.quantiles([int(c["rep"].sum()) for c in caps])
        res["initial_at_b0"] = distribution(sigmoid(d), margin)
        b64, trace = solve(d)
        b32 = float(np.float32(b64))
        res["solver"] = trace
        res["b"] = {"float64": b64, "float64_repr": repr(b64), "float32": b32, "float32_hex": sm.f32_hex(b32)}
        res["mass_analytic"] = {"at_b64": mean_mass(b64, d), "at_b32": mean_mass(b32, d)}
        with contextlib.redirect_stdout(sys.stderr):
            mig = sm.migrate(parent, partial, swap_bias=b32)
        res["migration"] = {kk: v for kk, v in mig.items() if kk != "verify"}
        res["migration"]["verify_ok"] = mig["verify"]["ok"]
        res["migration"]["zip_diff"] = [(x["member"], x["field"], x["expected"]) for x in mig["verify"]["zip_diff"]["differences"]]
        chk = saved_mass(str(partial), caps, b32)
        mass_b = chk.pop("mass")
        res["saved_model_check"] = chk
        res["at_calibrated_b"] = distribution(mass_b, margin + b32)     # margin here = cached margin + b32
        if sm.f32_hex(chk["scalar_in_zip"]) != sm.f32_hex(b32):
            raise CalibrationStop(f"the saved scalar {chk['scalar_in_zip']!r} is not b32 {b32!r}")
        if not abs(chk["mean"] - TARGET) <= TOL:
            raise CalibrationStop(f"saved-model mean mass {chk['mean']!r} misses {TARGET} by more than {TOL}")
        os.replace(partial, out_p)
        res["out"] = {"path": str(out_p), "sha256": sa.sha256(out_p)}
        res["status"] = "OK"
    except CalibrationStop as e:
        res["status"], res["reason"] = "STOPPED", str(e)
        if partial.exists():
            partial.unlink()
    res["seconds"] = round(time.time() - t0, 1)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("k", type=int, choices=(1, 2, 3))
    ap.add_argument("parent")
    ap.add_argument("out")
    ap.add_argument("result")
    a = ap.parse_args()
    import torch
    torch.set_num_threads(1)
    import shop08_acceptance as sa
    res = calibrate(a.k, a.parent, a.out, list(range(sa.DEALS[0], sa.DEALS[0] + sa.DEALS[1])))
    Path(a.result).parent.mkdir(parents=True, exist_ok=True)
    Path(a.result).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({kk: res.get(kk) for kk in ("copy", "status", "reason", "n_states", "b", "mass_analytic", "saved_model_check", "out")},
                     indent=1, default=str))
    sys.exit(0 if res["status"] == "OK" else 4)


if __name__ == "__main__":
    main()
