"""logs/shop01c_primary.py --base-suffix (shop08 plan section 4 P) and --label-ungated.

The default (empty) --base-suffix must print byte-identical output to the pre-shop08 code: EXPECTED below was captured
by running the pre-shop08 script (git c65f1ac..8ac6edb, unchanged since shop05) on the synthetic CSVs that `_write`
builds, with `python tests/test_shop01c_primary_suffix.py --capture OLD_SCRIPT`. Synthetic rows only (deals 796701-797000,
a formula, no RNG); no games are played.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "logs" / "shop01c_primary.py"
OFFSET = 796701


def _blinds(seed: int, k: int, add: int) -> int:
    return min(24, (seed * 7 + k * 3) % 23 + (add if seed % 3 == 0 else 0) + (seed % 5 == 0))


def _write(path: Path, agents: dict[str, int], partial: str | None = None, dup: str | None = None) -> None:
    with open(path, "w") as f:
        f.write("agent,mode,seed,blinds\n")
        for agent, add in agents.items():
            k = int(agent.split("_s")[1][0])
            seeds = range(OFFSET, OFFSET + (200 if agent == partial else 300))
            for s in seeds:
                f.write(f"{agent},greedy,{s},{_blinds(s, k, add)}\n")
                f.write(f"{agent},sampled,{s},99\n")            # never read (greedy rows only)
            if agent == dup:
                f.write(f"{agent},greedy,{OFFSET},{_blinds(OFFSET, k, add)}\n")


FULL = {**{f"shop01c_s{k}": 2 for k in (1, 2, 3)}, **{f"shop01b_s{k}": 0 for k in (1, 2, 3)}}
CASES = {
    "full": (FULL, []),
    "missing": ({a: v for a, v in FULL.items() if a != "shop01b_s2"}, []),
    "suffix": ({**{f"shop01c_s{k}@2M": 5 for k in (1, 2, 3)}, **{f"shop01b_s{k}": 0 for k in (1, 2, 3)},
                **{f"shop01c_s{k}": -9 for k in (1, 2, 3)}}, ["--suffix", "@2M"]),
    "none": ({f"shop01b_s{k}": 0 for k in (1, 2, 3)}, []),
}


def _run(script: Path, cwd: Path, extra: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), "--data", "per_seed.csv", "--panel-offset", str(OFFSET), *extra],
                          cwd=cwd, capture_output=True, text=True)


EXPECTED = {
 "full": "shop01c_sK own shop minus shop01b_sK own shop, paired per panel seed (greedy rows, per_seed.csv)\nseed 1: 11.86 vs 11.19; d +0.667 +/- 0.107 (CI +0.560 to +0.774); better 100 / worse 0 / same 200; sd 0.94\n   wins: shop01c_s1 [796749, 796785, 796818, 796887, 796956]; shop01b_s1 []; new [796749, 796785, 796818, 796887, 796956]; lost []\nseed 2: 11.86 vs 11.20; d +0.663 +/- 0.107 (CI +0.557 to +0.770); better 100 / worse 0 / same 200; sd 0.94\n   wins: shop01c_s2 [796719, 796755, 796788, 796857, 796926, 796995]; shop01b_s2 []; new [796719, 796755, 796788, 796857, 796926, 796995]; lost []\nseed 3: 11.87 vs 11.21; d +0.663 +/- 0.107 (CI +0.557 to +0.770); better 100 / worse 0 / same 200; sd 0.94\n   wins: shop01c_s3 [796725, 796758, 796827, 796896, 796965]; shop01b_s3 []; new [796725, 796758, 796827, 796896, 796965]; lost []\ncopies-mean over 3 seeds: +0.664 +/- 0.107 (CI +0.558 to +0.771)\nVERDICT (shop01c vs shop01b): HELPS\n",
 "missing": "shop01c_sK own shop minus shop01b_sK own shop, paired per panel seed (greedy rows, per_seed.csv)\nseed 1: 11.86 vs 11.19; d +0.667 +/- 0.107 (CI +0.560 to +0.774); better 100 / worse 0 / same 200; sd 0.94\n   wins: shop01c_s1 [796749, 796785, 796818, 796887, 796956]; shop01b_s1 []; new [796749, 796785, 796818, 796887, 796956]; lost []\nseed 2: no shop01b_s2 row (stopped or not run); pair left out\nseed 3: 11.87 vs 11.21; d +0.663 +/- 0.107 (CI +0.557 to +0.770); better 100 / worse 0 / same 200; sd 0.94\n   wins: shop01c_s3 [796725, 796758, 796827, 796896, 796965]; shop01b_s3 []; new [796725, 796758, 796827, 796896, 796965]; lost []\ncopies-mean over 2 seeds: +0.665 +/- 0.107 (CI +0.558 to +0.772)\nVERDICT (shop01c vs shop01b): NO MEASURED READING (fewer than three seeds)\n",
 "suffix": "shop01c_sK@2M own shop minus shop01b_sK own shop, paired per panel seed (greedy rows, per_seed.csv)\nseed 1: 12.76 vs 11.19; d +1.570 +/- 0.257 (CI +1.313 to +1.827); better 100 / worse 0 / same 200; sd 2.27\n   wins: shop01c_s1@2M [796716, 796719, 796749, 796752, 796755, 796785, 796788, 796818, 796821, 796854, 796857, 796887, 796890, 796923, 796926, 796956, 796959, 796992, 796995]; shop01b_s1 []; new [796716, 796719, 796749, 796752, 796755, 796785, 796788, 796818, 796821, 796854, 796857, 796887, 796890, 796923, 796926, 796956, 796959, 796992, 796995]; lost []\nseed 2: 12.76 vs 11.20; d +1.560 +/- 0.256 (CI +1.304 to +1.816); better 100 / worse 0 / same 200; sd 2.26\n   wins: shop01c_s2@2M [796719, 796722, 796725, 796755, 796758, 796788, 796791, 796824, 796827, 796857, 796860, 796893, 796896, 796926, 796929, 796962, 796965, 796995, 796998]; shop01b_s2 []; new [796719, 796722, 796725, 796755, 796758, 796788, 796791, 796824, 796827, 796857, 796860, 796893, 796896, 796926, 796929, 796962, 796965, 796995, 796998]; lost []\nseed 3: 12.78 vs 11.21; d +1.573 +/- 0.258 (CI +1.316 to +1.831); better 100 / worse 0 / same 200; sd 2.28\n   wins: shop01c_s3@2M [796725, 796728, 796758, 796761, 796794, 796797, 796827, 796830, 796863, 796866, 796896, 796899, 796932, 796935, 796965, 796968]; shop01b_s3 []; new [796725, 796728, 796758, 796761, 796794, 796797, 796827, 796830, 796863, 796866, 796896, 796899, 796932, 796935, 796965, 796968]; lost []\ncopies-mean over 3 seeds: +1.568 +/- 0.253 (CI +1.315 to +1.821)\nVERDICT (shop01c vs shop01b): HELPS\n",
 "none": "shop01c_sK own shop minus shop01b_sK own shop, paired per panel seed (greedy rows, per_seed.csv)\nseed 1: no shop01c_s1 row (stopped or not run); pair left out\nseed 2: no shop01c_s2 row (stopped or not run); pair left out\nseed 3: no shop01c_s3 row (stopped or not run); pair left out\nVERDICT (shop01c vs shop01b): NO MEASURED READING (no rows)\n"
}


def test_default_output_byte_identical(tmp_path):
    for name, (agents, extra) in CASES.items():
        d = tmp_path / name
        d.mkdir()
        _write(d / "per_seed.csv", agents)
        out = _run(SCRIPT, d, extra)
        assert out.returncode == 0, out.stderr
        assert out.stdout == EXPECTED[name], name
        out2 = _run(SCRIPT, d, [*extra, "--base-suffix", "", "--out", "o/primary.txt"])
        assert out2.stdout == EXPECTED[name] and (d / "o" / "primary.txt").read_text() == EXPECTED[name], name


def test_base_suffix_pairs_both_suffixes(tmp_path):
    agents = {**{f"shop08r_s{k}+shopAO": 3 for k in (1, 2, 3)}, **{f"shop08c_s{k}+shopAO": 1 for k in (1, 2, 3)},
              **{f"shop08c_s{k}": -20 for k in (1, 2, 3)}, **{f"shop08r_s{k}": 20 for k in (1, 2, 3)}}
    _write(tmp_path / "per_seed.csv", agents)
    out = _run(SCRIPT, tmp_path, ["--arm", "shop08r", "--suffix", "+shopAO", "--base", "shop08c", "--base-suffix", "+shopAO"])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0].startswith("shop08r_sK+shopAO own shop minus shop08c_sK+shopAO own shop")
    # the +shopAO rows, not the plain ones: per deal (s*7 + 3k + 3) % 25 - (s*7 + 3k + 1) % 25
    import numpy as np
    d = np.mean([[_blinds(s, k, 3) - _blinds(s, k, 1) for s in range(OFFSET, OFFSET + 300)] for k in (1, 2, 3)], 0)
    assert f"copies-mean over 3 seeds: {d.mean():+.3f}" in out.stdout
    for k in (1, 2, 3):
        assert f"wins: shop08r_s{k}+shopAO" in out.stdout and f"shop08c_s{k}+shopAO" in out.stdout
    assert "UNGATED" not in out.stdout                                   # only with --label-ungated


def test_base_suffix_missing_pair_named(tmp_path):
    agents = {**{f"shop08r_s{k}+shopAO": 3 for k in (1, 2, 3)}, **{f"shop08c_s{k}+shopAO": 1 for k in (1, 3)}}
    _write(tmp_path / "per_seed.csv", agents)
    out = _run(SCRIPT, tmp_path, ["--arm", "shop08r", "--suffix", "+shopAO", "--base", "shop08c", "--base-suffix", "+shopAO"])
    assert out.returncode == 0, out.stderr
    assert "seed 2: no shop08c_s2+shopAO row (stopped or not run); pair left out" in out.stdout
    assert "copies-mean over 2 seeds" in out.stdout and "(fewer than three seeds)" in out.stdout


def test_base_suffix_coverage_and_duplicates_refused(tmp_path):
    agents = {**{f"shop08r_s{k}+shopAO": 3 for k in (1, 2, 3)}, **{f"shop08c_s{k}+shopAO": 1 for k in (1, 2, 3)}}
    args = ["--arm", "shop08r", "--suffix", "+shopAO", "--base", "shop08c", "--base-suffix", "+shopAO"]
    _write(tmp_path / "per_seed.csv", agents, partial="shop08c_s2+shopAO")
    out = _run(SCRIPT, tmp_path, args)
    assert out.returncode != 0 and "300 panel seeds" in out.stderr
    _write(tmp_path / "per_seed.csv", agents, dup="shop08c_s3+shopAO")
    out = _run(SCRIPT, tmp_path, args)
    assert out.returncode != 0 and "duplicate deal rows" in out.stderr


def test_label_ungated(tmp_path):
    agents = {**{f"shop08r_s{k}+shopAO": 3 for k in (1, 2, 3)}, **{f"shop08c_s{k}+shopAO": 1 for k in (1, 2, 3)}}
    _write(tmp_path / "per_seed.csv", agents)
    args = ["--arm", "shop08r", "--suffix", "+shopAO", "--base", "shop08c", "--base-suffix", "+shopAO"]
    plain = _run(SCRIPT, tmp_path, args).stdout.splitlines()
    out = _run(SCRIPT, tmp_path, [*args, "--label-ungated"])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0].startswith("UNGATED STATISTIC") and "shop08_check.py verdict" in lines[0]
    assert lines[1:-1] == plain[:-1]
    assert lines[-1] == plain[-1].replace("VERDICT (", "UNGATED READING, not a verdict (")


if __name__ == "__main__":                       # capture mode: print EXPECTED for a given (old) script
    import json
    import tempfile
    assert sys.argv[1] == "--capture"
    got = {}
    for name, (agents, extra) in CASES.items():
        with tempfile.TemporaryDirectory() as tmp:
            _write(Path(tmp) / "per_seed.csv", agents)
            out = _run(Path(sys.argv[2]).resolve(), Path(tmp), extra)
            assert out.returncode == 0, out.stderr
            got[name] = out.stdout
    print(json.dumps(got, indent=1))
