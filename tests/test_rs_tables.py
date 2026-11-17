"""Stage 1 gate A, tables (plan section 4; plan draft T1-T8, M4), jackdaw 0.2.3 vs 42404f6 on transferred states.

Each case file holds 42404f6 states (converted by the Stage 2 converter tests/parity/convert.py with the run history;
Stage 2 step 10, test_rs_support's docstring) and 42404f6's table under the four
configs (budget 218/200 x 500/640 slots) with `default_rng(K)`. Per state and config CompatGymEnv's table must equal
42404f6's entry for entry (type, entity, card target, order), with the numpy generator state after the call and the
MaskablePPO mask (T1-T5: forced selection, oversized hands, tables past MAX_ACTIONS are in the case families), or,
where the state holds an Aura, differ only by the expansion (T6: with edit (c) off the table and generator are
42404f6's; with it on, either 42404f6's table with each Aura entry expanded, or a full-width subsample of the expanded
table). Round eval (T7) is equal under edit (e); the control shows the raw Rust mask offers sells there. T8:
`consumable_target_info` equals 42404f6's `get_consumable_target_info`. M4: types 21/22 are never in a table.
Data: JRU_CASES (colon-separated globs) and JRU_TAPES, defaults in test_rs_support. A summary per file is written to
JRU_OUT (default /tmp/jru/stage1_build)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402

FILES = S.case_files()
OUT = os.environ.get("JRU_OUT", "/tmp/jru/stage1_build")


def _run(path: str, limit: int | None = None):
    import balatro_wrappers as bw
    env = bw.make_base_env()
    results, load_fail = [], []
    for i, c in enumerate(S.lines(path)):
        if limit is not None and i >= limit:
            break
        if c["phase"] == "game_over":
            continue
        assert c["seed"] not in S.PANEL and c["seed"] not in S.PILOT
        try:
            g = S.game_from_snap(S.case_snap(c))
        except Exception as e:  # noqa: BLE001
            load_fail.append([c["id"], f"{type(e).__name__}: {str(e)[:120]}"])
            continue
        results.append((c, S.compare_case(env, c, c["cfg"], g)))
    bw.make_base_env()  # restore the process-wide defaults (218, 500)
    return results, load_fail


def _check(summary: dict, load_fail: list) -> None:
    assert not load_fail, load_fail[:5]
    assert summary["builds"].get("differ", 0) == 0, summary["examples"]
    assert not summary["mask_part_fail"], summary["mask_part_fail"]
    assert summary["cti"].get("differ", 0) == 0
    assert summary["types_21_22"] == 0


@pytest.mark.parametrize("path", FILES or [pytest.param(None, marks=pytest.mark.skip(reason=f"no case files: {S.GEN_HINT}"))],
                         ids=[Path(f).name for f in FILES] or ["none"])
def test_tables_equal_or_aura_only(path):
    results, load_fail = _run(path)
    summary = S.summarise(results)
    summary["load_fail"] = load_fail
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"tables_{Path(path).name.split('.')[0]}.json"), "w") as f:
        json.dump(summary, f, indent=1)
    _check(summary, load_fail)
    # T6: every state holding an Aura that differs is classified as the expansion (the classes come from compare_case)
    # T7: round-eval tables are in `equal`; edit (e) is what makes them equal where the raw mask offers sells
    re = {k: v for k, v in summary["by_phase_variant"].items() if k.startswith("round_eval|")}
    assert all(set(v) == {"equal"} for v in re.values()), re


def test_round_eval_control_raw_mask_offers_sells():
    """T7 control: without edit (e) the 0.2.3 mask offers SellJoker / SellConsumable at round eval (G203, never
    admitted), so (e) is doing work. The stickers_held family has jokers at round eval."""
    path = next((f for f in FILES if "s0gap" in f or "p1_" in f), None)
    if path is None:
        pytest.skip(f"no case files: {S.GEN_HINT}")
    import balatro_wrappers as bw
    env = bw.make_base_env()
    n = 0
    for c in S.lines(path):
        if c["phase"] != "round_eval":
            continue
        g = S.game_from_snap(S.case_snap(c))
        r = S.compare_case(env, c, {"b218_a500": c["cfg"]["b218_a500"]}, g)
        n += r["raw_round_eval_sell"]
        if n:
            assert r["cfg"]["b218_a500"] == "equal"
            py = c["cfg"]["b218_a500"]["table"]
            assert not any(e[0] in (9, 10) for e in py)
            break
    bw.make_base_env()
    assert n, "no round-eval state where the raw 0.2.3 mask offers a sell"


def test_fixture_tables():
    """The hand-built fixtures (Bell 8/10/12 with the real boss, Ante 8 win/loss, Sixth Sense, refusal) through the
    same comparison."""
    import balatro_wrappers as bw
    env = bw.make_base_env()
    results = []
    for fid, c in S.fixtures().items():
        if "table" not in c or not isinstance(c["table"], dict):
            continue
        g = S.game_from_snap(c["snap"])
        results.append((c, S.compare_case(env, c, c["table"], g)))
    bw.make_base_env()
    summary = S.summarise(results)
    with open(os.path.join(OUT, "tables_fixtures.json"), "w") as f:
        json.dump(summary, f, indent=1)
    assert summary["cases"] >= 14
    _check(summary, [])
