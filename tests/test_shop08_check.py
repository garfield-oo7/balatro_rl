"""scripts/shop08_check.py (shop08 plan section 4 V, E, P): the tested branches frozen with the tool, plus the V checks.

Synthetic results.json and per_seed.csv only (built here in the shape `rust_shop_panel.run_job` writes and
`rust_scripted_shop.play_seed` returns); no game is played. The plan's tested branches (4 P): three valid pairs with
CI above 0, below 0 and spanning 0; one copy stopped with CI above 0 (no HELPS) and below 0 (HURTS); one copy with
inadequate exposure and a positive CI (no HELPS); all copies inadequate; no pairs; an incomplete panel (INVALID);
duplicate deals refused. Two Sol r2 finding 2 checks: E is read on the AO-on cell, and the verdict's interval is over
the valid pairs only (not the ungated statistic of logs/shop01c_primary.py).
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "shop08_check.py"
sys.path.insert(0, str(ROOT / "scripts"))
import shop08_check as sc  # noqa: E402

PANEL = list(range(100_000, 100_300))


def c_on(s: int) -> int:
    return (s * 7) % 20


DELTA = {"pos": lambda s: int(s % 2 == 1), "neg": lambda s: -int(s % 2 == 1),
         "span": lambda s: 1 if s % 4 == 0 else (-1 if s % 4 == 2 else 0), "big": lambda s: 4 + (s % 3)}


def _row(seed: int, agent: str, arm: str, b: int, swaps: int) -> tuple[dict, list, list, list, list]:
    """(row, events, swap_log, ao_log, game_end) for one game."""
    treat, ao = agent.startswith("shop08r"), arm == "AO"
    rule = 1 if ao else 0
    agent_steps = 100 + swaps
    steps = agent_steps + rule
    row = {"seed": seed, "blinds": b, "ante": 3, "won": int(b >= 24), "steps": steps, "dead_end": 0, "masked_taken": 0,
           "visits": [{"joker_buys": 0}]}
    events = [{"seed": seed, "ante": 1, "phase": "shop", "action": "BuyCard", "key": "j_joker", "set": "Joker", "cost": 4,
               "dollars": 4, "rule": ""}]
    log, fir = [], []
    if treat:
        boards = ["11 12 13", "12 11 13"]
        for i in range(swaps):
            log.append({"seed": seed, "step": 10 + i, "visit": 1, "ante": 1, "index": 3, "entity": 1, "sid_a": 11, "sid_b": 12,
                        "undo": int(i > 0), "board_before": boards[i % 2], "board_after": boards[(i + 1) % 2]})
            events.append({**events[0], "action": "SwapJokersLeft", "key": "", "set": "", "cost": ""})
        net = int(swaps % 2 == 1)
        row.update({"agent_swaps": swaps, "visits_with_swaps": int(swaps > 0), "visits_at_cap": int(swaps == sc.CAP),
                    "swap_undos": max(0, swaps - 1), "swap_over_cap": 0, "net_reorder_exits": net})
        row["visits"][0].update({"agent_swaps": swaps, "swap_cap_reached": int(swaps == sc.CAP),
                                 "swap_undos": max(0, swaps - 1), "exit_seen": 1, "acquisition_changes": 0,
                                 "net_reorder": net, "acquired_moved": 0, "ao_fired": int(ao), "ao_changed_exit": int(ao)})
    if ao or treat:
        row.update({"engine_steps": steps, "rule_swaps": rule, "agent_steps": agent_steps})
    if ao:
        row.update({"ao_firings": 1, "ao_changing_firings": 1, "ao_swaps": 1, "ao_unreadable": 0})
        fir.append({"seed": seed, "step": 50, "visit": 1, "ante": 3, "n_jokers": 3, "reason": "", "swaps": 1, "changed": 1,
                    "unreadable": 0, "s_before": "1", "s_after": "2", "n_max": 3, "board_before": "a b c",
                    "board_after": "b a c", "sids_before": "11 12 13", "sids_after": "12 11 13", "copies_before": "",
                    "copies_after": ""})
    end = [{"seed": seed, "outcome": "won" if b >= 24 else "lost", "end_phase": "game_over", "ante": 3, "steps": steps,
            "blind_open": 0, "n_jokers": 3, "keys": "", "board": ""}]
    return row, events, log, fir, end


def make_job(agent: str, arm: str, values: dict[int, int], exposed: int = 300, swaps: int = 2) -> dict:
    treat = agent.startswith("shop08r")
    job = {"agent": agent, "arm": arm, "model": f"runs/{agent}/final.zip",
           "identity": {"model_sha256": f"sha-{agent}", "flags": {"shop_actions": True, **({"shop_swaps": True} if treat else {})},
                        **({"ao": {"version": 1}} if arm == "AO" else {})},
           "rows": [], "events": [], "hand_events": [], "offers": [], "swap_log": [], "ao_log": [], "game_end": [],
           "blinds": [], "hands": [], "lh_log": [], "af_changes": [], "af_sales": [], "seconds": 1.0}
    for i, s in enumerate(PANEL):
        row, ev, log, fir, end = _row(s, agent, arm, values[s], swaps if (treat and i < exposed) else 0)
        job["rows"].append(row)
        job["events"] += ev
        job["swap_log"] += log
        job["ao_log"] += fir
        job["game_end"] += end
    return job


def build(tmp: Path, deltas=("pos", "pos", "pos"), exposed=(300, 300, 300), exposed_a=None, stopped=(), mutate=None,
          name="results.json") -> Path:
    """results.json for the six agents x arms A, AO minus `stopped`; per copy k: c_on = c_on(s), r_on = c_on + delta_k,
    c_off = c_on - (s % 2), r_off = c_on; treatment AO cell with `exposed[k]` games with 2 agent swaps, A cell with
    `exposed_a[k]` (default the same)."""
    exposed_a = exposed_a or exposed
    jobs = []
    for k in (1, 2, 3):
        d = DELTA[deltas[k - 1]]
        vals = {("shop08c", "AO"): {s: c_on(s) for s in PANEL}, ("shop08c", "A"): {s: c_on(s) - s % 2 for s in PANEL},
                ("shop08r", "AO"): {s: c_on(s) + d(s) for s in PANEL}, ("shop08r", "A"): {s: c_on(s) for s in PANEL}}
        for (run, arm), v in vals.items():
            agent = f"{run}_s{k}"
            if agent in stopped:
                continue
            jobs.append(make_job(agent, arm, v, exposed=(exposed if arm == "AO" else exposed_a)[k - 1]))
    res = {"thresholds": {}, "seed_offset": 100_000, "n": 300, "results": jobs}
    if mutate:
        mutate(res)
    p = tmp / name
    p.write_text(json.dumps(res))
    return p


def per_seed(tmp: Path, results: Path, dup: str | None = None, extra: dict | None = None) -> Path:
    """per_seed.csv rows <agent>+shopAO from the AO cells (as `rust_shop_panel.py --record` writes them)."""
    res = json.loads(results.read_text())
    lines = ["agent,mode,seed,blinds"]
    for j in res["results"]:
        if j["arm"] == "AO":
            lines += [f"{j['agent']}+shopAO,greedy,{r['seed']},{r['blinds']}" for r in j["rows"]]
            if j["agent"] == dup:
                lines.append(f"{j['agent']}+shopAO,greedy,{j['rows'][0]['seed']},{j['rows'][0]['blinds']}")
    for name, f in (extra or {}).items():
        lines += [f"{name},greedy,{s},{f(s)}" for s in PANEL]
    p = tmp / "per_seed.csv"
    p.write_text("\n".join(lines) + "\n")
    return p


def run(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


def full(tmp: Path, stopped=(), **kw) -> tuple[subprocess.CompletedProcess, Path, Path]:
    """validity + exposure + verdict; returns the verdict's process."""
    res = build(tmp, stopped=stopped, **kw)
    st = ["--stopped", *stopped] if stopped else []
    v = run("validity", "--results", res, *st, "--json-out", tmp / "V.json")
    e = run("exposure", "--results", res, *st, "--json-out", tmp / "E.json")
    assert (tmp / "V.json").exists() and (tmp / "E.json").exists(), v.stdout + e.stdout
    ps = per_seed(tmp, res)
    return run("verdict", "--validity", tmp / "V.json", "--exposure", tmp / "E.json", "--per-seed", ps, *st), v, e


def verdict_line(out: subprocess.CompletedProcess) -> str:
    return [x for x in out.stdout.splitlines() if x.startswith("VERDICT")][-1]


# ------------------------------------------------------------------------------------------------ pins
def test_constants_pinned_to_the_code():
    import inspect

    import evaluate
    import joker_order_rule as jor
    import shop_swap_rule as ssr
    assert sc.CAP == ssr.CAP == 10
    assert sc.MAX_INDEX == ssr.MAX_INDEX == 32
    assert sc.GAME_FIELDS == ssr.GAME_FIELDS and sc.VISIT_FIELDS == ssr.VISIT_FIELDS
    assert set(sc.AO_ANTES) == set(jor.ANTES)
    assert sc.ENGINE_CAP == inspect.signature(evaluate.make_env).parameters["max_steps"].default == 600
    from jackdaw.env import ActionType
    assert ActionType(ssr.SWAP_LEFT).name == sc.SWAP_LEFT and ActionType(ssr.SWAP_RIGHT).name == sc.SWAP_RIGHT


# ------------------------------------------------------------------------------------------------ tested branches (4 P)
def test_three_valid_pairs_ci_above_zero_helps(tmp_path):
    out, v, e = full(tmp_path)
    assert v.returncode == 0 and "validity: PASS" in v.stdout, v.stdout
    assert e.returncode == 0, e.stdout
    assert out.returncode == 0, out.stdout + out.stderr
    assert verdict_line(out).startswith("VERDICT (shop08r vs shop08c, AO on): HELPS (subject to the review")
    assert "AUTHORITATIVE interval over the valid pairs only (s1, s2, s3), copies-mean over 3 pairs: +0.500" in out.stdout


def test_three_valid_pairs_ci_below_zero_hurts(tmp_path):
    out, _, _ = full(tmp_path, deltas=("neg", "neg", "neg"))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): HURTS"


def test_three_valid_pairs_ci_spanning_zero(tmp_path):
    out, _, _ = full(tmp_path, deltas=("span", "span", "span"))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO MEASURED READING"


def test_one_copy_stopped_positive_ci_no_helps(tmp_path):
    out, v, _ = full(tmp_path, stopped=("shop08r_s2",))
    assert v.returncode == 0, v.stdout
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO MEASURED READING (fewer than three pairs)"
    assert "copy 2: shop08r_s2 declared stopped (no final); pair left out" in out.stdout
    assert "stopped: shop08r_s2" in out.stdout
    assert "copies-mean over 2 pairs: +0.500" in out.stdout


def test_one_copy_stopped_negative_ci_hurts(tmp_path):
    out, _, _ = full(tmp_path, deltas=("neg", "neg", "neg"), stopped=("shop08c_s3",))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): HURTS"
    assert "copy 3: shop08c_s3 declared stopped (no final); pair left out" in out.stdout


def test_inadequate_exposure_copy_positive_ci_no_helps_and_interval_over_valid_pairs_only(tmp_path):
    # copy 1 fails E (29 < 30) with a large positive difference; copies 2-3 are valid with CI spanning 0
    out, _, e = full(tmp_path, deltas=("big", "span", "span"), exposed=(29, 300, 300))
    assert e.returncode == 2 and "INADEQUATE EXPOSURE on shop08r_s1" in e.stdout
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO MEASURED READING (fewer than three pairs)"
    assert "left out (inadequate exposure): copy 1" in out.stdout
    want = np.mean([[DELTA["span"](s) for s in PANEL]] * 2, 0)
    m, h = sc.ci(want)
    assert f"AUTHORITATIVE interval over the valid pairs only (s2, s3), copies-mean over 2 pairs: {sc.fmt(m, h)}" in out.stdout
    # the ungated statistic (all present pairs, as logs/shop01c_primary.py --base-suffix computes it) is different
    # and is never the verdict's interval
    ung = sc.ci(np.mean([[DELTA["big"](s) for s in PANEL], [DELTA["span"](s) for s in PANEL],
                         [DELTA["span"](s) for s in PANEL]], 0))
    assert ung[0] - ung[1] > 0                           # the ungated reading alone would look like HELPS
    assert f"ungated, descriptive only (includes left-out pairs; never the verdict's interval), copies-mean over 3 pairs: " \
           f"{sc.fmt(*ung)}" in out.stdout
    prim = subprocess.run([sys.executable, str(ROOT / "logs" / "shop01c_primary.py"), "--arm", "shop08r", "--suffix", "+shopAO",
                           "--base", "shop08c", "--base-suffix", "+shopAO", "--data", tmp_path / "per_seed.csv",
                           "--label-ungated"], capture_output=True, text=True)
    assert f"copies-mean over 3 seeds: {sc.fmt(*ung)}" in prim.stdout and prim.stdout.startswith("UNGATED STATISTIC")


def test_inadequate_exposure_one_copy_positive_ci_others_valid_no_helps(tmp_path):
    out, _, _ = full(tmp_path, deltas=("pos", "pos", "pos"), exposed=(300, 300, 10))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO MEASURED READING (fewer than three pairs)"


def test_all_copies_inadequate_exposure(tmp_path):
    out, _, e = full(tmp_path, exposed=(0, 29, 5))
    assert e.returncode == 2
    assert verdict_line(out).startswith("VERDICT (shop08r vs shop08c, AO on): INADEQUATE EXPOSURE")
    assert "descriptive only (no copy met E)" in out.stdout


def test_exposure_is_read_on_the_ao_cell(tmp_path):
    out, _, e = full(tmp_path, exposed=(29, 29, 29), exposed_a=(300, 300, 300))
    E = json.loads((tmp_path / "E.json").read_text())
    assert [E["copies"][f"shop08r_s{k}"]["exposed_games"] for k in (1, 2, 3)] == [29, 29, 29]
    assert E["copies"]["shop08r_s1"]["a_cell_exposed_games_not_used"] == 300
    assert verdict_line(out).startswith("VERDICT (shop08r vs shop08c, AO on): INADEQUATE EXPOSURE")
    d = tmp_path / "x"
    d.mkdir()
    out, _, _ = full(d, exposed=(30, 30, 30), exposed_a=(0, 0, 0))
    assert verdict_line(out).startswith("VERDICT (shop08r vs shop08c, AO on): HELPS")


def test_no_pairs(tmp_path):
    out, _, _ = full(tmp_path, stopped=("shop08c_s1", "shop08c_s2", "shop08c_s3"))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO PRIMARY ESTIMATE (no valid pair)"
    d = tmp_path / "t"
    d.mkdir()
    out, _, _ = full(d, stopped=("shop08r_s1", "shop08r_s2", "shop08r_s3"))
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): NO PRIMARY ESTIMATE (no valid pair)"


def test_incomplete_panel_invalid(tmp_path):
    def drop(res):
        j = next(j for j in res["results"] if j["agent"] == "shop08c_s2" and j["arm"] == "A")
        j["rows"].pop()
    out, v, _ = full(tmp_path, mutate=drop)
    assert v.returncode == 1 and "INVALID RUN" in v.stdout and "shop08c_s2/A: deals are not exactly" in v.stdout
    assert out.returncode == 1 and "VERDICT: none. INVALID RUN" in out.stdout


def test_duplicate_deals_refused(tmp_path):
    def dup(res):
        j = next(j for j in res["results"] if j["agent"] == "shop08r_s1" and j["arm"] == "AO")
        j["rows"][-1] = copy.deepcopy(j["rows"][0])
    out, v, _ = full(tmp_path, mutate=dup)
    assert v.returncode == 1 and "duplicates [100000]" in v.stdout
    assert out.returncode == 1
    # duplicate jobs, and duplicate per_seed rows
    d = tmp_path / "jobs"
    d.mkdir()
    res = build(d, mutate=lambda r: r["results"].append(copy.deepcopy(r["results"][0])))
    v = run("validity", "--results", res)
    assert v.returncode == 1 and "duplicate jobs" in v.stdout
    d = tmp_path / "ps"
    d.mkdir()
    out, _, _ = full(d)
    ps = per_seed(d, d / "results.json", dup="shop08c_s3")
    out = run("verdict", "--validity", d / "V.json", "--exposure", d / "E.json", "--per-seed", ps)
    assert out.returncode == 1 and "duplicate deal rows" in out.stdout


# ------------------------------------------------------------------------------------------------ structure and input binding
def test_missing_job_and_stopped_copy_jobs_invalid(tmp_path):
    res = build(tmp_path, mutate=lambda r: r["results"].pop())
    v = run("validity", "--results", res)
    assert v.returncode == 1 and "missing jobs" in v.stdout
    res = build(tmp_path)
    v = run("validity", "--results", res, "--stopped", "shop08r_s2")
    assert v.returncode == 1 and "jobs of declared stopped copies" in v.stdout


def test_split_results_files_and_flag_identity(tmp_path):
    res = json.loads(build(tmp_path).read_text())
    a, b = dict(res, results=res["results"][:6]), dict(res, results=res["results"][6:])
    (tmp_path / "a.json").write_text(json.dumps(a))
    (tmp_path / "b.json").write_text(json.dumps(b))
    assert run("validity", "--results", tmp_path / "a.json", tmp_path / "b.json").returncode == 0
    for j in res["results"]:
        if j["agent"] == "shop08c_s1":
            j["identity"]["flags"]["shop_swaps"] = True
    (tmp_path / "c.json").write_text(json.dumps(res))
    v = run("validity", "--results", tmp_path / "c.json")
    assert v.returncode == 1 and "identity flag shop_swaps True, expected False" in v.stdout


def test_verdict_refuses_mismatched_inputs(tmp_path):
    out, _, _ = full(tmp_path)
    ps = tmp_path / "per_seed.csv"
    out = run("verdict", "--validity", tmp_path / "V.json", "--exposure", tmp_path / "E.json", "--per-seed", ps,
              "--stopped", "shop08r_s2")
    assert out.returncode == 1 and "stopped copies disagree" in out.stdout
    E = json.loads((tmp_path / "E.json").read_text())
    E["results"][0]["sha256"] = "0" * 64
    (tmp_path / "E2.json").write_text(json.dumps(E))
    out = run("verdict", "--validity", tmp_path / "V.json", "--exposure", tmp_path / "E2.json", "--per-seed", ps)
    assert out.returncode == 1 and "different results files" in out.stdout
    text = ps.read_text().replace("shop08r_s1+shopAO,greedy,100003,", "shop08r_s1+shopAO,greedy,100003,9")
    (tmp_path / "ps2.csv").write_text(text)
    out = run("verdict", "--validity", tmp_path / "V.json", "--exposure", tmp_path / "E.json", "--per-seed", tmp_path / "ps2.csv")
    assert out.returncode == 1 and "differs from the validated AO cell" in out.stdout
    text = "\n".join(x for x in ps.read_text().splitlines() if not x.startswith("shop08c_s2+shopAO"))
    (tmp_path / "ps3.csv").write_text(text + "\n")
    out = run("verdict", "--validity", tmp_path / "V.json", "--exposure", tmp_path / "E.json", "--per-seed", tmp_path / "ps3.csv")
    assert out.returncode == 1 and "shop08c_s2+shopAO: no greedy rows" in out.stdout   # a missing row is not a stopped copy


# ------------------------------------------------------------------------------------------------ V checks
def _cell(res, agent, arm):
    return next(j for j in res["results"] if j["agent"] == agent and j["arm"] == arm)


def _validity(tmp_path, mutate) -> subprocess.CompletedProcess:
    return run("validity", "--results", build(tmp_path, mutate=mutate))


@pytest.mark.parametrize("what,mutate,msg", [
    ("masked", lambda r: _cell(r, "shop08r_s1", "AO")["rows"][5].update(masked_taken=1), "masked_taken 1"),
    ("dead end", lambda r: _cell(r, "shop08c_s1", "A")["rows"][5].update(dead_end=1), "dead end"),
    ("type 16", lambda r: _cell(r, "shop08r_s2", "A")["events"].append(
        {**_cell(r, "shop08r_s2", "A")["events"][0], "action": "SwapJokersRight"}), "SwapJokersRight"),
    ("pack swap", lambda r: _cell(r, "shop08r_s2", "A")["events"].append(
        {**_cell(r, "shop08r_s2", "A")["events"][0], "action": "SwapJokersLeft", "phase": "pack_opening"}), "outside phase shop"),
    ("control swap", lambda r: _cell(r, "shop08c_s1", "AO")["events"].append(
        {**_cell(r, "shop08c_s1", "AO")["events"][0], "action": "SwapJokersLeft"}), "control agent swaps 1"),
    ("control log", lambda r: _cell(r, "shop08c_s1", "A")["swap_log"].append(_cell(r, "shop08r_s1", "A")["swap_log"][0]),
     "control cell with 1 swap-log rows"),
    ("log count", lambda r: _cell(r, "shop08r_s1", "AO")["swap_log"].pop(), "agent swaps disagree"),
    ("not a left", lambda r: _cell(r, "shop08r_s3", "AO")["swap_log"][0].update(board_after="11 13 12"), "is not Left(1)"),
    ("index over", lambda r: _cell(r, "shop08r_s2", "AO")["swap_log"][0].update(index=32), "table index below 32"),
    ("index missing", lambda r: _cell(r, "shop08r_s2", "A")["swap_log"][0].pop("index"), "table index below 32"),
    ("ao steps", lambda r: _cell(r, "shop08c_s2", "AO")["rows"][7].update(engine_steps=999), "engine 999"),
    ("ao firings", lambda r: _cell(r, "shop08c_s2", "AO")["ao_log"].pop(), "ao_firings 1 != firing-log rows 0"),
    ("ao scope", lambda r: _cell(r, "shop08r_s2", "AO")["ao_log"][0].update(ante=2), "out of scope"),
    ("ao noop", lambda r: _cell(r, "shop08r_s2", "AO")["ao_log"][0].update(reason="pinned"), "a no-op firing with swaps"),
    ("ao changed", lambda r: _cell(r, "shop08c_s3", "AO")["ao_log"][0].update(changed=0), "disagrees with its sort_ids"),
    ("game_end", lambda r: _cell(r, "shop08c_s3", "A")["game_end"].pop(), "0 game_end rows"),
    ("rule in A", lambda r: _cell(r, "shop08r_s3", "A")["rows"][0].update(rule_swaps=1, steps=103, engine_steps=103),
     "rule swaps 1 in an AO-off cell"),
])
def test_validity_failures(tmp_path, what, mutate, msg):
    v = _validity(tmp_path, mutate)
    assert v.returncode == 1 and msg in v.stdout, (what, v.stdout)


def test_cap_per_visit(tmp_path):
    def over(res):
        j = _cell(res, "shop08r_s1", "AO")
        j["rows"][0]["visits"][0]["agent_swaps"] = sc.CAP + 1
    v = _validity(tmp_path, over)
    assert v.returncode == 1 and f"more than {sc.CAP} agent swaps in a visit" in v.stdout

    def at_cap(res):                                     # a visit at exactly the cap is valid
        j = _cell(res, "shop08r_s2", "AO")
        new = make_job("shop08r_s2", "AO", {int(x["seed"]): x["blinds"] for x in j["rows"]}, exposed=1, swaps=sc.CAP)
        j.update(new)
    v = _validity(tmp_path, at_cap)
    assert v.returncode == 0, v.stdout


def test_truncations_kept_at_the_agent_budget_and_otherwise_invalid(tmp_path):
    def budget(res):
        for agent, arm in (("shop08r_s1", "AO"), ("shop08c_s1", "A")):
            j = _cell(res, agent, arm)
            r, g = j["rows"][3], j["game_end"][3]
            rule = r.get("rule_swaps", 0)
            r["steps"] = sc.ENGINE_CAP + rule
            if "agent_steps" in r:
                r["agent_steps"], r["engine_steps"] = sc.ENGINE_CAP, sc.ENGINE_CAP + rule
            g.update(outcome="truncated", steps=r["steps"])
    v = run("validity", "--results", build(tmp_path, mutate=budget), "--json-out", tmp_path / "V.json")
    assert v.returncode == 0, v.stdout
    V = json.loads((tmp_path / "V.json").read_text())
    assert V["cells"]["shop08r_s1/AO"]["truncated"] == [100003] and V["truncated_per_copy"]["shop08c_s1"] == 1

    def early(res):
        j = _cell(res, "shop08r_s2", "AO")
        j["game_end"][4]["outcome"] = "truncated"
    v = _validity(tmp_path, early)
    assert v.returncode == 1 and "truncated but not at the agent budget" in v.stdout


# ------------------------------------------------------------------------------------------------ readouts
def test_readouts(tmp_path):
    res = build(tmp_path)
    ps = per_seed(tmp_path, res, extra={f"shop04c_s{k}+shopAO": (lambda s: c_on(s) - 1) for k in (1, 2, 3)})
    out = run("readouts", "--results", res, "--per-seed", ps)
    assert out.returncode == 0, out.stdout + out.stderr
    # r_on - r_off = delta (+0.5); c_on - c_off = s % 2 (+0.5); r_off - c_off = s % 2; interaction 0; vs shop04c +1.5 / +1
    assert "copies-mean r_on - r_off over 3 copies: +0.500" in out.stdout
    assert "copies-mean interaction (r_on - r_off) - (c_on - c_off) over 3 copies: +0.000" in out.stdout
    assert "copies-mean r_on - s04_on over 3 copies: +1.500" in out.stdout
    assert "copies-mean c_on - s04_on over 3 copies: +1.000" in out.stdout
    assert "agent swaps per game reaching the ante: ante 1 2.00 (600/300)" in out.stdout
    out = run("readouts", "--results", build(tmp_path, mutate=lambda r: r["results"][0]["rows"].pop()), "--per-seed", ps)
    assert out.returncode == 1 and "exact paired coverage required" in out.stdout


# ------------------------------------------------------------------------------------------------ further gaps
def test_verdict_refuses_a_non_panel_validity(tmp_path):
    out, _, _ = full(tmp_path)
    V = json.loads((tmp_path / "V.json").read_text())
    V["seeds"] = [797500, 797520]                        # e.g. a validity run on 20 acceptance deals
    (tmp_path / "V2.json").write_text(json.dumps(V))
    out = run("verdict", "--validity", tmp_path / "V2.json", "--exposure", tmp_path / "E.json", "--per-seed",
              tmp_path / "per_seed.csv")
    assert out.returncode == 1 and "validity was not run on the panel" in out.stdout and "VERDICT (" not in out.stdout


def test_hurts_with_a_single_valid_pair(tmp_path):
    out, _, _ = full(tmp_path, deltas=("neg", "neg", "neg"), stopped=("shop08r_s1", "shop08c_s2"))
    assert "AUTHORITATIVE interval over the valid pairs only (s3), copies-mean over 1 pairs" in out.stdout
    assert verdict_line(out) == "VERDICT (shop08r vs shop08c, AO on): HURTS"


def test_more_than_600_agent_steps_invalid(tmp_path):
    def long(res):
        j = _cell(res, "shop08c_s1", "A")
        j["rows"][2]["steps"] = j["game_end"][2]["steps"] = sc.ENGINE_CAP + 1
    v = _validity(tmp_path, long)
    assert v.returncode == 1 and f"{sc.ENGINE_CAP + 1} agent steps, more than the" in v.stdout


def test_treatment_row_without_swap_fields_invalid(tmp_path):
    v = _validity(tmp_path, lambda r: _cell(r, "shop08r_s1", "A")["rows"][0].pop("swap_undos"))
    assert v.returncode == 1 and "treatment row lacks ['swap_undos']" in v.stdout
