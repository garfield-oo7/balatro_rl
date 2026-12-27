"""Milestone panel gate, .VALID writer, and frozen 200-deal p>=0.90 confidence probe for v3_synergy_compact.

Usage:
    python notes/decisions/v3/synergy_compact/check_panel_and_probe.py gate PANEL_DIR [--write-valid] [--run v3_synergy_compact]
    python notes/decisions/v3/synergy_compact/check_panel_and_probe.py probe MODEL_ZIP [MODEL_ZIP ...] [--n 200]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / "scripts"
NATIVE_PY = ROOT / "native/python"
if str(NATIVE_PY) not in sys.path:
    sys.path.insert(0, str(NATIVE_PY))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_results(panel_dir: Path) -> dict:
    rj = panel_dir / "results.json"
    if rj.exists():
        return json.loads(rj.read_text())
    gz = panel_dir / "results.json.gz"
    if gz.exists():
        with gzip.open(gz, "rt") as f:
            return json.load(f)
    raise FileNotFoundError(f"Neither results.json nor results.json.gz found in {panel_dir}")


BLOCK_DEALS = {
    "V3_DEV": (1100000, 1101000),
    "V3_CONF_1": (1200000, 1201000),
}


def run_gate(panel_dir: Path, run_prefix: str, write_valid: bool, is_final: bool, block: str = "V3_DEV") -> int:
    panel_dir = panel_dir.resolve()
    pin = json.loads((panel_dir / "v3_eval.json").read_text())
    data = load_results(panel_dir)
    summary = json.loads((panel_dir / "summary.json").read_text())

    lines: list[str] = []
    failures: list[str] = []

    def rec(msg: str) -> None:
        lines.append(msg)
        print(msg)

    rec(f"panel={panel_dir}")
    rec(f"block={pin.get('block')} n={pin.get('n')} arm={pin.get('arm')}")
    if pin.get("block") != block or int(pin.get("n", 0)) != 1000:
        failures.append(f"Expected {block} n=1000, got {pin.get('block')} n={pin.get('n')}")

    # 1. Run ao_check.py
    ao_proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "ao_check.py"), str(panel_dir)],
        capture_output=True, text=True,
    )
    ao_out = (ao_proc.stdout + ao_proc.stderr).strip()
    rec(f"ao_check_rc={ao_proc.returncode} {ao_out}")
    if ao_proc.returncode != 0:
        failures.append(f"ao_check failed (rc={ao_proc.returncode}): {ao_out}")

    # 2. For final.zip V3_DEV panels, also run canonical scripts/panel_valid.py (hard-coded to V3_DEV)
    if is_final and block == "V3_DEV":
        pv_proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "panel_valid.py"), str(panel_dir), "--run", run_prefix],
            capture_output=True, text=True,
        )
        pv_out = (pv_proc.stdout + pv_proc.stderr).strip()
        rec(f"panel_valid_rc={pv_proc.returncode} {pv_out}")
        if pv_proc.returncode != 0:
            failures.append(f"panel_valid failed (rc={pv_proc.returncode}): {pv_out}")

    # 3. Verify model & module SHA-256 pins against artifacts.jsonl
    eng = pin.get("engine") or {}
    rec(f"module_sha256={eng.get('module_sha256')}")
    copies_pin = pin.get("copies") or {}
    expected_copies = [f"{run_prefix}_s1", f"{run_prefix}_s2", f"{run_prefix}_s3"]
    if sorted(copies_pin.keys()) != sorted(expected_copies):
        failures.append(f"Copies mismatch: {sorted(copies_pin.keys())} != {sorted(expected_copies)}")

    for cname in sorted(copies_pin.keys()):
        cinfo = copies_pin[cname]
        mpath = Path(cinfo["model"])
        msha_pin = cinfo["model_sha256"]
        msha_disk = sha256_file(mpath) if mpath.exists() else "MISSING"
        run_dir = mpath.parent.parent if mpath.parent.name == "ckpt" else mpath.parent
        rel_art = f"ckpt/{mpath.name}" if mpath.parent.name == "ckpt" else mpath.name
        ledger_sha = "MISSING"
        art_file = run_dir / "artifacts.jsonl"
        if art_file.exists():
            for row in art_file.read_text().splitlines():
                if not row.strip():
                    continue
                obj = json.loads(row)
                if obj.get("path") == rel_art or obj.get("file") == rel_art:
                    ledger_sha = obj.get("sha256", "MISSING")
        ok_sha = (msha_pin == msha_disk == ledger_sha)
        rec(f"pin[{cname}] model={mpath.name} sha256={msha_pin} disk_match={msha_pin == msha_disk} ledger_match={msha_pin == ledger_sha}")
        if not ok_sha:
            failures.append(f"SHA mismatch for {cname}: pin={msha_pin} disk={msha_disk} ledger={ledger_sha}")

    # 4. Raw results.json per-copy checks (deals, forced_exits, overflows, lost_blind_extra)
    by_copy: dict[str, dict] = {r["agent"]: r for r in data["results"]}

    lo, hi = BLOCK_DEALS[block]
    want_deals = list(range(lo, hi))
    copies_sum = summary.get("copies") or {}
    for cname in sorted(expected_copies):
        rec_copy = by_copy.get(cname) or {}
        game_ends = rec_copy.get("game_end") or []
        rows = rec_copy.get("rows") or []
        blinds = rec_copy.get("blinds") or []
        seeds = sorted(int(g["seed"]) for g in game_ends)
        if seeds != want_deals:
            failures.append(f"{cname}: deals count={len(seeds)} mismatch against {lo}..{hi - 1}")
        cs = copies_sum.get(cname) or {}
        forced = int(cs.get("forced_exits", -1))
        trunc = int(cs.get("truncations", -1))
        dead = int(cs.get("dead_ends", -1))
        masked = int(cs.get("masked_taken", -1))
        ao1 = int(cs.get("ao1_firings", -1))
        jm_ov = int((cs.get("joker_moves") or {}).get("ref_overflow_total", -1))
        hm_ov = int((cs.get("hand_moves") or {}).get("ref_overflow_total", -1))
        jm_cap = int((cs.get("joker_moves") or {}).get("cap_hits_total", -1))
        hm_cap = int((cs.get("hand_moves") or {}).get("cap_hits_total", -1))
        sc_mis = int((cs.get("joker_order") or {}).get("selfcheck_mismatch", -1))
        lbe_vals = [
            b["end_step"] - b["entry_step"] - b["hands_played"] - b["discards_used"]
            for b in blinds if b.get("outcome") == "lost"
        ]
        lbe = (sum(lbe_vals) / len(lbe_vals)) if lbe_vals else 0.0
        rec(
            f"copy[{cname}] games={len(game_ends)} win={cs.get('win_rate', 0)*100:.2f}% "
            f"forced_exits={forced} trunc={trunc} dead={dead} masked={masked} ao1={ao1} "
            f"jm_ref_overflow={jm_ov} hm_ref_overflow={hm_ov} selfcheck_mismatch={sc_mis} "
            f"jm_cap={jm_cap} hm_cap={hm_cap} lost_blind_extra={lbe:.4f}"
        )
        if forced != 0:
            mech_list = rec_copy.get("mech") or []
            bad_deals = [
                rows[i].get("seed") if i < len(rows) else m.get("seed")
                for i, m in enumerate(mech_list) if m.get("forced_exits")
            ]
            failures.append(f"{cname}: forced_exits={forced} > 0 (deals={bad_deals[:10]})")
        for k, v in (("trunc", trunc), ("dead", dead), ("masked", masked), ("ao1", ao1),
                     ("jm_ref_overflow", jm_ov), ("hm_ref_overflow", hm_ov), ("selfcheck_mismatch", sc_mis)):
            if v != 0:
                failures.append(f"{cname}: {k}={v} != 0")

    if failures:
        rec("GATE_RESULT=FAIL")
        for f in failures:
            rec(f"FAILURE: {f}")
        return 1

    rec("GATE_RESULT=PASS")
    if write_valid:
        valid_path = panel_dir.with_name(panel_dir.name + ".VALID")
        valid_path.write_text("\n".join(lines) + "\n")
        print(f"Wrote {valid_path}")
    return 0


def run_probe(models: list[str], n_deals: int) -> int:
    import torch as th
    import native_eval
    import v3_buffer

    env = native_eval.make_env(
        obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
        shop_actions=True, max_steps=1000, reward_mode="v3", shop_visit_cap=30,
        joker_moves=True, tarot_steps=True, hand_moves=True,
    )
    print(f"Frozen confidence probe: V3_DEV deals 1100000..{1100000 + n_deals - 1} ({n_deals} deals/copy, exact FP32 PyTorch)")
    out: dict[str, dict] = {}
    for mp in models:
        p = Path(mp)
        m = v3_buffer.V3MaskablePPO.load(p, device="cpu")
        pol = m.policy
        pol.set_training_mode(False)
        bins = [0, 0, 0, 0]
        greedy_jm = 0
        wins = 0
        for d in range(1100000, 1100000 + n_deals):
            obs, _ = env.reset(seed=d)
            done = False
            info = {}
            while not done:
                mask = env.action_masks()
                ot = {k: th.as_tensor(v).unsqueeze(0) for k, v in obs.items()}
                mt = th.as_tensor(mask, dtype=th.bool).unsqueeze(0)
                with th.no_grad():
                    dist = pol.get_distribution(ot, action_masks=mt)
                    probs = dist.distribution.probs[0]
                    act = int(th.argmax(dist.distribution.logits[0]).item())
                top = (obs["pending"][0] > 0.5) and (obs["hand_pending"][0] > 0.5) and (obs["tarot_pending"][0] <= 0.5)
                if top and int(round(float(obs["move_refs"][0, 0]))) == 1:
                    jm_a = int(round(float(obs["move_refs"][0, 1])))
                    if mask[jm_a]:
                        prob = float(probs[jm_a].item())
                        if prob >= 0.90:
                            bins[3] += 1
                        elif prob >= 0.75:
                            bins[2] += 1
                        elif prob >= 0.50:
                            bins[1] += 1
                        elif prob >= 0.25:
                            bins[0] += 1
                        if act == jm_a:
                            greedy_jm += 1
                obs, _, term, trunc, info = env.step(act)
                done = term or trunc
            if info.get("won"):
                wins += 1
        row = {
            "model": str(p),
            "sha256": sha256_file(p),
            "deals": n_deals,
            "p_025_050": bins[0] / n_deals,
            "p_050_075": bins[1] / n_deals,
            "p_075_090": bins[2] / n_deals,
            "p_ge_090": bins[3] / n_deals,
            "greedy_jm_entries_per_game": greedy_jm / n_deals,
        }
        out[p.parent.name if p.name == "final.zip" else p.parent.parent.name] = row
        print(json.dumps(row))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("panel_dir")
    g.add_argument("--run", default="v3_synergy_compact")
    g.add_argument("--write-valid", action="store_true")
    g.add_argument("--final", action="store_true")
    g.add_argument("--block", default="V3_DEV", choices=sorted(BLOCK_DEALS.keys()))
    pr = sub.add_parser("probe")
    pr.add_argument("models", nargs="+")
    pr.add_argument("--n", type=int, default=200)
    args = ap.parse_args()
    if args.cmd == "gate":
        return run_gate(Path(args.panel_dir), args.run, args.write_valid, args.final, block=args.block)
    return run_probe(args.models, args.n)


if __name__ == "__main__":
    raise SystemExit(main())
