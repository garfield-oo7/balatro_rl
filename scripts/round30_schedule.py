"""Round 30 Stage B schedule (round30_plan.md v4 sections 7.6 (ii), 8.2-8.3, as amended by A1): the pinned F1 lists,
the offered deals, the per-block screen check, the chunks, exact M and the hours T, and the second block's evidence
checks. Shared by round30_check (the gates) and rust_shop_panel's Stage B precheck (the launch boundary), so the exact
schedule is rebuilt where each launch is admitted. Imports neither dc_rule nor any game code (plan section 11: dc_rule is
imported only for the DC arm). Plays nothing.

**The dated 7.6 (ii) amendment (two-block schedule).** A JSON record with `tool` ("round30 amendment 7.6 (ii)"),
`N_off`, `logged` (a date), `sizing_sha256` (the pending sizing record), the second block's evidence as paths relative
to the amendment file's folder, with their sha256 (`f1_list` / `f1_list_sha256`: the engine and replica voucher list; `boss_list` / `boss_list_sha256`:
the no-play boss list; `block_check` / `block_check_sha256`: the Track D block check of 953000-955999 on both machines),
`schedule_sha256` (`body_sha256` of the exact offered and screen chunk schedule, without machines or bindings, so it
binds the schedule without a hash cycle) and the schedule's exact `M` and `T`. `two_block_failures` checks every item.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from shop09_check import Refused  # noqa: E402

DC = "v_directors_cut"
BLOCK_B = range(983_000, 986_000)
BLOCK_2 = range(953_000, 956_000)
R30 = ROOT / "notes" / "decisions" / "rust_port" / "round30"
F1_SPENT = R30 / "facts" / "voucher_list_980000_980999.tsv"
F1_B = R30 / "facts" / "voucher_list_983000_985999.tsv"
F1_SHA = {F1_SPENT.name: "8530e06160dfd1f123183dbc8627e1f948c529bc8a0fdf8d3b4c76394a7feb68",
          F1_B.name: "b4e751e95d2fa3b07d1c7d523902364099c5a6144a6534fc2871588d9d2019ec"}
BLOCK_OFFERED = 1220                                    # offered deals of 983000-985999 on the F1 list (8.1)
CHUNK_B, SCREEN_MOD, SCREEN_FLOOR = 50, 40, 20
OFFER_SHARE_MIN, COUNCIL_HOURS, WORKERS = 0.25, 30.0, 12
AMENDMENT_TOOL = "round30 amendment 7.6 (ii)"


def sha256_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def f1_rows(path) -> dict[tuple[int, int], str]:
    """{(deal, ante): voucher} of an F1 list TSV (deal, ante, engine, replica, agree): engine and replica agree on every
    row, each (deal, ante) once; else Refused."""
    out = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        key = (int(r["deal"]), int(r["ante"]))
        if r["engine"] != r["replica"] or r.get("agree") != "1" or key in out:
            raise Refused(f"{path}: deal {r['deal']} Ante {r['ante']}: engine and replica disagree or the row repeats")
        out[key] = r["engine"]
    return out


def f1_list(path: Path = F1_SPENT) -> dict[tuple[int, int], str]:
    """A pinned F1 list (980000-980999 or 983000-985999)."""
    if sha256_file(path) != F1_SHA[Path(path).name]:
        raise Refused(f"{path}: sha256 is not the pinned F1 list")
    return f1_rows(path)


def offered(deal: int, L: dict) -> bool:
    return any(L.get((deal, a)) == DC for a in range(1, 9))


def offered_list(block: range, L: dict) -> list[int]:
    return [d for d in block if offered(d, L)]


def screen_deals(block: range, first: int, last: int, L: dict) -> list[int]:
    """8.3: within one block, the screened-out deals from its first to its last scheduled offered deal with
    int(sha256('r30screenB:<deal>'), 16) % 40 == 0, at least 20 (the remaining in-range screened-out deals with the
    lowest full hashes added); fewer than 20 in range: [] (the schedule check fails; S3)."""
    pool = [d for d in range(first, last + 1) if d in block and not offered(d, L)]
    hx = {d: int(hashlib.sha256(f"r30screenB:{d}".encode()).hexdigest(), 16) for d in pool}
    hit = [d for d in pool if hx[d] % SCREEN_MOD == 0]
    if len(pool) < SCREEN_FLOOR:
        return []
    if len(hit) < SCREEN_FLOOR:
        rest = sorted((d for d in pool if d not in hit), key=lambda d: hx[d])
        hit += rest[:SCREEN_FLOOR - len(hit)]
    return sorted(hit)


def schedule_blocks(n_off: int, L1: dict, L2: dict | None) -> list[dict]:
    """The scheduled offered deals and screen deals per block (8.2, 8.3): the first N_off offered deals of 983000-985999,
    then (7.6 (ii)) of 953000-955999 ascending."""
    off1 = offered_list(BLOCK_B, L1)
    blocks = [(BLOCK_B, off1[:n_off], L1)]
    if n_off > len(off1):
        if L2 is None:
            raise Refused(f"N_off {n_off} needs the second block's F1 list (7.6 (ii))")
        off2 = offered_list(BLOCK_2, L2)
        if len(off2) < n_off - len(off1):
            raise Refused(f"the second block offers {len(off2)} deals, fewer than N_off - {len(off1)}")
        blocks.append((BLOCK_2, off2[:n_off - len(off1)], L2))
    return [{"block": blk.start, "offered": offs, "screen": screen_deals(blk, offs[0], offs[-1], L),
             "range": [offs[0], offs[-1]]} for blk, offs, L in blocks]


def exact_m(n_off: int, L1: dict, L2: dict | None) -> int | None:
    """M(N): the exact screen-check count of the schedule (None: a block fails the floor of 20, S3)."""
    bl = schedule_blocks(n_off, L1, L2)
    return None if any(not b["screen"] for b in bl) else sum(len(b["screen"]) for b in bl)


def hours(n: int, m: int, inp: dict) -> float:
    """7.6: T(N) = [3 N c + N q_buy t + N q_skip u + 6 M c0] x f / (12 x 3600)."""
    return (3 * n * inp["c"] + n * inp["q_buy"] * inp["t"] + n * inp["q_skip"] * inp["u"] + 6 * m * inp["c0"]) * \
        inp["f"] / (WORKERS * 3600)


def chunk_rows(n_off: int, L1: dict, L2: dict | None) -> list[dict]:
    """8.2-8.3: chunks of 50 scheduled offered deals per block (never mixing blocks; a block's last chunk may hold
    fewer), each screened-out deal of the block's screen check in the chunk whose offered range covers it (between two
    ranges: the earlier; before the first or after the last: the first or last)."""
    rows = []
    for b in schedule_blocks(n_off, L1, L2):
        if not b["screen"]:
            raise Refused(f"block {b['block']}: fewer than {SCREEN_FLOOR} screened-out deals in its scheduled range "
                          f"(8.3: the schedule check fails; S3)")
        offs = b["offered"]
        cuts = [offs[i:i + CHUNK_B] for i in range(0, len(offs), CHUNK_B)]
        scr = {i: [] for i in range(len(cuts))}
        for d in b["screen"]:
            i = next((j for j, c in enumerate(cuts) if c[0] <= d <= c[-1]), None)
            if i is None:
                i = 0 if d < cuts[0][0] else max(j for j, c in enumerate(cuts) if c[-1] < d)
            scr[i].append(d)
        rows += [{"block": b["block"], "offered": c, "screen": sorted(scr[i])} for i, c in enumerate(cuts)]
    return [{"chunk": i, **r} for i, r in enumerate(rows)]


def schedule_failures(rows: list[dict], n_off: int, L1: dict, L2: dict | None) -> list[str]:
    """The schedule's chunks against the ones the F1 lists and hash rules give (block, offered and screen deals)."""
    want = chunk_rows(n_off, L1, L2)
    if len(rows) != len(want):
        return [f"the schedule holds {len(rows)} chunks, the hash rules give {len(want)}"]
    return [f"chunk {w['chunk']}: the schedule's block, offered or screen deals are not the ones the F1 lists and hash "
            f"rules give" for r, w in zip(rows, want)
            if (r["block"], r["offered"], r["screen"]) != (w["block"], w["offered"], w["screen"])]


def body_sha256(rows: list[dict]) -> str:
    """The schedule's evidence hash: chunk, block, offered and screen deals only (no machine, no binding lines)."""
    body = [[r["chunk"], r["block"], list(r["offered"]), list(r["screen"])] for r in rows]
    return hashlib.sha256(json.dumps(body, separators=(",", ":")).encode()).hexdigest()


def boss_rows(path) -> dict[int, list[str]]:
    """{deal: [Ante 1-8 boss]} of a no-play boss list TSV (deal, ante, boss, gated), each (deal, ante) once, antes 1-8
    in order; else Refused."""
    out: dict[int, list[str]] = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        d, a = int(r["deal"]), int(r["ante"])
        if a != len(out.get(d, [])) + 1:
            raise Refused(f"{path}: deal {d} Ante {a} is out of order or repeats")
        out.setdefault(d, []).append(r["boss"])
    return out


def evidence(am: dict, key: str, base: Path) -> Path:
    """An amendment's evidence file, a path relative to the amendment file's folder `base` (the files travel with the
    amendment to each machine; they postdate the pinned build head), whose bytes hash to the amendment's `<key>_sha256`."""
    p = Path(base) / str(am.get(key) or "")
    if not am.get(key) or not p.is_file() or sha256_file(p) != am.get(f"{key}_sha256"):
        raise Refused(f"the amendment's {key} {am.get(key)!r} is missing or does not hash to its {key}_sha256")
    return p


# The roots round30_block_check.py's report must show read on each machine (build_brief_trackD.md step 1; the scan's
# own docstring): Linux the home, ~/balatro_backup, the systemd user units and the T3 worktrees' untracked, ignored and
# modified files (a files-from list); the Mac the home, ~/balatro_backup and ~/jru. Suffixes: the homes differ.
TRACKD_ROOTS = {"linux": ("/personal_projects/balatro_rl", "/balatro_backup", "/.config/systemd/user", "files-from:"),
                "mac": ("/personal_projects/balatro_rl", "/balatro_backup", "/jru")}


def block_check_failures(bc: dict, block: str) -> list[str]:
    """Review r2 blocker 3: a Track D report (round30_block_check.py's block_check.json) is clean evidence for `block`
    only when it is a PASS of that block over committed refs, both machines read every required root (present and
    files counted), no hit is unexplained, every unreadable scan file is resolved, and its hit counts agree."""
    try:
        scans, hits = bc["scans"], bc["hits"]
        bad = [] if (bc.get("block"), bc.get("verdict")) == (block, "PASS") else [f"not a PASS of {block}"]
        if not isinstance(bc.get("refs_searched"), int) or bc["refs_searched"] < 1:
            bad.append("no committed refs searched")
        if set(scans) != set(TRACKD_ROOTS):
            bad.append(f"scans {sorted(scans)}, not both machines")
        for host, need in TRACKD_ROOTS.items():
            s = scans.get(host) or {}
            roots = s.get("roots") or {}
            for want in need:
                got = [v for r, v in roots.items() if (r.startswith(want) if want.endswith(":") else r.endswith(want))]
                if len(got) != 1 or got[0].get("exists") is not True or not got[0].get("files"):
                    bad.append(f"{host}: root {want} not read")
            if s.get("hits") != sum(1 for h in hits if h.get("host") == host):
                bad.append(f"{host}: {s.get('hits')} scan hits, {sum(1 for h in hits if h.get('host') == host)} listed")
            if unres := [e.get("path") for e in s.get("errors") or [] if e.get("path") not in bc["unreadable_resolved"]]:
                bad.append(f"{host}: unresolved unreadable files {unres[:3]}")
        if bc["unexplained"] or any(h.get("class") == "unexplained" for h in hits) or \
                bc["hits_by_class"].get("unexplained") or sum(bc["hits_by_class"].values()) != len(hits):
            bad.append("unexplained hits, or hit classes that do not add up")
        if bc["unreadable"]:
            bad.append(f"unreadable files {[e.get('path') for e in bc['unreadable']][:3]}")
    except (KeyError, TypeError, AttributeError) as e:
        return [f"malformed report ({e!r})"]
    return bad


def two_block_failures(am: dict, n_off: int, inputs: dict, L1: dict,
                       base: Path) -> tuple[list[str], dict | None, dict | None]:
    """Sol r2 B4 (7.6 (ii)) and review r1 finding 5 / ruling 10, every check on the amendment's own evidence: the
    second block's F1 list complete (3,000 deals x Antes 1-8, engine == replica), its offer share at least 25% and at
    least N_off - 1,220 offered deals; the boss list complete; the block check of 953000-955999 clean evidence on both
    machines (`block_check_failures`); the exact schedule's body hash; its exact M (every block at least 20 screen
    deals) and T (at most 30 h) equal to the amendment's. Returns (failures, the second F1 list, the second boss list); the lists are None when unusable."""
    bad, L2, boss = [], None, None
    try:
        L2 = f1_rows(evidence(am, "f1_list", base))
        if set(L2) != {(d, a) for d in BLOCK_2 for a in range(1, 9)}:
            bad.append("the second block's F1 list is not every deal of 953000-955999 at Antes 1-8")
            L2 = None
    except (Refused, OSError, ValueError, KeyError) as e:
        bad.append(f"second F1 list: {e}")
    try:
        boss = boss_rows(evidence(am, "boss_list", base))
        if set(boss) != set(BLOCK_2) or any(len(v) != 8 for v in boss.values()):
            bad.append("the second block's boss list is not every deal of 953000-955999 at Antes 1-8")
            boss = None
    except (Refused, OSError, ValueError, KeyError) as e:
        bad.append(f"second boss list: {e}")
    try:
        bc = json.loads(evidence(am, "block_check", base).read_text())
        bad += [f"block check: {x}" for x in block_check_failures(bc, f"{BLOCK_2.start}-{BLOCK_2[-1]}")]
    except (Refused, OSError, ValueError) as e:
        bad.append(f"block check: {e}")
    if not re.match(r"\d{4}-\d{2}-\d{2}", str(am.get("logged") or "")):
        bad.append("the amendment is not dated")
    if L2 is not None:
        off2 = offered_list(BLOCK_2, L2)
        if len(off2) / len(BLOCK_2) < OFFER_SHARE_MIN:
            bad.append(f"the second block's offer share {len(off2) / len(BLOCK_2):.4f} is below 25%")
        if len(off2) < n_off - BLOCK_OFFERED:
            bad.append(f"the second block offers {len(off2)} deals, fewer than N_off - {BLOCK_OFFERED}")
    if not bad:
        try:
            rows = chunk_rows(n_off, L1, L2)
        except Refused as e:
            bad.append(str(e))
        else:
            m = sum(len(r["screen"]) for r in rows)
            t = hours(n_off, m, inputs)
            if body_sha256(rows) != am.get("schedule_sha256"):
                bad.append("the amendment's schedule_sha256 is not the exact schedule's body hash")
            if am.get("M") != m or not isinstance(am.get("T"), (int, float)) or \
                    not math.isclose(float(am["T"]), t, rel_tol=1e-9):
                bad.append(f"the amendment's M {am.get('M')} / T {am.get('T')} are not the schedule's exact {m} / {t}")
            if t > COUNCIL_HOURS:
                bad.append(f"T {t:.2f} h exceeds {COUNCIL_HOURS} h")
    return bad, L2, boss
