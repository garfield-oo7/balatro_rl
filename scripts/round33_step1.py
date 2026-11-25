"""Round 33 Step 1: the engine-free pure functions (notes/decisions/rust_port/round33/build_design.md "Pure functions";
the frozen pre-registration round33/step1_prereg.md v3 wins where they differ).

No game is played here and no engine module is imported at module level. The only engine-touching import is
`shop26_stage_c` inside `validity`, which needs the installed jackdaw package but no model.

Usage:
    python scripts/round33_step1.py allocation [--out TSV]
    python scripts/round33_step1.py archive-check [--archive DIR]
    python scripts/round33_step1.py i0-games [--archive DIR] [--out TSV]
    python scripts/round33_step1.py compare NEW_CKPT_DIR --arm plain|R|RR [--archive DIR]
    python scripts/round33_step1.py i3 A_CKPT_DIR B1_CKPT_DIR
    python scripts/round33_step1.py gates A_CKPT_DIR B1_CKPT_DIR [--archive DIR] [--b1-admitted]
"""
from __future__ import annotations

import hashlib

# ------------------------------------------------------------------------------------------------ allocation
#: prereg 3(a), facts 7: Sol's allocation of the spent block 939000-939999 for run (a)
ALLOC_KEY = "round33-r-shadow-v1:{deal}"
ALLOC_BLOCK = range(939000, 940000)
N_FIT, N_PROBE = 200, 100
ALLOC_SHA256 = "2470e6fe4ddd0a4cf9fdbdb670fb0138e7bb330a12a85e72dfd03169df59e809"


def allocation() -> list[tuple[int, int, str]]:
    """(rank, deal, split) for ranks 0-299: the block sorted by ascending sha256 of ALLOC_KEY; 0-199 fit, 200-299
    probe."""
    order = sorted(ALLOC_BLOCK, key=lambda d: hashlib.sha256(ALLOC_KEY.format(deal=d).encode()).hexdigest())
    return [(i, d, "fit" if i < N_FIT else "probe") for i, d in enumerate(order[:N_FIT + N_PROBE])]


def allocation_text(rows: list[tuple[int, int, str]]) -> str:
    return "rank\tdeal\tsplit\n" + "".join(f"{i}\t{d}\t{s}\n" for i, d, s in rows)


def checked_allocation() -> dict[int, str]:
    """deal -> split, refusing to run if the list does not hash to the frozen ALLOC_SHA256."""
    rows = allocation()
    got = hashlib.sha256(allocation_text(rows).encode()).hexdigest()
    if got != ALLOC_SHA256:
        raise SystemExit(f"allocation sha256 {got} != frozen {ALLOC_SHA256}")
    return {d: s for _, d, s in rows}


def fit_deals() -> list[int]:
    """The 200 fit deals in rank order."""
    split = checked_allocation()
    return [d for d, s in split.items() if s == "fit"]
