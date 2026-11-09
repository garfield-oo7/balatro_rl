"""Builder A diagnostic: replay C3 / C3_inject games through tests/test_rs_deck_value.replay_c3, catching a
PadRouteError with its board's sizes and counts, and printing every non-field difference. Usage: diag_c3.py TAG"""
import sys, traceback
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]
import rust_deck_value as dv  # noqa: E402
import rust_score as rs  # noqa: E402
import test_rs_deck_value as T  # noqa: E402
import s3_records as R  # noqa: E402

orig = dv.DeckValuation.board_dict


def board_dict(self, cards, idx, removed, k, *a, **kw):
    try:
        return orig(self, cards, idx, removed, k, *a, **kw)
    except rs.PadRouteError as e:
        rest = [c for i, c in enumerate(cards) if i not in set(idx) and i not in removed]
        print("PADERR", e, "n_deck", self.n_deck, "pool", self.pool_n, "n", self.n, "hand", len(idx), "rest", len(rest),
              "removed", sorted(removed), "frozen", self.frozen, "hand counts", rs.seq_counts([cards[i] for i in idx]),
              "rest counts", rs.seq_counts(rest), "phase", self.snap.d["phase"],
              "areas", {a: len(self.snap.d["areas"][a]) for a in ("deck", "hand", "discard", "play")}, flush=True)
        raise


dv.DeckValuation.board_dict = board_dict
for p in sorted((R.VISITS / sys.argv[1]).glob("s*.jsonl.gz")):
    try:
        n, bad = T.replay_c3(p)
        other = [b for b in bad if "played_this_ante" not in str(b)]
        print(p.name, dict(n), len(bad), "bad;", len(other), "not played_this_ante", flush=True)
        for b in other[:6]:
            print("   ", str(b)[:400], flush=True)
    except rs.PadRouteError:
        print(p.name, "PadRouteError", flush=True)
