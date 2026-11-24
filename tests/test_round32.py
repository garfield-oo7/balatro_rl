"""Round 32 (round32_plan.md v4 sections 2, 3, 5 and 11; build brief deliverable 6): the route S admission, the capture
(read neutrality, on/off identity, the lossless public/hidden split, kind a/b/c rows, RR78 firing records, fixtures,
offer fates) and the mask classes.

The game fixture is the shop07 stored Ante 5 shop with a full board of five jokers and $60 (`tests/test_shop07_ao.
board_snap`), played by the preference stub (`tests/test_shop06_af.PrefModel`) in arm RRAO: RR's rerolls and trades and
AO's swaps run through the same hooks as LHF2RR78AOa4's (the hooks sit in the play loop's `ctrl.rr` and AO blocks, not
in the arm). It plays in seconds and never touches a reserved deal (seed 797001, `check_deal` bypassed)."""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("jackdaw._core")

import round32_capture as rc  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

ARM = "LHF2RR78AOa4"
PIN = rss.ROUND32_LIST_SHA256["sample"]
ADM = json.dumps({"route": "S", "list": "sample", "sha256": PIN})
TIMING = {"seconds", "rr_seconds"}


def sample() -> list[dict]:
    return rss.round32_list("sample")


def agent(copy_: int) -> str:
    return rss.ROUND32_AGENT.format(copy_)


@pytest.fixture
def adm(monkeypatch):
    for e in (rss.ROUND29_ADMISSION_ENV, rss.ROUND30_ADMISSION_ENV, rss.ROUND31_ADMISSION_ENV):
        monkeypatch.delenv(e, raising=False)
    monkeypatch.setenv(rss.ROUND32_ADMISSION_ENV, ADM)
    rss._round32_memo.clear()                                   # noqa: SLF001
    yield
    rss._round32_memo.clear()                                   # noqa: SLF001


# ------------------------------------------------------------------------------------------------ admission
def test_lists_match_their_pins_and_identity_is_a_subset_of_the_sample():
    rows = sample()
    assert len(rows) == 1655 and len({(r["copy"], r["deal"]) for r in rows}) == 1655
    assert [int(r["run_order"]) for r in rows] == list(range(1, 1656))
    keys = {(r["copy"], r["deal"]) for r in rows}
    ident = rss.round32_list("identity30")
    assert len(ident) == 30 and {(r["copy"], r["deal"]) for r in ident} <= keys
    rr = rss.round32_list("rr78_replay20")
    assert len(rr) == 20 and {(r["copy"], r["deal"]) for r in rr} <= keys
    assert all(980000 <= int(r["deal"]) <= 980999 for r in rows)


def test_route_s_admits_exactly_the_sample_copy_deals(adm):
    rows = sample()
    listed = {(int(r["copy"]), int(r["deal"])) for r in rows}
    for r in rows[:3] + rows[-3:]:
        rss.check_deal(int(r["deal"]), ARM, agent(int(r["copy"])))         # admitted: no refusal
        assert rss.round32_admits(int(r["deal"]), ARM, agent(int(r["copy"])))
    missing = next((c, d) for d in range(980000, 981000) for c in (1, 2, 3) if (c, d) not in listed)
    with pytest.raises(SystemExit):
        rss.check_deal(missing[1], ARM, agent(missing[0]))                 # a copy-deal outside the list
    first = rows[0]
    with pytest.raises(SystemExit):
        rss.check_deal(int(first["deal"]), "LH2RR78AOa4", agent(int(first["copy"])))   # another arm
    with pytest.raises(SystemExit):
        rss.check_deal(int(first["deal"]), ARM, None)                       # no named copy
    assert rss.round32_admits(int(first["deal"]), ARM, None, any_copy=True)


@pytest.mark.parametrize("deal", [981000, 982499, 983000, 985999, 953000, 955999, 100000])
def test_route_s_refuses_the_reserved_ranges(adm, deal):
    for c in (1, 2, 3):
        assert not rss.round32_admits(deal, ARM, agent(c))
        with pytest.raises(SystemExit):
            rss.check_deal(deal, ARM, agent(c))


def test_route_s_refuses_a_wrong_pin_an_edited_list_or_a_second_admission(adm, monkeypatch, tmp_path):
    r = sample()[0]
    deal, ag = int(r["deal"]), agent(int(r["copy"]))
    monkeypatch.setenv(rss.ROUND32_ADMISSION_ENV, json.dumps({"route": "S", "list": "sample", "sha256": "0" * 64}))
    assert not rss.round32_admits(deal, ARM, ag)
    monkeypatch.setenv(rss.ROUND32_ADMISSION_ENV, ADM)
    monkeypatch.setenv(rss.ROUND31_ADMISSION_ENV, json.dumps({"route": "P", "lists": []}))
    assert not rss.round32_admits(deal, ARM, ag)
    with pytest.raises(SystemExit):
        rss.check_deal(deal, ARM, ag)
    monkeypatch.delenv(rss.ROUND31_ADMISSION_ENV)
    edited = tmp_path / "sample.tsv"
    edited.write_bytes(rss.round32_list_path("sample").read_bytes() + b"\n")
    monkeypatch.setattr(rss, "round32_list_path", lambda name: edited)
    rss._round32_memo.clear()                                   # noqa: SLF001
    with pytest.raises(SystemExit):
        rss.round32_admits(deal, ARM, ag)


def test_without_the_admission_the_round29_refusal_stands(monkeypatch):
    monkeypatch.delenv(rss.ROUND32_ADMISSION_ENV, raising=False)
    r = sample()[0]
    with pytest.raises(SystemExit):
        rss.check_deal(int(r["deal"]), ARM, agent(int(r["copy"])))


def test_route_s_switches_the_records(adm):
    import rust_shop_panel as rsp
    assert rsp.route_records() == {"steps": True, "trace": True, "reset_hash": True}
    assert "R30_STREAMS" not in rsp.arm_streams(ARM) and rsp.arm_streams(ARM) == rsp.arm_streams(ARM, {})


def test_capture_refuses_off_route(monkeypatch):
    import rust_shop_panel as rsp
    monkeypatch.delenv(rss.ROUND32_ADMISSION_ENV, raising=False)
    monkeypatch.setattr(rsp, "agent_row", lambda a: ("x", {}))
    monkeypatch.setattr(rsp, "identity", lambda *a, **k: {})
    with pytest.raises(SystemExit, match="route S only"):
        rsp.run_job(("shop13c_s1+ov2", ARM, 1, 980607, {}), capture=True)


# ------------------------------------------------------------------------------------------------ the fixture game
FULL = [("j_cavendish", None), ("j_greedy_joker", None), ("j_joker", None), ("j_lusty_joker", None),
        ("j_gros_michel", None)]


def fixture_snap(dollars: int = 60, spec=FULL):
    import test_rs_support as S
    import test_shop07_ao as t7
    snap = t7.board_snap(S, spec)
    snap["game"]["dollars"] = dollars
    return snap


def play(snap, cap=None, arm: str = "RRAO", seed: int = 797001, prefs: dict | None = None):
    import test_rs_support as S
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    rw = RunWrapper(make_base_env())
    ev, trace, rh = [], [], []
    saved = rss.check_deal, rss.round32_admission
    rss.check_deal = lambda *a, **k: None                      # a fixture state, never a listed deal
    rss.round32_admission = lambda: {"route": "S"}             # route S's live event steps
    try:
        row = rss.play_seed(t6.Install(rw, snap, S), t6.PrefModel(rw, extra=prefs), rss.ShopController(arm), seed, ev,
                            trace=trace, capture=cap, reset_hash=rh)
    finally:
        rss.check_deal, rss.round32_admission = saved
    return {"row": row, "events": ev, "trace": [list(x) for x in trace], "reset_hash": rh[0]}


def untimed(v):
    if isinstance(v, dict):
        return {k: untimed(x) for k, x in v.items() if k not in TIMING}
    if isinstance(v, list):
        return [untimed(x) for x in v]
    return v


ANCHOR = {1: {"visit": "1", "step": "0", "firing_stop": "swap", "rerolls": "4"}}


@pytest.fixture(scope="module")
def game():
    snap = fixture_snap()
    off = play(snap)
    cap = rc.Capture(1, 797001, anchors=ANCHOR)
    on = play(snap, cap)
    return {"off": off, "on": on, "out": cap.finish()}


def test_fixture_game_has_rr_rerolls_trades_and_ao_swaps(game):
    row = game["on"]["row"]
    assert row["rr_rerolls"] >= 2 and row["rr_swaps"] >= 1 and row["ao_swaps"] >= 1


def test_capture_on_off_identity(game):
    """Plan 5(b) on a fixture: the post-reset hash, every resolved action and post-step hash (RR, R and AO helper
    steps included), the events and the row (timing fields removed) are equal with the capture off and on."""
    off, on = game["off"], game["on"]
    assert on["reset_hash"] == off["reset_hash"]
    assert on["trace"] == off["trace"] and len(on["trace"]) == on["row"]["engine_steps"]
    assert on["events"] == off["events"]
    assert json.dumps(untimed(on["row"]), sort_keys=True, default=str) == \
        json.dumps(untimed(off["row"]), sort_keys=True, default=str)


def test_capture_hooks_run_under_the_isolation_assert(monkeypatch):
    """Read neutrality: a hook that moves the env's table generator trips the play loop's assert."""
    cap = rc.Capture(1, 797001)
    real = cap.decision

    def noisy(rw, **kw):
        rw.env._np_rng.random()                                         # noqa: SLF001 (a read that mutates)
        return real(rw, **kw)
    cap.decision = noisy
    with pytest.raises(AssertionError, match="capture changed the game or a generator"):
        play(fixture_snap(), cap)


def test_capture_source_never_calls_the_mutating_or_simulating_reads():
    """No call in the capture module names a read that moves a generator, rebuilds the env's buffers, simulates or
    steps (phase0_code.md C2); `rw.action_table` is read as the stored table, never called."""
    import ast
    tree = ast.parse((ROOT / "scripts" / "round32_capture.py").read_text())
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(tree) if isinstance(n, ast.Call)}
    bad = {"check", "preview_play", "observation", "action_mask", "action_masks", "_enumerate_actions", "step",
           "clone", "freeze", "action_table", "table_for_game", "legal_actions"}
    assert not called & bad, called & bad


def test_decision_rows_cover_every_kind_and_resolve(game):
    out, on = game["out"], game["on"]
    rows = out["records"]["decisions"]
    kinds = [r["kind"] for r in rows]
    assert {"a", "b", "c"} <= set(kinds)
    assert all(r["resolved"] is not None for r in rows)
    keys = [(r["step"], r["order"]) for r in rows]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)
    trace = {s: (a, h) for s, a, h in on["trace"]}
    for r in rows:                                  # the resolved action is the one the trace executed at that step
        assert r["resolved"]["index"] == trace[r["step"]][0], r["row"]
    ex = out["records"]["executed"]
    assert [x["step"] for x in ex] == sorted(x["step"] for x in ex)
    shop_steps = [s for s, a, h in on["trace"] if s in {x["step"] for x in ex}]
    assert len(shop_steps) == len(ex)


def test_every_rr78_reroll_has_its_post_reroll_row_and_firing_record(game):
    rec = game["out"]["records"]
    rerolls = [x for x in rec["executed"] if x["type"] == rc.REROLL and x["rule"] == "RR"]
    b_rows = [r for r in rec["decisions"] if r["kind"] == "b"]
    assert len(rerolls) == len(b_rows) == game["on"]["row"]["rr_rerolls"]
    for x, b in zip(rerolls, b_rows):
        assert b["step"] == x["step"] + 1 and b["rr_firing"] and b["rr_next"]
    shelf_b = [s for s in rec["shelves"] if s["reason"] == "after_rr78_reroll"]
    assert len(shelf_b) == len(b_rows)
    for f in rec["rr_firings"]:
        assert [e["rerolls_before"] for e in f["evals"]] == list(range(len(f["evals"])))
        assert all(e["decision_row"] is not None for e in f["evals"])
        assert f["evals"][-1]["next"] == ("trade" if f["stop"] == "swap" else f"stop:{f['stop']}")
        assert len(f["helpers"]) == f["steps"] and all(h["hash_after"] for h in f["helpers"])
    trace = {s: h for s, a, h in game["on"]["trace"]}
    for f in rec["rr_firings"]:
        for h in f["helpers"]:
            assert trace[h["step"]] == h["hash_after"]


def test_r_pair_rows_are_scalar_only(game):
    pairs = game["out"]["records"]["r_pairs"]
    assert pairs
    for p in pairs:
        assert "post" not in p and "new" not in p
        assert all(v is None or isinstance(v, (int, float, str, bool)) for v in p.values())


def test_lossless_split_reassembles_to_the_boundary_hash(game):
    """Plan 3.2 item 4: each record's reassembled state hashes to the post-action hash of trace step s - 1, or the
    post-reset hash at s = 0."""
    out, on = game["out"], game["on"]
    post = {s: h for s, a, h in on["trace"]}
    for r in out["records"]["decisions"]:
        pub, hid = rc.record_state(out["public"], out["hidden"], r["public_ref"])
        want = on["reset_hash"] if r["step"] == 0 else post[r["step"] - 1]
        assert rc.boundary_hash(pub, hid) == want, r["row"]
        assert rc.public_sha(out["public"]["records"][r["public_ref"]]["parts"]) == r["public_sha256"]


def test_public_part_holds_only_allowlisted_paths(game):
    """Code review r1 B2: the public part holds the section 2 allowlist only (the schema tag, the phase, the slot counts
    and interest_amount are hidden); the decision rows keep the phase, the slot counts and the interest inputs."""
    out = game["out"]
    allowed = {rc._key(p) for p in rc.PUBLIC_ALLOWLIST} | {f"current_round/{f}" for f in rc.ROUND_TARGETS}  # noqa: SLF001
    for rec in out["public"]["records"]:
        assert set(rec["parts"]) <= allowed, set(rec["parts"]) - allowed
    for rec in out["hidden"]["records"]:
        assert {"rng", "run", "sets", "sim", "schema", "phase"} <= set(rec["parts"]["tree"])
        sets = out["hidden"]["blobs"][rec["parts"]["tree"]["sets"]]
        assert "used_vouchers" not in sets and {"used_jokers", "pool_flags"} <= set(sets)
        hg = out["hidden"]["blobs"][rec["parts"]["tree"]["game"]]
        assert {"joker_slots", "consumable_slots", "interest_amount"} <= set(hg) and "dollars" not in hg
    for r in out["records"]["decisions"]:
        assert r["phase"] in ("shop", "pack_opening") and isinstance(r["joker_slots"], int)
        assert isinstance(r["consumable_slots"], int) and isinstance(r["interest_amount"], int)
        assert not r.get("public_schema_failures")


def _state0(game):
    return rc.record_state(game["out"]["public"], None, 0)[0]


@pytest.mark.parametrize("edit", [
    lambda st, h: st.update(rng=h["tree"]["rng"]),                                    # the RNG made public
    lambda st, h: st.update(schema="round32"),                                        # a path outside the allowlist
    lambda st, h: st.update({"areas/deck": list(reversed(st["areas/deck"]))}),        # the deck in its dealt order
    lambda st, h: st.update({"current_round/idol_card": {"rank": "Ace"}}),            # an unheld joker's target
    lambda st, h: st.update({"game/dollars": "60"}),                                  # a value of the wrong type
    lambda st, h: st.update({"areas/jokers": [{"center": "j_joker"}]}),               # a card without its sort_id
])
def test_public_schema_refuses_a_record_outside_the_frozen_schema(game, edit):
    st = _state0(game)
    assert rc.public_schema_failures(st) == []
    h = rc.record_state(game["out"]["public"], game["out"]["hidden"], 0)[1]
    bad = dict(st)
    edit(bad, h)
    assert rc.public_schema_failures(bad)


def test_the_write_boundary_runs_the_readers_validator(game, monkeypatch):
    """Code review r2 B2: one validator at write and at read. A record of the wrong type or with a key outside the
    allowlist at any depth is refused at write (its public part left empty, the snapshot whole in the hidden part, the
    row flagged); the finished public document passes the reader's document check."""
    st = dict(_state0(game))
    st["game/dollars"] = "60"
    assert rc.public_schema_failures(st)
    assert rc.public_doc_failures(rc.jsonable(game["out"]["public"])) == []
    real = rc.split

    def leaky(d):
        pub, hid = real(d)
        if pub.get("areas/jokers"):
            pub["areas/jokers"] = [{**pub["areas/jokers"][0], "rng": {"seed": "x"}}] + pub["areas/jokers"][1:]
        return pub, hid
    monkeypatch.setattr(rc, "split", leaky)
    cap = rc.Capture(1, 797001)
    import types
    rw = types.SimpleNamespace(cache=types.SimpleNamespace(game=None), env=types.SimpleNamespace(last_mask=None))
    monkeypatch.setattr(rc, "target_info", lambda g, d: {})
    d = rc.reassemble(*real(rc.jsonable(_full0(game))))
    row = cap._row("a", rw, 5, "shop", 1, d, [], None, None, None)  # noqa: SLF001
    assert row["public_schema_failures"] and "rng" in row["public_schema_failures"][0]
    assert cap.pub_records[-1]["parts"] == {}
    assert rc.public_doc_failures(rc.jsonable(cap.finish()["public"])) == []


def _full0(game):
    p, h = rc.record_state(game["out"]["public"], game["out"]["hidden"], 0)
    return rc.reassemble(p, h)


def _nested(doc, edit):
    doc = copy.deepcopy(doc)
    i = next(i for i, r in enumerate(doc["records"]) if r["parts"].get("areas/jokers"))
    h = doc["records"][i]["parts"]["areas/jokers"]
    v = copy.deepcopy(doc["blobs"][h])
    edit(v)
    h2 = rc.sha(v)
    doc["blobs"][h2] = v
    doc["records"][i]["parts"]["areas/jokers"] = h2
    if all(h not in r["parts"].values() for r in doc["records"]):
        del doc["blobs"][h]
    return doc


@pytest.mark.parametrize("name,edit", [
    ("unreferenced RNG blob (code review r2 probe)", lambda d, hid: d["blobs"].update(
        {rc.sha(hid["blobs"][hid["records"][0]["parts"]["tree"]["rng"]]):
         hid["blobs"][hid["records"][0]["parts"]["tree"]["rng"]]})),
    ("extra top-level key", lambda d, hid: d.update(rng={})),
    ("extra record envelope key", lambda d, hid: d["records"][0].update(hidden_ref=0)),
    ("record key of another game", lambda d, hid: d["records"][0].update(key=[2] + d["records"][0]["key"][1:])),
    ("extra key on a board card", lambda d, hid: d.update(_nested(d, lambda v: v[0].update(rng_state=1)))),
    ("extra key in a card's ability", lambda d, hid: d.update(_nested(d, lambda v: v[0]["ability"].update(seed=1)))),
    ("extra key in a card's costs", lambda d, hid: d.update(_nested(d, lambda v: v[0]["costs"].update(next=1)))),
    ("a nested table in ability.extra", lambda d, hid: d.update(_nested(
        d, lambda v: v[0]["ability"].update(extra={"rng": {"a": 1}})))),
])
def test_public_document_is_an_allowlist_at_every_level(game, tmp_path, name, edit):
    """Code review r2 B2: the public document is an allowlist at every level, enforced by the scorer's loader and the
    coverage field `hidden`. The review's probe (a correctly hashed RNG blob added with no record pointing at it) and
    keys added at the top level, in a record envelope and inside nested public shapes are each refused."""
    import gzip
    files = rc.write_parts(tmp_path, "shop13c_s1+ov2", 797001, game["out"])
    doc = rc.load_public(tmp_path / files["public"]["file"])
    edit(doc, game["out"]["hidden"])
    assert rc.public_doc_failures(doc), name
    f = tmp_path / "public" / "probe.json.gz"
    f.write_bytes(gzip.compress(json.dumps(doc).encode()))
    with pytest.raises(PermissionError, match="frozen schema"):
        rc.load_public(f)


def test_a_public_part_is_never_read_around_load_public(game, tmp_path):
    files = rc.write_parts(tmp_path, "shop13c_s1+ov2", 797001, game["out"])
    with pytest.raises(PermissionError, match="load_public"):
        rc.load_part(tmp_path / files["public"]["file"])
    assert rc.load_part(tmp_path / files["records"]["file"])["decisions"]


def test_the_capture_refuses_to_write_an_unreferenced_public_blob(game, monkeypatch):
    """Code review r2 B2 at write: a public blob no record references stops the capture before any part is written."""
    snap = fixture_snap()
    cap = rc.Capture(1, 797001)
    play(snap, cap)
    cap.pub_store.blobs[rc.sha({"seed": "x"})] = {"seed": "x"}
    with pytest.raises(AssertionError, match="fails its schema at write"):
        cap.finish()


def test_load_public_refuses_a_part_that_moves_hidden_data_public(game, tmp_path):
    """The review's probe: move the whole `rng` object into the public part (blob store and reference hash updated).
    The scorer's loader refuses the file; a blob whose key is not its value's hash is refused too."""
    files = rc.write_parts(tmp_path, "shop13c_s1+ov2", 797001, game["out"])
    pub = copy.deepcopy(game["out"]["public"])
    hid = game["out"]["hidden"]
    for pr, hr in zip(pub["records"], hid["records"]):
        h = hr["parts"]["tree"]["rng"]
        pr["parts"]["rng"] = h
        pub["blobs"][h] = hid["blobs"][h]
    import gzip
    leak = tmp_path / "public" / "leak.json.gz"
    leak.write_bytes(gzip.compress(json.dumps(pub).encode()))
    with pytest.raises(PermissionError, match="frozen schema"):
        rc.load_public(leak)
    forged = copy.deepcopy(game["out"]["public"])
    h0 = next(iter(forged["blobs"]))
    forged["blobs"][h0] = {"forged": True}
    fake = tmp_path / "public" / "forged.json.gz"
    fake.write_bytes(gzip.compress(json.dumps(forged).encode()))
    with pytest.raises(PermissionError, match="frozen schema"):
        rc.load_public(fake)
    assert rc.load_public(tmp_path / files["public"]["file"])["records"]


def test_mask_layers_are_separate_read_facts(game):
    """Amendment A2 item 2: the base mask is copied at every boundary through the loop's pure table-prefix read; the
    wrapper mask (idle swaps off) only where the loop computed it for the same state: kind a, the last kind b row of a
    firing that ended on a reroll, and kind c; elsewhere None (not applicable). The network mask is the policy mask at
    kind a and "not applicable" at the scripted kinds b and c."""
    rows = game["out"]["records"]["decisions"]
    firings = {f["key"]: f for f in game["out"]["records"]["rr_firings"]}
    swaps, na = 0, 0
    for r in rows:
        m = r["masks"]
        n = len(r["table"])
        assert m["base_read"] and m["base_prefix"] and m["base"] == "1" * n and r["base_mask"] == m["base"]
        f = firings.get(r.get("rr_firing")) if r["kind"] == "b" else None
        last_b = f is not None and r["step"] == f["step"] + f["steps"]
        if r["kind"] in ("a", "c") or last_b:
            assert isinstance(m["wrapper"], str) and len(m["wrapper"]) == n and r["wrapper_mask"] == m["wrapper"]
        else:
            assert m["wrapper"] is None and r["wrapper_mask"] is None
            na += 1
        if r["kind"] == "a":
            assert len(m["network"]) == n and r["net_mask"] == m["network"]
        else:
            assert m["network"] == "not_applicable" and r["net_mask"] is None
        for i, (t, e, c) in enumerate(r["table"]):
            if t in (rc.SWAP_L, rc.SWAP_R) and r["phase"] == "shop" and m["wrapper"] is not None:
                assert m["base"][i] == "1" and m["wrapper"][i] == "0"            # wrapper-masked, engine-legal
                swaps += 1
    assert swaps and {r["kind"] for r in rows} == {"a", "b", "c"}


def test_the_recorder_makes_no_wrapper_or_network_mask_call(monkeypatch):
    """Amendment A2 item 2: the capture binds only the pure table-prefix read; the wrapper's `action_masks` is never
    called from a capture hook."""
    import inspect
    assert list(inspect.signature(rc.Capture.bind_reads).parameters) == ["self", "base"]
    from balatro_wrappers import RunWrapper
    calls = {"in_hook": 0}
    real_mask, real_hook = RunWrapper.action_masks, rss._captured
    depth = {"n": 0}

    def counted(self):
        calls["in_hook"] += depth["n"] > 0
        return real_mask(self)

    def hooked(*a, **k):
        depth["n"] += 1
        try:
            return real_hook(*a, **k)
        finally:
            depth["n"] -= 1
    monkeypatch.setattr(RunWrapper, "action_masks", counted)
    monkeypatch.setattr(rss, "_captured", hooked)
    play(fixture_snap(), rc.Capture(1, 797001))
    assert calls["in_hook"] == 0


def test_scripted_exclusions_are_recorded_apart_from_the_masks(game):
    """R's ineligible classes and RR78's next decision ride on the rows that start or continue a firing (kinds a and
    b); every other row has none."""
    rec = game["out"]["records"]
    linked = {}
    for f in rec["rr_firings"]:
        for e in f["evals"]:
            linked[e["decision_row"]] = (f["key"], e)
    for r in rec["decisions"]:
        x = r["scripted_exclusions"]
        if r["row"] not in linked:
            assert x is None, r["row"]
            continue
        key, e = linked[r["row"]]
        assert x["rule"] == "RR78" and x["firing"] == key and x["k"] == e["k"] and x["next"] == e["next"]
        assert set(x["inel"]) == {"class", "neg_capacity", "reserve", "stone", "unaffordable"}
        assert r["kind"] == ("a" if e["k"] == 0 else "b")


def test_parts_are_byte_reproducible(game, tmp_path):
    """Should-fix 1 and point 19: a second capture of the same game writes the same bytes for every part (a fixed gzip
    timestamp; no R evaluation timing in the records)."""
    cap = rc.Capture(1, 797001, anchors=ANCHOR)
    play(fixture_snap(), cap)
    a = rc.write_parts(tmp_path / "a", "shop13c_s1+ov2", 797001, game["out"])
    b = rc.write_parts(tmp_path / "b", "shop13c_s1+ov2", 797001, cap.finish())
    assert {k: v["sha256"] for k, v in a.items()} == {k: v["sha256"] for k, v in b.items()}
    for f in game["out"]["records"]["rr_firings"]:
        assert all("seconds" not in e["eval"] for e in f["evals"])


def test_next_blind_is_keyed_from_the_public_blind_progression(game):
    """Should-fix 3: each row carries the next blind's ordinal and cell, from the state's ante and blind states."""
    pub = game["out"]["public"]
    for r in game["out"]["records"]["decisions"]:
        st = rc.record_state(pub, None, r["public_ref"])[0]
        bs = st["round_resets/blind_states"]
        slot = next(s for s in ("Small", "Big", "Boss") if bs[s] not in ("Defeated", "Skipped"))
        a = st["round_resets/ante"]
        assert r["next_cell"] == f"A{a}_{slot}" and r["next_blind"] == (a - 1) * 3 + ("Small", "Big", "Boss").index(slot) + 1
    assert rc.next_blind_of({"round_resets": {"ante": 8, "blind_states": {"Small": "Defeated", "Big": "Defeated",
                                                                         "Boss": "Upcoming"}}}) == (24, "A8_Boss")
    assert rc.next_blind_of({"round_resets": {"ante": 3, "blind_states": {"Small": "Skipped", "Big": "Upcoming",
                                                                         "Boss": "Upcoming"}}}) == (8, "A3_Big")
    assert rc.next_blind_of({}) == (None, None)


@pytest.fixture
def arcana():
    """A real engine state: the Ante 5 shop of tests/test_shop06_af.base_shop with an Arcana pack, opened (contents
    Strength, Temperance, The Fool; an eight-card dealt hand), the capture's reads bound as in the play loop."""
    import rust_shop_state as rs3
    import test_rs_support as S
    import test_shop06_af as t6
    from balatro_wrappers import RunWrapper, make_base_env
    g = S.game_from_snap(copy.deepcopy(t6.base_shop(ante=5)))
    g.debug_add("p_arcana_normal_1")
    rw = RunWrapper(make_base_env())
    env = t6.Install(rw, g.to_dict(), S)
    env.reset(seed=797001)
    env.step(next(i for i, a in enumerate(rw.action_table) if int(a.action_type) == rc.OPEN and a.entity_target == 1))
    cap = rc.Capture(1, 797001)
    cap.bind_reads(base=rw.env.action_masks)
    return {"rw": rw, "env": env, "cap": cap, "d": lambda: rs3.snapshot_of(rw.cache).d}


def test_pick_pack_card_legality_and_identity_on_the_engine(arcana):
    """Point 14: at an opened Arcana pack the recorded mask facts make each PickPackCard entry engine-legal (type 14 on,
    its entity on, a targeted card's tuple within the engine's selection bounds), the descriptor resolves the entity
    and the target cards to their sort_ids, and executing it acts on exactly those cards."""
    rw, env, cap = arcana["rw"], arcana["env"], arcana["cap"]
    d = arcana["d"]()
    table, mask = rw.action_table, env.action_masks()
    i_pick = next(i for i, a in enumerate(table) if int(a.action_type) == rc.PICK and a.card_target)
    cap.decision(rw, step=1, phase="pack_opening", visit=1, d=d, table=table, wrapper_mask=mask, net_mask=mask,
                 proposal=i_pick)
    r = cap.rows[-1]
    tg = r["targeting"]
    assert tg["type_mask"][rc.PICK] == "1" and r["masks"]["network"] != "not_applicable"
    pack = d["areas"]["pack_cards"]
    infos = {x["i"]: x for x in tg["pack_cards"]}
    picks = [(i, t, e, c) for i, (t, e, c) in enumerate(r["table"]) if t == rc.PICK]
    assert {e for _, _, e, _ in picks} == set(range(len(pack)))
    for i, t, e, c in picks:
        assert tg["entity_masks"][str(rc.PICK)][e] == "1" and r["masks"]["base"][i] == "1"
        info = infos[e]
        if info["needs"]:
            assert c and info["min"] <= len(c) <= info["max"], (info, c)
        else:
            assert c is None
    strength = next(x for x in tg["pack_cards"] if x["key"] == "c_strength")
    assert strength["needs"] and not infos[next(e for e in infos if infos[e]["key"] == "c_fool")]["needs"]
    prop = r["proposal"]
    fa = table[i_pick]
    assert prop["entity_sid"] == int(pack[fa.entity_target]["sort_id"]) and prop["entity_key"] == "c_strength"
    hand = d["areas"]["hand"]
    assert prop["card_sids"] == [int(hand[k]["sort_id"]) for k in fa.card_target]
    before = {int(c["sort_id"]): c["base"]["value"] for c in hand}
    env.step(i_pick)
    after_d = arcana["d"]()
    after = {int(c["sort_id"]): c["base"]["value"] for a in ("hand", "deck", "discard")
             for c in after_d["areas"].get(a) or []}                     # the pack closed: its hand went back
    changed = {sid for sid in before if after.get(sid) != before[sid]}
    assert changed == set(prop["card_sids"])                                 # Strength raised exactly those cards
    assert prop["entity_sid"] not in {int(c["sort_id"]) for c in after_d["areas"]["pack_cards"]}


def test_a_tag_pack_row_has_no_visit_and_its_dealt_hand_in_order(arcana):
    """Should-fix 3: a pack opened outside a shop visit (a tag's pack returns to blind select) is a kind a row with no
    visit, its dealt hand in displayed order, and its next blind from the public blind progression."""
    rw, env, cap = arcana["rw"], arcana["env"], arcana["cap"]
    d = copy.deepcopy(arcana["d"]())
    d["pack"]["return_phase"] = "blind_select"
    table, mask = rw.action_table, env.action_masks()
    cap.decision(rw, step=7, phase="pack_opening", visit=3, d=d, table=table, wrapper_mask=mask, net_mask=mask,
                 proposal=0)
    r = cap.rows[-1]
    assert r["kind"] == "a" and r["visit"] is None and r["pack"]["return_phase"] == "blind_select"
    assert [c["sort_id"] for c in r["pack"]["dealt_hand"]] == [int(c["sort_id"]) for c in d["areas"]["hand"]]
    assert len(r["pack"]["dealt_hand"]) == 8 and r["next_cell"] == rc.next_blind_of(d)[1] and r["next_blind"]
    pub = cap.finish()["public"]
    assert rc.record_state(pub, None, r["public_ref"])[0]["areas/hand"] == rc.jsonable(d["areas"]["hand"])


def test_split_hides_deck_order_and_unheld_round_targets():
    import test_rs_support as S
    d = S.game_from_snap(fixture_snap()).to_dict()
    pub, hid = rc.split(d)
    deck = pub["areas/deck"]
    assert deck == sorted(deck, key=rc.canon) and "deck" not in hid["tree"]["areas"]
    assert sorted(hid["perm"]["areas/deck"]) == list(range(len(deck)))
    assert "rng" not in json.dumps(sorted(pub)) and "current_round/idol_card" not in pub
    assert "idol_card" in hid["tree"]["current_round"]
    d2 = copy.deepcopy(d)
    d2["areas"]["jokers"][0]["center"] = "j_idol"
    pub2, hid2 = rc.split(d2)
    assert "current_round/idol_card" in pub2 and "idol_card" not in hid2["tree"]["current_round"]
    assert "current_round/mail_card" not in pub2
    assert rc.reassemble(pub2, hid2) == rc.jsonable(d2) and rc.reassemble(pub, hid) == rc.jsonable(d)


def test_scorer_loader_refuses_a_hidden_part(game, tmp_path):
    files = rc.write_parts(tmp_path, "shop13c_s1+ov2", 797001, game["out"])
    assert set(files) == {"records", "public", "hidden", "fixtures"}
    doc = rc.load_public(tmp_path / files["public"]["file"])
    assert doc["schema"] == rc.SCHEMA + "/public"
    with pytest.raises(PermissionError):
        rc.load_public(tmp_path / files["hidden"]["file"])
    fake = tmp_path / "public" / "x.json.gz"
    import gzip
    with gzip.open(fake, "wt") as f:
        json.dump(game["out"]["hidden"], f)
    with pytest.raises(PermissionError):
        rc.load_public(fake)


def test_fixture_is_lossless_and_matches_the_trace(game):
    from jackdaw.core.game import Game, _from_json
    fx = game["out"]["fixtures"]
    assert len(fx) == 1 and fx[0]["visit"] == 1 and fx[0]["step"] == 0
    assert Game.from_dict(_from_json(fx[0]["snapshot"])).state_hash() == fx[0]["pre_hash"] == game["on"]["reset_hash"]
    trace = {s: (a, h) for s, a, h in game["on"]["trace"]}
    for h in fx[0]["helper_trace"]:
        assert trace[h["step"]] == (h["trace_index"], h["hash_after"])


def test_offer_fates_are_distinct_and_complete(game):
    rec = game["out"]["records"]
    fates = {o["fate"] for o in rec["offers"]}
    assert {"rerolled_away", "left_at_exit", "bought"} <= fates and "unknown" not in fates
    buys = [x for x in rec["executed"] if x["type"] in (rc.BUY, rc.BUY_AND_USE)]
    bought = [o for o in rec["offers"] if o["fate"] == "bought"]
    assert sorted(x["entity_sid"] for x in buys) == sorted(o["sort_id"] for o in bought)
    for o in rec["offers"]:
        assert o["points"] and all(isinstance(p["dollars"], int) for p in o["points"])


def test_interest_fields(game):
    rows = game["out"]["records"]["decisions"]
    assert all(r["interest_now"] == min(r["dollars"] // 5, r["interest_cap"] // 5) * r["interest_amount"]
               for r in rows if r["dollars"] >= 5)
    assert any(r["interest_next_cashout"] != "unavailable" for r in rows)


# ------------------------------------------------------------------------------------------------ the checker
def blinds_of(rows, cashouts) -> list[dict]:
    """A blinds stream for the fixture game (the fixture installs an Ante 5 shop, so the panel's blind recorder has no
    archived stream): each next blind is entered on the step after the last row keyed to it, and is beaten at the next
    CashOut's step (its end step), else lost."""
    last: dict[int, dict] = {}
    for r in rows:
        last[r["next_blind"]] = r
    out = []
    for nb, r in sorted(last.items()):
        a, slot = r["next_cell"][1:].split("_")
        entry = r["step"] + 1
        cash = next((c["step"] for c in cashouts if c["step"] > entry), None)
        out.append({"blind_no": nb, "ante": int(a), "slot": slot, "entry_step": entry,
                    **({"outcome": "beaten", "end_step": cash} if cash is not None else {"outcome": "lost"})})
    return out


def as_line(on: dict, out: dict, base) -> dict:
    """A fixture game as a Round 32 line (its archive streams emulated: `blinds_of`) with its capture parts on disk."""
    parts = rc.write_parts(base, "shop13c_s1+ov2", 797001, out)
    row = dict(on["row"])
    return {"row": row, "events": on["events"], "trace": on["trace"], "reset_hash": on["reset_hash"],
            "rr_log": row["rr_log"], "ao_log": row["ao_log"], "round32": {"capture": True, "parts": parts},
            "blinds": blinds_of(out["records"]["decisions"], out["records"]["cashouts"])}


@pytest.fixture(scope="module")
def checked(game, tmp_path_factory):
    """The fixture game as a Round 32 line plus its capture parts on disk."""
    base = tmp_path_factory.mktemp("cap")
    g = as_line(game["on"], game["out"], base)
    import round32_check as C
    return C, g, base


@pytest.fixture(scope="module")
def pack_game(tmp_path_factory):
    """A second fixture game that opens a Spectral and two Arcana packs (8-card dealt hands): the fixture shop plus an
    Arcana pack, the preference model opening packs and picking their cards."""
    import test_rs_support as S
    g0 = S.game_from_snap(copy.deepcopy(fixture_snap()))
    g0.debug_add("p_arcana_normal_1")
    cap = rc.Capture(1, 797001, anchors={})
    on = play(g0.to_dict(), cap, prefs={rc.OPEN: 4.0, rc.PICK: 1.5})
    out = cap.finish()
    base = tmp_path_factory.mktemp("pack")
    import round32_check as C
    return C, as_line(on, out, base), base


def test_coverage_passes_on_the_fixture_game(checked):
    C, g, base = checked
    cap = C.load_capture(g, base)
    res = C.coverage_failures((1, 797001), g, cap, anchors=ANCHOR)
    assert res == {f: [] for f in C.COVERAGE_FIELDS}, res


def _broken(C, g, base, edit):
    cap = copy.deepcopy(C.load_capture(g, base))
    gg = copy.deepcopy(g)
    edit(gg, cap)
    return {f: v for f, v in C.coverage_failures((1, 797001), gg, cap, anchors=ANCHOR).items() if v}


def _drop_helpers(g, c):
    for x in c["fixtures"]:
        x["helper_trace"] = []
    for f in c["records"]["rr_firings"]:
        f["helpers"], f["evals"] = [], []
    c["records"]["r_pairs"] = []


def _zero_type_masks(g, c):
    for r in c["records"]["decisions"]:
        r["targeting"]["type_mask"] = "0" * len(r["targeting"]["type_mask"])


def _empty_shelves(g, c):
    for s in c["records"]["shelves"]:
        s["offers"] = []


def _all_bought(g, c):
    for o in c["records"]["offers"]:
        o["fate"], o["events"] = "bought", []


def _rng_public(g, c):
    """The review's probe: the whole `rng` object moved into the public part, its reference hash updated."""
    pub, hid = c["public"], c["hidden"]
    for pr, hr, r in zip(pub["records"], hid["records"], c["records"]["decisions"]):
        h = hr["parts"]["tree"].pop("rng")
        pr["parts"]["rng"] = h
        pub["blobs"][h] = hid["blobs"][h]
        r["public_sha256"] = rc.public_sha(pr["parts"])


def _empty_rr_payloads(g, c):
    for f in c["records"]["rr_firings"]:
        for e in f["evals"]:
            e["eval"] = {}
        f["helpers"] = []
    c["records"]["r_pairs"] = []
    for x in c["fixtures"]:
        x["helper_trace"] = []


@pytest.mark.parametrize("fields,edit", [
    (("decisions",), lambda g, c: c["records"]["decisions"].pop(1)),                  # a kind b row lost
    (("decisions",), lambda g, c: c["records"]["decisions"][0].update(public_sha256="0" * 64)),
    (("offer_ids",), lambda g, c: c["records"]["decisions"][0]["shelf"][0].update(sort_id=-1)),
    (("shelves",), lambda g, c: c["records"]["shelves"].pop(0)),
    (("reconcile",), lambda g, c: c["records"]["executed"].pop(next(i for i, x in enumerate(c["records"]["executed"])
                                                                    if x["type"] == rc.BUY))),
    (("reconcile",), lambda g, c: c["records"]["offers"][0].update(fate="unknown")),
    (("boundary",), lambda g, c: g.update(reset_hash="f" * 64)),
    (("firings",), lambda g, c: c["records"]["rr_firings"][0]["evals"][0].update(next="stop:floor")),
    (("fixtures",), lambda g, c: c.update(fixtures=[])),
    (("fixtures",), lambda g, c: c["fixtures"][0]["helper_trace"][0].update(hash_after="0" * 64)),
    # code review r1 B3: the five probe mutations the build's coverage accepted
    (("firings", "fixtures"), _drop_helpers),
    (("masks",), _zero_type_masks),
    (("shelves",), _empty_shelves),
    (("reconcile",), _all_bought),
    (("hidden",), _rng_public),
    (("firings", "fixtures"), _empty_rr_payloads),
    # rows the rules read, and the next-blind join
    (("values",), lambda g, c: c["records"]["decisions"][0].update(dollars=999)),
    (("values",), lambda g, c: c["records"]["decisions"][0].update(joker_slots=6)),
    (("values",), lambda g, c: c["records"]["decisions"][0].update(next_cell="A4_Boss")),
    (("values",), lambda g, c: g.update(blinds=[])),
    (("masks",), lambda g, c: c["records"]["decisions"][1]["masks"].update(network="1" * 3)),
    (("masks",), lambda g, c: c["records"]["decisions"][0]["targeting"].update(min_select="x")),
    (("firings",), lambda g, c: c["records"]["r_pairs"].pop()),
    (("decisions",), lambda g, c: c["records"]["decisions"][0]["resolved"].update(entity=99)),
    (("packs",), lambda g, c: next(r for r in c["records"]["decisions"] if r["kind"] == "a").update(
        pack={"kind": "Arcana", "contents": [], "dealt_hand": []})),
])
def test_coverage_catches_each_planted_defect(checked, fields, edit):
    C, g, base = checked
    got = _broken(C, g, base, edit)
    assert set(fields) <= set(got), got


def _r2_dealt_rank(g, c):
    row = next(r for r in c["records"]["decisions"] if (r.get("pack") or {}).get("dealt_hand"))
    card = row["pack"]["dealt_hand"][0]
    card["rank"] = "King" if card["rank"] != "King" else "Ace"


def _r2_visit(g, c):
    exits = [r for r in c["records"]["decisions"] if r["kind"] == "a" and
             (r["proposal"] or {}).get("type") == rc.NEXT_ROUND]
    swapped = {int(a["visit"]) for a in g.get("ao_log", []) if int(a.get("swaps", 0))}
    # the probe's case: an exit whose visit has no AO swaps, which the old AO step count could not see
    next((r for r in exits if int(r["visit"]) not in swapped), exits[0])["visit"] = 987654


def _r2_helper_both_copies(g, c):
    f = next(f for f in c["records"]["rr_firings"] if f["helpers"])
    f["helpers"][0]["entity_sid"] = 999999
    for x in c["fixtures"]:
        if x["firing"] == f["key"]:
            x["helper_trace"][0]["entity_sid"] = 999999


def _r2_erased_cashouts(g, c):
    c["records"]["cashouts"] = []
    for r in c["records"]["decisions"]:
        r["interest_next_cashout"] = "unavailable"


def _r2_no_rerolls(g, c):
    c["records"]["executed"] = [x for x in c["records"]["executed"] if x["type"] != rc.REROLL]


@pytest.mark.parametrize("which,fields,edit", [
    ("pack", ("packs",), _r2_dealt_rank),                    # a dealt card's rank changed, its sort_id intact
    ("game", ("decisions",), _r2_visit),                     # an exit row's visit
    ("game", ("firings", "fixtures"), _r2_helper_both_copies),   # a helper's identity in the firing and the fixture
    ("game", ("values",), _r2_erased_cashouts),              # every CashOut erased with the row values
    ("game", ("reconcile",), _r2_no_rerolls),                # the executed rerolls deleted (r2's control: it failed
    #                                                           reconcile at ad3b532b2 too, review r2 line 85)
])
def test_code_review_r2_probes_fail_their_field(request, which, fields, edit):
    """Code review r2 B3: the review's probes on the fixture games, each passing coverage at ad3b532b2 except the
    deleted rerolls (the review's control, caught then too), now fail the field they alter."""
    C, g, base = request.getfixturevalue("checked" if which == "game" else "pack_game")
    cap = copy.deepcopy(C.load_capture(g, base))
    gg = copy.deepcopy(g)
    edit(gg, cap)
    got = {f for f, v in C.coverage_failures((1, 797001), gg, cap, anchors=ANCHOR if which == "game" else {}).items()
           if v}
    assert set(fields) <= got, got


# The saved smoke captures (git-ignored; copied with sha256 to the durable folder when the fix worktrees were removed,
# round32/process_note_review_rounds.md). A test that needs a saved pair fails, never skips, when the folder is missing
# or its bytes are not the SHA256SUMS lines: a skip would hide a regression. Read-only.
SAVED_SMOKES = Path(os.environ.get("ROUND32_SAVED_SMOKES",
                                   "~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes")).expanduser()
FIXA_SMOKE = SAVED_SMOKES / "round32_fixa_smoke" / "walk1_13"   # fix A's saved smoke, the r2 probe's input
FIXC_SMOKE = SAVED_SMOKES / "round32_fixc_smoke" / "walk13"     # fix C's saved smoke, Sol r3's probe input


def saved_pair(folder: Path) -> Path:
    """A saved smoke output, refused (test failure) unless every file of it listed in SHA256SUMS has its bytes."""
    import hashlib
    sums = SAVED_SMOKES / "SHA256SUMS"
    if not (folder / "ledger.jsonl").exists() or not sums.exists():
        pytest.fail(f"the saved smoke {folder} is missing (set ROUND32_SAVED_SMOKES to the saved_smokes folder)")
    rel = folder.relative_to(SAVED_SMOKES).as_posix() + "/"
    n = 0
    for x in sums.read_text().splitlines():
        sha, _, name = x.strip().partition("  ")
        if name.startswith(rel):
            n += 1
            if hashlib.sha256((SAVED_SMOKES / name).read_bytes()).hexdigest() != sha:
                pytest.fail(f"the saved smoke file {name} is not the bytes SHA256SUMS lists")
    if not n:
        pytest.fail(f"SHA256SUMS lists no file of {rel}")
    return folder


@pytest.mark.parametrize("fields,edit", [
    (("packs",), _r2_dealt_rank),
    (("decisions",), _r2_visit),
    (("firings", "fixtures"), _r2_helper_both_copies),
    (("values",), _r2_erased_cashouts),
    (("reconcile",), _r2_no_rerolls),                 # r2's control: caught at ad3b532b2 too (review r2 line 85)
])
def test_code_review_r2_probes_on_the_probes_own_game(fields, edit):
    """Code review r2 B3, exactly as `round32/facts/cr_sol2_probe.py` ran it: the same edits on the real game the probe
    used (fix A's saved smoke, copy-deal 1:980607, capture on). At ad3b532b2 the first four edits passed coverage (the
    fifth, deleted rerolls, is the review's control and failed reconcile then too); now each fails its field. The capture predates A2, so only its kind c wrapper masks fail before any edit."""
    import round32_check as C
    key = (1, 980607)
    acc = C.accepted_games(saved_pair(FIXA_SMOKE), "on")[key]
    g = acc["line"]
    clean = {f for f, v in C.coverage_failures(key, g, C.load_capture(g, acc["capture_dir"])).items() if v}
    assert clean <= {"masks"}, clean
    cap = copy.deepcopy(C.load_capture(g, acc["capture_dir"]))
    edit(g, cap)
    got = {f for f, v in C.coverage_failures(key, g, cap).items() if v}
    assert set(fields) <= got, got


def _leaves(v, path=()):
    if isinstance(v, dict):
        if not v:
            yield path
        for k, x in v.items():
            yield from _leaves(x, path + (k,))
    elif isinstance(v, list):
        if not v:
            yield path
        for i, x in enumerate(v):
            yield from _leaves(x, path + (i,))
    else:
        yield path


def _get(v, path):
    for k in path:
        v = v[k]
    return v


def _mutated(x):
    if isinstance(x, bool):
        return not x
    if isinstance(x, (int, float)):
        return x + 1
    if isinstance(x, str):
        return x + "~"
    if x is None:
        return "x"
    if isinstance(x, list):
        return x + [0]
    return {**x, "x": 0}


# R pair statistics the archive holds no per-pair evidence for (fix report C, an open point): a change to one of these
# alone is not detected. Every other leaf of every record family is.
UNCHECKED = {("r_pairs", k) for k in ("a", "status", "mean_old", "mean_new", "wins", "r", "lb")}


@pytest.mark.parametrize("which", ["game", "pack"])
def test_every_leaf_of_every_record_family_is_compared(request, which):
    """Code review r2 B3 (whole records, not chosen fields): change any one leaf of any captured record, or drop or
    repeat any record, and the field that owns it fails. The expected records are rebuilt once (they read only the
    archive streams and the verified states, never a captured record) and each mutated copy is compared with them."""
    C, g, base = request.getfixturevalue("checked" if which == "game" else "pack_game")
    cap = C.load_capture(g, base)
    G = C._Game((1, 797001), g, cap, ANCHOR if which == "game" else {})  # noqa: SLF001
    X = C._rebuild(G)  # noqa: SLF001
    clean = {f: [] for f in C.COVERAGE_FIELDS}
    C._compare(G, X, clean)  # noqa: SLF001
    assert not any(clean.values()), clean
    missed, n = [], 0

    def fails(rec, fixtures=None) -> set:
        c2 = {**cap, "records": rec, "fixtures": cap.get("fixtures") if fixtures is None else fixtures}
        G2 = C._Game((1, 797001), g, c2, G.anchors)  # noqa: SLF001
        out = {f: [] for f in C.COVERAGE_FIELDS}
        C._compare(G2, X, out)  # noqa: SLF001
        return {f for f, v in out.items() if v}
    rec = cap["records"]
    for fam in ("decisions", *C.FAMILY_OWNERS):
        items = rec[fam]
        for path in _leaves(items):
            if which == "pack" and fam != "decisions":
                break
            if fam == "r_pairs" and (fam, path[1]) in UNCHECKED:
                continue
            r2 = copy.deepcopy(rec)
            parent = _get(r2[fam], path[:-1]) if path else None
            if not path:
                continue
            parent[path[-1]] = _mutated(parent[path[-1]])
            owner = C.ROW_OWNERS.get(path[1], ("decisions",)) if fam == "decisions" else C.FAMILY_OWNERS[fam]
            n += 1
            if not set(owner) <= fails(r2):
                missed.append((fam, path))
        for i in range(len(items)):
            for how in ("drop", "repeat"):
                r2 = copy.deepcopy(rec)
                r2[fam] = items[:i] + items[i + 1:] if how == "drop" else items[:i + 1] + items[i:]
                n += 1
                owner = ("decisions",) if fam == "decisions" else C.FAMILY_OWNERS[fam]
                if not set(owner) <= fails(r2):
                    missed.append((fam, how, i))
    for path in _leaves(cap.get("fixtures") or []):
        if not path:
            continue
        fx = copy.deepcopy(cap["fixtures"])
        parent = _get(fx, path[:-1])
        parent[path[-1]] = _mutated(parent[path[-1]])
        n += 1
        if "fixtures" not in fails(rec, fx):
            missed.append(("fixtures", path))
    for key in ("x", "schema"):
        r2 = {**copy.deepcopy(rec), key: "~"}
        n += 1
        if "decisions" not in fails(r2):
            missed.append(("records", key))
    assert n > 500 and not missed, missed[:10]


@pytest.mark.parametrize("edit", [
    lambda g, c: c["public"]["records"].pop(),                                        # a referenced record missing
    lambda g, c: c["records"]["decisions"][3].update(shelf=None),                     # a malformed row
    lambda g, c: c["records"].update(rr_firings=None),
    lambda g, c: c["records"].pop("offers"),
    lambda g, c: c["public"].update(blobs={}),
])
def test_malformed_or_missing_capture_data_is_a_coverage_failure_not_a_crash(checked, edit):
    """Code review r1 B3: missing or malformed capture data returns a coverage failure for the fields it blocks (the
    game keeps its weight); no check raises, whatever an earlier check flagged."""
    C, g, base = checked
    got = _broken(C, g, base, edit)
    assert got and set(got) <= set(C.COVERAGE_FIELDS)


def test_an_unreadable_capture_fails_every_coverage_field(checked, tmp_path, monkeypatch):
    """A part whose bytes are not the line's binding, or a missing part, fails every coverage field; the archive
    result stands apart (an ordinary coverage defect is not an archive identity failure)."""
    C, g, base = checked
    monkeypatch.setattr(C, "archive_failures", lambda *a, **k: [])
    gg = copy.deepcopy(g)
    gg["round32"]["parts"]["public"]["sha256"] = "0" * 64
    res = C.game_failures((1, 797001), gg, base)
    assert res["archive"] == [] and all(res["coverage"][f] for f in C.COVERAGE_FIELDS)
    gg["round32"]["parts"]["public"]["file"] = "public/none.json.gz"
    res = C.game_failures((1, 797001), gg, base)
    assert all(res["coverage"][f] for f in C.COVERAGE_FIELDS)
    monkeypatch.setattr(C, "archive_failures", lambda *a, **k: ["mismatch"])
    assert C.game_failures((1, 797001), g, base) == {"archive": ["mismatch"]}     # an archive failure returns at once


def test_onoff_comparator(game):
    import round32_check as C
    off = {**game["off"], "round32": {"capture": False, "parts": {}}, "seconds": 1.0}
    on = {**game["on"], "round32": {"capture": True, "parts": {"records": {}}}, "seconds": 2.0}
    assert C.onoff_failures("g", off, on) == []
    assert C.onoff_failures("g", off, {**on, "reset_hash": "0" * 64})
    bad_trace = copy.deepcopy(on)
    bad_trace["trace"][-1][2] = "0" * 64
    assert C.onoff_failures("g", off, bad_trace)
    bad_ev = copy.deepcopy(on)
    bad_ev["events"][0]["dollars"] += 1
    assert C.onoff_failures("g", off, bad_ev) == ["g: field events differs"]
    assert C.onoff_failures("g", off, {**on, "extra": 1})
    assert C.onoff_failures("g", on, off)                         # flags reversed


# ------------------------------------------------------------------------------------------------ the rules on a real game
def test_rules_read_the_captured_fixture_game(checked):
    """The rule module on real capture output (not hand-made rows): `load_game` reads the line's parts, every row has
    a public state whose shared terms resolve, every offer carries a fate the walk reads, and every rule and window
    walks, evaluates, tabulates and reads out without raising."""
    import round32_rules as R
    _, g, base = checked
    rec = rc.load_part(base / g["round32"]["parts"]["records"]["file"])
    last = max(r["blinds_beaten"] for r in rec["decisions"])
    label = {"end_cell": R.cell_name(min(last, 23)), "won": "0"}
    game = R.load_game(g, base, label)
    rows = game["records"]["decisions"]
    assert rows and set(game["states"]) == {r["row"] for r in rows}
    for r in rows:
        ctx = R.context(game["states"][r["row"]])
        assert ctx["t_star"] in R.HAND_ORDER and ctx["rank"] is not None and ctx["suit"] in R.SUIT_ORDER, r["row"]
        for rule in R.RULES:
            assert R.evaluate(rule, r, game["states"][r["row"]], ctx).status in ("select", "no", "unknown")
    fates = {"bought", "opened", "redeemed", "picked", "rerolled_away", "left_at_exit", "not_picked", "unknown"}
    assert game["records"]["offers"] and all(o["fate"] in fates for o in game["records"]["offers"])
    for rule in R.RULES:
        for window in R.WINDOWS:
            R.walk(rule, window, game)
    conv = R.conversion_table([(24, 1)] * 5 + [(c, 0) for c in range(24)])
    table = R.phase1_table([game], {(1, 797001): 1.0}, conv)
    assert {x["rule"] for x in table} == set(R.RULES)
    out = R.readouts([game])
    assert out and any(out.values())


# ------------------------------------------------------------------------------------------------ code review r3
# Acceptance tests written before the r3 fixes (round32/test_brief_r3.md): each fails at add9def31 for the defect the
# review names. The fix may not edit these assertions. Tests on a saved game assert precomputed booleans with fixed
# messages, so no saved count or value is printed.
def _saved_on(folder: Path):
    """The saved smoke's capture-on game (copy 1, deal 980607): (checker module, line, capture, capture dir)."""
    import round32_check as C
    acc = C.accepted_games(saved_pair(folder), "on")[(1, 980607)]
    return C, acc["line"], C.load_capture(acc["line"], acc["capture_dir"]), acc["capture_dir"]


def _joker_card(cards: list, kind: str) -> dict | None:
    """The first board joker whose ability.extra is a table (`table`) or a number (`scalar`)."""
    for c in cards:
        e = (c.get("ability") or {}).get("extra")
        if kind == "table" and isinstance(e, dict) and any(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                           for v in e.values()):
            return c
        if kind == "scalar" and isinstance(e, (int, float)) and not isinstance(e, bool):
            return c
    return None


def _extra_unlisted(c):
    c["ability"]["extra"] = {**c["ability"]["extra"], "unlisted_counter_key": 42}


def _scalar_to_table(c):
    c["ability"]["extra"] = {"unlisted_counter_key": 42}


def _extra_value_shape(c):
    k = next(k for k, v in c["ability"]["extra"].items() if isinstance(v, (int, float)) and not isinstance(v, bool))
    c["ability"]["extra"] = {**c["ability"]["extra"], k: "not a number"}


def _unlisted_edition(c):
    c["edition"] = {"type": "unlisted", "unlisted": True}


EXTRA_EDITS = {"unlisted_key_in_extra_table": ("table", _extra_unlisted),
               "table_for_a_scalar_extra": ("scalar", _scalar_to_table),
               "extra_value_of_another_shape": ("table", _extra_value_shape),
               "unlisted_edition_kind": ("table", _unlisted_edition)}


def _edit_jokers(doc: dict, kind: str, edit) -> bool:
    """Edit one board joker of the kind in a public document, re-hashed and referenced (the review's construction).
    False when no record holds such a joker."""
    for r in doc["records"]:
        h = r["parts"].get("areas/jokers")
        if not h:
            continue
        cards = copy.deepcopy(doc["blobs"][h])
        c = _joker_card(cards, kind)
        if c is None:
            continue
        edit(c)
        h2 = rc.sha(cards)
        doc["blobs"][h2] = cards
        r["parts"]["areas/jokers"] = h2
        if all(h not in q["parts"].values() for q in doc["records"]):
            del doc["blobs"][h]
        return True
    return False


@pytest.mark.parametrize("side", ["read_fixture", "read_saved", "write_fixture"])
@pytest.mark.parametrize("edit", list(EXTRA_EDITS))
def test_public_read_and_write_reject_referenced_unknown_center_extra_and_edition(game, tmp_path, monkeypatch, side,
                                                                                  edit):
    """Code review r3 item 2 (B2, R2 ruling 1). `ability.extra` is resolved against the pinned center's exact key set
    and value shape, and an edition against the pinned edition kinds, at the producer and at the scorer's reader: a
    referenced, correctly re-hashed joker blob with an unlisted key in its extra table, a table where the center has a
    scalar, an extra value of another shape, or an edition kind outside the pinned set is refused. The unmodified
    document, holding a table extra and a scalar extra, is the positive control."""
    import gzip
    kind, fn = EXTRA_EDITS[edit]
    source = side.split("_")[1]
    if source == "fixture":
        files = rc.write_parts(tmp_path, "shop13c_s1+ov2", 797001, game["out"])
        doc = rc.load_public(tmp_path / files["public"]["file"])
    else:
        _, _, cap, _ = _saved_on(FIXC_SMOKE)
        doc = copy.deepcopy(cap["public"])
    assert rc.public_doc_failures(doc) == []                            # control: the document as captured
    cards = [c for r in doc["records"] if r["parts"].get("areas/jokers")
             for c in doc["blobs"][r["parts"]["areas/jokers"]]]
    if _joker_card(cards, kind) is None:
        pytest.skip(f"the {source} game holds no board joker with a {kind} extra")  # the other source covers it
    if side.startswith("write"):
        _write_side(game, monkeypatch, kind, fn, edit)
        return
    assert _edit_jokers(doc, kind, fn)
    f = tmp_path / "public" / "probe.json.gz"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(gzip.compress(json.dumps(doc).encode()))
    try:
        rc.load_public(f)
    except PermissionError:
        read_refused = True
    else:
        read_refused = False
    assert read_refused, f"item 2: the scorer's reader admits a referenced joker blob with the {edit} change"


def _write_side(game, monkeypatch, kind, fn, edit):
    real = rc.split                                                     # the producer's write boundary

    def leaky(d):
        pub, hid = real(d)
        jk = copy.deepcopy(pub.get("areas/jokers") or [])
        c = _joker_card(jk, kind)
        if c is not None:
            fn(c)
            pub["areas/jokers"] = jk
        return pub, hid
    cap = rc.Capture(1, 797001)
    import types
    rw = types.SimpleNamespace(cache=types.SimpleNamespace(game=None), env=types.SimpleNamespace(last_mask=None))
    monkeypatch.setattr(rc, "target_info", lambda g, d: {})
    pub, hid = game["out"]["public"], game["out"]["hidden"]
    for i in range(len(pub["records"])):                               # a state holding a joker of this kind
        d = rc.reassemble(*rc.record_state(pub, hid, i))
        if _joker_card(real(rc.jsonable(d))[0].get("areas/jokers") or [], kind) is not None:
            break
    else:
        pytest.fail(f"the fixture game holds no board joker with a {kind} extra")
    clean = cap._row("a", rw, 5, "shop", 1, rc.reassemble(*real(rc.jsonable(d))), [], None, None, None)  # noqa: SLF001
    monkeypatch.setattr(rc, "split", leaky)
    row = cap._row("a", rw, 5, "shop", 1, d, [], None, None, None)  # noqa: SLF001
    assert not clean.get("public_schema_failures")                     # control: the unmodified state is written
    assert row.get("public_schema_failures"), f"item 2: the producer writes a joker with the {edit} change"


def test_public_edition_shape_uses_the_pinned_edition_kinds():
    """Code review r3 item 2, Sol's probe: the edition validator accepts an arbitrary new edition flag when the value
    in `type` names it. Each pinned kind still passes."""
    for kind in ("foil", "holo", "polychrome", "negative"):
        assert rc.shape_failures({"type": kind, kind: True}, "edition", "edition") == [], kind
    assert rc.shape_failures({"type": "unlisted", "unlisted": True}, "edition", "edition"), \
        "item 2: an edition kind outside the pinned set passes the edition shape"


def _orphan_public(g, c):
    o = copy.deepcopy(c["public"]["records"][-1])
    o["key"][2] += 10_000
    c["public"]["records"].append(o)


def _orphan_hidden(g, c):
    o = copy.deepcopy(c["hidden"]["records"][-1])
    o["key"][2] += 10_000
    c["hidden"]["records"].append(o)


def _missing_sentinel(g, c):
    c["records"]["decisions"][0]["nested_forbidden"] = "<missing>"


JOIN_EDITS = {"literal_missing_sentinel": _missing_sentinel, "orphan_public_record": _orphan_public,
              "orphan_hidden_record": _orphan_hidden}


@pytest.mark.parametrize("source", ["fixture", "saved"])
@pytest.mark.parametrize("edit", list(JOIN_EDITS))
def test_coverage_rejects_unpaired_artifact_record_and_literal_missing_sentinel(request, source, edit):
    """Code review r3 item 3 (B3). Coverage joins the decision keys one to one, in order, with both artifact record
    sequences, and compares key presence before values: an artifact record at a step with no decision or hidden
    boundary (public or hidden), and an undeclared decision key whose value is the literal string `<missing>`, each
    fail coverage. The unmodified game passes (the control)."""
    if source == "fixture":
        C, g, base = request.getfixturevalue("checked")
        cap, key, anchors = C.load_capture(g, base), (1, 797001), ANCHOR
    else:
        C, g, cap, _ = _saved_on(FIXC_SMOKE)
        key, anchors = (1, 980607), None
    clean = C.coverage_failures(key, g, cap, anchors=anchors) if anchors is not None else C.coverage_failures(key, g, cap)
    clean_ok = not any(clean.values())
    assert clean_ok, "control: the unmodified game fails coverage"
    cap = copy.deepcopy(cap)
    JOIN_EDITS[edit](g, cap)
    got = C.coverage_failures(key, g, cap, anchors=anchors) if anchors is not None else C.coverage_failures(key, g, cap)
    caught = any(got.values())
    assert caught, f"item 3: coverage passes the {edit} change"


def test_r_exit_reconciles_best_pair_identity_and_archived_statistics():
    """Code review r3 item 11 (B8) on the saved game Sol used (fix C's smoke, copy 1 deal 980607): changing the
    captured `r` of the best pair the archive names (its sell index and buy slot at k = 0) fails coverage (`firings`)
    and makes that exit unreconciled in the readout, which then withholds its R metrics. The unmodified game
    reconciles every exit (the control)."""
    C, g, cap, cdir = _saved_on(FIXC_SMOKE)
    import round32_rules as R
    clean_ok = not any(C.coverage_failures((1, 980607), g, cap).values())
    assert clean_ok, "control: the unmodified game fails coverage"
    loaded = {"copy": 1, "deal": 980607, "records": copy.deepcopy(cap["records"]), "states": {},
              "label": {"won": "0", "end_cell": "A8_Boss"}, "coverage": {f: True for f in C.COVERAGE_FIELDS}}
    _, exits = R.game_readout(loaded)
    all_reconciled = bool(exits) and all(x["reconciled"] for x in exits)
    del exits
    assert all_reconciled, "control: an unmodified exit of the saved game does not reconcile"
    f = next((f for f in cap["records"]["rr_firings"] if f.get("evals") and (f["evals"][0].get("eval") or {})
              .get("sell_key")), None)
    if f is None:
        pytest.fail("the saved game holds no RR78 exit with an archived best pair")
    ep = f["evals"][0]["eval"]
    m = copy.deepcopy(cap)
    best = [p for p in m["records"]["r_pairs"] if p["firing"] == f["key"] and p["k"] == 0 and
            (p["i"], p["slot"]) == (ep["sell_index"], ep["buy_slot"])]
    if len(best) != 1:
        pytest.fail("the saved game's archived best pair is not one captured pair row")
    best[0]["r"] = 9e9
    covered = bool(C.coverage_failures((1, 980607), g, m)["firings"])
    loaded["records"] = m["records"]
    _, ex = R.game_readout(loaded)
    withheld = not next(x for x in ex if x["firing"] == f["key"])["reconciled"]
    assert covered, "item 11: coverage passes a changed statistic of the archived best pair"
    assert withheld, "item 11: the readout reconciles an exit whose best pair's statistic changed"
