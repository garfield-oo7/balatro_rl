"""shop12 replay check (advisor, 14 Nov 2026): the recorded input is what the network acted on. For every recorded
decision of a label folder, the greedy (masked argmax) choice of the recording model on the recorded observation and
mask must equal the recorded network choice `a_net`, on 100% of decisions. Also reports, among the used labels, how many
rows have no DISCARD slot in their table (teacher_nll's discard branch is finite there since the fix).

    python notes/decisions/rust_port/shop12/build/replay_check.py MODEL.zip LABEL_DIR [LABEL_DIR ...]

Prints a JSON line; exits 1 below 100%."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> int:
    import torch as th
    from sb3_contrib import MaskablePPO

    import lh_teacher as lt
    model = MaskablePPO.load(sys.argv[1], device="cpu")
    model.policy.set_training_mode(False)
    n = same = used = no_disc = 0
    for d in sys.argv[2:]:
        for p in lt.game_files(d):
            g = json.loads(p.read_text())
            if not g["n"]:
                continue
            z = np.load(p.with_suffix(".npz"))
            obs = {k[4:]: th.as_tensor(z[k]) for k in z.files if k.startswith("obs_")}
            with th.no_grad():
                greedy = model.policy.get_distribution(obs, action_masks=z["mask"]).distribution.probs.argmax(-1).numpy()
            n += len(greedy)
            same += int((greedy == z["a_net"]).sum())
            for i, m in enumerate(g["decisions"]):
                if m["label_kind"] in lt.USED:
                    used += 1
                    no_disc += int(not (z["types"][i] == lt.DISCARD).any())
    out = {"model": sys.argv[1], "dirs": sys.argv[2:], "decisions": n, "a_net_reproduced": same,
           "share": round(same / max(1, n), 6), "used_labels": used, "used_without_discard_slot": no_disc}
    print(json.dumps(out))
    return 0 if n and same == n else 1


if __name__ == "__main__":
    sys.exit(main())
