"""Round 24 facts pass 2 (notes/decisions/rust_port/round24/facts2_plan.md section 2): replay shop21 Stage B copy 1
(shop13c_s1+ov2, arm LH2RAOa4) on spent deals 952000-952449 and capture every rule-R shop exit's snapshot.

Usage:
    python scripts/round24_replay.py --out OUT [--first 952000 --last 952449] [--workers 8] [--chunks 16]
    python scripts/round24_replay.py --out OUT --verify          # sidecars vs the replay's rao_log, missing deals

Nothing about play changes: the hook deep-copies the snapshot R reads (`rs3.snapshot_of(rw.cache).d`, memoized) before
R runs, and asserts the isolation state, the inner step cap and count, the scripted flag and the action mask unchanged
around the copy. Each game's captures go to `OUT/exits/<deal>.json.gz` (written then renamed) when the game returns.
A game served from the panel's checkpoint on resume plays nothing and writes no sidecar; `--verify` lists those deals.
Hard allowlist: deals 952000-952449, agent shop13c_s1+ov2, arm LH2RAOa4 (shop21 Stage B; `SHOP21_PRODUCTION=B` alone
would open 952450-952999, which are unseen).
"""
from __future__ import annotations

import argparse
import copy
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

ALLOW = (952000, 952449)
AGENT, ARM = "shop13c_s1+ov2", "LH2RAOa4"
EXITS_ENV = "R24_EXITS_DIR"
_buf: list[dict] = []
_installed = False


def check_deal(seed: int) -> None:
    if not ALLOW[0] <= int(seed) <= ALLOW[1]:
        raise SystemExit(f"round24 replay: deal {seed} outside the allowlist {ALLOW[0]}-{ALLOW[1]}")


def _state(rw) -> tuple:
    import rust_scripted_shop as rss
    inner = rw.env._inner                                                  # noqa: SLF001
    mask = np.asarray(rw.env.action_masks(), dtype=bool)
    return (rss.isolation_state(rw), inner._max_steps, inner._step_count, rw.scripted,  # noqa: SLF001
            mask.tobytes(), len(rw.action_table))


def install() -> None:
    """Patch replacement_rule.fire and rust_scripted_shop.play_seed in this process (idempotent)."""
    global _installed
    if _installed:
        return
    import owner_habits_rule as ohr
    import public_view as pv
    import replacement_rule as rao
    import rust_scripted_shop as rss
    import rust_shop_state as rs3
    orig_fire, orig_play = rao.fire, rss.play_seed

    def fire(env, rw, seed, step, visit, *a, **k):
        s0 = _state(rw)
        snap = copy.deepcopy(rs3.snapshot_of(rw.cache).d)
        bd = ohr.blinds_done(env)
        table, base = rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)   # as rao.fire reads them
        n = len(snap["areas"]["jokers"])
        sellable = [i for i in range(n) if (e := rao._entry(table, rao.SELL_JOKER, i)) is not None and base[e]]  # noqa: SLF001
        game = rw.cache.game
        hidden, stone = bool(pv.gate_j(game)), bool(pv.owns_stone(game, list(game.hand)))
        assert _state(rw) == s0, f"round24 capture changed the live state (seed {seed}, step {step})"
        rec = orig_fire(env, rw, seed, step, visit, *a, **k)
        ch = rec.choice or {}
        _buf.append({"deal": int(seed), "step": int(step), "visit": int(visit), "blinds_done": int(bd),
                     "sellable": sellable, "hidden": hidden, "owns_stone": stone,
                     "r_outcome": rec.outcome, "r_row": {k2: v for k2, v in rec.row.items() if k2 != "seconds"},
                     "r_choice": {k2: ch.get(k2) for k2 in ("i", "slot", "sell_sid", "buy_sid", "sell_key", "buy_key", "a")}
                     if ch else None, "snapshot": snap})
        return rec

    def play_seed(env, model, ctrl, seed, *a, **k):
        check_deal(seed)
        _buf.clear()
        row = orig_play(env, model, ctrl, seed, *a, **k)
        out = Path(os.environ[EXITS_ENV])
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / f".{seed}.json.gz.tmp"
        with gzip.open(tmp, "wt") as f:
            json.dump({"deal": int(seed), "exits": list(_buf)}, f)
        os.replace(tmp, out / f"{seed}.json.gz")
        _buf.clear()
        return row

    rao.fire, rss.play_seed = fire, play_seed
    _installed = True


def run_job_captured(args: tuple) -> dict:
    """The panel's worker entry with the hook installed in this worker."""
    install()
    import rust_shop_panel as rsp
    return rsp.run_job(*args)


def verify(out: Path) -> int:
    """Every replayed deal has a sidecar whose rows match the replay's rao_log rows (step, visit, outcome)."""
    from raw_files import read_bytes
    res = json.loads(read_bytes(str(out / "results.json")))
    rows = [r for x in res["results"] for r in x["rao_log"]]
    deals = sorted({int(r["seed"]) for x in res["results"] for r in x["rows"]})
    bad = 0
    for s in deals:
        p = out / "exits" / f"{s}.json.gz"
        want = [(int(r["step"]), int(r["visit"]), r["outcome"]) for r in rows if int(r["seed"]) == s]
        if not p.exists():
            print(f"missing sidecar {s} ({len(want)} firings)")
            bad += 1
            continue
        got = [(e["step"], e["visit"], e["r_outcome"]) for e in json.load(gzip.open(p, "rt"))["exits"]]
        if got != want:
            print(f"sidecar {s}: {len(got)} rows vs rao_log {len(want)}; first difference "
                  f"{next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))}")
            bad += 1
    print(f"verify: {len(deals)} deals, {bad} bad")
    return bad


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True)
    p.add_argument("--first", type=int, default=ALLOW[0])
    p.add_argument("--last", type=int, default=ALLOW[1])
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--chunks", type=int, default=16)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    out = Path(a.out).resolve()
    if a.verify:
        raise SystemExit(1 if verify(out) else 0)
    for s in (a.first, a.last):
        check_deal(s)
    if a.last < a.first:
        raise SystemExit("--last < --first")
    os.environ[EXITS_ENV] = str(out / "exits")
    import rust_shop_panel as rsp
    rsp._run_job_ckpt = run_job_captured                                   # noqa: SLF001 (the pool's worker entry)
    sys.argv = [sys.argv[0], "--agents", AGENT, "--arms", ARM, "--seeds", str(a.last - a.first + 1),
                "--seed-offset", str(a.first), "--workers", str(a.workers), "--chunks", str(a.chunks),
                "--out", str(out), "--shop21-production", "B"]
    rsp.main()


if __name__ == "__main__":
    main()
