"""shop08 evaluation validity, exposure and the gated verdict (notes/decisions/shop08_plan.md section 4 V, E, P and the
secondary readouts). Reads results.json files written by `rust_shop_panel.py --out DIR` and data/jackdaw_0.2.3/per_seed.csv;
plays nothing, trains nothing, writes only its reports.

    shop08_check.py validity --results DIR/results.json [DIR2/results.json ...] [--stopped shop08r_s2 ...]
                             [--seeds 300 --seed-offset 100000] --json-out V.json
    shop08_check.py exposure --results DIR/results.json [...] [--stopped ...] --json-out E.json
    shop08_check.py verdict  --validity V.json --exposure E.json [--per-seed data/jackdaw_0.2.3/per_seed.csv]
                             [--stopped ...] [--out verdict.txt]
    shop08_check.py readouts --results DIR/results.json [...] [--stopped ...] [--per-seed ...] [--out readouts.txt]

The panel: `rust_shop_panel.py --agents shop08c_s1 shop08c_s2 shop08c_s3 shop08r_s1 shop08r_s2 shop08r_s3 --arms A AO
--fresh --out DIR`. Arm AO = the primary cell (`<agent>+shopAO`), arm A = the AO-off cell. `--stopped` names the
declared stopped (or unrun) copies (plan 4 T): such a copy has no final and therefore no cells. Every other copy's final
must have exactly one A job and one AO job, across all --results files together.

**Structure (every subcommand).** Exactly one job per (agent, arm) for the six agents minus the stopped ones and arms
A and AO; a missing, duplicate or unknown job, or any job of a stopped copy, is an INVALID RUN. The treatment's identity
carries `shop_swaps`, the control's does not; the AO job's identity carries AO's config and the A job's does not; both
cells of a copy were played by the same model file.

**validity (plan 4 V; exit 0 PASS, 1 INVALID RUN).** Per cell (every existing final, A and AO):
- V1: deals exactly 100000-100299 once each; one `game_end` row per deal, with the game's step count.
- V2: `masked_taken` 0; 0 dead ends; no `SwapJokersRight` event and no swap event outside phase `shop`. Control: 0 agent
  swaps (no swap event, an empty swap log, no shop08 swap fields on rows or visits). Treatment: every row and visit
  carries the shop08 fields; per deal, agent swaps (row) = swap-log rows = summed visit swaps = `SwapJokersLeft` events;
  at most CAP (10) agent swaps in any visit (visits and swap log); a cap-hit visit has exactly CAP swaps; undos and
  visits-with-swaps agree between row, visits and log; every logged swap is a Left(j): the board after is the board
  before with jokers j-1 and j exchanged, and (sid_a, sid_b) are those two.
  Every swap-log row carries its table `index`, below MAX_INDEX (32). Not directly loggable, guaranteed by the code
  and checked through `masked_taken` 0: an agent swap in a hand phase. `masked_taken` counts every agent step outside the agent's flag-on mask
  (`rust_scripted_shop.play_seed`, `RunWrapper.action_masks` -> `shop_swap_rule.agent_mask`), and that mask holds no
  type-15 entry at index >= MAX_INDEX (32) and no type 15-20 entry outside the shop (`shop_swap_rule.eligible`,
  `check_invariant`); a swap outside the shop also raises in `SwapCounter.took`. Invariant failures: `SwapMaskError`
  raises and halts the job, and `rust_shop_panel.py` writes results.json only after every job finished, so a complete
  results.json holds none; the tool checks completeness (V1, structure).
- V3 (AO cells of both arms; kept from shop07): `steps = engine_steps = agent_steps + rule_swaps`; `rule_swaps =
  ao_swaps` = summed firing swaps; firings = firing-log rows; every firing in scope (Antes 3-8); a no-op firing (a
  reason) has 0 swaps and an unchanged board; `changed` agrees with the logged sort_id orders, which are permutations of
  each other; treatment: AO firings = visits with `ao_fired`, AO-changed exits = changing firings. A refused scripted
  swap, a rule swap that ends the episode, or a board not in AO's target order raise in `joker_order_rule.fire`, so a
  complete results.json has none. Treatment A cells: `steps = engine_steps = agent_steps`, `rule_swaps` 0, no firing.
- V4 truncations (a disclosed departure from shop07): an ordinary agent-budget truncation (the ENGINE_CAP = 600 cap
  reached by agent steps: `agent_steps` = 600 and `steps` = 600 + `rule_swaps`; control A rows, which carry no
  `agent_steps`, `steps` = 600) is kept, counted per copy and listed. Any other truncation (a refused, vetoed or unported
  step, or a cap that AO's extension did not restore exactly) and any game with more than 600 agent steps is INVALID.

**exposure (plan 4 E; exit 0 every available copy met, 2 INADEQUATE EXPOSURE on some copy, 1 invalid input).**
**E is read on the treatment's AO-on games** (the primary cell): per available treatment copy, distinct deals of 300
with at least one executed agent swap; >= 30 meets it, else INADEQUATE EXPOSURE for that copy. Beside it (readouts, not
gates): games with a net reordering exit, undos, AO kept vs changed the agent's exit order, and arm A's count (never
used for E).

**verdict (plan 4 P; exit 0 a verdict was given, 1 INVALID RUN or refused input).** Reads the validity and exposure JSON
(they must name the same results files by sha256 and the same stopped copies as --stopped, and validity must have
read deals 100000-100299; a run on other deals, e.g. acceptance deals, is refused) and the recorded rows
`shop08r_sK+shopAO` and `shop08c_sK+shopAO` in per_seed.csv (greedy; exactly the panel deals once each, equal deal for
deal to the AO cells validity read; rows of a stopped copy are refused). A **valid pair** is copy K with both finals
present, V passed for both, and E passed for the treatment. **The authoritative interval uses only the valid pairs:**
per deal the mean of the valid pairs' differences (treatment minus control, blinds beaten), mean +/- 1.96 sd (ddof 1)
/ sqrt(300). An ungated interval over additional (unexposed or otherwise left-out) pairs, such as
`logs/shop01c_primary.py`'s, is printed only as a labelled descriptive line and never reused as the verdict's interval.
Branches, in order: any INVALID cell -> no verdict (INVALID RUN); every present treatment copy fails E -> INADEQUATE
EXPOSURE (statistics descriptive); no valid pair -> NO PRIMARY ESTIMATE; three valid pairs and CI above 0 -> HELPS
(subject to the review before acting on HELPS); CI below 0 over the valid pairs present (1-3) -> HURTS; otherwise NO
MEASURED READING, "(fewer than three pairs)" when there are fewer than three. Failing pairs and stopped copies are named.

**readouts (descriptive, never decide; exit 0, 1 on refused input).** Per copy, with exact paired coverage: the AO-off
contrasts r_on - r_off, c_on - c_off, r_off - c_off and the per-deal interaction (r_on - r_off) - (c_on - c_off);
r_on - s04_on and c_on - s04_on against `shop04c_sK+shopAO` in per_seed.csv; per treatment cell: agent swaps per game by
ante, visits with swaps, cap-hit visits, undos, net reordering exits, acquisition changes, AO kept vs changed the agent's
exit order; wins and truncations per cell.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CONTROL, TREATMENT = "shop08c", "shop08r"
COPIES = (1, 2, 3)
ARMS = ("A", "AO")
AGENTS = tuple(f"{run}_s{k}" for run in (CONTROL, TREATMENT) for k in COPIES)
EXPOSURE_MIN = 30
PANEL_SEEDS = (100_000, 100_300)       # the verdict reads only the 300-deal panel (validity --seeds/--seed-offset as given)
# Pinned to the code by tests/test_shop08_check.py (shop_swap_rule.CAP / GAME_FIELDS / VISIT_FIELDS / SWAP_LEFT /
# SWAP_RIGHT, joker_order_rule.ANTES, evaluate.make_env's max_steps); copied here so the tool imports no SB3.
CAP = 10
MAX_INDEX = 32
ENGINE_CAP = 600
AO_ANTES = range(3, 9)
GAME_FIELDS = ("agent_swaps", "visits_with_swaps", "visits_at_cap", "swap_undos", "swap_over_cap", "net_reorder_exits")
VISIT_FIELDS = ("agent_swaps", "swap_cap_reached", "swap_undos", "exit_seen", "acquisition_changes", "net_reorder",
                "acquired_moved", "ao_fired", "ao_changed_exit")
SWAP_LEFT, SWAP_RIGHT = "SwapJokersLeft", "SwapJokersRight"
DEFAULT_PER_SEED = ROOT / "data" / "jackdaw_0.2.3" / "per_seed.csv"


# ------------------------------------------------------------------------------------------------ inputs
def load_results(paths: list[str]) -> tuple[list[dict], list[dict]]:
    """(every job of every file, [{path, sha256}] of the files)."""
    jobs, files = [], []
    for p in paths:
        raw = Path(p).read_bytes()
        files.append({"path": str(p), "sha256": hashlib.sha256(raw).hexdigest()})
        jobs += json.loads(raw)["results"]
    return jobs, files


def is_treatment(agent: str) -> bool:
    return agent.startswith(TREATMENT + "_")


def structure(jobs: list[dict], stopped: list[str]) -> tuple[dict[tuple[str, str], dict], list[str]]:
    """{(agent, arm): job} when the jobs are exactly one per (existing agent, arm); else ({}, the reasons)."""
    bad = []
    unknown = sorted(set(stopped) - set(AGENTS))
    if unknown:
        bad.append(f"--stopped names unknown copies {unknown}")
    want = {(a, arm) for a in AGENTS if a not in stopped for arm in ARMS}
    got = collections.Counter((j["agent"], j["arm"]) for j in jobs)
    dup = sorted(k for k, n in got.items() if n > 1)
    if dup:
        bad.append(f"duplicate jobs: {dup}")
    of_stopped = sorted(k for k in got if k[0] in stopped)
    if of_stopped:
        bad.append(f"jobs of declared stopped copies: {of_stopped}")
    extra = sorted(k for k in got if k not in want and k[0] not in stopped)
    if extra:
        bad.append(f"unknown agent or arm jobs: {extra}")
    missing = sorted(want - set(got))
    if missing:
        bad.append(f"missing jobs (an existing final not evaluated in every cell): {missing}")
    cells = {(j["agent"], j["arm"]): j for j in jobs}
    if not bad:
        for (agent, arm), j in sorted(cells.items()):
            ident = j.get("identity") or {}
            swaps = bool((ident.get("flags") or {}).get("shop_swaps"))
            if swaps != is_treatment(agent):
                bad.append(f"{agent}/{arm}: identity flag shop_swaps {swaps}, expected {is_treatment(agent)}")
            if ("ao" in ident) != (arm == "AO"):
                bad.append(f"{agent}/{arm}: identity {'lacks' if arm == 'AO' else 'carries'} AO's config")
        for agent in {a for a, _ in cells}:
            shas = {cells[(agent, arm)].get("identity", {}).get("model_sha256") for arm in ARMS}
            if len(shas) != 1:
                bad.append(f"{agent}: the A and AO cells were played by different model files")
    return ({} if bad else cells), bad


def deal_check(job: dict, seeds: range) -> list[str]:
    got = [int(r["seed"]) for r in job["rows"]]
    if len(got) == len(seeds) and sorted(got) == list(seeds) and len(set(got)) == len(got):
        return []
    c = collections.Counter(got)
    dup = sorted(s for s, n in c.items() if n > 1)
    miss = sorted(set(seeds) - set(c))
    out_ = sorted(set(c) - set(seeds))
    return [f"{job['agent']}/{job['arm']}: deals are not exactly {seeds.start}..{seeds.stop - 1} once each "
            f"({len(got)} rows; duplicates {dup[:5]}{'...' if len(dup) > 5 else ''}, missing {len(miss)} "
            f"{miss[:5]}{'...' if len(miss) > 5 else ''}, outside {out_[:5]})"]


def by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    d: dict[int, list[dict]] = collections.defaultdict(list)
    for r in rows:
        d[int(r["seed"])].append(r)
    return d


def ci(x) -> tuple[float, float]:
    x = np.asarray(x, dtype=float)
    return float(x.mean()), (1.96 * float(x.std(ddof=1)) / math.sqrt(len(x)) if len(x) > 1 else 0.0)


def fmt(m: float, h: float) -> str:
    return f"{m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f})"


def write_json(path: str | None, obj: dict) -> None:
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n")


def emit(lines: list[str], out: str | None) -> None:
    text = "\n".join(lines)
    print(text)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text + "\n")


# ------------------------------------------------------------------------------------------------ validity
def _i(x) -> int:
    return int(x or 0)


def cell_validity(job: dict, seeds: range) -> tuple[list[str], list[int]]:
    """(failures, truncated deals) of one cell (plan 4 V1-V4)."""
    agent, arm = job["agent"], job["arm"]
    name, treat, ao = f"{agent}/{arm}", is_treatment(agent), arm == "AO"
    bad = deal_check(job, seeds)
    truncated: list[int] = []
    ends, fir, swl, evs = by_seed(job.get("game_end", [])), by_seed(job.get("ao_log", [])), by_seed(job.get("swap_log", [])), \
        by_seed(job.get("events", []))
    extra_ends = sorted(set(ends) - {int(r["seed"]) for r in job["rows"]})
    if extra_ends:
        bad.append(f"{name}: game_end rows for deals without a game row {extra_ends[:5]}")
    if not treat and job.get("swap_log"):
        bad.append(f"{name}: control cell with {len(job['swap_log'])} swap-log rows")
    if not ao and job.get("ao_log"):
        bad.append(f"{name}: AO-off cell with {len(job['ao_log'])} AO firing rows")
    for r in job["rows"]:
        s = int(r["seed"])
        fail = lambda m, s=s: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        visits = r.get("visits", [])
        # V2 masks
        if r["masked_taken"]:
            fail(f"masked_taken {r['masked_taken']}")
        if r["dead_end"]:
            fail("dead end")
        ev = evs.get(s, [])
        if any(e["action"] == SWAP_RIGHT for e in ev):
            fail("a SwapJokersRight (type 16) event")
        if any(e["action"] in (SWAP_LEFT, SWAP_RIGHT) and e["phase"] != "shop" for e in ev):
            fail("a joker swap event outside phase shop")
        n_left_ev = sum(1 for e in ev if e["action"] == SWAP_LEFT)
        if not treat:
            if n_left_ev:
                fail(f"control agent swaps {n_left_ev} (SwapJokersLeft events)")
            if any(_i(r.get(k)) for k in GAME_FIELDS) or any(set(VISIT_FIELDS) & set(v) for v in visits):
                fail("control row or visits carry shop08 swap fields")
        else:
            miss = [k for k in GAME_FIELDS if k not in r]
            vmiss = sorted({k for v in visits for k in VISIT_FIELDS if k not in v})
            if miss or vmiss:
                fail(f"treatment row lacks {miss} / visits lack {vmiss}")
            else:
                log = swl.get(s, [])
                vs = sum(_i(v["agent_swaps"]) for v in visits)
                if not r["agent_swaps"] == len(log) == vs == n_left_ev:
                    fail(f"agent swaps disagree: row {r['agent_swaps']}, swap log {len(log)}, visits {vs}, events {n_left_ev}")
                per_visit = collections.Counter(int(x["visit"]) for x in log)
                over = [v for v in visits if _i(v["agent_swaps"]) > CAP] + [k for k, n in per_visit.items() if n > CAP]
                if over:
                    fail(f"more than {CAP} agent swaps in a visit ({len(over)})")
                if any(bool(_i(v["swap_cap_reached"])) != (_i(v["agent_swaps"]) == CAP) for v in visits):
                    fail(f"a cap-hit flag disagrees with the visit's swap count (cap {CAP})")
                if r["visits_at_cap"] != sum(_i(v["swap_cap_reached"]) for v in visits):
                    fail("visits_at_cap disagrees with the visits")
                if r["visits_with_swaps"] != sum(1 for v in visits if _i(v["agent_swaps"])):
                    fail("visits_with_swaps disagrees with the visits")
                if not r["swap_undos"] == sum(_i(x["undo"]) for x in log) == sum(_i(v["swap_undos"]) for v in visits):
                    fail("undo counts disagree between row, swap log and visits")
                if r["net_reorder_exits"] != sum(_i(v["net_reorder"]) for v in visits):
                    fail("net_reorder_exits disagrees with the visits")
                bad_index = [x.get("index") for x in log if "index" not in x or not 0 <= int(x["index"]) < MAX_INDEX]
                if bad_index:
                    fail(f"swap-log rows without a table index below {MAX_INDEX}: {bad_index[:5]}")
                for x in log:
                    before, after, j = str(x["board_before"]).split(), str(x["board_after"]).split(), int(x["entity"])
                    ok = 1 <= j < len(before) and len(after) == len(before) and after[j - 1] == before[j] \
                        and after[j] == before[j - 1] and after[:j - 1] == before[:j - 1] and after[j + 1:] == before[j + 1:] \
                        and {int(before[j - 1]), int(before[j])} == {int(x["sid_a"]), int(x["sid_b"])}
                    if not ok:
                        fail(f"swap-log row is not Left({j}) of its board: {x}")
        # V3 step accounting
        has = "engine_steps" in r
        if ao or treat:
            if not has or "agent_steps" not in r or "rule_swaps" not in r:
                fail("row lacks engine_steps / agent_steps / rule_swaps")
                has = False
        if has:
            if not r["steps"] == r["engine_steps"] == r["agent_steps"] + r["rule_swaps"]:
                fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} rule swaps {r['rule_swaps']}")
            if not ao and r["rule_swaps"]:
                fail(f"rule swaps {r['rule_swaps']} in an AO-off cell")
        if ao:
            fs = fir.get(s, [])
            if r.get("ao_swaps") != r.get("rule_swaps") or r.get("rule_swaps") != sum(_i(f["swaps"]) for f in fs):
                fail(f"rule swaps {r.get('rule_swaps')}, ao_swaps {r.get('ao_swaps')}, firing swaps {sum(_i(f['swaps']) for f in fs)}")
            if r.get("ao_firings") != len(fs):
                fail(f"ao_firings {r.get('ao_firings')} != firing-log rows {len(fs)}")
            if r.get("ao_changing_firings") != sum(_i(f["changed"]) for f in fs):
                fail("ao_changing_firings disagrees with the firing log")
            for f in fs:
                sb, sa = str(f["sids_before"]).split(), str(f["sids_after"]).split()
                if int(f["ante"]) not in AO_ANTES:
                    fail(f"firing out of scope (ante {f['ante']})")
                if sorted(sb) != sorted(sa):
                    fail(f"firing board is not a permutation of its board before: {f}")
                if bool(_i(f["changed"])) != (sb != sa):
                    fail(f"firing `changed` disagrees with its sort_ids: {f}")
                if (f["reason"] or not _i(f["swaps"])) and (_i(f["swaps"]) or sb != sa):
                    fail(f"a no-op firing with swaps or a changed board: {f}")
            if treat and visits and "ao_fired" in visits[0]:
                if sum(_i(v["ao_fired"]) for v in visits) != len(fs):
                    fail("visits with ao_fired disagree with the firing log")
                if sum(_i(v["ao_changed_exit"]) for v in visits) != sum(_i(f["changed"]) for f in fs):
                    fail("visits with ao_changed_exit disagree with the firing log")
        elif treat and any(_i(v.get("ao_fired")) for v in visits):
            fail("an AO firing on a visit of an AO-off cell")
        # V1 game_end, V4 truncations
        e = ends.get(s, [])
        if len(e) != 1:
            fail(f"{len(e)} game_end rows")
            continue
        g = e[0]
        if int(g["steps"]) != r["steps"]:
            fail(f"game_end steps {g['steps']} != row steps {r['steps']}")
        if g["outcome"] not in ("won", "lost", "truncated"):
            fail(f"game_end outcome {g['outcome']}")
        agent_steps = r["agent_steps"] if "agent_steps" in r else r["steps"]
        if agent_steps > ENGINE_CAP:
            fail(f"{agent_steps} agent steps, more than the {ENGINE_CAP}-step cap (cap accounting)")
        if g["outcome"] == "truncated":
            budget = agent_steps == ENGINE_CAP and r["steps"] == ENGINE_CAP + r.get("rule_swaps", 0)
            if budget:
                truncated.append(s)
            else:
                fail(f"truncated but not at the agent budget (agent steps {agent_steps}, steps {r['steps']}, rule swaps "
                     f"{r.get('rule_swaps', 0)}): a refused, vetoed or unported step, or wrong cap accounting")
        elif (bool(r["won"]) != (g["outcome"] == "won")):
            fail(f"won {r['won']} but game_end outcome {g['outcome']}")
    return bad, truncated


def cmd_validity(a) -> int:
    jobs, files = load_results(a.results)
    stopped = sorted(a.stopped)
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    cells, bad = structure(jobs, stopped)
    out = {"tool": "shop08_check validity", "results": files, "stopped": stopped, "seeds": [seeds.start, seeds.stop],
           "structure_failures": bad, "cells": {}, "blinds": {}, "status": "INVALID RUN"}
    lines = []
    if not bad:
        for (agent, arm), job in sorted(cells.items()):
            b, trunc = cell_validity(job, seeds)
            key = f"{agent}/{arm}"
            out["cells"][key] = {"agent": agent, "arm": arm, "valid": not b, "failures": b, "truncated": trunc,
                                 "games": len(job["rows"])}
            out["blinds"][key] = {str(int(r["seed"])): int(r["blinds"]) for r in job["rows"]}
            lines.append(f"{key}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(job['rows'])}, "
                         f"masked_taken {sum(r['masked_taken'] for r in job['rows'])}, dead ends "
                         f"{sum(r['dead_end'] for r in job['rows'])}, agent swaps "
                         f"{sum(r.get('agent_swaps', 0) for r in job['rows'])}, truncated {len(trunc)} {trunc}")
            bad += b
        out["truncated_per_copy"] = {agent: sum(len(out["cells"][f"{agent}/{arm}"]["truncated"]) for arm in ARMS)
                                     for agent in AGENTS if agent not in stopped}
        lines.append("V4 truncations kept (agent budget), per copy, both cells: "
                     + ", ".join(f"{k} {v}" for k, v in out["truncated_per_copy"].items()))
    out["status"] = "PASS" if not bad else "INVALID RUN"
    write_json(a.json_out, out)
    lines += [f"stopped copies: {stopped or 'none'}"] + [f"FAIL {b}" for b in bad[:60]]
    if len(bad) > 60:
        lines.append(f"... {len(bad) - 60} more failures (all in --json-out)")
    lines.append(f"validity: {'PASS' if not bad else 'FAIL (INVALID RUN: stop, keep every file, no verdict)'}")
    emit(lines, None)
    return 0 if not bad else 1


# ------------------------------------------------------------------------------------------------ exposure
def swap_cell_readout(job: dict) -> dict:
    rows = job["rows"]
    visits = [v for r in rows for v in r.get("visits", [])]
    exits = [v for v in visits if _i(v.get("exit_seen"))]
    fired = [v for v in exits if _i(v.get("ao_fired"))]
    swapped = [v for v in fired if _i(v.get("agent_swaps"))]
    reord = [v for v in fired if _i(v.get("net_reorder"))]
    return {"games": len(rows), "exposed_games": len({int(r["seed"]) for r in rows if r.get("agent_swaps", 0) >= 1}),
            "agent_swaps": sum(r.get("agent_swaps", 0) for r in rows),
            "games_net_reorder_exit": sum(1 for r in rows if r.get("net_reorder_exits", 0) > 0),
            "net_reorder_exits": sum(r.get("net_reorder_exits", 0) for r in rows),
            "undos": sum(r.get("swap_undos", 0) for r in rows),
            "games_with_undo": sum(1 for r in rows if r.get("swap_undos", 0) > 0),
            "visits": len(visits), "visits_with_swaps": sum(1 for v in visits if _i(v.get("agent_swaps"))),
            "visits_at_cap": sum(_i(v.get("swap_cap_reached")) for v in visits),
            "exits_seen": len(exits), "acquisition_changes": sum(_i(v.get("acquisition_changes")) for v in exits),
            "acquired_moved": sum(_i(v.get("acquired_moved")) for v in exits),
            "ao_exits": len(fired), "ao_kept_exit": sum(1 for v in fired if not _i(v.get("ao_changed_exit"))),
            "ao_changed_exit": sum(1 for v in fired if _i(v.get("ao_changed_exit"))),
            "ao_exits_after_swaps_kept": sum(1 for v in swapped if not _i(v.get("ao_changed_exit"))),
            "ao_exits_after_swaps_changed": sum(1 for v in swapped if _i(v.get("ao_changed_exit"))),
            "ao_net_reorder_exits_kept": sum(1 for v in reord if not _i(v.get("ao_changed_exit"))),
            "ao_net_reorder_exits_changed": sum(1 for v in reord if _i(v.get("ao_changed_exit")))}


def cmd_exposure(a) -> int:
    jobs, files = load_results(a.results)
    stopped = sorted(a.stopped)
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    cells, bad = structure(jobs, stopped)
    if not bad:
        bad += [b for (agent, arm), j in cells.items() if is_treatment(agent) and arm == "AO" for b in deal_check(j, seeds)]
    out = {"tool": "shop08_check exposure", "results": files, "stopped": stopped, "min": EXPOSURE_MIN,
           "structure_failures": bad, "copies": {}, "status": "INVALID RUN"}
    lines = []
    if not bad:
        for k in COPIES:
            agent = f"{TREATMENT}_s{k}"
            if agent in stopped:
                lines.append(f"{agent}: declared stopped; no final, no exposure")
                continue
            ro, ra = swap_cell_readout(cells[(agent, "AO")]), swap_cell_readout(cells[(agent, "A")])
            met = ro["exposed_games"] >= EXPOSURE_MIN
            out["copies"][agent] = {"exposed_games": ro["exposed_games"], "met": met, "ao_cell": ro,
                                    "a_cell_exposed_games_not_used": ra["exposed_games"]}
            lines.append(f"{agent}: AO-on games with >= 1 agent swap {ro['exposed_games']} of {ro['games']} "
                         f"({'MET' if met else 'INADEQUATE EXPOSURE: the pre-agreed minimum exposure was not met'}, "
                         f"min {EXPOSURE_MIN}); games with a net reordering exit {ro['games_net_reorder_exit']}, undos "
                         f"{ro['undos']}, AO exits kept {ro['ao_kept_exit']} / changed {ro['ao_changed_exit']} the "
                         f"agent's exit order (after agent swaps: kept {ro['ao_exits_after_swaps_kept']} / changed "
                         f"{ro['ao_exits_after_swaps_changed']}); arm A games with a swap {ra['exposed_games']} (not used)")
        out["status"] = "OK"
    write_json(a.json_out, out)
    if bad:
        emit([f"FAIL {b}" for b in bad] + ["exposure: FAIL (incomplete or mixed results; INVALID RUN)"], None)
        return 1
    ok = all(c["met"] for c in out["copies"].values())
    lines.append(f"exposure: {'MET on every available copy' if ok else 'INADEQUATE EXPOSURE on ' + ', '.join(x for x, c in out['copies'].items() if not c['met'])}")
    emit(lines, None)
    return 0 if ok else 2


# ------------------------------------------------------------------------------------------------ verdict
def read_per_seed(path: Path) -> tuple[dict[str, dict[int, float]], collections.Counter]:
    r: dict[str, dict[int, float]] = collections.defaultdict(dict)
    dup: collections.Counter = collections.Counter()
    for row in csv.DictReader(open(path)):
        if row["mode"] == "greedy":
            s = int(row["seed"])
            if s in r[row["agent"]]:
                dup[row["agent"]] += 1
            r[row["agent"]][s] = float(row["blinds"])
    return r, dup


def panel_rows(r, dup, name: str, panel: list[int]) -> list[str]:
    if name not in r:
        return [f"{name}: no greedy rows in per_seed.csv"]
    if dup[name]:
        return [f"{name}: {dup[name]} duplicate deal rows (duplicates refused)"]
    if sorted(r[name]) != panel:
        return [f"{name}: rows are not exactly deals {panel[0]}..{panel[-1]} ({len(r[name])} rows)"]
    return []


def cmd_verdict(a) -> int:
    V, E = json.load(open(a.validity)), json.load(open(a.exposure))
    stopped = sorted(a.stopped)
    lines: list[str] = ["shop08 primary: shop08r_sK+shopAO minus shop08c_sK+shopAO, blinds beaten, paired per panel deal"]
    refuse: list[str] = []
    if V.get("tool") != "shop08_check validity" or E.get("tool") != "shop08_check exposure":
        refuse.append("--validity / --exposure are not shop08_check validity / exposure JSON")
    sha = lambda d: sorted(f["sha256"] for f in d.get("results", []))  # noqa: E731
    if sha(V) != sha(E):
        refuse.append("validity and exposure were computed on different results files")
    if V.get("stopped") != stopped or E.get("stopped") != stopped:
        refuse.append(f"stopped copies disagree: --stopped {stopped}, validity {V.get('stopped')}, exposure {E.get('stopped')}")
    if tuple(V.get("seeds", ())) != PANEL_SEEDS:
        refuse.append(f"validity was not run on the panel (deals {V.get('seeds')}, expected {PANEL_SEEDS[0]}.."
                      f"{PANEL_SEEDS[1] - 1}); a verdict is read only on the 300-deal panel")
    if refuse:
        emit(lines + [f"REFUSED {x}" for x in refuse] + ["no verdict (inputs do not belong together)"], a.out)
        return 1
    if V["status"] != "PASS":
        emit(lines + [f"INVALID {x}" for x in V.get("structure_failures", [])]
             + [f"INVALID cell {k}: {len(c['failures'])} failures" for k, c in sorted(V["cells"].items()) if not c["valid"]]
             + ["VERDICT: none. INVALID RUN (an evaluated cell failed V): stop, keep every file; a rerun needs an "
                "amendment, a Sol review and a new cache identity"], a.out)
        return 1
    if E["status"] != "OK":
        emit(lines + ["REFUSED exposure JSON is not OK (incomplete or mixed results)", "no verdict"], a.out)
        return 1
    panel = list(range(*PANEL_SEEDS))
    r, dup = read_per_seed(Path(a.per_seed))
    for agent in AGENTS:
        name = f"{agent}+shopAO"
        if agent in stopped:
            if name in r:
                refuse.append(f"{name}: rows recorded for a declared stopped copy")
            continue
        b = panel_rows(r, dup, name, panel)
        if not b:
            cell = V["blinds"].get(f"{agent}/AO", {})
            off = [s for s in panel if cell.get(str(s)) is None or float(cell[str(s)]) != r[name][s]]
            if off:
                b.append(f"{name}: per_seed.csv differs from the validated AO cell on {len(off)} deals (first {off[0]})")
        refuse += b
    if refuse:
        emit(lines + [f"REFUSED {x}" for x in refuse] + ["no verdict (recorded rows do not match the validated cells)"], a.out)
        return 1
    present, valid, left_out = [], [], []
    for k in COPIES:
        t, c = f"{TREATMENT}_s{k}", f"{CONTROL}_s{k}"
        gone = [x for x in (t, c) if x in stopped]
        if gone:
            lines.append(f"copy {k}: {' and '.join(gone)} declared stopped (no final); pair left out")
            if t not in stopped:
                exp = E["copies"][t]
                lines.append(f"   {t} exposure {exp['exposed_games']} ({'met' if exp['met'] else 'INADEQUATE EXPOSURE'}), "
                             f"no control final to pair with")
            continue
        present.append(k)
        exp = E["copies"][t]
        if exp["met"]:
            valid.append(k)
        else:
            left_out.append(k)
    diffs = {k: np.array([r[f"{TREATMENT}_s{k}+shopAO"][s] - r[f"{CONTROL}_s{k}+shopAO"][s] for s in panel]) for k in present}
    for k in present:
        t, c = f"{TREATMENT}_s{k}+shopAO", f"{CONTROL}_s{k}+shopAO"
        d = diffs[k]
        m, h = ci(d)
        tag = "valid pair" if k in valid else (f"LEFT OUT: INADEQUATE EXPOSURE ({E['copies'][f'{TREATMENT}_s{k}']['exposed_games']}"
                                               f" < {EXPOSURE_MIN} AO-on games with an agent swap); not in the interval")
        lines.append(f"copy {k} ({tag}): {np.mean([r[t][s] for s in panel]):.2f} vs {np.mean([r[c][s] for s in panel]):.2f}; "
                     f"d {fmt(m, h)}; better {int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())}")
    trunc = {k: v for k, v in V.get("truncated_per_copy", {}).items() if v}
    present_t = [k for k in COPIES if f"{TREATMENT}_s{k}" not in stopped]
    all_fail_e = bool(present_t) and not any(E["copies"][f"{TREATMENT}_s{k}"]["met"] for k in present_t)
    if all_fail_e:
        if present:
            m, h = ci(np.mean([diffs[k] for k in present], 0))
            lines.append(f"descriptive only (no copy met E), copies-mean over {len(present)} pairs: {fmt(m, h)}")
        verdict = "INADEQUATE EXPOSURE (every present treatment copy failed E; statistics descriptive)"
    elif not valid:
        verdict = "NO PRIMARY ESTIMATE (no valid pair)"
    else:
        m, h = ci(np.mean([diffs[k] for k in valid], 0))
        lines.append(f"AUTHORITATIVE interval over the valid pairs only ({', '.join(f's{k}' for k in valid)}), copies-mean "
                     f"over {len(valid)} pairs: {fmt(m, h)}")
        if set(present) != set(valid):
            mu, hu = ci(np.mean([diffs[k] for k in present], 0))
            lines.append(f"ungated, descriptive only (includes left-out pairs; never the verdict's interval), copies-mean "
                         f"over {len(present)} pairs: {fmt(mu, hu)}")
        if len(valid) == 3 and m - h > 0:
            verdict = ("HELPS (subject to the review before acting on HELPS, plan 4 P: truncated games, cap-hit visits, "
                       "undos, joker sales next to swaps, dead ends; a gain through an engine loophole does not count)")
        elif m + h < 0:
            verdict = "HURTS"
        else:
            verdict = "NO MEASURED READING" + ("" if len(valid) == 3 else " (fewer than three pairs)")
    named = [f"stopped: {', '.join(stopped)}"] if stopped else []
    named += [f"left out (inadequate exposure): {', '.join(f'copy {k}' for k in left_out)}"] if left_out else []
    lines += named + [f"V4 truncations kept (review): {trunc or 'none'}", f"VERDICT (shop08r vs shop08c, AO on): {verdict}"]
    emit(lines, a.out)
    return 0


# ------------------------------------------------------------------------------------------------ readouts
def cmd_readouts(a) -> int:
    jobs, _ = load_results(a.results)
    stopped = sorted(a.stopped)
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    cells, bad = structure(jobs, stopped)
    if not bad:
        bad += [b for j in cells.values() for b in deal_check(j, seeds)]
    if bad:
        emit([f"FAIL {b}" for b in bad] + ["readouts: refused (exact paired coverage required)"], a.out)
        return 1
    panel = list(seeds)
    bl = {key: {int(x["seed"]): x["blinds"] for x in j["rows"]} for key, j in cells.items()}
    r, dup = read_per_seed(Path(a.per_seed)) if Path(a.per_seed).exists() else ({}, collections.Counter())
    lines = ["shop08 secondary readouts (descriptive, never decide)"]
    contrasts = collections.defaultdict(list)

    def vec(key):
        return np.array([bl[key][s] for s in panel], dtype=float)

    for k in COPIES:
        t, c = f"{TREATMENT}_s{k}", f"{CONTROL}_s{k}"
        lines.append(f"copy {k}:")
        if t in stopped or c in stopped:
            lines.append(f"   stopped: {[x for x in (t, c) if x in stopped]}; AO-off contrasts not available")
        else:
            ron, roff, con, coff = vec((t, "AO")), vec((t, "A")), vec((c, "AO")), vec((c, "A"))
            for label, d in (("r_on - c_on (ungated)", ron - con), ("r_on - r_off", ron - roff), ("c_on - c_off", con - coff),
                             ("r_off - c_off (full trained-recipe difference without AO)", roff - coff),
                             ("interaction (r_on - r_off) - (c_on - c_off)", (ron - roff) - (con - coff))):
                contrasts[label].append(d)
                lines.append(f"   {label}: {fmt(*ci(d))}")
        base = f"shop04c_s{k}+shopAO"
        pb = panel_rows(r, dup, base, panel) if r else [f"{a.per_seed} not found"]
        for run, label in ((t, "r_on - s04_on"), (c, "c_on - s04_on")):
            if run in stopped:
                continue
            if pb:
                lines.append(f"   {label}: not available ({pb[0]})")
                continue
            d = vec((run, "AO")) - np.array([r[base][s] for s in panel])
            contrasts[label].append(d)
            lines.append(f"   {label}: {fmt(*ci(d))}")
    for label, ds in contrasts.items():
        lines.append(f"copies-mean {label} over {len(ds)} copies: {fmt(*ci(np.mean(ds, 0)))}")
    for (agent, arm), job in sorted(cells.items()):
        wins = sorted(int(x["seed"]) for x in job["rows"] if x["won"])
        trunc = sorted(int(g["seed"]) for g in job.get("game_end", []) if g["outcome"] == "truncated")
        lines.append(f"{agent}/{arm}: mean blinds {np.mean([x['blinds'] for x in job['rows']]):.3f}; wins {len(wins)} {wins}; "
                     f"truncated {len(trunc)} {trunc}")
        if not is_treatment(agent):
            continue
        ro = swap_cell_readout(job)
        lines.append("   " + ", ".join(f"{x} {v}" for x, v in ro.items()))
        reached = collections.Counter(a_ for x in job["rows"] for a_ in range(1, int(x["ante"]) + 1))
        per_ante = collections.Counter(int(x["ante"]) for x in job.get("swap_log", []))
        lines.append("   agent swaps per game reaching the ante: " + "; ".join(
            f"ante {an} {per_ante[an] / reached[an]:.2f} ({per_ante[an]}/{reached[an]})" for an in sorted(reached) if an <= 8))
    emit(lines, a.out)
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(s, results=True):
        if results:
            s.add_argument("--results", nargs="+", required=True, help="results.json of rust_shop_panel.py --out DIR")
            s.add_argument("--seeds", type=int, default=300)
            s.add_argument("--seed-offset", type=int, default=100_000)
        s.add_argument("--stopped", nargs="*", default=[], help="declared stopped (or unrun) copies, e.g. shop08r_s2")

    v = sub.add_parser("validity")
    common(v)
    v.add_argument("--json-out", default=None)
    e = sub.add_parser("exposure")
    common(e)
    e.add_argument("--json-out", default=None)
    d = sub.add_parser("verdict")
    common(d, results=False)
    d.add_argument("--validity", required=True)
    d.add_argument("--exposure", required=True)
    d.add_argument("--per-seed", default=str(DEFAULT_PER_SEED))
    d.add_argument("--out", default=None)
    r = sub.add_parser("readouts")
    common(r)
    r.add_argument("--per-seed", default=str(DEFAULT_PER_SEED))
    r.add_argument("--out", default=None)
    a = p.parse_args()
    raise SystemExit({"validity": cmd_validity, "exposure": cmd_exposure, "verdict": cmd_verdict,
                      "readouts": cmd_readouts}[a.cmd](a))


if __name__ == "__main__":
    main()
