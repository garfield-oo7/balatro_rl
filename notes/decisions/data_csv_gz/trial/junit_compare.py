"""Compare two pytest junit XML files test by test: outcome (passed, failed, error, skipped) and the skip reason.

    python notes/decisions/data_csv_gz/trial/junit_compare.py BEFORE.xml AFTER.xml [--only-in-before-files]

Prints every test whose outcome or skip reason differs, tests present in only one file, and the outcome counts.
Exit 1 when anything differs. Plan section 6.1 (data_csv_gz).
"""
import sys
import xml.etree.ElementTree as ET
from collections import Counter


def outcomes(path: str) -> dict[str, tuple[str, str]]:
    out = {}
    for tc in ET.parse(path).getroot().iter("testcase"):
        key = f"{tc.get('classname')}::{tc.get('name')}"
        kind, msg = "passed", ""
        for child in tc:
            if child.tag in ("failure", "error", "skipped"):
                kind = "failed" if child.tag == "failure" else child.tag
                msg = (child.get("message") or "")[:200] if child.tag == "skipped" else ""
        out[key] = (kind, msg)
    return out


def main(argv: list[str]) -> int:
    a, b = outcomes(argv[0]), outcomes(argv[1])
    if "--only-in-before-files" in argv:                 # drop tests from files that exist only in AFTER
        mods = {k.split("::")[0] for k in a}
        b = {k: v for k, v in b.items() if k.split("::")[0] in mods}
    diff = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    only_a, only_b = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    for k in diff:
        print(f"CHANGED {k}: {a[k]} -> {b[k]}")
    for k in only_a:
        print(f"ONLY BEFORE {k}: {a[k]}")
    for k in only_b:
        print(f"ONLY AFTER {k}: {b[k]}")
    print("before", dict(Counter(v[0] for v in a.values())), "after", dict(Counter(v[0] for v in b.values())),
          f"changed {len(diff)} only-before {len(only_a)} only-after {len(only_b)}")
    return 1 if diff or only_a or only_b else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
