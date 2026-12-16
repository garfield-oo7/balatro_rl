"""The joker order rules for a finished panel output, one per kind of arm:

- **No-reorder arms** (owner, 16 Dec 2026; AGENTS.md "Joker order: the network learns it"): AO is retired for every
  new arm, baseline and evaluation route; the network orders the jokers itself. `NO_REORDER_ARMS` lists these arms
  (V3, the No-AO baseline's evaluation arm). Their outputs must show no reorder: no AO or AO2 firing row, and no game
  row with an AO firing or a scripted swap (`ao_firings`, `rule_swaps`). An empty `ao_log` is normal
  (`rust_shop_panel.run_job` writes one for every job).
- **AO arms** (the never-drop rule, owner, 22 Nov 2026, now kept for old routes only): an arm with AO (`ao=True`) or
  AO2 (`ao2=True`) in `rust_scripted_shop.ARMS` must show that its reorder ran. AO is worth +0.31 blinds per game
  (lab notebook entry 47). Results trained or evaluated with AO stay as recorded, so this check is unchanged.

This module checks a finished panel output (`rust_shop_panel.py --out OUT`):

    .venvs/py-rust023/bin/python scripts/ao_check.py OUT [OUT ...]

**Reorder event.** One row of the arm's `ao_log` (AO's firing log, `joker_order_rule.FIRING_COLUMNS`) or `ao2_log`
(AO2's copier-board log, `joker_order_rule.AO2_COLUMNS`) with `changed == 1`: the rule played swaps and the board's
joker order after the exit differs from the order before it. `joker_order_rule.fire` logs a row at every shop exit in
scope, no-op firings included (`reason` set, `changed` 0), so a row alone shows only that the rule ran, not that it
reordered anything. An AO2 arm writes both logs (non-copier boards fire AO and log to `ao_log`), so `ao_log` is
required on every job of a checked arm and `ao2_log` is counted when present.

**Failure.** A no-reorder arm fails on any firing row (changed or not) or any game row with `ao_firings` or
`rule_swaps` above zero. Any other arm fails when any of its jobs has no `ao_log` stream, when its jobs hold no firing
rows, or when no row of any of its games changed the order. Counts are summed over the arm's jobs (every training copy).

The CLI checks every arm. `finalize_panel.py` passes `LEGACY_NO_REORDER_ARMS`, the pinned arms without a reorder
that exist only to re-check old results, as the exempt set (tests/test_ao_rule.py pins it).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from raw_files import read_bytes  # noqa: E402

# The arms of rust_scripted_shop.ARMS with neither `ao` nor `ao2`: the arms from before AO (shop07), plus LH (shop07),
# LH2 (shop09) and OH (shop14), which tested a rule without AO. Adding an arm here needs the owner's explicit sign-off (owner, 22 Nov 2026); the test pins
# this exact set.
LEGACY_NO_REORDER_ARMS = frozenset({"A", "B", "C", "D", "C2", "D2", "E2", "C2s", "C3", "AS", "AM", "AR", "AF", "LH",
                                    "LH2", "OH"})
# The no-reorder arms (owner, 16 Dec 2026): checked for the absence of any reorder; tests/test_ao_rule.py pins the set.
NO_REORDER_ARMS = frozenset({"V3"})
REORDER_FLAGS = ("ao", "ao2")
SCRIPTED_ROW_COUNTS = ("ao_firings", "rule_swaps")     # a game row's AO firings and scripted (rule) swaps
LOGS = ("ao_log", "ao2_log")


def reorder_flags(flags: dict) -> bool:
    """An arm's flag dict (rust_scripted_shop.ARMS[arm]) turns on a joker reorder."""
    return any(flags.get(f) for f in REORDER_FLAGS)


def _changed(row: dict) -> bool:
    try:
        return int(row.get("changed") or 0) == 1
    except (TypeError, ValueError):
        return False


def _scripted(row: dict) -> bool:
    """A game row that records an AO firing or a scripted swap (an unreadable count counts as one)."""
    try:
        return any(int(row.get(k) or 0) > 0 for k in SCRIPTED_ROW_COUNTS)
    except (TypeError, ValueError):
        return True


def arm_counts(data: dict) -> dict[str, dict]:
    """Per arm of a results.json: jobs, games, firing rows, reorder events (changed rows), games whose row records an
    AO firing or a scripted swap, and the agents whose job has no `ao_log` stream."""
    out: dict[str, dict] = {}
    for r in data.get("results") or []:
        c = out.setdefault(r.get("arm"), {"jobs": 0, "games": 0, "firings": 0, "events": 0, "scripted_games": 0,
                                          "missing": []})
        c["jobs"] += 1
        c["games"] += len(r.get("rows") or [])
        c["scripted_games"] += sum(_scripted(x) for x in r.get("rows") or [])
        if "ao_log" not in r:
            c["missing"].append(r.get("agent"))
        for name in LOGS:
            rows = r.get(name) or []
            c["firings"] += len(rows)
            c["events"] += sum(_changed(x) for x in rows)
    return out


def failures(data: dict, exempt: frozenset | set = frozenset()) -> list[str]:
    """One line per arm (outside `exempt`) that breaks its rule; empty when every no-reorder arm shows no reorder and
    every other checked arm reordered."""
    bad = []
    for arm, c in sorted(arm_counts(data).items(), key=lambda kv: str(kv[0])):
        if arm in exempt:
            continue
        if arm in NO_REORDER_ARMS:
            if c["firings"] or c["scripted_games"]:
                bad.append(f"arm {arm}: a no-reorder arm (owner, 16 Dec 2026) with {c['firings']} AO firing rows and "
                           f"{c['scripted_games']} games recording AO firings or scripted swaps in {c['games']} games")
        elif c["missing"]:
            bad.append(f"arm {arm}: no ao_log stream in the jobs of {', '.join(map(str, c['missing']))}")
        elif not c["firings"]:
            bad.append(f"arm {arm}: zero AO firing rows in {c['games']} games")
        elif not c["events"]:
            bad.append(f"arm {arm}: {c['firings']} AO firings in {c['games']} games, none changed the joker order")
    return bad


def summary(data: dict, exempt: frozenset | set = frozenset()) -> list[str]:
    """One readable line per arm: its counts, `exempt` for an arm in the exempt set, `no reorder` for a no-reorder
    arm."""
    return [f"{arm}: jobs {c['jobs']}, games {c['games']}, firings {c['firings']}, reorder events {c['events']}"
            + (f", no ao_log in {len(c['missing'])} jobs" if c["missing"] else "")
            + (f", scripted games {c['scripted_games']} (no reorder)" if arm in NO_REORDER_ARMS else "")
            + (" (legacy, exempt)" if arm in exempt else "")
            for arm, c in sorted(arm_counts(data).items(), key=lambda kv: str(kv[0]))]


def refuse(data: dict, label: str, exempt: frozenset | set = frozenset()) -> None:
    """SystemExit naming every arm that breaks its rule."""
    bad = failures(data, exempt)
    if bad:
        raise SystemExit(f"{label}: joker order rule broken (AO arms must reorder, owner 22 Nov 2026; no-reorder arms "
                         f"must not, owner 16 Dec 2026); an exception needs the owner's sign-off:\n  " + "\n  ".join(bad))


def read_results(out: Path) -> dict:
    """OUT/results.json or its finalized results.json.gz."""
    return json.loads(read_bytes(Path(out) / "results.json"))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", nargs="+", type=Path, help="panel --out folders (results.json or results.json.gz)")
    a = p.parse_args()
    rc = 0
    for out in a.out:
        data = read_results(out)
        bad = failures(data)
        print(f"{out}: {'FAIL' if bad else 'PASS'}")
        for line in summary(data) + bad:
            print(f"  {line}")
        rc |= bool(bad)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
