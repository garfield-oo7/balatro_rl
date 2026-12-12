"""obs v3 data shapes (`notes/decisions/v3/build_plan.md` section 2): the one place the Python route names them.

Every v3 shape, space and test reads these; change a cap here (and its native twin) and everything follows. The native
twins are in `native/crates/balatro_native/src/types.rs` (`V3_*`, exported as `balatro_native._native.V3_*`);
`tests/test_v3_parity.py` checks that the two agree. The P0 probe (`notes/decisions/v3/p0/report.md`) found worst cases
above 192 shop rows and 640 actions; the owner chooses the final caps.
"""
from __future__ import annotations

import numpy as np

#: entity rows kept per array (hand, jokers, consumables, shop, pack): jokers 5 -> 8, consumables 2 -> 4
MAX_COUNTS_V3 = (8, 8, 4, 10, 5)
#: the `v3` observation key's length (build plan 2.1)
D_V3 = 184
#: shop rows: the default cap of `shop_actions` under v3 (build plan 2.2)
SHOP_ROWS_V3 = 192
#: shop row width: columns 0-61 as v2, 62 BUYUSE, 63-77 TGT0, 78-92 TGT1, 93-107 TGT2 (build plan 2.2; the third target
#: block is the build thread's 12 Dec fix, so the 3-target Tarots' rows are distinct)
SHOP_FEATURES_V3 = 108
#: the action-table size (Discrete(n), mask and menu length) of every v3 env
ACTIONS_V3 = 640
#: storage dtype of the `shop_actions` key under v3 (float16 would halve rollout-buffer memory; not built)
SHOP_ACTIONS_DTYPE_V3 = np.float32
