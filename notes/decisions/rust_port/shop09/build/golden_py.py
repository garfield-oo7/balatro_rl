"""shop09 H4 (flag-off identity), evaluation route: per-step hashes of every output of the shop04c evaluation stack.

Run once on the pre-change checkout and once on the changed checkout (v1, the default); the two files must be identical.
    python -I golden_py.py ROOT MODEL OUT.jsonl
ROOT: a checkout (its scripts/ and tests/ are imported). MODEL: a shop04c final zip (greedy driver). Deals S9G
909700-909711 driven by the model, 909720-909727 by a seeded random-legal driver; then every H1 fixture member (A and
B) of tests/test_shop09_h1.py installed on v1. Per record: each obs key's dtype, shape and sha256, the table, the mask,
reward, term, trunc, info (canonical JSON), the table generator state, the engine's state_hash, the memo, `_scored`
and the score check."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT, MODEL, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import shop09_support as S  # noqa: E402


def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:24]


def canon(v):
    if isinstance(v, dict):
        return {str(k): canon(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, (list, tuple)):
        return [canon(x) for x in v]
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, np.generic):
        return canon(v.item())
    if isinstance(v, np.ndarray):
        return [str(v.dtype), list(v.shape), h(np.ascontiguousarray(v).tobytes())]
    return f"<{type(v).__name__}>"


def rec(r, tag, obs, rew=None, term=False, trunc=False, info=None) -> dict:
    st = r.base._np_rng.bit_generator.state  # noqa: SLF001
    return {"tag": tag, "obs": {k: [str(np.asarray(v).dtype), list(np.asarray(v).shape),
                                    h(np.ascontiguousarray(v).tobytes())] for k, v in sorted(obs.items())},
            "table": h(json.dumps(r.table()).encode()), "mask": h(r.mask().tobytes()),
            "r": None if rew is None else repr(float(rew)), "term": bool(term), "trunc": bool(trunc),
            "info": canon(info or {}), "rng": [str(st["state"]["state"]), str(st["state"]["inc"])],
            "sh": r.game._g.state_hash(), "memo": r.hs.memo.value,  # noqa: SLF001
            "scored": h(json.dumps(sorted([list(k), list(v) if isinstance(v, tuple) else v]
                                          for k, v in r.hs._scored.items())).encode()),  # noqa: SLF001
            "score_check": dict(r.hs.score_check)}


def main() -> None:
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(MODEL, device="cpu")
    r = S.PyRoute("v1")
    with OUT.open("w") as f:
        for deal, driver in [(d, "model") for d in range(909700, 909712)] + [(d, "random") for d in range(909720, 909728)]:
            obs, info = r.env.reset(seed=deal)
            f.write(json.dumps(rec(r, f"{deal}:reset", obs, info=info)) + "\n")
            rng = np.random.default_rng(deal)
            for t in range(600):
                m = r.mask()
                a = (int(model.predict(obs, action_masks=m, deterministic=True)[0]) if driver == "model"
                     else int(rng.choice(np.flatnonzero(m))) if m.any() else len(r.table()))
                obs, rew, term, trunc, info = r.env.step(a)
                f.write(json.dumps(rec(r, f"{deal}:{t}:{a}", obs, rew, term, trunc, info)) + "\n")
                if term or trunc:
                    break
        import test_shop09_h1 as H1
        for name in H1.NAMES:
            fx = H1.fixtures()[name]
            for which in ("a", "b"):
                m = S.member(r, fx, which)
                f.write(json.dumps(rec(r, f"fixture:{name}:{which}", m["obs"])) + "\n")
    print(OUT, sum(1 for _ in OUT.open()))


if __name__ == "__main__":
    main()
