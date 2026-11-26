"""shop06 G1: the per-blind recorder (scripts/blind_recorder.py) and its panel plumbing (rust_shop_panel.py).
notes/decisions/shop06_plan.md section 2 (gates 1-4) and section 4 step 1 (provenance). Game seeds 796xxx only.

Model tests use shop04c_s1 when its final.zip is in runs/ (the Mac), else shop02_s1; they skip without either.
The oracle: a wrapper ABOVE the recorder keeps, after the reset and after every step, a fresh
`game.to_dict()` (jackdaw's decoded snapshot), the phase, the step's action type and its info. Every recorded field is
checked against the oracle's snapshot of the step it claims to come from (gate 4), including the boundary cases:
a beaten Boss (the ante has already moved on at the end step, so the identity must be the entry's), CashOut (resets
hands, discards and chips: the recorded end values are the pre-CashOut ones), a loss on the last hand, truncation by
the step cap in a shop and in a blind, and a dead end in a blind and in a shop.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import gymnasium as gym
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("jackdaw.env.action_space", reason="needs jackdaw 0.2.3")

import blind_recorder as br  # noqa: E402
import rust_shop_panel as panel  # noqa: E402

MODELS = [("shop04c_s1", ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / "shop04c_s1" / "final.zip")]   # the pass's model only
DEALS = list(range(796601, 796611))                 # the plan's ten traced non-panel games


@pytest.fixture(scope="module")
def trained():
    hit = next(((a, p) for a, p in MODELS if p.exists()), None)
    if hit is None:
        pytest.skip("no shop04c_s1 model in runs/")
    from sb3_contrib import MaskablePPO
    return MaskablePPO.load(str(hit[1]), device="cpu"), panel.agent_row(hit[0])[1]


class Oracle(gym.Wrapper):
    """Above the recorder: (step, phase, json snapshot, action type, info, term, trunc) after reset and every step."""

    def __init__(self, env):
        super().__init__(env)
        self.log: list[dict] = []

    def action_masks(self):
        return self.env.action_masks()

    def _read(self, t, info, term, trunc):
        from balatro_wrappers import run_wrapper_of
        rw = run_wrapper_of(self.env)
        d = rw.cache.game.to_dict()                 # a fresh decoded snapshot, not the recorder's memo
        self.log.append({"step": len(self.log), "phase": rw._phase(), "d": d, "type": t, "info": dict(info),  # noqa: SLF001
                         "term": term, "trunc": trunc})

    def reset(self, **kw):
        out = self.env.reset(**kw)
        self.log = []
        self._read(None, {}, False, False)
        return out

    def step(self, action):
        from balatro_wrappers import run_wrapper_of
        table = run_wrapper_of(self.env).action_table
        t = int(table[int(action)].action_type) if int(action) < len(table) else -1
        obs, r, term, trunc, info = self.env.step(action)
        self._read(t, info, term, trunc)
        return obs, r, term, trunc, info


def stack(flags: dict, recorder: bool = True, oracle: bool = False, **env_kw):
    from crash_capture import CrashCaptureWrapper
    from evaluate import make_env
    inner = CrashCaptureWrapper(make_env(**{**flags, **env_kw}), source="test_shop06_recorder")
    rec = br.BlindRecorder(inner) if recorder else None
    env = rec or inner
    orc = Oracle(env) if oracle else None
    return panel.HandEventWrapper(orc or env), rec, orc


def play(model, env, seed: int, arm: str = "A"):
    import rust_scripted_shop as rss
    ev, trace = [], []
    env.events = []
    row = rss.play_seed(env, model, rss.ShopController(arm), seed, ev, trace=trace)
    return row, ev, list(env.events), trace


# ------------------------------------------------------------------------------------------------ gate 1 (trace)
def test_recorder_on_and_off_play_the_same_ten_games(trained):
    import test_rs_support  # noqa: F401
    model, flags = trained
    on, rec, _ = stack(flags)
    off, _, _ = stack(flags, recorder=False)
    for seed in DEALS:
        a = play(model, on, seed)
        b = play(model, off, seed)
        assert a[3] == b[3], f"{seed}: (step, action, state hash) traces differ"
        assert a[0] == b[0] and a[1] == b[1] and a[2] == b[2], seed
        assert rec.blinds and rec.game_end, seed


# ------------------------------------------------------------------------------------------------ gates 2-4 (oracle)
@pytest.fixture(scope="module")
def recorded(trained):
    model, flags = trained
    env, rec, orc = stack(flags, oracle=True)
    games = []
    for seed in DEALS[:6]:
        row, _, _, _ = play(model, env, seed)
        games.append({"seed": seed, "row": row, **rec.streams(), "log": list(orc.log)})
    return games


def _d(log, step):
    e = log[step]
    assert e["step"] == step
    return e["d"]


def test_one_row_per_blind_entered_with_the_entry_identity(recorded):
    for g in recorded:
        log, rows = g["log"], g["blinds"]
        entries = [e["step"] for e in log[1:] if e["phase"] == "selecting_hand" and log[e["step"] - 1]["phase"] != "selecting_hand"]
        assert [r["entry_step"] for r in rows] == entries, g["seed"]
        assert [r["blind_no"] for r in rows] == list(range(1, len(rows) + 1))
        for r in rows:
            d = _d(log, r["entry_step"])
            assert r["ante"] == int(d["round_resets"]["ante"]) and r["slot"] == d["game"]["blind_on_deck"]
            assert r["blind_index"] == 3 * (r["ante"] - 1) + {"Small": 1, "Big": 2, "Boss": 3}[r["slot"]]
            assert (r["blind_key"], r["boss"], r["target"]) == (d["blind"]["key"], d["blind"]["boss"], d["blind"]["chips"])
            assert r["boss"] == (r["slot"] == "Boss")
            assert (r["entry_dollars"], r["entry_hands_left"], r["entry_discards_left"]) == (
                d["game"]["dollars"], d["current_round"]["hands_left"], d["current_round"]["discards_left"])
            assert json.loads(r["entry_board"]) == json.loads(br._dump(br.board(d)))     # noqa: SLF001
            assert [x["key"] for x in json.loads(r["entry_board"])] == [c["center"] for c in d["areas"]["jokers"]]


def test_end_values_come_from_the_ending_step_before_cashout(recorded):
    cashout_differs = boss_moved = 0
    for g in recorded:
        log = g["log"]
        for r in g["blinds"]:
            d = _d(log, r["end_step"])
            cr = d["current_round"]
            assert (r["chips"], r["hands_played"], r["hands_left"], r["discards_used"], r["discards_left"], r["dollars_end"]) == (
                d["game"]["chips"], cr["hands_played"], cr["hands_left"], cr["discards_used"], cr["discards_left"], d["game"]["dollars"])
            assert r["end_phase"] == log[r["end_step"]]["phase"]
            assert [x["key"] for x in json.loads(r["end_board"])] == [c["center"] for c in d["areas"]["jokers"]]
            if r["outcome"] != "beaten":
                continue
            cash = next((e for e in log[r["end_step"] + 1:] if e["type"] == 4), None)          # the CashOut step
            if cash is not None:
                c2 = cash["d"]
                cashout_differs += int(c2["game"]["chips"] != r["chips"] or c2["current_round"]["hands_left"] != r["hands_left"])
            if r["slot"] == "Boss" and r["ante"] < 8:
                assert int(d["round_resets"]["ante"]) == r["ante"] + 1       # the latched identity was needed
                boss_moved += 1
    assert cashout_differs > 0, "no blind showed CashOut changing the recorded values (pre-CashOut not exercised)"
    assert boss_moved > 0, "no Boss beaten in these deals"


def test_outcomes_match_the_wrappers_blind_count_and_the_game_end(recorded):
    for g in recorded:
        rows, row, log = g["blinds"], g["row"], g["log"]
        beaten = [r for r in rows if r["outcome"] == "beaten"]
        assert len(beaten) == row["blinds"], g["seed"]
        assert all(r["outcome"] == "beaten" for r in rows[:-1])
        end = g["game_end"]
        assert len(end) == 1 and end[0]["keys"] == row["jokers_at_end"], g["seed"]           # gate 3 (keys only)
        if row["won"]:
            assert end[0]["outcome"] == "won"
        elif row["dead_end"]:
            assert end[0]["outcome"] == "dead_end"
        else:
            assert end[0]["outcome"] in ("lost", "truncated")
        if row["won"]:
            assert rows[-1]["blind_index"] == 24 and rows[-1]["outcome"] == "beaten"
        if end[0]["outcome"] == "lost":
            last = rows[-1]
            assert last["outcome"] == "lost" and last["end_step"] == end[0]["steps"] and last["hands_left"] == 0
            assert log[-1]["phase"] == "game_over" and end[0]["blind_open"] == 1


def test_one_hand_row_per_play_with_the_engines_last_score(recorded):
    for g in recorded:
        log = g["log"]
        plays = [e["step"] for e in log if e["type"] == 0]
        assert [h["step"] for h in g["hands"]] == plays, g["seed"]
        for h in g["hands"]:
            ls = log[h["step"]]["d"]["sim"]["last_score"]
            assert h["null"] == int(ls is None)
            if ls is not None:
                assert (h["hand_type"], h["chips"], h["mult"], h["total"], h["debuffed"]) == (
                    ls["hand_type"], ls["chips"], ls["mult"], ls["total"], ls["debuffed"])
            blind = next(r for r in g["blinds"] if r["entry_step"] < h["step"] <= r["end_step"])
            assert (h["blind_no"], h["ante"], h["slot"]) == (blind["blind_no"], blind["ante"], blind["slot"])


# ------------------------------------------------------------------------------------------------ boundary cases
def _truncate_in(trained, phase_wanted: str):
    """Replay DEALS[0] with step caps around the first step in `phase_wanted` until the cap lands in that phase."""
    model, flags = trained
    env, rec, orc = stack(flags, oracle=True)
    play(model, env, DEALS[0])
    first = next(e["step"] for e in orc.log if e["phase"] == phase_wanted and e["step"] > 5)
    for cap in range(max(1, first - 4), first + 12):
        env, rec, orc = stack(flags, oracle=True, max_steps=cap)
        row, _, _, _ = play(model, env, DEALS[0])
        if orc.log[-1]["trunc"] and not orc.log[-1]["term"] and orc.log[-1]["phase"] == phase_wanted:
            return row, rec.streams(), orc.log
    pytest.skip(f"no cap near step {first} truncated the game in {phase_wanted}")


def test_truncation_in_a_shop_leaves_no_open_blind(trained):
    row, s, log = _truncate_in(trained, "shop")
    assert s["game_end"][0]["outcome"] == "truncated" and s["game_end"][0]["end_phase"] == "shop"
    assert s["game_end"][0]["blind_open"] == 0
    assert all(r["outcome"] == "beaten" for r in s["blinds"]) and len(s["blinds"]) == row["blinds"]


def test_truncation_in_a_blind_records_it_as_truncated(trained):
    row, s, log = _truncate_in(trained, "selecting_hand")
    last = s["blinds"][-1]
    assert last["outcome"] == "truncated" and last["end_step"] == len(log) - 1
    assert s["game_end"][0]["outcome"] == "truncated" and s["game_end"][0]["blind_open"] == 1


@pytest.mark.parametrize("where", ["selecting_hand", "shop"])
def test_dead_end_is_recorded_without_an_engine_step(trained, where):
    from balatro_wrappers import run_wrapper_of
    model, flags = trained
    env, rec, orc = stack(flags, oracle=True)
    obs, _ = env.reset(seed=DEALS[1])
    rw = run_wrapper_of(env)
    seen = 0
    while True:
        if rw._phase() == where:                                           # noqa: SLF001
            seen += 1
            if seen == 3:
                break
        a = int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0])
        obs, _, term, trunc, _ = env.step(a)
        assert not (term or trunc), "the game ended before the dead end was injected"
    h0 = rw.cache.game.state_hash()
    _, _, term, trunc, info = env.step(len(rw.action_table))               # RunWrapper: no legal action
    assert trunc and "run/dead_end" in info and rw.cache.game.state_hash() == h0
    s = rec.streams()
    assert s["game_end"][0]["outcome"] == "dead_end"
    if where == "selecting_hand":
        assert s["blinds"][-1]["outcome"] == "dead_end" and s["game_end"][0]["blind_open"] == 1
    else:
        assert all(r["outcome"] == "beaten" for r in s["blinds"]) and s["game_end"][0]["blind_open"] == 0


# ------------------------------------------------------------------------------------------------ panel plumbing
def test_identity_names_the_recorder_for_every_arm_and_the_ban_only_for_af(tmp_path):
    import fading_ban_rule as fbr
    m = tmp_path / "m.zip"
    m.write_bytes(b"model")
    a, f = panel.identity(str(m), {}, "A"), panel.identity(str(m), {}, "AF")
    assert a["recorder"] == br.CONFIG and "af" not in a
    assert f["af"] == fbr.CONFIG and {k: v for k, v in f.items() if k != "af"} == a


def test_a_cache_without_the_recorder_streams_is_refused(tmp_path, monkeypatch):
    th = {"t": 1}
    ident = {"model_sha256": "x", "engine": {}, "flags": {}, "recorder": br.CONFIG}
    monkeypatch.setattr(panel, "agent_row", lambda a: ("runs/x/final.zip", {}))
    monkeypatch.setattr(panel, "identity", lambda path, flags, arm="A": ident)
    ck = tmp_path / "ck"
    ck.mkdir()
    line = {"thresholds": th, "identity": ident, "row": {"seed": 796701}, "events": [], "hand_events": []}
    (ck / "a_A.jsonl").write_text(json.dumps(line) + "\n")
    with pytest.raises(SystemExit, match="recorder streams"):
        panel.run_job(("a", "A", 1, 796701, th), str(ck))


def test_merge_keeps_every_stream_of_every_chunk_in_seed_order():
    def chunk(seeds):
        return {"agent": "a", "arm": "AF", "identity": {}, "rows": [{"seed": s} for s in seeds], "seconds": 1.0,
                **{k: [{"seed": s, "k": k, "i": i} for s in seeds for i in range(2)] for k in panel.STREAMS}}
    m = panel.merge_chunks([chunk([796703, 796704]), chunk([796701, 796702])])
    assert len(m) == 1
    for k in panel.STREAMS:
        assert [(x["seed"], x["i"]) for x in m[0][k]] == [(s, i) for s in range(796701, 796705) for i in range(2)], k


def _job(agent="a", arm="AF"):
    row = {"seed": 796711, "blinds": 3, "ante": 2, "won": False, "steps": 50, "visits": [], "interest": "", "masked_taken": 0,
           "dead_end": 0, "af_changed": 1}
    return {"agent": agent, "arm": arm, "model": "m.zip", "identity": {"model_sha256": "f" * 64, "engine": {}, "flags": {}},
            "rows": [row], "seconds": 1.0, "events": [], "hand_events": [], "offers": [],
            "blinds": [{"seed": 796711, "blind_no": 1, "outcome": "lost"}], "hands": [{"seed": 796711, "hand_type": "Pair"}],
            "game_end": [{"seed": 796711, "outcome": "lost", "keys": ""}],
            "af_changes": [{"seed": 796711, "step": 9, "base_key": "j_popcorn"}],
            "af_sales": [{"seed": 796711, "step": 8, "sold": "j_egg"}]}


def test_record_writes_the_new_streams_and_refuses_to_overwrite(tmp_path):
    out = tmp_path / "jackdaw_0.2.3"
    panel.record([_job(), _job(arm="A")], {}, "t", out=out, ownshop="+ownshopG1")
    d = out / "shop_baseline" / "a+shopAF"
    for name, n in (("blinds.csv", 1), ("hands.csv", 1), ("game_end.csv", 1), ("af_changes.csv", 1), ("af_sales.csv", 1)):
        assert len(list(csv.DictReader(rf.open_text(d / name)))) == n, name
    assert rf.exists(out / "shop_baseline" / "a+ownshopG1" / "blinds.csv")
    assert not (out / "shop_baseline" / "a+ownshop").exists()
    before = rf.read_bytes(d / "blinds.csv")
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        panel.record([{**_job(), "blinds": []}], {}, "t", out=out)
    assert rf.read_bytes(d / "blinds.csv") == before                       # nothing written
    panel.record([{**_job(), "blinds": []}], {}, "t", out=out, overwrite=True)
    assert list(csv.DictReader(rf.open_text(d / "blinds.csv"))) == []


def test_record_refuses_before_writing_any_folder(tmp_path):
    out = tmp_path / "jackdaw_0.2.3"
    (out / "shop_baseline" / "a+ownshop").mkdir(parents=True)
    with pytest.raises(SystemExit, match="refusing"):
        panel.record([_job(arm="AF"), _job(arm="A")], {}, "t", out=out)
    assert not (out / "shop_baseline" / "a+shopAF").exists()


def test_gate_script_passes_on_the_recorded_games(recorded):
    import shop06_check as chk
    job = {"agent": "t", "arm": "A", "rows": [g["row"] for g in recorded],
           **{k: [x for g in recorded for x in g[k]] for k in ("blinds", "hands", "game_end")}}
    assert chk.gates(job, range(DEALS[0], DEALS[0] + len(recorded))) == []


# ------------------------------------------------------------------------------------------------ Sol code r1.2
def expected_board(d: dict) -> list[dict]:
    """The ordered board written out here independently of blind_recorder.board (Sol code r1.2)."""
    out = []
    for c in d["areas"]["jokers"]:
        ed = c["edition"]
        out.append({"key": c["center"], "edition": ed["type"] if ed else "", "sell_cost": c["costs"]["sell_cost"],
                    "stickers": c["stickers"], "ability": c["ability"]})
    return json.loads(json.dumps(out, sort_keys=True))


class Seeded(gym.Wrapper):
    """Below the recorder, on a bare RunWrapper: after each reset adds a foil Popcorn and a holo Ice Cream (eternal),
    optionally moves the run to Ante 8, and rebuilds the env's view of the game (test_rs_support.install_game)."""

    def __init__(self, env, ante8: bool = False):
        super().__init__(env)
        self.ante8 = ante8

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        import test_rs_support as S
        from balatro_wrappers import run_wrapper_of
        _, info = self.env.reset(**kw)
        rw = run_wrapper_of(self.env)
        g = rw.cache.game
        g.debug_add("j_popcorn", edition="foil")
        g.debug_add("j_ice_cream", edition="holo", eternal=True)
        if self.ante8:
            g.debug_set(ante=8)
        return S.install_game(rw, g), info


class Scripted:
    """Select the blind, cash out, leave the shop, skip packs, play the first legal hand; `win`: before each hand, set
    chips far above any target (the blind is beaten by that hand)."""

    def __init__(self, rw, win: bool):
        self.rw, self.win = rw, win

    def predict(self, obs, action_masks=None, deterministic=True):
        table = self.rw.action_table
        legal = [int(i) for i in np.flatnonzero(action_masks) if i < len(table)]
        types = [int(table[i].action_type) for i in legal]
        for want in (2, 4, 6, 7, 0):                    # SelectBlind, CashOut, NextRound, SkipPack, PlayHand
            if want in types:
                if want == 0 and self.win:
                    self.rw.cache.game.debug_set(chips=1e12)
                return np.array(legal[types.index(want)]), None
        return np.array(legal[0]), None


def forced(win: bool, seed: int):
    import rust_scripted_shop as rss
    from balatro_wrappers import RunWrapper, make_base_env, run_wrapper_of
    rec = br.BlindRecorder(Seeded(RunWrapper(make_base_env()), ante8=win))
    orc = Oracle(rec)
    env = panel.HandEventWrapper(orc)
    row = rss.play_seed(env, Scripted(run_wrapper_of(env), win), rss.ShopController("A"), seed)
    return row, rec.streams(), orc.log


def _check_boards(s, log):
    for r in s["blinds"]:
        assert json.loads(r["entry_board"]) == expected_board(log[r["entry_step"]]["d"])
        assert json.loads(r["end_board"]) == expected_board(log[r["end_step"]]["d"])
    assert json.loads(s["game_end"][0]["board"]) == expected_board(log[-1]["d"])


def test_forced_loss_on_the_last_hand_with_non_default_boards():
    row, s, log = forced(False, 796721)
    assert row["won"] == 0 and s["game_end"][0]["outcome"] == "lost"
    last = s["blinds"][-1]
    assert last["outcome"] == "lost" and last["hands_left"] == 0 and last["end_step"] == len(log) - 1
    assert last["chips"] < last["target"] and log[-1]["phase"] == "game_over"
    _check_boards(s, log)
    first = {x["key"]: x for x in json.loads(s["blinds"][0]["entry_board"])}
    assert first["j_popcorn"]["edition"] == "foil" and first["j_ice_cream"]["edition"] == "holo"
    assert first["j_ice_cream"]["stickers"]["eternal"] is True and first["j_popcorn"]["sell_cost"] > 0
    assert first["j_popcorn"]["ability"]["mult"] == 20
    ends = [{x["key"]: x for x in json.loads(r["end_board"])} for r in s["blinds"]]
    assert any(e.get("j_ice_cream", {}).get("ability") != first["j_ice_cream"]["ability"] for e in ends), \
        "Ice Cream's live ability values never changed on a recorded board"


def test_forced_win_ends_on_blind_24_beaten():
    row, s, log = forced(True, 796722)
    assert row["won"] == 1 and s["game_end"][0]["outcome"] == "won" and s["game_end"][0]["blind_open"] == 0
    assert [(r["ante"], r["slot"], r["blind_index"], r["outcome"]) for r in s["blinds"]] == [
        (8, "Small", 22, "beaten"), (8, "Big", 23, "beaten"), (8, "Boss", 24, "beaten")]
    assert row["blinds"] == 3 and all(r["chips"] >= 1e12 for r in s["blinds"])
    _check_boards(s, log)
    import shop06_check as chk
    job = {"agent": "t", "arm": "A", "rows": [row], **{k: s[k] for k in ("blinds", "hands", "game_end")}}
    assert chk.gates(job, range(796722, 796723)) == []


def test_af_resume_returns_every_stream_and_counter_unchanged(tmp_path, monkeypatch, trained):
    """Sol code r1.5: a resumed AF job reads all five streams and the AF counters back from the checkpoint and plays
    nothing."""
    from dataclasses import asdict

    import rust_scripted_shop as rss
    th = asdict(rss.THRESHOLDS)
    job = ("shop04c_s1", "AF", 3, 796731, th)
    first = panel.run_job(job, ckpt=str(tmp_path))

    def boom(*a, **k):
        raise AssertionError("the resumed job played a game")
    monkeypatch.setattr(rss, "play_seed", boom)
    second = panel.run_job(job, ckpt=str(tmp_path))
    for k in ("rows", *(s for s in panel.STREAMS if s not in panel.SWAP_STREAMS)):   # shop08: no swap_log flag off
        assert json.dumps(second[k], sort_keys=True) == json.dumps(first[k], sort_keys=True), k
    assert not set(panel.SWAP_STREAMS) & (set(first) | set(second)), "a flag-off job carries a shop08 swap stream"
    assert first["blinds"] and first["game_end"] and all("af_changed" in r for r in first["rows"])
