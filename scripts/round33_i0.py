"""Round 33 Step 1 I0 identity batch (round33/step1_prereg.md section 4 I0 and "What a failure does", sections 7 and 9;
round33/build_design.md "I0 runner").

One command on the run host:

    python scripts/round33_i0.py --out OUT --workers W [--archive C2O_DIR] [--trace-workers N]

1. **Games.** The frozen I0 list (`round33_step1.i0_from_archive`, refused unless it hashes to `I0_SHA256`): 24 base
   games on the slot-1 copies, then the extension order, 60 games in all.
2. **Trace pass** (unpriced) and **rosters.** Games through `rust_shop_panel.run_job` with `play_seed` given
   `trace=[]` and `reset_hash=[]`, into OUT/trace/<arm>/<batch>/, R's and RR's rule steps marked (`RuleMarks`). For
   RAO1C and RR78AO1C, R's `execute` is wrapped: at the sale it keeps the snapshot and `rebuild_state`; at the buy it
   keeps the live post-sale observation digest, policy mask (`env.action_masks()`) and ordered table. Each arm's
   roster is a prefix of the list: SHAO1C the base games; RAO1C and RR78AO1C the base games plus the extension their
   coverage needs (step 5); AO1C the longer of those two.
3. **Priced pass.** Per arm (AO1C, SHAO1C, RAO1C, RR78AO1C), its whole roster through the real driver, kind I0
   (`round33_run` manifest and run) at W <= games workers into OUT/<arm>/, in at least W chunks (a `--chunk-games`
   that gives fewer is refused before any game). Price over every game of the roster: the driver's mean end-to-end
   worker-s per game; bytes per game: (checkpoint + results.json bytes) / games; the driver's final-write seconds.
4. **Checks** (prereg section 4 I0):
   (i)   every AO1C game played (either pass) equals its C2-O record, whole game (`round33_step1.compare`);
   (ii)  SHAO1C against AO1C per game: equal reset hash and equal (step, action, hash) trace; the shadow's isolation
         and mask assertions run inside the game and stop the batch when they fire;
   (iii) RAO1C and RR78AO1C against AO1C per game: equal reset hash, and equal trace before the first rule step. The
         first rule step comes from the live play: the first trace entry R's or RR's scripted block appended
         (`RuleMarks`). The game's first scripted log row (`round33_step1.first_scripted_row`: R's first swap, RR's
         first reroll or swap) must be that entry's (step, action, hash), its action and hash being the row's
         (sale_action, sale_hash) or (action, hash_after). A game with neither a mark nor such a row compares its whole
         trace; one with only one of them fails;
   (iv)  each executed R trade in RAO1C and RR78AO1C (RR's swaps go through R's `execute`, at k=0 or after
         rerolls): the captured trades are exactly the logged swaps, and `shop26_stage_b.sale_reaches_buy` holds on
         each captured sale and buy;
   passes_agree  every arm, every game of its roster: the priced and the traced line equal apart from timing (trades
         and rerolls included, games with no trade too);
   info  RAO1C games with no trade and RR78AO1C games with no scripted action equal C2-O whole (not gating).
5. **Coverage.** RAO1C needs 2 executed R trades, RR78AO1C 2 RR rerolls, over the arm's games. Short: the next games
   of the I0 list (`--ext-step` at a time) up to 60; AO1C plays the same games, and both arms price them (step 3).
6. **Report.** OUT/i0_report.json (written atomically) and OUT/i0_summary.txt (Interface v2 D: `tree_clean`,
   `optimize`; per arm `roster_sha256`, `priced_games`, `finish_seconds`, `coverage_pass`, `checks`, `error`, and
   `trace_sha256`, the sha256 of every trace-pass record file the checks read, by path relative to OUT). Each
   run arm's `pass` is its launch decision (prereg "What a failure does"): an identity-check failure in AO1C
   (shared), SHAO1C or RAO1C blocks every run; one in RR78AO1C, or a coverage miss after 60 games, blocks that arm
   only. An exception in RR78AO1C's own work (its trace pass and extension, its priced pass, its checks) becomes its
   `error` and blocks (b2) only; one anywhere else, AO1C's games for RR78AO1C's extension included, stops the batch
   with no report (OUT/i0_failed.json). The engine and dependency agreement covers every line played, RR78AO1C's
   too, and stops the batch. A tracked file changed at the start or end of the batch, or a git head or code pins
   that differ between the two, sets `tree_clean` false and blocks every run. Top-level
   `pass`: nothing blocks every run. Exit 0: (a), (b1) and (b2) all launch; 2: (a) launches and (b1) or (b2) does
   not, each of (b1) and (b2) launching by its own arm's `pass` (a (b2)-only failure exits 2 with RAO1C passing, so
   (a) and (b1) launch); 1: nothing launches. Python run with -O is refused.
7. **Recheck** (`recheck`, r4 fix). Admission recomputes the checks from OUT's records alone (the certified priced
   outputs, the trace files as `trace_sha256` binds them, the inventory-checked C2-O archive, the committed list) with
   the batch's own `arm_checks`, and admits a run only when each check it needs is recomputed as passing and equal to
   the report's. No game is played.

Development off the frozen block: `--dev-list FILE` (an `i0_text` table) whose deals are all in 974000-974999 or
989000-989099; the I0 admission's list rule is then widened to those deals in this process only, and the report's
tool is "round33 i0 dev". A 939xxx deal is never played in dev mode.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_run as r33   # noqa: E402
import round33_step1 as s1  # noqa: E402

TOOL, DEV_TOOL = "round33 i0", "round33 i0 dev"
ARMS = ("AO1C", "SHAO1C", "RAO1C", "RR78AO1C")
RULE_KIND = {"RAO1C": "R", "RR78AO1C": "RR"}
B2_ARM = "RR78AO1C"                   # its own exception fails (b2) only; any other arm's stops the batch
COVERAGE_MIN = 2
DEV_BLOCKS = (range(974000, 975000), range(989000, 989100))
TRACE_CHUNK = 4                       # trace-pass games per job, so a small pool stays busy
EXT_STEP = 12                         # extension games per round (4 per slot-1 copy in the interleaved order)
FIRST_FAILURES = 10
#: the report's top-level and per-arm keys (the launch admission reads them; coordinator, Sol r1 finding 6)
REPORT_KEYS = ("tool", "git_head", "code_pins", "host", "machine", "workers", "engine", "deps", "tree_clean",
               "optimize", "i0_list_sha256", "arms", "pass")
ARM_KEYS = ("pass", "error", "checks", "games", "priced_games", "roster_sha256", "price_worker_s", "bytes_per_game",
            "finish_seconds", "coverage", "coverage_pass", "results_sha256", "done_sha256", "price", "trace_sha256")
#: the C2-O roots `recheck` reads by default, the first that exists: the Linux copy, then the Mac's own archive (the
#: bytes are checked against the Stage C inventory either way)
ARCHIVES = (s1.ARCHIVE, Path.home() / "personal_projects/balatro_rl/archive/shop26c/out/c2o")


# ------------------------------------------------------------------------------------------------ the game list
def parse_i0_text(text: str) -> list[tuple[int, str, int, str]]:
    lines = text.splitlines()
    if not lines or lines[0] != "order\tagent\tdeal\tpart":
        raise SystemExit("round33 i0: the list needs the header 'order\\tagent\\tdeal\\tpart'")
    rows = []
    for n, line in enumerate(lines[1:], 2):
        f = line.split("\t")
        if len(f) != 4 or f[3] not in ("base", "ext") or not f[0].isdigit() or not f[2].isdigit():
            raise SystemExit(f"round33 i0: list line {n} is not 'order agent deal base|ext'")
        rows.append((int(f[0]), f[1], int(f[2]), f[3]))
    if [r[0] for r in rows] != list(range(len(rows))) or len({(a, d) for _, a, d, _ in rows}) != len(rows):
        raise SystemExit("round33 i0: the list's order is not 0..n-1 or a game is listed twice")
    parts = [p for *_, p in rows]
    if "base" not in parts or parts != sorted(parts):          # "base" < "ext": every base game first
        raise SystemExit("round33 i0: the list needs base games, all before the extension")
    return rows


def frozen_rows(archive: Path) -> list[tuple[int, str, int, str]]:
    """The I0 list from the C2-O archive, refused unless it hashes to the pinned I0_SHA256."""
    rows = s1.i0_from_archive(archive)
    got = hashlib.sha256(s1.i0_text(rows).encode()).hexdigest()
    if got != s1.I0_SHA256:
        raise SystemExit(f"round33 i0: the I0 list hashes to {got}, not the pinned {s1.I0_SHA256}")
    return rows


def dev_rows(path: Path) -> list[tuple[int, str, int, str]]:
    """A development list: refused unless every deal is in a development block (never 939xxx)."""
    rows = parse_i0_text(Path(path).read_text())
    if bad := [d for _, _, d, _ in rows if not any(d in b for b in DEV_BLOCKS)]:
        raise SystemExit(f"round33 i0: --dev-list plays 974000-974999 or 989000-989099 only; it lists {bad[:5]}")
    if bad := [a for _, a, _, _ in rows if a not in r33.MODEL_PINS]:
        raise SystemExit(f"round33 i0: --dev-list agents must be pinned P copies; {bad[:3]}")
    return rows


def lists_of(rows: list[tuple[int, str, int, str]]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for _, a, d, _ in rows:
        out.setdefault(a, []).append(d)
    return out


class DevAdmission:
    """Dev mode only: the I0 list rule admits development-block deals, in this process (the priced pass's admission and
    run). Every other admission rule stays."""

    def __enter__(self):
        self.orig = r33.check_lists

        def check(kind, agents, lists):
            flat = [d for v in (lists.values() if isinstance(lists, dict) else []) for d in v]
            if kind == "I0" and flat and all(type(d) is int and any(d in b for b in DEV_BLOCKS) for d in flat):
                if sorted(lists) != sorted(agents) or any(len(set(v)) != len(v) or not v for v in lists.values()):
                    raise SystemExit("round33 i0 dev: the deal lists are not the agents' or repeat a deal")
                return
            self.orig(kind, agents, lists)
        r33.check_lists = check
        return self

    def __exit__(self, *exc):
        r33.check_lists = self.orig


# ------------------------------------------------------------------------------------------------ priced pass
def auto_chunk_games(lists: dict[str, list[int]], workers: int) -> int:
    """Chunk size that gives at least `workers` driver chunks, so W workers run at once (the price is per worker at
    the launch count): each copy split into ceil(W / copies) chunks."""
    per = -(-workers // len(lists))
    return max(1, min(len(v) for v in lists.values()) // per)


def check_chunks(lists: dict[str, list[int]], workers: int, chunk_games: int) -> None:
    """Refuses W > games and a chunk size that gives the driver fewer than W chunks (round33_run.chunks: ceil(len /
    chunk_games) per copy), so the priced pass runs W workers at once (Sol r2 finding 7, r3 finding 4)."""
    games, n = sum(len(v) for v in lists.values()), sum(-(-len(v) // chunk_games) for v in lists.values())
    if workers > games or n < workers:
        raise SystemExit(f"round33 i0: W={workers} for {games} games in {n} driver chunks (--chunk-games "
                         f"{chunk_games}); the price is measured at W only with W <= games and chunks >= W")


def priced_pass(out: Path, arm: str, lists: dict[str, list[int]], workers: int, chunk_games: int,
                time_cap: int, disk_cap: int) -> dict:
    """One arm's whole roster through the real driver (kind I0): manifest, admission, run. Returns its price fields,
    measured from the certified output by `round33_run.i0_measure` (the same function admission re-derives them with:
    games, worker_s_per_game, bytes_per_game, finish_seconds, results_sha256, done_sha256), and done.json's chunks
    and wall time."""
    doc = r33.build_manifest("I0", arm, workers, time_cap, disk_cap, lists, chunk_games)
    games = sum(len(v) for v in lists.values())
    if len(r33.chunks(doc)) < workers:
        raise SystemExit(f"round33 i0: {arm}: the driver builds {len(r33.chunks(doc))} chunks for {games} games at "
                         f"W={workers}")
    r33.write_manifest(out, doc)
    done = r33.run(out)
    m = r33.i0_measure(out)
    if m["games"] != games:
        raise SystemExit(f"round33 i0: {out} measured {m['games']} games, {games} listed (new --out)")
    game_s = sum(float(g.get("seconds", 0.0)) for _, _, g in s1.iter_run(Path(out) / "ckpt"))
    return {**{k: m[k] for k in ("games", "worker_s_per_game", "bytes_per_game", "finish_seconds", "results_sha256",
                                "done_sha256")},
            "games_per_s": round(workers / m["worker_s_per_game"], 4), "in_game_s_per_game": round(game_s / games, 3),
            "workers": workers, "chunk_games": chunk_games, "chunks": done["chunks"], "wall_seconds": done["wall_seconds"]}


# ------------------------------------------------------------------------------------------------ trace pass (workers)
class _StepSpy:
    """The env `execute` steps, recording the observation each step returns (execute discards it)."""

    def __init__(self, env):
        self._env, self.last_obs = env, None

    def step(self, a):
        out = self._env.step(a)
        self.last_obs = out[0]
        return out

    def __getattr__(self, k):
        return getattr(self._env, k)


class RuleMarks:
    """The trace indices R's and RR's scripted blocks append in the live play (Interface v2 H): `fire` and `fire_rr`
    are watched for the firings they return, and `scripted_trace` marks the entries it appends when they are one of
    those firings' own `trace` list (identity, so AO's, OH's, K's and every other block's entries never mark)."""

    def __init__(self, rao, rss):
        self.rao, self.rss, self.fired, self.idx = rao, rss, [], []
        self.orig = {"fire": rao.fire, "fire_rr": rao.fire_rr, "scripted_trace": rss.scripted_trace}

    def _watch(self, name):
        def fire(*a, **kw):
            f = self.orig[name](*a, **kw)
            self.fired.append(f)
            return f
        return fire

    def _scripted_trace(self, trace, entries, end):
        n0 = len(trace)
        self.orig["scripted_trace"](trace, entries, end)
        if any(entries is f.trace for f in self.fired):
            self.idx += range(n0, len(trace))

    def new_game(self) -> None:
        self.fired.clear()
        self.idx.clear()

    def __enter__(self):
        self.rao.fire, self.rao.fire_rr = self._watch("fire"), self._watch("fire_rr")
        self.rss.scripted_trace = self._scripted_trace
        return self

    def __exit__(self, *exc):
        self.rao.fire, self.rao.fire_rr = self.orig["fire"], self.orig["fire_rr"]
        self.rss.scripted_trace = self.orig["scripted_trace"]


def trace_job(args: tuple) -> int:
    """One trace-pass job in a worker: rust_shop_panel.run_job with play_seed given trace and reset_hash lists, R's and
    RR's live rule steps marked (RuleMarks) and, with `capture`, R's execute wrapped; one record per game appended to
    `side`. Patches are undone on return."""
    import numpy as np

    import replacement_rule as rao
    import rust_scripted_shop as rss
    import shop26_stage_b as s26
    from rust_shop_panel import run_job
    job, ckpt, tag, side, capture = args
    orig_play, orig_exec = rss.play_seed, rao.execute
    trades: list[dict] = []
    n = [0]
    marks = RuleMarks(rao, rss)

    def play(*a, trace=None, reset_hash=None, **kw):
        tr = [] if trace is None else trace
        rh = [] if reset_hash is None else reset_hash
        trades.clear()
        marks.new_game()
        row = orig_play(*a, trace=tr, reset_hash=rh, **kw)
        rec = {"agent": job[0], "arm": job[1], "deal": int(a[3]), "reset_hash": rh[0],
               "trace": [[s, None if x is None else int(x), h] for s, x, h in tr], "trades": list(trades),
               "rule_idx": list(marks.idx)}
        with open(side, "a") as f:
            f.write(json.dumps(rec) + "\n")
        n[0] += 1
        return row

    def execute(env, rw, rec, seed, step, on_step=None):
        spy, cap = _StepSpy(env), {}

        def hook(snap, fa):
            iso = rss.isolation_state(rw)
            if "sale" not in cap:
                cap["sale"] = {"d": json.loads(json.dumps(snap.d)), "rebuild": s26.rebuild_state(rw)}
            else:
                cap["buy"] = {"rebuild": s26.rebuild_state(rw), "obs_sha": s26.obs_sha(spy.last_obs),
                              "mask_true": np.flatnonzero(np.asarray(env.action_masks(), dtype=bool)).tolist(),
                              "table": s26.table_rows(rw.action_table)}
            assert rss.isolation_state(rw) == iso, f"I0 capture changed the game (seed {seed}, step {step})"
            if on_step is not None:
                on_step(snap, fa)
        orig_exec(spy, rw, rec, seed, step, hook)
        cap["sale"]["row"] = int(rec.row["sale_action"])
        cap.update(step=int(step), sell_sid=int(rec.choice["sell_sid"]), buy_sid=int(rec.choice["buy_sid"]))
        trades.append(cap)

    rss.play_seed = play
    if capture:
        rao.execute = execute
    try:
        with marks:
            run_job(job, ckpt, tag, False)
    finally:
        rss.play_seed, rao.execute = orig_play, orig_exec
    return n[0]


def trace_pass(folder: Path, arm: str, lists: dict[str, list[int]], workers: int) -> None:
    """One batch of trace-pass games into a fresh `folder` (ckpt/ and traces/); `folder/done.json` marks it whole. A
    finished batch is kept as it is; a started, unfinished one is refused (its traces cannot be resumed)."""
    from concurrent.futures import ProcessPoolExecutor
    from dataclasses import asdict

    import rust_scripted_shop as rss
    from machine import cap_torch_threads
    from rust_shop_panel import chunk_jobs
    folder = Path(folder)
    done = folder / "done.json"
    if done.exists():
        if json.loads(done.read_text())["lists"] != lists:
            raise SystemExit(f"round33 i0: {folder} holds other games; use a new --out")
        return
    if folder.exists():
        raise SystemExit(f"round33 i0: {folder} is an unfinished trace batch; use a new --out")
    (folder / "traces").mkdir(parents=True)
    th = asdict(rss.THRESHOLDS)
    args = []
    for a, deals in lists.items():
        for job, tag in chunk_jobs([(a, arm, len(deals), tuple(deals), th)], -(-len(deals) // TRACE_CHUNK)):
            args.append((job, str(folder / "ckpt"), tag, str(folder / "traces" / f"{a}_{arm}{tag}.jsonl"),
                         arm in RULE_KIND))
    with ProcessPoolExecutor(min(workers, len(args)), initializer=cap_torch_threads, initargs=(1,)) as pool:
        played = sum(pool.map(trace_job, args))
    want = sum(len(v) for v in lists.values())
    if played != want:
        raise SystemExit(f"round33 i0: {folder}: {played} games traced, {want} listed")
    done.write_text(json.dumps({"arm": arm, "lists": lists, "games": want}) + "\n")


# ------------------------------------------------------------------------------------------------ loading
Key = tuple[str, int]


def load_lines(ckpt: Path) -> dict[Key, dict]:
    """(agent, deal) -> game line of a checkpoint folder (`round33_step1.iter_run`: agent by model sha, no repeats)."""
    return {(a, d): g for a, d, g in s1.iter_run(ckpt)}


def parse_traces(path: Path, lines) -> dict[Key, dict]:
    out: dict[Key, dict] = {}
    for line in lines:
        if not line.strip():
            continue
        r = json.loads(line)
        k = (r["agent"], int(r["deal"]))
        if k in out:
            raise ValueError(f"{path}: {k} traced twice")
        out[k] = r
    return out


def load_traces(folder: Path) -> dict[Key, dict]:
    out: dict[Key, dict] = {}
    for p in sorted((Path(folder) / "traces").glob("*.jsonl")):
        merge(out, parse_traces(p, s1.open_lines(p)), f"{p}")
    return out


def record_files(folder: Path) -> list[Path]:
    """The trace-pass record files under `folder`: its game lines (ckpt/) and trace records (traces/)."""
    return sorted(p for p in Path(folder).rglob("*") if p.name.endswith((".jsonl", ".jsonl.gz")))


def trace_records(out: Path, arm: str, listed: dict[str, str] | None) -> tuple[dict[Key, dict], dict[Key, dict]]:
    """(game lines, trace records) of `arm`'s trace pass in the I0 folder `out`, as the report's `trace_sha256`
    (`listed`) binds them: the record files under OUT/trace/<arm> are exactly the listed ones, each hashes to its
    entry, and its games are parsed from the bytes that were hashed. SystemExit naming the file otherwise."""
    out = Path(out)
    if not isinstance(listed, dict) or not listed:
        raise SystemExit(f"round33 i0: {arm} has no trace_sha256; no trace-pass record is bound to the report")
    on_disk = {str(p.relative_to(out)) for p in record_files(out / "trace" / arm)}
    if on_disk != set(listed):
        raise SystemExit(f"round33 i0: {out / 'trace' / arm}: files not in trace_sha256 {sorted(on_disk - set(listed))}, "
                         f"listed but absent {sorted(set(listed) - on_disk)}")
    lines: dict[Key, dict] = {}
    traces: dict[Key, dict] = {}
    for rel, sha in sorted(listed.items()):
        p = out / rel
        raw = p.read_bytes()
        if (got := hashlib.sha256(raw).hexdigest()) != sha:
            raise SystemExit(f"round33 i0: {p}: sha256 {got} is not the report's trace_sha256 {sha}")
        text = (gzip.decompress(raw) if p.name.endswith(".gz") else raw).decode().split("\n")
        try:
            if p.parent.name == "ckpt":
                merge(lines, {(a, d): g for a, d, g in s1._games([(p, text)])}, f"{arm} trace lines")
            elif p.parent.name == "traces":
                merge(traces, parse_traces(p, text), f"{arm} traces")
            else:
                raise ValueError("not a ckpt/ or traces/ record file")
        except (ValueError, KeyError) as e:
            raise SystemExit(f"round33 i0: {p}: {type(e).__name__}: {e}")
    return lines, traces


def merge(into: dict, more: dict, what: str) -> None:
    if dup := set(into) & set(more):
        raise ValueError(f"{what}: {sorted(dup)[:3]} played twice")
    into.update(more)


# ------------------------------------------------------------------------------------------------ checks (pure)
def result(games: int, failures: list[str], **extra) -> dict:
    return {"pass": not failures, "games": games, "n_fail": len(failures), "failures": failures[:FIRST_FAILURES],
            **extra}


def present(keys: list[Key], *maps: tuple[str, dict]) -> list[str]:
    """Every expected game once in each map (a missing game is a failure, never a skip)."""
    return [f"{k}: no {name}" for name, m in maps for k in keys if k not in m]


def check_i(keys: list[Key], lines: list[tuple[str, dict[Key, dict]]], arch: dict[Key, dict]) -> dict:
    """(i): each pass has the AO1C roster and every line equals its whole C2-O record."""
    roster = set(keys)
    fails, n = present(keys, *lines), 0
    for name, m in lines:
        for k, g in sorted(m.items()):
            n += 1
            if k not in roster:
                fails.append(f"{name} {k}: outside the AO1C roster")
            elif k not in arch:
                fails.append(f"{name} {k}: no archive record")
            elif diff := s1.compare(g, arch[k]):
                fails.append(f"{name} {k}: {diff[:3]}")
    return result(n, fails)


def trace_diff(a: list, b: list) -> str:
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if list(x) != list(y)), min(len(a), len(b)))
    return f"{len(a)} vs {len(b)} entries, first difference at entry {i}"


def check_ii(keys: list[Key], sh: dict[Key, dict], ao: dict[Key, dict], sh_lines: dict[Key, dict]) -> dict:
    """(ii): SHAO1C against AO1C: equal reset hash and equal whole trace. The shadow must have been called (a game set
    with no shadow call tests nothing)."""
    fails = present(keys, ("SHAO1C trace", sh), ("AO1C trace", ao), ("SHAO1C line", sh_lines))
    for k in keys:
        if k in sh and k in ao:
            if sh[k]["reset_hash"] != ao[k]["reset_hash"]:
                fails.append(f"{k}: reset hash differs")
            if sh[k]["trace"] != ao[k]["trace"]:
                fails.append(f"{k}: trace {trace_diff(sh[k]['trace'], ao[k]['trace'])}")
    calls = sum(int(sh_lines[k]["row"].get("r33_calls", 0)) for k in keys if k in sh_lines)
    swaps = sum(int(sh_lines[k]["row"].get("r33_swaps", 0)) for k in keys if k in sh_lines)
    if calls == 0:
        fails.append("no shadow call in any game: (ii) tested nothing")
    return result(len(keys), fails, r33_calls=calls, r33_swaps=swaps)


def first_rule_action(row: dict) -> tuple[int, str]:
    """(action, state hash after) of the first step of a first scripted log row: R's sale, RR's reroll or sale."""
    if row.get("kind") == "reroll":
        return int(row["action"]), str(row["hash_after"])
    return int(row["sale_action"]), str(row["sale_hash"])


def rule_cut(game: dict, rec: dict, kind: str) -> int | None:
    """The first rule step's index in the trace-pass record `rec`: its first live mark (`rule_idx`, RuleMarks); None
    when the live play made no rule step. Raises ValueError unless the game's first scripted log row (bound to its
    events by `round33_step1.first_scripted_row`) is that entry's (step, action, hash), or, with no mark, there is no
    such row."""
    row, marks = s1.first_scripted_row(game, kind), rec["rule_idx"]
    if row is None and not marks:
        return None
    if row is None or not marks:
        raise ValueError(f"the log has {'a' if row else 'no'} first scripted row, the live play marked {len(marks)} "
                         f"rule steps")
    k, want = marks[0], [int(row["step"]), *first_rule_action(row)]
    if list(rec["trace"][k]) != want:
        raise ValueError(f"the first live rule step, trace entry {k} {rec['trace'][k]}, is not the first scripted log "
                         f"row's {want}")
    return k


def check_iii(arm: str, keys: list[Key], rt: dict[Key, dict], ao: dict[Key, dict], lines: dict[Key, dict]) -> dict:
    """(iii): the rule arm's trace equals AO1C's before its first rule step (whole, when no rule step), reset hash
    equal."""
    kind = RULE_KIND[arm]
    fails = present(keys, (f"{arm} trace", rt), ("AO1C trace", ao), (f"{arm} line", lines))
    cut_games = 0
    for k in keys:
        if not (k in rt and k in ao and k in lines):
            continue
        if rt[k]["reset_hash"] != ao[k]["reset_hash"]:
            fails.append(f"{k}: reset hash differs")
        try:
            c = rule_cut(lines[k], rt[k], kind)
        except ValueError as e:
            fails.append(f"{k}: {e}")
            continue
        a, b = (rt[k]["trace"], ao[k]["trace"]) if c is None else (rt[k]["trace"][:c], ao[k]["trace"][:c])
        cut_games += c is not None
        if a != b:
            fails.append(f"{k}: trace before the first rule step (cut {c}) {trace_diff(a, b)}")
    return result(len(keys), fails, games_with_rule_step=cut_games, rule="first live rule mark")


def untimed(v):
    """A game line without its timing: every `seconds` and `*_seconds` key, at any depth (two plays of one game
    differ only there)."""
    if isinstance(v, dict):
        return {k: untimed(x) for k, x in v.items() if not (k == "seconds" or k.endswith("_seconds"))}
    return [untimed(x) for x in v] if isinstance(v, list) else v


def logged_swaps(game: dict, kind: str) -> list[dict]:
    """The game's executed R trades as logged: R's `rao_log` swaps, or RR's `rr_log` eval rows that swapped (RR
    executes them through R's `execute`, at k=0 or after rerolls)."""
    if kind == "R":
        return [r for r in game["rao_log"] if r["outcome"] == "swap"]
    return [r for r in game["rr_log"] if r["kind"] == "eval" and r["outcome"] == "swap"]


def check_iv(arm: str, keys: list[Key], rt: dict[Key, dict], lines: dict[Key, dict],
             reaches: Callable[[str, dict, dict], bool]) -> dict:
    """(iv): every executed R trade's captured sale, rebuilt and stepped, reaches the captured buy
    (`reaches(agent, sale, buy)`, shop26_stage_b.sale_reaches_buy). The captured trades are exactly the game's logged
    swaps (`logged_swaps`). That the priced play made the same trades is `passes_agree`."""
    fails, trades = present(keys, (f"{arm} trace", rt), (f"{arm} line", lines)), 0
    for k in keys:
        if k not in rt or k not in lines:
            continue
        swaps = logged_swaps(lines[k], RULE_KIND[arm])
        got = rt[k]["trades"]
        if [(int(r["step"]), int(r["sell_sid"]), int(r["buy_sid"])) for r in swaps] != \
                [(t["step"], t["sell_sid"], t["buy_sid"]) for t in got]:
            fails.append(f"{k}: {len(got)} captured trades, the log has {len(swaps)} swaps (or they differ)")
            continue
        for t in got:
            trades += 1
            try:
                ok, why = reaches(k[0], t["sale"], t["buy"]), "does not reach"
            except Exception as e:                       # noqa: BLE001 (a rebuild that raises is a failed trade)
                ok, why = False, f"raised {type(e).__name__}: {e}; it does not reach"
            if not ok:
                fails.append(f"{k} step {t['step']}: the rebuilt sale {why} the live buy")
    return result(len(keys), fails, trades=trades)


def passes_agree(arm: str, keys: list[Key], priced: dict[Key, dict], traced: dict[Key, dict]) -> dict:
    """Every game of the arm's roster, in both plays, equal apart from timing (`untimed`): the priced driver's line and
    the trace pass's line, so the trades, rerolls and every other record (i)-(iv) read from one play are the other's."""
    fails = present(keys, (f"{arm} priced line", priced), (f"{arm} traced line", traced))
    for k in keys:
        if k in priced and k in traced and (a := untimed(priced[k])) != (b := untimed(traced[k])):
            diff = [x for x in sorted(set(a) | set(b)) if a.get(x) != b.get(x)]
            fails.append(f"{k}: the priced and traced plays differ in {diff}")
    return result(len(keys), fails)


def coverage(arm: str, keys: list[Key], lines: dict[Key, dict]) -> dict:
    if arm == "RAO1C":
        n = sum(r["outcome"] == "swap" for k in keys for r in lines[k]["rao_log"])
        return {"what": "executed R trades", "count": n, "need": COVERAGE_MIN, "games": len(keys)}
    n = sum(r["kind"] == "reroll" for k in keys for r in lines[k]["rr_log"])
    return {"what": "RR rerolls", "count": n, "need": COVERAGE_MIN, "games": len(keys)}


def info_unscripted(arm: str, keys: list[Key], lines: dict[Key, dict], arch: dict[Key, dict]) -> dict:
    """Info: the rule arm's games with no scripted step equal C2-O whole."""
    kind, fails, n = RULE_KIND[arm], [], 0
    for k in keys:
        try:
            if s1.first_scripted_row(lines[k], kind) is not None:
                continue
        except ValueError as e:
            fails.append(f"{k}: {e}")
            continue
        n += 1
        if diff := s1.compare(lines[k], arch[k]):
            fails.append(f"{k}: {diff[:3]}")
    return {**result(n, fails), "gating": False}


def arm_checks(arm: str, ks: list[Key], lines: dict[str, dict[Key, dict]], traces: dict[str, dict[Key, dict]],
               priced: dict[Key, dict], arch: dict[Key, dict]) -> tuple[dict, dict]:
    """(checks, coverage) of a played and priced arm on its roster `ks`, from the trace-pass lines and records of every
    arm (by arm), the arm's priced lines and the C2-O records: the batch's verdicts, and `recheck`'s."""
    if arm == "AO1C":
        c = {"i": check_i(ks, [("priced", priced), ("trace", lines[arm])], arch)}
    elif arm == "SHAO1C":
        c = {"ii": check_ii(ks, traces[arm], traces["AO1C"], lines[arm])}
    else:
        c = {"iii": check_iii(arm, ks, traces[arm], traces["AO1C"], lines[arm]),
             "iv": check_iv(arm, ks, traces[arm], lines[arm], sale_reaches_buy),
             "info_unscripted_equals_c2o": info_unscripted(arm, ks, lines[arm], arch)}
    c["passes_agree"] = passes_agree(arm, ks, priced, lines[arm])
    cov = coverage(arm, ks, lines[arm]) if arm in RULE_KIND else {}
    return c, {**cov, "pass": cov["count"] >= COVERAGE_MIN} if cov else {}


def same_identity(games: list[dict]) -> tuple[dict, dict]:
    """(identity.engine, identity.s26c.deps), the same in every game, or SystemExit."""
    eng = {json.dumps(g["identity"]["engine"], sort_keys=True) for g in games}
    deps = {json.dumps(g["identity"]["s26c"]["deps"], sort_keys=True) for g in games}
    if len(eng) != 1 or len(deps) != 1:
        raise SystemExit(f"round33 i0: the games recorded {len(eng)} engines and {len(deps)} dependency sets")
    return json.loads(eng.pop()), json.loads(deps.pop())


RUN_OF = {"SHAO1C": "a", "RAO1C": "b1", "RR78AO1C": "b2"}


def launches(identity_ok: dict[str, bool], coverage_ok: dict[str, bool]) -> dict[str, bool]:
    """Prereg "What a failure does": an identity-check failure in AO1C (shared), (a) or (b1) blocks every launch; one
    only in (b2) leaves (a) and (b1); a coverage miss after 60 games fails that arm only."""
    ok = all(identity_ok[x] for x in ("AO1C", "SHAO1C", "RAO1C"))
    return {"a": ok, "b1": ok and coverage_ok["RAO1C"],
            "b2": ok and identity_ok["RR78AO1C"] and coverage_ok["RR78AO1C"]}


# ------------------------------------------------------------------------------------------------ the batch
def sale_reaches_buy(agent: str, sale: dict, buy: dict) -> bool:
    import random

    import numpy as np
    import torch

    import shop26_stage_b as s26
    from rust_shop_panel import agent_row
    saved = (np.random.get_state(), random.getstate(), torch.random.get_rng_state())
    try:
        return s26.sale_reaches_buy(agent_row(agent)[1], sale, buy)
    finally:
        np.random.set_state(saved[0])
        random.setstate(saved[1])
        torch.random.set_rng_state(saved[2])


class Batch:
    """The trace-pass records of one OUT, by arm, grown batch by batch."""

    def __init__(self, out: Path, workers: int):
        self.out, self.workers = Path(out), workers
        self.lines: dict[str, dict[Key, dict]] = {a: {} for a in ARMS}
        self.traces: dict[str, dict[Key, dict]] = {a: {} for a in ARMS}
        self.n: dict[str, int] = {a: 0 for a in ARMS}
        self.sha: dict[str, dict[str, str]] = {a: {} for a in ARMS}

    def play(self, arm: str, keys: list[Key]) -> None:
        new = [k for k in keys if k not in self.traces[arm]]
        if not new:
            return
        folder = self.out / "trace" / arm / f"b{self.n[arm]:02d}"
        self.n[arm] += 1
        lists: dict[str, list[int]] = {}
        for a, d in new:
            lists.setdefault(a, []).append(d)
        print(f"round33 i0 trace {arm}: {len(new)} games -> {folder}", flush=True)
        trace_pass(folder, arm, lists, self.workers)
        merge(self.lines[arm], load_lines(folder / "ckpt"), f"{arm} trace lines")
        merge(self.traces[arm], load_traces(folder), f"{arm} traces")
        self.sha[arm].update({str(p.relative_to(self.out)): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in record_files(folder)})

    def extend(self, arm: str, keys: list[Key], n: int, step: int) -> int:
        """`arm` on the first `n` games, then `step` more at a time until it has coverage or the list ends: the
        length of its roster (a prefix of the I0 list)."""
        self.play(arm, keys[:n])
        while coverage(arm, keys[:n], self.lines[arm])["count"] < COVERAGE_MIN and n < len(keys):
            n = min(n + step, len(keys))
            self.play(arm, keys[:n])
        return n


def tree_clean() -> bool:
    """No tracked file differs from HEAD (`git status --porcelain`, untracked files left out)."""
    import subprocess
    g = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                       text=True)
    return g.returncode == 0 and g.stdout == ""


def run_i0(out: Path, rows: list[tuple[int, str, int, str]], workers: int, trace_workers: int, archive: Path,
           dev: bool, chunk_games: int | None = None, ext_step: int = EXT_STEP, time_cap: int = 3600,
           disk_cap: int = 2_000_000_000) -> tuple[dict, int]:
    """The whole I0 batch (module docstring). Returns (report, exit code)."""
    import contextlib

    import machine
    if sys.flags.optimize or not __debug__:
        raise SystemExit("round33 i0: Python runs with -O; the shadow's and R's assertions would not run")
    clean, code0 = tree_clean(), (r33.git_trees(), r33.code_pins())     # trees, not the commit (A1.1)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    keys = [(a, d) for _, a, d, _ in rows]
    nb = sum(p == "base" for *_, p in rows)
    if chunk_games is not None:
        check_chunks(lists_of(rows[:nb]), workers, chunk_games)
    arch = archive_records(rows, archive)
    errors: dict[str, str | None] = dict.fromkeys(ARMS)

    def own(arm: str, fn: Callable, *a):
        """`arm`'s own work. In RR78AO1C an exception (SystemExit too) becomes the arm's `error`, fails (b2) only and
        skips the arm's later work (prereg "What a failure does"); anywhere else it stops the batch."""
        if arm != B2_ARM:
            return fn(*a)
        if errors[arm] is None:
            try:
                return fn(*a)
            except (Exception, SystemExit) as e:          # noqa: BLE001
                errors[arm] = f"{type(e).__name__}: {e}"
                print(f"round33 i0 {arm}: {errors[arm]}; (b2) fails, the other arms go on", flush=True)
        return None

    def price_arm(arm: str) -> tuple[dict, dict[Key, dict]]:
        lists = lists_of(rows[:n[arm]])
        cg = chunk_games or auto_chunk_games(lists, workers)
        print(f"round33 i0 priced {arm}: {n[arm]} games at W={workers}, chunk {cg}", flush=True)
        return priced_pass(out / arm, arm, lists, workers, cg, time_cap, disk_cap), load_lines(out / arm / "ckpt")

    b = Batch(out, trace_workers)
    n: dict[str, int | None] = {"SHAO1C": nb}
    b.play("SHAO1C", keys[:nb])
    for arm in RULE_KIND:
        n[arm] = own(arm, b.extend, arm, keys, nb, ext_step)
    n["AO1C"] = max(n["RAO1C"], n["RR78AO1C"] or 0)      # AO1C's games for (iii), whatever RR78AO1C's fate: shared
    b.play("AO1C", keys[:n["AO1C"]])
    price: dict[str, dict | None] = dict.fromkeys(ARMS)
    priced: dict[str, dict[Key, dict]] = {}
    with DevAdmission() if dev else contextlib.nullcontext():
        for arm in ARMS:
            price[arm], priced[arm] = own(arm, price_arm, arm) or (None, {})
    engine, deps = same_identity([g for m in (*priced.values(), *b.lines.values()) for g in m.values()])
    checks, cov = {}, {}
    for arm in ARMS:
        checks[arm], cov[arm] = own(arm, lambda a: arm_checks(a, keys[:n[a]], b.lines, b.traces, priced[a], arch),
                                    arm) or ({}, {})
    ident = {arm: errors[arm] is None and all(c["pass"] for c in checks[arm].values() if c.get("gating", True))
             for arm in ARMS}
    head, pins = r33.git_head(), r33.code_pins()
    clean = clean and tree_clean() and (r33.git_trees(), pins) == code0   # no code change mid-batch either
    go = launches(ident, {arm: cov[arm].get("pass") is True for arm in RULE_KIND})
    if not clean:                                        # the batch did not measure the commit: nothing launches
        go = dict.fromkeys(go, False)
    arms = {}
    for arm in ARMS:                                     # an arm's pass is its launch decision (AO1C: its own check)
        p = price[arm] or {}
        arms[arm] = {"pass": (ident["AO1C"] and clean) if arm == "AO1C" else go[RUN_OF[arm]], "error": errors[arm],
                     "checks": checks[arm], "games": n[arm], "priced_games": p.get("games"),
                     "roster_sha256": None if n[arm] is None else
                     hashlib.sha256(s1.i0_text(rows[:n[arm]]).encode()).hexdigest(),
                     "price_worker_s": p.get("worker_s_per_game"), "bytes_per_game": p.get("bytes_per_game"),
                     "finish_seconds": p.get("finish_seconds"), "coverage": cov[arm],
                     "coverage_pass": cov[arm].get("pass") is True if arm in RULE_KIND else True,
                     "results_sha256": p.get("results_sha256"), "done_sha256": p.get("done_sha256"),
                     "price": price[arm], "trace_sha256": b.sha[arm]}
    report = {"tool": DEV_TOOL if dev else TOOL, "git_head": head, "code_pins": pins,
              "host": {"id": r33.host_id(), "name": __import__("platform").node()}, "machine": machine.summary(),
              "workers": workers, "engine": engine, "deps": deps, "tree_clean": clean, "optimize": sys.flags.optimize,
              "i0_list_sha256": hashlib.sha256(s1.i0_text(rows).encode()).hexdigest(), "arms": arms,
              "pass": go["a"]}                           # nothing blocks every run; arms[x].pass decides run x
    code = 0 if all(go.values()) else 2 if go["a"] else 1
    write_report(out, report, go)
    return report, code


def archive_records(rows: list[tuple[int, str, int, str]], archive: Path) -> dict[Key, dict]:
    """The C2-O record of every listed game (`round33_step1.index_copy`: inventory-checked)."""
    arch: dict[Key, dict] = {}
    for a, deals in lists_of(rows).items():
        arch.update({(a, d): json.loads(x) for d, x in s1.index_copy(a, archive, deals).items()})
    return arch


def committed_rows() -> list[tuple[int, str, int, str]]:
    """The committed frozen I0 list (round33_run.I0_LIST), refused unless it hashes to I0_SHA256."""
    raw = r33.I0_LIST.read_bytes()
    if (got := hashlib.sha256(raw).hexdigest()) != s1.I0_SHA256:
        raise SystemExit(f"round33 i0: {r33.I0_LIST} hashes to {got}, not the frozen I0 list {s1.I0_SHA256}")
    return parse_i0_text(raw.decode())


def recheck(folder: Path, arms: tuple[str, ...] = ARMS, rows: list[tuple[int, str, int, str]] | None = None,
            report: dict | None = None, archive: Path | None = None) -> dict[str, dict[str, dict]]:
    """{arm: {check name: result, "coverage": coverage}} for `arms`, recomputed from the I0 folder alone with the
    batch's `arm_checks`; no game is played. Each arm's roster is the prefix of `rows` (default: the committed list)
    its certified priced output OUT/<arm> played (`round33_run.certify`, read through `iter_certified`); its trace-pass
    lines and records, and AO1C's, are the files the report's `trace_sha256` binds (`trace_records`); the C2-O records
    come from `archive` (default: the first of ARCHIVES that exists), inventory-checked. `report` is the I0 report
    already loaded (default: OUT/i0_report.json). An unreadable, missing or altered record is a SystemExit."""
    out = Path(folder)
    rep = json.loads((out / "i0_report.json").read_text()) if report is None else report
    rows = committed_rows() if rows is None else rows
    keys = [(a, d) for _, a, d, _ in rows]
    lines: dict[str, dict[Key, dict]] = {}
    traces: dict[str, dict[Key, dict]] = {}
    priced: dict[str, dict[Key, dict]] = {}
    ks: dict[str, list[Key]] = {}
    try:
        for arm in dict.fromkeys(("AO1C", *arms)):
            x = rep["arms"].get(arm)
            lines[arm], traces[arm] = trace_records(out, arm, x.get("trace_sha256") if isinstance(x, dict) else None)
            done = r33.certify(out / arm)
            lists = json.loads((out / arm / "manifest.json").read_text())["deals"]["lists"]
            n = next((n for n in range(1, len(rows) + 1) if lists_of(rows[:n]) == lists), None)
            if n is None:
                raise SystemExit(f"round33 i0: {out / arm} played no prefix of the I0 list")
            ks[arm] = keys[:n]
            priced[arm] = {(a, d): g for a, d, g in s1.iter_certified(out / arm, done["ckpt_sha256"])}
        arch = archive_records(rows, archive or next((a for a in ARCHIVES if a.is_dir()), ARCHIVES[0]))
        got = {}
        for arm in arms:
            c, cov = arm_checks(arm, ks[arm], lines, traces, priced[arm], arch)
            got[arm] = {**c, "coverage": cov}
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"round33 i0: the recheck of {out} cannot read its records: {type(e).__name__}: {e}")
    return got


def summary_text(report: dict, go: dict) -> str:
    lines = [f"{report['tool']} at {report['git_head']} on host {report['host']['id']} ({report['host']['name']}), "
             f"W={report['workers']}; list sha256 {report['i0_list_sha256']}; tree clean {report['tree_clean']}",
             f"[machine] {report['machine']}",
             f"launch: (a) {go['a']}, (b1) {go['b1']}, (b2) {go['b2']}; pass {report['pass']}"]
    for arm, x in report["arms"].items():
        p = x["price"] or {}
        lines.append(f"{arm}: {'PASS' if x['pass'] else 'FAIL'}; {x['games']} games, {x['priced_games']} priced; price "
                     f"{x['price_worker_s']} worker-s/game ({p.get('games_per_s')} games/s at W={p.get('workers')}, "
                     f"in-game {p.get('in_game_s_per_game')} s/game, chunk {p.get('chunk_games')}, finish "
                     f"{x['finish_seconds']} s), {x['bytes_per_game']} bytes/game")
        if x["error"]:
            lines.append(f"  error: {x['error']}")
        if x["coverage"]:
            c = x["coverage"]
            lines.append(f"  coverage: {c['count']} {c['what']} in {c['games']} games (need {c['need']})")
        for name, c in x["checks"].items():
            extra = {k: v for k, v in c.items() if k not in ("pass", "games", "n_fail", "failures")}
            lines.append(f"  {name}: {'pass' if c['pass'] else 'FAIL'} on {c['games']} games, {c['n_fail']} failures "
                         f"{extra if extra else ''}")
            lines += [f"    {f}" for f in c["failures"]]
    return "\n".join(lines) + "\n"


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_report(out: Path, report: dict, go: dict) -> None:
    assert sorted(report) == sorted(REPORT_KEYS) and all(sorted(x) == sorted(ARM_KEYS) for x in report["arms"].values())
    write_atomic(out / "i0_summary.txt", summary_text(report, go))
    write_atomic(out / "i0_report.json", json.dumps(report, indent=1, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", required=True, type=int, help="the launch worker count W (machine.py's)")
    p.add_argument("--trace-workers", type=int, default=None, help="trace-pass processes (default W)")
    p.add_argument("--archive", type=Path, default=s1.ARCHIVE, help="the C2-O folder holding c2o_m*/ckpt")
    p.add_argument("--chunk-games", type=int, default=None, help="priced-pass chunk size (default: W chunks at once)")
    p.add_argument("--ext-step", type=int, default=EXT_STEP)
    p.add_argument("--dev-list", type=Path, default=None, help="development only: an i0_text table of 974xxx/989xxx")
    a = p.parse_args(argv)
    rows = dev_rows(a.dev_list) if a.dev_list else frozen_rows(a.archive)
    if (a.out / "i0_report.json").exists():
        raise SystemExit(f"round33 i0: {a.out / 'i0_report.json'} exists; use a new --out")
    try:
        report, code = run_i0(a.out, rows, a.workers, a.trace_workers or a.workers, a.archive,
                              a.dev_list is not None, a.chunk_games, a.ext_step)
    except (Exception, SystemExit) as e:                 # an assertion in a game stops the batch: no report, exit 1
        a.out.mkdir(parents=True, exist_ok=True)
        write_atomic(a.out / "i0_failed.json", json.dumps({"error": f"{type(e).__name__}: {e}",
                                                           "traceback": traceback.format_exc()}, indent=1) + "\n")
        print(f"round33 i0: the batch stopped: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print((a.out / "i0_summary.txt").read_text(), end="")
    return code


if __name__ == "__main__":
    sys.exit(main())
