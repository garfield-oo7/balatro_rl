"""Round 34 stage readouts (scripts/round34_check.py; round34/prereg.md v4 sections 5-9 and 13 item 4): validity of a
stage output, the pilot gate and the fresh verdict on fixtures with hand-computed answers, and the secondary readouts.
The real games are unit 1's 12 committed parent replays (no game is played here)."""
from __future__ import annotations

import json
import math
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round34_check as c34  # noqa: E402

UNIT1 = ROOT / "notes/decisions/rust_port/round34/results/build_unit1_parent_replays_linux/ckpt.tar.gz"
PARENTS = {c34.agent("parent", k): [d for kk, d in c34.SMOKE_KEYS if kk == k] for k in c34.COPIES}
linux_only = pytest.mark.skipif(c34.host_platform() != "linux" or not c34.native_is_stage_c(),
                                reason="unit 1's replays carry the Linux wheel and Stage C's obs v2 digest")


@pytest.fixture
def replays(tmp_path) -> Path:
    """OUT/ckpt holding unit 1's 12 parent replays, one file per game as the dev replay wrote them."""
    with tarfile.open(UNIT1) as t:
        t.extractall(tmp_path, filter="data")
    return tmp_path


def lines_of(out: Path) -> dict[Path, list[dict]]:
    return {f: [json.loads(x) for x in f.read_text().splitlines()] for f in sorted((out / "ckpt").glob("*.jsonl"))}


def rewrite(f: Path, games: list[dict]) -> None:
    f.write_text("".join(json.dumps(g) + "\n" for g in games))


# ------------------------------------------------------------------------------------------------ validity
@linux_only
def test_unit1_replays_are_a_valid_complete_output(replays):
    got = c34.scan_output(replays, PARENTS, "linux")
    assert got["failures"] == [] and len(got["games"]) == 12
    assert sum(g["lhf_decisions"] for g in got["games"].values()) == 23        # facts 10
    assert sum(g["won"] for g in got["games"].values()) == 2


@linux_only
def test_identity_is_checked_against_the_launch_host_wheel(replays):
    assert any("mac wheel" in m for m in c34.scan_output(replays, PARENTS, "mac")["failures"])


@linux_only
@pytest.mark.parametrize("change,match", [
    (lambda g: g["row"].__setitem__("masked_taken", 1), "masked actions"),
    (lambda g: g["game_end"][0].__setitem__("outcome", "truncated"), "truncated"),
    (lambda g: g["row"].__setitem__("dead_end", 1), "dead end"),
    (lambda g: g["identity"].__setitem__("model_sha256", "0" * 64), "model sha256"),
    (lambda g: g.pop("game_end"), "game_end")])
def test_an_invalid_game_is_named(replays, change, match):
    f = next(iter(lines_of(replays)))
    g = lines_of(replays)[f][0]
    change(g)
    rewrite(f, [g])
    assert any(match in m for m in c34.scan_output(replays, PARENTS, "linux")["failures"])


@linux_only
def test_missing_doubled_and_unlisted_games_fail(replays):
    files = lines_of(replays)
    f0, f1 = list(files)[:2]
    rewrite(f0, files[f0] * 2)
    f1.unlink()
    lists = {**PARENTS, c34.agent("parent", 1): PARENTS[c34.agent("parent", 1)][:3]}
    bad = c34.scan_output(replays, lists, "linux")["failures"]
    assert any("played twice" in m for m in bad)
    assert any("missing" in m for m in bad)
    assert any("not on the stage's lists" in m for m in bad)


@linux_only
def test_replay_games_reads_any_chunk_naming(replays):
    for f in (replays / "ckpt").glob("*.jsonl"):
        f.rename(f.with_name(f.name.replace(f"_{f.stem.rsplit('_', 1)[1]}.jsonl", f"_part{f.stem[-1]}of4.jsonl")))
    assert len(c34.replay_games(replays, "smoke_parent")) == 12


# ------------------------------------------------------------------------------------------------ the pilot gate
def games(table: dict) -> dict:
    return {key: {"blinds": b, "won": w} for key, (b, w) in table.items()}


def test_pilot_gate_by_hand():
    """b: deal 1 (2, 1, 0), deal 2 (0, 0, 0), deal 3 (-1, 2, 2): S = 6, copy means (1, 0, 1), sample variance 1/3;
    one candidate win the world lost: N = 1. S < 90: KILL."""
    world = {(k, d): (10, 0) for k in (1, 2, 3) for d in (1, 2, 3)}
    b = {(1, 1): 2, (2, 1): 1, (3, 1): 0, (1, 3): -1, (2, 3): 2, (3, 3): 2}
    cand = {key: (10 + b.get(key, 0), int(key == (2, 3))) for key in world}
    got = c34.pilot_gate(games(cand), games(world))
    assert (got["S"], got["N"], got["status"], got["pass"]) == (6, 1, "KILL", False)
    assert math.isclose(got["spread_blinds"], math.sqrt(1 / 3))
    assert math.isclose(got["spread_wins"], math.sqrt(1 / 27))


def pilot(total_b: int, total_w: int, swing: int = 0) -> tuple[dict, dict]:
    """900 copy-deals; +1 blind on the first `total_b` copy-deals, one net candidate win per `total_w`, and a +-swing per
    deal (all copies) that cancels over the 300 deals."""
    world = {(k, d): (12, 0) for k in (1, 2, 3) for d in range(300)}
    cand = {}
    for i, (k, d) in enumerate(sorted(world, key=lambda x: (x[1], x[0]))):
        cand[(k, d)] = (12 + (i < total_b) + (swing if d % 2 else -swing), int(i < total_w))
    if total_w < 0:
        world = {key: (b, int(i < -total_w)) for i, (key, (b, _)) in enumerate(sorted(world.items()))}
    return games(cand), games(world)


@pytest.mark.parametrize("S,N,status", [(90, 0, "PASS"), (89, 0, "KILL"), (90, -1, "KILL"), (300, 5, "PASS")])
def test_pilot_kill_is_on_integer_sums(S, N, status):
    got = c34.pilot_gate(*pilot(S, N))
    assert (got["S"], got["N"], got["status"]) == (S, N, status)


def test_pilot_blinds_spread_stop_at_3_46():
    over = c34.pilot_gate(*pilot(90, 0, swing=4))         # copy means about +-4: SD about 4 > 3.46
    under = c34.pilot_gate(*pilot(90, 0, swing=3))
    assert (over["status"], over["spread_stop"], over["kill"]) == ("SPREAD_STOP", True, False)
    assert under["status"] == "PASS" and under["spread_blinds"] < 3.46


def test_kill_is_reported_before_the_spread_stop():
    got = c34.pilot_gate(*pilot(10, 0, swing=4))
    assert (got["status"], got["spread_stop"]) == ("KILL", True)


# ------------------------------------------------------------------------------------------------ the fresh verdict
def fresh(db: list[int], dw: dict[tuple[int, int], int] | None = None) -> tuple[dict, dict]:
    """Per deal d all three copies gain db[d] blinds; dw: per copy-deal candidate won minus parent won."""
    par = {(k, d): (10, 0) for k in (1, 2, 3) for d in range(len(db))}
    cand = {(k, d): (10 + db[d], 0) for k, d in par}
    for key, x in (dw or {}).items():
        if x > 0:
            cand[key] = (cand[key][0], 1)
        else:
            par[key] = (10, 1)
    return games(cand), games(par)


def test_fresh_verdict_by_hand():
    """Db = (1, 0, 2, 1): D = 1, sd = sqrt(2/3), SE = sd / 2, interval 1 +- 1.96 x 0.4082 = [0.1998, 1.8002]."""
    got = c34.fresh_verdict(*fresh([1, 0, 2, 1]))
    assert got["verdict"] == "HELPS"
    assert math.isclose(got["blinds"]["P"], 1.0)
    assert math.isclose(got["blinds"]["lower"], 1 - c34.r29.r28.Z95 * math.sqrt(2 / 3) / 2)
    assert f"{got['blinds']['lower']:.4f}" == "0.1998"


def test_fresh_helps_needs_a_nonnegative_win_sum():
    assert c34.fresh_verdict(*fresh([1, 0, 2, 1], {(1, 0): 1, (2, 1): -1}))["verdict"] == "HELPS"     # win sum 0
    got = c34.fresh_verdict(*fresh([1, 0, 2, 1], {(1, 0): -1}))
    assert (got["verdict"], got["win_sum"], got["win_interval_includes_loss"]) == ("UNRESOLVED", -1, True)


def test_fresh_hurts_and_unresolved():
    assert c34.fresh_verdict(*fresh([-1, 0, -2, -1]))["verdict"] == "HURTS"
    assert c34.fresh_verdict(*fresh([1, -1, 2, -1]))["verdict"] == "UNRESOLVED"


def test_fresh_verdict_refuses_unpaired_arms():
    cand, par = fresh([1, 0])
    cand.pop((1, 0))
    with pytest.raises(SystemExit):
        c34.fresh_verdict(cand, par)


def test_secondary_readouts():
    keys = [(k, d) for k in (1, 2, 3) for d in (1, 2)]
    par = {key: {"blinds": 10, "won": 0, "end_ante": 4, "end_slot": "Boss"} for key in keys}
    cand = {key: {"blinds": 24 if key == (1, 1) else 10, "won": int(key == (1, 1)),
                  "end_ante": 8 if key == (1, 1) else 4, "end_slot": "Boss", "lh_changed": 1, "lhf_decisions": 0,
                  "rr_swaps": 2, "rr_rerolls": 0, "ao_changing_firings": 1, "seconds": 100.0, "bytes": 1000}
            for key in keys}
    got = c34.secondary(cand, par, par_is_world=True)
    assert (got["wins_gained"], got["wins_lost"]) == (1, 0)
    assert got["parent"]["boss_loss_share"]["4"] == 1.0 and got["candidate"]["boss_loss_share"]["4"] == 5 / 6
    assert got["candidate"]["activity"]["rr_swaps"] == 12 and "activity" not in got["parent"]
    assert got["lineages"]["1"]["blinds"]["P"] == 7.0
