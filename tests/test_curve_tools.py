"""CSV replacement and curve report checks. No TensorBoard logs or training required."""
import csv
import errno
import hashlib
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import curve_stats as stats
import export_tb_curves as tb

FIELDS = ["run", "step", "metric", "value"]
HEADER = "run,step,metric,value\r\n"
ROWS = "x,1,fps,10\r\nx,2,fps,20\r\nxy,3,fps,30\r\n"
MANY = ROWS * 5000


@pytest.fixture
def curves(tmp_path, monkeypatch):
    path = tmp_path / "training_curves.csv"
    monkeypatch.setattr(tb, "OUT", path)
    monkeypatch.setattr(tb, "ROOT", tmp_path)
    return path


def sample(run):
    return [dict(run=run, step=9, metric="fps", value=1.25)]


@pytest.mark.parametrize(("source", "runs"), [
    (HEADER + ROWS, ["x", "x", "absent"]),
    (HEADER + ROWS, []),
    (HEADER + ",1,m,2\r\n" + ROWS, [""]),
    (HEADER + "x.*,1,m,2\r\n" + ROWS, ["x.*"]),
    (HEADER + MANY, ["x"]),
    (HEADER + "x,1,m,9\ry\n", ["x"]),
    (HEADER + "x,1,m,9\ry\n", ["y"]),
    (HEADER + MANY + "x,1,m,9\ry\n", ["x"]),
    (HEADER + MANY + "z,1,m\r\n" + ROWS, ["x"]),
    (HEADER + MANY + 'z,1,"one\r\ntwo",4\r\n' + ROWS, ["x"]),
    (HEADER + ROWS.rstrip(), ["x"]),
    (HEADER + ROWS + "z,1,m,é\r\n", ["x"]),
    ((HEADER + ROWS).replace("\r\n", "\n"), ["x"]),
    ("step,metric,run,value\r\n1,m,z,2\r\n2,m,x,1\r\n", ["x"]),
    (HEADER + '"x",1,m,2\r\ny,2,"m,1",4\r\n', ["x"]),
    (HEADER + ROWS, ["x,1"]),
    (HEADER + ROWS + '"x,1",2,m,3\r\n', ["x,1"]),
    (HEADER + ROWS + '"a""b",2,m,3\r\n', ['a"b']),
    (HEADER + ROWS + '"a\nb",2,m,3\r\n', ["a\nb"]),
    (HEADER + ROWS + '"a\rb",2,m,3\r\n', ["a\rb"]),
    ("", ["x"]),
], ids=["duplicates", "no-runs", "empty-name", "regex", "blocks",
        "split-remove", "split-keep", "split-late", "short-row", "late-multiline",
        "unterminated", "non-ascii", "lf", "reordered", "quoted", "prefix", "comma", "quote",
        "newline", "cr", "empty-file"])
def test_replace_matches_dict_csv(curves, monkeypatch, capsys, source, runs):
    curves.write_bytes(source.encode())
    curves.chmod(0o640)
    monkeypatch.setattr(tb, "export", sample)
    kept = [r for r in csv.DictReader(io.StringIO(source, newline="")) if r["run"] not in runs]
    expected = io.StringIO(newline="")
    writer = csv.DictWriter(expected, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(kept + [row for run in runs for row in sample(run)])

    tb.main(runs)

    assert curves.read_bytes() == expected.getvalue().encode()
    assert curves.stat().st_mode & 0o777 == 0o640
    assert capsys.readouterr().out == (
        f"wrote {curves}: {len(kept)} kept rows + {len(runs)} new rows for {', '.join(runs)}\n"
    )


@pytest.mark.parametrize("prefix", ["", MANY], ids=["early", "late"])
@pytest.mark.parametrize(("bad", "error"), [
    (b"z,1,m,2,extra\r\n", ValueError),
    (b"z,1," + b"a" * (csv.field_size_limit() + 1) + b",2\r\n", csv.Error),
    (b"z,1,m,\xff\r\n", UnicodeDecodeError),
], ids=["extra-field", "oversize", "invalid-encoding"])
def test_invalid_row_preserves_file(curves, monkeypatch, prefix, bad, error):
    original = (HEADER + prefix).encode() + bad + ROWS.encode()
    curves.write_bytes(original)
    monkeypatch.setattr(tb, "export", sample)
    with pytest.raises(error):
        tb.main(["x"])
    assert curves.read_bytes() == original
    assert list(curves.parent.iterdir()) == [curves]


def test_missing_input_precedes_missing_log(curves):
    with pytest.raises(FileNotFoundError):
        tb.main(["missing"])


def test_missing_log_skips_csv_scan_and_tensorboard(curves):
    curves.write_bytes(b"\xff")
    # Without site-packages a premature TensorBoard import also fails this check.
    result = subprocess.run(
        [sys.executable, "-S", "-c",
         "from scripts import export_tb_curves as tb; import sys; "
         "tb.OUT = tb.Path(sys.argv[1]); tb.ROOT = tb.OUT.parent; tb.main(['missing'])",
         str(curves)],
        cwd=ROOT, capture_output=True,
    )
    assert result.returncode == 1
    assert result.stderr == b"no TensorBoard log under runs/missing/tb\n"
    assert curves.read_bytes() == b"\xff"
    assert list(curves.parent.iterdir()) == [curves]


def test_disk_full_preserves_original(curves, monkeypatch):
    original = (HEADER + ROWS).encode()
    curves.write_bytes(original)
    monkeypatch.setattr(tb, "export", sample)

    def disk_full(writer, rows):
        writer.writerow(next(iter(rows)))
        raise OSError(errno.ENOSPC, "disk full")

    monkeypatch.setattr(csv.DictWriter, "writerows", disk_full)
    with pytest.raises(OSError) as exc:
        tb.main(["x"])
    assert exc.value.errno == errno.ENOSPC
    assert curves.read_bytes() == original
    assert list(curves.parent.iterdir()) == [curves]


@pytest.mark.parametrize("operation", ["chmod", "replace"])
def test_publish_failure_preserves_file(curves, monkeypatch, operation):
    original = (HEADER + MANY).encode()
    curves.write_bytes(original)
    monkeypatch.setattr(tb, "export", sample)

    def fail(*args):
        raise OSError(operation)

    with monkeypatch.context() as patch:
        patch.setattr(os, operation, fail)
        with pytest.raises(OSError, match=operation):
            tb.main(["x"])
    assert curves.read_bytes() == original
    assert list(curves.parent.iterdir()) == [curves]


def test_export_updates_symlink_target(curves, monkeypatch):
    target = curves.parent / "other" / "curves.csv"
    target.parent.mkdir()
    target.write_bytes((HEADER + ROWS).encode())
    curves.symlink_to(target.relative_to(curves.parent))
    monkeypatch.setattr(tb, "export", sample)

    tb.main(["x"])

    assert curves.is_symlink()
    assert target.read_bytes() == (HEADER + "xy,3,fps,30\r\nx,9,fps,1.25\r\n").encode()


@pytest.mark.parametrize("kind", ["hardlink", "read-only"])
def test_refuses_unsafe_replacement(curves, monkeypatch, kind):
    original = (HEADER + ROWS).encode()
    curves.write_bytes(original)
    if kind == "hardlink":
        alias = curves.with_name("alias.csv")
        alias.hardlink_to(curves)
    else:
        curves.chmod(0o444)
    before = curves.stat()
    files = set(curves.parent.iterdir())
    monkeypatch.setattr(tb, "export", sample)

    with pytest.raises(PermissionError):
        tb.main(["x"])

    assert os.path.samestat(before, curves.stat())
    assert curves.stat().st_mode == before.st_mode
    assert curves.read_bytes() == original
    assert set(curves.parent.iterdir()) == files
    if kind == "hardlink":
        assert alias.samefile(curves)


def test_output_changed_during_export(curves, monkeypatch):
    original = (HEADER + ROWS).encode()
    curves.write_bytes(original)
    saved = curves.with_name("saved.csv")

    def swap_output(run):
        curves.rename(saved)
        curves.symlink_to(saved.name)
        return sample(run)

    monkeypatch.setattr(tb, "export", swap_output)
    with pytest.raises(OSError, match="output changed"):
        tb.main(["x"])
    assert curves.is_symlink()
    assert saved.read_bytes() == original
    assert set(curves.parent.iterdir()) == {curves, saved}


def test_export_refuses_retargeted_symlink(curves, monkeypatch):
    original = (HEADER + ROWS).encode()
    first, second = curves.with_name("first.csv"), curves.with_name("second.csv")
    first.write_bytes(original)
    second.write_bytes(b"different file")
    curves.symlink_to(first.name)

    def retarget(run):
        link = curves.with_name("new-link")
        link.symlink_to(second.name)
        link.replace(curves)
        return sample(run)

    monkeypatch.setattr(tb, "export", retarget)
    with pytest.raises(OSError, match="output changed"):
        tb.main(["x"])
    assert curves.resolve() == second.resolve()
    assert first.read_bytes() == original
    assert second.read_bytes() == b"different file"
    assert set(curves.parent.iterdir()) == {curves, first, second}


def test_real_curve_report():
    result = subprocess.run(
        [sys.executable, "scripts/curve_stats.py", "run03", "run03_s1", "run03_s2", "run03_s3"],
        cwd=ROOT, capture_output=True, check=True,
    )
    assert not result.stderr
    # Exact output of the original script for the historical run02/run03 data.
    assert hashlib.sha256(result.stdout).hexdigest() == (
        "d946e12ec0996fbeb0960310a93315754e75649179f155c18268c558f971ab3e"
    )


@pytest.fixture
def report_data(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    (data / "eval_summary.csv").write_text(
        "agent,mode,mean_blinds\nrun03,greedy,1\nrun03_s1,sampled,2\n"
    )
    return data / "training_curves.csv"


@pytest.mark.parametrize("fields", [FIELDS, ["value", "metric", "run", "step"]])
@pytest.mark.parametrize("with_sibling", [True, False])
def test_curve_report(report_data, fields, with_sibling, capsys):
    rows = [
        ("run03", 100, "mean_blinds_beaten", 9),
        ("run03", 100, "mean_blinds_beaten", 1),
        ("run03", 3000000, "mean_blinds_beaten", 3),
        ("run03", 2000000, "mean_blinds_beaten", 2),
        ("run03", 3000000, "max_ante_reached", 5),
        ("run03", 3000000, "entropy_loss", -1),
        ("run03", 3000000, "explained_variance", 0.5),
        ("run03", 1, "fps", 8),
        ("other", 1, "entropy_loss", 4),
    ]
    if with_sibling:
        rows.append(("run02", 100, "mean_blinds_beaten", 1))
    with report_data.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(dict(zip(FIELDS, row)) for row in rows)

    stats.main(["run03"])

    count = int(with_sibling)
    assert capsys.readouterr().out == (
        f"run03: vs run02 through 1M: {count}/{count} logged points identical ({count} sibling points)\n"
        "  mean_blinds at {'500k': 1.0, '1M': 1.0, '1.5M': 1.0, '2M': 2.0, '2.5M': 2.0, "
        "'3M': 3.0, '4M': 3.0, '5M': 3.0}\n"
        "  after 2M: 2 updates, range 2.00-3.00, first-half mean 2.00, second-half mean 3.00, "
        "overall 2.50 sd 0.71\n"
        "    in [2.5,3.2]: 1/2\n    in [2.0,3.0]: 2/2\n    in [1.5,2.5]: 1/2\n    in [1.0,2.0]: 1/2\n"
        "  max ante in training: 5; first step at ante 5: 3000000\n"
        "  entropy at end -1.00, mean after 2M -1.00; explained_variance at end 0.50, mean after 2M 0.50\n"
    )


@pytest.mark.parametrize(("bad", "error"), [
    ("other,bad,fps,1", ValueError),
    ("run03,1,fps,bad", ValueError),
    ("other,2,fps", TypeError),
])
def test_stats_validates_unrequested_numbers(report_data, bad, error):
    report_data.write_text(HEADER + bad)
    with pytest.raises(error):
        stats.main([])


def test_stats_retains_only_requested_series(report_data):
    report_data.write_text(
        HEADER + "\nrun03,1,entropy_loss,2,extra\nother,2,entropy_loss,3\nrun03,1,fps,42\n"
        "run02,2,mean_blinds_beaten,4\n"
    )
    assert stats.load_curves(["run03"]) == {
        "run03": {"entropy_loss": {1: 2.0}},
        "run02": {"mean_blinds_beaten": {2: 4.0}},
    }


@pytest.mark.parametrize(("source", "error", "message"), [
    ("bad\n1\n", KeyError, "value"),
    ("value,step,metric\nbad,4,m\n", ValueError, "bad"),
    ("value,run\n1,a\n", KeyError, "metric"),
])
def test_bad_header_preserves_first_error(report_data, source, error, message):
    report_data.write_text(source)
    with pytest.raises(error, match=message):
        stats.main([])
