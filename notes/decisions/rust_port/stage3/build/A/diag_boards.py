"""Builder A diagnostic: tests/test_rs_shop_valuation.check_boards over the given arms, every game; writes the counts
and every unexplained case to OUT (JSON). Usage: diag_boards.py OUT TAG [TAG...]"""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import test_rs_shop_valuation as T  # noqa: E402
out, tags = sys.argv[1], sys.argv[2:]
t0 = time.time()
n, bad = T.check_boards(T._games(tuple(tags)))
json.dump({"tags": tags, "counts": dict(n), "bad": bad, "seconds": time.time() - t0}, open(out, "w"), indent=1)
print(tags, dict(n), len(bad), round(time.time() - t0), "s")
