"""shop26 Stage C probe readout (notes/decisions/rust_port/shop26/stageC_prereg.md 4.2, 5.1 (took) and (stayed),
section 6 saved-state check; plan section 4 readout 1).

For a checkpoint, bound to its completed PPO update count, and a lineage: on every AO1-consistent full-board Blueprint
probe path of the frozen probe manifest, P(K's sale row | saved sale observation, mask) x P(Blueprint buy row | saved
post-sale observation, mask), read from the saved observations; the median per copy. Printed beside, never gating:
Blueprint direct buys and sale-funded buys on a free slot, Brainstorm, and log10 of every median.

The saved-state check runs first, every time: `shop26_stage_b.Rebuilt` reproduces each used label's observation sha256,
mask and ordered table, and `sale_reaches_buy` holds for each used sale path; any mismatch stops the readout.

Binding: a milestone file `<run>/ckpt/ppo_<m>_steps.zip` counts the updates of its sidecar's last finished update
(`milestone_callback`: [n_updates, num_timesteps, ...], with the run manifest's anchor and rollout size), cross-checked
against the zip's own counters and the run's `shop_teacher.jsonl` when present; `<run>/final.zip` counts from its own
step counter. The +500k milestone holds the weights after update 195 (code_facts 2).

    python scripts/shop26_probe.py check --lineage s1 [--out-root OUT]
    python scripts/shop26_probe.py probe --model ZIP --lineage s1 [--out-root OUT] [--out JSON]
    python scripts/shop26_probe.py took --model RUN/ckpt/ppo_<parent+500000>_steps.zip --lineage s1
    python scripts/shop26_probe.py stayed --model OT_RUN/final.zip --p-model P_RUN/final.zip --lineage s1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shop26_bank as bank  # noqa: E402

TOOK, STAYED, STAYED_RATIO = 0.05, 0.01, 10.0        # prereg 5.1
TOOK_UPDATE = 195


def bound_updates(zip_path) -> dict:
    """The completed PPO updates whose weights the zip holds (see the module docstring), or SystemExit."""
    z = Path(zip_path)
    data = json.loads(zipfile.ZipFile(z).read("data"))
    ts, n_up = int(data["num_timesteps"]), int(data["_n_updates"])
    run = z.parent.parent if z.parent.name == "ckpt" else z.parent
    man = json.loads((run / "manifest.json").read_text())
    anchor, rollout = man.get("milestone_anchor"), int(man["args"]["n_steps"]) * int(man["args"]["n_envs"])
    if anchor is None:
        raise SystemExit(f"{z}: the run has no milestone anchor (not an --init-from lane)")
    if z.parent.name == "ckpt":
        side = json.loads(z.with_suffix(".json").read_text())
        if not side.get("updates"):
            raise SystemExit(f"{z}: the sidecar lists no finished update")
        last_n, last_ts = (int(x) for x in side["updates"][-1][:2])
        if (int(side["num_timesteps"]) != ts or int(side["anchor"]) != anchor or last_n != n_up
                or (last_ts - anchor) % rollout or not 0 < ts - last_ts <= rollout):
            raise SystemExit(f"{z}: sidecar {side['num_timesteps']}/{side['anchor']}/{side['updates'][-1][:2]} does not "
                             f"bind the zip (num_timesteps {ts}, n_updates {n_up}, anchor {anchor}, rollout {rollout})")
        done, source = (last_ts - anchor) // rollout, "sidecar"
    elif z.name == "final.zip":
        if (ts - anchor) % rollout:
            raise SystemExit(f"{z}: num_timesteps {ts} is not anchor {anchor} + whole rollouts of {rollout}")
        done, source = (ts - anchor) // rollout, "final"
    else:
        raise SystemExit(f"{z}: neither a milestone file under ckpt/ nor final.zip")
    log = run / "shop_teacher.jsonl"
    if log.exists():                                  # the teacher's own clock must agree
        rows = {r["update"]: r for r in map(json.loads, log.read_text().splitlines())}
        r = rows.get(done)
        if done and r is not None and int(r["num_timesteps"]) != anchor + done * rollout:
            raise SystemExit(f"{z}: shop_teacher.jsonl update {done} is at {r['num_timesteps']}, not {anchor + done * rollout}")
    return {"completed_updates": int(done), "num_timesteps": ts, "n_updates": n_up, "anchor": int(anchor),
            "rollout": rollout, "source": source}


def cell_flags(out_root, lineage: str, files: list[str]) -> dict:
    """The env flags of the Kk cells the files come from (each cell's own identity in its results.json)."""
    flags = None
    for cell in sorted({f.split("/")[0] for f in files}):
        res = json.loads(Path(out_root, cell, "results.json").read_text())["results"]
        f = next(a["identity"]["flags"] for a in res if a["agent"] == f"shop13c_{lineage}+ov2")
        if flags is not None and f != flags:
            raise SystemExit(f"shop26 probe: {lineage} cells disagree on flags: {flags} vs {f}")
        flags = f
    return flags


def group_of(row: dict) -> str:
    return ("blueprint_" + row["type"]) if row["copier"] == bank.BLUEPRINT else "brainstorm"


def paths(out_root, lineage: str, listing_path: Path = bank.LISTING) -> list[tuple[dict, list[dict]]]:
    """The pinned probe paths of a lineage: (manifest row, its labels with saved state), the full-board Blueprint
    count equal to the frozen one."""
    m = bank.manifests(listing_path)
    rows = [r for r in m["probe"] if r["lineage"] == lineage]
    out = [(r, bank.firing_labels(r, out_root, "probe", keep_state=True)) for r in rows]
    n_full = sum(group_of(r) == "blueprint_sale_full" for r, _ in out)
    if n_full != bank.FROZEN[lineage][2]:
        raise SystemExit(f"shop26 probe: {lineage} has {n_full} full-board Blueprint paths, frozen {bank.FROZEN[lineage][2]}")
    return out


def saved_state_check(flags: dict, firings: list[tuple[dict, list[dict]]]) -> dict:
    """Prereg section 6: every used label rebuilt reproduces its observation sha256, mask and ordered table; every
    used sale path's rebuilt sale state, stepped through the sale as a scripted step, reaches the saved buy decision."""
    import shop26_stage_b as s26
    n_labels = n_sales = 0
    for row, labs in firings:
        for lab in labs:
            rb = s26.Rebuilt(flags, lab["d"], lab["rebuild"])
            same = (s26.obs_sha(rb.obs) == lab["obs_sha"], np.flatnonzero(rb.mask()).tolist() == list(lab["mask_true"]),
                    json.dumps(s26.table_rows(rb.table())) == json.dumps(lab["table"]))
            if not all(same):
                raise SystemExit(f"saved-state check: {row['file']} k_step {lab['k_step']} (obs, mask, table) = {same}")
            n_labels += 1
        if len(labs) == 2:
            if not s26.sale_reaches_buy(flags, *labs):
                raise SystemExit(f"saved-state check: {row['file']} sale does not reach its buy decision")
            n_sales += 1
    return {"labels": n_labels, "sale_paths": n_sales, "ok": True}


def path_probabilities(policy, firings: list[tuple[dict, list[dict]]]) -> list[dict]:
    """Per path, the product over its labels of P(label row | saved observation, saved mask) under `policy`."""
    import torch as th
    labels = [lab for _, labs in firings for lab in labs]
    data = bank.stack(labels)
    with th.no_grad():
        obs = {k: th.as_tensor(v, device=policy.device) for k, v in data["obs"].items()}
        probs = policy.get_distribution(obs, action_masks=data["mask"]).distribution.probs.cpu().numpy()
    p = probs[np.arange(data["n"]), data["label"]].astype(float)
    out, i = [], 0
    for row, labs in firings:
        steps = p[i:i + len(labs)].tolist()
        i += len(labs)
        out.append({"deal": row["deal"], "copier": row["copier"], "type": row["type"], "group": group_of(row),
                    "steps": steps, "p": float(np.prod(steps))})
    return out


def summarise(rows: list[dict]) -> dict:
    out = {}
    for g in ("blueprint_sale_full", "blueprint_direct", "blueprint_sale_free", "brainstorm"):
        p = [r["p"] for r in rows if r["group"] == g]
        out[g] = {"n": len(p), "median": float(np.median(p)) if p else None,
                  "median_log10": float(np.median(np.log10(p))) if p else None}
    return out


def readout(model_zip, lineage: str, out_root, listing_path: Path = bank.LISTING) -> dict:
    """Bind, check the saved states, then probe: the per-copy readout of one checkpoint."""
    from sb3_contrib import MaskablePPO

    import shop_teacher as st
    bound = bound_updates(model_zip)
    firings = paths(out_root, lineage, listing_path)
    check = saved_state_check(cell_flags(out_root, lineage, [r["file"] for r, _ in firings]), firings)
    model = MaskablePPO.load(str(model_zip), device="cpu")
    st.check_spaces(model, bank.stack([lab for _, labs in firings for lab in labs]))
    model.policy.set_training_mode(False)
    rows = path_probabilities(model.policy, firings)
    return {"model": str(model_zip), "model_sha256": hashlib.sha256(Path(model_zip).read_bytes()).hexdigest(),
            "lineage": lineage, "bound": bound, "bank": bank.manifests(listing_path)["sha256"],
            "saved_state_check": check, "summary": summarise(rows), "paths": rows}


def took_line(median: float) -> bool:
    return median >= TOOK


def stayed_line(median: float, p_median: float) -> bool:
    return median >= STAYED and median >= STAYED_RATIO * p_median


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "probe", "took", "stayed"):
        s = sub.add_parser(name)
        s.add_argument("--lineage", required=True, choices=sorted(bank.FROZEN))
        s.add_argument("--out-root", default=str(bank.DEFAULT_OUT_ROOT))
        s.add_argument("--listing", default=str(bank.LISTING))
        s.add_argument("--out", default=None, help="write the readout(s) as JSON here")
        if name != "check":
            s.add_argument("--model", required=True)
        if name == "stayed":
            s.add_argument("--p-model", required=True, help="the matched P copy's final.zip")
    a = p.parse_args()
    listing = Path(a.listing)
    if a.cmd == "check":
        f = paths(a.out_root, a.lineage, listing)
        res = saved_state_check(cell_flags(a.out_root, a.lineage, [r["file"] for r, _ in f]), f)
        print(json.dumps({"lineage": a.lineage, **res}))
        return
    r = readout(a.model, a.lineage, a.out_root, listing)
    res = {"readout": r}
    line = f"{a.lineage} updates {r['bound']['completed_updates']} ({r['bound']['source']})"
    for g, s in r["summary"].items():
        print(f"{line} {g}: n {s['n']} median P {s['median']} (log10 {s['median_log10']})")
    med = r["summary"]["blueprint_sale_full"]["median"]
    if a.cmd == "took":
        if r["bound"]["completed_updates"] != TOOK_UPDATE:
            raise SystemExit(f"(took) reads the checkpoint after update {TOOK_UPDATE}, not {r['bound']['completed_updates']}")
        res["took"] = took_line(med)
        print(f"(took) {a.lineage}: median {med:.6g} >= {TOOK}: {'PASS' if res['took'] else 'FAIL'}")
    if a.cmd == "stayed":
        if r["bound"]["source"] != "final":
            raise SystemExit("(stayed) reads final.zip")
        rp = readout(a.p_model, a.lineage, a.out_root, listing)
        if rp["bound"]["source"] != "final":
            raise SystemExit("(stayed) compares with the matched P copy's final.zip")
        pm = rp["summary"]["blueprint_sale_full"]["median"]
        res.update(p_readout=rp, stayed=stayed_line(med, pm))
        print(f"(stayed) {a.lineage}: median {med:.6g} >= {STAYED} and >= {STAYED_RATIO} x P's {pm:.6g} "
              f"(P updates {rp['bound']['completed_updates']}): {'PASS' if res['stayed'] else 'FAIL'}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
