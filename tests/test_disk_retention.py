"""Disk review (17 Nov 2026): checkpoint retention, verified gzip, panel finalize. No training, no games."""
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import finalize_panel as fp  # noqa: E402
import raw_files as rf  # noqa: E402
from train_ppo_baseline import build_parser, ckpt_to_prune  # noqa: E402


def test_keep_all_by_default():
    saves = [50_000 * k for k in range(1, 30)]
    assert ckpt_to_prune(saves, set(saves), 0, 1_000_000, 0) == []


def test_keeps_latest_and_million_milestones():
    saves = [50_000 * k for k in range(1, 45)]                 # 50k .. 2.2M
    gone = set(ckpt_to_prune(saves, set(saves), 2, 1_000_000, 0))
    kept = sorted(set(saves) - gone)
    assert kept == [1_000_000, 2_000_000, 2_150_000, 2_200_000]


def test_incomplete_save_is_never_pruned_or_counted():
    saves = [50_000 * k for k in range(1, 6)]
    complete = set(saves[:-1])                                 # 250k: zip written, sidecar not yet
    gone = ckpt_to_prune(saves, complete, 2, 0, 0)
    assert gone == [50_000, 100_000]                           # newest two complete are 150k, 200k


def test_warm_start_anchor_and_drifting_names():
    anchor = 1_001_472
    saves = [anchor + 50_000 * k for k in range(1, 25)]
    kept = sorted(set(saves) - set(ckpt_to_prune(saves, set(saves), 1, 1_000_000, anchor)))
    assert kept == [anchor + 1_000_000, saves[-1]]
    sb3 = [49_998 * k for k in range(1, 45)]                   # SB3 CheckpointCallback with 6 envs
    kept = sorted(set(sb3) - set(ckpt_to_prune(sb3, set(sb3), 1, 1_000_000, 0)))
    assert kept == [1_049_958, 2_049_918, 2_199_912]           # first save past each million, and the newest


def test_gzip_verified_round_trip_and_deterministic(tmp_path):
    f = tmp_path / "results.json"
    f.write_bytes(b'{"a": 1}' * 1000)
    info = rf.gzip_verified(f)
    assert f.exists() and info["bytes"] == 8000
    assert rf.read_bytes(f) == f.read_bytes()
    first = (tmp_path / "results.json.gz").read_bytes()
    assert rf.gzip_verified(f) == info                         # rerun reuses the matching .gz
    f.unlink()
    assert rf.read_bytes(f) == b'{"a": 1}' * 1000              # falls back to the .gz
    assert gzip.decompress(first) == b'{"a": 1}' * 1000


def test_gzip_verified_refuses_a_mismatched_gz(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_bytes(b"new")
    (tmp_path / "x.jsonl.gz").write_bytes(gzip.compress(b"old"))
    with pytest.raises(FileExistsError):
        rf.gzip_verified(f)


def _panel(tmp_path, seeds):
    out = tmp_path / "panel"
    (out / "ckpt").mkdir(parents=True)
    rows = [{"seed": s} for s in seeds]
    (out / "results.json").write_text(json.dumps({"thresholds": {}, "seed_offset": 100, "n": 3, "results": [
        {"agent": "a", "arm": "A", "rows": rows}]}))
    (out / "ckpt" / "a_A.jsonl").write_text("".join(json.dumps({"row": r}) + "\n" for r in rows))
    return out


def test_finalize_compresses_and_records(tmp_path):
    out = _panel(tmp_path, [100, 101, 102])
    before = {p: p.read_bytes() for p in (out / "results.json", out / "ckpt" / "a_A.jsonl")}
    rec = fp.finalize(out)
    assert set(rec) == {"results.json", "ckpt/a_A.jsonl"}
    for p, b in before.items():
        assert not p.exists() and rf.read_bytes(p) == b
    assert json.loads((out / "finalized.json").read_text()) == rec


def test_finalize_refuses_an_incomplete_panel(tmp_path):
    out = _panel(tmp_path, [100, 102])
    with pytest.raises(SystemExit):
        fp.finalize(out)
    assert (out / "results.json").exists() and not (out / "results.json.gz").exists()


def test_prune_callback_removes_files_in_safe_order(tmp_path):
    from train_ppo_baseline import ckpt_prune_callback
    import zipfile
    for s in (50_000, 100_000, 150_000, 200_000, 250_000):
        with zipfile.ZipFile(tmp_path / f"ppo_{s}_steps.zip", "w") as z:
            z.writestr("data", b"z")
            z.writestr("system_info.txt", b"i")
        if s < 250_000:                                        # 250k: sidecar not written yet
            (tmp_path / f"ppo_{s}_steps.json").write_text("{}")
    cb = ckpt_prune_callback(tmp_path, 2, 0, 0, 50_000, sidecar=True)
    cb.num_timesteps = 250_000
    cb._on_step()
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "ppo_150000_steps.json", "ppo_150000_steps.zip", "ppo_200000_steps.json", "ppo_200000_steps.zip",
        "ppo_250000_steps.zip"]


def test_flags_absent_leave_args_unchanged():
    args = build_parser().parse_args([])
    assert not any(k.startswith("keep_ckpt") for k in vars(args))


def test_partial_zip_is_not_complete_and_keeps_the_good_one(tmp_path):
    import zipfile
    from train_ppo_baseline import ckpt_prune_callback
    with zipfile.ZipFile(tmp_path / "ppo_50000_steps.zip", "w") as z:
        z.writestr("data", b"x" * 1000)
        z.writestr("system_info.txt", b"i")
    good = (tmp_path / "ppo_50000_steps.zip").read_bytes()
    (tmp_path / "ppo_100000_steps.zip").write_bytes(good[:len(good) // 2])   # an interrupted save
    cb = ckpt_prune_callback(tmp_path, 1, 0, 0, 50_000, sidecar=False)
    cb.num_timesteps = 100_000
    cb._on_step()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ppo_100000_steps.zip", "ppo_50000_steps.zip"]


def test_recovery_source_and_named_steps_are_kept():
    anchor = 1_001_472
    saves = [anchor + 50_000 * k for k in range(1, 8)]
    gone = ckpt_to_prune(saves, set(saves), 2, 0, anchor, keep_at=(anchor + 100_000,),
                         protect={anchor + 250_000})
    assert sorted(set(saves) - set(gone)) == [anchor + 100_000, anchor + 250_000, anchor + 300_000, anchor + 350_000]


def test_finalize_resumes_after_an_interruption(tmp_path, monkeypatch):
    out = _panel(tmp_path, [100, 101, 102])
    jsonl = (out / "ckpt" / "a_A.jsonl").read_bytes()
    real = rf.gzip_verified
    calls = []

    def flaky(path):
        calls.append(path)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(path)
    monkeypatch.setattr(fp, "gzip_verified", flaky)
    with pytest.raises(KeyboardInterrupt):
        fp.finalize(out)
    assert not (out / "results.json").exists() and (out / "ckpt" / "a_A.jsonl").exists()
    monkeypatch.setattr(fp, "gzip_verified", real)
    rec = fp.finalize(out)
    assert set(rec) == {"results.json", "ckpt/a_A.jsonl"}
    assert rf.read_bytes(out / "ckpt" / "a_A.jsonl") == jsonl
    assert fp.finalize(out) == rec                             # a finished folder: nothing to do, same record


def test_zip_without_the_last_member_is_not_complete(tmp_path):
    import zipfile
    from train_ppo_baseline import ckpt_complete
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:          # an SB3 save stopped inside policy.pth
        z.writestr("data", b"x")
        z.writestr("policy.pth", b"half")
    assert not ckpt_complete(tmp_path / "a.zip", False)
    with zipfile.ZipFile(tmp_path / "a.zip", "a") as z:
        z.writestr("system_info.txt", b"i")
    assert ckpt_complete(tmp_path / "a.zip", False)


def test_first_save_past_a_threshold_survives_a_resume_gap():
    sb3 = [49_998 * k for k in range(1, 21)] + [1_051_470, 1_101_468, 1_151_466]   # resumed from final.zip
    kept = sorted(set(sb3) - set(ckpt_to_prune(sb3, set(sb3), 1, 1_000_000, 0, keep_at=(500_000,))))
    assert kept == [549_978, 1_051_470, 1_151_466]


def test_v3_cut_ledger_preserves_the_last_recovery(tmp_path):
    import zipfile
    from train_ppo_baseline import ckpt_prune_callback, record_artifact

    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    for step in (8192, 16384):
        stem = f"ppo_{step}_steps"
        with zipfile.ZipFile(ckpt / f"{stem}.zip", "w") as z:
            z.writestr("system_info.txt", b"done")
        (ckpt / f"{stem}.resume.pkl").write_bytes(b"state")
        record_artifact(tmp_path, f"ckpt/{stem}.resume.pkl", tmp_path.name)
        if step == 8192:
            record_artifact(tmp_path, f"ckpt/{stem}.zip", tmp_path.name)

    cb = ckpt_prune_callback(ckpt, 1, 0, 0, 8192, sidecar=False, require_bundle=True)
    cb.num_timesteps = 16384
    cb._on_step()
    assert (ckpt / "ppo_8192_steps.zip").exists() and (ckpt / "ppo_8192_steps.resume.pkl").exists()
