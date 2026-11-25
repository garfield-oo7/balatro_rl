"""Round 32 Phase 2 scorability checker (amendment A3 v3 item 1; build stage 1 brief deliverable 3).

`scorable(public, hidden, descriptor)` applies the frozen map (`round32_p2_map.rebuild`, draw `round32-p2-A:0`) and
compares each path of `round32_p2_map.EXACT_FIELDS` of the rebuilt state with the captured hidden part
(`round32_capture.split(snapshot)[1]`). `current_round/most_played_poker_hand` is compared only at a shop right after a
Boss, the anchor where A3 item 6 derives it. A missing input (a public path, a descriptor key such as the visit, an
exact hidden field), an unequal exact field, or any other failure to produce a result gives reason "reconstruction
gap"; a state outside the shop shape gives "unsupported"; private history gives "private history". The result goes to
the dispatcher only: no hidden value, no direction or magnitude, and no repair ever reaches the scoring worker.
`mismatch_fields` names the paths.
"""
from __future__ import annotations

import round32_capture as rc
import round32_p2_map as pm

CHECK_SEED = "round32-p2-A:0"     # the exact fields do not depend on the draw (phase2_map.md)
GAP = "reconstruction gap"


def _result(ok: bool, reason: str | None = None, fields=()) -> dict:
    return {"ok": ok, "reason": reason, "mismatch_fields": list(fields)}


def scorable(public: dict, hidden: dict, descriptor: dict) -> dict:
    """{"ok", "reason", "mismatch_fields"} for one state (module docstring)."""
    try:
        rb = pm.rebuild(public, descriptor, CHECK_SEED)
    except pm.Malformed as e:
        return _result(False, GAP, e.fields)
    except pm.Unsupported:
        return _result(False, "unsupported")
    except pm.Unscorable as e:
        return _result(False, str(e.args[0]) if e.args else GAP)
    except Exception as e:  # noqa: BLE001 (A3 item 1: a missing checker result is a reconstruction gap)
        return _result(False, GAP, [f"checker: {type(e).__name__}"])
    tree = hidden.get("tree") if isinstance(hidden, dict) else None
    if not isinstance(tree, dict):
        return _result(False, GAP, ["hidden/tree"])
    got = rc.jsonable(rb.game.to_dict())
    post_boss = pm.post_boss(public)
    bad = []
    for path in pm.EXACT_FIELDS:
        if path in pm.POST_BOSS_ONLY and not post_boss:
            continue
        have, want = rc._get(tree, rc._path(path))
        if not have or rc.canon(want) != rc.canon(rc._get(got, rc._path(path))[1]):
            bad.append(path)
    return _result(False, GAP, bad) if bad else _result(True)
