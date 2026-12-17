"""The one approved obs v2 digest transition, for the tests of closed rounds (Round 29, Round 30) that pin the digest.

`public_view.digest()` hashes `native/crates/balatro_native/src/*.rs`. shop26 Stage C's native scripted step (commit
7db4fe359: `native.rs`, `obscompat.rs`, `py_vec.rs`) moves it from the closed rounds' frozen value to Stage C's. Council
check: `notes/decisions/rust_port/advisor/shop26_stageC_digest_tests_sol.md` (Sol: keep every test running, pin each
side exactly; a path allowlist alone would let a later edit of the same files through). Any other digest fails.

The v3 build's S0 scaffold (`notes/decisions/v3/build_plan.md`, commit aefb1478a; re-pinned by S2 to 3f39d55b1) is the second approved transition, pinned
the same way: `native/` and the v2 sources equal that commit exactly and the digest is S0's. Its v1/v2 outputs are
byte-identical to the base's (`notes/decisions/v3/s0/golden_v12.py`). Each later v3 builder that edits these files
replaces this pin deliberately.
Re-pinned at v3 S3 (reward modes, visit cap; daf1c963b): golden_v12 still identical to c9893ee78's output.
Re-pinned at v3 fix round 1 (52c4ceba7; integration's pin was c6b88260... at 1e5ce67c5): golden_v12 identical to c9893ee78's output.

The jackdaw 1.3.0 upgrade (`notes/decisions/upstream/jackdaw_130/plan.md`, unit 6.5) is the third approved transition,
added beside S0's, not over it: native/ and the v2 sources equal a1b41970 (unit 6.1, the last commit that changed
either) exactly, and the digest is ba50e1b7. What moved it: the crate on jackdaw v1.3.0 (8a26e59a) with its two
one-line fixes (unit 2), `_view` -> `view` in `public_view.py`, `rust_score.py` and the other v2 sources (unit 3), and
the evaluation-only `replay_play_orders` and `_jo_board` (`&self`, unit 6.1). G2 on 1.3.0: obs v2 and v3 records 0 of
1,173 differ from 0.2.3; only the v1 encoder differs (`notes/decisions/upstream/jackdaw_130/repin.md`). Reviewed with no
blockers at checkpoints 1 and 2 (`notes/decisions/advisor/upgrade130_cp{1,2}_*.md`). Record: repin.md, "Digest (6.5)".
"""
from __future__ import annotations

import copy
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN_V2 = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"   # Round 29 e6de6fa0b, Round 30 f6b0baa46
STAGEC_V2 = "c700a58e56d1d9420650a4a437edf54a75a7f05ab9ba25c00f47b800b051a342"   # shop26 Stage C 7db4fe359
STAGEC_NATIVE_COMMIT = "7db4fe359"
# Re-pinned by v3 S1 (2ffcfbd8a: RerollBoss/BuyAndUse, 2,304 actions, reference-stored shop keys); S0's pin was ee20fc63... at
# aefb1478a.
V3S0_V2 = "4b7b1e0c5e176701e51f2b875d03a083e77e634f21968e761bffa7554d6473ad"     # v3 build fix round 1 52c4ceba7 (B1: v3[184])
V3S0_COMMIT = "52c4ceba7"
J130_V2 = "ba50e1b769a765ba650aa894289d0a41ed4853210969e2133f03d46a11f625cd"     # jackdaw 1.3.0, unit 6.5
J130_COMMIT = "a1b41970"                                                              # unit 6.1: native/ and v2 sources


def _same_tree(commit: str, path: str) -> bool:
    out = subprocess.run(["git", "diff", "--quiet", commit, "--", path], cwd=ROOT)
    return out.returncode == 0


def native_is_stage_c() -> bool:
    """The working tree's native/ equals Stage C's native commit exactly."""
    return _same_tree(STAGEC_NATIVE_COMMIT, "native/")


def v2_sources_are_v3_s0() -> bool:
    """The working tree's native/ and v2 sources (`public_view.V2_SOURCES`) equal the v3 S0 commit exactly."""
    import public_view as pv
    return _same_tree(V3S0_COMMIT, "native/") and all(_same_tree(V3S0_COMMIT, f"scripts/{f}") for f in pv.V2_SOURCES)


def v2_sources_are_j130() -> bool:
    """The working tree's native/ and v2 sources (`public_view.V2_SOURCES`) equal the jackdaw 1.3.0 commit exactly."""
    import public_view as pv
    return _same_tree(J130_COMMIT, "native/") and all(_same_tree(J130_COMMIT, f"scripts/{f}") for f in pv.V2_SOURCES)


def v3_transition() -> bool:
    """native/ and the v2 sources are, exactly, those of an approved v3-era transition (S0, or jackdaw 1.3.0)."""
    return v2_sources_are_v3_s0() or v2_sources_are_j130()


def approved_v2() -> str:
    """The live digest, which must be the frozen value, Stage C's with native/ equal to Stage C's native commit, the
    v3 S0 scaffold's with native/ and the v2 sources equal to its commit, or jackdaw 1.3.0's with both equal to its
    commit."""
    import public_view as pv
    d = pv.digest()
    assert d == FROZEN_V2 or (d == STAGEC_V2 and native_is_stage_c()) or (d == V3S0_V2 and v2_sources_are_v3_s0()) \
        or (d == J130_V2 and v2_sources_are_j130()), \
        (f"obs v2 digest {d[:16]} is neither the closed rounds' {FROZEN_V2[:8]}, Stage C's {STAGEC_V2[:8]} at "
         f"{STAGEC_NATIVE_COMMIT}, v3 S0's {V3S0_V2[:8]} at {V3S0_COMMIT} nor jackdaw 1.3.0's {J130_V2[:8]} at "
         f"{J130_COMMIT}")
    return d


def with_live_v2(recorded: dict) -> dict:
    """A recorded (archived) identity with its v2 digest checked to be the frozen value, then replaced by the approved
    live digest; every other field is kept for the full comparison."""
    assert (recorded.get("obs") or {}).get("v2_digest") == FROZEN_V2, "the archived identity's v2 digest is not the frozen one"
    out = copy.deepcopy(recorded)
    out["obs"]["v2_digest"] = approved_v2()
    return out
