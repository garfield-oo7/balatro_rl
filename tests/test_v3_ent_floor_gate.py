"""Tests for Sharpened Option A (v3_jm_silu_ent_floor) smart branching gate and launchers."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHERS = ROOT / "notes/decisions/v3/jm_silu_ent_floor/launchers"


def load_gate():
    spec = importlib.util.spec_from_file_location("ent_floor_gate", LAUNCHERS / "gate_200m.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def make_fake_job(tmp_path: Path, wrs, moves, h150s, subs=(0.10, 0.11, 0.12), caps=(0, 0, 0), valid=True, stopped=False):
    batch = "jm_silu_200m_ent020_005"
    run = "v3_entfl_jm200_e020_005"
    eval_dir = tmp_path / f"run/eval/{run}_s1-3_{batch}_dev"
    eval_dir.mkdir(parents=True)
    if valid:
        eval_dir.with_suffix(".VALID").write_text("ok\n")
    log_dir = tmp_path / f"run/logs/{batch}"
    log_dir.mkdir(parents=True)
    if stopped:
        (log_dir / "guard.STOPPED").write_text("STOPPED: fidget\n")

    copies = {}
    for idx, k in enumerate((1, 2, 3)):
        name = f"{run}_s{k}"
        rdir = tmp_path / f"run/runs/jackdaw_1.3.0/{name}"
        rdir.mkdir(parents=True)
        (rdir / "final.zip").write_bytes(b"zip")
        lines = []
        for ts in (148_000_000, 150_000_000, 152_000_000, 196_000_000, 198_000_000, 200_000_000):
            lines.extend([
                "-----------------------------------------",
                f"|    total_timesteps   | {ts}      |",
                f"|    entropy_loss      | {-h150s[idx]:.4f}       |",
                f"|    substep_share     | {subs[idx]:.4f}       |",
                "-----------------------------------------",
            ])
        (log_dir / f"{name}.log").write_text("\n".join(lines) + "\n")
        copies[name] = {
            "games": 1000,
            "win_rate": wrs[idx],
            "joker_moves": {"moves_per_game": moves[idx], "cap_hits_total": caps[idx]},
        }
    summary = {"copies": copies, "pooled": {"win_rate": sum(wrs) / 3.0}}
    return lambda *_a, **_kw: summary


def test_gate_pass_300m(tmp_path):
    gate = load_gate()
    fn = make_fake_job(tmp_path, wrs=(0.44, 0.41, 0.43), moves=(5.1, 4.2, 6.0), h150s=(0.62, 0.58, 0.65))
    out = tmp_path / "gate.json"
    rc = gate.evaluate_gate(tmp_path, out, validated_summary_fn=fn)
    res = json.loads(out.read_text())
    assert rc == 0
    assert res["verdict"] == "PASS_300M"
    assert abs(res["mean_h_150m"] - 0.6167) < 1e-3


def test_gate_fallback_ent010_when_low_entropy_and_38_to_42(tmp_path):
    gate = load_gate()
    fn = make_fake_job(tmp_path, wrs=(0.41, 0.39, 0.40), moves=(5.0, 4.5, 5.2), h150s=(0.22, 0.25, 0.28))
    out = tmp_path / "gate.json"
    rc = gate.evaluate_gate(tmp_path, out, validated_summary_fn=fn)
    res = json.loads(out.read_text())
    assert rc == 2
    assert res["verdict"] == "FALLBACK_ENT010"


def test_gate_stop_when_38_to_42_but_healthy_entropy(tmp_path):
    gate = load_gate()
    fn = make_fake_job(tmp_path, wrs=(0.41, 0.39, 0.40), moves=(5.0, 4.5, 5.2), h150s=(0.60, 0.58, 0.62))
    out = tmp_path / "gate.json"
    rc = gate.evaluate_gate(tmp_path, out, validated_summary_fn=fn)
    assert rc == 1
    assert json.loads(out.read_text())["verdict"] == "STOP"


def test_gate_stop_on_starved_seed(tmp_path):
    gate = load_gate()
    fn = make_fake_job(tmp_path, wrs=(0.46, 0.42, 0.41), moves=(5.0, 0.02, 5.0), h150s=(0.60, 0.60, 0.60))
    out = tmp_path / "gate.json"
    rc = gate.evaluate_gate(tmp_path, out, validated_summary_fn=fn)
    assert rc == 1
    assert json.loads(out.read_text())["verdict"] == "STOP"


def test_gate_stop_on_missing_valid_or_guard_stopped(tmp_path):
    gate = load_gate()
    fn = make_fake_job(tmp_path, wrs=(0.45, 0.45, 0.45), moves=(5.0, 5.0, 5.0), h150s=(0.60, 0.60, 0.60), valid=False)
    out = tmp_path / "gate1.json"
    assert gate.evaluate_gate(tmp_path, out, validated_summary_fn=fn) == 1
    fn2 = make_fake_job(tmp_path / "b", wrs=(0.45, 0.45, 0.45), moves=(5.0, 5.0, 5.0), h150s=(0.60, 0.60, 0.60), stopped=True)
    out2 = tmp_path / "gate2.json"
    assert gate.evaluate_gate(tmp_path / "b", out2, validated_summary_fn=fn2) == 1


def test_batches_tsv_has_three_expected_batches():
    rows = [line.split("\t") for line in (LAUNCHERS / "batches.tsv").read_text().strip().splitlines()]
    assert [r[1] for r in rows] == [
        "jm_silu_200m_ent020_005",
        "jm_silu_300m_ent020_005",
        "jm_silu_200m_ent020_010",
    ]
    assert "--ent-coef 0.020 --ent-final 0.005 --schedule-steps 200000000 --ent-schedule-steps 200000000" in rows[0][5]
    assert "--ent-coef 0.020 --ent-final 0.005 --schedule-steps 300000000 --ent-schedule-steps 300000000" in rows[1][5]
    assert "--ent-coef 0.020 --ent-final 0.010 --schedule-steps 200000000 --ent-schedule-steps 200000000" in rows[2][5]


def test_chain_and_train_batch_astra_blocker_fixes():
    chain = (LAUNCHERS / "chain.sh").read_text()
    train = (LAUNCHERS / "train_batch.sh").read_text()
    # Blocker 1: fresh gate_200m.json required and verdict must match exit code
    assert 'rm -f "$J/gate_200m.json"' in chain
    assert '[ "$grc" -eq 2 ] && [ "$json_verdict" = "FALLBACK_ENT010" ]' in chain
    assert '[ "$grc" -eq 0 ] && [ "$json_verdict" = "PASS_300M" ]' in chain
    # Blocker 2: failed status never treated as success, completed training skips re-train, train_batch refuses overwrite
    assert 'grep -q "eval_rc=0" && [ -f "$eval_valid" ]' in chain
    assert 'all_finals_present "$RUN" "$SEEDS"' in chain
    assert "REFUSING TO OVERWRITE EXISTING RUN OR LOG" in train
