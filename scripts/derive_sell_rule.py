"""shop01c: a shop-head model with a decision rule (shop_head.ShopHeadPolicy sell_rule), derived from a trained one.
The weights are copied unchanged (checked with torch.equal after a reload); only the saved policy_kwargs gain sell_rule,
so MaskablePPO.load rebuilds the policy with the rule and every evaluation script applies it. Writes DST and, beside
it, derived.json (source, rule, source sha256).

Usage: .balatro/bin/python scripts/derive_sell_rule.py runs/shop01b_s1/final.zip runs/shop01c_s1/final.zip --rule mass
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main() -> None:
    import torch as th
    from sb3_contrib import MaskablePPO
    from shop_head import SELL_RULES
    p = argparse.ArgumentParser()
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("--rule", required=True, choices=[r for r in SELL_RULES if r])
    a = p.parse_args()
    src, dst = Path(a.src), Path(a.dst)
    if dst.exists():
        raise SystemExit(f"{dst} exists: not overwritten")
    m = MaskablePPO.load(str(src), device="cpu")
    if getattr(m.policy, "sell_rule", None):
        raise SystemExit(f"{src} already has sell_rule {m.policy.sell_rule!r}")
    m.policy_kwargs = dict(m.policy_kwargs, sell_rule=a.rule)
    m.policy.sell_rule = a.rule
    dst.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(dst))
    back = MaskablePPO.load(str(dst), device="cpu")
    sa, sb = m.policy.state_dict(), back.policy.state_dict()
    if back.policy.sell_rule != a.rule or sa.keys() != sb.keys() or not all(th.equal(sa[k], sb[k]) for k in sa):
        dst.unlink()
        raise SystemExit(f"{dst}: reload differs from {src}; removed")
    meta = {"source": str(src), "rule": a.rule, "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
            "parameters": int(sum(v.numel() for v in sa.values()))}
    (dst.parent / "derived.json").write_text(json.dumps(meta, indent=2))
    print(f"{dst}: {src} with sell_rule={a.rule}, {meta['parameters']} parameters identical")


if __name__ == "__main__":
    main()
