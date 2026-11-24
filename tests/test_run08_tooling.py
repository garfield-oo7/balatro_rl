"""run08 panel tooling (notes/decisions/run08_preregistration.md): model sets resolve to the files
training wrote, the primary pairs each run08 seed with the run07 seed of the same number and reads
the verdict as pre-registered, the per-band readouts reproduce the frozen run07 + C baselines from
the recorded CSVs, and the board-matched readout (2b) uses only other-seed players, replays the
recorded fatal game, and its fatal agent cannot clear its own fatal blind. Tests that need models
(git-ignored under runs/) skip when they are absent."""
from __future__ import annotations

import pytest  # noqa: E402

pytest.importorskip("jackdaw.engine.card", reason="needs the retired Python engine (jackdaw 42404f6/ca0c061); "
                    "rebuild recipe: notes/decisions/disk/python_engine/README.md")

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import board_matched as bm  # noqa: E402
import failure_analysis as fa  # noqa: E402
import scripted_shop as ss  # noqa: E402

RUN07 = ROOT / "runs" / "run07_s1" / "final.zip"
needs_run07 = pytest.mark.skipif(not RUN07.exists(), reason="run07_s1 model not present (runs/ is git-ignored)")


@pytest.fixture(autouse=True)
def _ca0c061_records(monkeypatch):
    """These tests use the shop C games and readouts recorded on jackdaw ca0c061 as their input dataset (frozen bands,
    recorded fatal games). Since the move to 42404f6 the scripts default to the installed version's records
    (reevaluate.data_dir), so the dataset is named here; the live replays then also check that the installed jackdaw
    reproduces those ca0c061 games."""
    from reevaluate import data_dir
    monkeypatch.setattr(fa, "RUNS", data_dir("ca0c061") / "shop_baseline")
    monkeypatch.setattr(fa, "OUT", data_dir("ca0c061") / "failure_analysis")


def test_model_sets_keep_run07_and_name_run08_checkpoints():
    assert ss.MODELS == [(f"run07_s{k}", f"runs/run07_s{k}/final.zip") for k in (1, 2, 3)]
    assert ss.model_set("run08")[1] == ("run08_s2", "runs/run08_s2/final.zip")
    assert ss.model_set("run08@3.35M")[2] == ("run08_s3@3.35M", "runs/run08_s3/ckpt/ppo_3350000_steps.zip")
    assert ss.model_set("run08@2M")[0] == ("run08_s1@2M", "runs/run08_s1/ckpt/ppo_2000000_steps.zip")
    assert [ss.seed_of(a) for a in ("run08_s1", "run08_s2@2M", "run07_s3", "run08_s3@3.35M")] == [1, 2, 3, 3]
    with pytest.raises(ValueError):
        ss.model_set("run08@4M")


def _res(agent, blinds):
    return {"agent": agent, "arm": "C", "rows": [{"blinds": b} for b in blinds]}


def test_primary_pairs_same_training_seed_and_reads_the_verdict_as_preregistered():
    base = [5, 6, 7, 8] * 25
    rec = {f"run07_s{k}+shopC": base for k in (1, 2, 3)}
    up = [b + 1 + (i % 2) for i, b in enumerate(base)]               # +1 or +2 on every panel seed
    lines = ss.vs_recorded([_res("run08_s1", up), _res("run08_s2", up), _res("run08_s3", up)], rec, "C", "run07")
    assert lines[0].startswith("run08_s1+shopC - run07_s1+shopC: +1.50")
    assert lines[-1] == "  -> final: IMPROVES (3 seeds)"
    mixed = [b + (1 if i % 2 else -1) for i, b in enumerate(base)]  # mean 0
    lines = ss.vs_recorded([_res("run08_s1", up), _res("run08_s2", mixed), _res("run08_s3", up)], rec, "C", "run07")
    assert lines[-1] == "  -> final: no measured difference (3 seeds)"
    down = [b - 1 for b in base]
    lines = ss.vs_recorded([_res(f"run08_s{k}@2M", down) for k in (1, 2, 3)], rec, "C", "run07")
    assert lines[-1] == "  -> 2M: WORSE (3 seeds)"
    # pairs by training seed: s2 is compared with run07_s2 even when listed first
    rec2 = {**rec, "run07_s2+shopC": [b + 10 for b in base]}
    assert "-10.00" in ss.vs_recorded([_res("run08_s2", base)], rec2, "C", "run07")[0]


def test_bands_reproduce_the_frozen_run07_baselines():
    rows = fa.read_rows(sorted(fa.OUT.glob("run07_s*+shopC.csv")))
    text = "\n".join(fa.bands(rows))
    for line in ("A1-3: 212 | 80% +/- 5% | 86% | 13% | 43% of 786 hands", "A4: 254 | 61% +/- 6% | 67% | 30% | 35% of 958 hands",
                 "A5: 275 | 50% +/- 6% | 54% | 41% | 38% of 1078 hands", "A6+: 152 | 52% +/- 8% | 53% | 39% | 37% of 605 hands",
                 "all: 893 | 61% +/- 3% | 65% | 31% | 38% of 3427 hands", "The Serpent 76% (16/21), The Plant 54% (32/59)"):
        assert line in text, line


def test_board_matched_players_never_include_the_fatal_seed():
    ps = bm.players_for("run07_s2", ["run08", "run07"])
    assert [a for a, _ in ps] == ["run08_s1", "run08_s3", "run07_s1", "run07_s3"]


def test_board_matched_summary_pairs_per_blind():
    def row(fatal, g08, s08, g07, s07, ante=4):
        other = [k for k in (1, 2, 3) if k != ss.seed_of(fatal)]
        r = {"fatal_agent": fatal, "seed": 1, "blinds": 9, "won": 0, "replay_matches": 1, "blind_name": "The Wall",
             "death_ante": ante, "self_greedy": 0}
        for k, g, s in zip(other, g08, s08):
            r[f"g_run08_s{k}"], r[f"s_run08_s{k}"] = g, s
        for k, g, s in zip(other, g07, s07):
            r[f"g_run07_s{k}"], r[f"s_run07_s{k}"] = g, s
        return r
    rows = [row("run07_s1", (1, 1), (8, 8), (0, 0), (0, 0)), row("run07_s1", (1, 0), (4, 4), (0, 0), (0, 0), ante=5)]
    text = "\n".join(bm.summarize(rows))
    assert "self check (the fatal agent greedy clears its own fatal blind; must be 0): 0" in text
    assert "greedy   0.0% -> 75.0%, diff +75.0%" in text           # per blind 1.0 and 0.5
    assert "sampled  0.0% -> 75.0%, diff +75.0%" in text           # per blind 8/8 and 4/8
    assert "A5 (1 fatal blinds)" in text


def test_board_matched_summary_reads_rows_of_several_fatal_agents_from_the_csv(tmp_path):
    """Each fatal agent has its own pair of players, so the CSV's union of player columns leaves the
    fatal seed's own columns empty (the first full forward pass crashed on that). Read back from disk."""
    import csv
    rows = []
    for k in (1, 2, 3):
        r = {"fatal_agent": f"run07_s{k}", "seed": 100000, "blinds": 9, "won": 0, "replay_matches": 1, "blind_name": "The Wall",
             "death_ante": 4, "self_greedy": 0}
        for j in (1, 2, 3):
            if j != k:
                r[f"g_run08_s{j}"], r[f"s_run08_s{j}"], r[f"g_run07_s{j}"], r[f"s_run07_s{j}"] = 1, 4, 0, 0
        rows.append(r)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(tmp_path / "x.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    text = "\n".join(bm.summarize(list(csv.DictReader(open(tmp_path / "x.csv")))))
    assert "greedy   0.0% -> 100.0%, diff +100.0%" in text
    assert "sampled  0.0% -> 50.0%, diff +50.0%" in text
    assert "run08_s1: greedy 100.0% of 2 fatal blinds" in text


@needs_run07
def test_board_matched_replays_the_recorded_game_and_the_fatal_agent_cannot_clear_its_own_blind():
    import csv
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(str(RUN07), device="cpu")
    rec = {int(r["seed"]): r for r in csv.DictReader(rf.open_text(fa.RUNS / "run07_s1+shopC" / "runs.csv"))}
    seed = 100000
    row, prefix = bm.fatal_point(model, ss.ShopController("C"), seed)
    assert (row["blinds"], row["steps"]) == (int(rec[seed]["blinds"]), int(rec[seed]["steps"]))
    assert prefix is not None and bm.clears(model, seed, prefix, deterministic=True) == 0
