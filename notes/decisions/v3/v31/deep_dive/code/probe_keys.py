"""Check 1 detail: the center-key column of the keyed sets decodes to whole ids (column 0 = id / NUM_CENTER_KEYS), and
what the pack_card rows hold in the pack phase (playing cards only, or every pack item).

usage: python probe_keys.py  -> data/keys.json
"""
import json

import numpy as np
from jackdaw.env.observation import NUM_CENTER_KEYS

import common

out = {"NUM_CENTER_KEYS": NUM_CENTER_KEYS}
for kind in ("v31", "v3"):
    store, masks, names, _ = common.load_states(f"states_{kind}_s1")
    ec = np.round(store["entity_counts"]).astype(int)
    row = {}
    for j, name in ((1, "joker"), (2, "consumable"), (3, "shop_item")):
        valid = np.arange(store[name].shape[1])[None] < ec[:, j:j + 1]
        col = store[name][..., 0][valid] * NUM_CENTER_KEYS
        row[name] = {"valid_rows": int(valid.sum()), "zero_key": int((np.round(col) == 0).sum()),
                     "max_frac_err": float(np.abs(col - np.round(col)).max()) if col.size else None,
                     "distinct_ids": int(len(np.unique(np.round(col)))), "max_id": float(col.max()) if col.size else None,
                     "padded_rows_nonzero": int(np.abs(store[name][~valid]).sum() > 0)}
    ph = store["global"][:, :6].argmax(1)
    pk = ph == 4
    pc = store["pack_card"][pk]
    n = ec[pk, 4]
    valid = np.arange(5)[None] < n[:, None]
    rank = np.round(pc[..., 0] * 14)
    row["pack_phase"] = {"decisions": int(pk.sum()), "with_pack_card_rows": int((n > 0).sum()),
                         "valid_rows": int(valid.sum()), "valid_rows_rank_0": int(((rank == 0) & valid).sum()),
                         "valid_rows_face_down": int(((pc[..., 7] > 0.5) & valid).sum()),
                         "with_shop_refs_rows": int((store["shop_refs"][pk][..., 0] > 0).any(1).sum())}
    hc = store["hand_card"]
    nh = ec[:, 0]
    validh = np.arange(hc.shape[1])[None] < nh[:, None]
    row["hand_padded_rows_nonzero"] = int(np.abs(hc[~validh]).sum() > 0)
    row["hand_count_max"] = int(nh.max())
    out[kind] = row
(common.DATA / "keys.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
