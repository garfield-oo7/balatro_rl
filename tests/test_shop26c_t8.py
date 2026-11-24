"""shop26 Stage C T8 (stageC_prereg.md section 3): every existing `ao=True` arm still fires only at Antes 3-8, with
byte-identical firings, game traces and panel identities. The golden file was written at 948b553ba, before the
`ao_antes` arm key existed, by `python tests/test_shop26c_t8.py --write`; the test recomputes the same record at head.

Identities: every arm of the golden. An `s26` arm's identity also pins the code sha256s of the files a Stage B game
runs (`shop26_stage_b.CODE_FILES`), which Stage C edits by design, so that one block is left out of the comparison;
so is `obs.v2_digest`, which hashes `native/crates/balatro_native/src/*.rs` (changed by Stage C's scripted step).
The `engine` block (the installed jackdaw wheel) and `s26.deps` (Python and torch builds) differ between the Linux box and the Mac, so they are left out too.
The identity hashes were rewritten with these blocks left out, computed on a checkout of 948b553ba.
Games: fixture deals 989000-989099 (the Stage C fixture block). Deal 989000 holds an Ante 2 exit with several jokers
that AO1 would reorder (the test fails if a legacy arm fired there)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

GOLDEN = ROOT / "tests" / "fixtures" / "shop26c" / "t8_golden.json"
AGENT = "shop13c_s1+ov2"
GAMES = (("AO", 989000), ("AO", 989007), ("AO", 989008), ("AO26", 989000), ("LH2RR78AOa4", 989000))


def _sha(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()


def identities() -> dict[str, str]:
    import rust_scripted_shop as rss
    from rust_shop_panel import agent_row, identity
    path, flags = agent_row(AGENT)
    out = {}
    for arm in sorted(rss.ARMS):
        try:
            ident = identity(path, flags, arm)
        except (SystemExit, Exception) as e:          # noqa: BLE001 (recorded: the same refusal must recur)
            out[arm] = f"error {type(e).__name__}"
            continue
        if "s26" in ident:
            ident["s26"] = {k: v for k, v in ident["s26"].items() if k not in ("code", "deps")}   # deps: per machine
        if "v2_digest" in (ident.get("obs") or {}):   # hashes native/*.rs, which Stage C's step_one_scripted changes
            ident["obs"] = {k: v for k, v in ident["obs"].items() if k != "v2_digest"}
        ident.pop("engine", None)                     # the jackdaw wheel: per machine (Linux / macOS), pinned elsewhere
        out[arm] = _sha(ident)
    return out


def games() -> list[dict]:
    import rust_scripted_shop as rss
    from evaluate import make_env
    from rust_shop_panel import agent_row
    from sb3_contrib import MaskablePPO
    path, flags = agent_row(AGENT)
    model = MaskablePPO.load(str(ROOT / path), device="cpu")
    out = []
    for arm, deal in GAMES:
        tr = []
        row = rss.play_seed(make_env(**flags), model, rss.ShopController(arm), deal, [], trace=tr)
        out.append({"arm": arm, "deal": deal, "blinds": row["blinds"], "steps": row["steps"],
                    "trace_sha256": _sha(tr), "ao_log": row["ao_log"]})
    return out


def record() -> dict:
    return {"agent": AGENT, "identities": identities(), "games": games()}


def _model_present() -> bool:
    from rust_shop_panel import agent_row
    return (ROOT / agent_row(AGENT)[0]).exists()


@pytest.fixture(scope="module")
def golden():
    if not _model_present():
        pytest.skip("model absent")
    return json.loads(GOLDEN.read_text())


def test_legacy_identities_unchanged(golden):
    now = identities()
    diff = sorted(a for a in golden["identities"] if now.get(a) != golden["identities"][a])
    assert not diff, f"identity changed for {diff}"


def test_legacy_ao_firings_and_games_unchanged(golden):
    now = games()
    assert [g["deal"] for g in now] == [g["deal"] for g in golden["games"]]
    for got, want in zip(now, golden["games"]):
        assert got == want, f"{want['arm']} {want['deal']}: game or AO firings changed"
        assert all(int(f["ante"]) >= 3 for f in got["ao_log"]), "a legacy AO firing outside Antes 3-8"


if __name__ == "__main__" and sys.argv[1:] == ["--write"]:
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(json.dumps(record(), indent=1, sort_keys=True) + "\n")
    print(f"wrote {GOLDEN}")
