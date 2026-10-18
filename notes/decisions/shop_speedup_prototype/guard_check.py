"""Every controller decision under pure_score.score_guard(raw) with the pooled valuation (guard on)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
if __name__ == "__main__":
    import capture, fastval, pure_score, scripted_shop as ss
    pure_score.set_guard(True)
    fastval.FastValuation.pool = fastval.HandPool(4)
    orig_act = fastval.PrefetchController.act
    n = [0]
    def guarded_act(self, raw, phase, mask, table):
        with pure_score.score_guard(raw):
            out = orig_act(self, raw, phase, mask, table)
        n[0] += 1
        return out
    fastval.PrefetchController.act = guarded_act
    out = capture.play(range(200040, 200044), fastval.FastValuation, fastval.PrefetchController)
    print(f"guard on, pool4 prefetch: {len(out['rows'])} games, {n[0]} guarded decisions, {out['n_boards']} boards, no ScoreGuardError; blinds {[r['blinds'] for r in out['rows']]}")
    fastval.FastValuation.pool.close()
