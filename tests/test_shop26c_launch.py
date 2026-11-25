"""shop26 Stage C1 launch pieces (prereg shop26/stageC_prereg.md sections 2 and 6): the evaluation rows of the nine C1
copies in reevaluate.py, and the launch-manifest helper in shop26_stage_c.py, whose output the panel's Stage C
admission accepts. Model files are small stand-ins under a temporary root; no game is played."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reevaluate  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
import shop26_stage_c as sc  # noqa: E402

RUNS = ("shop26cp", "shop26co", "shop26cot")
AGENTS = [f"{r}_s{k}+ov2" for r in RUNS for k in (1, 2, 3)]
C1_DEALS = [*range(971000, 972000), *range(973000, 974000)]


# ------------------------------------------------------------------------------------------------ reevaluate rows
@pytest.mark.parametrize("agent", AGENTS)
def test_each_c1_copy_has_a_v2_row_bound_to_its_manifest(agent):
    run, k = agent.split("+")[0].rsplit("_s", 1)
    path, flags = rsp.agent_row(agent)
    assert path == f"runs/jackdaw_0.2.3+scoreapi.597d581/{run}_s{k}/final.zip"
    assert flags == rsp.agent_row(f"shop19fa_s{k}+ov2")[1]                  # shop19 F's evaluation flags
    assert reevaluate.TRAINED_OBS_VERSION[path] == "v2" and rsp.manifest_bound(path)
    assert [r[0] for r in reevaluate.select_rows([agent], None)] == [agent]
    assert agent not in [r[0] for r in reevaluate.select_rows(None, None)]   # obs v2 rows: never a full re-evaluation


def test_the_c1_rows_are_nine_and_distinct():
    rows = [r for r in reevaluate.ROWS if r[0] in AGENTS]
    assert sorted(r[0] for r in rows) == sorted(AGENTS) and len({r[1] for r in rows}) == 9
    assert not rsp.manifest_bound("runs/jackdaw_0.2.3+scoreapi.597d581/shop26c_s1/final.zip")


# ------------------------------------------------------------------------------------------------ the manifest helper
def _models(root: Path, agents: list[str]) -> dict[str, str]:
    out = {}
    for a in agents:
        p = root / rsp.agent_row(a)[0]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f"stand-in model of {a}".encode())
        out[a] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _admit(monkeypatch, root: Path, manifest: Path, sha: str, agents: list[str], arms: list[str]):
    """rust_shop_panel's Stage C admission (bytes, check_manifest, every reserved block per deal) on the file."""
    monkeypatch.setattr(rsp, "ROOT", root)
    for k in rsp.SCORER_OVERRIDES:
        monkeypatch.delenv(k, raising=False)
    args = argparse.Namespace(agents=agents, arms=arms, stage_c_manifest=str(manifest), stage_c_manifest_sha256=sha)
    return rsp.stage_c_admission(args)


def test_the_c1_manifest_is_accepted_by_check_manifest_and_the_admission(tmp_path, monkeypatch, capsys):
    """The nine C1 copies as finished lane copies (test_shop26c_admission.fake_copy: trainer manifest, final.zip
    counters, lane records), since a counted C1 manifest admits only those (Sol code review r1 finding 2)."""
    sys.path.insert(0, str(ROOT / "tests"))
    from test_shop26c_admission import fake_copy
    root = tmp_path / "root"
    for a in AGENTS:
        run, k = a.split("+")[0].rsplit("_s", 1)
        fake_copy(root, run, int(k))
    models = {a: hashlib.sha256((root / rsp.agent_row(a)[0]).read_bytes()).hexdigest() for a in AGENTS}
    out = tmp_path / "c1.json"
    monkeypatch.setattr(sc, "ROOT", root)
    sc.main(["manifest", "--stage", "C1", "--agents", *AGENTS, "--arms", "AO1C",
             "--deals", "971000-971999", "973000-973999", "--out", str(out)])
    sha, printed = capsys.readouterr().out.split()
    assert printed == str(out) and sha == hashlib.sha256(out.read_bytes()).hexdigest()
    doc = json.loads(out.read_text())
    assert list(doc) == list(sc.MANIFEST_KEYS) and doc["tool"] == sc.MANIFEST_TOOL and doc["stage"] == "C1"
    assert doc["cells"] == [[a, "AO1C"] for a in AGENTS] and doc["models"] == models
    assert doc["code"] == sc.code_pins() and all(doc["deals"][a] == C1_DEALS for a in AGENTS)
    assert sc.check_manifest(doc, AGENTS, ["AO1C"], models) == {a: C1_DEALS for a in AGENTS}
    got, lists = _admit(monkeypatch, root, out, sha, AGENTS, ["AO1C"])
    assert got == doc and lists == {a: C1_DEALS for a in AGENTS}


def test_build_manifest_checks_the_tree_it_hashed(tmp_path):
    """Sol code review r2 (non-blocking): build_manifest's `root` reaches check_manifest, so the C1 copies under that
    tree are the ones admitted (the repository's runs/ holds none)."""
    sys.path.insert(0, str(ROOT / "tests"))
    from test_shop26c_admission import fake_copy
    root = tmp_path / "root"
    fake_copy(root, "shop26co", 2)
    doc = sc.build_manifest("C1", [AGENTS[4]], ["AO1C"], {AGENTS[4]: C1_DEALS}, root=root)
    assert doc["models"] == {AGENTS[4]: hashlib.sha256((root / rsp.agent_row(AGENTS[4])[0]).read_bytes()).hexdigest()}


def test_a_per_agent_deal_list(tmp_path, monkeypatch):
    root = tmp_path / "root"
    agents = AGENTS[:2]
    models = _models(root, agents)
    lst = tmp_path / "list.txt"
    lst.write_text(f"# fixture lists\n{agents[1]} 989003\n{agents[0]} 989001\n\n{agents[1]} 989000\n")
    out = tmp_path / "fx.json"
    monkeypatch.setattr(sc, "ROOT", root)
    sc.main(["manifest", "--stage", "fixture", "--agents", *agents, "--arms", "AO1C", "AO1SC", "--deal-list", str(lst),
             "--out", str(out)])
    doc = json.loads(out.read_text())
    assert doc["deals"] == {agents[1]: [989003, 989000], agents[0]: [989001]}
    assert sc.check_manifest(doc, agents, ["AO1C", "AO1SC"], models) == {agents[0]: [989001],
                                                                          agents[1]: [989003, 989000]}


def test_refusals(tmp_path):
    root = tmp_path / "root"
    _models(root, AGENTS[:1])
    a = AGENTS[0]
    bad = [
        (("C1", [a], ["AO1C"], {a: [925500]}), "outside stage C1"),
        (("C1", [a], ["AO1SC"], {a: C1_DEALS}), "do not play in stage C1"),
        (("C1", [a], ["AO1C"], {a: [971000, 971000]}), "a deal twice"),
        (("C1", [a, a], ["AO1C"], {a: [971000]}), "are not the manifest's cells"),
        (("C1", [a], ["AO1C"], {a: [971000], AGENTS[1]: [971000]}), "are not --agents"),
        (("C1", [AGENTS[1]], ["AO1C"], {AGENTS[1]: [971000]}), "model file .* missing"),
        (("C9", [a], ["AO1C"], {a: [971000]}), "is not one of"),
    ]
    for (stage, agents, arms, deals), why in bad:
        with pytest.raises(SystemExit, match=why):
            sc.build_manifest(stage, agents, arms, deals, root=root)
    with pytest.raises(SystemExit, match="runs backwards"):
        sc.parse_deals(["971999-971000"])
    with pytest.raises(SystemExit, match="manifest.json missing"):   # a stand-in model is no C1 copy (finding 2)
        sc.build_manifest("C1", [a], ["AO1C"], {a: C1_DEALS}, root=root)
    doc = sc.build_manifest("fixture", [a], ["AO1C"], {a: [989000]}, root=root)
    out = tmp_path / "m.json"
    out.write_text("an earlier manifest")
    with pytest.raises(SystemExit, match="never replaced"):
        sc.write_manifest(out, doc)
    assert out.read_text() == "an earlier manifest"


def test_the_cli_writes_nothing_on_a_refusal(tmp_path, monkeypatch):
    root = tmp_path / "root"
    _models(root, AGENTS[:1])
    monkeypatch.setattr(sc, "ROOT", root)
    out = tmp_path / "m.json"
    with pytest.raises(SystemExit, match="outside stage C1"):
        sc.main(["manifest", "--stage", "C1", "--agents", AGENTS[0], "--arms", "AO1C", "--deals", "939000",
                 "--out", str(out)])
    assert not out.exists()


def test_the_route_binds_a_stand_in_c1_copy(tmp_path, monkeypatch):
    """rust_shop_panel.identity on each arm's copy folder (the parent's final.zip and its v2 training manifest with a
    joker_layer section as stand-ins): the row's trained obs version agrees with the manifest and the AO1C identity
    builds."""
    src = ROOT / "runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1"
    if not (src / "final.zip").exists() or not (src / "manifest.json").exists():
        pytest.skip("no copy of shop13c_s1 (final.zip and manifest.json) under runs/")
    root = tmp_path / "root"
    for run in RUNS:
        d = root / Path(rsp.agent_row(f"{run}_s1+ov2")[0]).parent
        d.mkdir(parents=True)
        (d / "final.zip").write_bytes((src / "final.zip").read_bytes())
        m = json.loads((src / "manifest.json").read_text())
        (d / "manifest.json").write_text(json.dumps({**m, "joker_layer": {"mode": "ao1"}}))
    monkeypatch.setattr(rsp, "ROOT", root)
    sha = hashlib.sha256((src / "final.zip").read_bytes()).hexdigest()
    for run in RUNS:
        ident = rsp.identity(*rsp.agent_row(f"{run}_s1+ov2"), "AO1C")
        assert ident["model_sha256"] == sha and ident["flags"]["obs_version"] == "v2" and "ao" in ident
