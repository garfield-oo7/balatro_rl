"""shop26 Stage B expected identities (stageB_prereg.md section 8): for each shop13c lineage x Stage B arm, the sha256
of the panel identity (`rust_shop_panel.identity`), after checking the static pins: the three model sha256s and the
platform's official jackdaw 0.2.3 wheel (shop22_plan.md section 6). Commit the output at the final code; launch the
smoke and every production run with `rust_shop_panel.py --expect` on it.

    shop26_expected_identity.py OUT.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

AGENTS = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")
ARMS = ("AO", "AO26", "AO2", "KkAO2", "KfAO2", "KkAO", "KfAO")
WHEELS = {"jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl":
          "07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8",
          "jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl":
          "cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1"}


def main() -> None:
    import shop26_check as c26
    from balatro_wrappers import engine_provenance
    from rust_shop_panel import agent_row, identity
    eng = engine_provenance()
    if WHEELS.get(eng["wheel"]) != eng["wheel_sha256"] or eng["version"] != "0.2.3" or not eng["official"]:
        raise SystemExit(f"engine {eng} is not a pinned official jackdaw 0.2.3 wheel")
    out = {"engine": eng, "identities": {}, "flags": {}}
    for agent in AGENTS:
        path, flags = agent_row(agent)
        sha = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        if sha != c26.MODEL_SHA256[agent]:
            raise SystemExit(f"{agent}: model sha256 {sha} != pin {c26.MODEL_SHA256[agent]}")
        out["flags"][agent] = flags
        for arm in ARMS:
            ident = identity(path, flags, arm)
            out["identities"][f"{agent}|{arm}"] = hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True))
    print(f"wrote {sys.argv[1]}: {len(out['identities'])} identities, engine {eng['wheel']}")


if __name__ == "__main__":
    main()
