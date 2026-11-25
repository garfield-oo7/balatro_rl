"""shop26 Stage C probe readout (notes/decisions/rust_port/shop26/stageC_prereg.md 4.2, 5.1 (took) and (stayed),
section 6 saved-state check; plan section 4 readout 1).

For a checkpoint, bound to its completed PPO update count, and a lineage: on every AO1-consistent full-board Blueprint
probe path of the frozen probe manifest, P(K's sale row | saved sale observation, mask) x P(Blueprint buy row | saved
post-sale observation, mask), read from the saved observations; the median per copy. Printed beside, never gating:
Blueprint direct buys and sale-funded buys on a free slot, Brainstorm, and log10 of every median; and (`beside`) per
probe state the direct-buy P and F4b's all-sale P(acquire) = P(direct buy) + sum over the saved legal sales of P(sale)
x P(buy the copier after it), on the gate's probe paths, the AO1-excluded probe states of prereg 4.1 (AO1-other-trade,
AO1-blind, AO1-other-target), the probe-block exits with a copier on offer where K did not trade, and the weak-board
fixtures (no target, weak xMult, Mail-In Rebate marked unsupported, rich Baron, AO1-blind).

The saved-state check runs first, every time: `shop26_stage_b.Rebuilt` reproduces each used label's observation sha256,
mask and ordered table, and `sale_reaches_buy` holds for each used sale path; the excluded paths' labels get the same
check; every probe state's saved alternate sales are its legal SellJoker rows and every alternate-sale rebuild
reproduces the saved state (an exit's `s26_exits` hashes) before its sale is stepped; any mismatch stops the readout.
A sale after which the copier cannot be bought is counted by reason, not a failure.

Binding: a milestone file `<run>/ckpt/ppo_<m>_steps.zip` counts the updates of its sidecar's last finished update
(`milestone_callback`: [n_updates, num_timesteps, ...], with the run manifest's anchor and rollout size), cross-checked
against the zip's own counters and the run's `shop_teacher.jsonl` when present; `<run>/final.zip` counts from its own
step counter. The +500k milestone holds the weights after update 195 (code_facts 2).

    python scripts/shop26_probe.py check --lineage s1 [--out-root OUT]
    python scripts/shop26_probe.py probe --model ZIP --lineage s1 [--out-root OUT] [--out JSON]
    python scripts/shop26_probe.py took --lineage s1 [--root ROOT]     # shop26cot_s1's +500k milestone (update 195)
    python scripts/shop26_probe.py stayed --lineage s1 [--root ROOT]   # shop26cot_s1 and shop26cp_s1 final.zip

(took) and (stayed) take no file: `gate_models` reads the lineage's admitted lane artifacts (shop26_stage_c.lane_copy;
Sol code review r1 finding 4). `probe --model` reads any checkpoint, for diagnostics only.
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


def gate_models(gate: str, lineage: str, root=None) -> dict:
    """The (took) and (stayed) inputs: the lineage's admitted lane artifacts, never arbitrary files (Sol code review r1
    finding 4). The OT copy and, for (stayed), its matched P copy must pass `shop26_stage_c.lane_copy` (arm, lineage,
    seed, parent, fresh start, full budget, lane records; run folders under `root`, default the repository), and every
    file read here must be the one the copy's completion record binds by sha256 (r2): the +500k milestone, its sidecar,
    the teacher log, final.zip. The OT teacher log must hold the teacher step of update 195 at parent + 195 x 2,560
    steps (the sidecar's last update), at or before the +500k save, the off row at 196 after it, and no teacher step
    after 195. (took) reads the +500k milestone, bound to update 195 by its sidecar; (stayed) both copies' final.zip,
    bound to the full 391 updates. Runs before any model or Stage B file is read; SystemExit on any failure."""
    import shop26_stage_c as sc
    k = int(lineage[1:])
    ot = sc.lane_copy(f"shop26cot_s{k}+ov2", root)
    anchor, roll, m = ot["anchor"], sc.C1_ROLLOUT, ot["anchor"] + sc.C1_MILESTONE
    log = sc.check_record_file(ot, "shop_teacher.jsonl")         # every file read here is the one the OT lane's
    side = json.loads(sc.check_record_file(ot, f"ckpt/ppo_{m}_steps.json").read_text())   # completion record binds
    rows = {int(r["update"]): r for r in map(json.loads, log.read_text().splitlines())}
    on, off = rows.get(TOOK_UPDATE, {}), rows.get(TOOK_UPDATE + 1, {})
    if (not on or on.get("teacher") == "off" or off.get("teacher") != "off"
            or any(u > TOOK_UPDATE and r.get("teacher") != "off" for u, r in rows.items())):
        raise SystemExit(f"({gate}) {lineage}: {log} does not show the teacher's update-{TOOK_UPDATE} step and its off "
                         f"row at {TOOK_UPDATE + 1}")
    t_on, t_off = anchor + TOOK_UPDATE * roll, anchor + (TOOK_UPDATE + 1) * roll
    if not (int(on["num_timesteps"]) == t_on == int((side.get("updates") or [[0, -1]])[-1][1])
            <= int(side["num_timesteps"]) < int(off["num_timesteps"]) == t_off):
        raise SystemExit(f"({gate}) {lineage}: the teacher's update-{TOOK_UPDATE} step (at {on.get('num_timesteps')}) "
                         f"and its off row at {TOOK_UPDATE + 1} (at {off.get('num_timesteps')}) do not bracket the +500k "
                         f"save (at {side.get('num_timesteps')}, last update {(side.get('updates') or [[None]])[-1][:2]})")
    if gate == "took":
        z = ot["run_dir"] / "ckpt" / f"ppo_{m}_steps.zip"
        if not z.is_file():
            raise SystemExit(f"(took) {lineage}: the +500k milestone {z} is missing")
        sc.check_record_file(ot, f"ckpt/ppo_{m}_steps.zip")
        b = bound_updates(z)
        if (b["source"], b["completed_updates"]) != ("sidecar", TOOK_UPDATE):
            raise SystemExit(f"(took) {lineage}: the +500k milestone holds update {b['completed_updates']}, not "
                             f"{TOOK_UPDATE}")
        return {"model": z, "bound": b}
    p = sc.lane_copy(f"shop26cp_s{k}+ov2", root)
    out = {}
    for name, c in (("", ot), ("p_", p)):
        z = sc.check_record_file(c, "final.zip")
        b = bound_updates(z)
        if (b["source"], b["num_timesteps"], b["completed_updates"]) != ("final", c["final_steps"],
                                                                         sc.C1_FINAL // sc.C1_ROLLOUT):
            raise SystemExit(f"(stayed) {lineage}: {z} is bound to {b}, not the full budget")
        out |= {f"{name}model": z, f"{name}bound": b}
    return out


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


# ------------------------------------------------------------------------------------------------ beside the gate
# Prereg 5.1 "Printed beside, never gating" and section 6 "the alternate-sale rebuilds"; plan 3.6 and section 4
# readouts 1-2. A probe state is one shop decision with a copier on offer:
#   {"source", "name", "lineage", "deal", "copier", "copier_sid", "group", "d", "rebuild",
#    "want": saved identity ({"obs_sha", "mask_true", "table"} or the exit row's {"obs_sha", "mask_sha", "table_sha"}),
#    "alt_sales": the saved legal SellJoker rows (None: an exit, read from the rebuilt table),
#    "k_sale": K's sale row or None, "meta": what is printed with it}


EXCLUDED = ("AO1-other-trade", "AO1-blind", "AO1-other-target")
AO1_FLAGS = ("ao1_same", "live", "same_target")         # the listing's flags behind the status


def ao1_status(x: dict) -> str:
    """A listing firing's place in prereg 4.1's table: the first check it fails, in the table's order (AO1-ranked K
    makes the recorded trade; the copier is live under AO1; its AO1 target is the recorded AO2 target), or "kept"."""
    if not x["ao1_same"]:
        return EXCLUDED[0]
    if not x["live"]:
        return EXCLUDED[1]
    return EXCLUDED[2] if not x["same_target"] else "kept"


def excluded_paths(out_root, lineage: str, listing_path: Path = bank.LISTING) -> list[tuple[dict, list[dict], str]]:
    """The lineage's valid probe firings the AO1-consistent bank leaves out (prereg 4.1), each with its saved labels
    and its status; descriptive only."""
    raw = Path(listing_path).read_bytes()
    if bank.sha256(raw) != bank.LISTING_SHA256:
        raise SystemExit(f"shop26 probe: listing {listing_path} is not the pinned one")
    out = []
    for x in json.loads(raw):
        if x["split"] == "probe" and x["lineage"] == lineage and x["pair_valid"] and x["recorded_in"]:
            status = ao1_status(x)
            if status != "kept":
                row = {k: x[k] for k in ("file", "label_index", "lineage", "deal", "copier", "type", *AO1_FLAGS)}
                out.append((row, bank.firing_labels(row, out_root, "probe", keep_state=True), status))
    return sorted(out, key=lambda t: (t[0]["deal"], t[0]["file"], t[0]["label_index"]))


def firing_state(row: dict, labs: list[dict], source: str, out_root) -> dict:
    """The probe state of a K firing: its first label's saved decision (the exit state before K's first step), with
    that label's saved alternate sales and copier sort id read from its side file. Brainstorm is split by type."""
    import gzip
    lab0 = labs[0]
    side = json.loads(gzip.open(Path(out_root) / row["file"], "rt").read())["labels"][int(row["label_index"])]
    if side["k_step"] != 0 or side["obs_sha"] != lab0["obs_sha"]:
        raise SystemExit(f"shop26 probe: {row['file']}#{row['label_index']} is not the loaded first label")
    return {"source": source, "name": f"{row['file']}#{row['label_index']}", "lineage": row["lineage"],
            "deal": int(row["deal"]), "copier": row["copier"], "copier_sid": int(side["copier_sid"]),
            "group": group_of(row) if row["copier"] == bank.BLUEPRINT else f"brainstorm_{row['type']}",
            "d": lab0["d"], "rebuild": lab0["rebuild"],
            "want": {"obs_sha": lab0["obs_sha"], "mask_true": lab0["mask_true"], "table": lab0["table"]},
            "alt_sales": list(side["alt_sales"]), "k_sale": lab0["row"] if lab0["kind"] == "sale" else None,
            "meta": {k: row[k] for k in AO1_FLAGS if k in row}}


def exit_states(out_root, lineage: str) -> list[dict]:
    """Plan section 4 readout 2's probe-block exits: every recorded exit of the lineage's Kk side files on a probe deal
    with a copier on offer at which K made no trade, one state per copier offered, identified by its `s26_exits` row
    (observation, mask and table saved as hashes only)."""
    import gzip
    lo, hi = bank.DEALS["probe"]
    out = []
    for cell in sorted(Path(out_root).glob("KkAO2_*")):
        side = sorted((cell / "side" / f"shop13c_{lineage}+ov2_KkAO2").glob("*.json.gz"))
        side = [f for f in side if lo <= int(f.name.split(".")[0]) <= hi]
        if not side:
            continue
        res = json.loads((cell / "results.json").read_text())["results"]
        rows = {(int(r["seed"]), int(r["step"])): r for a in res if a["agent"] == f"shop13c_{lineage}+ov2"
                for r in a["s26_exits"]}
        for f in side:
            x = json.loads(gzip.open(f, "rt").read())
            traded = {lab["step"] for lab in x["labels"]}
            for snap in x["snapshots"]:
                d = snap["d"]
                for c in d["areas"]["shop_jokers"]:
                    if c.get("center") not in (bank.BLUEPRINT, bank.BRAINSTORM) or snap["step"] in traded:
                        continue
                    r = rows.get((int(x["deal"]), int(snap["step"])))
                    if r is None:
                        raise SystemExit(f"shop26 probe: {f} step {snap['step']} has no s26_exits row in {cell.name}")
                    full = len(d["areas"]["jokers"]) >= int(d["game"].get("joker_slots", 5))
                    out.append({"source": "exit", "name": f"{f.relative_to(out_root)}@{snap['step']}",
                                "lineage": lineage, "deal": int(x["deal"]), "copier": c["center"],
                                "copier_sid": int(c["sort_id"]),
                                "group": f"{c['center'][2:]}_{'full' if full else 'free'}", "d": d,
                                "rebuild": snap["rebuild"],
                                "want": {k: r[k] for k in ("obs_sha", "mask_sha", "table_sha")}, "alt_sales": None,
                                "k_sale": None,
                                "meta": {"ante": int(d["round_resets"]["ante"]), "dollars": int(d["game"]["dollars"]),
                                         "cost": int(c["costs"]["cost"]), "k_eligible": int(r["k_eligible"]),
                                         "offer_reasons": r["offer_reasons"]}})
    return out


WEAK_BOARDS = bank.ROOT / "tests/fixtures/shop26c/weak_boards.json.gz"


def fixture_states(flags: dict, path: Path = WEAK_BOARDS) -> tuple[list[dict], str]:
    """The weak-board controls (prereg 5.1, under AO1; built by tests/fixtures/shop26c/make_probe_fixtures.py) as probe
    states, and the fixture file's sha256. Their env flags must be the readout's."""
    import gzip
    raw = Path(path).read_bytes()
    out = []
    for b in json.loads(gzip.decompress(raw)):
        if b["flags"] != flags:
            raise SystemExit(f"shop26 probe: weak board {b['name']} was built with flags {b['flags']}, not {flags}")
        out.append({"source": "fixture", "name": b["name"], "lineage": None, "deal": None, "copier": b["copier"],
                    "copier_sid": int(b["copier_sid"]), "group": b["name"], "d": b["d"], "rebuild": b["rebuild"],
                    "want": {k: b[k] for k in ("obs_sha", "mask_true", "table")}, "alt_sales": b["alt_sales"],
                    "k_sale": None, "meta": {k: b[k] for k in ("note", "unsupported", "jokers", "kings", "ao1_targets")}})
    return out, bank.sha256(raw)


def _reproduces(rb, want: dict) -> dict[str, bool]:
    import shop26_stage_b as s26
    mask, table = rb.mask(), s26.table_rows(rb.table())
    out = {"obs": s26.obs_sha(rb.obs) == want["obs_sha"]}
    if "mask_true" in want:
        out.update(mask=np.flatnonzero(mask).tolist() == list(want["mask_true"]),
                   table=json.dumps(table) == json.dumps(want["table"]))
    else:                                             # an exit saved as hashes only (`shop26_stage_b.at_exit`)
        out.update(mask=s26._sha(mask.tobytes()) == want["mask_sha"], table=s26._sha(table) == want["table_sha"])  # noqa: SLF001
    return out


def copier_buy_row(rb, copier_sid: int) -> tuple[int | None, str]:
    """The rebuilt state's BuyCard row of the copier (its shop slot by sort id) when it exists and is legal, else
    (None, reason): "unfunded" (dollars below its cost), "board_full" (no free joker slot), "no_buy_row" (neither,
    yet no row), "buy_row_illegal", "copier_gone" or "left_shop"."""
    import copier_trade_rule as kr
    import rust_shop_state as rs3
    d = rs3.snapshot_of(rb.rw.cache).d
    if d.get("phase") != "shop":
        return None, "left_shop"
    sids = [int(c["sort_id"]) for c in d["areas"]["shop_jokers"]]
    if copier_sid not in sids:
        return None, "copier_gone"
    k = sids.index(copier_sid)
    rows = [i for i, fa in enumerate(rb.table()) if int(fa.action_type) == kr.BUY and fa.entity_target is not None
            and int(fa.entity_target) == k]
    if not rows:
        if int(d["game"]["dollars"]) < int(d["areas"]["shop_jokers"][k]["costs"]["cost"]):
            return None, "unfunded"
        full = len(d["areas"]["jokers"]) >= int(d["game"].get("joker_slots", 5))
        return None, "board_full" if full else "no_buy_row"
    return (rows[0], "") if rb.mask()[rows[0]] else (None, "buy_row_illegal")


def rebuild_sales(flags: dict, st: dict) -> dict:
    """Section 6's alternate-sale rebuilds for one probe state: every rebuild (`shop26_stage_b.Rebuilt`) must reproduce
    the saved decision (else SystemExit), the saved alternate sales must be exactly the legal SellJoker rows of the
    saved table and mask, and each sale is stepped as a scripted step on its own fresh rebuild. A sale after which the
    copier's BuyCard row is missing or illegal is kept with its reason. Returns the pre-sale observation and mask, the
    direct BuyCard row, and per sale the post-sale observation, mask and BuyCard row."""
    import copier_trade_rule as kr
    import shop26_stage_b as s26
    where = f"{st['source']} {st['name']}"

    def fresh():
        rb = s26.Rebuilt(flags, st["d"], st["rebuild"])
        same = _reproduces(rb, st["want"])
        if not all(same.values()):
            raise SystemExit(f"saved-state check: {where} rebuild does not reproduce its saved state {same}")
        return rb

    rb = fresh()
    table, mask = s26.table_rows(rb.table()), rb.mask()
    legal = [k for k, t in enumerate(table) if mask[k] and t[0] == kr.SELL_JOKER]
    alt = legal if st["alt_sales"] is None else [int(k) for k in st["alt_sales"]]
    if alt != legal:
        raise SystemExit(f"saved-state check: {where} alternate sales {alt} are not the legal SellJoker rows {legal}")
    held = [c["center"] for c in st["d"]["areas"]["jokers"]]
    direct_row, direct_reason = copier_buy_row(rb, st["copier_sid"])
    out = {"obs": rb.obs, "mask": mask, "direct_row": direct_row, "direct_reason": direct_reason, "sales": []}
    for s in alt:
        rb = fresh()
        rb.step(s, scripted=True)
        row, reason = copier_buy_row(rb, st["copier_sid"])
        out["sales"].append({"row": s, "sold": held[table[s][1]], "obs": rb.obs, "mask": rb.mask(), "buy_row": row,
                             "reason": reason})
    return out


def alt_sale_check(flags: dict, states: list[dict]) -> tuple[dict, list[dict]]:
    """`rebuild_sales` on every state: the counts (sales whose copier BuyCard row is not reached, by reason) and the
    rebuilt states the all-sale probe reads."""
    import collections
    rebuilt = [rebuild_sales(flags, st) for st in states]
    why = collections.Counter(s["reason"] for r in rebuilt for s in r["sales"] if s["reason"])
    n = sum(len(r["sales"]) for r in rebuilt)
    return ({"states": len(states), "alt_rebuilds": n, "reach_buy": n - sum(why.values()),
             "not_reached": dict(sorted(why.items())), "ok": True}, rebuilt)


def masked_probs(policy, obs: dict, mask: np.ndarray) -> np.ndarray:
    """P(row | obs, mask) under `policy`, normalised in float64 over the legal rows (F4b's `dist`)."""
    import torch as th
    o, _ = policy.obs_to_tensor(obs)
    with th.no_grad():
        lg = policy.get_distribution(o, action_masks=mask[None]).distribution.logits[0].double()
    p = th.exp(lg - th.logsumexp(lg, 0)).numpy()
    p[~mask[:len(p)]] = 0.0
    return p


def acquire(policy, st: dict, rb: dict) -> dict:
    """F4b's one-decision P(acquire) at a probe state: P(direct buy of the copier) + the sum over the legal sales of
    P(that sale) x P(buy the copier after it). `k_term` is K's own sale's term (None without a K sale)."""
    p0 = masked_probs(policy, rb["obs"], rb["mask"])
    p_direct = float(p0[rb["direct_row"]]) if rb["direct_row"] is not None else 0.0
    sales = []
    for s in rb["sales"]:
        p_buy = float(masked_probs(policy, s["obs"], s["mask"])[s["buy_row"]]) if s["buy_row"] is not None else 0.0
        sales.append({"row": s["row"], "sold": s["sold"], "p_sale": float(p0[s["row"]]), "p_buy": p_buy,
                      "reason": s["reason"]})
    p_sales = float(sum(x["p_sale"] * x["p_buy"] for x in sales))
    k = [x["p_sale"] * x["p_buy"] for x in sales if x["row"] == st["k_sale"]]
    return {"p_direct": p_direct, "direct_reason": rb["direct_reason"], "p_sales": p_sales,
            "p_acquire": p_direct + p_sales, "k_term": k[0] if k else None, "sales": sales}


def check_states(flags: dict, out_root, firings: list, excl: list, others: list[dict]) -> dict:
    """Every saved-state check (prereg section 6), before any probe: the gate's probe paths (`saved_state_check`), the
    AO1-excluded paths' labels the same way, and the alternate-sale rebuilds of every probe state (gate paths,
    excluded paths, then `others`: exits where K did not trade, weak boards)."""
    check = saved_state_check(flags, firings)
    excl_check = saved_state_check(flags, [(r, labs) for r, labs, _ in excl])
    states = ([firing_state(r, labs, "probe", out_root) for r, labs in firings]
              + [firing_state(r, labs, status, out_root) for r, labs, status in excl] + others)
    alt_check, rebuilt = alt_sale_check(flags, states)
    return {"firings": firings, "excluded": excl, "states": states, "rebuilt": rebuilt,
            "check": check, "beside_check": {"excluded_labels": excl_check, "alternate_sales": alt_check}}


def checked_states(out_root, lineage: str, listing_path: Path = bank.LISTING) -> dict:
    """`check_states` on a lineage's pinned probe paths, its AO1-excluded paths, its exits and the weak boards."""
    firings = paths(out_root, lineage, listing_path)
    flags = cell_flags(out_root, lineage, [r["file"] for r, _ in firings])
    boards, boards_sha = fixture_states(flags)
    c = check_states(flags, out_root, firings, excluded_paths(out_root, lineage, listing_path),
                     exit_states(out_root, lineage) + boards)
    c["beside_check"]["weak_boards_sha256"] = boards_sha
    return c


def _median(x: list[float]) -> float | None:
    return float(np.median(x)) if x else None


def summarise_beside(recs: list[dict]) -> dict:
    """Per (source, group): n, how many states have no legal route to the copier (P(acquire) 0), and the medians of
    P(acquire), P(direct) and K's path; log10 medians over the states with a route."""
    out = {}
    for key in dict.fromkeys((r["source"], r["group"]) for r in recs):
        rs = [r for r in recs if (r["source"], r["group"]) == key]
        acq = [r["p_acquire"] for r in rs]
        pos = [a for a in acq if a > 0]
        path = [r["p_path"] for r in rs if r["p_path"] is not None]
        out[" ".join(key)] = {"n": len(rs), "no_route": len(acq) - len(pos), "median_p_acquire": _median(acq),
                              "median_log10_p_acquire": _median(np.log10(pos).tolist()),
                              "median_p_direct": _median([r["p_direct"] for r in rs]), "median_p_path": _median(path),
                              "median_log10_p_path": _median(np.log10([p for p in path if p > 0]).tolist())}
    return out


def beside(policy, checked: dict) -> dict:
    """The readouts printed beside the gate, never gating: per probe state K's path probability (firings), the direct
    and all-sale P(acquire); their summary."""
    paths_p = path_probabilities(policy, checked["firings"] + [(r, labs) for r, labs, _ in checked["excluded"]])
    recs = []
    for i, (st, rb) in enumerate(zip(checked["states"], checked["rebuilt"])):
        if i < len(paths_p):                          # the firing states come first, in the same order
            assert (paths_p[i]["deal"], paths_p[i]["copier"]) == (st["deal"], st["copier"]), (i, st["name"])
        recs.append({k: st[k] for k in ("source", "name", "lineage", "deal", "copier", "group", "meta")}
                    | {"p_path": paths_p[i]["p"] if i < len(paths_p) else None} | acquire(policy, st, rb))
    return {"summary": summarise_beside(recs), "states": recs}


def readout(model_zip, lineage: str, out_root, listing_path: Path = bank.LISTING) -> dict:
    """Bind, check the saved states, then probe: the per-copy readout of one checkpoint, and beside it the descriptive
    readouts (`beside`)."""
    from sb3_contrib import MaskablePPO

    import shop_teacher as st
    bound = bound_updates(model_zip)
    checked = checked_states(out_root, lineage, listing_path)
    firings = checked["firings"]
    model = MaskablePPO.load(str(model_zip), device="cpu")
    st.check_spaces(model, bank.stack([lab for _, labs in firings for lab in labs]))
    model.policy.set_training_mode(False)
    rows = path_probabilities(model.policy, firings)
    return {"model": str(model_zip), "model_sha256": hashlib.sha256(Path(model_zip).read_bytes()).hexdigest(),
            "lineage": lineage, "bound": bound, "bank": bank.manifests(listing_path)["sha256"],
            "saved_state_check": checked["check"], "summary": summarise(rows), "paths": rows,
            "beside_check": checked["beside_check"], "beside": beside(model.policy, checked)}


def _g(x) -> str:
    return "-" if x is None else f"{x:.3g}"


def print_beside(line: str, r: dict) -> None:
    c = r["beside_check"]["alternate_sales"]
    print(f"{line} beside the gate (descriptive, never gating); alternate-sale rebuilds {c['alt_rebuilds']} on "
          f"{c['states']} states, {c['reach_buy']} reach the copier's buy, not reached {c['not_reached']}")
    for k, s in r["beside"]["summary"].items():
        print(f"{line} beside {k}: n {s['n']} (no route {s['no_route']}) all-sale P(acquire) median "
              f"{_g(s['median_p_acquire'])} (log10 {_g(s['median_log10_p_acquire'])}), P(direct) median "
              f"{_g(s['median_p_direct'])}, K's path median {_g(s['median_p_path'])} (log10 {_g(s['median_log10_p_path'])})")
    for x in r["beside"]["states"]:
        if x["source"] in ("exit", "fixture"):
            m = x["meta"]
            what = (f"ante {m['ante']} ${m['dollars']} cost {m['cost']} K eligible {m['k_eligible']} {m['offer_reasons']}"
                    if x["source"] == "exit" else f"{' '.join(m['jokers'])}{' UNSUPPORTED' if m['unsupported'] else ''}")
            print(f"{line} beside {x['source']} {x['name']} {x['copier'][2:]} ({what}): P(acquire) {_g(x['p_acquire'])}, "
                  f"P(direct) {_g(x['p_direct'])}{'' if x['direct_reason'] == '' else ' (' + x['direct_reason'] + ')'}, "
                  f"best sale {_g(max((s['p_sale'] * s['p_buy'] for s in x['sales']), default=None))}")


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
        if name == "probe":
            s.add_argument("--model", required=True, help="any checkpoint (diagnostics; never a gate)")
        if name in ("took", "stayed"):
            s.add_argument("--root", default=None, help="the tree holding the lane copies' run folders (default: "
                           "this repository); the gate reads the lineage's admitted OT (and P) artifacts")
    a = p.parse_args()
    listing = Path(a.listing)
    if a.cmd == "check":
        c = checked_states(a.out_root, a.lineage, listing)
        print(json.dumps({"lineage": a.lineage, **c["check"], "beside": c["beside_check"]}))
        return
    gm = gate_models(a.cmd, a.lineage, a.root) if a.cmd in ("took", "stayed") else {"model": a.model}
    r = readout(gm["model"], a.lineage, a.out_root, listing)
    res = {"readout": r}
    line = f"{a.lineage} updates {r['bound']['completed_updates']} ({r['bound']['source']})"
    for g, s in r["summary"].items():
        print(f"{line} {g}: n {s['n']} median P {s['median']} (log10 {s['median_log10']})")
    print_beside(line, r)
    med = r["summary"]["blueprint_sale_full"]["median"]
    if a.cmd == "took":
        if r["bound"]["completed_updates"] != TOOK_UPDATE:
            raise SystemExit(f"(took) reads the checkpoint after update {TOOK_UPDATE}, not {r['bound']['completed_updates']}")
        res["took"] = took_line(med)
        print(f"(took) {a.lineage}: median {med:.6g} >= {TOOK}: {'PASS' if res['took'] else 'FAIL'}")
    if a.cmd == "stayed":
        if r["bound"]["source"] != "final":
            raise SystemExit("(stayed) reads final.zip")
        rp = readout(gm["p_model"], a.lineage, a.out_root, listing)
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
