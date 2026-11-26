"""Minimum test 2 for data_csv_gz: play 10 non-panel deals (796990-796999) with shop02_s1 arm A, record them with
rust_shop_panel.record() into a temp data folder, and read them back. Needs runs/shop02_s1/final.zip.

    .venvs/py-rust023/bin/python notes/decisions/data_csv_gz/trial/smoke_record.py
"""
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
import gzip_data_csv as gd  # noqa: E402
import panel_compare as pc  # noqa: E402
import raw_files as rf  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as panel  # noqa: E402

SEEDS = range(796990, 797000)
th = asdict(rss.THRESHOLDS)
job = panel.run_job(("shop02_s1", "A", len(SEEDS), SEEDS.start, th))
with tempfile.TemporaryDirectory() as tmp:
    data = Path(tmp) / "data" / "jackdaw_0.2.3"
    panel.record([job], th, "smoke", out=data)
    cell = data / "shop_baseline" / "shop02_s1+ownshop"
    names = sorted(p.name for p in cell.iterdir())
    print("files:", " ".join(names))
    assert not [n for n in names if n.endswith(".csv")], "a plain CSV was written"
    assert not gd.tree_problems(Path(tmp)), gd.tree_problems(Path(tmp))
    bad = pc.compare_job(job, cell, SEEDS)
    print("compare_job against the played games:", bad or "identical")
    rows = list(__import__("csv").DictReader(rf.open_text(cell / "runs.csv")))
    print(f"runs.csv: {len(rows)} games, blinds {[r['blinds'] for r in rows]}")
    sys.exit(1 if bad or len(rows) != len(SEEDS) else 0)
