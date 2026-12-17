"""Stage 1 step 5: evaluate.py, sim_smoke.py and the versioned run folders on jackdaw 0.2.3 (py-rust023).

* `evaluate.run_panel` with a random policy on game seeds 710001-710005, on both engines: this branch (0.2.3,
  `CompatGymEnv` under `RunWrapper`) and the frozen checkout `pre-rust-port` (42404f6) in `py-42404f6`, called the same
  way (one seed per call, a fresh `default_rng(seed)` policy per seed, so a divergence cannot spread to the next
  seed). Per seed: blinds beaten, ante, win, episode length, dead ends, and the chosen action indices (equal tables
  and masks make equal indices the same actions).
* `sim_smoke.py` prints two labelled lines: the compat env (`make_base_env`) and the Rust fast path (upstream
  defaults).
* `run_dir(name)` -> `runs/jackdaw_<version>/<name>/`, refusing an existing folder; `train_ppo_baseline.py` uses it.
* The version label comes from the package metadata, not from `reevaluate.jackdaw_commit()` (which raises on the
  wheel: control)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402

ROOT = S.ROOT
FROZEN = Path(os.environ.get("JRU_FROZEN", os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port")))
PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))
SEEDS = list(range(710001, 710006))
OUT = os.environ.get("JRU_OUT", "/tmp/jru/stage1_build")

PANEL_CODE = """
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
import evaluate
out = []
for s in json.loads(sys.argv[2]):
    rng = np.random.default_rng(s)
    acts = []
    def policy(obs, mask):
        a = int(rng.choice(np.flatnonzero(mask)))
        acts.append(a)
        return a
    r = evaluate.run_panel(policy, 1, s, "random")
    out.append({"seed": s, "blinds": r["blinds"][0], "ante": r["max_ante"], "win": r["win_rate"],
                "length": r["mean_len"], "dead_ends": r["dead_ends"], "actions": acts})
print("JSON" + json.dumps(out))
"""


def _panel(python: str, scripts: Path) -> list[dict]:
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    res = subprocess.run([python, "-I", "-c", PANEL_CODE, str(scripts), json.dumps(SEEDS)], capture_output=True,
                         text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr[-3000:]
    line = next(ln for ln in res.stdout.splitlines() if ln.startswith("JSON"))
    return json.loads(line[4:])


def test_seeds_are_off_the_panel():
    assert not any(s in S.PANEL or s in S.PILOT for s in SEEDS)


def test_run_panel_random_policy_equal_on_both_engines():
    if not (FROZEN / "scripts" / "evaluate.py").exists() or not os.path.exists(PY42):
        pytest.skip("the frozen 42404f6 checkout or its venv is missing")
    rs = _panel(sys.executable, ROOT / "scripts")
    py = _panel(PY42, FROZEN / "scripts")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "run_panel_both.json"), "w") as f:
        json.dump({"rust": rs, "py42404f6": py}, f)
    rows = []
    for a, b in zip(rs, py):
        first = next((i for i, (x, y) in enumerate(zip(a["actions"], b["actions"])) if x != y),
                     None if len(a["actions"]) == len(b["actions"]) else min(len(a["actions"]), len(b["actions"])))
        rows.append((a["seed"], {k: (a[k], b[k]) for k in ("blinds", "ante", "win", "length", "dead_ends")}, first))
    for seed, vals, first in rows:
        assert first is None, (seed, vals, f"first differing step {first}")
        assert all(x == y for x, y in vals.values()), (seed, vals)
    assert sum(len(a["actions"]) for a in rs) >= 25          # the runs did play (42 steps: random play loses early)


# ---------------------------------------------------------------- sim_smoke.py
def test_sim_smoke_prints_two_labelled_lines():
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    res = subprocess.run([sys.executable, str(ROOT / "scripts" / "sim_smoke.py"), "0.5"], capture_output=True,
                         text=True, env=env, timeout=300)
    assert res.returncode == 0, res.stderr[-3000:]
    out = res.stdout
    assert "jackdaw 1.3.0 (ACTION_VERSION 3)" in out
    compat = [ln for ln in out.splitlines() if ln.startswith("compat env")]
    fast = [ln for ln in out.splitlines() if ln.startswith("fast path")]
    assert len(compat) == 1 and len(fast) == 1, out
    assert "max_free_moves=None" in compat[0] and "on_refusal=raise" in compat[0] and "steps/s" in compat[0]
    assert "max_free_moves=10" in fast[0] and "on_refusal=truncate" in fast[0] and "steps/s" in fast[0]


def test_sim_smoke_measure_survives_an_empty_table():
    """A bare CompatGymEnv can reach an empty table (balatro_wrappers note 4); the smoke loop ends that episode
    instead of raising on rng.choice([])."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import sim_smoke
    env = bw.make_base_env()
    env.reset(seed=710501)
    env._action_table = []  # noqa: SLF001
    r = sim_smoke.measure(env, 0.2, np.random.default_rng(0), reset_first=False)
    assert r["dead_ends"] >= 1 and r["steps"] > 0


# ---------------------------------------------------------------- versioned run folders, version label
# the official 1.3.0 wheel (upgrade 17 Dec 2026, notes/decisions/upstream/jackdaw_130/repin.md); it carries the score
# API upstream, so there is no "+scoreapi" build any more
WHEEL_VERSION = re.compile(r"1\.3\.0")


def test_version_label_from_metadata_and_the_commit_reader_names_the_wheel_version():
    v = bw.jackdaw_version()
    assert WHEEL_VERSION.fullmatch(v), v
    assert bw.engine_label() == f"jackdaw {v} (ACTION_VERSION 3)"
    sys.path.insert(0, str(ROOT / "scripts"))
    import reevaluate
    # the wheel's direct_url.json has no vcs_info: the reader gives the package version (first Rust campaign, 9a990be;
    # it raised KeyError before, which crashed every training launch)
    assert reevaluate.jackdaw_commit() == v
    assert reevaluate.data_dir().name == f"jackdaw_{v}"


def test_run_dir_versioned_and_refuses_to_overwrite(tmp_path):
    d = bw.run_dir("s1_probe", root=tmp_path)
    assert d == tmp_path / f"jackdaw_{bw.jackdaw_version()}" / "s1_probe" and d.is_dir()
    with pytest.raises(FileExistsError):
        bw.run_dir("s1_probe", root=tmp_path)
    for bad in ("", ".", "..", "a/b", "../x"):
        with pytest.raises(ValueError):
            bw.run_dir(bad, root=tmp_path)
    assert bw.run_dir("s1_probe2", root=tmp_path).parent == d.parent


def test_run_dir_resume_reuses_only_an_existing_folder(tmp_path):
    """Opus objection 4: `--resume` continues into the same run folder (train_ppo_baseline.py:216, campaign protocol
    crash recovery), so resume=True takes an existing folder and refuses a missing one; resume=False still refuses an
    existing one."""
    with pytest.raises(FileNotFoundError):
        bw.run_dir("s1_resume", root=tmp_path, resume=True)              # nothing to resume into
    d = bw.run_dir("s1_resume", root=tmp_path)
    (d / "keep.txt").write_text("x")
    assert bw.run_dir("s1_resume", root=tmp_path, resume=True) == d and (d / "keep.txt").read_text() == "x"
    with pytest.raises(FileExistsError):
        bw.run_dir("s1_resume", root=tmp_path, resume=False)
    with pytest.raises(ValueError):
        bw.run_dir("../x", root=tmp_path, resume=True)


def test_train_ppo_baseline_uses_run_dir():
    src = (ROOT / "scripts" / "train_ppo_baseline.py").read_text()
    # through output_dir since --init-from (first Rust campaign): run_dir(..., resume=bool(args.resume))
    assert "return run_dir(args.run_name, root if root is not None else RUNS_ROOT, resume=bool(args.resume))" in src
    assert "out = output_dir(args)" in src
    assert 'Path("runs") / args.run_name' not in src
