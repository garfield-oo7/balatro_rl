"""AO cut deletion step: round28_record loses `build` (it read the raw outs through round28_check, which goes; pairs.csv
is committed and `check` reads only that) and shop06_check loses `exposure` (it read fading_ban_rule, which goes).
Usage: edit_subcommands.py ROOT"""
import ast
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])


def drop_defs(t: str, names: set) -> str:
    lines = t.splitlines(keepends=True)
    cut = []
    for node in ast.parse(t).body:
        name = (node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else
                node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None)
        if name in names:
            end = node.end_lineno
            while end < len(lines) and not lines[end].strip():
                end += 1
            if isinstance(node, ast.Assign):          # a constant keeps the blank lines after it
                end = node.end_lineno
            cut.append((node.lineno - 1, end, name))
    assert {c[2] for c in cut} == names, names - {c[2] for c in cut}
    for s, e, _ in sorted(cut, reverse=True):
        del lines[s:e]
    return "".join(lines)


def edit(rel, pairs, drop=frozenset()):
    p = root / rel
    t = p.read_text()
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:80])
        t = t.replace(old, new)
    if drop:
        t = drop_defs(t, set(drop))
        for name in drop:
            assert not re.search(rf"\b{name}\b", t), (rel, name, "still used")
    p.write_text(t)


edit("scripts/round28_record.py", [
    ('''    round28_record.py build [--rerun OUT] [--b1 OUT] [--data-out DIR]
    round28_record.py check [--data-out DIR]

`build` reads''', '''    round28_record.py check [--data-out DIR]

`build` (removed in the AO cut, 18 Dec 2026, with round28_check.py; it wrote the committed pairs.csv) read'''),
    ('''    b = sub.add_parser("build")
    b.add_argument("--rerun", default=str(RAW / "stage1a"))
    b.add_argument("--b1", default=str(RAW / "stage1b"))
    b.add_argument("--data-out", default=str(DATA))
''', ''),
    ('''    return cmd_build(a) if a.cmd == "build" else cmd_check(a)''', '''    return cmd_check(a)'''),
], drop={"cmd_build", "pair_row", "boss_row", "block_of", "RAW", "KINDS", "WANT_KINDS"})

edit("scripts/shop06_check.py", [
    ('''    shop06_check.py exposure --baseline data/jackdaw_0.2.3/shop_baseline --agents shop04c_s1 shop04c_s2 shop04c_s3
''', ''),
    ('''    e = sub.add_parser("exposure")
    e.add_argument("--baseline", default=str(ROOT / "data" / "jackdaw_0.2.3" / "shop_baseline"))
    e.add_argument("--agents", nargs="+", default=["shop04c_s1", "shop04c_s2", "shop04c_s3"])
    e.add_argument("--seeds", type=int, default=300)
    e.add_argument("--seed-offset", type=int, default=100_000)
''', ''),
    ('''{"gates": cmd_gates, "exposure": cmd_exposure, "readout": cmd_readout}''', '''{"gates": cmd_gates, "readout": cmd_readout}'''),
], drop={"cmd_exposure", "EXPOSURE_GAMES"})
print("ok")

edit("scripts/shop06_check.py", [
    ('''**exposure** (plan section 3): per copy, the games of `<agent>+shopAF/runs.csv` with `af_changed > 0`; a copy is
exposed at >= 30 of its 300 games; any copy below 30 makes the G2 verdict INADEQUATE EXPOSURE. Also the totals of
removed, changed, step-asides, dead ends, prior sales and invariant violations.
''', '''**exposure** (G2's exposure count) was removed in the AO cut (18 Dec 2026) with fading_ban_rule.py, whose columns it
read; its verdicts are in the shop06 notes.
'''),
    ('''import csv
''', ''),
    ('''
sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402
''', ''),
])
print("ok2")
