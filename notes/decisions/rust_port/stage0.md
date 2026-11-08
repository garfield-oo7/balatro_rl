# Stage 0: spike and freeze (prototypes)

Plan: `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (frozen v4 + erratum, sha256 3ea36fa8...), section 2 row 0
and section 3. **Everything here is a prototype.** A later stage's gate passes only through that stage's own tests.
Engines: Python side `~/.cache/jdvenvs/py-42404f6` (jackdaw 42404f6) with project code from the frozen checkout
`~/.t3/worktrees/balatro_rl/pre-rust-port` (tag `pre-rust-port` = main 38087c5); Rust side `~/.cache/jdvenvs/py-rust023`
(official 0.2.3 wheel, sha256 07d093d1...). No panel (100000-100299) or pilot (200000-200029) seed is used anywhere;
probe seeds are named strings or integers from 700000 up.

Code: `notes/decisions/rust_port/stage0/`. Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Status

| Item | What | Status | Result file |
|---|---|---|---|
| conv | Converter prototype `py_state_to_snapshot` (base: upstream b347a14 `py_export.py`); field audit; same-seed diff; load/re-export diff; `state_hash` stability | in progress | `stage0/convert.py`, `stage0/field_audit.md` |
| (i) | Exact bounds by board edit vs `Scorer.bounds`, combo by combo, 200 transferred states; certain-effect cases; Lucky at `normal` 8; Bull/Bootstraps `dollar_buffer` reproducer; Matador x boss | not started | |
| (ii) | `NOPEEK` boards vs Python `PseudoRandom` sequences; provenance test; scoring-path `pseudorandom` key audit | not started | |
| (iii) | Shop-origin boards via `from_dict`; Hiker, debuffed, scaling, editioned, Planet levels; `_passives` by engine step, 150 jokers, add and remove | not started | |
| (iv) | Frozen-context tally routes (swap, pad) per full-deck reader and per combination, every sampled-hand caller; `from_dict` recomputes `tally` | not started | |
| (v) | `debug_add` refill vs per-hand board: board classes where bit-equal | not started | |
| (vi) | `CompatGymEnv` tables vs 42404f6 entry for entry on transferred states (oversized, forced selection) | not started | |
| (vii) | Divergence depth: greedy, greedy-discard, 30 non-panel seeds, both engines | not started | |
| (viii) | `won` at an Ante 8 loss | verified in planning (facts / council r1-r2); recheck recorded here | |
| (ix) | Board and state counts and costs on 20 regenerated non-panel shop visits | not started | |
| (x) | `BoardSequence` on 10 regenerated stage-2 boards | not started | |

## Case x route table (filled as results come in)

| Case | Route | Exact? | Evidence | Cost |
|---|---|---|---|---|

## Owner questions raised at this gate

None yet.

## Converter notes

(see `stage0/field_audit.md`)
