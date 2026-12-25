"""scripts/v3_eval.py (v3 build plan 2.9; native route since unit 6.3, notes/decisions/upstream/jackdaw_130/
adapter_design.md): the readout math on a hand-made results.json, the manifest refusals (T6), the cut-off from the
Python route (T7), and one tiny end-to-end run on the native route (2 copies of the unit 6 driver model under a
synthetic no-AO manifest, 2 fresh deals each, 2 spawn workers) that ao_check, finalize_panel and --summary-only read.
Deals 1098050-1098051 and 1098530-1098531: outside the v3 blocks; the v3 blocks are never played here."""
from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import v3_eval as ve  # noqa: E402

V3_ARGS = {"native": True, "obs_version": "v3", "actions": 2304, "discard_menu": True, "shop_actions": True,
           "shop_swaps": False, "max_steps": 1000, "discard_draws": 6, "reward": "v3", "shop_visit_cap": 30}   # a V3 copy
AO1_ARGS = {**V3_ARGS, "joker_layer": "ao1"}            # a V3AO1 copy: refused on this checkout (unit 6.3, decision 3)
# obs v2 flags of the Python route's V3AO1 runs (run_job still serves them; v3_eval does not)
V2_ARGS = {"native": True, "obs_version": "v2", "actions": 640, "discard_menu": True, "shop_actions": True,
           "shop_swaps": False, "max_steps": 600, "discard_draws": 6, "joker_layer": "ao1"}


def native_engine(**change) -> dict:
    """A training manifest's engine block as this checkout's trainer writes it (route, digest, jackdaw commit)."""
    import balatro_native as bn
    import public_view as pv
    return {"route": "native", "obs_version": "v3", "v2_digest": pv.digest(), "jackdaw_source_commit": bn.JACKDAW_SHA,
            "module_sha256": "0" * 64, **change}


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
    d = root / name
    d.mkdir(parents=True)
    eng = native_engine(obs_version=(args or V3_ARGS).get("obs_version", "v1")) if engine is None else engine
    m = {"args": dict(V3_ARGS if args is None else args), "engine": eng}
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
    assert s["name"] == "s4b_s1" and s["trained_obs_version"] == "v3" and s["arm"] == "V3"
    assert s["flags"] == {"honest_menu": True, "discard_menu": True, "actions": 2304, "shop_actions": True,
                          "max_steps": 1000, "obs_version": "v3", "reward_mode": "v3", "shop_visit_cap": 30}
    assert s["route"] == "native" and s["training_module_sha256s"] == ["0" * 64]   # recorded, not refused (decision 2)


def test_copy_spec_records_every_entrys_training_module(tmp_path):
    """Checkpoint 2 review (Neon): a recovery on a rebuilt module is recorded beside the launch's, not lost."""
    rec = {"args": dict(V3_ARGS), "engine": {**native_engine(obs_version="v3"), "module_sha256": "1" * 64}}
    s = ve.copy_spec(write_run(tmp_path, "s4b_s1", recoveries=[rec, {**rec, "engine": native_engine(obs_version="v3")}]))
    assert s["training_module_sha256s"] == ["0" * 64, "1" * 64, "0" * 64]


def test_the_smoke_block_is_its_own():
    """V3_SMOKE (checkpoint 2 review, Astra): a block for the smoke of a real job, apart from the other v3 blocks, the
    300-deal panel and the tests' deals (1097000-1099999)."""
    lo = ve.BLOCKS["V3_SMOKE"]
    smoke = range(lo, lo + ve.BLOCK_SIZE)
    assert lo == 1_400_000
    taken = [range(o, o + ve.BLOCK_SIZE) for b, o in ve.BLOCKS.items() if b != "V3_SMOKE"]
    taken += [range(100_000, 100_300), range(1_097_000, 1_100_000)]
    assert not any(set(smoke) & set(r) for r in taken)


@pytest.mark.parametrize("case, match", [
    ("missing", "no training manifest"),
    ("not_native", "not a native training run"),
    ("recovery_flag", "recovery 1 changes env flags"),
    ("engine_version", "engine.obs_version"),
    ("digest", "v2 digest"),
    ("v3_no_reward", "must record --reward"),
    # T6 (unit 6.3, adapter_design.md section 4)
    ("no_digest", "launch has no v2 digest"),
    ("jackdaw", "jackdaw commit 000000000000 is not this module's"),
    ("route", "engine route None is not 'native'"),
    ("recovery_route", "recovery 1 engine route 'python' is not 'native'"),
    ("ao1", r"joker layer 'ao1' \(arm V3AO1\): AO is a script .* no-reorder \(V3\) copies only"),
    ("obs_v2", "trained on obs v2; the native scoring route scores obs v3 copies only"),
])
def test_copy_spec_refusals(tmp_path, case, match):
    eng = native_engine()
    if case == "missing":
        p = tmp_path / "s4b_s1" / "final.zip"
        p.parent.mkdir()
        p.write_bytes(b"x")
    elif case == "not_native":
        p = write_run(tmp_path, "s4b_s1", {**V3_ARGS, "native": False})
    elif case == "recovery_flag":
        p = write_run(tmp_path, "s4b_s1", recoveries=[{"args": {**V3_ARGS, "max_steps": 700}, "engine": eng}])
    elif case == "engine_version":
        p = write_run(tmp_path, "s4b_s1", engine={**eng, "obs_version": "v1"})
    elif case == "digest":
        p = write_run(tmp_path, "s4b_s1", engine={**eng, "v2_digest": "0" * 64})
    elif case == "v3_no_reward":
        p = write_run(tmp_path, "s4b_s1", {k: v for k, v in V3_ARGS.items() if k != "reward"})
    elif case == "no_digest":
        p = write_run(tmp_path, "s4b_s1", engine={k: v for k, v in eng.items() if k != "v2_digest"})
    elif case == "jackdaw":
        p = write_run(tmp_path, "s4b_s1", engine={**eng, "jackdaw_source_commit": "0" * 40})
    elif case == "route":
        p = write_run(tmp_path, "s4b_s1", engine={k: v for k, v in eng.items() if k != "route"})
    elif case == "recovery_route":
        p = write_run(tmp_path, "s4b_s1", recoveries=[{"args": V3_ARGS, "engine": {**eng, "route": "python"}}])
    elif case == "ao1":
        p = write_run(tmp_path, "s4b_s1", AO1_ARGS)
    else:
        p = write_run(tmp_path, "s4b_s1", {**V3_ARGS, "obs_version": "v2", "actions": 640},
                      engine=native_engine(obs_version="v2"))
    with pytest.raises(SystemExit, match=match):
        ve.copy_spec(p)


def test_flags_are_checked_against_the_native_env(monkeypatch):
    """The v3 env flags pass through to the native scoring env; one without a flag refuses loudly (unit 6.3: the check
    reads native_env.NativeEnv, not evaluate.make_env)."""
    import native_env
    flags = ve.env_flags(V3_ARGS)
    assert {k: flags[k] for k in ("obs_version", "reward_mode", "shop_visit_cap", "max_steps")} == \
        {"obs_version": "v3", "reward_mode": "v3", "shop_visit_cap": 30, "max_steps": 1000}
    ve.check_make_env(flags)                                   # this checkout's NativeEnv takes every flag

    class OldNativeEnv:
        def __init__(self, seed_prefix="EVAL", honest_menu=True, discard_menu=False, actions=500, max_steps=600,
                     shop_actions=False, *, obs_version="v1"):
            raise AssertionError("never called")
    monkeypatch.setattr(native_env, "NativeEnv", OldNativeEnv)
    with pytest.raises(SystemExit, match=r"NativeEnv takes no \['reward_mode', 'shop_visit_cap'\]"):
        ve.check_make_env(flags)


V31_ARGS = {**V3_ARGS, "policy": "v31", "hand_cap": 32}


def test_hand_cap_from_the_manifest_into_the_flags(tmp_path):
    """v3.1 build plan 4: hand_cap 32 reaches make_env's flags (and so the identity); 8, given or absent, adds nothing,
    so every v3.0 copy keeps its flags; a recovery that changes it is refused."""
    assert ve.env_flags(V31_ARGS)["hand_cap"] == 32
    assert ve.env_flags({**V31_ARGS, "hand_cap": 8}) == ve.env_flags({k: v for k, v in V31_ARGS.items() if k != "hand_cap"})
    assert "hand_cap" not in ve.env_flags({**V31_ARGS, "hand_cap": 8})
    eng = native_engine()
    p = write_run(tmp_path, "v3_1_s1", V31_ARGS, engine=eng, recoveries=[{"args": {**V31_ARGS, "hand_cap": 8}, "engine": eng}])
    with pytest.raises(SystemExit, match="recovery 1 changes env flags {'hand_cap': \\(32, 8\\)}"):
        ve.copy_spec(p)


def test_hand_cap_copy_accepted_by_the_native_env():
    flags = ve.env_flags(V31_ARGS)
    assert flags["hand_cap"] == 32
    ve.check_make_env(flags)                                 # Track N: native_env.NativeEnv takes hand_cap


def test_duplicate_names_and_mixed_flags_refused(tmp_path):
    a = write_run(tmp_path / "x", "s4b_s1")
    b = write_run(tmp_path / "y", "s4b_s1")
    with pytest.raises(SystemExit, match="share a name"):
        ve.copy_specs([a, b])
    c = write_run(tmp_path / "z", "s4b_s2", {**V3_ARGS, "max_steps": 700})
    with pytest.raises(SystemExit, match="different env flags"):
        ve.copy_specs([a, c])


# ---------------------------------------------------------------------- the arm and the manifest key table (16 Dec)
# The launch args of A2's copy 1 (jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s1/manifest.json, read 16 Dec 2026). Its
# key set is the union of every v3.0, A, A2 and v3.1 manifest's args but hand_cap (V31_ARGS above).
A2_ARGS = {"timesteps": 30000000, "n_envs": 8, "n_steps": 1024, "batch_size": 2048, "lr": 0.0003, "ent_coef": 0.03,
           "gamma": 0.99, "max_steps": 1000, "no_shaping": False, "hand_features": False, "scored_menu": False,
           "honest_menu": True, "legacy_encoding": False, "raw": False, "run_name": "v3_0_short_s1", "seed": 1,
           "subproc": False, "shop": "none", "shop_pool": 0, "torch_threads": 2, "device": "cpu", "resume": None,
           "init_from": None, "net_arch": None, "activation": "tanh", "menu_init": None, "discard_menu": True,
           "discard_draws": 6, "actions": 2304, "native": True, "native_threads": 3, "seed_in_prefix": True,
           "shop_actions": True, "n_epochs": 5, "freeze_trunk": False, "resume_lr": None, "resume_ent_coef": None,
           "spectral_nudge": 0.0, "pack_rules": False, "am_rule": False, "shop_swaps": False, "policy": "v3",
           "obs_version": "v3", "shop_visit_cap": 30, "reward": "v3", "gae_lambda": 0.95, "lr_schedule": "linear",
           "lr_final": 3e-05, "ent_schedule": "linear", "ent_final": 0.005, "schedule_steps": 30000000,
           "norm_reward": True, "joker_layer": "ao1", "keep_ckpt": 2, "stop_at": "07:40", "keep_ckpt_at": [500000]}


def test_the_arm_follows_the_manifest_joker_layer(tmp_path):
    """ao1 -> V3AO1 (every run before 16 Dec 2026, A2 and v3.1 included); absent or None -> V3; the env flags do not
    depend on it. Unit 6.3: copy_spec refuses a V3AO1 copy (AO is a script the native route does not run), so
    v3_eval on this checkout scores V3 copies only; old V3AO1 results still read (test_a_v3_results_file_reads_as_v3)."""
    no_ao = {k: v for k, v in A2_ARGS.items() if k != "joker_layer"}
    assert ve.manifest_arm(A2_ARGS, "a2") == "V3AO1" and ve.manifest_arm({**V31_ARGS, **A2_ARGS}, "v31") == "V3AO1"
    assert ve.manifest_arm(no_ao, "noao") == ve.manifest_arm({**no_ao, "joker_layer": None}, "none") == "V3"
    assert ve.env_flags(no_ao) == ve.env_flags(A2_ARGS)
    with pytest.raises(SystemExit, match=r"no-reorder \(V3\) copies only"):
        ve.copy_spec(write_run(tmp_path, "a_s1", AO1_ARGS))
    assert ve.copy_spec(write_run(tmp_path, "b_s1", V3_ARGS))["arm"] == "V3"


@pytest.mark.parametrize("change, match", [
    ({"joker_layer": "record"}, "joker_layer 'record' has no evaluation arm"),
    ({"joker_layer": "ao2"}, "joker_layer 'ao2' has no evaluation arm"),
    ({"late_starts": "bank"}, r"manifest args \['late_starts'\] are not known to v3_eval"),
    ({"teacher_coef": 1.0, "v31_shop_direct": True}, r"manifest args \['teacher_coef', 'v31_shop_direct'\] are not known"),
    ({"scored_menu": True}, r"\{'scored_menu': True\} change play"),
    ({"spectral_nudge": 0.2}, r"\{'spectral_nudge': 0.2\} change play"),
    ({"shop": "C"}, r"\{'shop': 'C'\} change play"),
])
def test_unknown_keys_fixed_values_and_joker_layers_are_refused(tmp_path, change, match):
    """A manifest arg v3_eval does not know is refused by name (it used to be dropped), in the launch entry and in a
    recovery; so is a play-changing option at a value this route does not play."""
    with pytest.raises(SystemExit, match=match):
        ve.manifest_arm({**A2_ARGS, **change}, "x")
    with pytest.raises(SystemExit, match=match):
        ve.copy_spec(write_run(tmp_path / "launch", "x_s1", {**V3_ARGS, **change}))
    eng = native_engine()
    with pytest.raises(SystemExit, match=f"recovery 1: .*{match}"):
        ve.copy_spec(write_run(tmp_path / "rec", "x_s1", recoveries=[{"args": {**V3_ARGS, **change}, "engine": eng}]))


def test_training_only_keys_are_ignored_and_absent_fixed_keys_pass():
    assert ve.manifest_arm({**A2_ARGS, "lr": 1.0, "seed": 9, "run_name": "z", "keep_ckpt_every": 0, "deal_seed": 3,
                            "ckpt_updates": 5, "reseed": True}, "x") == "V3AO1"
    assert ve.manifest_arm(V3_ARGS, "x") == "V3"                # no fixed key present
    jm_disc = {**V3_ARGS, "joker_moves": True, "slot_act": "silu",
               "jm_substep_gamma": 0.997, "jm_substep_lambda": 0.95}
    assert ve.manifest_arm(jm_disc, "jm_disc") == "V3"
    assert ve.env_flags(jm_disc)["joker_moves"] is True


def test_a_recovery_that_changes_the_joker_layer_is_refused(tmp_path):
    p = write_run(tmp_path, "s4b_s1", AO1_ARGS, recoveries=[{"args": V3_ARGS, "engine": native_engine()}])
    with pytest.raises(SystemExit, match=r"recovery 1 changes env flags \{'joker_layer': \('ao1', None\)\}"):
        ve.copy_spec(p)


def test_copies_with_different_arms_are_refused(tmp_path):
    """One arm per evaluation. Unit 6.3: an ao1 copy is refused by itself first, so mixed copies cannot reach the
    arm check through copy_specs; the check still guards the arm list and the readout of old results."""
    a = write_run(tmp_path / "x", "s4b_s1", AO1_ARGS)
    b = write_run(tmp_path / "y", "s4b_s2", V3_ARGS)
    with pytest.raises(SystemExit, match=r"no-reorder \(V3\) copies only"):
        ve.copy_specs([a, b])
    with pytest.raises(SystemExit, match=r"arms \['V3', 'V3AO1'\]"):
        ve.one_arm(["V3", "V3AO1"])
    mixed = copy.deepcopy(DATA)
    mixed["results"][1]["arm"] = "V3"
    with pytest.raises(SystemExit, match=r"arms \['V3', 'V3AO1'\]"):
        ve.summarize(mixed)


def test_a_v3_results_file_reads_as_v3():
    v3 = copy.deepcopy(DATA)
    for r in v3["results"]:
        r["arm"] = "V3"
    assert ve.results_arm(v3) == "V3" and ve.summarize(v3) == ve.summarize(DATA)


# ------------------------------------------------------------------------------- A7: no sell rule (fix1 B2)
def shop_head_copy(root: Path, name: str, sell_rule: str | None) -> Path:
    """A fresh ShopHeadPolicy copy on the obs v2 flags (the Python route), saved with `sell_rule` in its policy_kwargs
    (as derive_sell_rule.py saves one), beside a V3 manifest (copy_spec reads only the zip's saved kwargs)."""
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
    import v3_play
    p = shop_head_copy(tmp_path, "sellrule_s1", rule)
    assert ve.saved_sell_rule(p) == rule
    with pytest.raises(SystemExit, match=f"sell_rule '{rule}'"):
        ve.copy_spec(p)
    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    src = {"model": str(p), "flags": ve.env_flags(V3_ARGS), "trained_obs_version": "v3"}
    (ckpt / "sellrule_s1_V3.jsonl").write_text("")                # an (empty) cache the worker must not reach
    with pytest.raises(SystemExit, match=f"sell_rule '{rule}'"):
        v3_play.run_job(("sellrule_s1", 1, 1098052), str(ckpt), "", src)
    assert (ckpt / "sellrule_s1_V3.jsonl").read_text() == ""


def test_ordinary_shop_head_copy_accepted(tmp_path):
    pytest.importorskip("jackdaw._core")
    p = shop_head_copy(tmp_path, "plain_s1", None)
    spec = ve.copy_spec(p)
    assert ve.saved_sell_rule(p) is None and spec["name"] == "plain_s1"


def test_a_loaded_policy_with_a_sell_rule_is_refused():
    from types import SimpleNamespace

    import v3_play
    v3_play.refuse_scripted_policy(SimpleNamespace(policy=SimpleNamespace(sell_rule=None)), "plain")
    v3_play.refuse_scripted_policy(SimpleNamespace(policy=SimpleNamespace()), "no attribute")
    with pytest.raises(SystemExit, match="sell_rule 'mass'"):
        v3_play.refuse_scripted_policy(SimpleNamespace(policy=SimpleNamespace(sell_rule="mass")), "v3")


def test_unreadable_model_zip_refused(tmp_path):
    p = write_run(tmp_path, "s4b_s1", model=False)
    p.write_bytes(b"not a model")
    with pytest.raises(SystemExit, match="not a readable model zip"):
        ve.copy_spec(p)


# ------------------------------------------------------------------------------------------- end to end (tiny)
def driver_copy(root: Path, name: str) -> Path:
    """A copy of the unit 6 driver model (tests/unit6_support.py, read only) under a SYNTHETIC training manifest: the
    driver's launch args without its joker layer (it trained with AO1, so its own manifest is refused), and its engine
    block with this checkout's route, v2 digest and jackdaw commit (it trained on 0.2.3). Its play only drives the
    games; it is never a result."""
    import shutil

    import unit6_support as u
    u.driver()                                                # fails (not skips) when the model is missing
    m = json.loads((u.DRIVER.parent / "manifest.json").read_text())
    args = {k: v for k, v in m["args"].items() if k != "joker_layer"}
    d = root / name
    d.mkdir(parents=True)
    shutil.copyfile(u.DRIVER, d / "final.zip")
    (d / "manifest.json").write_text(json.dumps({"args": args, "engine": {**m["engine"], **native_engine(
        module_sha256=m["engine"]["module_sha256"])}, "synthetic": "unit 6.3 test manifest over the A2 driver model"}))
    return d / "final.zip"


def tiny_eval(root: Path) -> dict:
    """2 driver copies, 2 fresh deals each, played on the native route, resumed, and a changed restart refused."""
    import multiprocessing as mp
    models = [driver_copy(root / "runs", f"unit6drv_s{k}") for k in (1, 2)]
    specs = ve.copy_specs(models)
    saved = dict(ve.BLOCKS)
    ve.BLOCKS["S4B_TEST"] = 1098050                       # fresh deals; never a v3 block on this machine
    try:
        out = root / "out"
        data = ve.play(specs, "S4B_TEST", 2, out, workers=2, chunks=2, mp_context=mp.get_context("spawn"))
        lines = {p.name: p.read_text() for p in (out / "ckpt").iterdir()}
        again = ve.play(specs, "S4B_TEST", 2, out, workers=1, chunks=2)          # resumed from the checkpoints
        assert {p.name: p.read_text() for p in (out / "ckpt").iterdir()} == lines   # T6: a matching restart reuses
        with pytest.raises(SystemExit, match="pins another evaluation"):
            ve.play(specs, "S4B_TEST", 1, out, workers=1)
        with pytest.raises(SystemExit, match="pins another evaluation"):    # unit 6.4: the check setting is pinned
            ve.play(specs, "S4B_TEST", 2, out, workers=1, chunks=2, joker_order=False)
    finally:
        ve.BLOCKS.clear()
        ve.BLOCKS.update(saved)
    return {"out": out, "data": data, "again": again, "specs": specs}


@pytest.fixture(scope="module")
def tiny_run_v3(tmp_path_factory):
    return tiny_eval(tmp_path_factory.mktemp("v3e_native"))


def test_tiny_v3_run_plays_arm_v3_and_passes_the_no_reorder_check(tiny_run_v3, capsys):
    """A copy whose manifest has no joker layer plays arm V3 on the native route: its checkpoints and jobs are named
    V3, the pin records V3, the route and the engine block, no game fires AO or makes a scripted swap, and ao_check
    (CLI rule, no exempt set) and finalize_panel pass."""
    import ao_check
    import finalize_panel as fp
    import native_eval as ne
    out = tiny_run_v3["out"]
    pin = json.loads((out / "v3_eval.json").read_text())
    assert pin["arm"] == "V3" and pin["route"] == "native" and pin["engine"] == ne.engine_block()
    assert sorted(p.name for p in (out / "ckpt").iterdir()) == sorted(
        f"{s['name']}_V3_part{c}of2.jsonl" for s in tiny_run_v3["specs"] for c in (0, 1))
    on_disk = json.loads((out / "results.json").read_text())
    for r in on_disk["results"]:
        assert r["arm"] == "V3" and [x["seed"] for x in r["rows"]] == [1098050, 1098051] and len(r["mech"]) == 2
        assert r["ao_log"] == [] and not any("ao_firings" in x or "rule_swaps" in x for x in r["rows"])
        assert r["identity"]["engine"] == ne.engine_block() and r["identity"]["code"] == ne.code_pins()
        assert r["identity"]["joker_order"]["on"] and len(r["joker_order"]) == len(r["hands"]) > 0   # unit 6.4
    assert pin["joker_order"]["on"] is True
    assert ao_check.failures(on_disk) == []
    s = ve.summary_only(out)
    assert (s["pooled"]["ao1_firings"], s["pooled"]["games"]) == (0, 4)
    jo = s["pooled"]["joker_order"]
    assert jo["hands"] == sum(len(r["hands"]) for r in on_disk["results"]) and jo["selfcheck_mismatch"] == 0
    assert "arm V3\n" in capsys.readouterr().out
    import shutil
    done = shutil.copytree(out, out.parent / "finalized")          # finalize compresses: keep the fixture's output
    assert "results.json" in fp.finalize(done)


def test_tiny_run_output_is_a_standard_panel_output(tiny_run_v3):
    out, data = tiny_run_v3["out"], tiny_run_v3["data"]
    on_disk = json.loads((out / "results.json").read_text())         # written by the resumed (second) play
    assert on_disk == json.loads(json.dumps(tiny_run_v3["again"]))
    assert (on_disk["seed_offset"], on_disk["n"]) == (1098050, 2)
    import finalize_panel as fp
    fp.check_complete(on_disk, "tiny")                        # every job covers 1098050..1098051 once
    for r in on_disk["results"]:
        assert all(sum(m["actions"].values()) == m["agent_steps"] > 0 for m in r["mech"])   # the crate's own count
        assert r["identity"]["obs"]["trained_obs_version"] == "v3"
        assert all(x["masked_taken"] == 0 and not x["dead_end"] for x in r["rows"])
        beaten = Counter(b["seed"] for b in r["blinds"] if b["outcome"] == "beaten")
        assert all(x["blinds"] == beaten[x["seed"]] for x in r["rows"])
    first, second = on_disk["results"]                         # two copies of one model play the same games
    assert [x["blinds"] for x in first["rows"]] == [x["blinds"] for x in second["rows"]]
    timeless = lambda res: [{k: v for k, v in r.items() if k != "seconds"} for r in res]   # noqa: E731
    same = lambda res: json.dumps(timeless(res), sort_keys=True)   # noqa: E731 (NaN visit fields != themselves)
    assert same(tiny_run_v3["again"]["results"]) == same(data["results"])


def test_tiny_run_summary_only_reads_plain_and_gz(tiny_run_v3, tmp_path, capsys):
    import gzip
    import shutil
    s = ve.summary_only(tiny_run_v3["out"])
    assert s["pooled"]["games"] == 4 and s["pooled"]["copies"] == 2
    assert s["pooled"]["mechanics_games"] == 4 and s["pooled"]["masked_taken"] == 0
    gz = tmp_path / "gz"
    gz.mkdir()
    shutil.copy(tiny_run_v3["out"] / "results.json", gz / "results.json")
    with open(gz / "results.json", "rb") as f, gzip.open(gz / "results.json.gz", "wb") as g:
        g.write(f.read())
    (gz / "results.json").unlink()
    assert ve.summary_only(gz) == s
    assert "pooled" in capsys.readouterr().out


def test_an_ao1_copy_is_refused_before_any_game(tmp_path):
    """The V3AO1 tiny run of before unit 6.3 becomes a refusal: an ao1 copy stops in copy_specs, before any output."""
    p = write_run(tmp_path / "runs", "a2tiny_s1", AO1_ARGS)
    with pytest.raises(SystemExit, match=r"no-reorder \(V3\) copies only"):
        ve.copy_specs([p])
    assert not (tmp_path / "out").exists()


# ----------------------------------------------------------------------------------- T6 cache and route refusals
def test_cached_lines_from_another_engine_or_route_are_refused(tmp_path):
    """A checkpoint line whose identity names another engine block (the Python route's wheel, another module build),
    another joker-order check setting or configuration, or another mechanics version (unit 6.4) is refused before the
    model loads; an obs v2 copy is refused before anything."""
    import v3_play
    spec = ve.copy_spec(driver_copy(tmp_path / "runs", "unit6drv_s1"))
    th = v3_play.THRESHOLDS
    src = {k: spec[k] for k in ("model", "flags", "trained_obs_version")}
    ident = v3_play.identity(spec["model"], spec["flags"], "v3")
    assert ident["engine"]["route"] == "native" and "code" in ident
    assert ident["joker_order"]["on"] is True and ident["mech"] == {"version": ve.MECH_VERSION}
    engines = ({"route": "python"}, {"module_sha256": "1" * 64},
               {"version": "1.3.0", "wheel": "jackdaw", "wheel_sha256": "2" * 64})
    others = [*({**ident, "engine": {**ident["engine"], **change}} for change in engines),
        {**ident, "joker_order": {**ident["joker_order"], "on": False}},
        {**ident, "joker_order": {**ident["joker_order"], "full_max": 8}}, {**ident, "mech": {"version": 1}}]
    for k, other in enumerate(others):
        ckpt = tmp_path / f"ckpt{k}"
        ckpt.mkdir()
        line = {"thresholds": th, "identity": other, "row": {"seed": 1098530}, "events": [], "hand_events": [],
                **{s: [] for s in v3_play.GAME_STREAMS}, "seconds": 1.0}
        (ckpt / f"{spec['name']}_V3.jsonl").write_text(json.dumps(line) + "\n")
        with pytest.raises(SystemExit, match="cached games from another model, engine"):
            v3_play.run_job((spec["name"], 1, 1098530), str(ckpt), "", src)
    with pytest.raises(SystemExit, match="obs v3 copies only"):
        v3_play.run_job((spec["name"], 1, 1098530), None, "", {**src, "flags": ve.env_flags(V2_ARGS)})


@pytest.mark.parametrize("change", ["engine", "code", "mech", "training_module"])
def test_a_restart_with_another_engine_or_code_is_refused(tmp_path, change):
    """DIR/v3_eval.json pins the route, the engine block, the scoring code and the mechanics version (checkpoint 2
    review, Neon) and each copy's training modules: a restart on another module build, after an edit to the recorder
    or the joker-order check, or with a copy retrained on another module is refused before any worker starts."""
    out = tmp_path / "out"
    out.mkdir()
    spec = ve.copy_spec(driver_copy(tmp_path / "runs", "unit6drv_s1"))
    doc = ve.pin_doc([spec], "V3_DEV", 1)
    assert set(doc["code"]) == {"native_eval.py", "joker_order_check.py"} and doc["mech"] == {"version": ve.MECH_VERSION}
    if change == "engine":
        doc["engine"]["module_sha256"] = "3" * 64
    elif change == "code":
        doc["code"]["joker_order_check.py"] = "3" * 64
    elif change == "mech":
        doc["mech"]["version"] = ve.MECH_VERSION - 1
    else:
        doc["copies"][spec["name"]]["training_module_sha256s"] = ["3" * 64]
    (out / "v3_eval.json").write_text(json.dumps(doc))
    with pytest.raises(SystemExit, match="pins another evaluation"):
        ve.play([spec], "V3_DEV", 1, out, workers=1)


# ------------------------------------------------------------------------------------- T7 cut-off (in process)
def test_t7_v3_eval_runs_with_the_python_route_cut_off(tmp_path, monkeypatch):
    """A tiny v3_eval run, in process (the pool replaced by an in-process map, so the cut-off reaches the worker
    code): `evaluate` and `compat_env` unimportable and `RunWrapper.__init__` raising. Importing v3_eval and the
    native scoring modules in a fresh interpreter loads neither module."""
    import subprocess

    import torch

    import balatro_wrappers as bw

    import ao_check
    code = ("import sys; sys.path.insert(0, 'scripts'); import v3_eval, v3_play, "
            "native_env, native_eval, blind_recorder, crash_capture; "
            "print(sorted(m for m in ('evaluate', 'compat_env', 'balatro_wrappers') if m in sys.modules))")
    got = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert got.stdout.strip() == "[]", got.stdout + got.stderr

    def refuse(*a, **k):
        raise AssertionError("RunWrapper built on the native route")

    class InProcess:
        def __init__(self, workers, mp_context=None, initializer=None, initargs=()):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def map(self, fn, tasks):
            return [fn(t) for t in tasks]
    monkeypatch.setattr(bw.RunWrapper, "__init__", refuse)
    monkeypatch.setitem(sys.modules, "evaluate", None)
    monkeypatch.setitem(sys.modules, "compat_env", None)
    monkeypatch.setattr(ve, "ProcessPoolExecutor", InProcess)
    monkeypatch.setitem(ve.BLOCKS, "T7_TEST", 1098530)
    threads = torch.get_num_threads()
    try:
        specs = ve.copy_specs([driver_copy(tmp_path / "runs", "unit6drv_s1")])
        data = ve.play(specs, "T7_TEST", 2, tmp_path / "out", workers=1)
    finally:
        torch.set_num_threads(threads)
    (r,) = data["results"]
    assert r["arm"] == "V3" and [x["seed"] for x in r["rows"]] == [1098530, 1098531] and len(r["mech"]) == 2
    assert ao_check.failures(data) == [] and ve.summarize(data)["pooled"]["games"] == 2


# ------------------------------------------------------------------------------------------- readout on real games
def test_readout_on_real_games():
    """About 20 driver games on the native face through v3_play's play loop and readers (BlindRecorder,
    MechanicsWrapper, HandEventWrapper), summarised: blinds stream agrees with run/blinds_beaten, kinds come out as named kinds, the
    mechanics count every agent step, each recorded skip names the blind the step skipped and a tag, each redemption
    a voucher key. Deals 1098060-1098079."""
    pytest.importorskip("jackdaw._core")
    import numpy as np

    import rust_shop_state as rs3
    import v3_play
    sys.path.insert(0, str(ROOT / "tests"))
    import shop09_support as S
    from blind_recorder import BlindRecorder
    from native_eval import make_env, run_of
    rec = BlindRecorder(make_env(**ve.env_flags(V3_ARGS)))
    mech = ve.MechanicsWrapper(rec)
    env = v3_play.HandEventWrapper(mech)
    rw, rng = run_of(env), np.random.default_rng(1098060)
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
    res = {"agent": "drv", "arm": "V3", "rows": [], "blinds": [], "game_end": [], "mech": []}
    for seed in range(1098060, 1098080):
        row = v3_play.play_game(env, Driver(), seed, [])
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
    assert s["ante_boss_beaten"][1] > 0 and s["ao1_firings"] == 0 and s["mean_blinds"] > 0


# ------------------------------------------------------------------------------------ v3.1 hand sizes (amendment 2)
def test_readout_hand_sizes_and_wins_by_a_hand_above_8():
    d = copy.deepcopy(DATA)
    sizes = {"run_s1": [(13, 4, 0, 2), (8, 0, 0, 0), (8, 0, 0, 0)], "run_s2": [(9, 1, 0, 0), (8, 0, 0, 0), (33, 3, 1, 0)]}
    for r in d["results"]:
        for m, (mx, o8, o32, ov) in zip(r["mech"], sizes[r["agent"]]):
            m.update(max_hand_len=mx, hand_over_8=o8, hand_over_32=o32, hand_ref_overflow=ov)
    s = ve.summarize(d)
    c1, p = s["copies"]["run_s1"], s["pooled"]
    assert (c1["max_hand_len"], c1["hand_decisions_over_8"], c1["hand_decisions_over_32"], c1["hand_ref_overflow"]) == (13, 4, 0, 2)
    assert c1["win_rate_by_hand_above_8"] == {"above_8": {"games": 1, "wins": 1, "win_rate": 1.0},
                                              "at_most_8": {"games": 2, "wins": 0, "win_rate": 0.0}}
    assert (p["max_hand_len"], p["hand_decisions_over_32"], p["hand_ref_overflow"]) == (33, 1, 2)
    assert p["win_rate_by_hand_above_8"]["above_8"] == {"games": 3, "wins": 2, "win_rate": 2 / 3}
    plain = ve.summarize(copy.deepcopy(DATA))["pooled"]                  # outputs written before amendment 2
    assert (plain["max_hand_len"], plain["hand_ref_overflow"], plain["win_rate_by_hand_above_8"]) == (None, None, None)


def test_mechanics_wrapper_counts_hand_sizes_on_obs_v3():
    """Natural obs v3 play on the native face (the v3_eval route since unit 6.3): every agent hand-play decision is
    seen, the longest hand is at least 8 and at most the snapshot's; at a clipped reading (v3[V3_HAND] = 1) the
    snapshot's hand length is used."""
    import numpy as np

    from native_eval import make_env
    from native_eval import run_of as run_wrapper_of
    from v3_shapes import V3_HAND
    mech = ve.MechanicsWrapper(make_env(**ve.env_flags(V3_ARGS)))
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
    assert decisions > 10 and h["max_hand_len"] >= 8 and h["hand_over_32"] == 0 and h.get("hand_ref_overflow") is None
    assert h["hand_over_8"] <= decisions
    mech._obs = {**mech._obs, "global": obs["global"].copy(), "v3": obs["v3"].copy()}   # noqa: SLF001
    mech._obs["global"][1], mech._obs["v3"][V3_HAND] = 1.0, 1.0
    import rust_shop_state as rs3
    n = len(rs3.snapshot_of(run_wrapper_of(mech).cache).raw.get("hand") or [])
    mech.hand["max_hand_len"] = 0
    mech._hand_size(run_wrapper_of(mech))                                  # noqa: SLF001
    assert mech.hand["max_hand_len"] == n


@pytest.fixture
def valid_tiny(tiny_run_v3, tmp_path, monkeypatch):
    """A writable copy of the tiny run as a valid panel for scripts/panel_valid.py: its block, 2 deals and 2 copies
    patched in, and each driver copy's final.zip on an artifacts.jsonl line (the trainer writes one; driver_copy
    does not)."""
    import hashlib
    import shutil

    import panel_valid
    monkeypatch.setitem(ve.BLOCKS, "S4B_TEST", 1098050)    # tiny_eval's block, removed again after it played
    monkeypatch.setattr(panel_valid, "BLOCK", "S4B_TEST")
    monkeypatch.setattr(panel_valid, "N_DEALS", 2)
    monkeypatch.setattr(panel_valid, "SEEDS", (1, 2))
    for s in tiny_run_v3["specs"]:
        m = Path(s["model"])
        (m.parent / "artifacts.jsonl").write_text(json.dumps(
            {"file": "final.zip", "run": m.parent.name, "sha256": hashlib.sha256(m.read_bytes()).hexdigest()}) + "\n")
    return panel_valid, shutil.copytree(tiny_run_v3["out"], tmp_path / "out")


def test_panel_valid_seeds_name_the_copies(valid_tiny):
    """--seeds (a second batch of copies, such as s4-s6): the gate wants exactly those copies, and the default stays
    the module's SEEDS."""
    pv, out = valid_tiny
    assert pv.problems(out) == [] and pv.problems(out, seeds=(1, 2)) == []
    bad = pv.problems(out, seeds=(4, 5))
    assert any(x.startswith("copies:") and "_s4, _s5" in x for x in bad), bad


def _edit_results(out: Path, change) -> None:
    d = json.loads((out / "results.json").read_text())
    change(d["results"])
    (out / "results.json").write_text(json.dumps(d))


@pytest.mark.parametrize("what, change, says", [
    ("masked action", lambda r: r[0]["rows"][0].update(masked_taken=1), "masked_taken 1"),
    ("dead end", lambda r: r[0]["rows"][0].update(dead_end=1), "dead_ends 1"),
    ("truncation", lambda r: r[1]["game_end"][0].update(outcome="truncated"), "truncations 1"),
    ("a game without game_end", lambda r: r[0]["game_end"].pop(0), "game_end"),
    ("a deal not played", lambda r: r[0]["rows"].pop(0), "games:"),
    ("a deal played twice", lambda r: r[0]["rows"].append(r[0]["rows"][0]), "more than once"),
    ("an AO firing", lambda r: r[0]["rows"][0].update(ao_firings=1), "ao_check:"),
    ("a fourth result", lambda r: r.append({**r[0], "agent": "other_s9"}), "one result per pinned copy"),
    ("another copy's model", lambda r: r[0].update(model=r[1]["model"], identity={
        **r[0]["identity"], "model_sha256": r[1]["identity"]["model_sha256"]}), "played model"),
    ("another arm", lambda r: r[0].update(arm="V3AO1"), "arm V3AO1"),
    ("the joker-order check off", lambda r: (r[0]["identity"].update(joker_order={"on": False}), r[0].pop("joker_order")),
     "without the joker-order check"),
])
def test_panel_valid_refuses_each_broken_panel(valid_tiny, what, change, says):
    """Checkpoint 3 (Astra blocker 2): the panel validity gate passes the tiny run and refuses, naming the cause, a
    masked action, a dead end, a truncation, a missing game_end row, a gap, a repeat, an AO firing or a stray result."""
    pv, out = valid_tiny
    assert pv.problems(out) == []
    _edit_results(out, change)
    bad = pv.problems(out)
    assert bad and any(says in x for x in bad), (what, bad)


def test_panel_valid_refuses_wrong_models_and_deals(valid_tiny, tiny_run_v3, monkeypatch):
    """The expected copies, the deal count and each model's identity against the pin and its run folder's ledger."""
    pv, out = valid_tiny
    monkeypatch.setattr(pv, "SEEDS", (1, 2, 3))
    assert any(x.startswith("copies:") for x in pv.problems(out))
    monkeypatch.setattr(pv, "SEEDS", (1, 2))
    monkeypatch.setattr(pv, "N_DEALS", 1000)
    assert any(x.startswith("deals:") for x in pv.problems(out))
    monkeypatch.setattr(pv, "N_DEALS", 2)
    assert any(x.startswith("copies:") for x in pv.problems(out, run="v3_noao")) and pv.problems(out, run="unit6drv") == []
    ledger = Path(tiny_run_v3["specs"][0]["model"]).parent / "artifacts.jsonl"
    good = ledger.read_text()
    try:
        ledger.write_text(good.replace('"sha256": "', '"sha256": "0'))
        assert any("artifacts.jsonl final.zip line" in x for x in pv.problems(out))
    finally:
        ledger.write_text(good)
    assert pv.problems(out) == []


def test_panel_valid_refuses_another_deal_range(valid_tiny):
    """Checkpoint 3 re-check (Astra 2): a results.json or pin on other deals than the block's is refused, even when
    the deals inside match its own offset."""
    pv, out = valid_tiny
    for f in ("results.json", "v3_eval.json"):
        good = (out / f).read_text()
        (out / f).write_text(json.dumps({**json.loads(good), "seed_offset": 1200000}))
        assert any(x.startswith("deals:") and "offset 1200000" in x for x in pv.problems(out)), f
        (out / f).write_text(good)
    assert pv.problems(out) == []


def test_export_reads_the_validated_summary_not_a_stale_file(valid_tiny):
    """Checkpoint 3 re-check (Astra 3): the exported wins come from results.json, never from an edited summary.json."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_rows", ROOT / "notes/decisions/v3/ablation_a/export_rows.py")
    er = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(er)
    pv, out = valid_tiny
    s = pv.validated_summary(out)
    stale = json.loads(json.dumps(s))
    for c in [*stale["copies"].values(), stale["pooled"]]:
        c["wins"] = c["wins"] + 42
    (out / "summary.json").write_text(json.dumps(stale))
    rows = er.rows(out, "r", 1, "c")
    wins = er.HEADER.index("wins")
    assert [r[wins] for r in rows] == [c["wins"] for c in [*s["copies"].values(), s["pooled"]]]


def test_panel_valid_refuses_another_identity(valid_tiny):
    """A native pin: the route, the joker-order check and each result's engine and scoring code must be the pin's."""
    pv, out = valid_tiny
    pin = json.loads((out / "v3_eval.json").read_text())
    (out / "v3_eval.json").write_text(json.dumps({**pin, "joker_order": {**pin["joker_order"], "on": False}}))
    assert any(x.startswith("identity: route") for x in pv.problems(out))
    (out / "v3_eval.json").write_text(json.dumps(pin))
    _edit_results(out, lambda r: r[1]["identity"]["engine"].update(module_sha256="0" * 64))
    assert any("unit6drv_s2 was played on another engine" in x for x in pv.problems(out))


@pytest.mark.parametrize("curves", [
    'run,step,metric,value\n"a,b",3,entropy_loss,-1\nx,bad,unused,bad\nx,2\n"a,b",3,entropy_loss,-2,extra\n',
    'value,metric,step,run\n-1,entropy_loss,3,"a,b"\nbad,unused,bad,x\n-2,entropy_loss,3,"a,b"\n',
])
def test_results_page_keeps_duplicate_curve_points_in_file_order(curves, tmp_path, monkeypatch):
    import build_results_page as page

    data = tmp_path / "data"
    data.mkdir()
    for path in page.DATA.iterdir():
        if path.name != "training_curves.csv":
            (data / path.name).symlink_to(path)
    (data / "training_curves.csv").write_text(curves)
    monkeypatch.setattr(page, "DATA", data)
    monkeypatch.setattr(page, "OUT", tmp_path / "results.html")
    page.main()
    payload = page.OUT.read_text().split('<script id="data" type="application/json">')[1].split("</script>")[0]
    assert json.loads(payload)["series"] == {"entropy_loss": {"a,b": [[3, -1.0], [3, -2.0]]}}


def test_results_page_reads_the_whole_csv_before_converting_steps(tmp_path, monkeypatch):
    import csv
    import build_results_page as page

    monkeypatch.setattr(page, "DATA", tmp_path)
    monkeypatch.setattr(page, "OUT", tmp_path / "results.html")
    (tmp_path / "training_curves.csv").write_text(
        "run,step,metric,value\nx,bad,entropy_loss,-1\n" + "x" * (csv.field_size_limit() + 1))
    with pytest.raises(csv.Error):
        page.main()
    assert not page.OUT.exists()


def test_tiny_run_rows_are_filed_and_shown_under_their_engine(valid_tiny, tmp_path, monkeypatch):
    """Unit 7 (1.3.0 plan section 4): an evaluation's rows go to its engine's file (build_results_page.V3_ROW_FILES),
    read from the pin's engine block, and the results page labels every v3 row with that version. A pin with no
    engine block (before unit 6.3) is 0.2.3; the recorded 0.2.3 rows stay in data/v3/. No row of an invalid panel
    is exported (checkpoint 3)."""
    import importlib.util
    import shutil

    import build_results_page as brp
    spec = importlib.util.spec_from_file_location("export_rows", ROOT / "notes/decisions/v3/ablation_a/export_rows.py")
    er = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(er)
    out = valid_tiny[1]
    (out / "summary.json").write_text(json.dumps(ve._round(ve.summarize(json.loads((out / "results.json").read_text())))))
    assert er.engine_of(json.loads((out / "v3_eval.json").read_text())) == "1.3.0"
    assert er.engine_of(json.loads((ROOT / "data/v3/v3_0_short_30M_V3_DEV_v3_eval.json").read_text())) == "0.2.3"
    rows = er.rows(out, "tiny", 0, "test")
    assert [r[1] for r in rows] == ["unit6drv_s1", "unit6drv_s2", "pooled"] and {r[6] for r in rows} == {"V3"}
    assert [r[er.HEADER.index("ao1_firings")] for r in rows] == [0, 0, 0]
    data = tmp_path / "data"
    shutil.copytree(ROOT / "data/v3", data / "v3")
    monkeypatch.setattr(er, "DATA", data)
    with pytest.raises(SystemExit, match="jackdaw 1.3.0"):
        er.append_rows(out, data / "v3/v3_dev_eval.csv", rows)
    new = data / "jackdaw_1.3.0/v3_dev_eval.csv"
    er.append_rows(out, new, rows)
    lines = new.read_text().splitlines()
    assert lines[0].split(",") == er.HEADER and len(lines) == 4
    assert (data / "v3/v3_dev_eval.csv").read_bytes() == (ROOT / "data/v3/v3_dev_eval.csv").read_bytes()
    monkeypatch.setattr(brp, "DATA", data)
    table = brp.v3_table()
    assert "<td>tiny</td><td>unit6drv_s1</td><td>jackdaw 1.3.0</td><td>V3</td>" in table
    assert "<td>v3.0-short</td><td>v3_0_short_s1</td><td>jackdaw 0.2.3</td><td>V3AO1</td>" in table
    _edit_results(out, lambda r: r[0]["rows"][0].update(masked_taken=1))
    with pytest.raises(SystemExit, match="the panel is not valid"):
        er.rows(out, "tiny", 0, "test")
