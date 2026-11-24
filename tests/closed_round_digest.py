"""The one approved obs v2 digest transition, for the tests of closed rounds (Round 29, Round 30) that pin the digest.

`public_view.digest()` hashes `native/crates/balatro_native/src/*.rs`. shop26 Stage C's native scripted step (commit
7db4fe359: `native.rs`, `obscompat.rs`, `py_vec.rs`) moves it from the closed rounds' frozen value to Stage C's. Council
check: `notes/decisions/rust_port/advisor/shop26_stageC_digest_tests_sol.md` (Sol: keep every test running, pin each
side exactly; a path allowlist alone would let a later edit of the same files through). Any other digest fails.
"""
from __future__ import annotations

import copy
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN_V2 = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"   # Round 29 e6de6fa0b, Round 30 f6b0baa46
STAGEC_V2 = "c700a58e56d1d9420650a4a437edf54a75a7f05ab9ba25c00f47b800b051a342"   # shop26 Stage C 7db4fe359
STAGEC_NATIVE_COMMIT = "7db4fe359"


def _same_tree(commit: str, path: str) -> bool:
    out = subprocess.run(["git", "diff", "--quiet", commit, "--", path], cwd=ROOT)
    return out.returncode == 0


def native_is_stage_c() -> bool:
    """The working tree's native/ equals Stage C's native commit exactly."""
    return _same_tree(STAGEC_NATIVE_COMMIT, "native/")


def approved_v2() -> str:
    """The live digest, which must be the frozen value, or Stage C's with native/ equal to Stage C's native commit."""
    import public_view as pv
    d = pv.digest()
    assert d == FROZEN_V2 or (d == STAGEC_V2 and native_is_stage_c()), \
        f"obs v2 digest {d[:16]} is neither the closed rounds' {FROZEN_V2[:8]} nor Stage C's {STAGEC_V2[:8]} at {STAGEC_NATIVE_COMMIT}"
    return d


def with_live_v2(recorded: dict) -> dict:
    """A recorded (archived) identity with its v2 digest checked to be the frozen value, then replaced by the approved
    live digest; every other field is kept for the full comparison."""
    assert (recorded.get("obs") or {}).get("v2_digest") == FROZEN_V2, "the archived identity's v2 digest is not the frozen one"
    out = copy.deepcopy(recorded)
    out["obs"]["v2_digest"] = approved_v2()
    return out
