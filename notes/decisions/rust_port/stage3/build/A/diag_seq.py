"""Builder A diagnostic / step 5 Mac batch: tests/test_rs_board_sequence.check_arm over the given arms, every board
(deep records where present); writes counts, class tallies and every unexplained case to OUT (JSON).
Usage: diag_seq.py OUT TAG [TAG...]"""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import test_rs_board_sequence as T  # noqa: E402
out, tags = sys.argv[1], sys.argv[2:]
res = {}
for tag in tags:
    t0 = time.time()
    n, bad = T.check_arm(tag, max_boards=0)
    res[tag] = {"counts": dict(n), "bad": bad, "seconds": time.time() - t0}
    print(tag, dict(n), len(bad), round(time.time() - t0), "s", flush=True)
res["per_frame"] = dict(T.PER_FRAME_SEEN)
res["g35"] = dict(T.G35_SEEN)
json.dump(res, open(out, "w"), indent=1, default=str)
