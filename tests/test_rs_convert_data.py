"""Stage 2 step 2 acceptance on Rust 0.2.3 (py-rust023): the Stage 2 test data (42404f6 side,
notes/decisions/rust_port/stage2/build/: golden_py.py 2.1, discard_py.py 2.2, fixtures_py.py 2.3, partb_py.py, gen_classes.py)
loads, round-trips, passes the seed check, and holds what the brief requires (the golden-walk minimums, the stale
discards_left memo, the fixture list). Data: JRU_S2DATA (default /tmp/jru/stage2_testdata; manifest.tsv there)."""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import canon  # noqa: E402
from jackdaw.core import Game  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata"))
BUILD = ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build"
pytestmark = pytest.mark.skipif(not (DATA / "golden" / "honest").is_dir(),
                                reason=f"Stage 2 data missing in {DATA}: run stage2/build (notes_12.md, Commands)")
FIXTURE_IDS = [
    "dm_blue", "dm_steel_stone", "dm_drivers_license", "dm_acrobat_dusk_last_hand", "dm_enhanced_sealed_deck",
    "dm_bootstraps_tooth", "dm_hiker_deck", "bd_lucky_normal1", "bd_lucky_normal4", "bd_lucky_normal8",
    "bd_lucky_normal16", "bd_lucky_red_seal", "bd_lucky_dusk", "bd_lucky_seltzer", "bd_lucky_hack",
    "bd_lucky_sock_buskin", "bd_lucky_hanging_chad", "bd_lucky_blueprint_brainstorm", "bd_bull_bootstraps_tooth_matador",
    "bd_random_jokers", "bd_8ball_full_slots", "bd_8ball_free_slots",
    *[f"boss_matador_{b}" for b in ("tooth", "hook", "psychic", "eye", "mouth", "club", "flint", "arm", "ox", "wall")],
    "boss_bell_8", "boss_bell_10", "boss_bell_12", "fd_middle", "fd_all", "fd_forced_hidden", "fd_hidden_held_effect",
    "fd_wheel", "fd_house", "fd_mark", "fd_fish_after_play", "ch_stencil_swashbuckler", "ch_after_play_prepped",
    "ch_stencil_debuffed", "fish_prepped_at_deal", "jk_editions_negative_full", "jk_stickers_debuffed_full",
    "jk_observatory", "hd_splash", "hd_four_fingers", "hd_shortcut", "hd_smeared", "hd_pareidolia", "hd_oversized_10",
    "hd_oversized_12"]


def files(sub: str) -> list[Path]:
    return sorted((DATA / sub).rglob("*.jsonl.gz"))


def records(sub: str):
    for f in files(sub):
        for r in S.lines(str(f)):
            if "snap" in r:
                yield f, r


@pytest.mark.parametrize("sub", ["golden/legacy", "golden/honest", "discard", "fixtures", "partb"])
def test_every_record_loads_and_round_trips(sub):
    """Game.from_dict accepts every converted state and re-exports it unchanged."""
    n = 0
    for f, r in records(sub):
        conv = canon.from_json_compatible(r["snap"])
        assert canon.diff(conv, Game.from_dict(conv).to_dict(), limit=5) == [], (f.name, r.get("step", r.get("id")))
        n += 1
    assert n > 0


def test_golden_minimums():
    """The frozen tests' assertions carried over (Stage 2 decision 6): at least 800 scored states (legacy), at least
    50 with differing bounds and at least 4 with menu_hidden (honest), on the full 120-seed walks."""
    leg = json.load(open(DATA / "golden" / "legacy_summary_120.json"))
    hon = json.load(open(DATA / "golden" / "honest_summary_120.json"))
    assert leg["scored_states"] >= 800 and hon["bounds_differ_states"] >= 50 and hon["menu_hidden_states"] >= 4
    assert hon["states"] == leg["states"] + 4


def test_golden_records_hold_the_answers():
    """Every golden record carries the converted state, table, memo, last total and observation; every hand-play
    record carries the Python answers (legacy: per-combo ScoreResult and mismatch_reasons; honest: low and high)."""
    for mode, keys in (("legacy", {"hand_summary", "menu"}),
                       ("honest", {"hand_summary", "menu", "menu_high", "menu_hidden", "global", "hand_card"})):
        n = scored = 0
        for f, r in records(f"golden/{mode}"):
            assert keys <= set(r["obs"]) and {"table", "memo_discards_left", "last_score_total"} <= set(r)
            if r["answers"] is not None:
                scored += 1
                c = r["answers"]["combos"]
                assert mode == "honest" or (c and {"score", "mismatch_reasons"} <= set(c[0]))
                assert mode == "legacy" or not c or {"low", "high"} <= set(c[0])
            n += 1
        assert n > 2000 and scored > 800, (mode, n, scored)


def test_discard_memo_is_the_stale_top_level_value():
    """2.2: the memo is absent at every hand-play state before the episode's first play (and the menu is zero there)
    and differs from the live counter on some states after it (the Stage 2 finding)."""
    absent = stale = n = 0
    for f, r in records("discard"):
        n += 1
        if r["memo_discards_left"] is None:
            absent += 1
            assert r["last_score_total"] is None
            assert not any(r["obs"]["menu_discard"]) and not any(r["obs"]["menu_discard_ratio"])
        elif r["memo_discards_left"] != r["live_discards_left"]:
            stale += 1
    assert n > 500 and absent > 20 and stale > 20, (n, absent, stale)


def test_fixture_list_is_complete():
    """2.3: every fixture of plan_draft.md 2.3 is present, each also as a discard-menu state (`+dm`) outside the
    discard family; the Crimson Heart fixtures hold an engine-chosen debuffed joker (Stencil in ch_stencil_debuffed)."""
    got = {r["id"]: r for _, r in records("fixtures")}
    want = set(FIXTURE_IDS) | {f + "+dm" for f in FIXTURE_IDS if not f.startswith("dm_")}
    assert want <= set(got), sorted(want - set(got))
    assert got["ch_stencil_debuffed"]["debuffed_jokers"] == ["j_stencil"]
    assert got["ch_stencil_swashbuckler"]["debuffed_jokers"]
    assert all(got[f]["discard_nonzero"] for f in FIXTURE_IDS if f.startswith("dm_"))


def test_seed_check_and_its_negative_control():
    """The seed check passes on the data; a file with a panel seed fails it (exit status 1)."""
    check = BUILD / "check_seeds.py"
    assert subprocess.run([sys.executable, str(check), str(DATA)], capture_output=True).returncode == 0
    with tempfile.TemporaryDirectory() as d:
        with gzip.open(os.path.join(d, "bad.jsonl.gz"), "wt") as f:
            f.write(json.dumps({"seed": 100005}) + "\n")
        assert subprocess.run([sys.executable, str(check), d], capture_output=True).returncode == 1


def test_bare_editions_load_without_a_value():
    """Mapping E (Stage 2 finding): 42404f6's Aura / Wheel of Fortune / Ectoplasm write a bare edition dict that scores
    no value; the converter adds `type` only. Such cards are in the golden walks, load, and keep no value key on Rust's
    re-export. Control: without `type` (the prototype's output) Rust refuses the state."""
    VALUE = {"foil": "chips", "holo": "mult", "polychrome": "x_mult"}
    found = []
    for f, r in records("golden/honest"):
        for area, cards in r["snap"]["areas"].items():
            for i, c in enumerate(cards):
                ed = c.get("edition")
                if ed and ed["type"] in VALUE and VALUE[ed["type"]] not in ed:
                    found.append((f.name, r["step"], area, i))
                    if len(found) <= 3:
                        conv = canon.from_json_compatible(r["snap"])
                        assert Game.from_dict(conv).to_dict()["areas"][area][i]["edition"] == ed
                        del conv["areas"][area][i]["edition"]["type"]
                        with pytest.raises(ValueError, match="type"):
                            Game.from_dict(conv)
    assert found, "no bare edition in the golden walks"
