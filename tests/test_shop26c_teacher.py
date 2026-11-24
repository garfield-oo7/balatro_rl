"""shop26 Stage C W2 (notes/decisions/rust_port/shop26/stageC/build/design.md; stageC_prereg.md 4, 5.1, 6; plan 9):
the bank derivation and its pins, the label loader, the OT teacher's loss, batch rule and off switch, and the probe.
Fixtures: three Kk side files of lineage s1 under tests/fixtures/shop26c/out (probe 925554 sale_full, probe 925551
direct, fit 922025 sale_full) and the Kk cells' env flags. Tests on the real out root or the s1 parent skip when absent."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop26_bank as bank  # noqa: E402

FIX = ROOT / "tests/fixtures/shop26c"
OUT = FIX / "out"
FLAGS = json.loads((FIX / "flags.json").read_text())
REAL_OUT = bank.DEFAULT_OUT_ROOT
PARENT = ROOT / "runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip"


def _row(split: str, deal: int) -> dict:
    return next(r for r in bank.manifests()[split] if r["deal"] == deal and r["lineage"] == "s1")


# ------------------------------------------------------------------------------------------------ bank
def test_derivation_reproduces_the_pinned_manifests_byte_for_byte():
    m = bank.manifests()
    for split, name in (("fit", "bank_fit_manifest.json"), ("probe", "bank_probe_manifest.json")):
        frozen = (bank.LISTING.parent / name).read_bytes()
        assert bank.derive(json.loads(bank.LISTING.read_bytes()))[split] == frozen
        assert bank.sha256(frozen) == bank.MANIFEST_SHA256[split] == m["sha256"][split]
    assert (len(m["fit"]), len(m["probe"])) == (478, 153)
    assert bank.blueprint_counts(m["fit"], m["probe"]) == bank.FROZEN


def test_bank_refuses_a_tampered_listing(tmp_path, monkeypatch):
    listing = json.loads(bank.LISTING.read_bytes())
    flip = next(x for x in listing if x["split"] == "fit" and x["copier"] == bank.BLUEPRINT and not x["live"]
                and x["pair_valid"] and x["recorded_in"] and x["ao1_same"])
    flip["live"] = flip["same_target"] = True                     # one more firing would enter the fit manifest
    bad = tmp_path / "listing.json"
    bad.write_text(json.dumps(listing, indent=0))
    with pytest.raises(SystemExit, match="listing"):
        bank.manifests(bad)
    monkeypatch.setattr(bank, "LISTING_SHA256", bank.sha256(bad.read_bytes()))   # past the listing pin: the derived pin
    with pytest.raises(SystemExit, match="derived fit manifest"):
        bank.manifests(bad)


def test_bank_refuses_a_missed_floor(monkeypatch):
    monkeypatch.setattr(bank, "FLOORS", (40, 20, 22))             # s1 has 21 full-board probe paths
    with pytest.raises(SystemExit, match="s1 misses a floor"):
        bank.manifests()


def test_loader_checks_and_shapes_on_fixtures():
    sale, buy = bank.firing_labels(_row("probe", 925554), OUT, "probe", keep_state=True)
    assert (sale["kind"], buy["kind"], sale["dtype"], buy["dtype"]) == ("sale", "buy", "sale", "buy")
    assert sale["mask"].shape == (bank.MASK_LEN,) and sale["mask"][sale["row"]] and buy["mask"][buy["row"]]
    assert sale["obs"]["joker"].shape == (5, 15) and sale["obs"]["shop_actions"].shape == (32, 62)
    (direct,) = bank.firing_labels(_row("probe", 925551), OUT, "probe")
    assert direct["dtype"] == "direct" and direct["kind"] == "buy"
    fit = bank.firing_labels(_row("fit", 922025), OUT, "fit")
    assert [x["kind"] for x in fit] == ["sale", "buy"] and all(x["copier"] == bank.BLUEPRINT for x in fit)
    with pytest.raises(SystemExit, match="outside the fit block"):  # a probe deal never loads as a fitting label
        bank.firing_labels(_row("probe", 925554), OUT, "fit")
    with pytest.raises(SystemExit, match="does not match type"):
        bank.firing_labels({**_row("probe", 925554), "type": "direct"}, OUT, "probe")


def test_loader_refuses_a_changed_observation(tmp_path):
    import gzip
    row = _row("probe", 925554)
    x = json.loads(gzip.open(OUT / row["file"], "rt").read())
    x["labels"][1]["obs"]["joker"]["data"][0][0] += 0.5
    p = tmp_path / row["file"]
    p.parent.mkdir(parents=True)
    p.write_bytes(gzip.compress(json.dumps(x).encode()))
    with pytest.raises(SystemExit, match="observation sha256"):
        bank.firing_labels(row, tmp_path, "probe")


@pytest.mark.skipif(not REAL_OUT.exists(), reason="the Kk out root is not on this machine")
def test_real_bank_label_counts():
    want = {"s1": (276, 77, 62), "s2": (344, 95, 83), "s3": (278, 94, 86)}
    for lin, (n, bp_buy, bp_sale) in want.items():
        labels = bank.load(REAL_OUT, lin)["labels"]
        s = bank.summary(labels)
        assert (s["labels"], s["blueprint_buy"], s["blueprint_sale"]) == (n, bp_buy, bp_sale), lin
        assert all(bank.DEALS["fit"][0] <= x["deal"] <= bank.DEALS["fit"][1] for x in labels)
