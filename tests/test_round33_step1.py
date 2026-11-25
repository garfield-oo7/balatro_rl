"""Round 33 Step 1 pure functions (scripts/round33_step1.py). Archive-backed tests skip when the C2-O archive is absent."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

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
