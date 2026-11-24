"""shop26 Stage C: the AO1-consistent copier bank (notes/decisions/rust_port/shop26/stageC_prereg.md section 4.1;
stageC/freeze_receipt.md section 1). Read-only on the Kk side files.

The fit and probe manifests are derived from the committed AO1 K re-rank listing with the frozen rule of
`stageC/facts/scripts/bank_manifest.py` (moved here unchanged), byte for byte; the listing and both manifests must hash
to the receipt's sha256s and every lineage must meet the floors, or the bank refuses. Labels then load from the Kk side
files under an out root (`<out>/KkAO2_{tranche,rest}/side/shop13c_sK+ov2_KkAO2/<deal>.json.gz`): each firing's label
group is checked against its manifest row and Stage B's `label_ok`, every observation is rebuilt from its saved lists
and its sha256 recomputed, and the label row must be in its saved full mask of 640 rows.

    python scripts/shop26_bank.py derive --out DIR           # write both manifests, check the pins and floors
    python scripts/shop26_bank.py check --out-root OUT       # also load every label of both splits, print counts
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
LISTING = ROOT / "notes/decisions/rust_port/shop26/stageC/facts/out/ao1_k_rerank_list.json"
LISTING_SHA256 = "27c9887a97fa7bea5a414aef35632fe011afe3f1c76a9bc533407e6f699afc80"
MANIFEST_SHA256 = {"fit": "1e30f81ce729f756cf684e16ba49a799e64392e44664e5c5f97fb01ec6dfe4c4",
                   "probe": "9d7c85f185bc87b3f33a9be17cc4a4123e788d00cf01f378a2f55de66970da19"}
#: per lineage, Blueprint: fitting trades, full-board pairs (fit), full-board probe paths (receipt section 1)
FROZEN = {"s1": (77, 58, 21), "s2": (95, 79, 24), "s3": (94, 83, 28)}
FLOORS = (40, 20, 10)                                 # prereg 4.1, plan 3.6
DEALS = {"fit": (922000, 925499), "probe": (925500, 926999)}
MASK_LEN = 640
BLUEPRINT, BRAINSTORM = "j_blueprint", "j_brainstorm"
DEFAULT_OUT_ROOT = Path.home() / "personal_projects/balatro_rl/jobs/shop26/run/out"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def derive(listing: list[dict]) -> dict[str, bytes]:
    """The frozen rule (bank_manifest.py): keep the AO1-consistent firings, split them, sort by (lineage, deal, file,
    label_index), and serialise as json.dump(rows, indent=0, sort_keys=True) does."""
    keep = [x for x in listing if x["pair_valid"] and x["recorded_in"] and x["ao1_same"] and x["live"] and x["same_target"]]
    out = {}
    for split in ("fit", "probe"):
        rows = sorted(({"file": x["file"], "label_index": x["label_index"], "lineage": x["lineage"], "deal": x["deal"],
                        "copier": x["copier"], "type": x["type"]} for x in keep if x["split"] == split),
                      key=lambda r: (r["lineage"], r["deal"], r["file"], r["label_index"]))
        out[split] = json.dumps(rows, indent=0, sort_keys=True).encode()
    return out


def blueprint_counts(fit: list[dict], probe: list[dict]) -> dict[str, tuple[int, int, int]]:
    """Per lineage: Blueprint fitting trades, full-board fitting pairs, full-board probe paths."""
    c = collections.Counter()
    for split, rows in (("fit", fit), ("probe", probe)):
        for r in rows:
            if r["copier"] == BLUEPRINT:
                c[(r["lineage"], split, "all")] += 1
                c[(r["lineage"], split, r["type"])] += 1
    return {lin: (c[(lin, "fit", "all")], c[(lin, "fit", "sale_full")], c[(lin, "probe", "sale_full")]) for lin in FROZEN}


def manifests(listing_path: Path = LISTING) -> dict[str, list[dict]]:
    """The pinned entry: the listing's sha256, both derived manifests' sha256s, the frozen counts and the floors, or
    SystemExit. Returns {"fit": rows, "probe": rows, "sha256": {...}}."""
    raw = Path(listing_path).read_bytes()
    if sha256(raw) != LISTING_SHA256:
        raise SystemExit(f"shop26 bank: listing {listing_path} sha256 {sha256(raw)} != pinned {LISTING_SHA256}")
    out = derive(json.loads(raw))
    for split, b in out.items():
        if sha256(b) != MANIFEST_SHA256[split]:
            raise SystemExit(f"shop26 bank: derived {split} manifest sha256 {sha256(b)} != pinned {MANIFEST_SHA256[split]}")
    rows = {split: json.loads(b) for split, b in out.items()}
    got = blueprint_counts(rows["fit"], rows["probe"])
    for lin, want in FROZEN.items():
        if got[lin] != want:
            raise SystemExit(f"shop26 bank: {lin} Blueprint counts {got[lin]} != frozen {want}")
        short = [f"{n} {v} < {f}" for n, v, f in zip(("fitting trades", "full-board pairs", "probe paths"), got[lin], FLOORS)
                 if v < f]
        if short:
            raise SystemExit(f"shop26 bank: {lin} misses a floor: {', '.join(short)}")
    return {**rows, "sha256": {"listing": LISTING_SHA256, **MANIFEST_SHA256}}


def obs_arrays(lists: dict) -> dict[str, np.ndarray]:
    return {k: np.asarray(v["data"], dtype=v["dtype"]) for k, v in lists.items()}


def firing_type(lab0: dict) -> str:
    """As the listing defines it (ao1_k_rerank.py): direct, else sale_full when the exit board is full, else sale_free."""
    if lab0["direct"]:
        return "direct"
    d = lab0["d"]
    return "sale_full" if len(d["areas"]["jokers"]) >= int(d["game"].get("joker_slots", 5)) else "sale_free"


def firing_labels(row: dict, out_root: Path, split: str, keep_state: bool = False) -> list[dict]:
    """One manifest row's label group from its side file, checked: the file names the deal and lineage, the label at
    `label_index` opens the group (k_step 0), the group is [buy] (direct) or [sale, buy] in k_step order, all flagged
    valid, of the row's copier and type, each passing Stage B's `label_ok`, each observation's recomputed sha256
    equal to its saved one, each row in its saved mask of MASK_LEN rows. `keep_state` keeps `d`, `rebuild`, `table`,
    `mask_true`, `alt_sales` and `copier_sid` (the probe's saved-state check and all-sale probe)."""
    import shop26_stage_b as s26
    lo, hi = DEALS[split]
    deal = int(row["deal"])
    where = f"{row['file']}#{row['label_index']}"
    if not lo <= deal <= hi:
        raise SystemExit(f"shop26 bank: {where} deal {deal} is outside the {split} block {DEALS[split]}")
    path = Path(out_root) / row["file"]
    if f"shop13c_{row['lineage']}+ov2_KkAO2" != path.parent.name or path.name != f"{deal}.json.gz":
        raise SystemExit(f"shop26 bank: {where} path does not name lineage {row['lineage']} and deal {deal}")
    side = json.loads(gzip.open(path, "rt").read())
    labs = side["labels"]
    first = labs[int(row["label_index"])]
    group = sorted((x for x in labs if x["step"] == first["step"]), key=lambda x: x["k_step"])
    want = ["buy"] if row["type"] == "direct" else ["sale", "buy"]
    if (int(side["deal"]) != deal or first["k_step"] != 0 or [x["kind"] for x in group] != want
            or [x["k_step"] for x in group] != list(range(len(want)))):
        raise SystemExit(f"shop26 bank: {where} label group {[x['kind'] for x in group]} does not match type {row['type']}")
    out = []
    for lab in group:
        if (int(lab["pair_valid"]) != 1 or lab["copier_key"] != row["copier"] or firing_type(first) != row["type"]
                or not s26.label_ok(lab)):
            raise SystemExit(f"shop26 bank: {where} k_step {lab['k_step']} fails its label checks")
        obs = obs_arrays(lab["obs"])
        if s26.obs_sha(obs) != lab["obs_sha"]:
            raise SystemExit(f"shop26 bank: {where} k_step {lab['k_step']} observation sha256 differs from its saved one")
        if int(lab["mask_len"]) != MASK_LEN or int(lab["row"]) not in lab["mask_true"] or max(lab["mask_true"]) >= MASK_LEN:
            raise SystemExit(f"shop26 bank: {where} k_step {lab['k_step']} row or mask fails (mask_len {lab['mask_len']})")
        mask = np.zeros(MASK_LEN, dtype=bool)
        mask[lab["mask_true"]] = True
        rec = {"obs": obs, "mask": mask, "row": int(lab["row"]), "kind": lab["kind"],
               "dtype": "direct" if row["type"] == "direct" else lab["kind"], "copier": row["copier"],
               "type": row["type"], "ante": int(lab["d"]["round_resets"]["ante"]), "deal": deal,
               "lineage": row["lineage"], "file": row["file"], "label_index": int(row["label_index"]),
               "k_step": int(lab["k_step"]), "obs_sha": lab["obs_sha"]}
        if keep_state:
            rec.update(d=lab["d"], rebuild=lab["rebuild"], table=lab["table"], mask_true=list(lab["mask_true"]),
                       alt_sales=list(lab["alt_sales"]), copier_sid=int(lab["copier_sid"]))
        out.append(rec)
    return out


def stack(labels: list[dict]) -> dict:
    """The teacher's arrays: obs (key -> (n, ...)), mask (n, MASK_LEN), label, kind, dtype, copier, ante, deal."""
    if not labels:
        raise SystemExit("shop26 bank: no labels")
    keys = sorted(labels[0]["obs"])
    return {"obs": {k: np.stack([x["obs"][k] for x in labels]) for k in keys},
            "mask": np.stack([x["mask"] for x in labels]),
            "label": np.array([x["row"] for x in labels], dtype=np.int64),
            **{f: np.array([x[f] for x in labels]) for f in ("kind", "dtype", "copier", "ante", "deal")},
            "n": len(labels)}


def labels_digest(labels: list[dict]) -> str:
    """sha256 over each loaded label's (file, label_index, k_step, kind, row, obs sha256), in load order."""
    body = [[x["file"], x["label_index"], x["k_step"], x["kind"], x["row"], x["obs_sha"]] for x in labels]
    return sha256(json.dumps(body, separators=(",", ":")).encode())


def load(out_root, lineage: str, split: str = "fit", listing_path: Path = LISTING, keep_state: bool = False) -> dict:
    """The pinned bank of one lineage and split: `manifests` (pins, counts, floors), then every row's labels from
    `out_root` (`firing_labels`). Returns {"rows", "labels", "sha256", "digest"}."""
    if lineage not in FROZEN or split not in DEALS:
        raise SystemExit(f"shop26 bank: lineage {lineage!r} / split {split!r} unknown")
    m = manifests(listing_path)
    rows = [r for r in m[split] if r["lineage"] == lineage]
    labels = [lab for r in rows for lab in firing_labels(r, out_root, split, keep_state)]
    return {"rows": rows, "labels": labels, "sha256": m["sha256"], "digest": labels_digest(labels)}


def summary(labels: list[dict]) -> dict:
    c = collections.Counter((x["copier"], x["kind"]) for x in labels)
    return {"labels": len(labels), **{f"{k[2:]}_{kind}": v for (k, kind), v in sorted(c.items())}}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("derive")
    d.add_argument("--out", required=True)
    d.add_argument("--listing", default=str(LISTING))
    c = sub.add_parser("check")
    c.add_argument("--out-root", default=str(DEFAULT_OUT_ROOT))
    c.add_argument("--listing", default=str(LISTING))
    args = p.parse_args()
    m = manifests(Path(args.listing))
    if args.cmd == "derive":
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for split, b in derive(json.loads(Path(args.listing).read_bytes())).items():
            (out / f"bank_{split}_manifest.json").write_bytes(b)
            print(split, len(m[split]), sha256(b))
    else:
        for lin in FROZEN:
            for split in DEALS:
                b = load(args.out_root, lin, split, Path(args.listing))
                print(lin, split, json.dumps({"firings": len(b["rows"]), **summary(b["labels"]), "digest": b["digest"]}))
    print("blueprint (fitting trades, full-board pairs, probe paths):", blueprint_counts(m["fit"], m["probe"]))
    print("BANK PINS AND FLOORS HOLD")


if __name__ == "__main__":
    main()
