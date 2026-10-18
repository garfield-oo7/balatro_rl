"""Play games through scripted_shop.play_seed with a chosen Valuation class and record everything a
row depends on: rows (timing stripped), events, visits (timing stripped), and every computed board's
best-per-hand array keyed by content (joker names in order, levels, hand size, probs)."""
import json, sys, time
from pathlib import Path
ROOT = Path("/Users/garfield007/personal_projects/balatro_rl")
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np
import pure_score, scripted_shop as ss
from hand_features import HAND_TYPES
from evaluate import make_env

TIMING = ("valuation_seconds", "decision_seconds")
MODEL = None

def content_key(val, jokers, levels, hand_size, probs):
    lv = val.raw.get("hand_levels") if levels is None else levels
    hs = int(val.raw.get("hand_size", 8)) if hand_size is None else hand_size
    pr = dict(val.raw.get("probabilities") or {"normal": 1}) if probs is None else probs
    names = tuple(str((j.ability or {}).get('name')) for j in jokers)
    return repr((val.seed_base, names, tuple(lv.get(ht) for ht in HAND_TYPES), hs, tuple(sorted(pr.items()))))

def recording(cls):
    """Subclass of a Valuation class whose computed boards are recorded on the instance."""
    orig = cls._eval
    class Rec(cls):
        def _eval(self, jokers, levels=None, hand_size=None, probs=None):
            n0 = self.n_boards
            out = orig(self, jokers, levels, hand_size, probs)
            if self.n_boards != n0 and not hasattr(cls, "prefetch"):
                self.__dict__.setdefault("boards", []).append((content_key(self, jokers, levels, hand_size, probs), [float(x) for x in out[0]]))
            return out
        def prefetch(self, specs):
            before = set(self._boards)
            super().prefetch(specs)
            for jokers, levels, hand_size, probs in specs:
                key = self._key(jokers, levels, hand_size, probs)[0]
                if key not in before:
                    before.add(key)
                    self.__dict__.setdefault("boards", []).append((content_key(self, jokers, levels, hand_size, probs), [float(x) for x in self._boards[key][0]]))
    Rec.__name__ = "Rec" + cls.__name__
    return Rec

def play(seeds, ValuationCls=None, ControllerCls=None, env=None, model=None):
    global MODEL
    if model is None:
        if MODEL is None:
            from sb3_contrib import MaskablePPO
            MODEL = MaskablePPO.load(str(ROOT / "runs/run07_s1/final.zip"), device="cpu")
        model = MODEL
    env = env or make_env(honest_menu=True)
    ss.Valuation = recording(ValuationCls or OrigValuation)
    ctrl = (ControllerCls or ss.ShopController)("C")
    out = dict(rows=[], events=[], visits=[], boards=[], ms=[], wall=0.0, valuation_s=0.0)
    vals = []
    orig_valuation = ctrl._valuation
    def tracked(raw):
        v = orig_valuation(raw)
        if not vals or vals[-1] is not v:
            vals.append(v)
        return v
    ctrl._valuation = tracked
    t0 = time.perf_counter()
    for seed in seeds:
        ev = []
        row = ss.play_seed(env, model, ctrl, seed, ev)
        visits = row.pop("visits")
        out["rows"].append(row); out["events"] += ev
        out["visits"] += [{k: ("nan" if isinstance(v, float) and v != v else v) for k, v in vis.items() if k not in TIMING} for vis in visits]
        out["ms"] += [vis["decision_seconds"] * 1e3 for vis in visits]
        out["valuation_s"] += sum(vis["valuation_seconds"] for vis in visits)
    out["wall"] = time.perf_counter() - t0
    out["boards"] = sorted((k, b) for v in vals for k, b in getattr(v, "boards", []))
    out["n_boards"] = len(out["boards"])
    return out

OrigValuation = ss.Valuation

def summary(out, label):
    ms = np.array(out["ms"])
    return (f"{label:28s} games {len(out['rows'])} visits {len(ms)} boards {out['n_boards']} | per visit ms: mean {ms.mean():.0f} "
            f"p50 {np.percentile(ms,50):.0f} p90 {np.percentile(ms,90):.0f} max {ms.max():.0f} | per board {out['valuation_s']/max(1,out['n_boards'])*1e3:.1f} ms | wall {out['wall']:.1f}s")

def same(a, b):
    """Equality of everything but timings; returns a list of differences."""
    diffs = []
    for key in ("rows", "events", "visits"):
        if a[key] != b[key]:
            diffs.append(f"{key} differ: first at " + next((f"{i}: {x} vs {y}" for i, (x, y) in enumerate(zip(a[key], b[key])) if x != y), f"lengths {len(a[key])} vs {len(b[key])}"))
    ka, kb = dict(a["boards"]), dict(b["boards"])
    if len(a["boards"]) != len(b["boards"]) or set(ka) != set(kb):
        diffs.append(f"board sets differ: {len(a['boards'])} vs {len(b['boards'])}, only-a {len(set(ka)-set(kb))} only-b {len(set(kb)-set(ka))}")
    bad = [k for k in ka if k in kb and ka[k] != kb[k]]
    if bad:
        diffs.append(f"{len(bad)} boards with different best arrays, e.g. {bad[0][:120]}")
    return diffs

if __name__ == "__main__":
    n = int(sys.argv[1]); offset = int(sys.argv[2]) if len(sys.argv) > 2 else 200000
    out = play(range(offset, offset + n))
    print(summary(out, f"baseline seeds {offset}+{n}"))
    json.dump(out, open(Path(__file__).parent / f"baseline_{offset}_{n}.json", "w"))
