"""data/ per-game CSVs stored gzipped (notes/decisions/data_csv_gz/). No training, no games."""
import csv
import gzip
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import raw_files as rf  # noqa: E402

ROWS = [{"seed": 100000, "board": "j_joker|j_egg", "note": 'a "quoted", comma'}, {"seed": 100001, "board": "", "note": "x"},
        {"seed": 100002, "board": "j_mr_bones", "note": "Señor Joker × 2"}]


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
    assert [r["seed"] for r in csv.DictReader(rf.open_text(tmp_path / "events.csv"))] == ["100000", "100001", "100002"]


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
        assert rf.exists(tmp_path / name)
    assert not rf.exists(tmp_path / "missing.csv")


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


@pytest.mark.parametrize("old_form", ["plain", "gz"])
def test_failed_replace_never_exposes_the_stale_file(tmp_path, monkeypatch, old_form):
    if old_form == "plain":
        (tmp_path / "x.csv").write_text("seed\nold\n")
    else:
        rf.write_csv_gz(tmp_path / "x.csv.gz", [{"seed": "old"}])
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(rf.os, "replace", boom)
    with pytest.raises(OSError):
        rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    with pytest.raises(FileNotFoundError):                 # loud: no stale rows
        rf.open_text(tmp_path / "x.csv")


@pytest.mark.parametrize("old_form", ["plain", "gz"])
def test_failed_temp_write_never_exposes_the_stale_file(tmp_path, monkeypatch, old_form):
    if old_form == "plain":
        (tmp_path / "x.csv").write_text("seed\nold\n")
    else:
        rf.write_csv_gz(tmp_path / "x.csv.gz", [{"seed": "old"}])
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(rf.gzip.GzipFile, "write", boom)
    with pytest.raises(OSError):
        rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    with pytest.raises(FileNotFoundError):                 # loud: no stale rows
        rf.open_text(tmp_path / "x.csv")


def test_gz_overwrite_replaces_in_place(tmp_path):
    rf.write_csv_gz(tmp_path / "x.csv.gz", [{"seed": 1}])
    rf.write_csv_gz(tmp_path / "x.csv.gz", ROWS)
    assert [r["seed"] for r in csv.DictReader(rf.open_text(tmp_path / "x.csv"))] == ["100000", "100001", "100002"]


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


# ------------------------------------------------------------------------------------------------ conversion tool
import subprocess  # noqa: E402

import gzip_data_csv as gd  # noqa: E402


def _repo(tmp_path) -> Path:
    r = tmp_path / "repo"
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    cell.mkdir(parents=True)
    _old_write_csv(cell / "events.csv", ROWS)
    _old_write_csv(cell / "blinds.csv", ROWS * 3)
    (cell / "._events.csv").write_bytes(b"\x00\x05AppleDouble")
    (cell / "identity.json").write_text("{}")
    _old_write_csv(r / "data" / "v1" / "per_seed.csv", ROWS)            # outside a cell: stays plain
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(r), *c], check=True, capture_output=True)
    return r


def _run(r, *args):
    return gd.main([*args, "--root", str(r)])


def test_tool_converts_verifies_and_stages_exact_paths(tmp_path):
    r = _repo(tmp_path)
    (r / "data" / "v1" / "shop_baseline" / "a+shopC" / "stray.txt").write_text("not ours")
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    before = {n: (cell / n).read_bytes() for n in ("events.csv", "blinds.csv")}
    assert _run(r, "check") == 1
    assert _run(r, "inventory") == 0
    assert _run(r, "convert", "--git") == 0
    assert _run(r, "verify") == 0 and _run(r, "check") == 0
    assert sorted(p.name for p in cell.iterdir()) == ["._events.csv", "blinds.csv.gz", "events.csv.gz",
                                                       "identity.json", "stray.txt"]
    assert (r / "data" / "v1" / "per_seed.csv").exists()
    for n, b in before.items():
        assert rf.read_bytes(cell / n) == b
    staged = subprocess.run(["git", "-C", str(r), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert "stray.txt" in staged and staged.count("?? ") == 2          # stray file and inventory left unstaged
    assert "D  data/v1/shop_baseline/a+shopC/events.csv" in staged
    assert "A  data/v1/shop_baseline/a+shopC/events.csv.gz" in staged


def test_tool_refuses_a_modified_source_or_an_existing_gz(tmp_path):
    r = _repo(tmp_path)
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    (cell / "events.csv").write_text("seed\n9\n")
    assert _run(r, "inventory") == 1 and not (r / gd.INVENTORY.relative_to(gd.ROOT)).exists()
    subprocess.run(["git", "-C", str(r), "checkout", "--", "."], check=True)
    (cell / "blinds.csv.gz").write_bytes(b"x")
    assert _run(r, "inventory") == 1


def test_tool_resumes_and_refuses_edits_after_inventory(tmp_path):
    r = _repo(tmp_path)
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    assert _run(r, "inventory") == 0
    rf.gzip_verified(cell / "blinds.csv")                               # a run stopped mid-file
    (cell / "blinds.csv").unlink()
    assert _run(r, "convert") == 0 and _run(r, "verify") == 0
    r2 = _repo(tmp_path / "b")
    assert _run(r2, "inventory") == 0
    (r2 / "data" / "v1" / "shop_baseline" / "a+shopC" / "events.csv").write_text("seed\n9\n")
    assert _run(r2, "convert") == 1


def test_rollback_restores_and_refuses_a_local_edit(tmp_path):
    r = _repo(tmp_path)
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    before = {n: (cell / n).read_bytes() for n in ("events.csv", "blinds.csv")}
    assert _run(r, "inventory") == 0 and _run(r, "convert") == 0
    assert _run(r, "rollback") == 0
    assert {n: (cell / n).read_bytes() for n in before} == before
    assert not list(cell.glob("*.gz"))
    assert _run(r, "convert") == 0
    (cell / "events.csv.gz").unlink()
    (cell / "events.csv").write_text("seed\nedited\n")                  # an edit made before recovery
    assert _run(r, "rollback") == 1
    assert (cell / "events.csv").read_text() == "seed\nedited\n" and (cell / "blinds.csv.gz").exists()


def test_check_flags_pairs_and_temp_files(tmp_path):
    r = _repo(tmp_path)
    cell = r / "data" / "v1" / "shop_baseline" / "a+shopC"
    assert _run(r, "inventory") == 0 and _run(r, "convert") == 0 and _run(r, "check") == 0
    (cell / ".hands.csv.gz.tmp").write_bytes(b"")
    assert _run(r, "check") == 1
    (cell / ".hands.csv.gz.tmp").unlink()
    _old_write_csv(cell / "events.csv", ROWS)
    assert _run(r, "check") == 1


# ------------------------------------------------------------------------------------------------ guard
def test_audit_catches_indirect_and_two_line_readers(tmp_path):
    src = '''"""Docstring naming blinds.csv is fine."""
import os
STREAMS = ("events.csv", "hands.csv")      # a list used elsewhere
def f(d):
    hp = os.path.join(d, "hand_events.csv")
    if os.path.exists(hp):
        pass
    rows = read_csv(d / "blinds.csv")
    for p in d.glob("*.csv"):
        pass
    ok = raw_files.open_text(d / "visits.csv")
    bad = rf.open_text(d / "hands.csv") if (d / "hands.csv").exists() else []
    gz_write = d / "events.csv.gz"
    per = d / "per_seed.csv"
'''
    p = tmp_path / "x.py"
    p.write_text(src)
    lines = src.splitlines()
    got = {lines[i - 1].strip() for i in gd._literal_lines(p, src) if not gd.exempt(lines[i - 1])}
    assert got == {'STREAMS = ("events.csv", "hands.csv")      # a list used elsewhere',
                   'hp = os.path.join(d, "hand_events.csv")', 'rows = read_csv(d / "blinds.csv")',
                   'for p in d.glob("*.csv"):',
                   'bad = rf.open_text(d / "hands.csv") if (d / "hands.csv").exists() else []'}


def test_repo_has_no_unaudited_stream_csv_lines():
    """Every line in scripts/, tests/ and the non-frozen notes/ logs/ executables that names a shop_baseline stream
    CSV or a *.csv pattern goes through raw_files or is in reader_audit.tsv with its disposition. A new or edited
    line fails here: migrate it to raw_files or audit it (notes/decisions/data_csv_gz/README.md)."""
    allowed = gd.allowlist()
    new = [f"{f}: {line}" for f, line in gd.audit() if (f, line) not in allowed]
    assert not new, f"{len(new)} unaudited lines, first: " + "\n".join(new[:20])


def test_frozen_scripts_are_pinned():
    froz = gd.frozen(gd.ROOT)
    assert froz, "frozen.tsv missing"
    for rel in froz:
        assert (gd.ROOT / rel).exists(), rel


def test_csv_tree_lists_logical_paths_recursively(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "top.csv").write_text("seed\n")
    rf.write_csv_gz(tmp_path / "a" / "b" / "blinds.csv.gz", [])
    (tmp_path / "a" / "b" / "._blinds.csv").write_bytes(b"x")
    (tmp_path / "a" / "b" / ".hands.csv.gz.tmp").write_bytes(b"x")
    (tmp_path / "a" / "note.json").write_text("{}")
    assert [str(p.relative_to(tmp_path)) for p in rf.csv_tree(tmp_path)] == ["a/b/blinds.csv", "top.csv"]


def test_rollback_after_git_convert_restores_the_index(tmp_path):
    r = _repo(tmp_path)
    assert _run(r, "inventory") == 0 and _run(r, "convert", "--git") == 0 and _run(r, "rollback") == 0
    st = subprocess.run(["git", "-C", str(r), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert st.strip().splitlines() == ["?? notes/"], st                  # only the inventory is left


def test_guard_stream_list_covers_every_recorded_stream():
    src = (gd.ROOT / "scripts" / "rust_shop_panel.py").read_text()
    import shop26_stage_c as sc                                          # Stage C streams: written via f"{name}.csv.gz"
    written = set(__import__("re").findall(r'"(\w+)\.csv\.gz"', src)) | {n for v in sc.STREAMS.values() for n in v}
    assert written and written <= set(gd.STREAMS), written - set(gd.STREAMS)


def _synthetic_job(**kw):
    import rust_shop_panel as panel
    ident = {"model_sha256": "f" * 64, "engine": {}, "flags": {}}
    row = {"seed": 796541, "blinds": 3, "ante": 2, "won": False, "steps": 50, "visits": []}
    return {"agent": "a", "arm": "A", "model": "m.zip", "identity": ident, "rows": [row], "seconds": 1.0,
            "events": [], "hand_events": [], **{k: [] for k in (*panel.RECORDER_STREAMS, *panel.AF_STREAMS)}, **kw}


def test_record_writes_gz_replaces_plain_and_removes_offers_in_both_forms(tmp_path):
    import rust_shop_panel as panel
    d = tmp_path / "shop_baseline" / "a+ownshop"
    d.mkdir(parents=True)
    _old_write_csv(d / "events.csv", ROWS)                              # an earlier plain recording
    _old_write_csv(d / "offers.csv", ROWS)
    panel.record([_synthetic_job(offer_log=True, offers=[])], {}, "t", out=tmp_path, overwrite=True)
    assert not [p.name for p in d.iterdir() if p.name.endswith(".csv")]
    assert rf.read_bytes(d / "offers.csv").startswith(b"seed")
    _old_write_csv(d / "offers.csv", ROWS)                              # a stale plain twin is refused, not mixed
    with pytest.raises(FileExistsError):
        panel.record([_synthetic_job(offer_log=True, offers=[])], {}, "t", out=tmp_path, overwrite=True)
    (d / "offers.csv").unlink()
    panel.record([_synthetic_job()], {}, "t", out=tmp_path, overwrite=True)
    assert not rf.exists(d / "offers.csv")
    (d / "offers.csv").write_text("seed\n")                             # plain only, no offer log: removed too
    panel.record([_synthetic_job()], {}, "t", out=tmp_path, overwrite=True)
    assert not rf.exists(d / "offers.csv")


def test_allowlist_has_no_stale_rows():
    stale = set(gd.allowlist()) - set(gd.audit())
    assert not stale, f"reader_audit.tsv rows whose line no longer exists: {sorted(stale)[:10]}"
