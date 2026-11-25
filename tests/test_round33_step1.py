"""Round 33 Step 1 pure functions (scripts/round33_step1.py). Archive-backed tests skip when the C2-O archive is absent."""
from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_step1 as r33  # noqa: E402


def test_allocation_reproduces_the_frozen_list():
    rows = r33.allocation()
    assert len(rows) == 300
    assert hashlib.sha256(r33.allocation_text(rows).encode()).hexdigest() == r33.ALLOC_SHA256
    fit = [d for _, d, s in rows if s == "fit"]
    probe = [d for _, d, s in rows if s == "probe"]
    assert (len(fit), len(probe)) == (200, 100)
    assert fit[:5] == [939207, 939325, 939270, 939291, 939609]
    assert probe[:5] == [939463, 939736, 939026, 939540, 939199]
    assert r33.fit_deals() == fit


def test_allocation_refuses_a_changed_list(monkeypatch):
    monkeypatch.setattr(r33, "ALLOC_KEY", "round33-r-shadow-v2:{deal}")
    try:
        r33.checked_allocation()
    except SystemExit as e:
        assert "sha256" in str(e)
    else:
        raise AssertionError("a changed allocation was accepted")


def test_module_imports_no_engine():
    code = ("import sys; sys.path.insert(0, 'scripts'); import round33_step1; "
            "bad = [m for m in sys.modules if m.split('.')[0] in ('jackdaw', 'torch', 'sb3_contrib', "
            "'stable_baselines3', 'gymnasium', 'rust_scripted_shop', 'shop26_stage_c')]; print(bad); assert not bad")
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


# ------------------------------------------------------------------------------------------------ archive reader
AGENT = "shop26c2p1_s1+ov2"
HAVE_ARCHIVE = (r33.ARCHIVE / "c2o_m1/ckpt").is_dir()
needs_archive = pytest.mark.skipif(not HAVE_ARCHIVE, reason=f"C2-O archive absent at {r33.ARCHIVE}")


def mini_game(deal: int, agent: str = AGENT) -> dict:
    return {"identity": {"model_sha256": r33.PINS[agent]}, "row": {"seed": deal, "blinds": deal % 7}}


def write_archive(root: Path, games_per_part: dict[int, list[int]], gz_parts=(), agent=AGENT, shard="c2o_m1"):
    d = root / shard / "ckpt"
    d.mkdir(parents=True, exist_ok=True)
    for k in range(8):
        text = "".join(json.dumps(mini_game(x, agent)) + "\n" for x in games_per_part.get(k, []))
        p = d / f"{agent}_AO1C_part{k}of8.jsonl"
        if k in gz_parts:
            with gzip.open(str(p) + ".gz", "wt") as f:
                f.write(text)
        else:
            p.write_text(text)
    return root


def test_reader_indexes_plain_and_gz_parts(tmp_path):
    root = write_archive(tmp_path, {0: [939000, 939001], 3: [939002], 7: [974000]}, gz_parts=(3, 7))
    idx = r33.index_copy(AGENT, root)
    assert sorted(idx) == [939000, 939001, 939002, 974000]
    assert json.loads(idx[939002])["row"]["blinds"] == 939002 % 7
    assert dict(r33.iter_copy(AGENT, root, deals=[939001])).keys() == {939001}


def test_reader_refuses_bad_archives(tmp_path):
    root = write_archive(tmp_path / "dup", {0: [939000], 1: [939000]})
    with pytest.raises(ValueError, match="twice"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "both", {0: [939000]})
    with gzip.open(root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part0of8.jsonl.gz", "wt") as f:
        f.write("")
    with pytest.raises(FileNotFoundError, match="part 0"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "gap", {0: [939000]})
    (root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part5of8.jsonl").unlink()
    with pytest.raises(FileNotFoundError, match="part 5"):
        r33.index_copy(AGENT, root)
    root = write_archive(tmp_path / "missing", {0: [939000]})
    with pytest.raises(ValueError, match="missing"):
        r33.index_copy(AGENT, root, deals=[939000, 939001])
    root = write_archive(tmp_path / "pin", {0: [939000]})
    (root / "c2o_m1/ckpt" / f"{AGENT}_AO1C_part1of8.jsonl").write_text(
        json.dumps(mini_game(939001, "shop26c2p1_s2+ov2")) + "\n")
    with pytest.raises(ValueError, match="pin"):
        r33.index_copy(AGENT, root)


def test_iter_run_names_copies_by_model_pin(tmp_path):
    (tmp_path / "ckpt").mkdir()
    (tmp_path / "ckpt/any_name.jsonl").write_text(
        json.dumps(mini_game(939000)) + "\n" + json.dumps(mini_game(939000, "shop26c2p2_s3+ov2")) + "\n")
    assert [(a, d) for a, d, _ in r33.iter_run(tmp_path)] == [(AGENT, 939000), ("shop26c2p2_s3+ov2", 939000)]
    (tmp_path / "ckpt/more.jsonl").write_text(json.dumps(mini_game(939000)) + "\n")
    with pytest.raises(ValueError, match="twice"):
        list(r33.iter_run(tmp_path))


def test_lineage():
    assert [r33.lineage(a) for a in r33.SLOT1] == ["s1", "s2", "s3"]
    assert r33.lineage("shop26c2p4_s2+ov2+shopAO1C") == "s2"
    assert sorted(r33.lineage(a) for a in r33.PINS) == ["s1"] * 5 + ["s2"] * 5 + ["s3"] * 5


def ev(action, dollars=30, phase="shop", rule="", set_=""):
    return {"seed": 939000, "ante": 0, "phase": phase, "action": action, "key": "", "set": set_, "cost": "",
            "dollars": dollars, "rule": rule}


def exit_game(visits: list[dict], events: list[dict], n_jokers: list[int]) -> dict:
    return {"row": {"seed": 939000, "visits": visits},
            "ao_log": [{"visit": v + 1, "n_jokers": n} for v, n in enumerate(n_jokers)], "events": events}


def test_archive_qualifying_filter():
    visits = [{"ante": a, "joker_buys": b} for a, b in [(3, 0), (4, 0), (4, 1), (5, 0), (6, 0), (6, 0), (7, 0)]]
    events = [ev("NextRound"),                                   # 1: ante 3
              ev("Reroll"), ev("NextRound"),                     # 2: qualifies
              ev("BuyCard", set_="Joker"), ev("NextRound"),      # 3: joker_buys 1
              ev("SellJoker", phase="pack_opening"), ev("NextRound"),   # 4: agent sale in a pack
              ev("NextRound", dollars=24),                       # 5: $24
              ev("NextRound"),                                   # 6: 4 jokers
              ev("NextRound")]                                   # 7: ante 7
    g = exit_game(visits, events, [5, 5, 5, 5, 5, 4, 5])
    assert r33.archive_qualifying(g) == [(2, 4)]
    g["events"][5] = ev("SellJoker", phase="pack_opening", rule="RAO")    # a scripted sale is not the agent's
    assert r33.archive_qualifying(g) == [(2, 4), (4, 5)]
    g["events"].pop()
    with pytest.raises(ValueError, match="visits"):
        r33.archive_qualifying(g)


@needs_archive
def test_archive_reproduces_facts7_table():
    per = r33.archive_qualifying_all()
    assert len(per) == 900
    assert r33.qualifying_table(per, r33.checked_allocation()) == r33.FACTS7
    assert sum(bool(q) for q in per.values()) == r33.FACTS7_POOLED


@needs_archive
def test_reader_on_the_real_archive_slot1_copy():
    deals = [d for _, d, _ in r33.allocation()][:20]
    got = dict(r33.iter_copy(AGENT, deals=deals))
    assert sorted(got) == sorted(deals)
    assert all(g["identity"]["model_sha256"] == r33.PINS[AGENT] for g in got.values())
