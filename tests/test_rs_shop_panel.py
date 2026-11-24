"""rust_shop_panel.py: the "+ C" panel driver on jackdaw 0.2.3 (first Rust campaign, plan step 8). Game seeds 796501+
only; the model is shop02_s1 copied into this checkout (runs/ is gitignored, so the model tests skip without it)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3 (py-rust023)")

import rust_shop_panel as panel  # noqa: E402

MODEL = ROOT / "runs" / "shop02_s1" / "final.zip"
needs_model = pytest.mark.skipif(not MODEL.exists(), reason="runs/shop02_s1/final.zip not copied into this checkout")


def test_chunks_cover_the_range_and_merge_back_in_seed_order():
    jobs = [("a", "C", 7, 100, {}), ("b", "A", 2, 100, {})]
    parts = panel.chunk_jobs(jobs, 3)
    assert [(j[2], j[3], t) for j, t in parts if j[0] == "a"] == [(3, 100, "_part0of3"), (2, 103, "_part1of3"), (2, 105, "_part2of3")]
    assert [t for j, t in parts if j[0] == "b"] == ["_part0of2", "_part1of2"]
    res = [{"agent": "a", "arm": "C", "rows": [{"seed": s} for s in r], "events": [{"seed": s} for s in r],
            "hand_events": [], "seconds": 1.0} for r in ([105, 106], [100, 101, 102], [103, 104])]
    m = panel.merge_chunks(res)
    assert len(m) == 1 and [x["seed"] for x in m[0]["rows"]] == list(range(100, 107)) and m[0]["seconds"] == 3.0


def test_agents_resolve_through_the_plain_rows_registry():
    path, flags = panel.agent_row("shop02_s1")
    assert path == "runs/shop02_s1/final.zip" and flags["shop_actions"] and flags["discard_menu"]
    assert panel.agent_row("shop03_s2")[0] == "runs/jackdaw_0.2.3+scoreapi.597d581/shop03_s2/final.zip"
    with pytest.raises(SystemExit):
        panel.agent_row("no_such_agent")


def test_hand_event_wrapper_logs_a_hand_phase_sell_and_changes_nothing():
    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    env = panel.HandEventWrapper(make_env(seed_prefix="FCPANEL", honest_menu=True))
    env.reset(seed=796501)
    rw = run_wrapper_of(env)
    env.unwrapped.live_game.debug_add("j_joker")
    select = [i for i in np.flatnonzero(env.action_masks()) if int(rw.action_table[i].action_type) == 2]   # SelectBlind
    env.step(int(select[0]))                                    # (a random move here may sell the joker: legal too)
    assert rw._phase() == "selecting_hand" and env.events == []  # noqa: SLF001
    sells = [i for i in np.flatnonzero(env.action_masks()) if int(rw.action_table[i].action_type) == panel.SELL_JOKER]
    assert sells, "a held joker can be sold during a blind"
    env.step(int(sells[0]))
    assert len(env.events) == 1 and env.events[0]["action"] == "SellJoker" and env.events[0]["key"] == "j_joker"
    assert env.events[0]["seed"] == 796501 and env.events[0]["phase"] == "selecting_hand"


@needs_model
def test_arm_a_resumes_from_its_checkpoint_and_the_wrapper_is_an_identity(tmp_path):
    import rust_scripted_shop as rss
    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    th = __import__("dataclasses").asdict(rss.THRESHOLDS)
    job = ("shop02_s1", "A", 2, 796511, th)
    first = panel.run_job(job, str(tmp_path / "ck"))
    again = panel.run_job(job, str(tmp_path / "ck"))          # every seed read back from the checkpoint
    assert [r["blinds"] for r in first["rows"]] == [r["blinds"] for r in again["rows"]]
    assert again["events"] == first["events"]
    model = MaskablePPO.load(str(MODEL), device="cpu")          # control: the same games without the wrapper
    env = make_env(**panel.agent_row("shop02_s1")[1])
    bare = [rss.play_seed(env, model, rss.ShopController("A", rss.Thresholds(**th)), s)["blinds"] for s in (796511, 796512)]
    assert bare == [r["blinds"] for r in first["rows"]]


@needs_model
def test_arm_c_records_plus_c_rows_and_arm_a_events(tmp_path):
    import rust_scripted_shop as rss
    th = __import__("dataclasses").asdict(rss.THRESHOLDS)
    res = [panel.run_job(("shop02_s1", arm, 1, 796521, th)) for arm in ("A", "C")]
    assert res[1]["rows"][0]["shop_visits"] >= 1 and res[1]["events"], "shop C acted in the shop"
    out = panel.record(res, th, "test", out=tmp_path / "jackdaw_0.2.3")
    rows = list(csv.DictReader(open(out / "eval_summary.csv")))
    assert [r["agent"] for r in rows] == ["shop02_s1+shopC"] and "jackdaw 0.2.3" in rows[0]["note"]
    assert rf.exists(out / "shop_baseline" / "shop02_s1+ownshop" / "runs.csv")
    per_seed = out / "per_seed.csv"
    with open(per_seed, "a") as f:                              # arm A check: a recorded plain row that differs fails
        f.write(f"shop02_s1,greedy,796521,{res[0]['rows'][0]['blinds'] + 1}\n")
    assert panel.arm_a_check(res, per_seed)


def test_a_cache_from_another_model_engine_or_flags_is_refused_before_any_game(tmp_path, monkeypatch):
    """Sol r2 finding 3: cached games count only for the model zip, engine and flags that played them."""
    import json
    th = {"t": 1}
    monkeypatch.setattr(panel, "agent_row", lambda a: ("runs/x/final.zip", {"shop_actions": True}))
    monkeypatch.setattr(panel, "identity", lambda path, flags, arm="A": {"model_sha256": "new", "engine": {}, "flags": flags})
    for name, ident in (("other_model", {"model_sha256": "old", "engine": {}, "flags": {"shop_actions": True}}),
                        ("unidentified", None)):
        ck = tmp_path / name
        ck.mkdir()
        line = {"thresholds": th, "row": {"seed": 796531}, **({"identity": ident} if ident else {})}
        (ck / "a_A.jsonl").write_text(json.dumps(line) + "\n")
        with pytest.raises(SystemExit, match="another model"):
            panel.run_job(("a", "A", 1, 796531, th), str(ck))
    with pytest.raises(SystemExit, match="different models"):
        panel.merge_chunks([{"agent": "a", "arm": "C", "identity": {"model_sha256": m}, "rows": [], "events": [],
                             "hand_events": [], "seconds": 0.0} for m in ("x", "y")])


def test_a_second_recording_with_no_events_replaces_the_first_ones_files(tmp_path):
    """Sol r2 finding 4: every event file is rewritten on every recording, header-only when the stream is empty."""
    ident = {"model_sha256": "f" * 64, "engine": {}, "flags": {}}
    row = {"seed": 796541, "blinds": 3, "ante": 2, "won": False, "steps": 50, "visits": []}
    first = {"agent": "a", "arm": "A", "model": "m.zip", "identity": ident, "rows": [row], "seconds": 1.0,
             "events": [{"seed": 796541, "action": "Buy"}], "hand_events": [{"seed": 796541, "action": "SellJoker"}],
             **{k: [] for k in (*panel.RECORDER_STREAMS, *panel.AF_STREAMS)}}
    out = tmp_path / "jackdaw_0.2.3"
    panel.record([first], {}, "t", out=out)
    d = out / "shop_baseline" / "a+ownshop"
    assert len(list(csv.DictReader(rf.open_text(d / "hand_events.csv")))) == 1
    panel.record([{**first, "events": [], "hand_events": []}], {}, "t", out=out, overwrite=True)   # shop06: explicit
    for name in ("events.csv", "hand_events.csv", "visits.csv"):
        text = rf.read_bytes(d / name).decode()
        assert text.strip() and list(csv.DictReader(rf.open_text(d / name))) == [], name
    assert '"model_sha256": "fff' in (d / "identity.json").read_text()
