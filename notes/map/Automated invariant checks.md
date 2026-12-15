---
tags: [concept, verification, testing]
---
# Automated Invariant Checks

Back to [[notes/map/Concepts|Concepts]] · **Used before every launch:** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]] · **See also:** [[notes/map/Councils and reviews|Councils and Reviews]], [[notes/minimum_tests|minimum_tests.md]]

## Philosophy: "The Minimum, Then Run"
On 14 Nov 2026, the owner judged earlier testing over-engineered (rerunning redundant smokes and regressions after every tiny edit) and instituted a short standing list ([[notes/minimum_tests|minimum_tests.md]], [[AGENTS|AGENTS.md]]): run unit tests of changed files, **one** real-job smoke at the final code, pin model/module sha256s, and keep golden-record regressions only when `native/` or observation code changes.

In v3, [[notes/decisions/v3/ADVICE|ADVICE.md]] (section 8) replaced multi-round Sol audits with **five mandatory automated hard-invariant checks** (~2 minutes runtime) that mechanically prevent silent bugs before any night of Mac compute is spent:

## The Five Core Invariants (`N1` - `N5`)
Defined in [[notes/decisions/v3/ADVICE|ADVICE.md]] and [[notes/decisions/v3/build_plan|v3.0 build plan]]:
1. **`N1` Public-Info Determinization:** on 20+ live states (shops, packs, the 4 face-down bosses, Amber Acorn), scramble hidden draw order, swap face-down cards with the unseen pool, scramble Stone bases and hidden joker order → assert **bit-identical** observations and masks on both Rust and Python (catches L1-L7 hidden-info leaks automatically; see [[notes/map/Observation v3|obs v3 and Public Information]]).
2. **`N2` Python ↔ Rust Route Parity:** lockstep natural episodes on both routes (including `AO1`, restored actions, targets, [[notes/map/v3 reward|v3 Reward]], end flags) → assert every obs tensor, action mask, reward, and end flag matches within `1e-6` (and once over the official `jackdaw 0.2.3` wheel, `A9`).
3. **`N3` Action-Space Completeness:** over 500 deals, assert **0** `shop/ref_overflow` and `table/subsampled`, legal `BuyAndUse` and `RerollBoss` executions, distinct rows for distinct Tarot targets (including `c_death` left vs right), and every legal shop move has a ref ([[notes/map/Reference shop rows|Reference Shop Rows]]).
4. **`N4` Trainer Config & Exact Resume:** assert CLI flags == model attributes == `manifest.json`, `(n_envs * n_steps) % batch_size == 0`, and pausing at update $k$ → `--resume` to $k+1$ produces identical weights, optimizer, `VecNormalize` stats, deal names, and **0 repeated deals** ([[notes/map/Exact resume|Exact Nightly Resume]]).
5. **`N5` Standing Repo Guards:** `tests/test_ao_rule.py`, `scripts/ao_check.py` ([[notes/map/Joker reorder AO1|Joker Reorder (AO)]]), `scripts/gzip_data_csv.py check` + `tests/test_data_csv_gz.py` (every per-game CSV in `data/**/shop_baseline/` stored as `.csv.gz`), plus one short Mac smoke with 0 masked actions, 0 dead ends, 0 truncations.

## Additional Checks Added for `v3.1`
[[notes/decisions/v3/v31/build_plan|v3.1 build plan]] and [[notes/decisions/v3/v31/council|v3.1 council]] extended the suite with:
- **`H1`-`H5`:** `hand_refs` parity across 1-34 card hands (24,496 references swept byte-identically by Astra across two table RNG seeds), `hand_cap=8` golden identity (`golden_v123`, sha256 `2246e65b`), determinization with face-down/Stone cards past position 8.
- **`P1`-`P2`:** [[notes/map/Entity network|Entity Network]] padding invariance, zero menu floats in trunks, empty-set finite gradients, actor/critic isolation, generalized hand-head equivalence at `≤ 8` cards.
- **`S1` & `E1`:** 2- vs 3-lane Mac speed/RSS smoke (`≥ 200 steps/s/lane`, `< 4 GB RSS`) and end-to-end `v3_eval.py` check over the official wheel with `ao_check` (v3.1 launch log (`notes/decisions/v3/v31/launch_log.tsv`)).
