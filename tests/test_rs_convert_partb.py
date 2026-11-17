"""Stage 2 step 1, Part B (plan:413-415; Stage 2 decision Q9): 20 boards built independently, GameBuilder on Rust and
injection on 42404f6 (notes/decisions/rust_port/stage2/build/partb_py.py), compared field by field after the 42404f6
board goes through the Stage 2 converter. Specs: tests/parity/partb_specs.py (random jokers, full-deck readers,
restriction and debuff bosses, Matador). Cards are matched by sort_id rank (test_rs_convert.tdiff)."""
from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import test_rs_convert as T  # noqa: E402
import canon  # noqa: E402

# tests/parity holds 42404f6-only modules (convert, exporter): load the pure-data spec file alone, never the folder.
_spec = importlib.util.spec_from_file_location("partb_specs", Path(__file__).resolve().parent / "parity" / "partb_specs.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
SPECS = _mod.SPECS

PY = os.path.join(T.DATA, "partb", "partb_py.jsonl.gz")
pytestmark = pytest.mark.skipif(not os.path.exists(PY), reason=f"{PY} missing: run stage2/build/partb_py.py (py-42404f6)")
# The only fields allowed to differ, each a convention the converter keeps on purpose (stage0/field_audit.md):
ALLOWED = {
    r"\$\.areas\.(deck|hand)\[\*\]\.costs\.(cost|sell_cost|extra_cost)": "A6: playing-card costs, $1/$1 plus the "
    "edition's extra cost on Rust (card.rs:848-874), $0/$0 on 42404f6; no reader for a playing card",
    r"\$\.(game\.orbital_choices(\..*)?|rng\.streams\.orbital)": "A4: Orbital hands rolled at blind-select build on "
    "Rust (G40), at tag use on 42404f6",
}


def rust_board(spec):
    from jackdaw.core import GameBuilder
    b = GameBuilder("b_red", 1, str(spec["seed"])).boss(spec["boss"]).select_blind()
    for key, ed in spec["jokers"]:
        b.joker(key, edition=ed)
    for front, enh, seal, ed in spec["cards"]:
        b.card(front, enhancement=enh, seal=seal, edition=ed)
    return canon.to_json_compatible(b.money(spec["money"]).build().to_dict())


@pytest.fixture(scope="module")
def py_boards():
    return {r["id"]: r for r in S.lines(PY)}


@pytest.mark.parametrize("spec", SPECS, ids=[s["id"] for s in SPECS])
def test_matched_board(spec, py_boards):
    """Converted 42404f6 board == GameBuilder board, every field, outside ALLOWED; the board is what the spec says."""
    py = py_boards[spec["id"]]["snap"]
    rs = rust_board(spec)
    assert rs["phase"] == py["phase"] == "selecting_hand" and rs["blind"]["key"] == py["blind"]["key"] == spec["boss"]
    assert [j["center"] for j in py["areas"]["jokers"]] == [k for k, _ in spec["jokers"]]
    assert len(py["areas"]["hand"]) == len(rs["areas"]["hand"]) >= 8 + len(spec["cards"]) - 1
    bad = {k: v[:2] for k, v in T.tdiff(rs, py).items() if not any(re.fullmatch(p, k) for p in ALLOWED)}
    assert bad == {}, bad


def test_control_a_different_board_differs(py_boards):
    """Control: board B02 on 42404f6 against B01 on Rust differs outside ALLOWED (the comparison can fail)."""
    bad = [k for k in T.tdiff(rust_board(SPECS[0]), py_boards["B02"]["snap"])
           if not any(re.fullmatch(p, k) for p in ALLOWED)]
    assert len(bad) > 5, bad
