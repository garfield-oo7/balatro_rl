"""data/ per-game CSVs stored gzipped (notes/decisions/data_csv_gz/). No training, no games."""
import csv
import gzip
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import raw_files as rf  # noqa: E402

ROWS = [{"seed": 100000, "board": "j_joker|j_egg", "note": 'a "quoted", comma'}, {"seed": 100001, "board": "", "note": "x"}]


def _old_write_csv(path: Path, rows: list[dict], columns: tuple = ()) -> None:
    """rust_shop_panel._write_csv as it was before the change (the pin)."""
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys([*columns, *(k for r in rows for k in r)])) or ["seed"])
        w.writeheader()
        w.writerows(rows)


@pytest.mark.parametrize("rows,cols", [(ROWS, ()), (ROWS, ("seed", "extra")), ([], ()), ([], ("seed", "ante"))])
def test_write_csv_gz_content_equals_old_plain_bytes(tmp_path, rows, cols):
    _old_write_csv(tmp_path / "old.csv", rows, cols)
    rf.write_csv_gz(tmp_path / "new.csv.gz", rows, cols)
    assert gzip.decompress((tmp_path / "new.csv.gz").read_bytes()) == (tmp_path / "old.csv").read_bytes()


def test_write_csv_gz_is_deterministic_and_leaves_no_temp(tmp_path):
    rf.write_csv_gz(tmp_path / "a.csv.gz", ROWS)
    rf.write_csv_gz(tmp_path / "b.csv.gz", ROWS)
    assert (tmp_path / "a.csv.gz").read_bytes() == (tmp_path / "b.csv.gz").read_bytes()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.csv.gz", "b.csv.gz"]


def test_write_csv_gz_replaces_a_stale_plain_twin(tmp_path):
    (tmp_path / "events.csv").write_text("seed\n1\n")
    rf.write_csv_gz(tmp_path / "events.csv.gz", ROWS)
    assert not (tmp_path / "events.csv").exists()
    assert [r["seed"] for r in csv.DictReader(rf.open_text(tmp_path / "events.csv"))] == ["100000", "100001"]


def test_write_csv_gz_needs_a_gz_name(tmp_path):
    with pytest.raises(ValueError):
        rf.write_csv_gz(tmp_path / "events.csv", ROWS)


@pytest.mark.parametrize("gz", [False, True])
def test_open_text_reads_either_form_like_open(tmp_path, gz):
    _old_write_csv(tmp_path / "ref.csv", ROWS)
    if gz:
        rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    else:
        _old_write_csv(tmp_path / "x.csv", ROWS)
    with open(tmp_path / "ref.csv") as f:
        want_text = f.read()
    for name in ("x.csv", "x.csv.gz") if gz else ("x.csv",):
        with rf.open_text(tmp_path / name) as f:
            assert f.read() == want_text                    # same newline translation as open()
        assert list(csv.DictReader(rf.open_text(tmp_path / name))) == list(csv.DictReader(open(tmp_path / "ref.csv")))
        assert rf.read_bytes(tmp_path / name) == (tmp_path / "ref.csv").read_bytes()
        assert rf.content_sha256(tmp_path / name) == hashlib.sha256((tmp_path / "ref.csv").read_bytes()).hexdigest()


def test_open_text_refuses_a_plain_and_gz_pair(tmp_path):
    _old_write_csv(tmp_path / "x.csv", ROWS)
    rf.write_csv_gz(tmp_path / "y.csv.gz", ROWS)
    (tmp_path / "y.csv.gz").rename(tmp_path / "x.csv.gz")
    for fn in (rf.open_text, rf.read_bytes, rf.content_sha256):
        with pytest.raises(FileExistsError):
            fn(tmp_path / "x.csv")


def test_open_text_missing_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        rf.open_text(tmp_path / "nope.csv")


def test_csv_files_lists_logical_names_of_either_form(tmp_path):
    (tmp_path / "a.csv").write_text("seed\n")
    rf.write_csv_gz(tmp_path / "b.csv.gz", [])
    (tmp_path / "c.json").write_text("{}")
    assert [p.name for p in rf.csv_files(tmp_path)] == ["a.csv", "b.csv"]


def test_write_csv_gz_refuses_an_existing_pair_without_touching_it(tmp_path):
    (tmp_path / "x.csv").write_text("seed\n1\n")
    (tmp_path / "x.csv.gz").write_bytes(gzip.compress(b"seed\n2\n", mtime=0))
    with pytest.raises(FileExistsError):
        rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    assert (tmp_path / "x.csv").read_text() == "seed\n1\n"
    assert gzip.decompress((tmp_path / "x.csv.gz").read_bytes()) == b"seed\n2\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x.csv", "x.csv.gz"]


def test_failed_replace_never_exposes_the_stale_file(tmp_path, monkeypatch):
    (tmp_path / "x.csv").write_text("seed\nold\n")
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(rf.os, "replace", boom)
    with pytest.raises(OSError):
        rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    with pytest.raises(FileNotFoundError):                 # loud: no stale rows
        rf.open_text(tmp_path / "x.csv")


def test_gz_overwrite_replaces_in_place(tmp_path):
    rf.write_csv_gz(tmp_path / "x.csv.gz", [{"seed": 1}])
    rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    assert [r["seed"] for r in csv.DictReader(rf.open_text(tmp_path / "x.csv"))] == ["100000", "100001"]


def test_csv_files_refuses_a_pair(tmp_path):
    (tmp_path / "a.csv").write_text("seed\n")
    (tmp_path / "a.csv.gz").write_bytes(gzip.compress(b"seed\n", mtime=0))
    with pytest.raises(FileExistsError):
        rf.csv_files(tmp_path)


def test_temp_names_match_no_stream_glob(tmp_path, monkeypatch):
    seen = []
    real = rf.os.replace
    monkeypatch.setattr(rf.os, "replace", lambda a, b: (seen.append(Path(a).name), real(a, b)))
    rf.write_csv_gz(tmp_path / "blinds.csv.gz", ROWS)
    (tmp_path / "hands.csv").write_text("seed\n")
    rf.gzip_verified(tmp_path / "hands.csv")
    assert seen and all(n.startswith(".") and not n.endswith((".csv", ".gz")) for n in seen)
