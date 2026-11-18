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
ARM = "LH2RAOa4"
AGENT = os.environ.get("R24_AGENT", "shop13c_s1+ov2")       # set by --copy before any worker starts (spawn-safe)
EXITS_ENV = "R24_EXITS_DIR"
CORE = ("seed", "blinds", "ante", "won", "steps", "agent_steps", "engine_steps", "rao_firings", "rao_swaps")
MODEL_SHAS = {1: "164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
              2: "e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
              3: "68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce"}
WHEEL_SHAS = {"linux": "07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8",    # official manylinux
              "darwin": "cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1"}   # official macOS arm64


def copy_of(agent: str) -> int:
    return int(agent.split("+")[0].rsplit("_s", 1)[1])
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
            mask.tobytes(), repr(list(rw.action_table)))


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
        post = None
        if rec.outcome == "swap":                     # the real post-R shop state (random trade effects as played)
            s1 = _state(rw)
            post = copy.deepcopy(rs3.snapshot_of(rw.cache).d)
            assert _state(rw) == s1, f"round24 capture (post) changed the live state (seed {seed}, step {step})"
        ch = rec.choice or {}
        _buf.append({"deal": int(seed), "step": int(step), "visit": int(visit), "blinds_done": int(bd),
                     "sellable": sellable, "hidden": hidden, "owns_stone": stone,
                     "r_outcome": rec.outcome, "r_row": {k2: v for k2, v in rec.row.items() if k2 != "seconds"},
                     "r_choice": {k2: ch.get(k2) for k2 in ("i", "slot", "sell_sid", "buy_sid", "sell_key", "buy_key", "a")}
                     if ch else None, "snapshot": snap, "post_snapshot": post})
        return rec

    def play_seed(env, model, ctrl, seed, *a, **k):
        check_deal(seed)
        _buf.clear()
        row = orig_play(env, model, ctrl, seed, *a, **k)
        out = Path(os.environ[EXITS_ENV])
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / f".{seed}.json.gz.tmp"
        core = {kk: row.get(kk) for kk in CORE}
        with gzip.open(tmp, "wt") as f:
            json.dump({"deal": int(seed), "agent": AGENT, "arm": ARM, "row_core": core, "exits": list(_buf)}, f)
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


def _nt(r: dict) -> dict:
    return {k: v for k, v in r.items() if "second" not in k}


def verify(out: Path, first: int, last: int) -> int:
    """The replay covers deals first..last exactly once for AGENT / ARM, and each deal's sidecar belongs to that
    replay: same deal, agent and arm, the core row fields equal the replay's row, and the captured R rows equal the
    replay's rao_log rows of that deal in order (every non-timing field)."""
    from raw_files import read_bytes
    p = out / "results.json"
    res = json.loads(read_bytes(str(p if p.exists() else out / "results.json.gz")))
    bad = 0
    jobs = [(x["agent"], x["arm"]) for x in res["results"]]
    if not jobs or any((a_, m) != (AGENT, ARM) for a_, m in jobs):
        print(f"jobs {sorted(set(jobs))} are not {AGENT} {ARM}")
        bad += 1
    rows = [r for x in res["results"] for r in x["rows"]]
    seeds = sorted(int(r["seed"]) for r in rows)
    if seeds != list(range(first, last + 1)):
        print(f"replay rows cover {len(seeds)} deals, not {first}-{last} once each")
        bad += 1
    rao_rows = [r for x in res["results"] for r in x["rao_log"]]
    by_row = {int(r["seed"]): r for r in rows}
    for s in range(first, last + 1):
        p = out / "exits" / f"{s}.json.gz"
        want = [_nt(r) for r in rao_rows if int(r["seed"]) == s]
        if not p.exists():
            print(f"missing sidecar {s} ({len(want)} firings)")
            bad += 1
            continue
        sc = json.load(gzip.open(p, "rt"))
        got = [_nt(e["r_row"]) for e in sc["exits"]]
        core = {k: by_row.get(s, {}).get(k) for k in CORE}
        why = []
        if sc.get("deal") != s or sc.get("agent") != AGENT or sc.get("arm") != ARM:
            why.append("deal/agent/arm")
        if sc.get("row_core") != core:
            why.append(f"row core {sc.get('row_core')} != {core}")
        if [json.dumps(x, sort_keys=True, default=str) for x in got] != [json.dumps(x, sort_keys=True, default=str) for x in want]:
            why.append(f"R rows differ ({len(got)} vs {len(want)})")
        if any(e["snapshot"] is None or (e["r_outcome"] == "swap") != (e.get("post_snapshot") is not None) for e in sc["exits"]):
            why.append("snapshot schema")
        if why:
            print(f"sidecar {s}: " + "; ".join(why)[:300])
            bad += 1
    print(f"verify: deals {first}-{last}, {bad} bad")
    return bad


def check_pins(model_path: str) -> None:
    import hashlib
    from balatro_wrappers import engine_provenance
    root = Path(__file__).resolve().parents[1]
    got = hashlib.sha256((root / model_path).read_bytes()).hexdigest()
    want = MODEL_SHAS[copy_of(AGENT)]
    if got != want:
        raise SystemExit(f"model {model_path} sha256 {got} != {want}")
    if not (root / Path(model_path).parent / "manifest.json").exists():
        raise SystemExit("the model's training manifest.json is missing")
    prov = engine_provenance()
    if prov.get("wheel_sha256") != WHEEL_SHAS.get(sys.platform) or not prov.get("official"):
        raise SystemExit(f"engine {prov} is not the pinned official Linux wheel")
    print(f"pins ok: {AGENT} model {want[:12]}, engine {prov}", flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True)
    p.add_argument("--first", type=int, default=ALLOW[0])
    p.add_argument("--last", type=int, default=ALLOW[1])
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--chunks", type=int, default=16)
    p.add_argument("--copy", type=int, choices=(1, 2, 3), default=1, help="shop13c copy (agent shop13c_sK+ov2)")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--resume", action="store_true", help="continue an interrupted replay in the same --out; games served "
                   "from the checkpoint write no sidecar and must be replayed into a new --out (verify lists them)")
    a = p.parse_args()
    global AGENT
    AGENT = os.environ["R24_AGENT"] = f"shop13c_s{a.copy}+ov2"            # inherited by spawned workers
    out = Path(a.out).resolve()
    if a.verify:
        raise SystemExit(1 if verify(out, a.first, a.last) else 0)
    for s in (a.first, a.last):
        check_deal(s)
    if a.last < a.first:
        raise SystemExit("--last < --first")
    if not a.resume and ((out / "results.json").exists() or (out / "exits").exists() or (out / "ckpt").exists()):
        raise SystemExit(f"{out} already holds a replay; use a new --out, or --resume on purpose")
    os.environ[EXITS_ENV] = str(out / "exits")
    import rust_shop_panel as rsp
    check_pins(rsp.agent_row(AGENT)[0])
    rsp._run_job_ckpt = run_job_captured                                   # noqa: SLF001 (the pool's worker entry)
    sys.argv = [sys.argv[0], "--agents", AGENT, "--arms", ARM, "--seeds", str(a.last - a.first + 1),
                "--seed-offset", str(a.first), "--workers", str(a.workers), "--chunks", str(a.chunks),
                "--out", str(out), "--shop21-production", "B"]
    rsp.main()


if __name__ == "__main__":
    main()
