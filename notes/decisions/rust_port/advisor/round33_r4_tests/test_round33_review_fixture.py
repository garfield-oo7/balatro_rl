from pathlib import Path

import pytest

import test_round33_run as suite
import rust_shop_panel as panel

BACKUP = Path.home() / "balatro_backup/from_mac/shop26c/archive/run"


@pytest.fixture
def fixture_model(monkeypatch):
    actual = BACKUP / suite.MODEL.relative_to(suite.ROOT)
    expected = suite.R.MODEL_PINS[suite.P1]
    assert suite.hashlib.sha256(actual.read_bytes()).hexdigest() == expected
    original_sha = suite.R.model_sha

    def sha(agent):
        if agent == suite.P1:
            return suite.hashlib.sha256(actual.read_bytes()).hexdigest()
        return original_sha(agent)

    monkeypatch.setattr(panel, "ROOT", BACKUP)
    monkeypatch.setattr(suite.R, "model_sha", sha)
    fake_driver = suite.fake_driver

    def resolve_subprocess_model(out, *args, **kwargs):
        code = fake_driver(out, *args, **kwargs)
        # This child uses a fake play function. Its admission still hashes the real model.
        override = f"\nR.model_sha = lambda a: __import__('hashlib').sha256(__import__('pathlib').Path({str(actual)!r}).read_bytes()).hexdigest()\n"
        return code.replace("import round33_run as R\n", "import round33_run as R\n" + override)

    monkeypatch.setattr(suite, "fake_driver", resolve_subprocess_model)


def test_fixture_manifest_pins_and_readmits(tmp_path, fixture_model):
    suite.test_fixture_manifest_pins_and_readmits(tmp_path)


def test_manifest_cli_reads_an_agent_deal_list(tmp_path, fixture_model):
    suite.test_manifest_cli_reads_an_agent_deal_list(tmp_path)


def test_fixture_run_resumes_and_finalizes(tmp_path, monkeypatch, fixture_model):
    suite.test_fixture_run_resumes_and_finalizes(tmp_path, monkeypatch)


def test_lost_watchdog_during_the_final_checks_probe(tmp_path, fixture_model):
    suite.test_lost_watchdog_during_the_final_checks_probe(tmp_path)


def test_lost_watchdog_after_done_republishes_probe(tmp_path, fixture_model):
    suite.test_lost_watchdog_after_done_republishes_probe(tmp_path)
