"""Round 33 Step 1: the engine-free pure functions (notes/decisions/rust_port/round33/build_design.md "Pure functions";
the frozen pre-registration round33/step1_prereg.md v3 wins where they differ).

No game is played here and no engine module is imported at module level. The only engine-touching import is
`shop26_stage_c` inside `validity`, which needs the installed jackdaw package but no model.

Usage:
    python scripts/round33_step1.py allocation [--out TSV]
    python scripts/round33_step1.py archive-check [--archive DIR]
    python scripts/round33_step1.py i0-games [--archive DIR] [--out TSV]
    python scripts/round33_step1.py compare OUT --check I1|I2|I4 [--archive DIR] [--diagnostic]
    python scripts/round33_step1.py compare OUT --check I0 --roster PLAYED_TSV [--archive DIR] [--diagnostic]
    python scripts/round33_step1.py i3 A_OUT B1_OUT [--diagnostic]
    python scripts/round33_step1.py gates A_OUT B1_OUT [--archive DIR] [--diagnostic]

`compare` and `i3` write their verdict next to the output (`<OUT>.<check>.json`; I3 next to B1_OUT). `gates` is the
Step 1 verdict. Certification is `round33_run.certify` alone (build_design.md "Interface v2" A and B): verdicts and
gates read an output's games only from the checkpoint bytes its done.json certifies, and record that
`ckpt_set_sha256` and the `archive_sha256` of the C2-O files they read. A gate is unresolved unless its outputs are
certified and carry passing verdicts bound to the same checkpoints and archive files (gates 1-2: I1 and I3; gate 3:
I2 and I3). Every read of a C2-O file, diagnostics included, is authenticated against the pinned Stage C inventory
(amendment A1, `iter_copy`). `--diagnostic` skips certification, rosters and verdict files and prints "DIAGNOSTIC, NOT
A VERDICT"; it never skips the inventory check.
"""
from __future__ import annotations

import functools
import glob
import gzip
import hashlib
import json
import math
import re
from collections.abc import Iterable, Iterator
from fractions import Fraction
from pathlib import Path
from typing import Any, NamedTuple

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


# ------------------------------------------------------------------------------------------------ copies
#: facts 2.3: the 15 Stage C P finals, final.zip sha256 (equal in the C2-O manifests and both archive copies)
PINS = {
    "shop26c2p1_s1+ov2": "501157b2bb9cd9d7a39f6e3519faeff519a23a6a027faecdb769f6e664238ced",
    "shop26c2p1_s2+ov2": "b7634714a2bd845c2ca73f20349fc8afd88a7078b74993f1e76143a45e94654e",
    "shop26c2p1_s3+ov2": "ff72003af1cc6a644bc1bb994b9bc76f9e51228d8f044ec60ff1e2ea1d47ae7b",
    "shop26c2p2_s1+ov2": "76cf9dc67b567b27872e6be12fbd18698a282b3a01ee4eaa7e1454f72edaf0a8",
    "shop26c2p2_s2+ov2": "76040d19414e320ad8ad55a1d06756c8ce4945c24dcb18791281623d0e152f76",
    "shop26c2p2_s3+ov2": "cf17d4da4ae0aeb2db5916804212d2d80a64133b02c71ee555e5b37a70b68f61",
    "shop26c2p3_s1+ov2": "f8b4b9dcc1646a1dece904d3c750f4836449d149d24e67dea6411c78ce3cc9fc",
    "shop26c2p3_s2+ov2": "21d857316e0e8c6d6ec8494bc7b0ca5340e9e2ff1765c7be88151e43fdd9a798",
    "shop26c2p3_s3+ov2": "409ccc55c2ae0a3fe3050f9d655863ebc2900cd74bfabf74131e7b855927d9c3",
    "shop26c2p4_s1+ov2": "66adf8eb4e7e77ad07df3ed36c3775c3e5197aa7f5b7042efa508672ea4e30aa",
    "shop26c2p4_s2+ov2": "b2d18d366e221b39422e21e60aa4b2148d02d4558ba44df3e144e38ae4b23903",
    "shop26c2p4_s3+ov2": "14953328410a0dd71378719d4112773675e88ea8b69f29ea1ef17caa8d1de5ff",
    "shop26c2p5_s1+ov2": "b08a1e91ad10369d8f85f743f7d43f6000377ffba290d5aeef4d27fdf3580fea",
    "shop26c2p5_s2+ov2": "ddf70330948bb76d094cd344b0326f663e38824e8df28a0c011b437cd0118fe6",
    "shop26c2p5_s3+ov2": "33d6bbd7f671dda8c893c586acfc9da0e2feeb38c6cdd65936136a2f2f3a2215",
}
AGENT_OF_SHA = {v: k for k, v in PINS.items()}
LINEAGES = ("s1", "s2", "s3")
SLOT1 = tuple(f"shop26c2p1_{lin}+ov2" for lin in LINEAGES)   # run (a)'s copies, one per lineage


def lineage(agent: str) -> str:
    """A copy's lineage is its `_sK` suffix (`shop26c2p3_s2+ov2` and `...+ov2+shopAO1C` -> `s2`)."""
    m = re.search(r"_(s[123])\+", agent)
    if m is None:
        raise ValueError(f"no lineage suffix in {agent!r}")
    return m.group(1)


# ------------------------------------------------------------------------------------------------ archive reader
#: facts 2.1: the Linux copy of the C2-O control records (Mac shards m1-m4), 8 parts per copy
ARCHIVE = Path.home() / "balatro_backup/from_mac/shop26c/c2o/c2o"
ARCHIVE_ARM, ARCHIVE_PARTS = "AO1C", 8
#: amendment A1 "C2-O provenance": the Stage C close-out inventory of the Mac archive (`sha256sum` lines; the C2-O
#: records are `./out/c2o/<shard>/ckpt/<name>.jsonl`), committed and pinned here by the sha256 of the file itself
INVENTORY = Path(__file__).resolve().parents[1] / "notes/decisions/disk/backup/shop26c/mac_archive_shop26c.sha256.gz"
INVENTORY_SHA256 = "fff2b88ae379665caa83cfc649865fd92306749b230e0dd7ff5a4cb3df127fac"


def open_lines(path: Path) -> Iterator[str]:
    """The non-empty lines of a `.jsonl` or `.jsonl.gz` file."""
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt") as f:
        yield from (line for line in f if line.strip())


def read_bytes(path: Path) -> bytes:
    """A `.jsonl` file's bytes, or a `.jsonl.gz` file's decompressed bytes."""
    data = Path(path).read_bytes()
    return gzip.decompress(data) if path.name.endswith(".gz") else data


def files_sha256(files: dict[str, str]) -> str:
    """Interface v2 A and B: sha256 of the sorted `"<name>\t<sha256>\n"` lines of a {name: sha256} map (done.json's
    `ckpt_set_sha256` over its `ckpt_sha256`; `archive_sha256` over the archive files read)."""
    return _sha("".join(f"{k}\t{v}\n" for k, v in sorted(files.items())))


@functools.cache
def c2o_inventory() -> dict[str, str]:
    """{`./out/c2o/<shard>/ckpt/<name>.jsonl`: sha256} of the C2-O records in the pinned Stage C inventory. SystemExit
    unless the inventory file hashes to INVENTORY_SHA256."""
    data = INVENTORY.read_bytes()
    if (sha := hashlib.sha256(data).hexdigest()) != INVENTORY_SHA256:
        raise SystemExit(f"{INVENTORY}: sha256 {sha} is not the pinned Stage C inventory {INVENTORY_SHA256}")
    lines = (line.split("  ", 1) for line in gzip.decompress(data).decode().splitlines())
    return {name: sha for sha, name in lines if re.fullmatch(r"\./out/c2o/c2o_m\d+/ckpt/[^/]+\.jsonl", name)}


def inventory_key(path: Path) -> str:
    """A C2-O part file's inventory key, whatever the archive root: `./out/c2o/<shard>/ckpt/<name>.jsonl`."""
    return f"./out/c2o/{path.parent.parent.name}/ckpt/{path.name.removesuffix('.gz')}"


def copy_files(agent: str, root: Path = ARCHIVE) -> list[Path]:
    """The copy's 8 part files, one per part (`.jsonl` or `.jsonl.gz`; both present is refused), all in one shard."""
    out = []
    for k in range(ARCHIVE_PARTS):
        stem = f"{agent}_{ARCHIVE_ARM}_part{k}of{ARCHIVE_PARTS}.jsonl"
        hits = sorted(p for p in Path(root).glob(f"c2o_m*/ckpt/{glob.escape(stem)}*") if p.name in (stem, stem + ".gz"))
        if len(hits) > 1:                                 # a refusal, never an identity failure (r4 fix)
            raise SystemExit(f"{hits[0]}: {agent} part {k} is present more than once (.jsonl and .jsonl.gz, or in two "
                             f"shards): {[str(h) for h in hits]}")
        if len(hits) != 1:
            raise FileNotFoundError(f"{agent}: part {k}: expected one of {stem}[.gz] under {root}, found "
                                    f"{[str(h) for h in hits]}")
        out.append(hits[0])
    if len({p.parent for p in out}) != 1:
        raise ValueError(f"{agent}: parts spread over several shards {sorted({str(p.parent) for p in out})}")
    return out


def iter_copy(agent: str, root: Path = ARCHIVE, deals: Iterable[int] | None = None,
              read: dict[str, str] | None = None) -> Iterator[tuple[int, dict]]:
    """(deal, parsed game) over one copy's archived games, in file order, optionally only `deals`. Refuses a duplicate
    deal, a game whose model sha256 is not the copy's pin, and a requested deal that is missing.

    Amendment A1 "C2-O provenance", on every read (diagnostics included): the copy's parts must be exactly the
    inventory's parts for the copy, and each part's decompressed bytes must hash to the inventory's sha256 for its key
    (`inventory_key`); otherwise SystemExit naming the file. Each part is read once per call, and its games are parsed
    from the bytes that were hashed.

    `read` (Interface v2 B) collects {part path relative to `root`, without `.gz`: sha256 of its decompressed bytes}
    for `archive_sha256`; a part read again with other bytes raises ValueError."""
    want = None if deals is None else set(deals)
    seen: set[int] = set()
    inventory = c2o_inventory()
    files = copy_files(agent, root)
    listed = {k for k in inventory if k.rsplit("/", 1)[1].startswith(f"{agent}_{ARCHIVE_ARM}_part")}
    if (keys := {inventory_key(p) for p in files}) != listed:
        raise SystemExit(f"{agent}: parts under {root} are not the Stage C inventory's: not listed "
                         f"{sorted(keys - listed)}, listed but not read {sorted(listed - keys)}")
    for path in files:
        data = read_bytes(path)
        if (sha := hashlib.sha256(data).hexdigest()) != inventory[inventory_key(path)]:
            raise SystemExit(f"{path}: sha256 {sha} is not the Stage C inventory's {inventory[inventory_key(path)]}")
        if read is not None:
            key = str(path.relative_to(root)).removesuffix(".gz")
            if read.setdefault(key, sha) != sha:
                raise ValueError(f"{path} changed between two reads ({read[key]}, then {sha})")
        for line in data.decode().split("\n"):
            if not line.strip():
                continue
            g = json.loads(line)
            d = int(g["row"]["seed"])
            if d in seen:
                raise ValueError(f"{agent}: deal {d} appears twice in the archive")
            seen.add(d)
            if g["identity"]["model_sha256"] != PINS.get(agent):
                raise ValueError(f"{agent}: deal {d} model sha256 {g['identity']['model_sha256']} is not the pin")
            if want is None or d in want:
                yield d, g
    if want is not None and want - seen:
        raise ValueError(f"{agent}: {len(want - seen)} deals missing from the archive, e.g. {sorted(want - seen)[:5]}")


def index_copy(agent: str, root: Path = ARCHIVE, deals: Iterable[int] | None = None,
               read: dict[str, str] | None = None) -> dict[int, str]:
    """deal -> the archived game as a JSON line (parse on demand with json.loads), so a whole copy stays small."""
    return {d: json.dumps(g) for d, g in iter_copy(agent, root, deals, read)}


def _games(sources: Iterable[tuple[Path, Iterable[str]]]) -> Iterator[tuple[str, int, dict]]:
    """(agent, deal, game) for every game line of (path, lines) sources: the agent named by the game's model sha256
    through PINS. Refuses an unknown model and a duplicate (agent, deal)."""
    seen: set[tuple[str, int]] = set()
    for path, lines in sources:
        for line in lines:
            if not line.strip():
                continue
            g = json.loads(line)
            sha = g["identity"]["model_sha256"]
            if sha not in AGENT_OF_SHA:
                raise ValueError(f"{path}: model sha256 {sha} is not one of the 15 P pins")
            key = (AGENT_OF_SHA[sha], int(g["row"]["seed"]))
            if key in seen:
                raise ValueError(f"{path}: {key} appears twice")
            seen.add(key)
            yield key[0], key[1], g


def iter_run(ckpt: Path) -> Iterator[tuple[str, int, dict]]:
    """(agent, deal, game) for every game line of a new run's checkpoint folder (`*.jsonl`, `*.jsonl.gz`, searched
    recursively), unverified (I0 and diagnostics; verdicts and gates read `iter_certified`). The agent is named by the
    game's model sha256 through PINS, never by the file name. Refuses an unknown model and a duplicate (agent, deal)."""
    files = sorted(p for p in Path(ckpt).rglob("*") if p.name.endswith((".jsonl", ".jsonl.gz")))
    if not files:
        raise FileNotFoundError(f"no .jsonl or .jsonl.gz under {ckpt}")
    yield from _games((p, open_lines(p)) for p in files)


def iter_certified(out: Path, ckpt_sha256: dict[str, str]) -> Iterator[tuple[str, int, dict]]:
    """`iter_run` over OUT/ckpt bound to a certified done.json's `ckpt_sha256` (Interface v2 A and B). OUT/ckpt must
    hold exactly the map's files, each `<name>` as itself or as finalize_panel's `<name>.gz`, and nothing else. Each
    file is read once, and its decompressed bytes must hash to the map's entry before any game is parsed from those
    same bytes. ValueError otherwise, so a checkpoint changed after certification is never read."""
    ckpt, found = Path(out) / "ckpt", {}
    for p in sorted(ckpt.iterdir()):
        name = p.name.removesuffix(".gz")
        if not p.is_file() or not name.endswith(".jsonl") or name in found:
            raise ValueError(f"{p}: not a single certified checkpoint file")
        found[name] = p
    if set(found) != set(ckpt_sha256):
        raise ValueError(f"{ckpt}: files {sorted(found)} are not done.json's ckpt_sha256 {sorted(ckpt_sha256)}")

    def sources() -> Iterator[tuple[Path, list[str]]]:
        for name, p in sorted(found.items()):
            data = read_bytes(p)
            if (sha := hashlib.sha256(data).hexdigest()) != ckpt_sha256[name]:
                raise ValueError(f"{p}: sha256 {sha} is not done.json's certified {ckpt_sha256[name]}")
            yield p, data.decode().split("\n")
    yield from _games(sources())


# ------------------------------------------------------------------------------------------------ qualifying filter
QUAL_ANTES = (4, 5, 6)
MIN_JOKERS, MIN_DOLLARS = 5, 25


def archive_exits(game: dict) -> list[dict]:
    """One dict per shop exit (the agent's NextRound events, joined to `row.visits` and `ao_log` by visit number, as
    facts 7 does): visit, ante, dollars at the NextRound event, n_jokers (`ao_log.n_jokers`, -1 without a row), the
    agent's joker sales in the visit (unlabelled `SellJoker` events in the shop or a pack opened there) and
    `joker_buys` of the visit."""
    visits = game["row"]["visits"]
    ao = {int(r["visit"]): r for r in game["ao_log"]}
    out, sales = [], 0
    for e in game["events"]:
        if e["action"] == "SellJoker" and e["rule"] == "" and e["phase"] in ("shop", "pack_opening"):
            sales += 1
        if e["action"] != "NextRound":
            continue
        v = len(out) + 1
        out.append({"visit": v, "ante": int(visits[v - 1]["ante"]), "dollars": int(e["dollars"]),
                    "n_jokers": int(ao[v]["n_jokers"]) if v in ao else -1, "agent_joker_sales": sales,
                    "agent_joker_buys": int(visits[v - 1]["joker_buys"])})
        sales = 0
    if len(out) != len(visits):
        raise ValueError(f"deal {game['row']['seed']}: {len(out)} NextRound events but {len(visits)} visits")
    return out


def is_qualifying(x: dict) -> bool:
    """Prereg 3(a): Ante 4-6, at least 5 held jokers, at least $25 at the exit, no agent joker sale or purchase in the
    visit. `x` is an `archive_exits` dict or an `r33_log` row (same field names)."""
    return (int(x["ante"]) in QUAL_ANTES and int(x["n_jokers"]) >= MIN_JOKERS and int(x["dollars"]) >= MIN_DOLLARS
            and int(x["agent_joker_sales"]) == 0 and int(x["agent_joker_buys"]) == 0)


def archive_qualifying(game: dict) -> list[tuple[int, int]]:
    """(visit, ante) of the game's qualifying exits, from archive streams only."""
    return [(x["visit"], x["ante"]) for x in archive_exits(game) if is_qualifying(x)]


#: facts 7 (recomputed there; Sol r1's table): per slot-1 copy, copy-deals with any qualifying exit, and by ante
FACTS7 = {
    "shop26c2p1_s1+ov2": {"fit": 176, "probe": 91, "fit_ante": (153, 140, 89), "probe_ante": (81, 79, 53)},
    "shop26c2p1_s2+ov2": {"fit": 174, "probe": 92, "fit_ante": (159, 139, 96), "probe_ante": (78, 72, 55)},
    "shop26c2p1_s3+ov2": {"fit": 165, "probe": 89, "fit_ante": (148, 134, 93), "probe_ante": (82, 77, 47)},
}
FACTS7_POOLED = 787


def qualifying_table(per_game: dict[tuple[str, int], list[tuple[int, int]]], split: dict[int, str]) -> dict:
    """Facts 7's table from {(agent, deal): qualifying (visit, ante) list}: per agent, copy-deals with any qualifying
    exit per split, and per split and ante."""
    out: dict[str, dict] = {}
    for (agent, deal), q in per_game.items():
        t = out.setdefault(agent, {"fit": 0, "probe": 0, "fit_ante": [0, 0, 0], "probe_ante": [0, 0, 0]})
        s = split[deal]
        t[s] += int(bool(q))
        for a in sorted({a for _, a in q}):
            t[f"{s}_ante"][a - QUAL_ANTES[0]] += 1
    return {a: {**t, "fit_ante": tuple(t["fit_ante"]), "probe_ante": tuple(t["probe_ante"])} for a, t in out.items()}


def archive_qualifying_all(root: Path = ARCHIVE) -> dict[tuple[str, int], list[tuple[int, int]]]:
    """{(agent, deal): qualifying exits} over run (a)'s 900 copy-deals, from the archive."""
    split = checked_allocation()
    return {(agent, d): archive_qualifying(g) for agent in SLOT1 for d, g in iter_copy(agent, root, split)}


# ------------------------------------------------------------------------------------------------ identity comparator
#: prereg section 4 / facts 2.2: timing-only fields, dropped before comparing
TIMING_TOP = ("seconds",)
VISIT_TIMING = ("valuation_seconds", "decision_seconds")
#: identity keys left to the new route's manifest pins (host- and build-dependent); every other archived identity key
#: (model_sha256, flags, bell_guard, recorder, ao, obs, s26c.config, s26c.thresholds) must match
IDENTITY_FREE = ("engine",)
S26C_FREE = ("code", "deps")
SCRIPTED_RULES = ("RAO", "RR")


class Cut(NamedTuple):
    """A prefix cut at a game's first scripted event (its rule row's `events_before`, `visit`, `blinds_done`)."""
    events_before: int
    visit: int
    blinds_done: int


def canon(v: Any) -> str:
    """Canonical JSON (sorted keys; NaN written as NaN), so two parsed NaNs compare equal."""
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def _identity_diffs(new: dict, arch: dict) -> list[str]:
    out = []
    for k, v in arch.items():
        if k in IDENTITY_FREE:
            continue
        if k == "s26c":
            nv = new.get("s26c") if isinstance(new.get("s26c"), dict) else {}
            out += [f"identity.s26c.{j} differs" for j, w in v.items()
                    if j not in S26C_FREE and (j not in nv or canon(nv[j]) != canon(w))]
        elif k not in new or canon(new[k]) != canon(v):
            out.append(f"identity.{k} differs")
    return out


def _visit_differs(n: dict, a: dict) -> bool:
    """One visit on the archived fields; a timing field is dropped only when it is zero on both sides."""
    keys = [k for k in a if not (k in VISIT_TIMING and a[k] == 0 and n.get(k) == 0)]
    return canon({k: n.get(k, "<missing>") for k in keys}) != canon({k: a[k] for k in keys})


def _visits_diffs(new: list, arch: list) -> list[str]:
    """`row.visits` on the archived fields of each visit, zero-valued timing dropped."""
    if len(new) != len(arch):
        return [f"row.visits: {len(new)} visits, archive {len(arch)}"]
    return [f"row.visits[{i}] differs" for i, (n, a) in enumerate(zip(new, arch)) if _visit_differs(n, a)]


def _rows_diff(name: str, new: list, arch: list) -> list[str]:
    if canon(new) == canon(arch):
        return []
    if not (isinstance(new, list) and isinstance(arch, list)):
        return [f"{name} differs"]
    first = next((i for i, (n, a) in enumerate(zip(new, arch)) if canon(n) != canon(a)), min(len(new), len(arch)))
    return [f"{name}: {len(new)} rows, archive {len(arch)}; first difference at row {first}"]


def compare(new: dict, arch: dict, cut: Cut | None = None) -> list[str]:
    """Prereg section 4: the differences between a new game line and its C2-O archive line (empty: equal).

    Whole game (`cut` None): every archived stream equal; `row` on its archived fields only, with
    `visits[].valuation_seconds` / `decision_seconds` dropped where zero on both sides; top-level `seconds` dropped;
    `identity` on every archived key except `engine`, `s26c.code` and `s26c.deps`; new streams and fields ignored.

    Prefix (`cut`): `identity` and `thresholds` as above, `events[:events_before]`, `ao_log` rows and `row.visits` of
    visits before `cut.visit`, and the `blinds` and `hands` rows of blinds 1..`blinds_done` (a `hands` row belongs to
    the blind with its `blind_no`). Nothing else is compared."""
    out: list[str] = []
    if cut is None:
        for k, v in arch.items():
            if k in TIMING_TOP:
                continue
            if k not in new:
                out.append(f"stream {k} missing")
            elif k == "identity":
                out += _identity_diffs(new[k], v)
            elif k == "row":
                for f, w in v.items():
                    if f == "visits":
                        out += _visits_diffs(new[k].get("visits", []), w)
                    elif f not in new[k] or canon(new[k][f]) != canon(w):
                        out.append(f"row.{f} differs")
            else:
                out += _rows_diff(k, new[k], v)
        return out
    eb, visit, bd = cut
    if eb < 0 or visit < 1 or bd < 0:
        raise ValueError(f"bad cut {cut}")
    out += _identity_diffs(new.get("identity", {}), arch["identity"])
    if canon(new.get("thresholds")) != canon(arch["thresholds"]):
        out.append("thresholds differs")
    out += _rows_diff("events[:cut]", new["events"][:eb], arch["events"][:eb])
    out += _rows_diff("ao_log[visit<cut]", [r for r in new["ao_log"] if int(r["visit"]) < visit],
                      [r for r in arch["ao_log"] if int(r["visit"]) < visit])
    out += _visits_diffs(new["row"]["visits"][:visit - 1], arch["row"]["visits"][:visit - 1])
    for k in ("blinds", "hands"):
        out += _rows_diff(f"{k}[blind_no<=cut]", [r for r in new[k] if int(r["blind_no"]) <= bd],
                          [r for r in arch[k] if int(r["blind_no"]) <= bd])
    return out


def _is_scripted_row(row: dict, arm: str) -> bool:
    if arm == "R":
        return row["outcome"] == "swap"
    return row["kind"] == "reroll" or (row["kind"] == "eval" and row["outcome"] == "swap")


def first_scripted_row(game: dict, arm: str) -> dict | None:
    """The game's first scripted rule row: the first `rao_log` row with outcome `swap` (arm "R", b1; an executed trade,
    since `fire` executes every swap outcome or raises) or the first `rr_log` row that is a reroll or an executed swap
    (arm "RR", b2). Bound to the new game's own records, raising ValueError on any mismatch:
    - the first event with rule RAO or RR sits at the row's `events_before`, and a game with no such row has no such
      event;
    - that event is the firing's first action: a `SellJoker` labelled RAO (b1, and an RR `eval` swap) or a `Reroll`
      labelled RR (an RR `reroll` row);
    - the row's `visit` is the event's visit, 1 + the `NextRound` events before it (each shop visit ends with one;
      `archive_exits` uses the same count);
    - the row's `blinds_done` equals the blinds the game completed before that shop, read from its `blinds` stream:
      shop visit v follows blinds 1..v, all beaten (in the C2-O archive this holds at all 220,525 shop exits of the
      15,000 games on 939000-939999), so blinds_done must be v and the stream's rows 1..v must be beaten blinds."""
    stream = {"R": "rao_log", "RR": "rr_log"}[arm]
    row = next((r for r in game[stream] if _is_scripted_row(r, arm)), None)
    events = game["events"]
    at = next((i for i, e in enumerate(events) if e["rule"] in SCRIPTED_RULES), None)
    where = f"deal {game['row']['seed']}: first scripted {stream} row"
    if row is None:
        if at is not None:
            raise ValueError(f"deal {game['row']['seed']}: event {at} has rule {events[at]['rule']} but "
                             f"{stream} has no scripted row")
        return None
    eb = int(row["events_before"])
    if at != eb:
        raise ValueError(f"{where} has events_before {eb}, the first RAO/RR event is at {at}")
    want = ("Reroll", "RR") if arm == "RR" and row["kind"] == "reroll" else ("SellJoker", "RAO")
    if (events[eb]["action"], events[eb]["rule"]) != want:
        raise ValueError(f"{where}: event {eb} is {events[eb]['action']} labelled {events[eb]['rule']!r}, not the "
                         f"firing's first action {want[0]} labelled {want[1]!r}")
    visit = 1 + sum(e["action"] == "NextRound" for e in events[:eb])
    if int(row["visit"]) != visit:
        raise ValueError(f"{where} has visit {row['visit']}, but its first action is in shop visit {visit}")
    done = [(int(b["blind_no"]), b["outcome"]) for b in game["blinds"][:visit]]
    if int(row["blinds_done"]) != visit or done != [(b, "beaten") for b in range(1, visit + 1)]:
        raise ValueError(f"{where} has blinds_done {row['blinds_done']}; shop visit {visit} must follow blinds "
                         f"1..{visit} beaten, the game's blinds stream has {done}")
    return row


def first_scripted(game: dict, arm: str) -> Cut | None:
    """The prefix cut at the game's first scripted event (`first_scripted_row`), or None."""
    row = first_scripted_row(game, arm)
    return None if row is None else Cut(int(row["events_before"]), int(row["visit"]), int(row["blinds_done"]))


def identity_check(new: dict, arch: dict, arm: str) -> list[str]:
    """I1/I2/I4 for one game: arm "plain" (AO1C, the shadow) compares the whole game; "R" / "RR" cut at the first
    scripted event, or compare whole when there is none."""
    if arm == "plain":
        return compare(new, arch)
    try:
        cut = first_scripted(new, arm)
    except ValueError as e:
        return [str(e)]
    return compare(new, arch, cut)


# ------------------------------------------------------------------------------------------------ I3
Trade = tuple[int, int, int]   # (visit, sold sort id, bought sort id)


def b1_first_trade(game: dict) -> Trade | None:
    """b1's side of I3: the first executed `rao_log` firing (the same row as I2's cut)."""
    row = first_scripted_row(game, "R")
    return None if row is None else (int(row["visit"]), int(row["sell_sid"]), int(row["buy_sid"]))


def a_first_pass(game: dict) -> Trade | None:
    """(a)'s side of I3: the first `r33_log` row at an R guard exit (`r_guard` 1) whose outcome is `swap`, before either
    eligibility filter (no qualifying or mask condition)."""
    row = next((r for r in game["r33_log"] if int(r["r_guard"]) == 1 and r["outcome"] == "swap"), None)
    return None if row is None else (int(row["visit"]), int(row["sell_sid"]), int(row["buy_sid"]))


def i3(a_side: dict[tuple[str, int], Trade | None], b1_side: dict[tuple[str, int], Trade | None]) -> list[str]:
    """Prereg section 4 I3, exact, on the 3 slot-1 copies x the 300 allocation deals: each copy-deal must be present on
    both sides with both trades equal, or neither side trading. Returns the failures (empty: pass)."""
    keys = [(a, d) for a in SLOT1 for d in checked_allocation()]
    out = []
    for name, side in (("(a)", a_side), ("b1", b1_side)):
        missing = [k for k in keys if k not in side]
        out += [f"{name}: {len(missing)} copy-deals missing, e.g. {missing[:3]}"] if missing else []
    bad = [(k, a_side[k], b1_side[k]) for k in keys if k in a_side and k in b1_side and a_side[k] != b1_side[k]]
    out += [f"{len(bad)} copy-deals differ (key, (a), b1), e.g. {bad[:3]}"] if bad else []
    return out


# ------------------------------------------------------------------------------------------------ validity variant
#: the text of shop26_stage_c.validity's step check, whose result line this variant replaces for the R and RR arms
STAGE_C_STEPS = "steps reconciled (steps = engine_steps = agent_steps + rule_swaps = the game end's steps)"
VALIDITY_ARMS = ("plain", "R", "RR")


def scripted_steps(x: dict, arm: str) -> int:
    """Rule steps outside AO's `rule_swaps`: 0 (plain AO1C, the shadow), 2 per R trade (`2 rao_swaps`), or RR's
    `rr_steps`, which must equal `rr_rerolls + 2 rr_swaps`. A missing field raises KeyError (never read as 0)."""
    if arm == "plain":
        return 0
    if arm == "R":
        return 2 * int(x["rao_swaps"])
    rr = int(x["rr_steps"])
    if rr != int(x["rr_rerolls"]) + 2 * int(x["rr_swaps"]):
        raise ValueError(f"rr_steps {rr} != rr_rerolls + 2 rr_swaps")
    return rr


def validity(r: dict, arm: str) -> list[str]:
    """shop26_stage_c.validity on one cell (a results.json job) with the step check reconciled for Round 33's scripted
    steps (facts 1.7, build design): `steps = engine_steps = agent_steps + rule_swaps + scripted_steps = the game
    end's steps`, `agent_steps >= 0`. Every other check is shop26_stage_c's own. The plain arm is shop26_stage_c's
    result unchanged."""
    if arm not in VALIDITY_ARMS:
        raise ValueError(f"arm {arm!r} not in {VALIDITY_ARMS}")
    import shop26_stage_c as s26c   # imports the jackdaw engine package; kept out of module import
    base = s26c.validity(r)
    if arm == "plain":
        return base
    ends: dict[int, list[dict]] = {}
    for e in r.get("game_end", []):
        ends.setdefault(int(e["seed"]), []).append(e)

    def ok(x: dict) -> bool:
        try:
            s = int(x["steps"])
            return (s == int(x["engine_steps"]) == int(x["agent_steps"]) + int(x["rule_swaps"]) + scripted_steps(x, arm)
                    == int(ends[int(x["seed"])][0]["steps"]) and int(x["agent_steps"]) >= 0)
        except (KeyError, IndexError, TypeError, ValueError):
            return False

    out = [p for p in base if not p.startswith(STAGE_C_STEPS + ":")]
    bad = sorted({int(x["seed"]) for x in r["rows"] if not ok(x)})
    if bad:
        extra = "2 rao_swaps" if arm == "R" else "rr_steps (= rr_rerolls + 2 rr_swaps)"
        out.append(f"steps reconciled (steps = engine_steps = agent_steps + rule_swaps + {extra} = the game end's "
                   f"steps): fails on {len(bad)} games {bad[:5]}")
    return out


# ------------------------------------------------------------------------------------------------ gates 1-2 (run (a))
R_OUTCOMES = ("free_slot", "no_offer", "hidden", "stone", "no_pass", "current_fail", "swap")
SCORE_FAILS = ("preflight_fail", "scorer_fail", "degenerate")
MASKS = ("pre_mask_ok", "post_policy_ok", "post_base_ok")


def current_mean(row: dict) -> float | None:
    """The row's `current_mean` (Interface v2 C): the finite mean of R's current-board scores, None for "" (the board
    was not scored). KeyError when the field is missing; ValueError for anything but "" or a finite JSON number."""
    v = row["current_mean"]
    if v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"current_mean {v!r} is neither \"\" nor a finite number")
    return float(v)


def fully_scored_negative(row: dict) -> bool:
    """Prereg Q2 at one exit: R found no pass on a scored current board (`current_attempt` 1, `current_fail` 0) with a
    positive mean, with at least one eligible pair and every eligible pair scored pass/fail (no pre-flight failure,
    scorer failure or degenerate score; `scored == eligible`). A board with mean <= 0 is never fully scored."""
    return (row["outcome"] == "no_pass" and int(row["current_attempt"]) == 1 and int(row["current_fail"]) == 0
            and (current_mean(row) or 0.0) > 0 and int(row["eligible"]) >= 1
            and all(int(row[k]) == 0 for k in SCORE_FAILS) and int(row["scored"]) == int(row["eligible"]))


def could_hide_positive(row: dict) -> bool:
    """Prereg Q1's "unresolved" at one exit (Interface v2 C): missing scoring could change R's answer to a pass. True
    only when the current board's score failed (`current_fail` 1), or the current mean is positive and an eligible pair
    failed its pre-flight or its score (`preflight_fail`, `scorer_fail`). Never at a `swap` exit.

    The current mean decides, not which candidates returned a score (Sol r2 finding 9). In
    `scripts/replacement_rule.py` `evaluate`, the current board is scored once per exit (line 487, finite-checked at
    488-489, else `current_fail`); the scores are kept as `rec.old` (line 494, the shadow's `current_mean` is their
    mean) and m_old is taken at line 495, before the first pre-flight (the pair loop at line 497). A pair passes only
    through R's relative margin `mean_new / m_old - 1` (computed at line 523, tested at line 539), which exists only
    when m_old > 0 (line 521; otherwise the pair is `degenerate`). So with `current_mean` <= 0 no candidate can pass,
    whatever its pre-flight or score did, and the exit hides no positive. It is not fully scored either, so it
    keeps its copy-deal out of N (`classify`).

    R's own refusals before any scoring (`free_slot`, `no_offer`, `hidden`, `stone`, `no_pass` with no eligible pair)
    are R's actual answer, so they hide nothing. A scored board leaves no eligible pair without a status
    (`check_r33_row`). The chosen-pair mask check cannot hide a positive in a finished run: a mask rejection stops the
    run (prereg 3(a) step 4), and `check_r33_row` refuses such a row."""
    if row["outcome"] == "swap":
        return False
    if int(row["current_fail"]) == 1:
        return True
    m = current_mean(row)
    return m is not None and m > 0 and (int(row["preflight_fail"]) > 0 or int(row["scorer_fail"]) > 0)


def check_r33_row(row: dict) -> None:
    """Refuses (ValueError) an `r33_log` row the gates cannot trust: an unknown outcome; `current_attempt` or
    `current_fail` outside 0/1, a failure without an attempt, or an attempt that disagrees with `eligible` >= 1 (R
    scores the current board exactly when some pair is eligible); a missing or malformed `current_mean`, or one that
    disagrees with the row (a number exactly when the board was scored, `current_attempt`
    1 and `current_fail` 0); `current_fail` disagreeing with the outcome; on a scored board, eligible pairs without a
    status (`scored + preflight_fail + scorer_fail + degenerate != eligible`), a degenerate pair with a positive mean,
    a scored pair or a `swap` with a mean <= 0 (`evaluate` cannot write these); a stored `qualifying` or
    `fully_scored_negative` flag that disagrees with its own fields; an R guard flag outside Antes 4-6; or a `swap` row
    whose three mask results are not all 1 (a finished run cannot hold one; the assertion stops the run)."""
    where = f"r33_log row (seed {row.get('seed')}, visit {row.get('visit')})"
    if row["outcome"] not in R_OUTCOMES:
        raise ValueError(f"{where}: unknown outcome {row['outcome']!r}")
    if "current_mean" not in row:
        raise ValueError(f"{where}: no current_mean (Interface v2 C)")
    m = current_mean(row)
    attempt, cfail = int(row["current_attempt"]), int(row["current_fail"])
    if attempt not in (0, 1) or cfail not in (0, 1) or cfail > attempt or attempt != int(int(row["eligible"]) >= 1):
        raise ValueError(f"{where}: current_attempt {attempt} and current_fail {cfail} with eligible {row['eligible']} "
                         f"(R scores the current board exactly when some pair is eligible)")
    scored_board = attempt == 1 and cfail == 0
    if (m is not None) != scored_board:
        raise ValueError(f"{where}: current_mean {row['current_mean']!r} disagrees with current_attempt "
                         f"{row['current_attempt']} and current_fail {row['current_fail']}")
    if (row["outcome"] == "current_fail") != (int(row["current_fail"]) == 1):
        raise ValueError(f"{where}: outcome {row['outcome']} with current_fail {row['current_fail']}")
    if scored_board:
        n = {k: int(row[k]) for k in ("eligible", "scored", *SCORE_FAILS)}
        if n["scored"] + sum(n[k] for k in SCORE_FAILS) != n["eligible"]:
            raise ValueError(f"{where}: eligible pairs without a status {n}")
        if (m > 0 and n["degenerate"]) or (m <= 0 and (n["scored"] or row["outcome"] == "swap")):
            raise ValueError(f"{where}: current_mean {m} with {n} and outcome {row['outcome']}")
    if int(row["qualifying"]) != int(is_qualifying(row)):
        raise ValueError(f"{where}: qualifying flag {row['qualifying']} disagrees with its fields")
    if int(row["fully_scored_negative"]) != int(fully_scored_negative(row)):
        raise ValueError(f"{where}: fully_scored_negative flag {row['fully_scored_negative']} disagrees with its fields")
    if int(row["r_guard"]) == 1 and int(row["ante"]) not in QUAL_ANTES:
        raise ValueError(f"{where}: r_guard 1 at ante {row['ante']}")
    if row["outcome"] == "swap" and not all(row[k] == 1 or row[k] == "1" for k in MASKS):
        raise ValueError(f"{where}: swap with mask results {[row[k] for k in MASKS]}")


class CopyDeal(NamedTuple):
    """One run (a) copy-deal's class. `status`: positive (P), unresolved (U), negative (N, confirmed) or none.
    `exit`: the positive exit or the kept negative exit (else None). `first_pass_qualifying`: whether the game's first
    `swap` row (any logged exit, Antes 4-8) is a qualifying one (None: R never passes; descriptive, Q1)."""
    status: str
    exit: dict | None
    first_pass_qualifying: bool | None


def classify(rows: list[dict]) -> CopyDeal:
    """Prereg 3(a) and Q1/Q2 on one copy-deal's `r33_log` rows (every Antes 4-8 shop exit, in play order).
    - Positive: some qualifying exit has outcome `swap` (R's actual chosen pair passes; its masks are all 1 by
      `check_r33_row`). The earliest such exit is kept.
    - Unresolved (U): not positive, and some qualifying exit `could_hide_positive`.
    - Confirmed negative (N): neither, and every qualifying exit (at least one) is `fully_scored_negative`; the first
      is kept. Q2: "a copy-deal with any unscored qualifying exit never counts", so an R refusal before scoring
      (`free_slot`, `no_offer`, `hidden`, `stone`, `no_pass` with no eligible pair) hides no pass (it is not U) but
      still keeps the copy-deal out of N.
    - None: the rest.
    Antes 7-8 exits are never qualifying, so they enter only `first_pass_qualifying`."""
    for r in rows:
        check_r33_row(r)
    q = [r for r in rows if is_qualifying(r)]
    first = next((r for r in rows if r["outcome"] == "swap"), None)
    first_q = None if first is None else is_qualifying(first)
    pos = next((r for r in q if r["outcome"] == "swap"), None)
    if pos is not None:
        return CopyDeal("positive", pos, first_q)
    if any(could_hide_positive(r) for r in q):
        return CopyDeal("unresolved", None, first_q)
    if q and all(fully_scored_negative(r) for r in q):
        return CopyDeal("negative", q[0], first_q)
    return CopyDeal("none", None, first_q)


def floor(c: int, u: int, t: int) -> str:
    """Prereg section 6 floor: C >= T passes; C + U < T stops; otherwise unresolved (which stops)."""
    return "pass" if c >= t else ("stop" if c + u < t else "unresolved")


def worst(results: Iterable[str]) -> str:
    rs = list(results)
    return "stop" if "stop" in rs else ("unresolved" if "unresolved" in rs else "pass")


GATE1_P, GATE1_FIT, GATE1_PROBE, GATE1_NEG, GATE2_P = 180, 30, 15, 15, 264


def gates_12(classes: dict[tuple[str, int], CopyDeal], blockers: list[str]) -> dict:
    """Gates 1 and 2 (prereg section 6) from run (a)'s 900 classified copy-deals (3 slot-1 copies x the allocation).
    Each floor on a confirmed positive count uses `floor` with the matching U (pooled or per lineage and split); each
    N[l,probe] is compared with 15 directly. Any `blockers` (why (a) is not admitted evidence: `evidence`) make both
    gates unresolved, which stops (Q4, Q8); the counts are still reported."""
    split = checked_allocation()
    want = {(a, d) for a in SLOT1 for d in split}
    if set(classes) != want:
        raise ValueError(f"run (a) needs exactly the 900 copy-deals: {len(want - set(classes))} missing, "
                         f"{len(set(classes) - want)} extra")
    cnt: dict[tuple, int] = {}
    for (agent, d), c in classes.items():
        for cellkey in ((c.status,), (c.status, lineage(agent), split[d])):
            cnt[cellkey] = cnt.get(cellkey, 0) + 1
    n = lambda *k: cnt.get(k, 0)  # noqa: E731
    P, U = n("positive"), n("unresolved")
    floors = [("P", P, U, GATE1_P)]
    for lin in LINEAGES:
        floors.append((f"P[{lin},fit]", n("positive", lin, "fit"), n("unresolved", lin, "fit"), GATE1_FIT))
        floors.append((f"P[{lin},probe]", n("positive", lin, "probe"), n("unresolved", lin, "probe"), GATE1_PROBE))
    g1 = [(name, c, u, t, floor(c, u, t)) for name, c, u, t in floors]
    negs = [(f"N[{lin},probe]", n("negative", lin, "probe"), GATE1_NEG,
             "pass" if n("negative", lin, "probe") >= GATE1_NEG else "stop") for lin in LINEAGES]
    g1_result = "unresolved" if blockers else worst([x[-1] for x in g1] + [x[-1] for x in negs])
    g2 = "unresolved" if blockers else floor(P, U, GATE2_P)
    return {"P": P, "U": U, "gate1_floors": g1, "gate1_negatives": negs, "blockers": list(blockers),
            "gate1": g1_result, "gate2": ("P", P, U, GATE2_P, g2),
            "counts": {"/".join(k): v for k, v in sorted(cnt.items())},
            "first_pass_qualifying": sum(c.first_pass_qualifying is True for c in classes.values())}


def qualifying_cross_check(classes_rows: dict[tuple[str, int], list[dict]],
                           arch: dict[tuple[str, int], list[tuple[int, int]]]) -> list[str]:
    """Run (a) equals C2-O (I1), so the qualifying exits flagged in `r33_log` must be the ones the archive filter finds
    (unit 7): per copy-deal, the (visit, ante) sets must match. A mismatch is reported, never reconciled."""
    bad = [(k, sorted((int(r["visit"]), int(r["ante"])) for r in rows if int(r["qualifying"]) == 1), arch.get(k))
           for k, rows in classes_rows.items()
           if sorted((int(r["visit"]), int(r["ante"])) for r in rows if int(r["qualifying"]) == 1) != arch.get(k)]
    return [f"qualifying exits differ from the archive filter on {len(bad)} copy-deals, e.g. {bad[:3]}"] if bad else []


# ------------------------------------------------------------------------------------------------ gate 3 (run (b1))
T12_975 = 2.1788          # t(12) 0.975 quantile (2.178813), df 12 = 15 copies - 3 lineages
GATE3_MIN, CONFLICT_D = Fraction(6, 25), Fraction(317, 1000)   # exact: compared with gate 3's rational D
B1_DEALS = range(939000, 940000)


def within_lineage(values: dict[str, Any]) -> tuple[dict[str, Any], Any, float, int]:
    """(lineage means, pooled mean with equal lineage weights, pooled within-lineage sd, df) of per-copy values:
    s_w^2 = sum over lineages l and copies c of (v_c - mean_l)^2 / (copies - lineages). Fraction values give exact
    means; the sd is a float."""
    by: dict[str, list[float]] = {}
    for agent, v in values.items():
        by.setdefault(lineage(agent), []).append(v)
    means = {lin: sum(v) / len(v) for lin, v in sorted(by.items())}
    df = len(values) - len(by)
    ss = sum((v - means[lineage(a)]) ** 2 for a, v in values.items())
    return means, sum(means.values()) / len(means), (ss / df) ** 0.5, df


def gate3(b1: dict[str, dict[int, int]], c2o: dict[str, dict[int, int]], blockers: list[str]) -> dict:
    """Gate 3 (prereg section 6) from per-copy {deal: row.blinds} of RAO1C (b1) and the C2-O archive. D_c is the mean
    paired difference over 939000-939999 and D the mean of the three lineage means, both exact Fractions, so the stop
    test and the conflict line decide on the exact paired effect; s_w, SE = s_w / sqrt(15) and the t(12) 95% interval
    are floats (reported, not gated). Stop if D < +0.24. Unresolved unless b1 is complete (the 15 pinned copies, 5
    per lineage, each on all 1000 deals, on both sides) and `blockers` is empty (`evidence`: b1 certified within its
    cap with validity, I2 and I3 passing)."""
    want = set(B1_DEALS)
    problems = list(blockers)
    for name, side in (("b1", b1), ("C2-O", c2o)):
        if set(side) != set(PINS):
            problems.append(f"{name}: copies {sorted(set(side) ^ set(PINS))} missing or extra")
        problems += [f"{name} {a}: {len(want ^ set(v))} deals missing or extra" for a, v in side.items() if set(v) != want]
    if problems:
        return {"result": "unresolved", "problems": problems}
    d_c = {a: Fraction(sum(b1[a][d] - c2o[a][d] for d in want), len(want)) for a in PINS}
    means, d, s_w, df = within_lineage(d_c)
    se = s_w / len(d_c) ** 0.5
    return {"result": "stop" if d < GATE3_MIN else "pass", "D": d, "D_l": means, "D_c": d_c, "s_w": s_w, "df": df,
            "SE": se, "ci95": (float(d) - T12_975 * se, float(d) + T12_975 * se), "problems": []}


# ------------------------------------------------------------------------------------------------ I0 game choice
I0_FEATURES = ("agent_sale", "agent_buy", "agent_reroll", "ao_swap")
I0_PER_LINEAGE, I0_MAX_PER_ARM = 8, 60
#: sha256 of `i0_text(i0_from_archive())`, computed from the C2-O archive on 26 Nov 2026 before any 939xxx game
I0_SHA256 = "60364ca0d2e70ac20d0484620e92e46004be78e2be2f4434e3250b56b517816f"


def i0_features(game: dict) -> set[str]:
    """What an archived game covers for I0: an agent joker sale (an unlabelled `SellJoker` event, shop or pack), an
    agent joker purchase (an unlabelled `BuyCard` event of set Joker), an agent reroll (an unlabelled `Reroll` event)
    and an AO swap (an `ao_log` row with `swaps` > 0)."""
    agent = [e for e in game["events"] if e["rule"] == ""]
    out = {"agent_sale": any(e["action"] == "SellJoker" for e in agent),
           "agent_buy": any(e["action"] == "BuyCard" and e["set"] == "Joker" for e in agent),
           "agent_reroll": any(e["action"] == "Reroll" for e in agent),
           "ao_swap": any(int(r["swaps"]) > 0 for r in game["ao_log"])}
    return {k for k, v in out.items() if v}


def i0_games(features: dict[tuple[str, int], set[str]], fit: list[int]) -> list[tuple[int, str, int, str]]:
    """The I0 game list (prereg section 4, Q10), (order, agent, deal, part):
    - base: per slot-1 copy (s1, s2, s3), 8 fit deals in fit-rank order. Walk the fit list in rank order and take a
      deal when it covers a feature not yet covered (`I0_FEATURES`); then fill up to 8 with the lowest-ranked deals not
      taken. When the first 8 fit deals already cover all four, that is exactly them. 24 games.
    - extension: the remaining fit deals in rank order, interleaved by copy (rank r: s1, s2, s3), until the list holds
      `I0_MAX_PER_ARM` = 60 games including the 24. The I0 runner plays a prefix of it per arm.
    Raises if a copy cannot cover all four features in the 200 fit deals."""
    rank = {d: i for i, d in enumerate(fit)}
    out, taken = [], {}
    for agent in SLOT1:
        got, pick = set(), []
        for d in fit:
            if features[(agent, d)] - got:
                got |= features[(agent, d)]
                pick.append(d)
        if got != set(I0_FEATURES):
            raise ValueError(f"{agent}: the fit deals cover only {sorted(got)}")
        pick += [d for d in fit if d not in pick][:I0_PER_LINEAGE - len(pick)]
        taken[agent] = sorted(pick, key=rank.__getitem__)
        out += [(agent, d, "base") for d in taken[agent]]
    out += [(agent, d, "ext") for d in fit for agent in SLOT1 if d not in taken[agent]][:I0_MAX_PER_ARM - len(out)]
    return [(i, a, d, p) for i, (a, d, p) in enumerate(out)]


def i0_text(rows: list[tuple[int, str, int, str]]) -> str:
    return "order\tagent\tdeal\tpart\n" + "".join(f"{i}\t{a}\t{d}\t{p}\n" for i, a, d, p in rows)


def i0_from_archive(root: Path = ARCHIVE) -> list[tuple[int, str, int, str]]:
    fit = fit_deals()
    feats = {(agent, d): i0_features(g) for agent in SLOT1 for d, g in iter_copy(agent, root, fit)}
    return i0_games(feats, fit)


def conflict(gate2_result: str, d: Fraction | None) -> bool:
    """The close-out conflict line: gate 2 stops the teacher (a stop, or unresolved, which stops) while gate 3's exact
    D >= +0.317."""
    return gate2_result != "pass" and d is not None and d >= CONFLICT_D


# ------------------------------------------------------------------------------------------------ evidence
#: prereg sections 3-4: the identity checks, the arm each compares as, and their frozen copy-deal rosters
IDENTITY_ARMS = {"I0": "plain", "I1": "plain", "I2": "R", "I4": "RR"}
#: the run kind (round33_run's manifest and done.json `kind`) whose output each check reads
CHECK_KIND = {"I0": "I0", "I1": "a", "I2": "b1", "I4": "b2"}
B2_DEALS = range(939000, 939500)
DIAGNOSTIC = "DIAGNOSTIC, NOT A VERDICT"
Key = tuple[str, int]


def roster(check: str) -> list[Key]:
    """The frozen copy-deal roster of an identity check: I1 and I3 the slot-1 copies x the 300 allocation deals
    (copy-major, rank order), I2 the 15 copies x 939000-939999, I4 the 15 copies x 939000-939499 (PINS order). I0's
    roster is the rows actually played (`i0_roster`)."""
    if check in ("I1", "I3"):
        return [(a, d) for a in SLOT1 for d in checked_allocation()]
    return [(a, d) for a in PINS for d in {"I2": B1_DEALS, "I4": B2_DEALS}[check]]


def roster_sha256(keys: list[Key]) -> str:
    return _sha("agent\tdeal\n" + "".join(f"{a}\t{d}\n" for a, d in keys))


def i0_roster(path: Path, root: Path = ARCHIVE) -> list[Key]:
    """I0's roster from a TSV in `i0_text`'s shape holding the rows of the frozen I0 list actually played. Each row must
    be a row of the frozen list (rebuilt from the archive and checked against I0_SHA256), with no duplicate."""
    frozen = i0_from_archive(root)
    if _sha(i0_text(frozen)) != I0_SHA256:
        raise ValueError(f"the I0 list rebuilt from {root} does not hash to the frozen {I0_SHA256}")
    lines = Path(path).read_text().splitlines()
    if not lines or lines[0] != i0_text([]).rstrip("\n"):
        raise ValueError(f"{path}: not an I0 list (header {lines[:1]})")
    rows = [(int(o), a, int(d), p) for o, a, d, p in (line.split("\t") for line in lines[1:])]
    if len(set(rows)) != len(rows) or len({(a, d) for _, a, d, _ in rows}) != len(rows):
        raise ValueError(f"{path}: duplicate rows")
    if bad := [r for r in rows if r not in set(frozen)]:
        raise ValueError(f"{path}: {len(bad)} rows are not rows of the frozen I0 list, e.g. {bad[:3]}")
    return [(a, d) for _, a, d, _ in rows]


def verdict_path(out: Path, check: str) -> Path:
    """A check's verdict file, next to OUT (like the watchdog's OUT.exit): `<OUT>.<check>.json`."""
    out = Path(out)
    return out.parent / f"{out.name}.{check}.json"


def certified_done(out: Path, kind: str) -> tuple[dict | None, list[str]]:
    """OUT's done.json from `round33_run.certify`, the only certifier (Interface v2 A and B; SystemExit or any other
    error is a refusal), when its `kind` is `kind` and its `ckpt_set_sha256` is `files_sha256` of its `ckpt_sha256`
    map: (done, []), else (None, why). The readers then take OUT's games from those certified bytes only (`iter_certified`)."""
    import round33_run   # the driver; importing it loads no engine module
    try:
        done = round33_run.certify(Path(out))
    except (SystemExit, Exception) as e:  # noqa: BLE001 (any refusal or error of the certifier: not certified)
        return None, [f"{out}: not certified by round33_run.certify: {type(e).__name__}: {e}"]
    if not isinstance(done, dict):
        return None, [f"{out}: round33_run.certify returned {type(done).__name__}, not done.json's object"]
    ck = done.get("ckpt_sha256")
    if done.get("kind") != kind:
        return None, [f"{out}: done.json kind {done.get('kind')!r}, not {kind!r}"]
    if not (isinstance(ck, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in ck.items())
            and done.get("ckpt_set_sha256") == files_sha256(ck)):
        return None, [f"{out}: done.json's ckpt_sha256 and ckpt_set_sha256 do not bind its checkpoint files"]
    return done, []


def _games_of(out: Path, kind: str | None, failures: list[str]) -> tuple[Iterator[tuple[str, int, dict]], str | None]:
    """OUT's games and their certified `ckpt_set_sha256`. `kind` None (a diagnostic): every checkpoint under OUT/ckpt,
    unverified, and None. Otherwise the certified games (`certified_done`, `iter_certified`), or none with the refusal
    appended to `failures`."""
    if kind is None:
        return iter_run(Path(out) / "ckpt"), None
    done, why = certified_done(out, kind)
    failures += why
    return (iter([]), None) if done is None else (iter_certified(out, done["ckpt_sha256"]), done["ckpt_set_sha256"])


def identity_verdict(out: Path, check: str, keys: list[Key] | None, root: Path = ARCHIVE) -> dict:
    """I0 (i), I1, I2 or I4 on OUT's games against their C2-O records (`identity_check` with the check's arm). With a
    roster `keys` (a verdict), OUT must be certified as the check's kind (`CHECK_KIND`) and its games are read from
    the certified checkpoint bytes; the games must be exactly the roster's copy-deals: a refused certification, a
    missing, extra or duplicate copy-deal, an unknown model and any difference are failures, and the verdict passes
    only with none. It records the certified `ckpt_set_sha256` and the `archive_sha256` of the archive files it read
    (Interface v2 B). `keys` None is the diagnostic: whatever games OUT/ckpt holds, unverified. Archive records are
    held one copy at a time."""
    arm, failures = IDENTITY_ARMS[check], []
    if keys is not None and len(set(keys)) != len(keys):
        failures.append(f"the {check} roster has duplicate copy-deals")
    want = None if keys is None else set(keys)
    held: tuple[str, dict[int, str]] = ("", {})
    seen: list[Key] = []
    per: dict[str, list[int]] = {}
    read: dict[str, str] = {}
    ckpt_set = None
    try:
        games, ckpt_set = _games_of(out, None if keys is None else CHECK_KIND[check], failures)
        for agent, d, g in games:
            if want is not None and (agent, d) not in want:
                failures.append(f"{agent} {d}: not in the {check} roster")
                continue
            seen.append((agent, d))
            if held[0] != agent:
                held = (agent, index_copy(agent, root, read=read))
            p = [f"deal {d} not in the archive"] if d not in held[1] else identity_check(g, json.loads(held[1][d]), arm)
            c = per.setdefault(agent, [0, 0])
            c[0] += 1
            c[1] += not p
            if p:
                failures.append(f"{agent} {d}: {p[:4]}")
    except (OSError, ValueError) as e:
        failures.append(f"{out}: {e}")
    seen_set = set(seen)
    if keys is not None and (missing := [k for k in keys if k not in seen_set]):
        failures.append(f"{len(missing)} roster copy-deals missing, e.g. {missing[:3]}")
    return {"check": check, "out": str(out), "ckpt_set_sha256": ckpt_set, "archive_sha256": files_sha256(read),
            "roster_sha256": None if keys is None else roster_sha256(keys), "n": len(seen if keys is None else keys),
            "equal": sum(c[1] for c in per.values()), "per_copy": per, "n_failures": len(failures),
            "failures": failures[:20], "pass": not failures}


def i3_verdict(a_out: Path, b1_out: Path, diagnostic: bool = False) -> dict:
    """I3 (prereg section 4) on the frozen roster (`roster("I3")`): (a)'s first shadow pass at an R guard exit against
    b1's first executed trade, per copy-deal. A b1 game whose first firing fails its binding (`first_scripted_row`)
    is a failure. Both outputs must be certified (not for a diagnostic) and their games are read from the certified
    checkpoint bytes; the verdict records both `ckpt_set_sha256` (b1's, and (a)'s as `a_ckpt_set_sha256`) and is
    written next to b1's OUT."""
    keys = roster("I3")
    want, failures = set(keys), []
    a_side: dict[Key, Trade | None] = {}
    b_side: dict[Key, Trade | None] = {}
    sets: dict[str, str | None] = {}
    for name, out, kind, side, first in (("(a)", a_out, "a", a_side, a_first_pass),
                                         ("b1", b1_out, "b1", b_side, b1_first_trade)):
        sets[name] = None
        try:
            games, sets[name] = _games_of(out, None if diagnostic else kind, failures)
            for ag, d, g in games:
                if (ag, d) in want:
                    try:
                        side[(ag, d)] = first(g)
                    except ValueError as e:
                        failures.append(f"{name} {ag} {d}: {e}")
        except (OSError, ValueError) as e:
            failures.append(f"{name} {out}: {e}")
    failures += i3(a_side, b_side)
    return {"check": "I3", "out": str(b1_out), "ckpt_set_sha256": sets["b1"], "a_out": str(a_out),
            "a_ckpt_set_sha256": sets["(a)"], "roster_sha256": roster_sha256(keys), "n": len(keys),
            "equal": sum(k in a_side and k in b_side and a_side[k] == b_side[k] for k in keys),
            "trades": [sum(v is not None for v in s.values()) for s in (a_side, b_side)],
            "n_failures": len(failures), "failures": failures[:20], "pass": not failures}


def verdict_problems(out: Path, check: str, bound: dict[str, str | None]) -> list[str]:
    """Why the `check` verdict next to OUT does not admit OUT (empty: admitted): it must be readable, name `check`,
    pass, carry the frozen roster's sha256, and carry each `bound` field (the certified `ckpt_set_sha256` of the
    outputs it read, the gate's own `archive_sha256`) with the gate's value; a None value (nothing certified) never
    admits."""
    path = verdict_path(out, check)
    try:
        v = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        return [f"{check}: no readable verdict {path}: {e}"]
    if not isinstance(v, dict):
        return [f"{check}: {path} is not a JSON object"]
    problems = []
    if v.get("check") != check or v.get("pass") is not True:
        problems.append(f"{check}: {path} is not a passing {check} verdict")
    if v.get("roster_sha256") != roster_sha256(roster(check)):
        problems.append(f"{check}: {path} was not run on the frozen {check} roster")
    problems += [f"{check}: {path} has {k} {v.get(k)}, the gate's is {w}" for k, w in bound.items()
                 if w is None or v.get(k) != w]
    return problems


def gates(a_out: Path, b1_out: Path, root: Path = ARCHIVE, diagnostic: bool = False) -> dict:
    """The Step 1 verdict (prereg section 6): gates 1-2 from (a), gate 3 from b1, each unresolved unless its evidence
    is admitted (Interface v2 B):
    - (a) is certified as kind `a` and b1 as `b1` (`certified_done`), and the gates read their games only from the
      certified checkpoint bytes (`iter_certified`); an uncertified output is not read;
    - the I1 verdict (gates 1-2), I2 (gate 3) and I3 (both) pass on their frozen rosters, and each carries the
      certified `ckpt_set_sha256` of what it read ((a)'s and b1's for I3);
    - the C2-O records are read once here, for gate 3's control (the 15 copies on 939000-939999) and the qualifying
      cross-check (the slot-1 copies); I1's `archive_sha256` must equal this read's slot-1 files and I2's its 15
      copies' files;
    - the qualifying cross-check holds.
    `diagnostic` reads whatever OUT/ckpt holds and admits nothing. Returns the blockers, the gates, and the digests
    of what the computation read."""
    split = checked_allocation()
    read: dict[str, dict[str, str]] = {ag: {} for ag in PINS}
    c2o: dict[str, dict[int, int]] = {}
    arch_q: dict[Key, list[tuple[int, int]]] = {}
    for ag in PINS:
        for d, g in iter_copy(ag, root, B1_DEALS, read[ag]):
            c2o.setdefault(ag, {})[d] = int(g["row"]["blinds"])
            if ag in SLOT1 and d in split:
                arch_q[(ag, d)] = archive_qualifying(g)
    archive = {"slot1": files_sha256({k: v for ag in SLOT1 for k, v in read[ag].items()}),
               "control": files_sha256({k: v for ag in PINS for k, v in read[ag].items()})}
    a_block: list[str] = []
    b_block: list[str] = []
    a_games, a_set = _games_of(a_out, None if diagnostic else "a", a_block)
    b_games, b_set = _games_of(b1_out, None if diagnostic else "b1", b_block)
    if not diagnostic:
        i3_block = verdict_problems(b1_out, "I3", {"ckpt_set_sha256": b_set, "a_ckpt_set_sha256": a_set})
        a_block += verdict_problems(a_out, "I1", {"ckpt_set_sha256": a_set, "archive_sha256": archive["slot1"]})
        b_block += verdict_problems(b1_out, "I2", {"ckpt_set_sha256": b_set, "archive_sha256": archive["control"]})
        a_block += i3_block
        b_block += i3_block
    cross: list[str] = []
    g12 = {"gate1": "unresolved", "gate1_floors": [], "gate1_negatives": [],
           "gate2": ("P", "-", "-", GATE2_P, "unresolved"), "counts": {}, "first_pass_qualifying": "-"}
    try:
        rows = {(ag, d): g["r33_log"] for ag, d, g in a_games}
        if diagnostic or a_set is not None:
            cross = qualifying_cross_check(rows, arch_q)
            g12 = gates_12({k: classify(v) for k, v in rows.items()}, a_block + cross)
    except (OSError, ValueError) as e:
        if diagnostic:
            raise
        a_block.append(f"(a) unreadable: {e}")
    b1: dict[str, dict[int, int]] = {}
    try:
        for ag, d, g in b_games:
            b1.setdefault(ag, {})[d] = int(g["row"]["blinds"])
    except (OSError, ValueError) as e:
        if diagnostic:
            raise
        b_block.append(f"b1 unreadable: {e}")
    return {"a_block": a_block, "b_block": b_block, "cross": cross, "g12": g12, "g3": gate3(b1, c2o, b_block),
            "a_ckpt_set_sha256": a_set, "b1_ckpt_set_sha256": b_set, "archive_sha256": archive}


# ------------------------------------------------------------------------------------------------ CLI
def _write(path: str | None, text: str) -> None:
    if path:
        Path(path).write_text(text)
        print(f"wrote {path}")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def cmd_allocation(a) -> int:
    rows = allocation()
    checked_allocation()
    print("fit first 5", [d for _, d, s in rows if s == "fit"][:5], "probe first 5",
          [d for _, d, s in rows if s == "probe"][:5])
    print("list sha256", _sha(allocation_text(rows)), "(frozen, checked)")
    _write(a.out, allocation_text(rows))
    return 0


def cmd_archive_check(a) -> int:
    per = archive_qualifying_all(Path(a.archive))
    table = qualifying_table(per, checked_allocation())
    for agent, t in table.items():
        print(agent, t, "facts 7:", "equal" if t == FACTS7[agent] else f"DIFFERS {FACTS7[agent]}")
    pooled = sum(bool(q) for q in per.values())
    print("pooled copy-deals with a qualifying Ante 4-6 exit:", pooled, "(facts 7: 787)")
    return 0 if table == FACTS7 and pooled == FACTS7_POOLED else 1


def cmd_i0_games(a) -> int:
    rows = i0_from_archive(Path(a.archive))
    text = i0_text(rows)
    print(text, end="")
    print("I0 list sha256", _sha(text), "pinned" if _sha(text) == I0_SHA256 else f"DIFFERS from pin {I0_SHA256}")
    _write(a.out, text)
    return 0 if _sha(text) == I0_SHA256 else 1


def _print_verdict(v: dict) -> None:
    for f in v["failures"]:
        print(f"  {f}")
    for agent, (n, eq) in sorted(v.get("per_copy", {}).items()):
        print(f"{agent}: {eq} of {n} games equal")
    print(f"{v['check']}: {v['equal']} of {v['n']} {'games' if v['roster_sha256'] is None else 'roster copy-deals'} "
          f"equal, {v['n_failures']} failures: {'pass' if v['pass'] else 'FAIL'}")


def _write_verdict(v: dict) -> None:
    path = verdict_path(Path(v["out"]), v["check"])
    path.write_text(json.dumps(v, indent=1, sort_keys=True) + "\n")
    print(f"verdict {path}")


def cmd_compare(a) -> int:
    """An identity verdict on OUT's games against the C2-O archive, written next to OUT; --diagnostic compares
    whatever OUT holds and writes nothing."""
    out, root = Path(a.out), Path(a.archive)
    if a.diagnostic:
        print(DIAGNOSTIC)
        v = identity_verdict(out, a.check, None, root)
        _print_verdict(v)
        print(DIAGNOSTIC)
        return int(not v["pass"])
    if (a.check == "I0") != (a.roster is not None):
        raise SystemExit("compare: --roster (the I0 rows played) is required for I0 and only for I0")
    v = identity_verdict(out, a.check, i0_roster(Path(a.roster), root) if a.check == "I0" else roster(a.check), root)
    _print_verdict(v)
    _write_verdict(v)
    return int(not v["pass"])


def cmd_i3(a) -> int:
    v = i3_verdict(Path(a.a_out), Path(a.b1_out), a.diagnostic)
    if a.diagnostic:
        print(DIAGNOSTIC)
    print("I3:", "pass" if v["pass"] else "FAIL", v["failures"], f"(trades: (a) {v['trades'][0]}, b1 {v['trades'][1]})")
    if a.diagnostic:
        print(DIAGNOSTIC)
    else:
        _write_verdict(v)
    return int(not v["pass"])


def cmd_gates(a) -> int:
    """Gates 1-3 as the Step 1 verdict (`gates`): each gate is unresolved unless its evidence is admitted and the
    qualifying cross-check holds. --diagnostic skips the admission and labels the output."""
    if a.diagnostic:
        print(DIAGNOSTIC)
    v = gates(Path(a.a_out), Path(a.b1_out), Path(a.archive), a.diagnostic)
    a_block, b_block, cross, g12, g3 = v["a_block"], v["b_block"], v["cross"], v["g12"], v["g3"]
    for name, block in (("(a), gates 1-2", a_block), ("b1, gate 3", b_block)):
        if not a.diagnostic:
            print(f"evidence {name}:", "admitted" if not block else "NOT ADMITTED, unresolved")
        for problem in block:
            print(f"  {problem}")
    print(f"read: (a) ckpt_set_sha256 {v['a_ckpt_set_sha256']}, b1 ckpt_set_sha256 {v['b1_ckpt_set_sha256']}, C2-O "
          f"archive_sha256 {v['archive_sha256']['control']} (15 copies), {v['archive_sha256']['slot1']} (slot 1)")
    print("qualifying cross-check against the archive:", "equal" if not cross else cross)
    print("gate 1:", g12["gate1"])
    for name, c, u, t, r in g12["gate1_floors"]:
        print(f"  {name} = {c} (U {u}) against {t}: {r}")
    for name, c, t, r in g12["gate1_negatives"]:
        print(f"  {name} = {c} against {t} (direct): {r}")
    print("gate 2: P = {1} (U {2}) against {3}: {4}".format(*g12["gate2"]))
    print("counts:", g12["counts"])
    print("first R pass at a qualifying exit (descriptive):", g12["first_pass_qualifying"])
    if g3["problems"]:
        print("gate 3: unresolved", g3["problems"])
    else:
        lo, hi = g3["ci95"]
        d_l = {k: round(float(v), 4) for k, v in g3["D_l"].items()}
        print(f"gate 3: D = {float(g3['D']):+.4f} (exact {g3['D']}) against +0.24: {g3['result']}; D_l {d_l}; "
              f"s_w {g3['s_w']:.4f}, "
              f"SE {g3['SE']:.4f}, df {g3['df']}, t(12) 95% [{lo:+.4f}, {hi:+.4f}]")
    print("conflict (gate 2 stops while D >= +0.317):", conflict(g12["gate2"][-1], g3.get("D")))
    if a.diagnostic:
        print(DIAGNOSTIC)
        return int(bool(cross))
    return int(bool(a_block or b_block or cross))


def main(argv: list[str] | None = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("allocation")
    s.add_argument("--out")
    s = sub.add_parser("archive-check")
    s.add_argument("--archive", default=str(ARCHIVE))
    s = sub.add_parser("i0-games")
    s.add_argument("--archive", default=str(ARCHIVE))
    s.add_argument("--out")
    diag = dict(action="store_true", help=f"skip rosters, admission and verdict files; prints '{DIAGNOSTIC}'")
    s = sub.add_parser("compare")
    s.add_argument("out", help="a run's output folder OUT (games read from its checkpoint files)")
    s.add_argument("--check", choices=tuple(IDENTITY_ARMS), required=True)
    s.add_argument("--roster", help="I0 only: TSV of the frozen I0 list rows actually played (i0-games format)")
    s.add_argument("--archive", default=str(ARCHIVE))
    s.add_argument("--diagnostic", **diag)
    s = sub.add_parser("i3")
    s.add_argument("a_out")
    s.add_argument("b1_out")
    s.add_argument("--diagnostic", **diag)
    s = sub.add_parser("gates")
    s.add_argument("a_out")
    s.add_argument("b1_out")
    s.add_argument("--archive", default=str(ARCHIVE))
    s.add_argument("--diagnostic", **diag)
    a = p.parse_args(argv)
    return {"allocation": cmd_allocation, "archive-check": cmd_archive_check, "i0-games": cmd_i0_games,
            "compare": cmd_compare, "i3": cmd_i3, "gates": cmd_gates}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
