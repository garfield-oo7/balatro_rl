"""Fix brief F tools for a Round 32 Phase 1 result JSON (`round32_phase1.py --json`): the table TSV and the row by row
and readout diff of two results.

Usage:
  result_tools.py tsv RESULT.json[.gz] > TABLE.tsv
  result_tools.py diff OLD.json[.gz] NEW.json[.gz] > DIFF.md

`tsv` reproduces the published v1 table (results/phase1_table.tsv) byte for byte from v1's JSON. `diff` compares
every rule and window's status, reason, gate, roster, both E_max ranges, deals, copies, W_1 and certain recurrence;
the K11 share; the estimates; the readout keys. Each readout key is grouped as by-set (its key names a card set or
pack-content set) or other, and every old blank-set key is checked to be conserved: the new keys that replace it sum
to its value."""
from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path

COLS = ("rule", "window", "status", "reason", "gate", "roster", "emax_horizon_lower", "emax_horizon_upper",
        "emax_all_lower", "emax_all_upper", "deals_lower", "deals_upper", "copies_lower", "copies_upper", "w1_lower",
        "w1_upper", "recurrence_certain", "k", "blocked_weight", "census_complete")


def load(p) -> dict:
    p = Path(p)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    return json.loads(raw)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return str(round(v, 4))
    return str(v)


def rows(res: dict) -> list[dict]:
    out = []
    for t in res["table"]:
        for w in t["windows"]:
            out.append({"rule": t["rule"], "window": w["window"], "status": w["status"], "reason": w["reason"],
                        "gate": w["gate"], "roster": w["roster"],
                        "emax_horizon_lower": w["emax_horizon"]["lower"], "emax_horizon_upper": w["emax_horizon"]["upper"],
                        "emax_all_lower": w["emax_all"]["lower"], "emax_all_upper": w["emax_all"]["upper"],
                        "deals_lower": w["deals"]["lower"], "deals_upper": w["deals"]["upper"],
                        "copies_lower": len(w["copies"]["lower"]), "copies_upper": len(w["copies"]["upper"]),
                        "w1_lower": w["w1"]["lower"], "w1_upper": w["w1"]["upper"],
                        "recurrence_certain": w["recurrence"]["certain"], "k": w["k"],
                        "blocked_weight": w["blocked_weight"], "census_complete": w["census_complete"]})
    return out


def tsv(res: dict) -> str:
    lines = ["\t".join(COLS)] + ["\t".join(_cell(r[c]) for c in COLS) for r in rows(res)]
    return "\r\n".join(lines) + "\r\n"                     # csv-module line ends, as v1 was written


# ------------------------------------------------------------------------------------------------ diff
BY_SET = ("offer", "pack", "reroll_shelf")             # readout families keyed by a card set (game_readout)


def _set_slot(metric: str) -> int | None:
    """The index of the set segment in a by-set readout key, None for any other key."""
    p = metric.split(":")
    if p[0] == "offer" and len(p) == 4 and p[1] != "shop_booster":
        return 2
    if p[0] == "pack" and len(p) == 4 and p[2] in ("content", "pick"):
        return 3
    if p[0] == "reroll_shelf" and len(p) == 3:
        return 2
    return None


def _flat(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _flat(v, (*path, str(k)))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _flat(v, (*path, str(i)))
    else:
        yield path, x


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
    return a == b


def readout_maps(res: dict) -> dict[tuple, dict[str, float]]:
    """{(scope, group, ante): {metric: value}} from the readouts' by_ante tables."""
    out = {}
    for scope, sc in res["readouts"].items():
        for grp, g in (sc.get("groups") or {}).items():
            for ante, m in (g.get("by_ante") or {}).items():
                out[(scope, grp, ante)] = m
    return out


def readout_diff(old: dict, new: dict) -> dict:
    """Readout keys added, removed and changed, split by-set vs other, and the blank-set conservation check."""
    o, n = readout_maps(old), readout_maps(new)
    rep = {"by_set": {"removed": 0, "added": 0, "changed": 0}, "other": {"removed": [], "added": [], "changed": []},
           "conservation": {"checked": 0, "failed": []}, "tables": sorted(set(o) ^ set(n))}
    for t in sorted(set(o) & set(n)):
        a, b = o[t], n[t]
        for m in sorted(set(a) | set(b)):
            fam = "by_set" if _set_slot(m) is not None else "other"
            if m not in b:
                kind = "removed"
            elif m not in a:
                kind = "added"
            elif not _same_cell(a[m], b[m]):
                kind = "changed"
            else:
                continue
            if fam == "by_set":
                rep["by_set"][kind] += 1
            else:
                rep["other"][kind].append([*t, m])
        for m in a:                                    # each old blank-set key is the sum of the new keys at its slot
            i = _set_slot(m)
            if i is None or m.split(":")[i] != "":
                continue
            p = m.split(":")
            same = [k for k in b if _set_slot(k) == i and k.split(":")[:i] == p[:i] and k.split(":")[i + 1:] == p[i + 1:]
                    and k not in a]
            got = sum(_num(b[k]) for k in same)
            rep["conservation"]["checked"] += 1
            if not _same(float(got), float(_num(a[m]))):
                rep["conservation"]["failed"].append([*t, m, _num(a[m]), got])
    return rep


def _num(v):
    """A readout cell's count: its `total` ({"per_game", "total"} cells), else the value itself."""
    return v["total"] if isinstance(v, dict) and "total" in v else v


def _same_cell(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    return _same(a, b)


def readouts_outside_by_ante(old: dict, new: dict) -> list[tuple[str, object, object]]:
    """Every readout leaf outside the groups' by_ante tables (r_exits, checked, deals, excluded, omitted, partial,
    games, census_complete, each group's games) that differs."""
    def strip(r):
        r = json.loads(json.dumps(r))
        for sc in r.values():
            for g in (sc.get("groups") or {}).values():
                g.pop("by_ante", None)
        return r
    return deep_diff(strip(old["readouts"]), strip(new["readouts"]), skip=())


def table_diff(old: dict, new: dict) -> list[tuple]:
    a = {(r["rule"], r["window"]): r for r in rows(old)}
    b = {(r["rule"], r["window"]): r for r in rows(new)}
    out = []
    for k in sorted(set(a) | set(b), key=lambda k: (int(k[0][1:]), ("mid", "late", "early").index(k[1]))):
        for c in COLS[2:]:
            x, y = (a.get(k) or {}).get(c), (b.get(k) or {}).get(c)
            if not _same(x, y):
                out.append((*k, c, x, y))
    return out


def deep_diff(old, new, skip=("readouts", "digest", "inputs", "schema", "preview", "code_head", "games", "loaded")) -> list[tuple[str, object, object]]:
    """Every leaf that differs outside `skip` (path, old, new)."""
    fo = {p: v for p, v in _flat({k: v for k, v in old.items() if k not in skip})}
    fn = {p: v for p, v in _flat({k: v for k, v in new.items() if k not in skip})}
    return [("/".join(p), fo.get(p), fn.get(p)) for p in sorted(set(fo) | set(fn)) if not _same(fo.get(p), fn.get(p))]


def main(argv) -> int:
    if argv[:1] == ["tsv"]:
        sys.stdout.write(tsv(load(argv[1])))
        return 0
    if argv[:1] == ["diff"]:
        old, new = load(argv[1]), load(argv[2])
        print(json.dumps({"inputs": [(p, a, b) for p, a, b in deep_diff(old.get("inputs") or {}, new.get("inputs") or {}, skip=())],
                          "table": table_diff(old, new),
                          "leaves_outside_readouts": deep_diff(old, new),
                          "readouts": readout_diff(old, new),
                          "readouts_outside_by_ante": readouts_outside_by_ante(old, new)}, indent=1, default=str))
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
