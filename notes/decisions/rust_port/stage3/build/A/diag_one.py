"""Builder A diagnostic: one recorded C3 / C3_inject game through test_rs_deck_value.replay_c3, with the named classes
switched off (comma list). Usage: diag_one.py TAG/s<seed>.jsonl.gz [CLASS,CLASS]"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import test_rs_deck_value as T, s3_records as R
p = R.VISITS / sys.argv[1]
sw = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ()
n, bad = T.replay_c3(p, switched=sw)
other = [b for b in bad if "played_this_ante" not in str(b)]
print(p.name, dict(n), len(bad), "bad;", len(other), "other", flush=True)
for b in other[:8]:
    print("   ", str(b)[:500])
