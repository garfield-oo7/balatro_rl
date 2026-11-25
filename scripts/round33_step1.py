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

import glob
import gzip
import hashlib
import json
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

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


def open_lines(path: Path) -> Iterator[str]:
    """The non-empty lines of a `.jsonl` or `.jsonl.gz` file."""
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt") as f:
        yield from (line for line in f if line.strip())


def copy_files(agent: str, root: Path = ARCHIVE) -> list[Path]:
    """The copy's 8 part files, one per part (`.jsonl` or `.jsonl.gz`; both present is refused), all in one shard."""
    out = []
    for k in range(ARCHIVE_PARTS):
        stem = f"{agent}_{ARCHIVE_ARM}_part{k}of{ARCHIVE_PARTS}.jsonl"
        hits = sorted(p for p in Path(root).glob(f"c2o_m*/ckpt/{glob.escape(stem)}*") if p.name in (stem, stem + ".gz"))
        if len(hits) != 1:
            raise FileNotFoundError(f"{agent}: part {k}: expected one of {stem}[.gz] under {root}, found "
                                    f"{[str(h) for h in hits]}")
        out.append(hits[0])
    if len({p.parent for p in out}) != 1:
        raise ValueError(f"{agent}: parts spread over several shards {sorted({str(p.parent) for p in out})}")
    return out


def iter_copy(agent: str, root: Path = ARCHIVE, deals: Iterable[int] | None = None) -> Iterator[tuple[int, dict]]:
    """(deal, parsed game) over one copy's archived games, in file order, optionally only `deals`. Refuses a duplicate
    deal, a game whose model sha256 is not the copy's pin, and a requested deal that is missing."""
    want = None if deals is None else set(deals)
    seen: set[int] = set()
    for path in copy_files(agent, root):
        for line in open_lines(path):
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


def index_copy(agent: str, root: Path = ARCHIVE, deals: Iterable[int] | None = None) -> dict[int, str]:
    """deal -> the archived game as a JSON line (parse on demand with json.loads), so a whole copy stays small."""
    return {d: json.dumps(g) for d, g in iter_copy(agent, root, deals)}


def iter_run(ckpt: Path) -> Iterator[tuple[str, int, dict]]:
    """(agent, deal, game) for every game line of a new run's checkpoint folder (`*.jsonl`, `*.jsonl.gz`, searched
    recursively). The agent is named by the game's model sha256 through PINS, never by the file name. Refuses an
    unknown model and a duplicate (agent, deal)."""
    seen: set[tuple[str, int]] = set()
    files = sorted(p for p in Path(ckpt).rglob("*") if p.name.endswith((".jsonl", ".jsonl.gz")))
    if not files:
        raise FileNotFoundError(f"no .jsonl or .jsonl.gz under {ckpt}")
    for path in files:
        for line in open_lines(path):
            g = json.loads(line)
            sha = g["identity"]["model_sha256"]
            if sha not in AGENT_OF_SHA:
                raise ValueError(f"{path}: model sha256 {sha} is not one of the 15 P pins")
            key = (AGENT_OF_SHA[sha], int(g["row"]["seed"]))
            if key in seen:
                raise ValueError(f"{path}: {key} appears twice")
            seen.add(key)
            yield key[0], key[1], g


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
