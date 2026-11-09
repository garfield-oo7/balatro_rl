"""Builder A, step 6 rows: the switched-off control on the C2/s790603 step 52 node (the first divergence of the
regenerated row). The native 0.2.3 state equals 42404f6's there except To Do List's `to_do_poker_hand` (G182, the
`pairs` order of the round-end pick) and unread fields. Replays 42404f6's records of the game with the target of every
decision of that visit (steps 51, 52) set to the native game's value (`Flush`): the port's decision at step 52 should
then be the native game's (NextRound, `leave`); with the records unedited it is 42404f6's (`swap_sell`). Both runs
switch the named classes off on the game's boards (`SWITCHED`), as the full decision test does for this game.
Usage: g182_node.py"""
import gzip, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import s3_records as R  # noqa: E402
import test_rs_shop_decisions as T  # noqa: E402

SRC = R.VISITS / "C2" / "s790603.jsonl.gz"
OUT = Path("/tmp/jru/g182_node/s790603.jsonl.gz")


def edited(value):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(SRC, "rt") as f, gzip.open(OUT, "wt") as g:
        for line in f:
            r = json.loads(line)
            if r["kind"] == "decision" and r["step"] in (51, 52):
                for j in r["snap"]["areas"]["jokers"]:
                    if "to_do_poker_hand" in j["ability"]:
                        j["ability"]["to_do_poker_hand"] = value
                        n += 1
            g.write(json.dumps(r) + "\n")
    return n


for value in ("Pair", "Flush"):
    n = edited(value)
    m, bad = T.replay(OUT, switched=T.SWITCHED)   # the board-sequence classes switched off, as the full test
    print(f"to_do_poker_hand={value} ({n} fields set): decisions {m['decisions']}, equal {m['decisions equal']};",
          len(bad), "differences", [str(b)[:300] for b in bad[:6]], flush=True)
