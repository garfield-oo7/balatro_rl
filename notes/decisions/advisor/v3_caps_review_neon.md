# Independent Review: v3.0 Action Table & Shop-Row Caps

*Gemini 4 Neon, 12 Dec 2026 (read-only code & arithmetic review on `v3-build`, plus 2-thread Linux CPU micro-benchmarks of `V3Policy`). Estimates are marked `(est.)`.*

## Executive Verdict

- **Reject (b) (`192 / 640`).** Two launch blockers: 25% of natural Mega Arcana packs silently drop legal cards (`shop_head.py:60,155-156`), and holding 2 suit Tarots + 2 jokers overflows `640` and silently shifts `SlotHeadPolicy` indices (`table.rs:209`, `slot_head.py:60-68`).
- **Defer (c) (two-step factored targeting) to v3.1.** It is the cleanest long-term MDP, but jackdaw executes `UseConsumable`/`PickPackCard` atomically (`table.rs:189-205`), so building a synthetic two-step phase across Rust + Python + Bell guard + exact nightly resume is **3–5 build days (est.)** and breaks the v3.0 launch freeze (`ADVICE.md:236`).
- **Take refined (a) for v3.0:** **`N_ROWS = 576`, `A = 1024`, `shop_actions` in `float16`**, **ONLY WITH** three small mandatory fixes: (1) prefix-protected subsampling of `PlayHand`/`Discard`, (2) sparse-valid row encoding in `V3CriticExtractor` & `ShopHeadPolicy` + non-duplicating `extract_features`, and (3) finite clamp before `f16` cast. **Raw (a) without Fix 2 is a speed/RAM blocker.**

---

## 1. Option-by-Option Evaluation

### Rollout-Buffer Memory & Compute (`n_envs=8, n_steps=1024 => T=8,192`, `batch=2048`, `5 epochs = 20 mb/update`)

`MaskableDictRolloutBuffer` stores every obs key at its space dtype plus `action_masks` as `float32` (`8,192 × A × 4 B`). Fixed v3 keys (`global` 235, `hand_card` 120, `joker` 120, `consumable` 28, `shop_item` 90, `pack_card` 75, `entity_counts` 5, `hand_summary` 61, `v3` 184 = 918 `f32`) take **28.7 MiB**; scalars take **0.25 MiB**. `BaseBuffer.swap_and_flatten` (`arr.swapaxes(0,1).reshape(...)`) copies the non-contiguous array, adding **`+1× shop_actions`** to peak buffer RAM.

| Config (`N_ROWS / A / dtype`) | Menus (`5×A`) | Masks (`A`) | `shop_actions` | Buffer | Peak (`+swap`) | 3-Lane Total RSS `(est.)` |
|---|---:|---:|---:|---:|---:|---:|
| **(b)** `192 / 640 / f32` | 100.0 MiB | 20.0 MiB | 558.0 MiB | 707 MiB | 1.24 GiB | ~5.4 GiB (sparse) / ~7.2 GiB (dense) |
| **(a) raw** `512 / 1024 / f32` | 160.0 MiB | 32.0 MiB | 1,488.0 MiB | 1.67 GiB | 3.12 GiB | **~15.5–17.0 GiB (dense — OOM/swap risk)** |
| **(a) rec** `576 / 1024 / f16` | 160.0 MiB | 32.0 MiB | 837.0 MiB | 1.03 GiB | 1.85 GiB | **~7.5–8.5 GiB (with sparse-valid fix)** |
| **(a) max** `768 / 1024 / f16` | 160.0 MiB | 32.0 MiB | 1,116.0 MiB | 1.31 GiB | 2.40 GiB | ~9.2–10.5 GiB (with sparse-valid fix) |
| **(c)** `48 / 640 / f32` | 100.0 MiB | 20.0 MiB | 139.5 MiB | 288 MiB | 0.42 GiB | ~3.3 GiB |

**Hidden speed & RAM blocker found in current `v3_policy.py:52-62`:** `V3CriticExtractor.forward` runs `vf_shop_row` + `silu` + `masked_fill` over **all 2,048 batch rows × all `N_ROWS`**, even though ~75% of steps are non-shop (`VALID == 0`) and ~85% of shop/pack steps have <30 valid rows. Measured on this Linux box (2 torch threads, realistic 65% hand / 25% shop-pack mix, `B=2048`):
- Dense `V3Policy.evaluate_actions` fwd+bwd: `rows=32` **2.82 s/mb**, `rows=192` **3.74 s/mb**, `rows=512 f32` **11.33 s/mb** (`V3CriticExtractor` alone: **3,521 ms/mb** and **~1.4 GiB** autograd activations at `rows=512`!).
- Indexing only valid rows (`VALID > 0.5`) + `index_add_`/`scatter_reduce_` cuts `V3CriticExtractor` from **3,521 ms → 81 ms/mb (43× faster, <50 MiB activations)**! Applying the same valid-row indexing to `ShopHeadPolicy.shop_logits` (`shop_head.py:128-142`) gives ~15× speedup there too, making `N_ROWS=576` nearly as fast as `N_ROWS=32` during updates.

### Option (a): Raise Caps (`N_ROWS = 576, A = 1024, f16`) + Companion Fixes
- **Coverage:** Covers **100%** of no-Showman `n=8, j<=8, k<=4` pack states (exact worst case: `1 Skip + 8 SellJ + 4 SellC + 136 held uses + 404 pack uses = 553 <= 576`; `p0/report.md:25,32,43`) and **100%** of `n=8` hand-play states even with 4 suit Tarots + 8 jokers (`846 <= 1024`) or 5× World Showman (`939 <= 1024`). Only Showman packs (`652–745`) or `n>8` (v3.1) can overflow. Still cannot see the 3rd target of 3-target suit Tarots (`build_plan.md:85-87`) or describe in-hand `UseConsumable` rows (`build_plan.md:234`).
- **Learning:** Weight sharing across rows keeps sample efficiency intact for card identity, **but** flat combo enumeration creates a **92:1 exploration & entropy skew** in Mega Arcana packs: 1 suit Tarot has 92 rows vs 1 row for Hermit/Temperance/Soul (`natural_out.txt:4`). Under `ent_coef=0.03`, flat logits give suit Tarots up to `+0.03·ln(92) ≈ +0.135` implicit entropy bonus per pack over single-row cards until `ent_coef` anneals to `0.005`. Acceptable for v3.0; monitor on Night 1 / 5M eval.
- **Silent bugs / costs:** `ShopFreeExtractor` (`shop_head.py:71`) flattens `5×A` menu inputs, adding `1,920` always-zero inputs at `A=1024` (+246k actor-trunk weights, ~1 MiB, negligible runtime). Without Fix 1 & Fix 2, `A=1024` still shifts `SlotHeadPolicy` on `n>=10` and dense `V3CriticExtractor` misses the 450 steps/s gate.

### Option (b): Keep `192 / 640` and Count Overflows
- **Coverage:** Fails on **101/399 (25%) natural Mega Arcana packs** (max 341; `p0/report.md:54-55`). In `natural_out.txt:4` (286 rows), `c_tower` and `c_temperance` sit past row 192 and get logit `-1e8` (`shop_head.py:155-156`) — permanently unselectable. Fails `N3` (`build_plan.md:179`).
- **Silent bug (BLOCKER):** At `n=8, j>=2` and 2 held suit Tarots (`642 > 640`; `p0/report.md:81,94-96`), whole-table `subsample` drops random plays/discards and shifts indices left while `slot_head.py:60-68` scores fixed combos `0..435` against the wrong cards.

### Option (c): Build Two-Step Factored Targeting Now
- **Coverage & learning:** Eliminates all pack/hand overflows (`N_ROWS <= 48`, `A = 640` covers `n<=14, j<=10, k<=5`), eliminates the 92:1 exploration/entropy skew, exposes all 3 targets, and can cover in-hand `UseConsumable`. Best memory (`~1.1 GiB/lane` est.) and update speed.
- **Build cost & silent-bug risk:** Requires a new synthetic MDP sub-phase in both Rust and Python (pending-target state & obs, sequential card picks + confirm, Cerulean Bell `forced_card` + `cons_max` guard across partial picks at `table.rs:251-268`, Aura filter, visit-cap accounting, and exact nightly resume replay). Realistically **3–5 build days (est.)** with high parity/resume bug surface — wrong trade-off before Night 1 when `ADVICE.md:69` already schedules it for `v3.1`.

---

## 2. Is `float16` Storage of `shop_actions` Safe? SB3 Pitfalls

**Numerically safe (with 1 guard):**
- One-hots (`TYPE`, `AFFORD`, `VALID`, `BUYUSE`, flags): exact `0/1`.
- `KEY` (col 58): integers `0..=299` (`NUM_CENTER_KEYS=299`). IEEE-754 `float16` represents **all integers `<= 2048` exactly** (`th.round(sa[..., KEY]).long()` at `shop_head.py:131`, `v3_policy.py:55` has zero rounding error).
- `COST` (`log1p($)` in `[0, ~7]`), `ENTITY`, `NCARDS`, `SHOP`/`JOKER`/`CONS`/`CARD`/`TGT0`/`TGT1` (`[0, ~2]`): max ULP `<= 4e-3` (`<= 4.9e-4` in `[0,1]`; normalized `key/299` spacing `3.3e-3 ≈ 6.8` ULPs, stays distinct).
- **Guard needed:** `JOKER` col 11 stores raw unlogged `x_mult` (`shop.rs:456`); clamp finite / `<= 65000.0` before casting to `f16` so extreme states can never emit `inf`/`NaN`.

**SB3 & codebase pitfalls (verified against sb3-contrib 2.9.0):**
1. **Double `preprocess_obs` upcast:** `MaskableActorCriticPolicy.extract_features` with `share_features_extractor=False` (`v3_policy.py:98`) calls `preprocess_obs(obs, self.observation_space)` **twice**, allocating two `(2048, 576, 93)` `float32` copies (`2 × 419 MiB`) per minibatch even though `ShopFreeExtractor` ignores `shop_actions`! Fix: override `V3Policy.extract_features` to skip `shop_actions` for the actor and upcast only valid rows inside `V3CriticExtractor` and `shop_logits`.
2. **Direct `V3CriticExtractor` dtype:** `v3_policy.py:54-56` lacks `.float()` (only works via `th.cat` promotion with `vf_key_emb`); add explicit `.float()` on indexed valid rows. Never run CPU `nn.Linear` in `float16`.
3. **`VecNormalize`:** Safe while `norm_obs=False` (`normalize_obs` deepcopies without upcasting); assert `not norm_obs` (enabling it would upcast to `f32` and corrupt `KEY` integers).
4. **Dual-route parity:** `v3_shapes.py:23` notes `f16` is not built yet; cast identically on both native (`native_env.py`/`native_vec_env.py` or Rust `half::f16`) and Python (`rust_shop_view.py:378`) so `N2` stays bit-identical.

---

## 3. Fixing the 640-Action Hand-Play Overflow Without Shifting Indices

**Larger `A` alone is NOT sufficient** — even `A=1024` overflows at `n=10..12` with 3–4 held suit Tarots (`1,100–1,568`, `p0/report.md:92,102`).
**Required fix (5 lines in `table.rs:209` and `compat_env.py`):** **prefix-protected subsampling.** Because `PlayHand` (`t=0`) and `Discard` (`t=1`) are enumerated first (`<= 218 + 218 = 436` entries), split `actions` at `prefix = count(t <= 1)`. When `actions.len() > max_actions`, keep `actions[..prefix]` verbatim and call `subsample` only on `actions[prefix..]` with budget `max_actions - prefix`. This makes `SlotHeadPolicy`'s `0..435` mapping mathematically immune to table overflow for every `A >= 436`. Combine with `A = 1024` so `n=8` held Tarots and `N_ROWS = 576` pack tables fit without dropping moves.

---

## 4. Concrete v3.0 Recommendation & First Mac Night Verification

- **Freeze v3.0 shapes:** `SHOP_ROWS_V3 = 576`, `ACTIONS_V3 = 1024`, `SHOP_ACTIONS_DTYPE_V3 = np.float16` (`scripts/v3_shapes.py`, `native/crates/balatro_native/src/types.rs`), plus **prefix-protected subsampling**, **sparse-valid row encoding + `extract_features` override**, and **`x_mult` clamp before `f16` cast**.
- **First Mac night checks (3 concurrent lanes, 5-min speed/RAM smoke + 500k sanity run):**

| Check | Pass | Investigate / Fail |
|---|---|---|
| Sustained speed (step diffs, `>= 3` updates, 3 lanes) | **`>= 450 steps/s/lane`** | `350–449` profile heads; **`< 350` FAIL** (drop to `[64,64]` or build Option c) |
| Peak RSS per lane (across `swap_and_flatten` + update) | **`<= 3.0 GiB/lane`** (`~2.5–2.8` est.) | `3.0–4.0` inspect copies; **`> 4.0 GiB/lane` or swap growth FAIL** |
| `shop/table_over_cap/shop` & `pack_opening` | `shop == 0`, `pack == 0` (non-Showman `n<=8`, `< 0.1%` overall) | `shop > 0` or `pack >= 0.5%` **FAIL** |
| Prefix-protection & finiteness | `0` Play/Discard index shifts; `0` `NaN`/`Inf` in `shop_actions`/grads | **`> 0` FAIL** |
| 5M dev eval Arcana pick skew (diagnostic for v3.1) | Suit Tarots `< 75%` of Arcana picks; 1-row Tarots actively picked | `>= 75%` suit Tarots with ~0% Hermit/Temperance → prioritize Option (c) first in v3.1 |
