"""shop08 acceptance A2, A3a, A3b and A4 on the non-panel deals (notes/decisions/shop08_plan.md section 4 A).

    .balatro/bin/python scripts/shop08_acceptance.py copy K OLD.zip NEW.zip PART.json [--deals 797500 20]
    .balatro/bin/python scripts/shop08_acceptance.py merge OUT.json PART1.json PART2.json PART3.json

`copy` measures one copy K (OLD = shop04c_sK/final.zip, NEW = the migrated shop08r_init_sK.zip, read from disk and
hashed, never re-migrated); `merge` joins the three parts and applies the predeclared thresholds. It reports and never
decides: an escalation or a failure is written into the JSON and printed, nothing is changed in response.

**Lockstep (A2 M1, A3a, A4).** shop04c_sK plays arm A greedily, exactly as `rust_scripted_shop` does
(`model.predict(obs, action_masks=mask, deterministic=True)`), on a flag-off Python env (`evaluate.make_env`, the
reevaluate.ROWS flags, prefix EVAL, 600-step cap). A flag-on env (`shop_swaps=True`) is stepped with the same action;
the two state hashes must agree after every step. The flag-off env gives the 62-wide observation and the old mask, the
flag-on env the 63-wide observation and the new mask (cap included; the counter stays 0 because shop04c never swaps).
At every decision state:
- M1: the migrated model on (63-wide obs, old mask) picks shop04c's greedy action on (62-wide obs, old mask); the raw
  logits on the old mask's legal entries agree within 1e-5 (raw = the policy's logits before masking, captured on the
  same `get_distribution` path `predict` uses).
- A3a, shop phase only: set 1 = states with 2 or more jokers; set 2 = states with at least one represented agent-legal
  Left entry (type 15 legal in the new mask, so index < 32); set 3 = set 1 without a represented swap. On set 2: mean
  legal swap probability mass under the new mask (float64 softmax of the raw logits over the new mask; exact zeros
  counted), the share where the migrated greedy action (new mask) differs from shop04c's, the share where it is a swap,
  exact ties (top two legal logits equal) and near ties (within 1e-4).
- A4: on set 1, the share of states with a type-15 entry at index 32 or more (`shop_swap_rule.over_index`).

**A3b.** The migrated copy plays the same deals greedily on a flag-on env (new mask and cap, AO off, no training):
visits that reach the cap, immediate undos, agent swaps per visit (over all shop visits and over visits with swaps),
invariant failures (`SwapMaskError`, recorded with deal and step, the game then ends), truncations, blinds.

**M0** is `shop08_migrate.verify(OLD, NEW)` on the files (tensors and Adam state by parameter name, flag-off refusal,
untrunk, whole-zip diff).

Thresholds (plan 4 A3, A4), per copy, report-only: escalate if mean swap mass on set 2 < 0.5% or if greedy picks a
swap on > 25% of set 2 (exactly 0.5% or 25% does not); A4 > 5% -> plan amendment. Set 1 or set 2 empty fails A3 for
that copy; set 3 empty makes its metrics N/A.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import platform
import sys
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

DEALS = (797500, 20)                     # the shop08 non-panel block 797500-797519; never the panel 100000-100299
PANEL = range(100000, 100300)
ENV_FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)   # reevaluate.ROWS shop04c / shop08r
SWAP_LEFT = 15
M1_TOL = 1e-5
NEAR_TIE = 1e-4
MASS_ESCALATE = 0.005                    # mean swap mass < 0.5% escalates
GREEDY_SWAP_PCT = 25                     # greedy swap share > 25% escalates
A4_PCT = 5                               # rows past 32 on > 5% of set 1 -> amendment
START = {1: 3_003_392, 2: 3_002_992, 3: 3_003_392}
PARENT_SHA = {1: "4ef81db9", 2: "a7967a0a", 3: "1da68d9e"}
CODE = ("shop08_acceptance.py", "shop08_migrate.py", "shop_swap_rule.py", "balatro_wrappers.py", "rust_shop_view.py",
        "shop_view.py", "shop_head.py", "evaluate.py")


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_logits(policy, obs: dict) -> np.ndarray:
    """The policy's logits before masking, (n_actions,), through the same get_distribution path predict uses."""
    import torch as th
    box: dict[str, Any] = {}
    orig = policy._logits_from_latent  # noqa: SLF001

    def hook(latent):
        out = orig(latent)
        box["raw"] = out
        return out

    policy._logits_from_latent = hook  # noqa: SLF001
    try:
        with th.no_grad():
            obs_t, _ = policy.obs_to_tensor(obs)
            policy.get_distribution(obs_t)
    finally:
        del policy._logits_from_latent  # noqa: SLF001
    return box["raw"][0].double().numpy()


def greedy(model, obs: dict, mask: np.ndarray) -> int:
    return int(model.predict(obs, action_masks=mask, deterministic=True)[0])


def masked_argmax(raw: np.ndarray, mask: np.ndarray) -> int:
    return int(np.flatnonzero(mask)[np.argmax(raw[mask])])


def softmax_masked(raw: np.ndarray, mask: np.ndarray) -> np.ndarray:
    z = raw[mask] - raw[mask].max()
    p = np.exp(z)
    out = np.zeros_like(raw)
    out[mask] = p / p.sum()
    return out


def envs(swaps: bool):
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    env = make_env(seed_prefix="EVAL", shop_swaps=swaps, **ENV_FLAGS)
    return env, run_wrapper_of(env)


def check_deals(deals: list[int]) -> None:
    bad = [d for d in deals if d in PANEL or not 797500 <= d <= 797519]
    if bad:
        raise SystemExit(f"deals {bad} outside the shop08 non-panel block 797500-797519")


# ------------------------------------------------------------------------------------------------ lockstep (A2 M1, A3a, A4)
def lockstep(old, new, deal: int, acc: dict) -> None:
    import shop_swap_rule as ssr
    off, rw_off = envs(False)
    on, rw_on = envs(True)
    o_off, _ = off.reset(seed=deal)
    o_on, _ = on.reset(seed=deal)
    g = {"deal": deal, "steps": 0, "hash_mismatch": None, "end": None}
    if rw_off.cache.game.state_hash() != rw_on.cache.game.state_hash():
        g["hash_mismatch"] = 0
        acc["games"].append(g)
        return
    while True:
        step = g["steps"]
        phase = rw_off._phase()  # noqa: SLF001
        types = np.asarray([int(fa.action_type) for fa in rw_off.action_table], dtype=np.int64)
        types_on = [int(fa.action_type) for fa in rw_on.action_table]
        if types.tolist() != types_on:
            acc["fail"].append({"deal": deal, "step": step, "what": "action tables differ"})
            g["end"] = "tables differ"
            break
        m_old = np.asarray(off.action_masks(), dtype=bool)
        try:
            m_new = np.asarray(on.action_masks(), dtype=bool)
        except ssr.SwapMaskError as e:
            acc["invariant_failures"].append({"deal": deal, "step": step, "phase": phase, "error": str(e)})
            g["end"] = "SwapMaskError"
            break
        n = len(types)
        t15 = np.zeros(len(m_old), dtype=bool)
        t15[:n] = types == SWAP_LEFT
        if not np.array_equal(m_old, m_new & ~t15) or (m_new & t15 & ~ssr.eligible(types, len(m_old), phase, 0)).any():
            acc["mask_relation_breaks"].append({"deal": deal, "step": step, "phase": phase})
        # observations: every key equal; shop rows equal on the first 62 columns except the described swap rows
        for k in o_off:
            if k == "shop_actions":
                a, b = o_off[k], o_on[k]
                rows = np.ones(a.shape[0], dtype=bool)
                rows[:min(n, a.shape[0])] &= types[:a.shape[0]] != SWAP_LEFT
                if not (np.array_equal(a[rows], b[rows, :a.shape[1]]) and not b[rows, a.shape[1]:].any()):
                    acc["obs_breaks"].append({"deal": deal, "step": step, "key": k})
            elif not np.array_equal(o_off[k], o_on[k]):
                acc["obs_breaks"].append({"deal": deal, "step": step, "key": k})
        raw_old, raw_new = raw_logits(old.policy, o_off), raw_logits(new.policy, o_on)
        a_old = greedy(old, o_off, m_old)
        a_mig = greedy(new, o_on, m_old)
        acc["m1_states"] += 1
        acc["m1_argmax_vs_predict"] += int(masked_argmax(raw_old, m_old) != a_old)
        if a_mig != a_old:
            acc["m1_action_mismatch"].append({"deal": deal, "step": step, "phase": phase, "old": a_old, "migrated": a_mig})
        d = float(np.abs(raw_new[m_old] - raw_old[m_old]).max())
        if d > acc["m1_max_legal_logit_diff"]:
            acc["m1_max_legal_logit_diff"] = d
            acc["m1_max_at"] = {"deal": deal, "step": step, "phase": phase}
        lp_old = np.log(softmax_masked(raw_old, m_old)[m_old])
        lp_new = np.log(softmax_masked(raw_new, m_old)[m_old])
        acc["m1_max_legal_logprob_diff"] = max(acc["m1_max_legal_logprob_diff"], float(np.abs(lp_new - lp_old).max()))
        if phase == "shop":
            acc["shop_states"] += 1
            jokers = len(rw_off.cache.game.jokers)
            rep = m_new & t15
            s1, s2 = jokers >= 2, bool(rep.any())
            if s2 and not s1:
                acc["fail"].append({"deal": deal, "step": step, "what": "a represented swap with fewer than 2 jokers"})
            if s1:
                acc["set1"] += 1
                acc["a4_over"] += int(ssr.over_index(types, phase, len(m_old)) > 0)
                acc["set3"] += int(not s2)
                acc["jokers_hist"][str(jokers)] = acc["jokers_hist"].get(str(jokers), 0) + 1
            if s2:
                acc["set2"] += 1
                p = softmax_masked(raw_new, m_new)
                mass = float(p[rep].sum())
                acc["mass"].append(mass)
                a_new = greedy(new, o_on, m_new)
                acc["greedy_changed"] += int(a_new != a_old)
                acc["greedy_swap"] += int(a_new < n and types[a_new] == SWAP_LEFT)
                acc["argmax_vs_predict_new"] += int(masked_argmax(raw_new, m_new) != a_new)
                top = np.sort(raw_new[m_new])[::-1]
                if len(top) >= 2:
                    acc["exact_ties"] += int(top[0] == top[1])
                    acc["near_ties"] += int(top[0] - top[1] <= NEAR_TIE)
                acc["n_legal_swaps"].append(int(rep.sum()))
        o_off, r_off, te_off, tr_off, _ = off.step(a_old)
        o_on, r_on, te_on, tr_on, _ = on.step(a_old)
        g["steps"] += 1
        if rw_off.cache.game.state_hash() != rw_on.cache.game.state_hash():
            g["hash_mismatch"] = g["steps"]
            g["end"] = "hash mismatch"
            break
        if (r_off, te_off, tr_off) != (r_on, te_on, tr_on):
            acc["fail"].append({"deal": deal, "step": step, "what": "reward or done differ"})
        if te_off or tr_off:
            g["end"] = "truncated" if tr_off else "terminated"
            break
    acc["games"].append(g)


# ------------------------------------------------------------------------------------------------ A3b rollouts
def rollout(new, deal: int) -> dict:
    import shop_swap_rule as ssr
    env, rw = envs(True)
    obs, info = env.reset(seed=deal)
    r = {"deal": deal, "steps": 0, "invariant_failure": None, "bad_swaps": 0, "swaps_at_32_plus": 0}
    done, trunc = False, False
    while not done:
        phase = rw._phase()  # noqa: SLF001
        table = rw.action_table
        try:
            m = np.asarray(env.action_masks(), dtype=bool)
            a = greedy(new, obs, m)
            t = int(table[a].action_type) if a < len(table) else -1
            if 15 <= t <= 20 and (t != SWAP_LEFT or phase != "shop"):
                r["bad_swaps"] += 1
            if t == SWAP_LEFT and a >= ssr.MAX_INDEX:
                r["swaps_at_32_plus"] += 1
            obs, _, te, tr, info = env.step(a)
        except ssr.SwapMaskError as e:
            r["invariant_failure"] = {"step": r["steps"], "phase": phase, "error": str(e)}
            break
        r["steps"] += 1
        done, trunc = te or tr, tr
    c = rw.swaps
    r.update({"truncated": bool(trunc), "won": bool(info.get("run/won", False)), "blinds": int(info.get("run/blinds_beaten", rw._blinds)),  # noqa: SLF001
              "dead_end": "run/dead_end" in info, "agent_steps": int(info.get("run/agent_steps", -1)),
              "shop_visits": int(c.visit), "agent_swaps": int(c.agent_swaps), "visits_with_swaps": len(c.visits),
              "visits_at_cap": sum(v.at_cap for v in c.visits), "undos": int(c.undos), "over_cap": int(c.over_cap),
              "swaps_per_visit_with_swaps": [v.swaps for v in c.visits]})
    return r


# ------------------------------------------------------------------------------------------------ one copy
def run_copy(k: int, old_zip: str, new_zip: str, deals: list[int]) -> dict:
    import shop08_migrate as sm
    from sb3_contrib import MaskablePPO
    check_deals(deals)
    t0 = time.time()
    res: dict[str, Any] = {"copy": k, "old": {"path": old_zip, "sha256": sha256(old_zip)}, "new": {"path": new_zip, "sha256": sha256(new_zip)},
                           "deals": deals}
    if not res["old"]["sha256"].startswith(PARENT_SHA[k]):
        raise SystemExit(f"{old_zip} is not shop04c_s{k} (sha256 {res['old']['sha256'][:12]})")
    with contextlib.redirect_stdout(sys.stderr):
        try:
            v = sm.verify(old_zip, new_zip)
            res["m0"] = {"ok": True, "num_timesteps": v["num_timesteps"], "start_expected": START[k],
                         "optimizer_states": v["optimizer_states"], "n_params": v["n_params"], "untrunk": v["untrunk"],
                         "zip_diff_differences": [(d["member"], d["field"], d["expected"]) for d in v["zip_diff"]["differences"]],
                         "zip_diff_unexpected": v["zip_diff"]["unexpected"]}
            res["m0"]["ok"] = v["num_timesteps"] == START[k]
        except sm.MigrationError as e:
            res["m0"] = {"ok": False, "error": str(e)}
        old = MaskablePPO.load(old_zip, device="cpu")
        new = MaskablePPO.load(new_zip, device="cpu")
    acc: dict[str, Any] = {"games": [], "fail": [], "invariant_failures": [], "mask_relation_breaks": [], "obs_breaks": [],
                           "m1_states": 0, "m1_action_mismatch": [], "m1_argmax_vs_predict": 0, "m1_max_legal_logit_diff": 0.0,
                           "m1_max_at": None, "m1_max_legal_logprob_diff": 0.0, "shop_states": 0, "set1": 0, "set2": 0,
                           "set3": 0, "a4_over": 0, "mass": [], "greedy_changed": 0, "greedy_swap": 0,
                           "argmax_vs_predict_new": 0, "exact_ties": 0, "near_ties": 0, "n_legal_swaps": [], "jokers_hist": {}}
    for d in deals:
        lockstep(old, new, d, acc)
    res["lockstep_seconds"] = round(time.time() - t0, 1)
    t1 = time.time()
    res["a3b_games"] = [rollout(new, d) for d in deals]
    res["a3b_seconds"] = round(time.time() - t1, 1)
    mass = np.asarray(acc.pop("mass"), dtype=np.float64)
    nls = acc.pop("n_legal_swaps")
    res["lockstep"] = acc
    res["mass_stats"] = None if not len(mass) else {
        "mean": float(mass.mean()), "median": float(np.median(mass)), "min": float(mass.min()), "max": float(mass.max()),
        "exact_zero": int((mass == 0).sum()), "below_1e-12": int((mass < 1e-12).sum()),
        "mean_legal_swaps_per_state": float(np.mean(nls))}
    res["seconds"] = round(time.time() - t0, 1)
    return res


# ------------------------------------------------------------------------------------------------ verdicts (report only)
def judge(c: dict) -> dict:
    L = c["lockstep"]
    games = c["lockstep"]["games"]
    complete = all(g["end"] in ("terminated", "truncated") and g["hash_mismatch"] is None for g in games)
    a2 = {"m0_ok": bool(c["m0"].get("ok")), "states": L["m1_states"], "action_mismatches": len(L["m1_action_mismatch"]),
          "max_legal_logit_diff": L["m1_max_legal_logit_diff"], "max_legal_logprob_diff": L["m1_max_legal_logprob_diff"],
          "lockstep_complete": complete, "hash_mismatches": sum(g["hash_mismatch"] is not None for g in games),
          "invariant_failures": len(L["invariant_failures"]), "mask_relation_breaks": len(L["mask_relation_breaks"]),
          "obs_breaks": len(L["obs_breaks"]), "other_failures": len(L["fail"])}
    a2["pass"] = (a2["m0_ok"] and complete and a2["action_mismatches"] == 0 and a2["max_legal_logit_diff"] <= M1_TOL
                  and not (a2["invariant_failures"] or a2["mask_relation_breaks"] or a2["obs_breaks"] or a2["other_failures"]))
    n1, n2, n3 = L["set1"], L["set2"], L["set3"]
    ms = c["mass_stats"]
    a3a = {"shop_states": L["shop_states"], "set1_2plus_jokers": n1, "set2_represented_swap": n2, "set3_2plus_no_swap": n3,
           "set3_share_of_set1": (n3 / n1) if n1 else None,
           "set2_mean_swap_mass": ms["mean"] if ms else None, "set2_mass": ms,
           "greedy_changed": L["greedy_changed"], "greedy_changed_share": (L["greedy_changed"] / n2) if n2 else None,
           "greedy_swap": L["greedy_swap"], "greedy_swap_share": (L["greedy_swap"] / n2) if n2 else None,
           "exact_ties": L["exact_ties"], "near_ties_1e-4": L["near_ties"], "argmax_vs_predict_new": L["argmax_vs_predict_new"],
           "set3_metrics": "N/A (set 3 empty)" if n3 == 0 else "count and share only (no metric is conditioned on set 3)",
           "jokers_hist_set1": L["jokers_hist"]}
    a3a["fail"] = [s for s, n in (("set 1 empty", n1), ("set 2 empty", n2)) if n == 0]
    esc = []
    if n2:
        if ms["mean"] < MASS_ESCALATE:
            esc.append(f"mean swap mass {ms['mean']:.6g} < 0.5%" + (" (exact zeros present)" if ms["exact_zero"] else ""))
        if L["greedy_swap"] * 100 > GREEDY_SWAP_PCT * n2:
            esc.append(f"greedy picks a swap on {L['greedy_swap']}/{n2} = {L['greedy_swap'] / n2:.2%} > 25%")
    a3a["escalate"] = esc
    a4 = {"set1": n1, "over_32": L["a4_over"], "share": (L["a4_over"] / n1) if n1 else None,
          "amendment": bool(n1 and L["a4_over"] * 100 > A4_PCT * n1)}
    gs = c["a3b_games"]
    visits = sum(g["shop_visits"] for g in gs)
    swaps = sum(g["agent_swaps"] for g in gs)
    vws = sum(g["visits_with_swaps"] for g in gs)
    per_visit = [s for g in gs for s in g["swaps_per_visit_with_swaps"]]
    a3b = {"games": len(gs), "games_complete": sum(g["invariant_failure"] is None for g in gs),
           "invariant_failures": sum(g["invariant_failure"] is not None for g in gs),
           "truncations": sum(g["truncated"] for g in gs), "dead_ends": sum(g["dead_end"] for g in gs),
           "wins": sum(g["won"] for g in gs), "blinds_mean": float(np.mean([g["blinds"] for g in gs])),
           "blinds": [g["blinds"] for g in gs], "steps_mean": float(np.mean([g["steps"] for g in gs])),
           "steps_max": max(g["steps"] for g in gs), "shop_visits": visits, "agent_swaps": swaps,
           "visits_with_swaps": vws, "visits_at_cap": sum(g["visits_at_cap"] for g in gs), "undos": sum(g["undos"] for g in gs),
           "swaps_per_visit_all": (swaps / visits) if visits else None,
           "swaps_per_visit_with_swaps": (swaps / vws) if vws else None, "max_swaps_in_a_visit": max(per_visit, default=0),
           "games_with_a_swap": sum(g["agent_swaps"] > 0 for g in gs), "over_cap_rows": sum(g["over_cap"] for g in gs),
           "forbidden_swaps_taken": sum(g["bad_swaps"] for g in gs), "swaps_at_index_32_plus": sum(g["swaps_at_32_plus"] for g in gs)}
    a3b["fail"] = a3b["invariant_failures"] > 0 or a3b["forbidden_swaps_taken"] > 0 or a3b["swaps_at_index_32_plus"] > 0 \
        or a3b["max_swaps_in_a_visit"] > 10
    return {"A2": a2, "A3a": a3a, "A4": a4, "A3b": a3b}


def merge(out: str, parts: list[str]) -> dict:
    copies = [json.loads(Path(p).read_text()) for p in parts]
    verdicts = {f"s{c['copy']}": judge(c) for c in copies}
    summary = {k: {"A2_pass": v["A2"]["pass"], "A3a_fail": v["A3a"]["fail"], "A3_escalate": v["A3a"]["escalate"],
                   "A3b_fail": v["A3b"]["fail"], "A4_amendment": v["A4"]["amendment"]} for k, v in verdicts.items()}
    attention = [f"{k}: {x}" for k, s in summary.items() for x in
                 (["A2 FAIL"] if not s["A2_pass"] else []) + [f"A3 FAIL {f}" for f in s["A3a_fail"]] +
                 [f"A3 ESCALATE {e}" for e in s["A3_escalate"]] + (["A3b FAIL"] if s["A3b_fail"] else []) +
                 (["A4 AMENDMENT (> 5%)"] if s["A4_amendment"] else [])]
    doc = {"plan": "notes/decisions/shop08_plan.md section 4 A2, A3a, A3b, A4", "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "thresholds": {"m1_logit_tol": M1_TOL, "near_tie": NEAR_TIE, "mass_escalate_below": MASS_ESCALATE,
                          "greedy_swap_escalate_above_pct": GREEDY_SWAP_PCT, "a4_amendment_above_pct": A4_PCT},
           "attention": attention, "summary": summary, "verdicts": verdicts, "env": copies[0].get("env"),
           "copies": copies}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(doc, indent=1, default=str))
    return doc


def env_record() -> dict:
    here = Path(__file__).resolve().parent
    return {"python": sys.executable, "platform": platform.platform(),
            "packages": {p: version(p) for p in ("jackdaw", "stable-baselines3", "sb3-contrib", "torch", "gymnasium", "numpy")},
            "code_sha256": {f: sha256(here / f) for f in CODE}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("copy")
    c.add_argument("k", type=int, choices=(1, 2, 3))
    c.add_argument("old")
    c.add_argument("new")
    c.add_argument("part")
    c.add_argument("--deals", nargs=2, type=int, default=list(DEALS), metavar=("FIRST", "N"))
    m = sub.add_parser("merge")
    m.add_argument("out")
    m.add_argument("parts", nargs="+")
    a = ap.parse_args()
    if a.cmd == "copy":
        import torch
        torch.set_num_threads(1)
        res = run_copy(a.k, a.old, a.new, list(range(a.deals[0], a.deals[0] + a.deals[1])))
        res["env"] = env_record()
        Path(a.part).parent.mkdir(parents=True, exist_ok=True)
        Path(a.part).write_text(json.dumps(res, indent=1, default=str))
        print(json.dumps(judge(res), indent=1, default=str))
    else:
        doc = merge(a.out, a.parts)
        print(json.dumps({"attention": doc["attention"], "summary": doc["summary"]}, indent=1))


if __name__ == "__main__":
    main()
