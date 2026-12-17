"""The No-AO baseline smoke's pass predicate (smoke.sh step 4; notes/minimum_tests.md item 2). Run from the job copy
with the job's Python, after the smoke trained, resumed, evaluated and passed ao_check:

    python smoke_check.py RUN_DIR EVAL_DIR --digest SHA256 --jackdaw SHA

PASS needs every line below; exit 0 = PASS, 1 = FAIL. What it reads:
- the run folder: under runs/jackdaw_1.3.0; the recipe without a joker layer or a stop time, with the 15M checkpoint
  kept; the first launch and the resume both on the native route with the pinned v2 digest and jackdaw commit, a clean
  native/ and the module this process loads, which is this job copy's own build (native/python under the cwd);
- artifacts.jsonl: the 49,152-step checkpoint, its resume bundle and final.zip, each matching its newest ledger line;
- deals.jsonl: the first deal of each of the 8 envs is TRAIN1x<i>_0 (the first-deal record the joker layer used to
  write into the manifest, which a run without the layer does not get);
- the evaluation: arm V3 on the native route and the pinned engine, the smoke model, 10 V3_SMOKE deals, no masked
  action, no AO firing, and a joker-order readout with hands in it, its streams complete, and no self-check mismatch,
  no order that raised and no premise_fail (the shortcut's premise held on all 154 live hands of unit 6.4,
  upstream/jackdaw_130/adapter_design.md; a failure there makes the night's headline readout incomplete).
Truncations, dead ends and forced exits are printed, not judged: a 65,536-step policy is not a result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

N_ENVS = 8
N_DEALS = 10                  # V3_SMOKE deals the smoke plays (smoke.sh --n)
BLOCK = "V3_SMOKE"            # the smoke's deal block (smoke.sh --block)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ledger(run: Path) -> dict[str, str]:
    """file -> sha256 of its newest artifacts.jsonl line."""
    out = {}
    for line in (run / "artifacts.jsonl").read_text().splitlines():
        r = json.loads(line)
        out[r["file"]] = r["sha256"]
    return out


def live_engine() -> dict:
    """What this process loads: the digest of the checkout it runs in, the module's jackdaw commit, sha256 and path."""
    sys.path.insert(0, str(Path.cwd() / "scripts"))
    import balatro_native as bn
    import public_view as pv
    from balatro_native import _native
    path = Path(_native.__file__).resolve()
    return {"v2_digest": pv.digest(), "jackdaw_source_commit": bn.JACKDAW_SHA, "module_sha256": sha(path), "path": path}


def checks(run: Path, ev: Path, digest: str, jackdaw: str, live: dict) -> list[tuple[str, bool]]:
    m = json.loads((run / "manifest.json").read_text())
    a = m["args"]
    entries = [m, *m.get("recoveries", [])]
    own = Path.cwd().resolve() / "native" / "python"
    led = ledger(run)
    resets = [json.loads(x) for x in (run / "deals.jsonl").read_text().splitlines()[:N_ENVS]]
    pin = json.loads((ev / "v3_eval.json").read_text())
    s = json.loads((ev / "summary.json").read_text())["pooled"]
    jo = s.get("joker_order") or {}
    out = [
        ("run root runs/jackdaw_1.3.0", run.parent.name == "jackdaw_1.3.0" and run.parent.parent.name == "runs"),
        ("recipe: no joker layer, no stop time, 15M kept, seed 1",
         "joker_layer" not in a and "stop_at" not in a and a.get("keep_ckpt_at") == [15_000_000] and a.get("seed") == 1),
        ("a resume ran (one recovery entry)", len(entries) == 2),
        ("pins: live digest and jackdaw commit", (live["v2_digest"], live["jackdaw_source_commit"]) == (digest, jackdaw)),
        ("loaded module is this job copy's build (native/python under the cwd)", live["path"].is_relative_to(own)),
    ]
    for i, e in enumerate(entries):
        g = e.get("engine") or {}
        out.append((f"manifest entry {i}: native route, digest, jackdaw commit, clean native/, this module",
                    (g.get("route"), g.get("v2_digest"), g.get("jackdaw_source_commit"), g.get("native_dirty"),
                     g.get("module_sha256"), g.get("obs_version")) == ("native", digest, jackdaw, False,
                                                                        live["module_sha256"], "v3")))
    for f in ("ckpt/ppo_49152_steps.zip", "ckpt/ppo_49152_steps.resume.pkl", "final.zip"):
        out.append((f"ledger: {f}", f in led and (run / f).is_file() and led[f] == sha(run / f)))
    out += [
        ("first deals TRAIN1x<i>_0 in deals.jsonl",
         [(r["env"], r["deal"], r["event"]) for r in resets] == [(i, f"TRAIN1x{i}_0", "reset") for i in range(N_ENVS)]),
        (f"evaluation: arm V3, native, pinned engine, joker-order check on, {BLOCK} {N_DEALS}",
         (pin["arm"], pin["route"], pin["engine"]["jackdaw_source_commit"], pin["engine"]["module_sha256"],
          pin["joker_order"]["on"], pin["block"], pin["n"]) == ("V3", "native", jackdaw, live["module_sha256"], True,
                                                                BLOCK, N_DEALS)),
        ("evaluation: the smoke's final.zip, one copy",
         [c["model_sha256"] for c in pin["copies"].values()] == [sha(run / "final.zip")]),
        (f"evaluation: {N_DEALS} games, no masked action, no AO firing",
         (s["games"], s["masked_taken"], s["ao1_firings"]) == (N_DEALS, 0, 0)),
        ("joker-order readout complete: hands > 0, no self-check mismatch, order error or premise_fail",
         bool(jo) and (jo.get("hands") or 0) > 0
         and (jo.get("selfcheck_mismatch"), jo.get("order_errors"), jo.get("premise_fail")) == (0, 0, 0)),
    ]
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("run", type=Path)
    p.add_argument("eval", type=Path)
    p.add_argument("--digest", required=True)
    p.add_argument("--jackdaw", required=True)
    a = p.parse_args()
    res = checks(a.run, a.eval, a.digest, a.jackdaw, live_engine())
    for what, ok in res:
        print(f"{'ok  ' if ok else 'FAIL'} {what}")
    s = json.loads((a.eval / "summary.json").read_text())["pooled"]
    print(f"info: truncations {s['truncations']}, dead ends {s['dead_ends']}, forced exits {s['forced_exits']}, "
          f"wins {s['wins']} of {s['games']}, joker-order hands {(s.get('joker_order') or {}).get('hands')}")
    bad = sum(not ok for _, ok in res)
    print(f"SMOKE CHECK {'PASS' if not bad else f'FAIL ({bad})'}")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
