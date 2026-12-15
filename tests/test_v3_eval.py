"""scripts/v3_eval.py (v3 build plan 2.9): the readout math on a hand-made results.json, the manifest refusals, and one
tiny end-to-end run (2 untrained copies, 2 fresh deals each, 2 spawn workers) that ao_check, finalize_panel and
--summary-only read. Deals 1098050-1098051: outside the v3 blocks; the v3 blocks are never played here."""
from __future__ import annotations

import copy
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import v3_eval as ve  # noqa: E402

V2_ARGS = {"native": True, "obs_version": "v2", "actions": 640, "discard_menu": True, "shop_actions": True,
           "shop_swaps": False, "max_steps": 600, "discard_draws": 6}


# ------------------------------------------------------------------------------------------------- readout math
def game(seed, blinds, won, ante_visits=(), bosses=(), outcome="lost", mech=None, dead_end=0, masked=0, ao=()):
    row = {"seed": seed, "blinds": blinds, "won": won, "dead_end": dead_end, "masked_taken": masked,
           "visits": [{"ante": a, "dollars_in": d} for a, d in ante_visits], "ao_firings": len(ao),
           "ao_changing_firings": sum(ao)}
    blinds_rows = [{"seed": seed, "ante": a, "slot": "Boss", "outcome": "beaten"} for a in bosses]
    blinds_rows.append({"seed": seed, "ante": 1, "slot": "Small", "outcome": "beaten"})
    return row, blinds_rows, {"seed": seed, "outcome": outcome}, ({"seed": seed, **mech} if mech else None)


def result(agent, games):
    """One job as run_job writes it: rows, the recorder streams, and the AO1 firing log moved out of the rows."""
    out = {"agent": agent, "arm": "V3AO1", "rows": [], "blinds": [], "game_end": [], "mech": [], "ao_log": []}
    for row, b, g, m in games:
        out["rows"].append(row)
        out["ao_log"] += [{"seed": row["seed"], "changed": int(k < row["ao_changing_firings"])}
                          for k in range(row["ao_firings"])]
        out["blinds"] += b
        out["game_end"].append(g)
        if m:
            out["mech"].append(m)
    return out


MECH_A = {"actions": {"OpenBooster": 2, "UseConsumable": 1, "SkipBlind": 1, "PlayHand": 9}, "packs": {"arcana": 1, "buffoon": 1},
          "consumables": {"Tarot": 1}, "buy_use": {}, "forced_exits": 1, "truncated": 0}
MECH_B = {"actions": {"RerollBoss": 2, "BuyAndUse": 1, "RedeemVoucher": 1}, "packs": {}, "consumables": {},
          "buy_use": {"Planet": 1}, "forced_exits": 0, "truncated": 1}

DATA = {"thresholds": {}, "seed_offset": 1098900, "n": 3, "block": "TEST", "results": [
    result("run_s1", [game(1098900, 24, 1, [(5, 10), (5, 30), (8, 50)], range(1, 9), "won", MECH_A, ao=(1, 0)),
                      game(1098901, 6, 0, [(2, 4)], (1, 2), "lost", MECH_B),
                      game(1098902, 3, 0, [], (1,), "truncated", MECH_B, dead_end=0, masked=1)]),
    result("run_s2", [game(1098900, 9, 0, [(4, 20), (5, 20)], (1, 2, 3), "lost", MECH_A),
                      game(1098901, 2, 0, [], (), "dead_end", MECH_A, dead_end=1),
                      game(1098902, 24, 1, [(8, 70)], range(1, 9), "won", MECH_A)]),
]}


def test_wilson_known_values():
    lo, hi = ve.wilson(1, 3)
    assert (round(lo, 4), round(hi, 4)) == (0.0615, 0.7923)
    lo, hi = ve.wilson(0, 10)
    assert lo == 0.0 and round(hi, 4) == 0.2775
    lo, hi = ve.wilson(2, 6)
    assert (round(lo, 4), round(hi, 4)) == (0.0968, 0.7000)


def test_readout_per_copy_and_pooled():
    s = ve.summarize(copy.deepcopy(DATA))
    c1, c2, p = s["copies"]["run_s1"], s["copies"]["run_s2"], s["pooled"]
    assert (c1["games"], c1["wins"], c1["mean_blinds"]) == (3, 1, 11.0)
    assert c1["win_rate_wilson95"] == list(ve.wilson(1, 3))
    assert c1["ante_boss_beaten"] == {1: 1.0, 2: 2 / 3, **{a: 1 / 3 for a in range(3, 9)}}
    assert c2["ante_boss_beaten"][1] == 2 / 3 and c2["ante_boss_beaten"][4] == 1 / 3
    assert c1["truncations"] == 1 and c2["dead_ends"] == 1 and c1["masked_taken"] == 1
    assert c1["forced_exits"] == 1 and c2["forced_exits"] == 3
    assert c1["mechanics_per_game"]["RerollBoss"] == 4 / 3 and c1["mechanics_per_game"]["OpenBooster/arcana"] == 1 / 3
    assert c1["mechanics_per_game"]["BuyAndUse/Planet"] == 2 / 3 and c1["mechanics_per_game"]["UseConsumable/Tarot"] == 1 / 3
    assert c1["median_dollars_ante5_shop"] == 20.0 and c1["median_dollars_ante8_shop"] == 50.0
    assert c2["median_dollars_ante8_shop"] == 70.0 and c2["median_dollars_ante5_shop"] == 20.0
    assert (c1["ao1_firings"], c1["ao1_changed"]) == (2, 1)
    import ao_check
    ao = ao_check.arm_counts(DATA)["V3AO1"]
    assert (p["ao1_firings"], p["ao1_changed"]) == (ao["firings"], ao["events"]) == (2, 1)
    assert (p["games"], p["wins"], p["copies"], p["deals"]) == (6, 2, 2, 3)
    assert p["win_rate_wilson95"] == list(ve.wilson(2, 6))
    assert p["median_dollars_ante5_shop"] == 20.0 and p["median_dollars_ante8_shop"] == 60.0
    assert p["copy_mean_blinds"]["mean"] == (11.0 + 35 / 3) / 2
    assert p["copy_win_rate"]["sd"] == 0.0
    assert (p["deals_won_by_any_copy"], p["deals_won_by_every_copy"]) == (2, 0)
    assert p["deal_range"] == [1098900, 1098902]


def test_readout_forced_exits_absent_and_unpaired_refused():
    d = copy.deepcopy(DATA)
    for r in d["results"]:
        for m in r["mech"]:
            m.pop("forced_exits")
    s = ve.summarize(d)
    assert s["pooled"]["forced_exits"] is None
    r = d["results"][1]
    with pytest.raises(SystemExit, match="without their game rows"):
        ve.summarize({**d, "results": [d["results"][0], {**r, "rows": r["rows"][:-1]}]})
    gone = r["rows"].pop()["seed"]
    for k in ("blinds", "game_end", "mech"):
        r[k] = [x for x in r[k] if x["seed"] != gone]
    with pytest.raises(SystemExit, match=rf"run_s2: deals do not cover 1098900..1098902 \(missing \[{gone}\]"):
        ve.summarize(d)
    with pytest.raises(SystemExit, match="different deals"):        # a file without the requested range
        ve.summarize({k: v for k, v in d.items() if k not in ("seed_offset", "n")})


def test_readout_refuses_a_deal_played_twice_and_a_deal_outside_the_range():
    d = copy.deepcopy(DATA)
    r = d["results"][1]
    r["rows"][2] = {**r["rows"][2], "seed": r["rows"][1]["seed"]}        # the same missing deal kept twice
    with pytest.raises(SystemExit, match=r"run_s2: deals \[1098901\] played more than once"):
        ve.summarize(d)
    d = copy.deepcopy(DATA)
    for res in d["results"]:                                          # both copies agree, but on the wrong deals
        for k in ("rows", "blinds", "game_end", "mech", "ao_log"):
            for x in res[k]:
                x["seed"] += 1
    with pytest.raises(SystemExit, match=r"outside \[1098903\]"):
        ve.summarize(d)


def test_readout_skips_vouchers_and_distinct_blinds():
    """Skip tags and vouchers per game, distinct blinds (a blind replayed after Hieroglyph counts once, an Ante 0
    blind after an Ante 1 Hieroglyph and a blind not beaten count not at all), win rate by skip count from the
    SkipBlind action count (4 skips in 3+); an old mechanics row (no skips, vouchers) and a game without one."""
    replayed = game(1098900, 4, 0, bosses=(1,), mech={
        "actions": {"SkipBlind": 1, "RedeemVoucher": 1}, "skips": [{"ante": 1, "slot": "Big", "tag": "tag_foil"}],
        "vouchers": {"v_hieroglyph": 1}})
    replayed[1].extend([{"seed": 1098900, "ante": 1, "slot": "Small", "outcome": "beaten"},
                        {"seed": 1098900, "ante": 1, "slot": "Boss", "outcome": "beaten"},
                        {"seed": 1098900, "ante": 0, "slot": "Big", "outcome": "beaten"},
                        {"seed": 1098900, "ante": 2, "slot": "Small", "outcome": "lost"}])
    skips3 = [{"ante": a, "slot": "Small", "tag": t} for a, t in ((1, "tag_foil"), (2, "tag_double"), (3, "tag_foil"))]
    games = [replayed,
             game(1098901, 22, 1, bosses=range(1, 9), outcome="won", mech={
                 "actions": {"SkipBlind": 3}, "skips": skips3, "vouchers": {}}),
             game(1098902, 3, 0, bosses=(1,), mech={"actions": {"SkipBlind": 4}}),   # written before skips/vouchers
             game(1098903, 24, 1, bosses=range(1, 9), outcome="won")]               # no mechanics row
    c = ve.summarize({"seed_offset": 1098900, "n": 4, "results": [result("run_s1", games)]})["copies"]["run_s1"]
    assert c["mean_blinds"] == (4 + 22 + 3 + 24) / 4
    assert c["mean_blinds_distinct"] == (2 + 9 + 2 + 9) / 4
    mg = c["mechanics_per_game"]
    assert (c["mechanics_games"], mg["SkipBlind"], mg["RedeemVoucher"]) == (3, 8 / 3, 1 / 3)
    assert {k: v for k, v in mg.items() if "/" in k} == {
        "SkipBlind/tag_double": 1 / 3, "SkipBlind/tag_foil": 1.0, "RedeemVoucher/v_hieroglyph": 1 / 3}
    assert c["win_rate_by_skips"] == {"0": {"games": 0, "wins": 0, "win_rate": None},
                                      "1": {"games": 1, "wins": 0, "win_rate": 0.0},
                                      "2": {"games": 0, "wins": 0, "win_rate": None},
                                      "3+": {"games": 2, "wins": 1, "win_rate": 0.5}}
    old = ve.summarize(copy.deepcopy(DATA))["pooled"]                # outputs without skips or vouchers
    assert not any(k.startswith(("SkipBlind/", "RedeemVoucher/")) for k in old["mechanics_per_game"])
    assert {b: v["games"] for b, v in old["win_rate_by_skips"].items()} == {"0": 2, "1": 4, "2": 0, "3+": 0}
    assert old["win_rate_by_skips"]["1"]["wins"] == 2 and old["mean_blinds_distinct"] == (9 + 3 + 2 + 4 + 1 + 9) / 6


def test_pack_kind():
    assert ve.pack_kind("p_arcana_normal_1") == "arcana" and ve.pack_kind("p_buffoon_mega_1") == "buffoon"
    assert ve.pack_kind("") == "unknown" and ve.pack_kind("p_odd_1") == "p_odd_1"


# ------------------------------------------------------------------------------------------------ manifests
def write_run(root: Path, name: str, args: dict | None = None, engine: dict | None = None, recoveries=None,
              model: bool = True) -> Path:
    import public_view as pv
    d = root / name
    d.mkdir(parents=True)
    eng = {"obs_version": (args or V2_ARGS).get("obs_version", "v1"), "v2_digest": pv.digest()} if engine is None else engine
    m = {"args": dict(V2_ARGS if args is None else args), "engine": eng}
    if recoveries is not None:
        m["recoveries"] = recoveries
    (d / "manifest.json").write_text(json.dumps(m))
    if model:                                         # a zip with SB3's `data` entry only (copy_spec reads its kwargs)
        import zipfile
        with zipfile.ZipFile(d / "final.zip", "w") as z:
            z.writestr("data", json.dumps({"policy_kwargs": {}}))
    return d / "final.zip"


def test_copy_spec_reads_the_manifest(tmp_path):
    s = ve.copy_spec(write_run(tmp_path, "s4b_s1"))
    assert s["name"] == "s4b_s1+ov2" and s["trained_obs_version"] == "v2"
    assert s["flags"] == {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True,
                          "max_steps": 600, "obs_version": "v2"}


@pytest.mark.parametrize("case, match", [
    ("missing", "no training manifest"),
    ("not_native", "not a native training run"),
    ("recovery_flag", "recovery 1 changes env flags"),
    ("engine_version", "engine.obs_version"),
    ("digest", "v2 digest"),
    ("v3_no_reward", "must record --reward"),
])
def test_copy_spec_refusals(tmp_path, case, match):
    import public_view as pv
    eng = {"obs_version": "v2", "v2_digest": pv.digest()}
    if case == "missing":
        p = tmp_path / "s4b_s1" / "final.zip"
        p.parent.mkdir()
        p.write_bytes(b"x")
    elif case == "not_native":
        p = write_run(tmp_path, "s4b_s1", {**V2_ARGS, "native": False})
    elif case == "recovery_flag":
        p = write_run(tmp_path, "s4b_s1", recoveries=[{"args": {**V2_ARGS, "max_steps": 1000}, "engine": eng}])
    elif case == "engine_version":
        p = write_run(tmp_path, "s4b_s1", engine={**eng, "obs_version": "v1"})
    elif case == "digest":
        p = write_run(tmp_path, "s4b_s1", engine={**eng, "v2_digest": "0" * 64})
    else:
        p = write_run(tmp_path, "s4b_s1", {**V2_ARGS, "obs_version": "v3"}, engine={"obs_version": "v3"})
    with pytest.raises(SystemExit, match=match):
        ve.copy_spec(p)


def test_v3_flags_refused_until_make_env_takes_them(tmp_path, monkeypatch):
    """The v3 env flags pass through to make_env; a make_env without them refuses loudly (S0 adds them)."""
    import evaluate
    args = {**V2_ARGS, "obs_version": "v3", "reward": "v3", "shop_visit_cap": 30, "max_steps": 1000}
    flags = ve.env_flags(args)
    assert {k: flags[k] for k in ("obs_version", "reward_mode", "shop_visit_cap", "max_steps")} == \
        {"obs_version": "v3", "reward_mode": "v3", "shop_visit_cap": 30, "max_steps": 1000}

    def old_make_env(max_steps=600, honest_menu=False, discard_menu=False, actions=500, shop_actions=False, *,
                     obs_version="v1"):
        raise AssertionError("never called")
    monkeypatch.setattr(evaluate, "make_env", old_make_env)
    with pytest.raises(SystemExit, match=r"make_env takes no \['reward_mode', 'shop_visit_cap'\]"):
        ve.check_make_env(flags)


V31_ARGS = {**V2_ARGS, "obs_version": "v3", "reward": "v3", "shop_visit_cap": 30, "max_steps": 1000, "actions": 2304,
            "policy": "v31", "hand_cap": 16}


def test_hand_cap_from_the_manifest_into_the_flags(tmp_path):
    """v3.1 build plan 4: hand_cap 16 reaches make_env's flags (and so the identity); 8, given or absent, adds nothing,
    so every v3.0 copy keeps its flags; a recovery that changes it is refused."""
    assert ve.env_flags(V31_ARGS)["hand_cap"] == 16
    assert ve.env_flags({**V31_ARGS, "hand_cap": 8}) == ve.env_flags({k: v for k, v in V31_ARGS.items() if k != "hand_cap"})
    assert "hand_cap" not in ve.env_flags({**V31_ARGS, "hand_cap": 8})
    eng = {"obs_version": "v3"}
    p = write_run(tmp_path, "v3_1_s1", V31_ARGS, engine=eng, recoveries=[{"args": {**V31_ARGS, "hand_cap": 8}, "engine": eng}])
    with pytest.raises(SystemExit, match="recovery 1 changes env flags {'hand_cap': \\(16, 8\\)}"):
        ve.copy_spec(p)


def test_hand_cap_copy_refused_until_make_env_takes_it():
    import inspect

    import evaluate
    flags = ve.env_flags(V31_ARGS)
    if "hand_cap" in inspect.signature(evaluate.make_env).parameters:
        ve.check_make_env(flags)                             # Track N merged: accepted
    else:
        with pytest.raises(SystemExit, match=r"make_env takes no \['hand_cap'\]"):
            ve.check_make_env(flags)


def test_duplicate_names_and_mixed_flags_refused(tmp_path):
    a = write_run(tmp_path / "x", "s4b_s1")
    b = write_run(tmp_path / "y", "s4b_s1")
    with pytest.raises(SystemExit, match="share a name"):
        ve.copy_specs([a, b])
    c = write_run(tmp_path / "z", "s4b_s2", {**V2_ARGS, "max_steps": 700})
    with pytest.raises(SystemExit, match="different env flags"):
        ve.copy_specs([a, c])


# ------------------------------------------------------------------------------- A7: no sell rule (fix1 B2)
def shop_head_copy(root: Path, name: str, sell_rule: str | None) -> Path:
    """A fresh ShopHeadPolicy copy on the obs v2 flags, saved with `sell_rule` in its policy_kwargs (as
    derive_sell_rule.py saves one), beside its manifest."""
    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    from shop_head import ShopHeadPolicy
    p = write_run(root / "runs", name, model=False)
    kw = {} if sell_rule is None else {"sell_rule": sell_rule}
    m = MaskablePPO(ShopHeadPolicy, make_env(**ve.env_flags(V2_ARGS)), n_steps=64, batch_size=64, seed=1,
                    device="cpu", policy_kwargs=kw)
    m.save(str(p))
    return p


@pytest.mark.parametrize("rule", ["mass", "ln3"])
def test_sell_rule_copies_refused_before_any_game(tmp_path, rule):
    """copy_spec reads the rule from the zip; the worker refuses the loaded policy before a game or a cached row."""
    pytest.importorskip("jackdaw._core")
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    p = shop_head_copy(tmp_path, "sellrule_s1", rule)
    assert ve.saved_sell_rule(p) == rule
    with pytest.raises(SystemExit, match=f"sell_rule '{rule}'"):
        ve.copy_spec(p)
    src = {"model": str(p), "flags": ve.env_flags(V2_ARGS), "trained_obs_version": "v2"}
    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    job = ("sellrule_s1+ov2", ve.ARM, 1, 1098052, asdict(rss.THRESHOLDS))
    (ckpt / f"{job[0]}_{ve.ARM}.jsonl").write_text("")              # an (empty) cache the worker must not reach
    with pytest.raises(SystemExit, match=f"sell_rule '{rule}'"):
        rsp.run_job(job, str(ckpt), source=src)
    assert (ckpt / f"{job[0]}_{ve.ARM}.jsonl").read_text() == ""


def test_ordinary_shop_head_copy_accepted_and_plays(tmp_path):
    pytest.importorskip("jackdaw._core")
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    p = shop_head_copy(tmp_path, "plain_s1", None)
    spec = ve.copy_spec(p)
    assert ve.saved_sell_rule(p) is None and spec["name"] == "plain_s1+ov2"
    src = {k: spec[k] for k in ("model", "flags", "trained_obs_version")}
    r = rsp.run_job((spec["name"], ve.ARM, 1, 1098052, asdict(rss.THRESHOLDS)), source=src)
    assert [x["seed"] for x in r["rows"]] == [1098052]


def test_sell_rule_refusal_is_for_v3_arms_only():
    from types import SimpleNamespace

    import rust_shop_panel as rsp
    for arm in ("C", "AO"):                                          # the model is not even looked at
        rsp.refuse_scripted_policy(arm, SimpleNamespace(policy=SimpleNamespace(sell_rule="ln3")), "historical")
        rsp.refuse_scripted_policy(arm, object(), "historical")
    rsp.refuse_scripted_policy(ve.ARM, SimpleNamespace(policy=SimpleNamespace(sell_rule=None)), "plain")
    rsp.refuse_scripted_policy(ve.ARM, SimpleNamespace(policy=SimpleNamespace()), "no attribute")
    with pytest.raises(SystemExit, match="sell_rule 'mass'"):
        rsp.refuse_scripted_policy(ve.ARM, SimpleNamespace(policy=SimpleNamespace(sell_rule="mass")), "v3")


def test_unreadable_model_zip_refused(tmp_path):
    p = write_run(tmp_path, "s4b_s1", model=False)
    p.write_bytes(b"not a model")
    with pytest.raises(SystemExit, match="not a readable model zip"):
        ve.copy_spec(p)


# ------------------------------------------------------------------------------------------- end to end (tiny)
@pytest.fixture(scope="module")
def tiny_run(tmp_path_factory):
    pytest.importorskip("jackdaw._core")
    import multiprocessing as mp

    from evaluate import make_env
    from sb3_contrib import MaskablePPO
    root = tmp_path_factory.mktemp("v3e")
    models = []
    for k in (1, 2):
        p = write_run(root / "runs", f"s4btiny_s{k}", model=False)
        env = make_env(**ve.env_flags(V2_ARGS))
        MaskablePPO("MultiInputPolicy", env, n_steps=64, batch_size=64, seed=k, device="cpu").save(str(p))
        models.append(p)
    specs = ve.copy_specs(models)
    saved = dict(ve.BLOCKS)
    ve.BLOCKS["S4B_TEST"] = 1098050                       # fresh deals; never a v3 block on this machine
    try:
        out = root / "out"
        data = ve.play(specs, "S4B_TEST", 2, out, workers=2, chunks=2, mp_context=mp.get_context("spawn"))
        again = ve.play(specs, "S4B_TEST", 2, out, workers=1, chunks=2)          # resumed from the checkpoints
        with pytest.raises(SystemExit, match="pins another evaluation"):
            ve.play(specs, "S4B_TEST", 1, out, workers=1)
    finally:
        ve.BLOCKS.clear()
        ve.BLOCKS.update(saved)
    return {"out": out, "data": data, "again": again, "specs": specs}


def test_tiny_run_output_is_a_standard_panel_output(tiny_run):
    import ao_check
    import finalize_panel as fp
    out, data = tiny_run["out"], tiny_run["data"]
    on_disk = json.loads((out / "results.json").read_text())         # written by the resumed (second) play
    assert on_disk == json.loads(json.dumps(tiny_run["again"]))
    assert (on_disk["seed_offset"], on_disk["n"]) == (1098050, 2)
    fp.check_complete(on_disk, "tiny")                        # every job covers 1098050..1098051 once
    assert sorted(p.name for p in (out / "ckpt").iterdir()) == sorted(
        f"{s['name']}_V3AO1_part{c}of2.jsonl" for s in tiny_run["specs"] for c in (0, 1))
    for r in on_disk["results"]:
        assert r["arm"] == "V3AO1" and [x["seed"] for x in r["rows"]] == [1098050, 1098051]
        assert "ao_log" in r and len(r["mech"]) == 2
        assert all(sum(m["actions"].values()) == m["agent_steps"] > 0 for m in r["mech"])   # RunWrapper's own count
        assert r["identity"]["obs"]["trained_obs_version"] == "v2"
    assert not any("no ao_log stream" in x for x in ao_check.failures(on_disk))
    s, ao = ve.summarize(on_disk)["pooled"], ao_check.arm_counts(on_disk)["V3AO1"]
    assert (s["ao1_firings"], s["ao1_changed"]) == (ao["firings"], ao["events"])
    timeless = lambda res: [{k: v for k, v in r.items() if k != "seconds"} for r in res]   # noqa: E731
    assert timeless(tiny_run["again"]["results"]) == timeless(data["results"])


def test_tiny_run_summary_only_reads_plain_and_gz(tiny_run, tmp_path, capsys):
    import gzip
    import shutil
    s = ve.summary_only(tiny_run["out"])
    assert s["pooled"]["games"] == 4 and s["pooled"]["copies"] == 2
    assert s["pooled"]["mechanics_games"] == 4 and s["pooled"]["masked_taken"] == 0
    gz = tmp_path / "gz"
    gz.mkdir()
    shutil.copy(tiny_run["out"] / "results.json", gz / "results.json")
    with open(gz / "results.json", "rb") as f, gzip.open(gz / "results.json.gz", "wb") as g:
        g.write(f.read())
    (gz / "results.json").unlink()
    assert ve.summary_only(gz) == s
    assert "pooled" in capsys.readouterr().out


# ------------------------------------------------------------------------------------------- readout on real games
def test_readout_on_real_games():
    """About 20 driver games on the evaluation route through run_job's stack (BlindRecorder, MechanicsWrapper,
    HandEventWrapper), summarised: blinds stream agrees with run/blinds_beaten, kinds come out as named kinds, the
    mechanics count every agent step, each recorded skip names the blind the step skipped and a tag, each redemption
    a voucher key. Deals 1098060-1098079."""
    pytest.importorskip("jackdaw._core")
    import numpy as np

    import rust_scripted_shop as rss
    import rust_shop_state as rs3
    sys.path.insert(0, str(ROOT / "tests"))
    import shop09_support as S
    from balatro_wrappers import run_wrapper_of
    from blind_recorder import BlindRecorder
    from evaluate import make_env
    from rust_shop_panel import HandEventWrapper
    rec = BlindRecorder(make_env(**ve.env_flags(V2_ARGS)))
    mech = ve.MechanicsWrapper(rec)
    env = HandEventWrapper(mech)
    rw, rng = run_wrapper_of(env), np.random.default_rng(1098060)
    after = []                                      # (ante, blind_states) at the decision after each skip

    class Driver:                                   # natural play that shops, opens packs, redeems, uses, skips
        seen = 0

        def predict(self, obs, action_masks=None, deterministic=False):
            if len(mech.skips) > self.seen:         # the decision after a skip: read what the step did
                rr = rs3.snapshot_of(rw.cache).raw["round_resets"]
                after.append((int(rr["ante"]), dict(rr["blind_states"])))
                self.seen = len(mech.skips)
            m = np.asarray(action_masks, bool)
            t = [[int(f.action_type), f.entity_target, f.card_target] for f in rw.action_table]
            legal = np.flatnonzero(m)
            by = lambda *ts: [k for k in legal if t[k][0] in ts]   # noqa: E731
            if rw._phase() == "shop":               # noqa: SLF001
                for ts, p in (((12,), 0.5), ((13,), 0.5), ((8,), 0.5), ((11,), 0.5), ((6,), 0.9)):
                    if by(*ts) and rng.random() < p:
                        return np.array(int(rng.choice(by(*ts)))), None
            elif by(3) and rng.random() < 0.3:
                return np.array(int(rng.choice(by(3)))), None
            elif by(11) and rng.random() < 0.3:
                return np.array(int(rng.choice(by(11)))), None
            return np.array(S.menu_driver(rng, m, t, obs)), None
    res = {"agent": "drv", "arm": ve.ARM, "rows": [], "blinds": [], "game_end": [], "mech": []}
    for seed in range(1098060, 1098080):
        row = rss.play_seed(env, Driver(), rss.ShopController(ve.ARM), seed)
        res["rows"].append(row)
        for k, v in rec.streams().items():
            if k in res:
                res[k] += v
        res["mech"].append(mech.game_row(seed))
    for row in res["rows"]:
        beaten = sum(b["outcome"] == "beaten" for b in res["blinds"] if b["seed"] == row["seed"])
        assert row["blinds"] == beaten, (row["seed"], row["blinds"], beaten)
    for m in res["mech"]:
        assert sum(m["actions"].values()) == m["agent_steps"]
        assert set(m["packs"]) <= set(ve.PACK_KINDS) and set(m["consumables"]) <= set(ve.CONSUMABLE_SETS)
        assert len(m["skips"]) == m["actions"].get("SkipBlind", 0)
        assert sum(m["vouchers"].values()) == m["actions"].get("RedeemVoucher", 0)
        assert all(k.startswith("v_") for k in m["vouchers"]) and all(s["tag"].startswith("tag_") for s in m["skips"])
    skips = [s for m in res["mech"] for s in m["skips"]]
    assert skips and any(m["vouchers"] for m in res["mech"])
    assert len(after) == len(skips) and {s["slot"] for s in skips} == {"Small", "Big"}
    assert all(s["ante"] == a and states[s["slot"]] == "Skipped" for s, (a, states) in zip(skips, after))
    s = ve.summarize({"results": [res], "block": "TEST", "seed_offset": 1098060, "n": 20})["copies"]["drv"]
    mg = s["mechanics_per_game"]
    assert s["games"] == 20 and mg["OpenBooster"] > 0 and mg["UseConsumable"] > 0 and mg["PickPackCard"] > 0
    assert abs(sum(v for k, v in mg.items() if k.startswith("OpenBooster/")) - mg["OpenBooster"]) < 1e-9
    assert abs(sum(v for k, v in mg.items() if k.startswith("UseConsumable/")) - mg["UseConsumable"]) < 1e-9
    assert abs(sum(v for k, v in mg.items() if k.startswith("SkipBlind/")) - mg["SkipBlind"]) < 1e-9
    assert abs(sum(v for k, v in mg.items() if k.startswith("RedeemVoucher/")) - mg["RedeemVoucher"]) < 1e-9
    assert sum(b["games"] for b in s["win_rate_by_skips"].values()) == 20 and s["mean_blinds_distinct"] > 0
    assert s["ante_boss_beaten"][1] > 0 and s["ao1_firings"] > 0 and s["mean_blinds"] > 0


# ------------------------------------------------------------------------------------ v3.1 hand sizes (amendment 2)
def test_readout_hand_sizes_and_wins_by_a_hand_above_8():
    d = copy.deepcopy(DATA)
    sizes = {"run_s1": [(13, 4, 0, 2), (8, 0, 0, 0), (8, 0, 0, 0)], "run_s2": [(9, 1, 0, 0), (8, 0, 0, 0), (17, 3, 1, 0)]}
    for r in d["results"]:
        for m, (mx, o8, o16, ov) in zip(r["mech"], sizes[r["agent"]]):
            m.update(max_hand_len=mx, hand_over_8=o8, hand_over_16=o16, hand_ref_overflow=ov)
    s = ve.summarize(d)
    c1, p = s["copies"]["run_s1"], s["pooled"]
    assert (c1["max_hand_len"], c1["hand_decisions_over_8"], c1["hand_decisions_over_16"], c1["hand_ref_overflow"]) == (13, 4, 0, 2)
    assert c1["win_rate_by_hand_above_8"] == {"above_8": {"games": 1, "wins": 1, "win_rate": 1.0},
                                              "at_most_8": {"games": 2, "wins": 0, "win_rate": 0.0}}
    assert (p["max_hand_len"], p["hand_decisions_over_16"], p["hand_ref_overflow"]) == (17, 1, 2)
    assert p["win_rate_by_hand_above_8"]["above_8"] == {"games": 3, "wins": 2, "win_rate": 2 / 3}
    plain = ve.summarize(copy.deepcopy(DATA))["pooled"]                  # outputs written before amendment 2
    assert (plain["max_hand_len"], plain["hand_ref_overflow"], plain["win_rate_by_hand_above_8"]) == (None, None, None)


def test_mechanics_wrapper_counts_hand_sizes_on_obs_v3():
    """Natural obs v3 play: every agent hand-play decision is seen, the longest hand is at least 8 and at most the
    snapshot's; at a clipped reading (v3[V3_HAND] = 1) the snapshot's hand length is used."""
    import numpy as np

    from balatro_wrappers import run_wrapper_of
    from evaluate import make_env
    from v3_shapes import V3_HAND
    args = {**V2_ARGS, "obs_version": "v3", "reward": "v3", "shop_visit_cap": 30, "max_steps": 1000, "actions": 2304}
    mech = ve.MechanicsWrapper(make_env(**ve.env_flags(args)))
    obs, _ = mech.reset(seed=1098070)
    rng, decisions = np.random.default_rng(0), 0
    for _ in range(300):
        decisions += obs["global"][1] > 0.5
        legal = np.flatnonzero(mech.action_masks())
        best = legal[np.argmax(obs["menu"][legal])]
        obs, _r, term, trunc, _ = mech.step(int(best) if rng.random() < 0.8 else int(rng.choice(legal)))
        if term or trunc:
            break
    h = mech.game_row(1098070)
    assert decisions > 10 and h["max_hand_len"] >= 8 and h["hand_over_16"] == 0 and h.get("hand_ref_overflow") is None
    assert h["hand_over_8"] <= decisions
    mech._obs = {**mech._obs, "global": obs["global"].copy(), "v3": obs["v3"].copy()}   # noqa: SLF001
    mech._obs["global"][1], mech._obs["v3"][V3_HAND] = 1.0, 1.0
    import rust_shop_state as rs3
    n = len(rs3.snapshot_of(run_wrapper_of(mech).cache).raw.get("hand") or [])
    mech.hand["max_hand_len"] = 0
    mech._hand_size(run_wrapper_of(mech))                                  # noqa: SLF001
    assert mech.hand["max_hand_len"] == n
