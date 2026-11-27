"""Round 34 build unit 1 (round34/prereg.md v4 sections 4, 5 and 13): the route admission and its refusals, the list
pins, the list builder's free checks, and the smoke comparator on archived games. No games are played."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import round34_check as c34  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402

ARM = "LHF2RR78AOa4"
P1, C1, P2 = "shop13c_s1+ov2", "shop26c2p1_s1+ov2", "shop13c_s2+ov2"
OTHER_ENVS = (rss.ROUND28_ADMISSION_ENV, rss.ROUND29_ADMISSION_ENV, rss.ROUND30_ADMISSION_ENV,
              rss.ROUND31_ADMISSION_ENV, rss.ROUND32_ADMISSION_ENV)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for e in (*OTHER_ENVS, rss.ROUND34_ADMISSION_ENV):
        monkeypatch.delenv(e, raising=False)


def admit(monkeypatch, stage: str, *names: str, sha: dict | None = None) -> None:
    lists = [{"name": n, "sha256": (sha or rss.ROUND34_LIST_SHA256)[n]} for n in names]
    monkeypatch.setenv(rss.ROUND34_ADMISSION_ENV, json.dumps({"stage": stage, "lists": lists}))


def refused(seed, arm=ARM, agent=P1) -> bool:
    try:
        rss.check_deal(seed, arm, agent)
    except SystemExit:
        return True
    return False


# ------------------------------------------------------------------------------------------------ admission
def test_smoke_parent_admits_its_listed_games_only(monkeypatch):
    admit(monkeypatch, "smoke", "smoke_parent")
    assert not refused(980562, agent=P1)
    assert not refused(980055, agent=P2)
    assert refused(980562, agent=C1)                  # the candidate copy on a smoke deal
    assert refused(980055, agent=P1)                  # a smoke deal of another copy only
    assert refused(980587, agent=P1)                  # pilot rank 0
    assert refused(980562, arm="LH2RR78AOa4")         # another arm
    assert refused(927000, agent=P1)                  # the fresh block
    assert refused(100000, agent=P1)                  # the panel


def test_smoke_parent_admission_refuses_beside_another_round(monkeypatch):
    admit(monkeypatch, "smoke", "smoke_parent")
    for env in OTHER_ENVS:
        monkeypatch.setenv(env, json.dumps({"route": "B", "pairs": {}}))
        assert refused(980562, agent=P1), env
        monkeypatch.delenv(env)
    assert not refused(980562, agent=P1)


def test_a_list_outside_its_stage_or_with_a_wrong_hash_admits_nothing(monkeypatch):
    admit(monkeypatch, "pilot", "smoke_parent")
    assert refused(980562, agent=P1)
    admit(monkeypatch, "smoke", "smoke_parent", sha={"smoke_parent": "0" * 64})
    assert refused(980562, agent=P1)
    monkeypatch.setenv(rss.ROUND34_ADMISSION_ENV, json.dumps({"stage": "smoke", "lists": []}))
    assert refused(980562, agent=P1)


def test_tampered_list_bytes_are_refused(monkeypatch, tmp_path):
    admit(monkeypatch, "smoke", "smoke_parent")
    real = rss.round34_list_path("smoke_parent").read_text()
    fake = tmp_path / "smoke_parent.txt"
    fake.write_text(real + f"{P1} 980000\n")
    monkeypatch.setattr(rss, "round34_list_path", lambda name: fake)
    assert refused(980000, agent=P1)
    assert refused(980562, agent=P1)                  # the whole list is refused, not only the added line


def test_fresh_block_refused_for_every_arm_without_the_fresh_admission():
    for arm in ("C", "LH2RR78AOa4", ARM):
        assert refused(927000, arm=arm) and refused(928499, arm=arm)
    assert not refused(926999, arm="C") and not refused(928500, arm="C")


def test_fresh_admission_admits_both_lineages_on_the_block(monkeypatch):
    admit(monkeypatch, "fresh", "fresh_candidate", "fresh_parent")
    assert not refused(927000, agent=C1) and not refused(928499, agent=P2)
    assert refused(927000, agent="shop26c2p1_s9+ov2")
    assert refused(980562, agent=P1)


FRESH_LISTS = {n: rss.ROUND34_LIST_SHA256[n] for n in ("fresh_candidate", "fresh_parent")}
HELPS_RECEIPT = {"schema": "round34-receipt-v1", "stage": "fresh", "host": "mac", "status": "HELPS", "pass": True,
                 "lists": FRESH_LISTS}


@pytest.fixture
def receipts(monkeypatch, tmp_path):
    """A receipts folder in tmp_path (the committed one is never touched); returns a writer giving the sha256."""
    import hashlib
    root = tmp_path / "repo"
    d = root.joinpath(*rss.ROUND34_RECEIPT_DIR)
    d.mkdir(parents=True)
    monkeypatch.setattr(rss, "__file__", str(root / "scripts" / "rust_scripted_shop.py"))

    def write(doc: dict | bytes) -> str:
        raw = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
        (d / "fresh.json").write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()
    return write


def admit_panel(monkeypatch, sha) -> None:
    monkeypatch.setenv(rss.ROUND34_ADMISSION_ENV, json.dumps({"stage": "panel", "receipt_sha256": sha, "lists": [
        {"name": "panel", "sha256": rss.ROUND34_LIST_SHA256["panel"]}]}))


def test_panel_admits_its_list_only_with_the_logged_helps_receipt(monkeypatch, receipts):
    sha = receipts(HELPS_RECEIPT)
    monkeypatch.setattr(rss, "round34_list_path", lambda name: Path(c34.LIST_DIR) / f"{name}.txt")
    admit_panel(monkeypatch, sha)
    assert not refused(100000, agent=C1) and not refused(100299, agent="shop26c2p1_s3+ov2")
    assert refused(100000, agent=P1)                    # the panel plays the candidate only
    assert refused(980587, agent=C1)


@pytest.mark.parametrize("change", [
    {"status": "UNRESOLVED"}, {"status": "HURTS"}, {"pass": False}, {"stage": "pilot"}, {"host": "linux"},
    {"schema": "round34-receipt-v0"}, {"lists": {**FRESH_LISTS, "fresh_parent": "0" * 64}}])
def test_panel_refuses_a_receipt_that_is_not_a_fresh_helps_on_the_pinned_lists(monkeypatch, receipts, change):
    monkeypatch.setattr(rss, "round34_list_path", lambda name: Path(c34.LIST_DIR) / f"{name}.txt")
    admit_panel(monkeypatch, receipts({**HELPS_RECEIPT, **change}))
    assert refused(100000, agent=C1)


def test_panel_refuses_a_missing_tampered_or_unreadable_receipt(monkeypatch, receipts, tmp_path):
    monkeypatch.setattr(rss, "round34_list_path", lambda name: Path(c34.LIST_DIR) / f"{name}.txt")
    admit_panel(monkeypatch, "0" * 64)
    assert refused(100000, agent=C1)                    # no receipt file
    sha = receipts(HELPS_RECEIPT)
    receipts({**HELPS_RECEIPT, "note": "edited"})       # the committed bytes changed after the hash was logged
    admit_panel(monkeypatch, sha)
    assert refused(100000, agent=C1)
    admit_panel(monkeypatch, receipts(b"{not json"))
    assert refused(100000, agent=C1)
    admit_panel(monkeypatch, None)
    assert refused(100000, agent=C1)


def test_pilot_admits_candidates_on_pilot_ranks_only(monkeypatch):
    admit(monkeypatch, "pilot", "pilot")
    assert not refused(980587, agent=C1)
    assert refused(980587, agent=P1)
    assert refused(980562, agent=C1)                  # a smoke deal (rank 302)


def test_round34_route_records_hand_event_steps_only(monkeypatch):
    import rust_shop_panel as rsp
    assert rsp.route_records() == {"steps": False, "trace": False}
    admit(monkeypatch, "smoke", "smoke_parent")
    assert rsp.route_records() == {"steps": True, "trace": False}


# ------------------------------------------------------------------------------------------------ lists
def test_builder_reproduces_the_committed_pinned_lists():
    texts = c34.build_lists()
    assert set(texts) == set(rss.ROUND34_LIST_SHA256)
    for name, text in texts.items():
        assert rss.round34_list_path(name).read_text() == text
        assert c34.sha256(text.encode()) == rss.ROUND34_LIST_SHA256[name]
    assert len(texts["pilot"].splitlines()) == 900 and len(texts["fresh_parent"].splitlines()) == 4500


def test_builder_free_checks():
    order = c34.hash_order()
    pilot = order[:300]
    assert c34.sha256("".join(f"{d}\n" for d in pilot).encode()) == c34.PILOT_DEALS_SHA256
    assert tuple(pilot[:10]) == c34.PILOT_FIRST_TEN
    assert tuple(c34.smoke_keys(order, c34.pairs())) == c34.SMOKE_KEYS


def test_builder_refuses_a_changed_pairs_file(monkeypatch, tmp_path):
    f = tmp_path / "pairs.csv"
    f.write_bytes(c34.PAIRS.read_bytes() + b"\n")
    monkeypatch.setattr(c34, "PAIRS", f)
    with pytest.raises(SystemExit):
        c34.build_lists()


def test_smoke_table_is_pinned():
    table = c34.smoke_table()
    assert sorted(table) == sorted(c34.SMOKE_KEYS)
    assert {r["fill"] for r in table.values()} == {"0", "1"}


# ------------------------------------------------------------------------------------------------ comparator
needs_archive = pytest.mark.skipif(not c34.ARCHIVE.is_dir(), reason="the Round 29 archive is on the Linux box and Mac")


def live_copy(ref: dict, digest: str, fill: bool) -> dict:
    """The archived game as a live replay would record it on this host: the LHF identity at the live digest and wheel."""
    import lhf_rule as L
    g = copy.deepcopy(ref)
    g["identity"]["obs"]["v2_digest"] = digest
    g["identity"]["engine"] = c34.r29.PLATFORM_ENGINES[c34.host_platform()]
    if fill:
        g["identity"]["lhf"] = L.config(*rss.ARMS[ARM]["lh_var"][:2])
    return g


@needs_archive
@pytest.mark.parametrize("key", c34.SMOKE_KEYS)
def test_comparator_passes_an_archived_game_against_itself(key):
    row = c34.smoke_table()[key]
    ref = c34.reference(key, row)
    digest = c34.approved_v2()
    got = c34.compare_one(key, row, ref, live_copy(ref, digest, row["fill"] == "1"), digest)
    assert got["result"] == "pass", got


@needs_archive
@pytest.mark.parametrize("stream,i,field", [("hands", 5, "step"), ("hands", 5, "total"), ("lhf_exec", 1, "targets")])
def test_comparator_names_a_changed_hand_as_a_play_difference(stream, i, field):
    """A changed hand row (a scored total, an executed LHF action) is a play difference, named by its stream, row, key
    and engine step. (None of the 12 smoke references has a hand event: SellJoker / UseConsumable in a hand are rare.)"""
    key = (2, 980055)
    row = c34.smoke_table()[key]
    ref = c34.reference(key, row)
    digest = c34.approved_v2()
    rep = live_copy(ref, digest, False)
    rep[stream][i][field] = 99999
    got = c34.compare_one(key, row, ref, rep, digest)
    assert got["result"] == "play" and not got["identity"]
    assert (got["first"]["stream"], got["first"]["index"], got["first"]["keys"], got["first"]["step"]) == \
        (stream, i, [field], ref[stream][i]["step"])


@needs_archive
def test_comparator_names_an_identity_only_difference():
    key = (1, 980258)
    row = c34.smoke_table()[key]
    ref = c34.reference(key, row)
    digest = c34.approved_v2()
    rep = live_copy(ref, digest, True)
    rep["identity"]["lhf"]["S"] = -1
    got = c34.compare_one(key, row, ref, rep, digest)
    assert got["result"] == "identity" and not got["play"]
    assert got["first"]["stream"] == "identity" and got["first"]["keys"] == got["identity"]    # Sol r2 finding 11
